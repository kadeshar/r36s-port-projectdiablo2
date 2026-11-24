"""Static display contract and pinned companion; no Wine/game/ARM execution."""
import configparser
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / 'sdcard/ports/projectdiablo2'


class DisplayTests(unittest.TestCase):
    def test_borderless_downscale_and_mouse_for_production_profile(self):
        for renderer in ('gdi',):
            cfg = configparser.ConfigParser()
            cfg.read(PORT / ('defaults/ddraw-' + renderer + '.ini'))
            values = cfg['ddraw']
            self.assertEqual(values.getint('width'), 640)
            self.assertEqual(values.getint('height'), 480)
            for key in ('fullscreen', 'windowed', 'maintas', 'adjmouse', 'handlemouse'):
                self.assertTrue(values.getboolean(key), key)
            for key in ('boxing', 'border', 'resizable'):
                self.assertFalse(values.getboolean(key), key)
            self.assertEqual(values['inject_resolution'], '1024x768')
            self.assertEqual(values['renderer'], renderer)
            self.assertEqual(values.getint('savesettings'), 0)

    def test_game_logical_resolution_stays_1024(self):
        data = json.loads((PORT / 'defaults/SGD2FreeResolution.json').read_text())
        cfg = data['SlashGaming Diablo II Free Resolution']
        self.assertEqual(cfg['Main Menu Resolution'], '1024x768')
        self.assertIn('1024x768', cfg['Ingame Resolutions'])

    def test_wine_and_compositor_are_native_not_fake_downscalers(self):
        source = (PORT / 'scripts/weston-session.sh').read_text()
        self.assertIn('display_res="${PD2_DISPLAY_RESOLUTION:-640x480}"', source)
        self.assertIn('export CRUSTY_RESOLUTION="$display_res"', source)
        self.assertIn('weston_args=(-B drm --drm-device card0 --renderer=gl)', source)
        self.assertNotIn('WESTON_HEADLESS_', source)
        self.assertNotIn('-B headless', source)
        self.assertNotIn('CRUSTY_RESOLUTION=1024x768', source)
        game = (PORT / 'scripts/run-game.sh').read_text()
        desktop = next(line for line in game.splitlines() if 'Explorer\\\\Desktops' in line)
        self.assertIn('"$display_res"', desktop)
        self.assertIn('/desktop="PD2Native,$display_res"', game)
        self.assertNotIn('|| true', desktop)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Linux shell fixture')
    def test_universal_display_probe_and_visible_mode_fallback(self):
        # Run only display selection with synthetic sysfs/DT; no launcher.
        script = (PORT / 'private-launcher.sh').read_text()
        start = script.index('_pd2_knulli_rg35xxh()')
        end = script.index('\ntrap pd2_port_cleanup EXIT', start)
        selector = (script[start:end].replace('/sys/class/', './')
                    .replace('/proc/device-tree/compatible', './compatible'))
        scratch = ROOT / '.temp'
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = Path(tmp)
            fb = root / 'graphics/fb0/virtual_size'
            fb.parent.mkdir(parents=True)
            fb.write_text('640,960\n')
            drm = root / 'drm/card0-HDMI-A-1'
            drm.mkdir(parents=True)
            (drm / 'modes').write_text('1280x720\n')
            probe = root / 'sdl_resolution.aarch64'
            for cfw, model, dt, override, command, probe_status, status, size in (
                ('knulli', 'RG35XX-H', b'', '', 'echo "Current Display Resolution: 640x480"',
                 'ready', 'portmaster', (640, 480)),
                ('knulli', 'RG35XX-H', b'', '', 'echo "640 480"', 'ready', 'portmaster', (640, 480)),
                ('knulli', 'Other model', b'', '', 'echo "640x960"', 'ready', 'portmaster', (640, 960)),
                ('knulli', 'RG35XX-H', b'', '', 'exit 1', 'unavailable', 'fb', (640, 480)),
                ('knulli', 'R36S', b'', '', 'trap "" TERM; exec sleep 30',
                 'timeout', 'fb', (640, 480)),
                ('knulli', 'Unknown', b'anbernic,rg35xx-h\0allwinner,sun50i-h700\0', '',
                 '', 'missing', 'fb', (640, 480)),
                ('knulli', 'Unknown', b'', '', '', 'missing', 'fb', (800, 600)),
                ('knulli', 'Unknown', b'', '', '', 'missing', 'default', (640, 480)),
                ('knulli', 'R36S', b'', '', 'echo 640x480', 'ready', 'portmaster', (640, 480)),
                ('dArkOSRE', 'R36S', b'', '', 'echo 640x480', 'ready', 'portmaster', (640, 480)),
                ('dArkOSRE', 'R36S', b'', '', 'trap "" TERM; exec sleep 30', 'timeout', 'fb', (640, 480)),
                ('knulli', 'RG35XX-H', b'', '640x960', 'echo 640x480', 'override', 'override', (640, 960)),
                ('knulli', 'RG35XX-H', b'', '', 'echo "garbage"', 'invalid', 'drm', (1280, 720)),
            ):
                with self.subTest(cfw=cfw, model=model, override=override, probe=probe_status, status=status):
                    (root / 'compatible').write_bytes(dt)
                    probe.unlink(missing_ok=True)
                    if command:
                        driver = 'kmsdrm' if cfw == 'knulli' else 'fixture'
                        probe.write_text('#!/bin/bash\n'
                                         f'[[ $SDL_VIDEODRIVER == {driver} && '
                                         '$SDL_KMSDRM_REQUIRE_DRM_MASTER == 0 ]] || exit 1\n' + command + '\n')
                        probe.chmod(0o755)
                    (drm / 'status').write_text('connected\n' if status == 'drm' else 'disconnected\n')
                    mode, modes = fb.parent / 'mode', fb.parent / 'modes'
                    mode.write_text('U:640x480p-60\n')
                    modes.write_text('U:800x600p-60\n')
                    if size == (800, 600) or status == 'default':
                        mode.unlink()
                    if status == 'default':
                        modes.unlink()
                    result = subprocess.run(
                        ['bash', '-c', 'CFW_NAME=$1 DEVICE_NAME=$2 _pd2_caller_display_res=$3\n'
                         'controlfolder=.\nnow_ms() { date +%s%3N; }\n'
                         'export SDL_VIDEODRIVER=fixture DISPLAY_WIDTH=640 DISPLAY_HEIGHT=960\n' + selector,
                         'fixture', cfw, model, override],
                        cwd=root, capture_output=True, text=True, check=True, timeout=6)
                    events = [json.loads(line.removeprefix('PD2_EVENT ')) for line in result.stdout.splitlines()]
                    self.assertEqual(events.pop(), dict(event='session_probe', phase='preflight',
                                                       check='display_resolution', status=status,
                                                       width=size[0], height=size[1]))
                    probe_event, = events
                    if probe_status != 'override':
                        duration = probe_event.pop('duration_ms')
                        self.assertGreaterEqual(duration, 0)
                        if probe_status == 'timeout':
                            self.assertGreaterEqual(duration, 2000)
                        elif probe_status == 'missing':
                            self.assertEqual(duration, 0)
                    self.assertEqual(probe_event, dict(event='session_probe', phase='preflight',
                                                       check='display_portmaster', status=probe_status))

    def test_bundled_companion_is_pinned_x86_and_not_imported_asset(self):
        layout_spec = importlib.util.spec_from_file_location('pd2_layout', PORT / 'scripts/layout.py')
        layout = importlib.util.module_from_spec(layout_spec)
        layout_spec.loader.exec_module(layout)
        build_spec = importlib.util.spec_from_file_location('cnc_ddraw_build', ROOT / 'tools/cnc_ddraw_build.py')
        cnc_build = importlib.util.module_from_spec(build_spec)
        build_spec.loader.exec_module(cnc_build)
        companion = PORT / 'compat/cnc-ddraw'
        metadata = json.loads((companion / 'manifest.json').read_text())
        dll = (companion / 'ddraw.dll').read_bytes()
        self.assertEqual(metadata['version'], layout.CNC_DDRAW_VERSION)
        self.assertEqual(metadata['upstream']['source_sha256'], cnc_build.SOURCE_SHA)
        self.assertEqual(len(dll), layout.CNC_DDRAW_SIZE)
        self.assertEqual(metadata['size'], layout.CNC_DDRAW_SIZE)
        self.assertEqual(hashlib.sha256(dll).hexdigest(), layout.CNC_DDRAW_SHA256)
        self.assertEqual(metadata['sha256'], layout.CNC_DDRAW_SHA256)
        for name, digest in metadata['build']['inputs_sha256'].items():
            self.assertEqual(hashlib.sha256((ROOT / 'tools' / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(
            hashlib.sha256((companion / 'source.patch').read_bytes()).hexdigest(),
            metadata['build']['source_patch_sha256'],
        )
        pe = struct.unpack_from('<I', dll, 60)[0]
        self.assertEqual(dll[:2], b'MZ')
        self.assertEqual(dll[pe:pe+4], b'PE\0\0')
        self.assertEqual(struct.unpack_from('<H', dll, pe+4)[0], 0x14c)
        # The approved companion is a separate distributable, not replacement data.
        original = PORT / 'gamedata/Diablo II/ProjectD2/ddraw.dll'
        if original.exists():
            self.assertNotEqual(hashlib.sha256(original.read_bytes()).hexdigest(), layout.CNC_DDRAW_SHA256)

    def test_cnc_ddraw_and_present_renderer_share_scaler_header(self):
        cnc_manifest = json.loads((PORT / 'compat/cnc-ddraw/manifest.json').read_text())
        pres_manifest = json.loads((PORT / 'compat/present-renderer/manifest.json').read_text())
        hdr_sha = hashlib.sha256((ROOT / 'tools/pd2_gdi_scaler.h').read_bytes()).hexdigest()
        self.assertEqual(cnc_manifest['build']['inputs_sha256']['pd2_gdi_scaler.h'], hdr_sha)
        self.assertEqual(pres_manifest['build']['inputs_sha256']['pd2_gdi_scaler.h'], hdr_sha)


if __name__ == '__main__':
    unittest.main()
