"""Private, bare Git history. No checkout or index in the font's working folder."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def glyph_path(name):
    return 'glyphs/g-' + name.encode('utf-8').hex() + '.json'


def snapshot(document, render):
    """Split VFJ once. Session timestamps stay out of design history."""
    font = document['font']
    order = []
    seen = set()
    for glyph in font['glyphs']:
        name = glyph['name']
        if not name or name in seen:
            raise ValueError('글립 이름이 비어 있거나 중복됩니다.')
        seen.add(name)
        order.append(name)
        data = dict(glyph)
        data.pop('lastModified', None)
        yield glyph_path(name), encode(dict(glyph=data, outlines=render(name)))
    body = {k: v for k, v in document.items() if k not in ('workspace', 'font')}
    body['font'] = {k: v for k, v in font.items() if k != 'glyphs'}
    body['glyphOrder'] = order
    yield 'font.json', encode(body)


class History:
    def __init__(self, source):
        source = Path(source)
        if not source.is_absolute() or not source.is_file() or source.suffix.lower() != '.vfc':
            raise ValueError('먼저 VFC 파일을 열거나 저장하세요.')
        self.root = source.parent / '.font-history'
        self.repo = self.root / (source.name + '.git')
        self.marker = self.repo / 'fl9-history-v1'
        if self.root.is_symlink() or self.repo.is_symlink():
            raise ValueError('이력 폴더가 심볼릭 링크입니다.')
        if self.repo.exists() and not self.marker.is_file():
            raise ValueError('다른 저장소와 경로가 겹칩니다.')

    def git(self, *args, stdin=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_TERMINAL_PROMPT='0', LC_ALL='C')
        result = subprocess.run(['/usr/bin/git', '-c', 'core.hooksPath=/dev/null',
                                 '--git-dir=' + str(self.repo), *args], stdin=stdin,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        if result.returncode:
            raise RuntimeError(result.stderr.decode('utf-8', 'replace').strip() or 'Git 오류')
        return result.stdout

    def commit(self, message, files):
        message = ' '.join(message.splitlines()).strip()
        if not message or '\0' in message:
            raise ValueError('버전 설명을 입력하세요.')
        # Spool the import outside Dropbox. No working tree or per-glyph disk files.
        previous = b''
        if self.repo.exists():
            previous = self.git('for-each-ref', '--format=%(objectname)', 'refs/heads/main').strip()
        digest = hashlib.sha256()
        with tempfile.TemporaryFile() as stream:
            stream.write((f'commit refs/heads/main\ncommitter Font History <local@localhost> '
                          f'{int(time.time())} +0000\n').encode())
            title = message.encode('utf-8') + b'\n\n'
            stream.write(f'data {len(title)+64}\n'.encode() + title)
            offset = stream.tell()
            stream.write(b'0' * 64 + b'\n')
            if previous:
                stream.write(b'from ' + previous + b'\n')
            stream.write(b'deleteall\n')
            for path, payload in files:
                entry = ('M 100644 inline %s\ndata %d\n' % (path, len(payload))).encode()
                digest.update(entry)
                digest.update(payload)
                stream.write(entry)
                stream.write(payload)
                stream.write(b'\n')
            stream.write(b'\ndone\n')
            checksum = digest.hexdigest().encode()
            if previous and self.git('log', '-1', '--format=%b', 'main').strip() == checksum:
                return None
            stream.seek(offset)
            stream.write(checksum)
            stream.seek(0)
            if not self.repo.exists():
                self.root.mkdir(exist_ok=True)
                self.git('init', '--bare', '--initial-branch=main', '--template=')
                self.marker.touch()
            self.git('fast-import', '--quiet', '--done', stdin=stream)
        return self.git('rev-parse', 'main').decode().strip()

    def history(self, name):
        if not self.repo.exists() or not self.git('for-each-ref', 'refs/heads/main'):
            return []
        raw = self.git('log', '--diff-filter=AM', '--format=%H%x09%at%x09%s',
                       'main', '--', glyph_path(name))
        return [line.split('\t', 2) for line in raw.decode('utf-8').splitlines()]

    def glyph(self, revision, name):
        return json.loads(self.git('show', revision + ':' + glyph_path(name)))

    def timeline(self):
        if not self.repo.exists() or not self.git('for-each-ref', 'refs/heads/main'):
            return []
        raw = self.git('log', '--first-parent', '--format=%H%x09%at%x09%s', 'main')
        return [line.split('\t', 2) for line in raw.decode().splitlines()]

    def tree(self, revision):
        """Use the recorded glyph order to resolve both old and hex filenames."""
        entries = {}
        for row in self.git('ls-tree', '-r', '-z', revision).split(b'\0'):
            if row:
                header, path = row.split(b'\t', 1)
                entries[path.decode()] = header.split()[2]
        meta = entries['font.json']
        order = json.loads(self.git('cat-file', 'blob', meta.decode()))['glyphOrder']
        result = {}
        for name in order:
            path = glyph_path(name)
            result[name] = entries[path if path in entries else 'glyphs/g-' + name + '.json']
        result[None] = meta
        return result

    def blobs(self, ids):
        # One process per batch, even if a component changes thousands of glyphs.
        if not ids:
            return {}
        with tempfile.TemporaryFile() as stream:
            stream.write(b'\n'.join(ids) + b'\n')
            stream.seek(0)
            raw = self.git('cat-file', '--batch', stdin=stream)
        pos = 0
        out = {}
        for oid in ids:
            end = raw.index(b'\n', pos)
            found, kind, size = raw[pos:end].split()
            if found != oid or kind != b'blob':
                raise ValueError('이력 데이터를 읽지 못했습니다.')
            pos = end + 1
            out[oid] = raw[pos:pos+int(size)]
            pos += int(size) + 1
        return out
