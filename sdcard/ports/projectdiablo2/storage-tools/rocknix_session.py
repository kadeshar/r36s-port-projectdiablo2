"""ROCKNIX display compatibility path for the normal Ports entry."""

from contextlib import ExitStack
import json
import os
from hashlib import sha256
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import time

from storage_common import StorageError, ensure_state_image, no_links, regular


def checked(*args, **kwargs):
    result = subprocess.run([str(arg) for arg in args], **kwargs)
    if result.returncode:
        raise StorageError(f'{args[0]} exited with status {result.returncode}')


def mount(stack, target, *args):
    target.mkdir()
    checked('mount', *args, target)
    stack.callback(checked, 'umount', target)
    return target


def parent_socket():
    name = Path(os.environ.get('WAYLAND_DISPLAY') or 'wayland-1')
    directory = Path(os.environ.get('XDG_RUNTIME_DIR') or '/var/run/0-runtime-dir')
    endpoint = (directory / name).resolve(strict=True)
    if endpoint.is_relative_to('/tmp') or not endpoint.is_socket():
        raise StorageError('ROCKNIX parent Wayland socket unavailable')
    return endpoint


def stop_group(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def start_weston(stack, work, runtime, parent, account):
    libs = runtime / 'lib_aarch64'
    modules = libs / 'libweston-14'
    wayland = work / 'wayland'
    wayland.mkdir(mode=0o700)
    authority = work / 'xauthority'
    wrapper = work / 'Xwayland'
    wrapper.write_text(
        f'#!/bin/sh\nunset LD_PRELOAD\nexec "{runtime}/bin/Xwayland" "$@" '
        f'-shm -auth "{authority}" -fp built-ins\n', encoding='ascii')
    wrapper.chmod(0o700)
    config = work / 'weston.ini'
    config.write_text(
        f'[core]\nxwayland=true\n[xwayland]\npath={wrapper}\n'
        '[output]\nname=wayland-fullscreen\napp-ids=game.exe,Game.exe\n'
        'x11-wm-class=game.exe,Game.exe,wine,Wine\nx11-wm-name=Diablo II,Project Diablo 2\n',
        encoding='ascii')
    env = {
        'PATH': f'{runtime}/bin:{os.defpath}', 'HOME': '/',
        'XDG_RUNTIME_DIR': str(wayland),
        'WESTON_HEADLESS_WIDTH': '640', 'WESTON_HEADLESS_HEIGHT': '480',
        'LD_LIBRARY_PATH': f'{libs}:{libs}/extra_wayland',
        'LD_PRELOAD': str(libs / 'extra_wayland/libwayland-egl.so.1'),
        'XWAYLAND_LD_LIBRARY_PATH': f'{libs}/graphics/mesa_x11_stub:{libs}',
        'FONTCONFIG_PATH': str(runtime / 'fonts'),
        'FONTCONFIG_FILE': str(runtime / 'fonts/fonts.conf'),
        'XKB_CONFIG_ROOT': str(runtime / 'share/xkb'),
        'WESTON_DATA_DIR': str(runtime / 'data'),
        'WESTON_LIBEXEC_DIR': str(runtime / 'libexec'),
        'WESTON_MODULE_MAP': (f'wayland-backend.so={modules}/wayland-backend.so;'
                              f'kiosk-shell.so={libs}/weston/kiosk-shell.so;'
                              f'xwayland.so={modules}/xwayland.so;'),
    }
    logfile = work / 'weston.log'
    with logfile.open('wb') as output:
        process = subprocess.Popen(
            [str(runtime / 'wp_weston'), '-B', 'wayland', '--renderer=pixman',
             f'--display={parent}', '--fullscreen', '--shell=kiosk-shell.so',
             '-S', 'wayland-pd2', '-i0', '--xwayland', '-c', str(config)],
            env=env, cwd=runtime, stdout=output, stderr=subprocess.STDOUT,
            start_new_session=True)
    stack.callback(report_weston, logfile)
    stack.callback(stop_group, process)
    deadline = time.monotonic() + 15
    while process.poll() is None and time.monotonic() < deadline:
        with logfile.open('rb') as source:
            match = re.search(rb'xserver listening on display :([0-9]{1,4})\b', source.read(65536))
        if match:
            number = match[1]
            endpoint = Path('/tmp/.X11-unix') / ('X' + number.decode('ascii'))
            if not stat.S_ISSOCK(endpoint.lstat().st_mode):
                raise StorageError('Private X11 endpoint is not a socket')
            with authority.open('xb') as stream:
                stream.write(b'\xff\xff' + b''.join(struct.pack('>H', len(field)) + field
                             for field in (b'', number, b'MIT-MAGIC-COOKIE-1', secrets.token_bytes(16))))
            authority.chmod(0o600)
            os.chown(authority, account.pw_uid, account.pw_gid)
            os.chown(endpoint, 0, account.pw_gid)
            endpoint.chmod(0o660)
            return ':' + number.decode('ascii'), authority
        time.sleep(0.1)
    raise StorageError('Nested Weston did not start Xwayland')


def report_weston(path):
    with path.open('rb') as source:
        source.seek(max(0, path.stat().st_size - 8192))
        print(source.read(8192).decode('utf-8', 'replace'), flush=True)


def stage_assets(source, drive, edition, overlay, resolution, loot_filter):
    data = source / 'gamedata/Diablo II'
    base = drive / 'Diablo II'
    mod = base / 'ProjectD2'
    is_pd2 = edition == 'pd2'
    game_dir = mod if is_pd2 else base
    for directory in (drive, base, game_dir, game_dir / 'Save'):
        no_links(directory)
        directory.mkdir(exist_ok=True)
    required = ('ProjectD2/Game.exe', 'ProjectD2/ProjectDiablo.dll', 'ProjectD2/pd2data.mpq',
                'ProjectD2/pd2monchars.mpq') if is_pd2 else ('Game.exe',)
    for name in ('d2data.mpq', 'd2exp.mpq', 'd2char.mpq', *required):
        regular(data / name)
    directories = [(data, base)]
    if is_pd2:
        directories.append((data / 'ProjectD2', mod))
    for origin, destination in directories:
        for asset in origin.iterdir():
            if asset.suffix.lower() not in {'.dll', '.exe', '.mpq', '.lng', '.key'}:
                continue
            if asset.name.lower() in {'ddraw.dll', 'dsound.dll', 'dsoal-aldrv.dll', 'd2.lng'}:
                continue
            regular(asset)
            if not os.access(asset, os.R_OK):
                raise StorageError(f'Game asset unreadable: {asset.name}')
            link = destination / asset.name
            if link.is_symlink():
                link.unlink()
            elif destination == mod and asset.name.lower() in ('sgd2freeres.dll', 'projectdiablo.dll'):
                link.unlink(missing_ok=True)
            link.symlink_to(asset)
    stage_language(data, base, is_pd2)
    configs = ('ProjectDiablo.cfg', 'ProjectDiablo.json', 'BH.json',
               'SGD2FreeResolution.json') if is_pd2 else ()
    for name in configs:
        target = no_links(game_dir / ('ddraw.ini' if name.startswith('ddraw-gdi') else name))
        if not target.exists():
            shutil.copyfile(regular(source / 'defaults' / name), target)
    if is_pd2:
        installer = regular(source / 'runtime/vc_redist.x86.exe')
        target = no_links(drive / installer.name)
        if not target.is_file() or target.stat().st_size != installer.stat().st_size:
            shutil.copyfile(installer, target)
    sys.path.insert(0, str(source / 'scripts'))
    try:
        from audio_dsoal import payload
        from layout import (display_ini, filter_content, input_config, mirror_tree,
                            sgd2_640_bytes, sgd2_800_bytes, sgd2_1024_bytes)
        from native_cast import native_cast_bytes, source_spec
        from present_renderer import _renderer
        if not is_pd2:
            loose_assets = no_links(data / 'data')
            if loose_assets.is_dir():
                mirror_tree(loose_assets, base / 'data')
        template = 'ddraw-gdi.ini' if is_pd2 else 'ddraw-gdi-vanilla.ini'
        viewport = '1068x600' if resolution == 'native' else resolution
        keys = {'width': '640', 'height': '480', 'renderer': 'gdi', 'shader': 'Nearest neighbor',
                'maxfps': '30', 'minfps': '0', 'vsync': 'false', 'singlecpu': 'false',
                'maxgameticks': '-1', 'inject_resolution': viewport}
        if not is_pd2:
            keys['fake_mode'] = viewport + 'x16'
        write_game_file(game_dir / 'ddraw.ini',
                        display_ini(regular(source / 'defaults' / template).read_bytes(), keys))
        renderer = (_renderer(source / 'compat/present-renderer/ddraw.dll') if overlay != '0'
                    else regular(source / 'compat/cnc-ddraw/ddraw.dll').read_bytes())
        write_game_file(game_dir / 'ddraw.dll', renderer)
        no_links(game_dir / 'pd2-present.jsonl').unlink(missing_ok=True)
        for name, contents in payload(source).items():
            write_game_file(game_dir / name, contents)
        if is_pd2:
            patch = {'640x480': sgd2_640_bytes, '800x600': sgd2_800_bytes,
                     '1024x768': sgd2_1024_bytes}.get(resolution)
            if patch:
                install_patched_asset(data / 'ProjectD2', mod, 'sgd2freeres.dll', patch)
            if resolution == '640x480':
                install_patched_asset(data / 'ProjectD2', mod, 'projectdiablo.dll',
                                      lambda content: native_cast_bytes(content) if source_spec(content) else content)
            filter_file = (source / 'defaults/default.filter' if loot_filter == 'default'
                           else source / 'filters' / loot_filter)
            write_game_file(mod / 'default.filter', filter_content(filter_file))
            settings = regular(game_dir / 'ProjectDiablo.json')
            write_game_file(settings, input_config(settings.read_bytes(), 'native'))
    finally:
        sys.path.pop(0)


def stage_language(data, base, is_pd2):
    def find(directory):
        return next((entry for entry in directory.iterdir() if entry.name.casefold() == 'd2.lng'), None)

    base_language = find(data)
    if base_language is None:
        raise StorageError('Required game language file missing: Diablo II/D2.LNG')
    languages = [(base, base_language)]
    if is_pd2:
        languages.append((base / 'ProjectD2', find(data / 'ProjectD2') or base_language))
    for target, source in languages:
        content = regular(source).read_bytes()
        if not content:
            raise StorageError('Required game language file is empty: D2.LNG')
        # Replace old session-dependent symlinks with regular prefix files.
        write_game_file(target / 'D2.LNG', content, replace_link=True)
        if (target / 'd2.lng').is_symlink():
            (target / 'd2.lng').unlink()
    print('ROCKNIX game assets: D2.LNG staged in ' + ('base and ProjectD2' if is_pd2 else 'base'), flush=True)


def install_patched_asset(source, target, name, patch):
    matches = [asset for asset in source.iterdir() if asset.name.casefold() == name]
    if len(matches) != 1:
        raise StorageError(f'Required PD2 asset missing or ambiguous: {name}')
    path = matches[0]
    write_game_file(target / path.name, patch(regular(path).read_bytes()), replace_link=True)


def write_game_file(target, data, replace_link=False):
    no_links(target.parent if replace_link else target)
    if not target.is_symlink() and target.is_file() and target.stat().st_size == len(data) and target.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.pd2-', delete=False) as stream:
        pending = Path(stream.name)
        stream.write(data)
    try:
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)


def select_edition(port, state, source, work, display, authority):
    scripts = port / 'scripts'
    data = source / 'gamedata/Diablo II'
    sys.path.insert(0, str(scripts))
    try:
        from layout import detect_available_editions
        available = detect_available_editions(data)
    finally:
        sys.path.pop(0)
    if not available:
        raise StorageError('No playable Diablo II or Project Diablo 2 edition found')
    settings = no_links(port / 'config/settings.json')
    legacy = json.loads(settings.read_text(encoding='utf-8')) if settings.is_file() else {}
    remembered = no_links(state / 'edition')
    overlay_path = no_links(state / 'perf-overlay')
    known_levels = ('0', '1', '2', '3', '4')
    if overlay_path.is_file():
        overlay = overlay_path.read_text(encoding='ascii').strip()
    else:
        overlay = str(legacy.get('perf_overlay', '0'))
    if overlay not in known_levels:
        overlay = '0'
    requested = os.environ.get('PD2_EDITION')
    if requested and requested not in available:
        raise StorageError('Requested game edition is unavailable')
    selected = requested
    if not selected and remembered.is_file():
        selected = remembered.read_text(encoding='ascii').strip()
    if selected not in available:
        selected = legacy.get('edition')
    if selected not in available:
        selected = available[0]
    options_path = no_links(state / 'game-options.json')
    saved = json.loads(options_path.read_text(encoding='utf-8')) if options_path.is_file() else {}
    resolutions = ('640x480', '800x600', '1024x768', 'native')
    def resolution_for(edition):
        value = saved.get(edition, legacy.get('game_resolution') if legacy.get('edition', 'pd2') == edition else None)
        supported = resolutions if edition == 'pd2' else resolutions[:2]
        return value if value in supported else ('800x600' if edition == 'vanilla114' else '640x480')

    sys.path.insert(0, str(scripts))
    try:
        from layout import filter_listing
        filters = ('default', *filter_listing(port))
    finally:
        sys.path.pop(0)
    loot = saved.get('loot_filter', legacy.get('loot_filter', 'default'))
    if loot not in filters:
        loot = 'default'
    resolution = resolution_for(selected)
    if os.environ.get('PD2_START_MENU', '1') != '0':
        env = dict(os.environ, PD2_RUN=str(work), PD2_PORT=str(state), PD2_DATA=str(data),
                   PD2_EDITION=selected, PD2_FPS=overlay, PD2_ROCKNIX='1', DISPLAY=display, XAUTHORITY=str(authority),
                   PD2_GAME_RESOLUTION=resolution, PD2_LOOT_FILTER=loot, PD2_FILTER_PORT=str(port),
                   PD2_XAUTHORITY=str(authority), PD2_X11_DISPLAY_NUMBER=display[1:])
        env.update({'PD2_MENU_RES_' + edition.upper(): resolution_for(edition) for edition in available})
        menu = subprocess.run([sys.executable, '-B', str(regular(scripts / 'start_menu.py'))],
                              cwd='/', env=env, stdout=subprocess.PIPE, text=True)
        if menu.returncode == 10:
            return None
        options = menu.stdout.strip().split()
        if (menu.returncode or len(options) != 4 or options[3] not in available
                or options[0] not in (*resolutions, 'default')
                or options[1] not in (*known_levels, 'default') or options[2] not in filters):
            raise StorageError('ROCKNIX start menu failed to return an available edition')
        selected = options[3]
        resolution = options[0] if options[0] != 'default' else resolution_for(selected)
        if selected != 'pd2' and resolution not in resolutions[:2]:
            resolution = resolution_for(selected)
        if selected == 'pd2':
            loot = options[2]
        saved.update({selected: resolution, 'loot_filter': loot})
        write_game_file(options_path, (json.dumps(saved) + '\n').encode('utf-8'))
        remembered.write_text(selected + '\n', encoding='ascii')
        if options[1] != 'default':
            overlay = options[1]
            write_game_file(overlay_path, (overlay + '\n').encode('ascii'))
    print(f'ROCKNIX selected edition: {selected}', flush=True)
    print(f'ROCKNIX performance overlay: {overlay}', flush=True)
    print(f'ROCKNIX game resolution: {resolution}', flush=True)
    return selected, overlay, resolution, loot


def virtual_events():
    devices = set()
    for event in Path('/sys/devices/virtual/input').glob('input*/event*'):
        try:
            name = (event.parent / 'name').read_text().strip()
            if name == 'Microsoft X-Box 360 pad' and re.fullmatch(r'event\d+', event.name):
                devices.add(Path('/dev/input') / event.name)
        except OSError:
            continue
    return devices


def start_controller(stack, port, work, state, display, authority, account, edition):
    existing = virtual_events()
    env = dict(os.environ, PD2_PORT=str(state), DISPLAY=display, XAUTHORITY=str(authority),
               PD2_XAUTHORITY=str(authority), PD2_RUN=str(work), PD2_ROCKNIX='1',
               PD2_X11_DISPLAY_NUMBER=display[1:],
               PD2_ROCKNIX_INPUT_LOG='1',
               PD2_MAPPER_BACK_ESCAPE='0' if edition == 'pd2' else '1')
    process = subprocess.Popen([sys.executable, '-B', str(regular(port / 'scripts/xbox_mapper.py'))],
                               cwd='/', env=env, start_new_session=True)
    stack.callback(stop_group, process)
    deadline = time.monotonic() + 3
    while process.poll() is None and time.monotonic() < deadline:
        for endpoint in sorted(virtual_events() - existing):
            try:
                info = endpoint.lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISCHR(info.st_mode) or os.major(info.st_rdev) != 13:
                continue
            directory = mount(stack, work / 'controller', '-t', 'tmpfs', '-o',
                              'size=64k,mode=0711,nosuid,dev', 'tmpfs')
            node = directory / endpoint.name
            os.mknod(node, stat.S_IFCHR | 0o600, info.st_rdev)
            os.chown(node, account.pw_uid, account.pw_gid)
            checked('mount', '--bind', node, endpoint)
            stack.callback(checked, 'umount', endpoint)
            print('ROCKNIX controller: virtual Xbox event available to Wine', flush=True)
            return
        time.sleep(0.1)
    print('ROCKNIX controller: no virtual Xbox event; check mapper detection and /dev/uinput', flush=True)


def audio_route(env, identity):
    pactl = shutil.which('pactl')
    if pactl:
        sockets = (Path('/run/pulse/native'), Path('/run/0-runtime-dir/pulse/native'))
        servers = [('unix:' + str(socket), 'Unix socket') for socket in sockets if socket.is_socket()]
        # ROCKNIX ships an explicitly enabled loopback-only Pulse endpoint
        # for clients that cannot reach the root-owned runtime directory.
        servers.append(('tcp:127.0.0.1:4713', 'ROCKNIX PipeWire loopback'))
        for server, description in servers:
            candidate = dict(env, PULSE_SERVER=server)
            try:
                result = subprocess.run([pactl, 'get-default-sink'], env=candidate, cwd='/',
                                        capture_output=True, timeout=2, **identity)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if result.returncode == 0 and result.stdout.strip():
                env['PULSE_SERVER'] = server
                print(f'ROCKNIX audio: firmware Pulse sink accessible via {description}', flush=True)
                return 'pulse'
            print(f'ROCKNIX audio: Pulse probe did not find a sink via {description}', flush=True)
    print('ROCKNIX audio: firmware Pulse sink unavailable to Wine user; trying Wine ALSA default', flush=True)
    return 'alsa'


def registry_data(game, audio):
    directory = game.rsplit('\\', 1)[0]
    def string(text):
        return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'

    values = [('InstallPath', r'C:\Diablo II'), ('GamePath', game), ('Save Path', directory + '\\Save\\')]
    lines = ['Windows Registry Editor Version 5.00', '',
             r'[HKEY_CURRENT_USER\Software\Blizzard Entertainment\Diablo II]']
    lines.extend(f'"{name}"={string(value)}' for name, value in values)
    lines.extend(('', r'[HKEY_CURRENT_USER\Software\Wine\Drivers]', f'"Audio"="{audio}"',
                  '', r'[HKEY_LOCAL_MACHINE\System\CurrentControlSet\Services\winebus]',
                  '"Enable SDL"=dword:00000000', '"DisableInput"=dword:00000000',
                  '"DisableUdevd"=dword:00000001', ''))
    return '\r\n'.join(lines).encode('ascii')


def run_game(work, weston, wine, state, source, display, authority, account, edition, overlay, resolution, loot):
    home = no_links(state / ('home-' + edition))
    home.mkdir(mode=0o700, exist_ok=True)
    os.chown(home, account.pw_uid, account.pw_gid)
    prefix = home / 'prefix'
    identity = dict(user=account.pw_uid, group=account.pw_gid, extra_groups=[])
    box = work / 'box86'
    shutil.copyfile(regular(source / 'runtime/box86'), box)
    box.chmod(0o755)
    for name in ('wine', 'wineserver'):
        script = work / f'box86-{name}'
        script.write_text(f'#!/bin/sh\nexec "{box}" "{wine}/bin/{name}" "$@"\n', encoding='ascii')
        script.chmod(0o755)
    arm = weston / 'lib_armhf'
    env = {
        'PATH': os.defpath, 'HOME': str(home), 'USER': account.pw_name,
        'DISPLAY': display, 'XAUTHORITY': str(authority),
        'LD_LIBRARY_PATH': f'{arm}/extra_wayland:{arm}:/usr/lib32:/lib/arm-linux-gnueabihf',
        'WINEPREFIX': str(prefix), 'WINEARCH': 'win32', 'WINEDEBUG': 'err+all',
        'WINEDLLOVERRIDES': 'ddraw=n,b;mscoree=;mshtml=;winemenubuilder=;winegstreamer=',
        'WINESERVER': str(work / 'box86-wineserver'), 'WINELOADER': str(work / 'box86-wine'),
        'FONTCONFIG_FILE': str(weston / 'fonts/fonts.conf'), 'FONTCONFIG_PATH': str(weston / 'fonts'),
        'SDL_AUDIODRIVER': 'dummy', 'ALSOFT_DRIVERS': 'winmm',
        'BOX86_LOG': '0', 'BOX86_NORCFILES': '1', 'BOX86_ALLOWMISSINGLIBS': '1',
        'BOX86_DYNAREC': '1', 'BOX86_DYNAREC_BIGBLOCK': '2',
        'BOX86_DYNAREC_SAFEFLAGS': '1', 'BOX86_DYNAREC_CALLRET': '0',
    }

    def command(name, *args, timeout, cwd='/'):
        result = subprocess.run([str(work / f'box86-{name}'), *args], cwd=cwd,
                                env=env, timeout=timeout, **identity)
        return result.returncode

    def require(name, *args, timeout, accepted=(0,)):
        status = command(name, *args, timeout=timeout)
        if status not in accepted:
            raise StorageError(f'ROCKNIX Wine setup failed: {args[0]} exited {status}')

    print(f'ROCKNIX nested Wayland ready; Wine UID {account.pw_uid}', flush=True)
    try:
        stamp = no_links(home / '.rocknix-registry')
        if not (prefix / 'system.reg').is_file():
            stamp.unlink(missing_ok=True)
            print('Initializing the separate ROCKNIX Wine prefix', flush=True)
            require('wine', 'wineboot.exe', '-u', timeout=300)
            require('wineserver', '-w', timeout=120)
        drive = prefix / 'drive_c'
        checked(sys.executable, '-B', __file__, '--stage', source, drive, edition, overlay, resolution, loot,
                cwd='/', env={'PATH': os.defpath}, timeout=35, **identity)
        audio = audio_route(env, identity)
        vc = tuple(drive / 'windows/system32' / name for name in ('msvcp140.dll', 'vcruntime140.dll'))
        # Wine can ship built-in DLLs under these names; record native setup explicitly.
        marker = no_links(home / '.pd2-vc-ready')
        if edition == 'pd2' and (not marker.is_file() or not all(path.is_file() for path in vc)):
            print('Installing Visual C++ into the ROCKNIX prefix', flush=True)
            require('wine', r'C:\vc_redist.x86.exe', '/install', '/quiet', '/norestart',
                    timeout=480, accepted=(0, 194))
            require('wineserver', '-w', timeout=120)
            if not all(path.is_file() for path in vc):
                raise StorageError('Visual C++ x86 DLLs missing after installation')
            checked(sys.executable, '-c', 'from pathlib import Path; import sys; Path(sys.argv[1]).touch()',
                    marker, cwd='/', timeout=5, **identity)
        game_dir = drive / ('Diablo II/ProjectD2' if edition == 'pd2' else 'Diablo II')
        windows_dir = r'C:\Diablo II\ProjectD2' if edition == 'pd2' else r'C:\Diablo II'
        game = windows_dir + '\\Game.exe'
        registration = registry_data(game, audio)
        expected = sha256(registration).hexdigest()
        if not stamp.is_file() or stamp.read_text(encoding='ascii') != expected:
            setup = work / 'pd2-setup.reg'
            setup.write_bytes(registration)
            setup.chmod(0o644)
            checked(sys.executable, '-B', __file__, '--copy', setup, drive / setup.name,
                    cwd='/', timeout=5, **identity)
            started = time.monotonic()
            require('wine', 'regedit.exe', '/s', r'C:\pd2-setup.reg', timeout=120)
            require('wineserver', '-w', timeout=120)
            stamp.write_text(expected, encoding='ascii')
            print(f'ROCKNIX Wine registry configured in {time.monotonic() - started:.1f}s', flush=True)
        else:
            print('ROCKNIX Wine registry already configured', flush=True)
        checked(sys.executable, '-B', __file__, '--unlink-z', prefix,
                cwd='/', env={'PATH': os.defpath}, timeout=5, **identity)
        env['WINEDLLOVERRIDES'] += ';dsound=n;dsoal-aldrv=n'
        env['ALSOFT_LOGLEVEL'] = '3'
        print(f'Launching Game.exe directly on ROCKNIX (GDI; WinMM requested via {audio})', flush=True)
        flags = game_flags(edition)
        with subprocess.Popen([str(work / 'box86-wine'), game, *flags],
                              cwd=game_dir, env=env, start_new_session=True, **identity) as process:
            hud = None
            try:
                if overlay != '0':
                    script = regular(source / 'scripts/overlay/performance_overlay.py')
                    hud = subprocess.Popen(
                        [sys.executable, '-B', str(script), '--level', overlay,
                         '--pid', str(process.pid), '--work', str(drive / 'Diablo II'), '--display', display],
                        cwd='/', env={**env, 'LD_LIBRARY_PATH': str(weston / 'lib_aarch64'),
                                     'PD2_XAUTHORITY': str(authority)},
                        start_new_session=True, **identity)
                status = process.wait()
                print(f'ROCKNIX Game.exe process exit: {status}', flush=True)
                if status == 0:
                    status = command('wineserver', '-w', timeout=900)
                return status
            finally:
                if hud is not None:
                    stop_group(hud)
                stop_group(process)
    finally:
        command('wineserver', '-k', timeout=15)
        command('wineserver', '-w', timeout=15)


def game_flags(edition):
    return {'pd2': ('-ddraw',), 'vanilla': ('-direct',), 'vanilla114': ('-w', '-direct')}[edition]


def launch(port, info, image_attached):
    import pwd

    parent = parent_socket()
    account = pwd.getpwnam('nobody')
    if not account.pw_uid or not account.pw_gid:
        raise StorageError('ROCKNIX requires an unprivileged Wine account')
    options = dict(info, state_file='storage/rocknix-state.ext4')
    image = no_links(port / options['state_file'])
    if image_attached(image):
        raise StorageError('ROCKNIX state image is already attached')
    ensure_state_image(port, options)
    work = Path(tempfile.mkdtemp(prefix='pd2-rocknix-', dir='/run'))
    work.chmod(0o711)
    old_handlers = {}
    try:
        def cancel(_signum, _frame):
            raise InterruptedError('ROCKNIX session cancelled')

        for signum in (signal.SIGTERM, signal.SIGINT):
            old_handlers[signum] = signal.signal(signum, cancel)
        with ExitStack() as stack:
            state = mount(stack, work / 'state', '-t', 'ext4', '-o', 'loop,nosuid,nodev', image)
            state.chmod(0o711)
            wine = mount(stack, work / 'wine', '-t', 'squashfs', '-o', 'loop,ro,nosuid,nodev',
                         regular(port / info['wine_file'])) / 'wine-8.0-x86'
            weston = mount(stack, work / 'weston', '-t', 'squashfs', '-o', 'loop,ro,nosuid,nodev',
                           regular(port / 'runtime/weston_pkg_0.2.squashfs'))
            source = work / 'source'
            source.mkdir(mode=0o755)
            source.chmod(0o755)
            for name in ('gamedata', 'defaults', 'compat', 'runtime', 'scripts'):
                target = mount(stack, source / name, '--bind', no_links(port / name))
                checked('mount', '-o', 'remount,bind,ro,nosuid,nodev', target)
            if no_links(port / 'filters').is_dir():
                target = mount(stack, source / 'filters', '--bind', port / 'filters')
                checked('mount', '-o', 'remount,bind,ro,nosuid,nodev', target)
            private_tmp = work / 'tmp'
            private_tmp.mkdir()
            private_tmp.chmod(0o1777)
            checked('mount', '--bind', private_tmp, '/tmp')
            stack.callback(checked, 'umount', '/tmp')
            Path('/tmp/.X11-unix').mkdir()
            Path('/tmp/.X11-unix').chmod(0o1777)
            Path('/tmp/fonts').symlink_to(weston / 'fonts')
            Path('/tmp/share').symlink_to(weston / 'share')
            display, authority = start_weston(stack, work, weston, parent, account)
            selection = select_edition(port, state, source, work, display, authority)
            if selection is None:
                return 0
            edition, overlay, resolution, loot = selection
            start_controller(stack, port, work, state, display, authority, account, edition)
            return run_game(work, weston, wine, state, source, display, authority, account, edition, overlay, resolution, loot)
    finally:
        for signum, handler in old_handlers.items():
            signal.signal(signum, handler)
        # Bind mounts can share a device number; inspect mountinfo before cleanup.
        mounts = Path('/proc/self/mountinfo').read_text().splitlines()
        if not any(line.split()[4].startswith(str(work) + '/') for line in mounts):
            shutil.rmtree(work)


if __name__ == '__main__':
    if os.getuid() == 0:
        sys.exit('Refusing to stage ROCKNIX game files as root')
    if (len(sys.argv) == 8 and sys.argv[1] == '--stage' and sys.argv[4] in ('pd2', 'vanilla', 'vanilla114')
            and sys.argv[5] in ('0', '1', '2', '3', '4')
            and sys.argv[6] in ('640x480', '800x600', '1024x768', 'native')
            and re.fullmatch(r'default|[A-Za-z0-9][A-Za-z0-9._-]{0,123}\.filter', sys.argv[7])):
        stage_assets(Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
    elif len(sys.argv) == 3 and sys.argv[1] == '--unlink-z':
        link = Path(sys.argv[2]) / 'dosdevices/z:'
        if link.is_symlink():
            link.unlink()
    elif len(sys.argv) == 4 and sys.argv[1] == '--copy':
        shutil.copyfile(regular(Path(sys.argv[2])), no_links(Path(sys.argv[3])))
    else:
        sys.exit('Invalid ROCKNIX helper command')
