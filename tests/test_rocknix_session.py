import contextlib
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / 'sdcard/ports/projectdiablo2'
sys.path[:0] = [str(PORT / 'storage-tools'), str(PORT / 'scripts')]

import rocknix_session as session
import start_menu


class RocknixSessionTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT / '.temp'
        scratch.mkdir(exist_ok=True)
        directory = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)

    def test_write_game_file_replaces_only_the_staged_link(self):
        source = self.work / 'original'
        source.write_bytes(b'original')
        target = self.work / 'staged'
        try:
            target.symlink_to(source)
        except OSError as error:
            self.skipTest(f'Symlinks unavailable: {error}')
        session.write_game_file(target, b'new', replace_link=True)
        self.assertFalse(target.is_symlink())
        self.assertEqual(target.read_bytes(), b'new')
        self.assertEqual(source.read_bytes(), b'original')

    def test_language_prefers_mod_and_falls_back_to_base_on_repeat(self):
        data, base = self.work / 'data', self.work / 'base'
        for directory in (data, base):
            (directory / 'ProjectD2').mkdir(parents=True)
        (data / 'd2.lng').write_bytes(b'base language')
        mod_language = data / 'ProjectD2/D2.LNG'
        mod_language.write_bytes(b'mod language')
        with contextlib.redirect_stdout(io.StringIO()):
            session.stage_language(data, base, True)
            self.assertEqual((base / 'ProjectD2/D2.LNG').read_bytes(), b'mod language')
            mod_language.unlink()
            session.stage_language(data, base, True)
        self.assertEqual((base / 'ProjectD2/D2.LNG').read_bytes(), b'base language')
        self.assertEqual((base / 'D2.LNG').read_bytes(), b'base language')

    def test_missing_resolution_dll_has_actionable_error(self):
        with self.assertRaisesRegex(session.StorageError, 'sgd2freeres.dll'):
            session.install_patched_asset(self.work, self.work, 'sgd2freeres.dll', bytes)

    def test_registry_preserves_trailing_save_path_and_audio(self):
        data = session.registry_data(r'C:\Diablo II\ProjectD2\Game.exe', 'pulse').decode('ascii')
        self.assertIn(r'"Save Path"="C:\\Diablo II\\ProjectD2\\Save\\"' + '\r\n', data)
        self.assertIn('"Audio"="pulse"\r\n', data)
        self.assertIn('"DisableUdevd"=dword:00000001\r\n', data)

    def test_edition_flags_match_standard_runner(self):
        self.assertEqual(session.game_flags('pd2'), ('-ddraw',))
        self.assertEqual(session.game_flags('vanilla'), ('-direct',))
        self.assertEqual(session.game_flags('vanilla114'), ('-w', '-direct'))

    def test_stick_normalization_does_not_change_raw_calibration_event(self):
        decoder = start_menu.KeyDecoder({}, stick_ranges={0: (-512, 512)})
        self.assertEqual(decoder.feed(start_menu.EVENT.pack(0, 0, 3, 0, -400)), ['left'])
        self.assertEqual(decoder.last_raw, [(3, 0, -400)])

    @unittest.skipIf(os.name != 'posix', 'evdev requires a POSIX host')
    def test_button_only_rocknix_pad_is_a_candidate(self):
        import xbox_mapper as mapper

        node = self.work / 'event3'
        keys = sum(1 << code for code in (0x130, 0x131, 0x133, 0x134, 0x13a, 0x13b))
        responses = {
            mapper.evread(2, 8): struct.pack('@4H', 0x19, 1, 0x0aa2, 0x100),
            mapper.evread(6, 128): b'r33s_joypad\0',
            mapper.evread(0x21, 96): keys.to_bytes(96, 'little'),
        }

        def ioctl(_fd, request, _buffer):
            if request == mapper.evread(0x23, 8):
                raise OSError('no axes')
            return responses[request]

        with mock.patch.object(Path, 'glob', return_value=iter([node])), \
                mock.patch.object(mapper.os, 'open', return_value=42), \
                mock.patch.object(mapper.os, 'close'), \
                mock.patch.object(mapper.fcntl, 'ioctl', side_effect=ioctl):
            self.assertEqual(mapper.rocknix_devices(),
                             [(str(node), 'r33s_joypad', 1, 0x0aa2, keys, 0)])

    def test_edition_change_restores_its_own_resolution(self):
        import layout

        options = self.work / 'game-options.json'
        options.write_text('{"pd2":"1024x768","vanilla114":"native"}')
        with mock.patch.object(layout, 'detect_available_editions', return_value=('pd2', 'vanilla114')), \
                mock.patch.dict(os.environ, {'PD2_START_MENU': '1'}, clear=True), \
                mock.patch.object(session.subprocess, 'run', return_value=subprocess.CompletedProcess(
                    [], 0, 'default default default vanilla114\n')) as menu, \
                contextlib.redirect_stdout(io.StringIO()):
            result = session.select_edition(PORT, self.work, self.work, self.work, ':1', self.work / 'xauthority')
        self.assertEqual(result, ('vanilla114', '0', '800x600', 'default'))
        self.assertEqual(menu.call_args.kwargs['env']['PD2_MENU_RES_PD2'], '1024x768')
        self.assertEqual(menu.call_args.kwargs['env']['PD2_MENU_RES_VANILLA114'], '800x600')
