"""Migrate the previous launcher, startup block and bundled modules."""
from hashlib import sha256

OLD_TITLE = 'Font History'
OLD_MODULE = 'fl9_history'

# Only retire files identical to the old distribution.
OLD_DIGESTS = {
    '': '6afc3bdc4b4a734536eb3ab70bf05d85837c9c0e249c458da08b8fc6ea4bc121',
    '_backup': 'bf9688b2134206a01d5e33fd72545594e5777b485b0054aeb7559822ef5f397d',
    '_diff': 'eba701ff04efcc6db0bccea8fb3f56215c2434e3e64702790f8c96189785504c',
    '_overview': '0867f9776b116a8b096c949281da748f5d84b2bf15b5ca758ab588805b39dd46',
    '_store': 'b98c4e813ae3e1facecbe6a64f88f387014a82b099f36a79b5284612d7990623',
}


def migrate_startup(source):
    lines = source.splitlines(keepends=True)
    title, module = OLD_TITLE.encode(), OLD_MODULE.encode()
    begin, end = b'# BEGIN ' + title, b'# END ' + title
    call = module + b'.install()'
    tags = [line.strip() for line in lines]
    if begin not in tags and end not in tags:
        return source
    if tags.count(begin) != 1 or tags.count(end) != 1 or tags.index(begin) >= tags.index(end):
        raise ValueError('Check the old Versions registration in initScript.py')
    i, j = tags.index(begin), tags.index(end)
    if call not in tags[i:j] or b'import ' + module not in tags[i:j]:
        raise ValueError('Check the old Versions registration in initScript.py')
    if b'fl9_versions.install()' in tags:
        raise ValueError('Check duplicate Versions registrations in initScript.py')
    for pos in range(i, j + 1):
        if tags[pos] in (begin, end, b'import ' + module, call):
            lines[pos] = lines[pos].replace(title, b'Versions').replace(module, b'fl9_versions')
    return b''.join(lines)


def retired_files(launcher, payload, packages):
    def known(data):
        return (data.replace(b'#FLM: ' + OLD_TITLE.encode(), b'#FLM: Versions', 1)
                .replace(b'show_history', b'show_versions')
                .replace(OLD_MODULE.encode(), b'fl9_versions')) == payload

    if launcher.exists() and not known(launcher.read_bytes()):
        raise ValueError(f'Another script already uses {launcher}')
    old = launcher.with_name(OLD_TITLE + '.vfpy')
    paths = []
    if old.is_file() and not old.is_symlink() and known(old.read_bytes()):
        paths.extend([old, old.with_suffix('.vfpyc')])
    if launcher.is_file() and launcher.read_bytes() != payload:
        paths.append(launcher.with_suffix('.vfpyc'))
    for suffix, digest in OLD_DIGESTS.items():
        p = packages / (OLD_MODULE + suffix + '.py')
        if p.is_file() and not p.is_symlink() and sha256(p.read_bytes()).hexdigest() == digest:
            paths.append(p)
    return [p for p in paths if p.is_file() and not p.is_symlink()]
