"""Read-only comparisons. None identifies font.json, never a glyph name."""
from __future__ import annotations
import hashlib
import json
from typing import NamedTuple


class Change(NamedTuple):
    name: str | None
    state: str
    left: bytes | None
    right: bytes | None
    live: bytes | None


def changes(store, base, revision=None, working=None):
    before = store.tree(base) if base else {}
    live = {}
    if working is not None:
        after = {}
        for path, data in working:
            name = None if path == 'font.json' else bytes.fromhex(
                path.removeprefix('glyphs/g-').removesuffix('.json')).decode()
            old = before.get(name)
            if old:
                digest = hashlib.sha256() if len(old) == 64 else hashlib.sha1()
                digest.update(f'blob {len(data)}\0'.encode())
                digest.update(data)
                if digest.hexdigest().encode() == old:
                    after[name] = old
                    continue
            after[name] = None
            live[name] = data
    else:
        after = store.tree(revision)

    names = [n for n in dict.fromkeys([*after, *before])
             if n not in before or n not in after or before[n] != after[n]]
    # New and deleted glyphs need no parsing until selected.
    result = []
    for i in range(0, len(names), 128):
        batch = names[i:i+128]
        ids = {tree[n] for n in batch if n in before and n in after
               for tree in (before, after) if tree[n]}
        blobs = store.blobs(ids)
        for name in batch:
            left, right = before.get(name), after.get(name)
            if name is None:
                state = '폰트 정보'
            elif name not in before:
                state = '추가'
            elif name not in after:
                state = '삭제'
            else:
                old = json.loads(blobs[left])
                new = json.loads(blobs[right] if right else live[name])
                if old == new:
                    continue
                state = '수정' if old['glyph'] != new['glyph'] else '윤곽만'
            result.append(Change(name, state, left, right, live.get(name)))
    return result


def details(store, row):
    name, _, left, right, live = row
    blobs = store.blobs([oid for oid in (left, right) if oid])
    old = json.loads(blobs[left]) if left else {}
    new = json.loads(blobs[right] if right else live) if right or live else {}
    if name is None:
        return [('폰트 정보', old, new, None, None)]

    def parts(data):
        glyph = dict(data.get('glyph', {}))
        layers = {layer.get('name', ''): layer for layer in glyph.pop('layers', [])}
        return glyph, layers, data.get('outlines') or {}

    a, la, oa = parts(old)
    b, lb, ob = parts(new)
    rows = []
    for key in dict.fromkeys([*lb, *la, *ob, *oa]):
        if la.get(key) != lb.get(key) or oa.get(key) != ob.get(key):
            rows.append((key, la.get(key, {}), lb.get(key, {}), oa.get(key), ob.get(key)))
    if (a != b and old and new) or not rows:
        if not rows and a == b and la == lb:
            return [('레이어 순서', {'layers': list(la)}, {'layers': list(lb)}, None, None)]
        rows.append(('글립 정보', a, b, None, None))
    return rows


FIELDS = {'advanceWidth': '자폭', 'advanceHeight': '세로폭', 'elements': '요소',
          'contours': '윤곽', 'nodes': '노드', 'anchors': '앵커', 'component': '컴포넌트',
          'glyphName': '글립', 'layerName': '레이어', 'glyphOrder': '글립 순서',
          'transform': '변환', 'xOffset': 'X', 'yOffset': 'Y', 'color': '색상'}


def differences(old, new, prefix=''):
    """Describe changed VFJ fields without dumping untouched contours or settings."""
    if old == new:
        return
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            field = FIELDS.get(key, key)
            path = prefix if key == 'elementData' else (prefix + '  ' + field).strip()
            if key not in old or key not in new:
                value = new[key] if key in new else old[key]
                if isinstance(value, (dict, list)):
                    yield f"{path}   {'추가' if key in new else '삭제'}"
                    continue
            yield from differences(old.get(key, '—'), new.get(key, '—'), path)
    elif isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            yield f'{prefix}   {len(old)} → {len(new)}개'
        for i, (a, b) in enumerate(zip(old, new)):
            yield from differences(a, b, f'{prefix} {i}')
    else:
        yield f'{prefix}   {old} → {new}'
