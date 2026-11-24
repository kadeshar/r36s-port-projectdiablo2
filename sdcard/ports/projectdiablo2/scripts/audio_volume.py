#!/usr/bin/env python3
"""Game-only ALSA gain on Knulli; legacy mixer commands for other paths."""
import ctypes
import json
import math
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import sys
import time

TARGET_KEYWORDS = ('master', 'playback', 'line out', 'lineout', 'headphone', 'speaker', 'pcm', 'softvol')
EXCLUDE_KEYWORDS = ('capture', 'mic', 'line in', 'input', 'record', 'digital', 'dac')

_cached_controls = None

EV_KEY = 0x01
EV_SIZE = struct.calcsize('llHHI') if struct.calcsize('l') == 4 else struct.calcsize('qqHHI')


def _clean_env():
    """Environment without private ALSA_CONFIG_PATH for system tools like batocera-audio."""
    env = os.environ.copy()
    env.pop('ALSA_CONFIG_PATH', None)
    return env


def get_system_volume():
    """Query system master volume (0-100) on Batocera/Knulli, or None if unavailable."""
    try:
        res = subprocess.run(['batocera-audio', 'getSystemVolume'],
                             capture_output=True, text=True, timeout=1, env=_clean_env())
        if res.returncode == 0:
            out = res.stdout.strip()
            if out.isdigit():
                return max(0, min(100, int(out)))
    except Exception:
        pass

    for conf_path in (Path('/userdata/system/batocera.conf'), Path('/userdata/system/knulli.conf')):
        if conf_path.is_file():
            try:
                for line in conf_path.read_text(encoding='utf-8', errors='ignore').splitlines():
                    line = line.strip()
                    if line.startswith('audio.volume='):
                        val = line.split('=', 1)[1].strip()
                        if val.isdigit():
                            return max(0, min(100, int(val)))
            except Exception:
                pass

    return None


def get_playback_controls(force_refresh=False):
    """Discover active ALSA playback volume controls across target cards.

    Returns list of (card_args, control_name, is_cset).
    Excludes digital DAC preamp controls to preserve volume dynamics.
    """
    global _cached_controls
    if _cached_controls is not None and not force_refresh:
        return _cached_controls

    controls = []
    seen = set()

    # Cards to probe: default card first (respects ALSA_CONFIG_PATH if set),
    # then explicit cards: 0, audiocodec (Allwinner), rk817 (Rockchip)
    card_candidates = [[], ['-c', '0'], ['-c', 'audiocodec'], ['-c', 'rk817']]
    for card_arg in card_candidates:
        try:
            out = subprocess.run(['amixer'] + card_arg + ['scontrols'],
                                 capture_output=True, text=True, timeout=1)
            if out.returncode == 0:
                for line in out.stdout.splitlines():
                    if "'" in line:
                        ctl = line.split("'")[1]
                        ctl_lower = ctl.lower()
                        if any(k in ctl_lower for k in TARGET_KEYWORDS) and not any(x in ctl_lower for x in EXCLUDE_KEYWORDS):
                            key = (tuple(card_arg), ctl)
                            if key not in seen:
                                seen.add(key)
                                controls.append((card_arg, ctl, False))
        except Exception:
            pass

    # Fallback: if no scontrols found, try raw controls (cset)
    if not controls:
        for card_arg in card_candidates:
            try:
                out = subprocess.run(['amixer'] + card_arg + ['controls'],
                                     capture_output=True, text=True, timeout=1)
                if out.returncode == 0:
                    for line in out.stdout.splitlines():
                        if "name='" in line:
                            ctl = line.split("name='")[1].split("'")[0]
                            ctl_lower = ctl.lower()
                            if any(k in ctl_lower for k in TARGET_KEYWORDS) and not any(x in ctl_lower for x in EXCLUDE_KEYWORDS) and 'volume' in ctl_lower:
                                key = (tuple(card_arg), ctl)
                                if key not in seen:
                                    seen.add(key)
                                    controls.append((card_arg, ctl, True))
            except Exception:
                pass

    if controls:
        _cached_controls = controls
    return controls


def _run_amixer_sset(card_arg, ctl, val):
    """Run amixer sset, trying unmute first and falling back without unmute."""
    res = subprocess.run(['amixer'] + card_arg + ['sset', ctl, val, 'unmute'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
    if res.returncode != 0:
        res = subprocess.run(['amixer'] + card_arg + ['sset', ctl, val],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
    return res.returncode == 0


def set_volume_pct(vol_pct):
    """Set absolute volume percentage (0-100) on active playback controls and Batocera."""
    vol_pct = max(0, min(100, int(vol_pct)))
    controls = get_playback_controls()
    success = False
    for card_arg, ctl, is_cset in controls:
        try:
            if is_cset:
                res = subprocess.run(['amixer'] + card_arg + ['cset', f"name='{ctl}'", f'{vol_pct}%'],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
                if res.returncode == 0:
                    success = True
            else:
                if _run_amixer_sset(card_arg, ctl, f'{vol_pct}%'):
                    success = True
        except Exception:
            pass

    # Keep Batocera/Knulli system volume in sync
    try:
        subprocess.run(['batocera-audio', 'setSystemVolume', str(vol_pct)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1, env=_clean_env())
    except Exception:
        pass

    return success


def adjust_volume(delta):
    """Adjust hardware volume by delta percentage (+/-5) smoothly on playback controls."""
    sign = '+' if delta > 0 else '-'
    val = f'{abs(delta)}%{sign}'
    controls = get_playback_controls()
    success = False
    for card_arg, ctl, is_cset in controls:
        try:
            if is_cset:
                res = subprocess.run(['amixer'] + card_arg + ['cset', f"name='{ctl}'", val],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
                if res.returncode == 0:
                    success = True
            else:
                if _run_amixer_sset(card_arg, ctl, val):
                    success = True
        except Exception:
            pass

    # Sync Batocera/Knulli system volume
    try:
        curr = get_system_volume()
        if curr is not None:
            new_vol = max(0, min(100, curr + delta))
            subprocess.run(['batocera-audio', 'setSystemVolume', str(new_vol)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1, env=_clean_env())
        else:
            subprocess.run(['batocera-audio', 'setSystemVolume', f'{sign}{abs(delta)}'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1, env=_clean_env())
    except Exception:
        pass

    return success


def save_volume_state(path):
    """Snapshot initial system volume and ALSA control states for restoration upon game exit."""
    state = {'system_volume': get_system_volume(), 'controls': []}
    for card_arg, ctl, is_cset in get_playback_controls():
        try:
            cmd = ['amixer'] + card_arg + (['cget', f"name='{ctl}'"] if is_cset else ['sget', ctl])
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=1)
            if res.returncode == 0:
                val = None
                for line in res.stdout.splitlines():
                    if ': values=' in line:
                        val = line.split(': values=', 1)[1].strip()
                        break
                    elif '[' in line and '%]' in line:
                        for token in line.split():
                            if token.startswith('[') and token.endswith('%]'):
                                val = token[1:-1]
                                break
                        if val:
                            break
                state['controls'].append({
                    'card_arg': card_arg,
                    'control': ctl,
                    'is_cset': is_cset,
                    'value': val,
                })
        except Exception:
            pass
    try:
        Path(path).write_text(json.dumps(state, indent=2), encoding='utf-8')
        return True
    except Exception:
        return False


def restore_volume_state(path):
    """Restore initial system volume and ALSA controls from saved snapshot."""
    p = Path(path)
    if not p.is_file():
        return False
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return False

    sys_vol = data.get('system_volume')
    if sys_vol is not None:
        try:
            subprocess.run(['batocera-audio', 'setSystemVolume', str(sys_vol)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1, env=_clean_env())
        except Exception:
            pass

    for item in data.get('controls', []):
        card_arg = item.get('card_arg', [])
        ctl = item.get('control')
        is_cset = item.get('is_cset', False)
        val = item.get('value')
        if not ctl or val is None:
            continue
        try:
            val_arg = f'{val}%' if (isinstance(val, str) and val.isdigit()) else str(val)
            if is_cset:
                subprocess.run(['amixer'] + card_arg + ['cset', f"name='{ctl}'", val_arg],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1)
            else:
                _run_amixer_sset(card_arg, ctl, val_arg)
        except Exception:
            pass

    try:
        p.unlink()
    except Exception:
        pass
    return True


def init_volume():
    """Sync system master volume to hardware ALSA controls before game launch."""
    vol = get_system_volume()
    if vol is not None:
        set_volume_pct(vol)
        print('PD2_EVENT ' + json.dumps({'event': 'session_probe', 'phase': 'launch',
                                        'check': 'audio_volume_init', 'status': 'synced',
                                        'level': vol}, separators=(',', ':')), flush=True)
        return True
    print('PD2_EVENT ' + json.dumps({'event': 'session_probe', 'phase': 'launch',
                                    'check': 'audio_volume_init', 'status': 'preserved'},
                                   separators=(',', ':')), flush=True)
    return False


def _bitmap(text, width=64):
    value = 0
    for chunk in text.strip().split():
        for word in chunk.split(':'):
            if word:
                value = (value << width) | int(word, 16)
    return value


def _bits_set(mask, *bits):
    return all(bool(mask & (1 << bit)) for bit in bits)


def find_volume_devices(root='/sys/class/input', exclude_path=None):
    """Find input event devices with KEY_VOLUMEDOWN (114) and KEY_VOLUMEUP (115)."""
    vol_devs = []
    root_path = Path(root)
    for event in sorted(root_path.glob('event[0-9]*')):
        dev_path = '/dev/input/' + event.name
        if dev_path == exclude_path:
            continue
        try:
            base = root_path / event.name / 'device'
            ev = _bitmap((base / 'capabilities/ev').read_text(), struct.calcsize('@L') * 8)
            keys = _bitmap((base / 'capabilities/key').read_text(), struct.calcsize('@L') * 8)
        except (OSError, ValueError, UnicodeError):
            continue
        if _bits_set(ev, EV_KEY) and (keys & ((1 << 114) | (1 << 115))):
            vol_devs.append(dev_path)
    return vol_devs


def softvol_gain(level):
    """Pulse uses a cubic gain curve. Match it, without allowing boost."""
    if not level:
        return 0
    return max(1, min(255, round(255 * (1 + math.log10(level / 100)))))


def pulse_sink_level(socket):
    env = dict(_clean_env(), PULSE_SERVER='unix:' + socket, LC_ALL='C')
    try:
        mute, volume = [subprocess.run(['pactl', op, '@DEFAULT_SINK@'], env=env,
                                       capture_output=True, text=True, timeout=0.8, check=True).stdout
                        for op in ('get-sink-mute', 'get-sink-volume')]
    except (OSError, subprocess.SubprocessError):
        return None
    if mute.strip() == 'Mute: yes':
        return 0
    if mute.strip() != 'Mute: no':
        return None
    levels = re.findall(r'\b\d+\s*/\s*(\d{1,3})%', volume)
    return min(100, max(map(int, levels))) if levels else None


PULSE_CONFIG = '''# Standalone: don't inherit a hardware fallback or firmware ALSA hooks.
pcm.!default {
 type pulse
}
pcm.!plughw {
 @args [ CARD DEV SUBDEV ]
 @args.CARD { type string default "0" }
 @args.DEV { type integer default 0 }
 @args.SUBDEV { type integer default -1 }
 type pulse
}
'''
PULSE_PLUGIN_DIRS = (
    Path('/usr/lib32/alsa-lib'),
    Path('/usr/lib/arm-linux-gnueabihf/alsa-lib'),
    Path('/usr/local/lib/arm-linux-gnueabihf/alsa-lib'),
    Path('/lib/arm-linux-gnueabihf/alsa-lib'),
    Path('/usr/lib/alsa-lib'),
)


def armhf_pulse_plugin(directories):
    for directory in directories:
        try:
            path = directory / 'libasound_module_pcm_pulse.so'
            if not path.is_file():
                continue
            with path.open('rb') as library:
                header = library.read(20)
        except OSError:
            continue
        # Little-endian ELF32, dynamically loadable ARM object. The actual
        # ARMHF open below checks ABI, dependencies and server connectivity.
        if (header[:7] == b'\x7fELF\x01\x01\x01' and
                header[16:20] == b'\x03\x00\x28\x00'):
            return directory
    return None


def probe_pulse_route(port, work, run, socket, directories=PULSE_PLUGIN_DIRS):
    """Return (status, plugin directory); only publish a verified config."""
    from audio_native import native_events

    plugin_dir = armhf_pulse_plugin(directories)
    if plugin_dir is None:
        return 'plugin_missing', None
    if pulse_sink_level(socket) is None:
        return 'sink_unavailable', None
    path = Path(run) / 'alsa-pulse-verified.conf'
    try:
        with path.open('x', encoding='ascii') as config:
            config.write(PULSE_CONFIG)
    except OSError:
        return 'probe_failed', None
    status = 'probe_failed'
    try:
        env = dict(os.environ, ALSA_CONFIG_PATH=str(path), ALSA_PLUGIN_DIR=str(plugin_dir),
                   PULSE_SERVER='unix:' + socket)
        events = native_events(port, work, environ=env, timeout=2, probe_node='plughw:0,0')
        ready = {event['check'] for event in events if event['status'] == 'ready'}
        if {'audio_native_default', 'audio_native_plughw'} <= ready:
            status = 'ready'
            return status, plugin_dir
        if any(event['status'] == 'timeout' for event in events):
            status = 'probe_timeout'
        return status, None
    finally:
        if status != 'ready':
            path.unlink()


def rg35xxh_sink_sample(pulse_socket):
    # The game has a private XDG_RUNTIME_DIR for Wayland. Query the firmware
    # PipeWire socket, not the game's runtime dir, and never change sink state.
    for runtime in (Path('/var/run'), Path('/run/user') / str(os.getuid())):
        env = dict(_clean_env(), PIPEWIRE_RUNTIME_DIR=str(runtime),
                   PIPEWIRE_REMOTE='pipewire-0', LC_ALL='C')
        try:
            if not (runtime / 'pipewire-0').is_socket():
                continue
            result = subprocess.run(['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'], env=env,
                                    capture_output=True, text=True, timeout=0.8, check=True)
        except (OSError, subprocess.SubprocessError):
            continue
        match = re.fullmatch(r'Volume: ([0-9]{1,2})\.([0-9]{2})( \[MUTED\])?', result.stdout.strip())
        if match:
            level = 0 if match[3] else min(100, 100 * int(match[1]) + int(match[2]))
            return level, 'wpctl'
    level = pulse_sink_level(pulse_socket) if pulse_socket else None
    return level, 'pactl' if level is not None else 'unavailable'


def softvol_pcm_config(card, device, control, initialize=False):
    # All fields are data read from the local kernel or a port-generated name.
    if type(card) is not int or not 0 <= card <= 255 or type(device) is not int or not 0 <= device <= 255:
        raise ValueError('invalid ALSA address')
    if not re.fullmatch(r'PD2 Game Gain [0-9a-f]{12}', control):
        raise ValueError('invalid ALSA control')
    slave = 'null' if initialize else 'hw:%d,%d' % (card, device)
    return f'''# Deliberately standalone: do not load firmware PipeWire hooks.
pcm.null {{ type null }}
pcm.hw {{
 @args [ CARD DEV ]
 @args.CARD {{ type integer default 0 }}
 @args.DEV {{ type integer default 0 }}
 type hw
 card $CARD
 device $DEV
}}
ctl.hw {{
 @args [ CARD ]
 @args.CARD {{ type integer default 0 }}
 type hw
 card $CARD
}}
pcm.pd2_game_gain {{
 type softvol
 slave.pcm "{slave}"
 control {{
  name "{control}"
  card {card}
  count 1
 }}
 min_dB -60.0
 max_dB 0.0
 resolution 256
}}
pcm.!default {{
 type plug
 slave.pcm "pd2_game_gain"
}}
ctl.!default {{ type hw card {card} }}
# Wine 8 probes plughw when the default device fails. Never allow that
# probe to create a second, unattenuated output route.
pcm.!plughw {{
 @args [ CARD DEV SUBDEV ]
 @args.CARD {{ type string default "0" }}
 @args.DEV {{ type integer default 0 }}
 @args.SUBDEV {{ type integer default -1 }}
 type plug
 slave.pcm "pd2_game_gain"
}}
'''


class SoftvolControl:
    """A handle to exactly one temporary ALSA user control; never set a mixer by alias."""

    def __init__(self, alsa, card, name):
        self.alsa = alsa
        self.ctl, self.elem, self.value = (ctypes.c_void_p() for _ in range(3))
        if alsa.snd_ctl_open(ctypes.byref(self.ctl), ('hw:%d' % card).encode(), 0) < 0:
            raise OSError('cannot open gain control device')
        try:
            if alsa.snd_ctl_elem_id_malloc(ctypes.byref(self.elem)) < 0:
                raise OSError('cannot allocate gain control ID')
            alsa.snd_ctl_elem_id_set_interface(self.elem, 2)  # SND_CTL_ELEM_IFACE_MIXER
            alsa.snd_ctl_elem_id_set_name(self.elem, name.encode('ascii'))
            if alsa.snd_ctl_elem_value_malloc(ctypes.byref(self.value)) < 0:
                raise OSError('cannot allocate gain control value')
            alsa.snd_ctl_elem_value_set_id(self.value, self.elem)
        except OSError:
            self.close()
            raise

    def apply(self, gain):
        self.alsa.snd_ctl_elem_value_set_integer(self.value, 0, ctypes.c_long(gain))
        if self.alsa.snd_ctl_elem_write(self.ctl, self.value) < 0:
            raise OSError('cannot write gain control')

    def close(self):
        if self.value:
            self.alsa.snd_ctl_elem_value_free(self.value)
        if self.elem:
            self.alsa.snd_ctl_elem_remove(self.ctl, self.elem)
            self.alsa.snd_ctl_elem_id_free(self.elem)
        self.alsa.snd_ctl_close(self.ctl)


def r36s_pcm_device(proc_root):
    from audio_config import parse_cards, parse_pcm
    raw_cards = (proc_root / 'cards').read_bytes()
    cards = parse_cards(raw_cards)
    devices = parse_pcm((proc_root / 'pcm').read_bytes())
    # The kernel short ID can differ from the board's card name. Recognize
    # the RK817 name in the card header, not by guessing that card 0 is it.
    rk817 = {number for number, stable in cards.items() if 'rk817' in stable.lower()}
    for line in raw_cards.decode('ascii').splitlines():
        match = re.fullmatch(r'\s*([0-9]{1,3})\s+\[[^\]]+\]\s*:\s*(.*)', line)
        if match and 'rk817' in match[2].lower():
            rk817.add(int(match[1]))
    outputs = [(c, d) for c, d in devices if c in rk817]
    if len(outputs) != 1:
        raise ValueError('ambiguous RK817')
    return outputs[0]


def rg35xxh_pcm_device(proc_root):
    from audio_config import parse_cards, parse_pcm
    cards = parse_cards((proc_root / 'cards').read_bytes())
    devices = parse_pcm((proc_root / 'pcm').read_bytes())
    # Use the internal codec's primary playback PCM seen in the issue #11
    # diagnostics, not the HDMI/DAudio cards or a guessed numeric card ID.
    outputs = [(card, dev) for card, dev in devices if cards.get(card) == 'audiocodec' and dev == 0]
    if len(outputs) != 1:
        raise ValueError('missing audiocodec playback')
    return outputs[0]


def softvol_session(run, socket, proc_root=Path('/proc/asound'), *, profile='r36s'):
    """Keep direct ALSA playback at system gain without touching system mixers."""
    pcm_device = {'r36s': r36s_pcm_device, 'rg35xxh': rg35xxh_pcm_device}[profile]
    stop = False
    last_source = None

    def sink_level():
        nonlocal last_source
        if profile == 'r36s':
            return pulse_sink_level(socket)
        level, source = rg35xxh_sink_sample(socket)
        if source != last_source:
            print('PD2_EVENT {"event":"session_probe","phase":"launch",'
                  '"check":"audio_gain_source","status":"%s"}' % source, flush=True)
            last_source = source
        return level

    def finish(_signal, _frame):
        nonlocal stop
        stop = True

    def event(status, level=None):
        data = dict(event='session_probe', phase='launch', check='audio_session_gain', status=status)
        if level is not None:
            data['level'] = level
        print('PD2_EVENT ' + json.dumps(data, separators=(',', ':')), flush=True)

    signal.signal(signal.SIGTERM, finish)
    signal.signal(signal.SIGINT, finish)
    run = Path(run)
    init = run / 'alsa-gain-init.conf'
    pending = run / 'alsa-gain-pending.conf'
    gain_control = None
    if profile == 'r36s':
        level = sink_level()
        if level is not None:
            event('observed', level)
    setup = 'pcm_selection'
    try:
        card, device = pcm_device(proc_root)
        setup = 'alsa_load'
        control = 'PD2 Game Gain ' + os.urandom(6).hex()
        init.write_text(softvol_pcm_config(card, device, control, initialize=True), encoding='ascii')
        os.environ['ALSA_CONFIG_PATH'] = str(init)
        alsa = ctypes.CDLL('/usr/lib/libasound.so.2')
        setup = 'softvol_open'
        pcm = ctypes.c_void_p()
        # Open a null slave to create the control before any real PCM can play.
        if alsa.snd_pcm_open(ctypes.byref(pcm), b'default', 0, 1) < 0:
            raise OSError('cannot initialize softvol')
        alsa.snd_pcm_close(pcm)
        setup = 'control_open'
        gain_control = SoftvolControl(alsa, card, control)
        level = sink_level()
        gain = softvol_gain(level)
        setup = 'control_write'
        gain_control.apply(gain)
        if stop:
            return 1
        setup = 'config_publish'
        pending.write_text(softvol_pcm_config(card, device, control), encoding='ascii')
        pending.replace(run / 'alsa-gain.conf')
        event('synced' if level is not None else 'muted', level)
        write_failed = False
        while not stop:
            time.sleep(0.5)
            if stop:
                break
            new_level = sink_level()
            new_gain = softvol_gain(new_level)
            if new_gain != gain:
                try:
                    gain_control.apply(new_gain)
                except (OSError, subprocess.SubprocessError):
                    # Keep the current attenuation and retry. Do not remove
                    # the control while Wine still owns the playback stream.
                    if not write_failed:
                        print('PD2_EVENT {"event":"audio_gain_failure","phase":"launch",'
                              '"stage":"control_write"}', flush=True)
                    write_failed = True
                    continue
                gain = new_gain
            write_failed = False
            if (level is None) != (new_level is None):
                event('synced' if new_level is not None else 'muted', new_level)
            elif level != new_level:
                event('changed', new_level)
            level = new_level
        level = sink_level()
        if level is not None:
            event('closing', level)
        return 0
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        print('PD2_EVENT {"event":"audio_gain_failure","phase":"launch","stage":"%s"}' % setup, flush=True)
        event('unavailable')
        return 1
    finally:
        if gain_control is not None:
            gain_control.close()
        for path in (init, pending):
            try:
                path.unlink()
            except FileNotFoundError:
                pass


def main():
    if len(sys.argv) == 6 and sys.argv[1] == '--probe-pulse':
        status, plugin_dir = probe_pulse_route(*sys.argv[2:])
        print('PD2_EVENT {"event":"session_probe","phase":"launch",'
              '"check":"audio_firmware_probe","status":"%s"}' % status, file=sys.stderr, flush=True)
        if plugin_dir is not None:
            print(plugin_dir)
            return 0
        return 1
    if len(sys.argv) == 4 and sys.argv[1] in ('--r36s-session', '--rg35xxh-session'):
        profile = 'r36s' if sys.argv[1] == '--r36s-session' else 'rg35xxh'
        return softvol_session(sys.argv[2], sys.argv[3], profile=profile)
    if '--init' in sys.argv:
        init_volume()
        return 0
    if '--save' in sys.argv:
        idx = sys.argv.index('--save')
        if idx + 1 < len(sys.argv):
            save_volume_state(sys.argv[idx + 1])
            return 0
        return 1
    if '--restore' in sys.argv:
        idx = sys.argv.index('--restore')
        if idx + 1 < len(sys.argv):
            restore_volume_state(sys.argv[idx + 1])
            return 0
        return 1
    if '--set' in sys.argv:
        idx = sys.argv.index('--set')
        if idx + 1 < len(sys.argv) and sys.argv[idx + 1].isdigit():
            set_volume_pct(int(sys.argv[idx + 1]))
            return 0
        return 1
    if '--adjust' in sys.argv:
        idx = sys.argv.index('--adjust')
        if idx + 1 < len(sys.argv):
            try:
                adjust_volume(int(sys.argv[idx + 1]))
                return 0
            except ValueError:
                return 1
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
