#!/usr/bin/env python3
"""Prepare private runtime/config links; never copy or edit imported game data."""
import argparse
from collections import deque
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import sys
import tarfile
import tempfile

VERSION = '1.7-test.1'
CONFIG_LIMIT = 512 * 1024
# Community loot filters (default.filter) regularly exceed the 512 KiB config
# bound; keep them bounded but generous. The volatile work tmpfs (16 MiB) holds
# only the six work configs, so 4 MiB leaves ample headroom.
FILTER_LIMIT = 4 * 1024 * 1024
RUNTIME_LIMIT = 512 * 1024 * 1024
JSON_CONFIGS = ('ProjectDiablo.json', 'SGD2FreeResolution.json', 'BH.json')
WORK_CONFIGS = JSON_CONFIGS + ('ProjectDiablo.cfg', 'default.filter', 'ddraw.ini')
ARTIFACTS = ('wine-8.0-x86.tar.xz', 'box86', 'weston_pkg_0.2.squashfs', 'vc_redist.x86.exe')
CNC_DDRAW_VERSION = '7.1.0.0'
CNC_DDRAW_SIZE = 439808
CNC_DDRAW_SHA256 = 'f00372035c9862443d0554f545f1d88f8fb80a874ff4b112a0a2d4daaec8f673'
# Restricted PD2 SGD2 build: fixed in-game vector and parser both force 1068x600.
# Patch only a private generated copy, never the imported asset or an unknown DLL.
SGD2_SOURCE_SIZE = 307200
SGD2_SOURCE_SHA256 = '177242c2afd2df9da93ca1591c4189c6ca014e4ce5e6971e7b26912a146579cf'
SGD2_800_SHA256 = '2e1142d592e733fad1f595ec50fb3b43b931a9e04c8ab6a357c94b8312e9a80b'
SGD2_800_PATCHES = (
    (0x3caa, bytes.fromhex('2c040000'), bytes.fromhex('20030000')),
    (0xc6ab, bytes.fromhex('2c040000'), bytes.fromhex('20030000')),
)
SGD2_1024_SHA256 = 'f79829ab958440aab43a789d4aad43bf2eeaa657642589aee6cb6b6e6cb5656e'
# Verified on the pinned source: C7 45 E0 imm32 / C7 45 E4 imm32
# initialize vector height/width; B8 imm32 followed by CMP/CMOVNE forces
# parser width/height. These are instruction immediates, not adjacent guesses.
SGD2_1024_PATCHES = (
    (0x3ca1, bytes.fromhex('58020000'), bytes.fromhex('00030000')),
    (0x3caa, bytes.fromhex('2c040000'), bytes.fromhex('00040000')),
    (0xc6ab, bytes.fromhex('2c040000'), bytes.fromhex('00040000')),
    (0xc6b5, bytes.fromhex('58020000'), bytes.fromhex('00030000')),
)
SGD2_640_SHA256 = 'b582f3018b75ff1010ce811924f146d7bd8b67b5693c2f338f782695b1b14cec'
SGD2_640_PATCHES = (
    (0x3ca1, bytes.fromhex('58020000'), bytes.fromhex('e0010000')),
    (0x3caa, bytes.fromhex('2c040000'), bytes.fromhex('80020000')),
    (0xc6ab, bytes.fromhex('2c040000'), bytes.fromhex('80020000')),
    (0xc6b5, bytes.fromhex('58020000'), bytes.fromhex('e0010000')),
)
GAME_RESOLUTIONS = ('640x480', '800x600', '1024x768', 'native')
EDITIONS = ('pd2', 'vanilla', 'vanilla114')
VANILLA_EDITIONS = ('vanilla', 'vanilla114')
# Root entries are session-owned for vanilla: cnc-ddraw, DSOAL and the engine
# cache are staged into the writable work dir, never linked from imported data.
VANILLA_ROOT_SKIP = ('ddraw.dll', 'ddraw.ini', 'dsound.dll', 'dsoal-aldrv.dll',
                     'bncache.dat', 'bnetlog.txt')
VANILLA_SAVES = 'vanilla'
DISPLAY_MIN_W, DISPLAY_MAX_W = 320, 3840
DISPLAY_MIN_H, DISPLAY_MAX_H = 240, 2160
DISPLAY_RESOLUTION_RE = re.compile(r'([0-9]{3,4})x([0-9]{3,4})\Z', re.ASCII)


def parse_display_resolution(value):
    """Validate WxH physical display resolution within bounded handheld/TV range."""
    if type(value) is not str:
        raise LayoutError('invalid_profile')
    match = DISPLAY_RESOLUTION_RE.fullmatch(value)
    if not match:
        raise LayoutError('invalid_profile')
    width, height = int(match.group(1)), int(match.group(2))
    if not (DISPLAY_MIN_W <= width <= DISPLAY_MAX_W and DISPLAY_MIN_H <= height <= DISPLAY_MAX_H):
        raise LayoutError('invalid_profile')
    return str(width), str(height)
DISPLAY_KEYS = {
    'width': '640', 'height': '480', 'fullscreen': 'true', 'windowed': 'true',
    'maintas': 'true', 'boxing': 'false', 'adjmouse': 'true', 'handlemouse': 'true',
    'border': 'false', 'resizeable': 'false', 'resizable': 'false', 'hook': '4',
    'inject_resolution': '1024x768',
}
DISPLAY_MARKER = '.display-640-v1.json'
SAVE_PATH_MARKER = '.save-path-v1.json'
SAVE_PATH = 'S:\\'


class LayoutError(Exception):
    """Fixed closed error code; never include paths or file contents."""


def no_links(path):
    path = pathlib.Path(path)
    for parent in (path, *path.parents):
        try:
            entry = parent.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(entry.st_mode) or getattr(entry, 'st_file_attributes', 0) & 0x400:
            raise LayoutError('invalid_layout')


def regular(path):
    path = pathlib.Path(path)
    no_links(path)
    if not path.is_file():
        raise LayoutError('invalid_layout')
    return path


def checked_dir(path):
    no_links(path)
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise LayoutError('invalid_layout')


def atomic_bytes(path, content):
    no_links(path)
    if path.exists():
        regular(path)
    tmp = path.with_name(path.name + '.new')
    no_links(tmp)
    if tmp.exists():
        raise LayoutError('invalid_layout')
    with tmp.open('xb') as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def atomic_json(path, value):
    atomic_bytes(path, (json.dumps(value, indent=2) + '\n').encode('utf-8'))


def atomic_session_json(path, value):
    """Replace disposable session state without reusing interrupted temp files.

    Persistent configs retain the strict fixed-.new recovery checks above.
    Session state is regenerated under the launcher's session lock each start.
    """
    no_links(path)
    if path.exists():
        regular(path)
    pending = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent,
                                         prefix=path.name + '.', suffix='.tmp',
                                         delete=False) as stream:
            pending = pathlib.Path(stream.name)
            stream.write((json.dumps(value, indent=2) + '\n').encode('utf-8'))
            stream.flush()
            os.fsync(stream.fileno())
        pending.replace(path)
    finally:
        if pending is not None:
            try:
                pending.unlink()
            except FileNotFoundError:
                pass


def sha(path):
    digest = hashlib.sha256()
    with regular(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            digest.update(chunk)
    return digest.hexdigest()


def link(path, target):
    # The leaf may already be our link; its parent must never be a link.
    no_links(path.parent)
    if path.is_symlink():
        if pathlib.Path(os.readlink(path)) != target:
            path.unlink()
            path.symlink_to(target)
    elif path.exists():
        raise LayoutError('invalid_layout')
    else:
        path.symlink_to(target)


def mirror_tree(source, destination, limit=20000):
    """Link a data subdirectory entry-by-entry; never follow a link.

    Vanilla -direct reads loose files below data\\; the read-only bind stays
    the only source, so every entry is validated before it is exposed.
    """
    checked_dir(destination)
    pending = [(pathlib.Path(source), pathlib.Path(destination))]
    seen = 0
    while pending:
        active, target = pending.pop()
        for entry in active.iterdir():
            no_links(entry)
            seen += 1
            if seen > limit:
                raise LayoutError('invalid_layout')
            if entry.is_dir():
                child = target / entry.name
                checked_dir(child)
                pending.append((entry, child))
            elif entry.is_file():
                link(target / entry.name, entry)


def edition_ready(data, edition):
    """Lenient probe for the stored-choice fallback; strict checks follow."""
    d = pathlib.Path(data)
    try:
        if edition == 'pd2':
            names = ('d2data.mpq', 'd2exp.mpq', 'd2char.mpq',
                     'ProjectD2/Game.exe', 'ProjectD2/ProjectDiablo.dll')
            return all((d / name).is_file() for name in names)
        elif edition in VANILLA_EDITIONS:
            names = ('Game.exe', 'd2data.mpq', 'd2exp.mpq', 'd2char.mpq')
            if not all((d / name).is_file() for name in names):
                return False
            sz = (d / 'Game.exe').stat().st_size
            if edition == 'vanilla114':
                return sz >= 1_000_000
            elif edition == 'vanilla':
                return sz < 1_000_000
    except OSError:
        return False
    return False


def detect_available_editions(data):
    """Return tuple of available edition tokens in data directory."""
    try:
        d = pathlib.Path(data)
        if not d.is_dir():
            return ()
        return tuple(e for e in EDITIONS if edition_ready(d, e))
    except (OSError, TypeError, ValueError):
        return ()


def sgd2_800_bytes(content):
    """Reproducible four-byte delta for ONE known build; no generic DLL patching."""
    return _sgd2_patch(content, SGD2_800_PATCHES, SGD2_800_SHA256)


def sgd2_1024_bytes(content):
    """Pinned 1024x768 vector and parser derivative, including both heights."""
    return _sgd2_patch(content, SGD2_1024_PATCHES, SGD2_1024_SHA256)


def sgd2_640_bytes(content):
    """Pinned 640x480 vector and parser derivative, including both heights."""
    return _sgd2_patch(content, SGD2_640_PATCHES, SGD2_640_SHA256)


def _sgd2_patch(content, patches, expected):
    if len(content) != SGD2_SOURCE_SIZE or hashlib.sha256(content).hexdigest() != SGD2_SOURCE_SHA256:
        raise LayoutError('unsupported_runtime')
    incoming = bytearray(content)
    for offset, previous, replacement in patches:
        if incoming[offset:offset + len(previous)] != previous or len(previous) != len(replacement):
            raise LayoutError('unsupported_runtime')
        incoming[offset:offset + len(previous)] = replacement
    incoming = bytes(incoming)
    if hashlib.sha256(incoming).hexdigest() != expected:
        raise LayoutError('unsupported_runtime')
    return incoming


def _sgd2_bytes(path, expected):
    """Bounded read of one pinned asset; never follows a replaced symlink."""
    path = regular(path)
    if path.stat().st_size != SGD2_SOURCE_SIZE:
        raise LayoutError('unsupported_runtime')
    with path.open('rb') as stream:
        content = stream.read(SGD2_SOURCE_SIZE + 1)
    if len(content) != SGD2_SOURCE_SIZE or hashlib.sha256(content).hexdigest() != expected:
        raise LayoutError('unsupported_runtime')
    return content


def sgd2_800_file(data, state):
    return _sgd2_file(data, state, '800x600', sgd2_800_bytes, SGD2_800_SHA256)


def sgd2_1024_file(data, state):
    return _sgd2_file(data, state, '1024x768', sgd2_1024_bytes, SGD2_1024_SHA256)


def sgd2_640_file(data, state):
    return _sgd2_file(data, state, '640x480', sgd2_640_bytes, SGD2_640_SHA256)


def _sgd2_file(data, state, resolution, patch, expected):
    """Publish a verified local derivative, keeping the original byte-for-byte."""
    directory = pathlib.Path(data) / 'ProjectD2'
    no_links(directory)
    sources = [p for p in directory.iterdir() if p.name.lower() == 'sgd2freeres.dll']
    if len(sources) != 1:
        raise LayoutError('unsupported_runtime')
    incoming = patch(_sgd2_bytes(sources[0], SGD2_SOURCE_SHA256))
    cache = pathlib.Path(state) / ('compat/sgd2-' + resolution + '-v1')
    destination = cache / 'SGD2FreeRes.dll'
    pending = destination.with_name(destination.name + '.new')
    no_links(destination)
    no_links(pending)
    if pending.exists():
        raise LayoutError('invalid_layout')
    if destination.exists():
        _sgd2_bytes(destination, expected)
    else:
        checked_dir(cache)
        atomic_bytes(destination, incoming)
        _sgd2_bytes(destination, expected)
    return destination


def native_cast_file(data, state):
    """Cache a pinned local controller fix; never patch the imported DLL."""
    try:
        import native_cast
    except ImportError:
        raise LayoutError('unsupported_runtime') from None

    directory = pathlib.Path(data) / 'ProjectD2'
    no_links(directory)
    sources = [p for p in directory.iterdir() if p.name.lower() == 'projectdiablo.dll']
    if len(sources) != 1:
        raise LayoutError('unsupported_runtime')

    def verified(path, size, expected):
        path = regular(path)
        if path.stat().st_size != size:
            raise LayoutError('unsupported_runtime')
        with path.open('rb') as stream:
            content = stream.read(size + 1)
        if len(content) != size or hashlib.sha256(content).hexdigest() != expected:
            raise LayoutError('unsupported_runtime')
        return content

    source_path = regular(sources[0])
    # Read only enough for supported builds. Unknown seasonal DLLs remain
    # untouched and launch without this optional binary controller fix.
    limit = max(spec['source_size'] for spec in native_cast.SUPPORTED_BUILDS)
    with source_path.open('rb') as stream:
        source = stream.read(limit + 1)
    spec = native_cast.source_spec(source)
    if spec is None:
        print('PD2_EVENT {"event":"session_probe","phase":"preflight",'
              '"check":"native_cast","status":"unknown_source"}', file=sys.stderr)
        return None
    try:
        incoming = native_cast.native_cast_bytes(source)
    except ValueError:
        raise LayoutError('unsupported_runtime') from None
    cache = pathlib.Path(state) / 'compat' / spec['cache_key']
    destination = cache / 'ProjectDiablo.dll'
    pending = destination.with_name(destination.name + '.new')
    no_links(destination)
    no_links(pending)
    if pending.exists():
        raise LayoutError('invalid_layout')
    if not destination.exists():
        checked_dir(cache)
        atomic_bytes(destination, incoming)
    verified(destination, spec['target_size'], spec['target_sha256'])
    print('PD2_EVENT {"event":"session_probe","phase":"preflight",'
          '"check":"native_cast","status":"applied"}', file=sys.stderr)
    return destination


def tar_path(value, link_target=False):
    if not isinstance(value, str) or not value or '\\' in value or ':' in value or any(ord(c) < 32 for c in value):
        raise LayoutError('unsupported_runtime')
    path = pathlib.PurePosixPath(value)
    if path.is_absolute() or (not path.parts and not link_target) or (not link_target and '..' in path.parts):
        raise LayoutError('unsupported_runtime')
    if any(part not in ('.', '..') and part.endswith(('.', ' ')) for part in path.parts):
        raise LayoutError('unsupported_runtime')
    return path


def validate_tar(archive):
    members = archive.getmembers()
    if len(members) > 20000:
        raise LayoutError('unsupported_runtime')
    entries = {}
    symlinks = {}
    total = 0
    for member in members:
        path = tar_path(member.name)
        if path.parts[0] != 'wine-8.0-x86' or str(path) in entries:
            raise LayoutError('unsupported_runtime')
        if len(path.parts) == 1 and not member.isdir():
            raise LayoutError('unsupported_runtime')
        if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE, tarfile.SYMTYPE) or member.size < 0:
            raise LayoutError('unsupported_runtime')
        entries[str(path)] = member
        if member.isfile():
            total += member.size
            if total > RUNTIME_LIMIT:
                raise LayoutError('unsupported_runtime')
        if member.issym():
            symlinks[path.parts] = tar_path(member.linkname, link_target=True).parts
    # No regular file or symlink may be an ancestor of another archive entry.
    for name in entries:
        path = pathlib.PurePosixPath(name)
        for parent in path.parents:
            if str(parent) in entries and not entries[str(parent)].isdir():
                raise LayoutError('unsupported_runtime')
    # Resolve targets component-wise, including intermediate archive symlinks.
    # Lexical normalization alone misses escapes such as link/../outside.
    for parts, target in symlinks.items():
        stack = list(parts[:-1])
        pending = deque(target)
        follows = 0
        while pending:
            part = pending.popleft()
            if part == '.':
                continue
            if part == '..':
                if len(stack) <= 1:
                    raise LayoutError('unsupported_runtime')
                stack.pop()
            else:
                stack.append(part)
                alias = symlinks.get(tuple(stack))
                if alias is not None:
                    follows += 1
                    if follows > 40:
                        raise LayoutError('unsupported_runtime')
                    stack.pop()
                    pending.extendleft(reversed(alias))
        if not stack or stack[0] != 'wine-8.0-x86':
            raise LayoutError('unsupported_runtime')
    return members


def config_content(path, json_object=False):
    path = regular(path)
    if path.stat().st_size > CONFIG_LIMIT:
        raise LayoutError('invalid_layout')
    with path.open('rb') as stream:
        content = stream.read(CONFIG_LIMIT + 1)
    if len(content) > CONFIG_LIMIT:
        raise LayoutError('invalid_layout')
    try:
        text = content.decode('utf-8')
        if '\x00' in text:
            raise ValueError()
        if json_object:
            def invalid_constant(_):
                raise ValueError()
            if not isinstance(json.loads(text, parse_constant=invalid_constant), dict):
                raise ValueError()
    except (UnicodeError, ValueError, RecursionError):
        raise LayoutError('invalid_layout') from None
    return content


def work_config_bytes(path, name):
    """Read one persistent/work config by name; the loot filter bypasses UTF-8."""
    if name == LOOT_FILTER_NAME:
        return filter_content(path)
    return config_content(path, name in JSON_CONFIGS)


def read_object(path):
    try:
        result = json.loads(config_content(path, json_object=True).decode('utf-8'))
    except (ValueError, UnicodeError):
        raise LayoutError('invalid_layout') from None
    return result


LOOT_FILTER_NAME = 'default.filter'
LOOT_FILTER_DEFAULT = 'default'
# Flat *.filter names only; anchored so a directory or hidden entry can never
# impersonate a filter. 128 chars keeps menu labels and shell quoting sane.
LOOT_FILTER_NAME_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.filter\Z', re.ASCII)


def filter_content(path):
    """Bounded byte read of a loot filter; content passes through untouched.

    Community filters are frequently ANSI (non-UTF-8) encoded, so no decoding
    or re-encoding is allowed; only the size bound and a NUL check apply.
    """
    path = regular(path)
    if path.stat().st_size > FILTER_LIMIT:
        raise LayoutError('invalid_layout')
    with path.open('rb') as stream:
        content = stream.read(FILTER_LIMIT + 1)
    if len(content) > FILTER_LIMIT or b'\x00' in content:
        raise LayoutError('invalid_layout')
    return content


def filter_listing(port):
    """User filters are regular *.filter files in port/filters, sorted by name.

    Gamedata is read-only and never scanned; a missing directory simply means
    no user filters exist. Symlinks and oversized files are skipped, never
    followed.
    """
    directory = pathlib.Path(port) / 'filters'
    try:
        no_links(directory)
        entries = list(directory.iterdir())
    except (OSError, LayoutError):
        return []
    names = []
    for path in entries:
        name = path.name
        if not LOOT_FILTER_NAME_RE.fullmatch(name) or path.is_symlink():
            continue
        try:
            regular(path)
            if path.stat().st_size > FILTER_LIMIT:
                continue
        except (OSError, LayoutError):
            continue
        names.append(name)
    return sorted(names)


def apply_loot_filter(port, config, name, announce=False):
    """Publish the selected filter as config/default.filter, atomically.

    name is 'default' (the shipped no-filter default) or a file listed by
    filter_listing. A missing or invalid name falls back to 'default' and is
    reported with a closed enum event; paths and contents never reach logs.
    Status events are emitted only when announce is set, so plain prepares
    stay silent; a missing file is always reported. Returns the effective name.
    """
    port = pathlib.Path(port)
    config = pathlib.Path(config)
    if name == LOOT_FILTER_DEFAULT:
        source = port / 'defaults' / LOOT_FILTER_NAME
    else:
        if not LOOT_FILTER_NAME_RE.fullmatch(name):
            raise LayoutError('invalid_profile')
        source = port / 'filters' / name
        try:
            no_links(source.parent)
            present = source.is_file()
        except LayoutError:
            present = False
        if not present:
            print('PD2_EVENT {"event":"session_probe","phase":"preflight","check":"loot_filter","status":"missing"}',
                  file=sys.stderr, flush=True)
            source = port / 'defaults' / LOOT_FILTER_NAME
            name = LOOT_FILTER_DEFAULT
    content = filter_content(source)
    active = config / LOOT_FILTER_NAME
    no_links(active)
    previous = filter_content(active) if active.exists() else None
    if previous != content:
        atomic_bytes(active, content)
    if announce:
        status = 'default' if name == LOOT_FILTER_DEFAULT else 'selected'
        print('PD2_EVENT {"event":"session_probe","phase":"preflight","check":"loot_filter","status":"%s"}' % status,
              file=sys.stderr, flush=True)
    return name


def companion_file(port):
    """Authenticate the workdir-only wrapper before prepare mutates anything."""
    directory = port / 'compat/cnc-ddraw'
    manifest = read_object(directory / 'manifest.json')
    try:
        if (manifest['version'] != CNC_DDRAW_VERSION or manifest['file'] != 'ddraw.dll'
                or type(manifest['size']) is not int or manifest['size'] != CNC_DDRAW_SIZE
                or not isinstance(manifest['sha256'], str)
                or not re.fullmatch(r'[0-9a-f]{64}', manifest['sha256'])
                or manifest['sha256'] != CNC_DDRAW_SHA256):
            raise LayoutError('unsupported_runtime')
        wrapper = regular(directory / 'ddraw.dll')
        if wrapper.stat().st_size != manifest['size'] or sha(wrapper) != manifest['sha256']:
            raise LayoutError('unsupported_runtime')
    except (KeyError, TypeError):
        raise LayoutError('unsupported_runtime') from None
    return wrapper


def display_ini(content, keys=None):
    """Change only exact keys in the unique [ddraw] section, keeping other bytes."""
    keys = DISPLAY_KEYS if keys is None else keys
    lines = content.decode('utf-8').splitlines(keepends=True)
    newline = '\r\n' if b'\r\n' in content else '\n'
    section = None
    found = False
    seen = set()
    output = []

    def append_missing():
        missing = [key for key in keys if key not in seen]
        if missing and output and not output[-1].endswith(('\n', '\r')):
            output[-1] += newline
        output.extend(key + '=' + keys[key] + newline for key in missing)

    for line in lines:
        header = re.fullmatch(r'\s*\[([^\]\r\n]+)\]\s*(?:[;#][^\r\n]*)?', line.lstrip('\ufeff').rstrip('\r\n'))
        if header:
            if section == 'ddraw':
                append_missing()
            section = header[1].strip().lower()
            if section == 'ddraw':
                if found:
                    raise LayoutError('invalid_layout')
                found = True
        elif line.lstrip('\ufeff \t').startswith('['):
            raise LayoutError('invalid_layout')
        elif section == 'ddraw':
            entry = re.fullmatch(r'([ \t]*)([^=;#\s]+)([ \t]*=[ \t]*)([^;#\r\n]*?)([ \t]*(?:[;#][^\r\n]*)?)(\r\n|\n|\r)?', line)
            if entry and entry[2].lower() in keys:
                key = entry[2].lower()
                seen.add(key)
                line = ''.join((entry[1], entry[2], entry[3], keys[key], entry[5], entry[6] or ''))
        output.append(line)
    if not found:
        raise LayoutError('invalid_layout')
    if section == 'ddraw':
        append_missing()
    result = ''.join(output).encode('utf-8')
    if len(result) > CONFIG_LIMIT:
        raise LayoutError('invalid_layout')
    return result


def migrate_display(config):
    """One-time display migration; preflight all files before any config/backup write.

    Dedicated backups are immutable across retries and separate from sync backups.
    A crash after replacing one profile simply retries the idempotent transform.
    """
    marker = config / DISPLAY_MARKER
    no_links(marker)
    if marker.exists():
        if read_object(marker) != {'schema_version': 1, 'migration': 'display-640-v1'}:
            raise LayoutError('invalid_layout')
        return
    changes = []
    for name in ('ddraw-gdi.ini', 'SGD2FreeResolution.json'):
        active = config / name
        previous = config_content(active, name in JSON_CONFIGS)
        if name.endswith('.ini'):
            incoming = display_ini(previous)
        else:
            obj = json.loads(previous.decode('utf-8'))
            plugin = obj.get('SlashGaming Diablo II Free Resolution')
            # Only recognize the old shipped 800x600 defaults, not custom values.
            if (isinstance(plugin, dict) and plugin.get('Main Menu Resolution') == '800x600'
                    and plugin.get('Ingame Resolutions') == ['800x600']
                    and plugin.get('Use 800 Interface Bar?') is False):
                plugin.update({'Main Menu Resolution': '1024x768',
                               'Ingame Resolutions': ['1024x768', '800x600'],
                               'Use 800 Interface Bar?': True})
                incoming = (json.dumps(obj, indent=2) + '\n').encode('utf-8')
                if len(incoming) > CONFIG_LIMIT:
                    raise LayoutError('invalid_layout')
            else:
                incoming = previous
        if incoming != previous:
            changes.append((active, incoming, previous))
    backup = config / 'backups'
    no_links(backup)
    if backup.exists() and not backup.is_dir():
        raise LayoutError('invalid_layout')
    for active, _, _ in changes:
        saved = backup / (active.name + '.display-640-v1.bak')
        no_links(saved)
        if saved.exists():
            config_content(saved, active.name in JSON_CONFIGS)
        for path in (active.with_name(active.name + '.new'), saved.with_name(saved.name + '.new')):
            no_links(path)
            if path.exists():
                raise LayoutError('invalid_layout')
    pending_marker = marker.with_name(marker.name + '.new')
    no_links(pending_marker)
    if pending_marker.exists():
        raise LayoutError('invalid_layout')
    if changes:
        checked_dir(backup)
    for active, incoming, previous in changes:
        saved = backup / (active.name + '.display-640-v1.bak')
        if not saved.exists():
            atomic_bytes(saved, previous)
        atomic_bytes(active, incoming)
    atomic_json(marker, {'schema_version': 1, 'migration': 'display-640-v1'})


def migrate_save_path(config):
    """Set only the classic save path once; never touch saves or input settings.

    A validated marker ends enforcement: later game/user rewrites are retained.
    An interrupted migration reuses its immutable original backup on retry.
    """
    active = config / 'ProjectDiablo.json'
    marker = config / SAVE_PATH_MARKER
    backup = config / 'backups'
    saved = backup / 'ProjectDiablo.json.save-path-v1.bak'
    previous = config_content(active, json_object=True)
    obj = json.loads(previous.decode('utf-8'))
    classic = obj.get('classic_game_settings')
    if not isinstance(classic, dict) or not isinstance(classic.get('other'), dict):
        raise LayoutError('invalid_layout')
    other = classic['other']
    if 'save_path' in other and not isinstance(other['save_path'], str):
        raise LayoutError('invalid_layout')
    no_links(marker)
    no_links(saved)
    if backup.exists() and not backup.is_dir():
        raise LayoutError('invalid_layout')
    if saved.exists():
        config_content(saved, json_object=True)
    if marker.exists():
        value = read_object(marker)
        if (value != {'schema_version': 1, 'migration': 'save-path-v1'}
                or type(value.get('schema_version')) is not int):
            raise LayoutError('invalid_layout')
        return
    incoming = previous
    if other.get('save_path') != SAVE_PATH:
        other['save_path'] = SAVE_PATH
        incoming = (json.dumps(obj, indent=2) + '\n').encode('utf-8')
        if len(incoming) > CONFIG_LIMIT:
            raise LayoutError('invalid_layout')
    # Preflight every write destination before creating a backup or changing JSON.
    pending = [marker.with_name(marker.name + '.new')]
    if incoming != previous:
        pending.extend((active.with_name(active.name + '.new'),
                        saved.with_name(saved.name + '.new')))
    for path in pending:
        no_links(path)
        if path.exists():
            raise LayoutError('invalid_layout')
    if incoming != previous:
        checked_dir(backup)
        if not saved.exists():
            atomic_bytes(saved, previous)
        atomic_bytes(active, incoming)
    atomic_json(marker, {'schema_version': 1, 'migration': 'save-path-v1'})


def runtime_file(wine, relative):
    # Validated runtime archives may have contained relative symlinks.
    no_links(wine)
    resolved = (wine / relative).resolve()
    if wine.absolute() not in resolved.parents or not resolved.is_file():
        raise LayoutError('unsupported_runtime')
    return resolved


def input_config(content, mode):
    """Session-only input selection; imported and persistent configs stay intact."""
    obj = json.loads(content.decode('utf-8'))
    settings = obj.setdefault('pd2_game_settings', {})
    if not isinstance(settings, dict) or mode not in ('native', 'mapper'):
        raise LayoutError('invalid_profile')
    settings.update(wasd_movement=mode == 'mapper', controller_movement=mode == 'native')
    result = (json.dumps(obj, indent=2) + '\n').encode('utf-8')
    if len(result) > CONFIG_LIMIT:
        raise LayoutError('invalid_layout')
    return result


def restore_input_config(incoming, previous):
    """Do not persist the two launcher-owned session overrides on game exit."""
    obj = json.loads(incoming.decode('utf-8'))
    old = json.loads(previous.decode('utf-8'))
    settings = obj.setdefault('pd2_game_settings', {})
    original = old.get('pd2_game_settings', {})
    if not isinstance(settings, dict) or not isinstance(original, dict):
        raise LayoutError('invalid_layout')
    for key in ('wasd_movement', 'controller_movement'):
        if key in original:
            settings[key] = original[key]
        else:
            settings.pop(key, None)
    if not settings and 'pd2_game_settings' not in old:
        obj.pop('pd2_game_settings', None)
    if obj == old:
        return previous
    result = (json.dumps(obj, indent=2) + '\n').encode('utf-8')
    if len(result) > CONFIG_LIMIT:
        raise LayoutError('invalid_layout')
    return result


def prepare(port, state, data_override=None, volatile_work=False, input_mode=None, game_resolution=None, loot_filter=None, perf_overlay=None, save_settings=False, display_resolution=None, edition=None):
    # A supplied session override is strictly whitelisted before any mutation.
    if game_resolution is not None and (type(game_resolution) is not str or game_resolution not in GAME_RESOLUTIONS):
        raise LayoutError('invalid_profile')
    if edition is not None and edition not in EDITIONS:
        raise LayoutError('invalid_profile')
    if display_resolution is None:
        display_res = '640x480'
        disp_w, disp_h = '640', '480'
    else:
        disp_w, disp_h = parse_display_resolution(display_resolution)
        display_res = disp_w + 'x' + disp_h
    if perf_overlay is not None and not (
            (type(perf_overlay) is int and 0 <= perf_overlay <= 4)
            or (type(perf_overlay) is str and perf_overlay in ('0', '1', '2', '3', '4'))):
        raise LayoutError('invalid_profile')
    if loot_filter is not None and (type(loot_filter) is not str
                                    or (loot_filter != LOOT_FILTER_DEFAULT and not LOOT_FILTER_NAME_RE.fullmatch(loot_filter))):
        raise LayoutError('invalid_profile')
    if input_mode not in (None, 'mapper', 'native'):
        raise LayoutError('invalid_profile')
    port = pathlib.Path(port).absolute()
    state = pathlib.Path(state).absolute()
    if input_mode is None:
        cfg_file = port / 'config' / 'input_mode'
        cfg_file_txt = port / 'config' / 'input_mode.txt'
        if cfg_file.is_file():
            try:
                val = cfg_file.read_text(encoding='ascii', errors='ignore').strip()
                if val in ('mapper', 'native'):
                    input_mode = val
            except OSError:
                pass
        elif cfg_file_txt.is_file():
            try:
                val = cfg_file_txt.read_text(encoding='ascii', errors='ignore').strip()
                if val in ('mapper', 'native'):
                    input_mode = val
            except OSError:
                pass
    no_links(port)
    wrapper = companion_file(port)
    checked_dir(state)
    prefix_dir = state / 'wineprefix'
    if prefix_dir.exists() and not (prefix_dir / '.initialized').exists():
        shutil.rmtree(prefix_dir, ignore_errors=True)
    if shutil.disk_usage(state).free < 350 * 1024 * 1024 and not (state / 'wineprefix/.initialized').exists():
        raise LayoutError('insufficient_space')
    probe = state / '.symlink-test'
    if probe.exists() or probe.is_symlink():
        raise LayoutError('invalid_layout')
    try:
        probe.symlink_to(state)
        probe.unlink()
    except OSError:
        raise LayoutError('invalid_layout') from None
    manifest = read_object(port / 'runtime-manifest.json')
    try:
        entries = manifest['artifacts']
        if not isinstance(entries, list) or any(not isinstance(a, dict) for a in entries):
            raise LayoutError('unsupported_runtime')
        artifacts = {a['file']: a for a in entries}
        if len(artifacts) != len(entries):
            raise LayoutError('unsupported_runtime')
        for name in ARTIFACTS:
            entry = artifacts[name]
            path = regular(port / 'runtime' / name)
            if type(entry['size']) is not int or entry['size'] < 0 or not isinstance(entry['sha256'], str) or len(entry['sha256']) != 64:
                raise LayoutError('unsupported_runtime')
            if path.stat().st_size != entry['size'] or sha(path) != entry['sha256']:
                raise LayoutError('unsupported_runtime')
    except (KeyError, TypeError):
        raise LayoutError('unsupported_runtime') from None
    key = artifacts['wine-8.0-x86.tar.xz']['sha256'][:12]
    runtime = state / ('runtime-' + key)
    checked_dir(runtime)
    wine = runtime / 'wine-8.0-x86'
    no_links(wine)
    if not wine.exists():
        stage = runtime / 'extracting'
        no_links(stage)
        if stage.exists():
            raise LayoutError('invalid_layout')
        checked_dir(stage)
        with tarfile.open(port / 'runtime/wine-8.0-x86.tar.xz', 'r:xz') as archive:
            members = validate_tar(archive)
            for member in members:
                destination = stage / member.name
                if member.isdir():
                    destination.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(member) as source, destination.open('xb') as output:
                        shutil.copyfileobj(source, output)
                    destination.chmod(member.mode & 0o755)
            for member in members:
                if member.issym():
                    destination = stage / member.name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.symlink_to(member.linkname)
        (stage / 'wine-8.0-x86').rename(wine)
        stage.rmdir()
    boxdir = state / ('box86-' + artifacts['box86']['sha256'][:12])
    checked_dir(boxdir)
    box = boxdir / 'box86'
    no_links(box)
    if not box.exists():
        shutil.copyfile(regular(port / 'runtime/box86'), box)
        box.chmod(0o700)
    if sha(box) != artifacts['box86']['sha256']:
        raise LayoutError('unsupported_runtime')
    runtime_file(wine, 'bin/wine')
    runtime_file(wine, 'bin/wineserver')
    data = pathlib.Path(data_override).absolute() if data_override else port / 'gamedata/Diablo II'
    no_links(data)
    config = port / 'config'
    checked_dir(config)
    settings = config / 'settings.json'
    no_links(settings)
    if not settings.exists():
        atomic_json(settings, {'schema_version': 1, 'profile': 'gdi', 'swap_ab': False,
                               'game_resolution': '640x480', 'edition': 'pd2'})
    opts = read_object(settings)
    if opts.get('schema_version') != 1 or opts.get('profile') not in ('gdi', 'opengl') or type(opts.get('swap_ab')) is not bool:
        raise LayoutError('invalid_profile')
    # Legacy OpenGL settings fall back to GDI in memory, never rewrite user settings.
    opts['profile'] = 'gdi'
    stored_edition = opts.get('edition', 'pd2')
    if type(stored_edition) is not str or stored_edition not in EDITIONS:
        raise LayoutError('invalid_profile')
    # An explicit session choice must match its imported data. A stored choice
    # falls back to the other installed edition so removing one install still
    # boots; the fallback is reported with a closed enum, never a path.
    active_edition = edition if edition is not None else stored_edition
    if edition is None and not edition_ready(data, active_edition):
        for candidate in EDITIONS:
            if candidate != active_edition and edition_ready(data, candidate):
                active_edition = candidate
                print('PD2_EVENT {"event":"session_probe","phase":"preflight","check":"edition_fallback","status":"%s"}'
                      % candidate, file=sys.stderr, flush=True)
                break
    if active_edition in VANILLA_EDITIONS:
        if not data.is_dir():
            raise LayoutError('invalid_layout')
        for name in ('Game.exe', 'd2data.mpq', 'd2exp.mpq', 'd2char.mpq'):
            regular(data / name)
        if active_edition == 'vanilla114' and (data / 'Game.exe').stat().st_size < 1_000_000:
            raise LayoutError('invalid_layout')
        if active_edition == 'vanilla' and (data / 'Game.exe').stat().st_size >= 1_000_000:
            raise LayoutError('invalid_layout')
    else:
        no_links(data / 'ProjectD2')
        if not data.is_dir() or not (data / 'ProjectD2').is_dir():
            raise LayoutError('invalid_layout')
        required = ('d2data.mpq', 'd2exp.mpq', 'd2char.mpq', 'ProjectD2/Game.exe', 'ProjectD2/ProjectDiablo.dll', 'ProjectD2/pd2data.mpq', 'ProjectD2/pd2monchars.mpq')
        for name in required:
            regular(data / name)
        original_wrappers = [p for p in (data / 'ProjectD2').iterdir() if p.name.lower() == 'ddraw.dll']
        if len(original_wrappers) != 1:
            raise LayoutError('invalid_layout')
        regular(original_wrappers[0])
    saves = port / 'saves' / VANILLA_SAVES if active_edition in VANILLA_EDITIONS else port / 'saves'
    checked_dir(saves)
    # Existing prefixes keep their file byte-identical; a missing key takes the
    # 640x480 LCD-native default (800x600 for vanilla 1.14). Validate persisted settings even with an override.
    default_res = '800x600' if active_edition == 'vanilla114' else '640x480'
    if active_edition == 'vanilla114' and opts.get('edition') != 'vanilla114' and game_resolution is None:
        resolution = '800x600'
    else:
        resolution = opts.get('game_resolution', default_res)
    if type(resolution) is not str or resolution not in GAME_RESOLUTIONS:
        raise LayoutError('invalid_profile')
    if game_resolution is not None:
        resolution = game_resolution
    stored_overlay = opts.get('perf_overlay', 0)
    if type(stored_overlay) is not int or not (0 <= stored_overlay <= 4):
        raise LayoutError('invalid_profile')
    effective_overlay = int(perf_overlay) if perf_overlay is not None else stored_overlay
    # Loot filter: the stored choice persists; an explicit session override
    # (launcher menu selection) wins and is persisted so the next menu starts
    # from it. A missing file falls back to the shipped no-filter default.
    stored_filter = opts.get('loot_filter', LOOT_FILTER_DEFAULT)
    if type(stored_filter) is not str or (stored_filter != LOOT_FILTER_DEFAULT
                                          and not LOOT_FILTER_NAME_RE.fullmatch(stored_filter)):
        raise LayoutError('invalid_profile')
    # Events and settings persistence happen only for an explicit session
    # override or an active non-default stored choice; plain prepares keep
    # settings.json byte-identical and stderr free of filter events.
    announce = loot_filter is not None or stored_filter != LOOT_FILTER_DEFAULT
    effective_filter = apply_loot_filter(port, config,
                                         loot_filter if loot_filter is not None else stored_filter,
                                         announce=announce)
    if save_settings:
        if (opts.get('game_resolution') != resolution
                or opts.get('perf_overlay') != effective_overlay
                or opts.get('loot_filter') != effective_filter
                or opts.get('edition') != active_edition):
            opts['game_resolution'] = resolution
            opts['perf_overlay'] = effective_overlay
            opts['loot_filter'] = effective_filter
            opts['edition'] = active_edition
            atomic_json(settings, opts)
    elif loot_filter is not None and opts.get('loot_filter') != effective_filter:
        opts['loot_filter'] = effective_filter
        atomic_json(settings, opts)
    # Vanilla never loads PD2 plugins or their configuration; its engine reads
    # only the session ddraw template staged below.
    active_names = (('ddraw-gdi.ini',) if active_edition in VANILLA_EDITIONS
                    else JSON_CONFIGS + ('ProjectDiablo.cfg', 'default.filter', 'ddraw-gdi.ini'))
    for name in active_names:
        active = config / name
        no_links(active)
        if not active.exists():
            atomic_bytes(active, config_content(port / 'defaults' / name, name in JSON_CONFIGS))
        if name == LOOT_FILTER_NAME:
            filter_content(active)
        else:
            config_content(active, name in JSON_CONFIGS)
    if active_edition == 'pd2':
        migrate_display(config)
        migrate_save_path(config)
    prefix = state / 'wineprefix'
    checked_dir(prefix)
    checked_dir(prefix / 'drive_c')
    checked_dir(prefix / 'dosdevices')
    work = state / 'game'
    checked_dir(work)
    if active_edition == 'pd2':
        checked_dir(work / 'ProjectD2')
        # Preflight the pinned 4:3 copy before any work mutation; native bypasses
        # it so a broken or missing resolution DLL still falls back to the asset.
        sgd2_cache = None
        if resolution == '640x480':
            sgd2_cache = sgd2_640_file(data, state)
        elif resolution == '800x600':
            sgd2_cache = sgd2_800_file(data, state)
        elif resolution == '1024x768':
            sgd2_cache = sgd2_1024_file(data, state)
        cast_cache = (native_cast_file(data, state)
                      if resolution == '640x480' and input_mode == 'native' else None)
        for directory, destination in ((data, work), (data / 'ProjectD2', work / 'ProjectD2')):
            for source in directory.iterdir():
                no_links(source)
                if source.is_dir():
                    continue
                if destination == work / 'ProjectD2' and (
                        source.name in WORK_CONFIGS
                        or source.name.lower() in ('bncache.dat', 'bnetlog.txt', 'dsound.dll', 'dsoal-aldrv.dll')):
                    # Imported engine cache/logs are not immutable assets. Wine must
                    # create fresh files in RAM; persistent mode uses game-state below.
                    # Audio DLLs are staged exclusively by audio_dsoal into volatile work.
                    continue
                regular(source)
                target = source
                if destination == work / 'ProjectD2' and source.name.lower() == 'sgd2freeres.dll' and sgd2_cache is not None:
                    target = sgd2_cache
                elif destination == work / 'ProjectD2' and source.name.lower() == 'projectdiablo.dll' and cast_cache is not None:
                    target = cast_cache
                elif destination == work / 'ProjectD2' and source.name.lower() == 'ddraw.dll':
                    target = wrapper
                link(destination / source.name, target)
        for lng in ('D2.LNG', 'd2.lng'):
            if (data / lng).is_file() and not (work / 'ProjectD2' / lng).exists():
                link(work / 'ProjectD2' / lng, data / lng)
        for name in WORK_CONFIGS:
            active_name = 'ddraw-' + opts['profile'] + '.ini' if name == 'ddraw.ini' else name
            active = config / active_name
            destination = work / 'ProjectD2' / name
            if volatile_work:
                # Wine may replace these by rename; links to persistent config break it.
                if name == LOOT_FILTER_NAME:
                    content = filter_content(active)
                else:
                    content = config_content(active, name in JSON_CONFIGS)
                if name == 'ProjectDiablo.json' and input_mode is not None:
                    content = input_config(content, input_mode)
                if name == 'ddraw.ini':
                    # Use a clean known template; user game-specific INI sections
                    # can override global keys. Never sync this session template to config.
                    content = config_content(port / 'defaults/ddraw-gdi.ini', False)
                    content = display_ini(content, {
                        'width': disp_w, 'height': disp_h,
                        'renderer': 'gdi', 'shader': 'Nearest neighbor',
                        'maxfps': '30', 'minfps': '0', 'vsync': 'false',
                        'singlecpu': 'false', 'maxgameticks': '-1',
                        'inject_resolution': resolution if resolution != 'native' else '1068x600',
                    })
                if name == LOOT_FILTER_NAME:
                    differs = destination.exists() and filter_content(destination) != content
                else:
                    differs = destination.exists() and config_content(destination, name in JSON_CONFIGS) != content
                if not destination.exists() or differs:
                    atomic_bytes(destination, content)
            else:
                if destination.exists() and not destination.is_symlink():
                    destination.unlink()
                link(destination, active)
        if volatile_work:
            # Caller mounts a fresh tmpfs here. Refuse persistent legacy log links
            # even if an incorrect caller reused an old work directory.
            for name in ('bncache.dat', 'BnetLog.txt'):
                no_links(work / 'ProjectD2' / name)
        else:
            mutable = config / 'game-state'
            checked_dir(mutable)
            for name in ('bncache.dat', 'BnetLog.txt'):
                active = mutable / name
                no_links(active)
                if not active.exists():
                    active.touch()
                regular(active)
                dest = work / 'ProjectD2' / name
                if dest.exists() and not dest.is_symlink():
                    dest.unlink()
                link(dest, active)
    else:
        # Vanilla runs from the install root: C:\Diablo II\Game.exe.
        for source in data.iterdir():
            no_links(source)
            if source.is_dir() or source.name.casefold() in VANILLA_ROOT_SKIP:
                continue
            regular(source)
            link(work / source.name, source)
        # -direct reads loose game files (e.g. translated text) below data\.
        overlay = data / 'data'
        if overlay.exists() or overlay.is_symlink():
            no_links(overlay)
            if overlay.is_dir():
                mirror_tree(overlay, work / 'data')
        vanilla_res = resolution if resolution != 'native' else '800x600'
        vanilla_ini = config_content(port / 'defaults/ddraw-gdi-vanilla.ini', False)
        vanilla_ini = display_ini(vanilla_ini, {
            'width': disp_w, 'height': disp_h,
            'renderer': 'gdi', 'shader': 'Nearest neighbor',
            'maxfps': '30', 'minfps': '0', 'vsync': 'false',
            'singlecpu': 'false', 'maxgameticks': '-1',
            'inject_resolution': vanilla_res,
            'fake_mode': vanilla_res + 'x16',
        })
        atomic_bytes(work / 'ddraw.ini', vanilla_ini)
        link(work / 'ddraw.dll', wrapper)
        if volatile_work:
            for name in ('bncache.dat', 'BnetLog.txt'):
                no_links(work / name)
        if not (work / 'Save').exists():
            link(work / 'Save', saves)
    link(prefix / 'drive_c/Diablo II', work)
    link(prefix / 'dosdevices/c:', prefix / 'drive_c')
    link(prefix / 'dosdevices/d:', work)
    link(prefix / 'dosdevices/s:', saves)
    z = prefix / 'dosdevices/z:'
    if z.is_symlink():
        z.unlink()
    elif z.exists():
        raise LayoutError('invalid_layout')
    result = {'wine': str(wine), 'box': str(box), 'prefix': str(prefix), 'work': str(work), 'profile': opts['profile'], 'swap_ab': opts['swap_ab'], 'edition': active_edition, 'game_resolution': resolution, 'display_resolution': display_res, 'perf_overlay': effective_overlay, 'loot_filter': effective_filter, 'volatile_work': bool(volatile_work)}
    if input_mode is not None:
        result['input_mode'] = input_mode
    atomic_session_json(state / 'session-layout.json', result)
    return result


def sync_config(port, state):
    """Commit only six bounded valid config files from volatile work, never logs."""
    port = pathlib.Path(port).absolute()
    state = pathlib.Path(state).absolute()
    no_links(port)
    no_links(state)
    session = read_object(state / 'session-layout.json')
    if session.get('edition') in VANILLA_EDITIONS:
        return 0  # Vanilla has no PD2 plugin config to persist.
    work = state / 'game'
    if session.get('work') != str(work) or session.get('profile') != 'gdi' or session.get('volatile_work') is not True:
        raise LayoutError('invalid_layout')
    no_links(work)
    config = port / 'config'
    no_links(config)
    if not config.is_dir():
        raise LayoutError('invalid_layout')
    changes = []
    # Complete preflight before touching any persistent config or backup.
    for name in WORK_CONFIGS:
        incoming = work_config_bytes(work / 'ProjectD2' / name, name)
        active_name = 'ddraw-' + session['profile'] + '.ini' if name == 'ddraw.ini' else name
        active = config / active_name
        previous = work_config_bytes(active, name)
        if name == 'ddraw.ini':
            continue  # Never persist the session-only GDI template.
        if name == 'ProjectDiablo.json' and session.get('input_mode') in ('native', 'mapper'):
            incoming = restore_input_config(incoming, previous)
        if incoming != previous:
            changes.append((active, incoming, previous))
    backup = config / 'backups'
    no_links(backup)
    if backup.exists() and not backup.is_dir():
        raise LayoutError('invalid_layout')
    for active, _, _ in changes:
        old_backup = backup / active.name
        no_links(old_backup)
        if old_backup.exists():
            work_config_bytes(old_backup, active.name)
        for path in (active.with_name(active.name + '.new'), old_backup.with_name(old_backup.name + '.new')):
            no_links(path)
            if path.exists():
                raise LayoutError('invalid_layout')
    if changes:
        checked_dir(backup)
    for active, incoming, previous in changes:
        atomic_bytes(backup / active.name, previous)
        atomic_bytes(active, incoming)
    return len(changes)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', required=True)
    parser.add_argument('--state', required=True)
    parser.add_argument('--data')
    parser.add_argument('--volatile-work', action='store_true')
    parser.add_argument('--save-settings', action='store_true')
    parser.add_argument('--sync-config', action='store_true')
    parser.add_argument('--get', choices=['wine', 'box', 'prefix', 'work', 'profile', 'swap_ab', 'edition', 'input_mode', 'game_resolution', 'display_resolution', 'perf_overlay', 'loot_filter'])
    parser.add_argument('--dump', action='store_true')
    args = parser.parse_args(argv)
    try:
        if args.sync_config:
            if args.get or args.dump or args.volatile_work or args.data or args.save_settings:
                raise LayoutError('invalid_layout')
            sync_config(pathlib.Path(args.port), pathlib.Path(args.state))
        elif args.get:
            if args.save_settings:
                raise LayoutError('invalid_layout')
            result = read_object(pathlib.Path(args.state).absolute() / 'session-layout.json')
            value = result[args.get]
            print('1' if value is True else '0' if value is False else value)
        elif args.dump:
            if args.volatile_work or args.data or args.save_settings:
                raise LayoutError('invalid_layout')
            # Single spawn replaces one --get per key; values are NUL-free paths
            # and bounded tokens, so TAB separation is unambiguous.
            result = read_object(pathlib.Path(args.state).absolute() / 'session-layout.json')
            for key in ('wine', 'box', 'prefix', 'work', 'profile', 'swap_ab', 'input_mode', 'game_resolution', 'loot_filter'):
                value = result[key]
                print('%s\t%s' % (key, '1' if value is True else '0' if value is False else value))
            if 'edition' in result:
                print('edition\t%s' % result['edition'])
            if 'perf_overlay' in result:
                print('perf_overlay\t%s' % result['perf_overlay'])
            if 'display_resolution' in result:
                print('display_resolution\t%s' % result['display_resolution'])
        else:
            in_mode = os.environ.get('PD2_INPUT_MODE')
            if not in_mode:
                cfg_file = pathlib.Path(args.port) / 'config' / 'input_mode'
                cfg_file_txt = pathlib.Path(args.port) / 'config' / 'input_mode.txt'
                if cfg_file.is_file():
                    try:
                        val = cfg_file.read_text(encoding='ascii', errors='ignore').strip()
                        if val in ('mapper', 'native'):
                            in_mode = val
                    except OSError:
                        pass
                elif cfg_file_txt.is_file():
                    try:
                        val = cfg_file_txt.read_text(encoding='ascii', errors='ignore').strip()
                        if val in ('mapper', 'native'):
                            in_mode = val
                    except OSError:
                        pass
            prepare(pathlib.Path(args.port), pathlib.Path(args.state), args.data, args.volatile_work,
                    input_mode=in_mode or 'mapper',
                    game_resolution=os.environ.get('PD2_GAME_RESOLUTION'),
                    loot_filter=os.environ.get('PD2_LOOT_FILTER') or None,
                    perf_overlay=os.environ.get('PD2_FPS'),
                    save_settings=args.save_settings,
                    display_resolution=os.environ.get('PD2_DISPLAY_RESOLUTION') or None,
                    edition=os.environ.get('PD2_EDITION') or None)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, tarfile.TarError, LayoutError) as error:
        reason = str(error) if isinstance(error, LayoutError) else 'invalid_layout'
        if reason not in ('invalid_layout', 'invalid_profile', 'insufficient_space', 'unsupported_runtime'):
            reason = 'invalid_layout'
        print('PD2_EVENT ' + json.dumps({'event': 'runtime_error', 'reason': reason, 'phase': 'preflight'}))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
