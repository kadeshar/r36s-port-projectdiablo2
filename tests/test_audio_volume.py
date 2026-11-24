from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import uuid
import shutil

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sdcard/ports/projectdiablo2/scripts'))

import audio_volume
import safe_log


class AudioVolumeTests(unittest.TestCase):
    def setUp(self):
        audio_volume._cached_controls = None

    def tearDown(self):
        audio_volume._cached_controls = None

    def test_softvol_gain_tracks_system_curve_and_never_boosts(self):
        self.assertEqual(audio_volume.softvol_gain(None), 0)
        self.assertEqual(audio_volume.softvol_gain(0), 0)
        self.assertEqual(audio_volume.softvol_gain(50), 178)
        self.assertEqual(audio_volume.softvol_gain(100), 255)

    @patch('subprocess.run')
    def test_r36s_sink_uses_live_pulse_volume_and_mute(self, run):
        def read(args, **kwargs):
            self.assertEqual(args[0], 'pactl')
            self.assertEqual(args[-1], '@DEFAULT_SINK@')
            self.assertEqual(kwargs['env']['PULSE_SERVER'], 'unix:/run/pulse/native')
            return MagicMock(stdout=('Mute: no\n' if args[1] == 'get-sink-mute' else
                                     'Volume: front-left: 32768 / 50% / -18.06 dB'))
        run.side_effect = read
        self.assertEqual(audio_volume.pulse_sink_level('/run/pulse/native'), 50)
        run.side_effect = [MagicMock(stdout='Mute: yes\n'), MagicMock(stdout='Volume: 65536 / 100%')]
        self.assertEqual(audio_volume.pulse_sink_level('/run/pulse/native'), 0)
        run.side_effect = FileNotFoundError
        self.assertIsNone(audio_volume.pulse_sink_level('/run/pulse/native'))

    @patch('audio_volume.os.getuid', return_value=0, create=True)
    @patch('pathlib.Path.is_socket', return_value=True)
    @patch('audio_volume.pulse_sink_level', return_value=40)
    @patch('subprocess.run')
    def test_rg35xxh_prefers_firmware_pipewire_and_reads_mute(self, run, pulse, is_socket, getuid):
        run.return_value.stdout = 'Volume: 0.35\n'
        self.assertEqual(audio_volume.rg35xxh_sink_sample(''), (35, 'wpctl'))
        self.assertEqual(run.call_args.args[0], ['wpctl', 'get-volume', '@DEFAULT_AUDIO_SINK@'])
        env = run.call_args.kwargs['env']
        self.assertEqual(Path(env['PIPEWIRE_RUNTIME_DIR']), Path('/var/run'))
        self.assertEqual(env['PIPEWIRE_REMOTE'], 'pipewire-0')
        run.return_value.stdout = 'Volume: 0.65 [MUTED]\n'
        self.assertEqual(audio_volume.rg35xxh_sink_sample('/var/run/pulse/native'), (0, 'wpctl'))
        run.return_value.stdout = 'Volume: 1.25\n'
        self.assertEqual(audio_volume.rg35xxh_sink_sample(''), (100, 'wpctl'))
        pulse.assert_not_called()
        run.side_effect = FileNotFoundError
        self.assertEqual(audio_volume.rg35xxh_sink_sample('/var/run/pulse/native'), (40, 'pactl'))
        pulse.assert_called_once_with('/var/run/pulse/native')
        self.assertEqual(audio_volume.rg35xxh_sink_sample(''), (None, 'unavailable'))

    def test_softvol_gates_default_and_wine_enumerated_output(self):
        name = 'PD2 Game Gain 112233445566'
        init = audio_volume.softvol_pcm_config(1, 0, name, initialize=True)
        play = audio_volume.softvol_pcm_config(1, 0, name)
        self.assertIn('slave.pcm "null"', init)
        self.assertNotIn('slave.pcm "hw:', init)
        self.assertIn('slave.pcm "hw:1,0"', play)
        self.assertIn('pcm.!plughw', play)
        self.assertEqual(play.count('slave.pcm "pd2_game_gain"'), 2)
        self.assertIn('max_dB 0.0', play)
        with self.assertRaises(ValueError):
            audio_volume.softvol_pcm_config(1, 0, 'Master Playback Volume')

    def test_softvol_seeds_attenuation_before_publishing_route(self):
        for profile in ('r36s', 'rg35xxh'):
            with self.subTest(profile=profile):
                self.check_softvol_session(profile)

    def check_softvol_session(self, profile):
        root = Path(__file__).resolve().parents[1] / '.temp' / ('gain-test-' + uuid.uuid4().hex)
        root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, root)
        card = 'rockchiprk817' if profile == 'r36s' else 'audiocodec'
        (root / 'cards').write_text(f' 3 [{card} ]: fixture\n 2 [ahubhdmi ]: HDMI\n')
        (root / 'pcm').write_text('03-00: codec : playback 1\n02-00: HDMI : playback 1\n')
        sink = 'pulse_sink_level' if profile == 'r36s' else 'rg35xxh_sink_sample'
        alsa = MagicMock()
        alsa.snd_pcm_open.return_value = 0
        handlers = {}
        values = iter((40, 40, 20, None, 20) if profile == 'r36s' else
                      ((40, 'wpctl'), (20, 'wpctl'), (None, 'unavailable'), (20, 'pactl')))
        writes = []
        output = io.StringIO()

        def apply(gain):
            self.assertEqual((root / 'alsa-gain.conf').exists(), bool(writes))
            writes.append(gain)
            if len(writes) == 3:
                handlers[audio_volume.signal.SIGTERM](None, None)

        with redirect_stdout(output), patch.dict(os.environ), patch('audio_volume.ctypes.CDLL', return_value=alsa), \
             patch('audio_volume.signal.signal', side_effect=lambda key, handler: handlers.update({key: handler})), \
             patch('audio_volume.time.sleep'), patch('audio_volume.SoftvolControl') as control, \
             patch('audio_volume.' + sink, side_effect=lambda _: next(values)), \
             patch('subprocess.run') as commands:
            control.return_value.apply.side_effect = apply
            self.assertEqual(audio_volume.softvol_session(root, '/run/pulse/native', proc_root=root,
                                                         profile=profile), 0)
        self.assertEqual(writes, [audio_volume.softvol_gain(40), audio_volume.softvol_gain(20), 0])
        self.assertIn('slave.pcm "hw:3,0"', (root / 'alsa-gain.conf').read_text())
        alsa.snd_pcm_close.assert_called_once()
        control.return_value.close.assert_called_once()
        commands.assert_not_called()  # No hardware or firmware volume commands.
        events = [json.loads(line.removeprefix('PD2_EVENT ')) for line in output.getvalue().splitlines()]
        self.assertTrue(all(safe_log.validate_event(event) for event in events))
        sources = [event['status'] for event in events if event['check'] == 'audio_gain_source']
        self.assertEqual(sources, [] if profile == 'r36s' else ['wpctl', 'unavailable', 'pactl'])

    def test_game_runner_never_calls_global_volume_commands(self):
        runner = (Path(audio_volume.__file__).parent / 'run-game.sh').read_text(encoding='utf-8')
        for command in ('--init', '--save', '--restore', '--set', '--adjust'):
            self.assertNotIn('audio_volume.py" ' + command, runner)
        self.assertNotIn('audio_initial.json', runner)

    def test_pulse_route_requires_live_sink_and_both_armhf_pcm_opens(self):
        root = Path(__file__).resolve().parents[1] / '.temp'
        root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as temp:
            run = Path(temp)
            wrong, armhf = (run / name for name in ('arm64', 'armhf'))
            for directory, elf_class, machine in ((wrong, 2, 183), (armhf, 1, 40)):
                directory.mkdir()
                header = b'\x7fELF' + bytes((elf_class, 1, 1)) + bytes(9)
                (directory / 'libasound_module_pcm_pulse.so').write_bytes(
                    header + struct.pack('<HH', 3, machine))
            dirs = (wrong, armhf)
            config = run / 'alsa-pulse-verified.conf'
            socket = '/run/pulse/native'
            args = ('port', 'work', run, socket, dirs)
            default = dict(check='audio_native_default', status='ready')
            plughw = dict(check='audio_native_plughw', status='ready')
            with patch('audio_volume.pulse_sink_level') as level, patch('audio_native.native_events') as native:
                self.assertEqual(audio_volume.probe_pulse_route(*args[:-1], (wrong,)), ('plugin_missing', None))
                level.assert_not_called()
                level.return_value = None
                self.assertEqual(audio_volume.probe_pulse_route(*args), ('sink_unavailable', None))
                native.assert_not_called()
                self.assertFalse(config.exists())
                level.return_value = 0  # A live muted sink is still valid.
                native.return_value = [default, dict(plughw, status='missing')]
                self.assertEqual(audio_volume.probe_pulse_route(*args), ('probe_failed', None))
                self.assertFalse(config.exists())
                native.return_value = [dict(check='audio_native_armhf', status='timeout')]
                self.assertEqual(audio_volume.probe_pulse_route(*args), ('probe_timeout', None))
                self.assertFalse(config.exists())
                native.return_value = [default, plughw]
                self.assertEqual(audio_volume.probe_pulse_route(*args), ('ready', armhf))
                kwargs = native.call_args.kwargs
                self.assertEqual(kwargs['timeout'], 2)
                self.assertEqual(kwargs['probe_node'], 'plughw:0,0')
                self.assertEqual(kwargs['environ']['ALSA_CONFIG_PATH'], str(config))
                self.assertEqual(kwargs['environ']['ALSA_PLUGIN_DIR'], str(armhf))
                self.assertEqual(kwargs['environ']['PULSE_SERVER'], 'unix:' + socket)
                text = config.read_text()
                self.assertIn('pcm.!default', text)
                self.assertIn('pcm.!plughw', text)
                self.assertEqual(text.count('type pulse'), 2)
                self.assertNotIn('type hw', text)

    def test_rg35xxh_does_not_fall_back_to_hdmi_or_other_pcm(self):
        root = MagicMock()
        root.__truediv__.return_value.read_bytes.side_effect = (
            b' 0 [audiocodec ]: fixture\n 2 [ahubhdmi ]: HDMI\n',
            b'00-00: codec : capture 1\n00-01: codec : playback 1\n02-00: HDMI : playback 1\n',
        )
        with self.assertRaises(ValueError):
            audio_volume.rg35xxh_pcm_device(root)

    def test_r36s_uses_card_label_when_short_id_is_generic(self):
        root = Path(__file__).resolve().parents[1] / '.temp' / ('gain-card-test-' + uuid.uuid4().hex)
        root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, root)
        (root / 'cards').write_text(' 0 [Audio  ]: simple-card - rockchip,rk817-codec\n')
        (root / 'pcm').write_text('00-00: rk817 : rk817 : playback 1\n')
        self.assertEqual(audio_volume.r36s_pcm_device(root), (0, 0))

    def test_session_gain_log_only_accepts_bounded_levels(self):
        event = dict(event='session_probe', phase='launch', check='audio_session_gain', status='synced', level=0)
        self.assertIsNotNone(safe_log.validate_event(event))
        self.assertIsNotNone(safe_log.validate_event(dict(event, status='changed', level=100)))
        self.assertIsNone(safe_log.validate_event(dict(event, level=101)))
        self.assertIsNone(safe_log.validate_event(dict(event, status='muted')))

    @patch('subprocess.run')
    def test_get_system_volume_batocera_cli(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0, stdout='75\n')
        vol = audio_volume.get_system_volume()
        self.assertEqual(vol, 75)
        self.assertEqual(mock_run.call_args[0][0], ['batocera-audio', 'getSystemVolume'])

    @patch('subprocess.run')
    def test_get_system_volume_batocera_conf(self, mock_run):
        mock_run.side_effect = FileNotFoundError()
        with tempfile.TemporaryDirectory() as td:
            conf = Path(td) / 'batocera.conf'
            conf.write_text('audio.device=auto\naudio.volume=60\n')
            with patch('audio_volume.Path', side_effect=lambda p: conf if 'batocera.conf' in str(p) else Path(p)):
                vol = audio_volume.get_system_volume()
                self.assertEqual(vol, 60)

    @patch('subprocess.run')
    def test_get_system_volume_missing_returns_none(self, mock_run):
        mock_run.side_effect = FileNotFoundError()
        with patch('pathlib.Path.is_file', return_value=False):
            vol = audio_volume.get_system_volume()
            self.assertIsNone(vol)

    @patch('subprocess.run')
    def test_get_playback_controls_scontrols(self, mock_run):
        # Default card returns Headphone and Line Out
        scontrols_output = (
            "Simple mixer control 'Headphone',0\n"
            "Simple mixer control 'Line Out',0\n"
            "Simple mixer control 'Mic',0\n"
            "Simple mixer control 'Capture',0\n"
        )
        def run_side_effect(cmd, **kwargs):
            if cmd == ['amixer', 'scontrols']:
                return MagicMock(returncode=0, stdout=scontrols_output)
            return MagicMock(returncode=1, stdout='')

        mock_run.side_effect = run_side_effect
        controls = audio_volume.get_playback_controls(force_refresh=True)
        # Should contain Headphone and Line Out, NOT Mic or Capture
        control_names = [c[1] for c in controls]
        self.assertIn('Headphone', control_names)
        self.assertIn('Line Out', control_names)
        self.assertNotIn('Mic', control_names)
        self.assertNotIn('Capture', control_names)

    @patch('subprocess.run')
    def test_set_volume_pct_calls_amixer_and_batocera(self, mock_run):
        audio_volume._cached_controls = [([], 'Line Out', False), ([], 'Headphone', False)]
        mock_run.return_value = MagicMock(returncode=0)

        res = audio_volume.set_volume_pct(65)
        self.assertTrue(res)

        calls = [c[0][0] for c in mock_run.call_args_list]
        self.assertIn(['amixer', 'sset', 'Line Out', '65%', 'unmute'], calls)
        self.assertIn(['amixer', 'sset', 'Headphone', '65%', 'unmute'], calls)
        self.assertIn(['batocera-audio', 'setSystemVolume', '65'], calls)

    @patch('subprocess.run')
    def test_adjust_volume_calls_amixer_and_batocera(self, mock_run):
        audio_volume._cached_controls = [([], 'Line Out', False), ([], 'Headphone', False)]
        def run_side_effect(cmd, **kwargs):
            if cmd == ['batocera-audio', 'getSystemVolume']:
                return MagicMock(returncode=0, stdout='70\n')
            return MagicMock(returncode=0)

        mock_run.side_effect = run_side_effect
        res = audio_volume.adjust_volume(5)
        self.assertTrue(res)

        calls = [c[0][0] for c in mock_run.call_args_list]
        self.assertIn(['amixer', 'sset', 'Line Out', '5%+', 'unmute'], calls)
        self.assertIn(['amixer', 'sset', 'Headphone', '5%+', 'unmute'], calls)
        self.assertIn(['batocera-audio', 'setSystemVolume', '75'], calls)

    @patch('audio_volume.get_system_volume')
    @patch('audio_volume.set_volume_pct')
    def test_init_volume_synced(self, mock_set, mock_get):
        mock_get.return_value = 80
        res = audio_volume.init_volume()
        self.assertTrue(res)
        mock_set.assert_called_once_with(80)

    @patch('audio_volume.get_system_volume')
    @patch('audio_volume.set_volume_pct')
    def test_init_volume_preserved_when_no_system_volume(self, mock_set, mock_get):
        mock_get.return_value = None
        res = audio_volume.init_volume()
        self.assertFalse(res)
        mock_set.assert_not_called()

    def test_find_volume_devices(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ev0 = root / 'event0/device/capabilities'
            ev0.mkdir(parents=True)
            # EV_KEY = 1 (bit 1 = 0x2)
            (ev0 / 'ev').write_text('2\n')
            # KEY_VOLUMEUP = 115, KEY_VOLUMEDOWN = 114
            word_bits = struct.calcsize('@L') * 8
            words_count = (115 // word_bits) + 1
            words = [0] * words_count
            for bit in (114, 115):
                w_idx = bit // word_bits
                b_idx = bit % word_bits
                words[w_idx] |= (1 << b_idx)
            key_text = ' '.join(f'{w:x}' for w in reversed(words))
            (ev0 / 'key').write_text(f'{key_text}\n')

            devs = audio_volume.find_volume_devices(root=root)
            self.assertEqual(devs, ['/dev/input/event0'])

            # Test exclude_path
            devs_ex = audio_volume.find_volume_devices(root=root, exclude_path='/dev/input/event0')
            self.assertEqual(devs_ex, [])

    @patch('audio_volume.get_system_volume', return_value=60)
    @patch('audio_volume.get_playback_controls', return_value=[(['-c', '0'], 'Line Out', False)])
    @patch('subprocess.run')
    def test_save_and_restore_volume_state(self, mock_run, mock_get_controls, mock_get_vol):
        # mock amixer sget output
        mock_run.return_value = MagicMock(returncode=0, stdout="Simple mixer control 'Line Out',0\n  Front Left: Playback 25 [80%] [0.00dB] [on]\n")
        with tempfile.TemporaryDirectory() as td:
            save_path = Path(td) / 'audio_state.json'
            # Save
            res = audio_volume.save_volume_state(save_path)
            self.assertTrue(res)
            self.assertTrue(save_path.is_file())
            content = json.loads(save_path.read_text(encoding='utf-8'))
            self.assertEqual(content['system_volume'], 60)
            self.assertEqual(len(content['controls']), 1)
            self.assertEqual(content['controls'][0]['control'], 'Line Out')
            self.assertEqual(content['controls'][0]['value'], '80%')

            # Restore
            mock_run.reset_mock()
            mock_run.return_value = MagicMock(returncode=0)
            res_restore = audio_volume.restore_volume_state(save_path)
            self.assertTrue(res_restore)
            # File should be removed upon successful restore
            self.assertFalse(save_path.exists())
            calls = [c[0][0] for c in mock_run.call_args_list]
            self.assertIn(['batocera-audio', 'setSystemVolume', '60'], calls)
            self.assertIn(['amixer', '-c', '0', 'sset', 'Line Out', '80%', 'unmute'], calls)


if __name__ == '__main__':
    unittest.main()
