"""Shape the proof in source-glyph clusters, keeping live FL9 metrics and outlines."""
import ctypes as C
import sys
from base64 import b64decode
from io import BytesIO
from itertools import groupby
from pathlib import Path
from fontlab_private.fontTools.unicodedata import script

import fontpr
from PythonQt import QtCore
from fontlab_private.fontTools.fontBuilder import FontBuilder
from fontlab_private.fontTools.ttLib.tables.DefaultTable import DefaultTable


DEFAULTS = {'ccmp', 'locl', 'rlig', 'liga', 'clig', 'calt', 'rclt', 'mark', 'mkmk',
            'curs', 'vkrn', 'ljmo', 'vjmo', 'tjmo'}


def _bind():
    if sys.platform == 'win32':
        folder = Path(__file__).resolve().parent / 'harfbuzz-win64'
        # LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32
        hb = C.CDLL(str(folder / 'libharfbuzz-0.dll'), winmode=0x100 | 0x800)
    else:
        folder = Path(QtCore.QCoreApplication.applicationDirPath()).parent / 'Frameworks'
        hb = C.CDLL(str(folder / 'libharfbuzz.0.dylib'))
    ptr, uint, integer = C.c_void_p, C.c_uint32, C.c_int32
    def bind(name, result, *args):
        func = getattr(hb, 'hb_' + name)
        func.restype, func.argtypes = result, args
    bind('blob_create', ptr, C.c_char_p, uint, integer, ptr, ptr)
    bind('face_create', ptr, ptr, uint)
    bind('ot_layout_table_get_feature_tags', uint, ptr, uint, uint, ptr, ptr)
    bind('font_create', ptr, ptr)
    bind('ot_font_set_funcs', None, ptr)
    bind('buffer_create', ptr)
    bind('buffer_add_utf32', None, ptr, C.POINTER(uint), integer, uint, integer)
    bind('buffer_set_direction', None, ptr, integer)
    bind('buffer_set_script', None, ptr, uint)
    bind('buffer_guess_segment_properties', None, ptr)
    bind('shape', None, ptr, ptr, ptr, uint)
    bind('buffer_get_length', uint, ptr)
    bind('buffer_get_glyph_infos', C.POINTER(uint * 5), ptr, ptr)
    bind('buffer_get_glyph_positions', C.POINTER(integer * 5), ptr, ptr)
    bind('font_get_glyph_v_advance', integer, ptr, uint)
    bind('font_get_glyph_v_origin', integer, ptr, uint, ptr, ptr)
    for kind in ('blob', 'face', 'font', 'buffer'):
        bind(kind + '_destroy', None, ptr)
    return hb


try:
    hb = _bind()
except (AttributeError, OSError) as error:
    hb = None
    print(f'Vertical Metrics: HarfBuzz 로드 실패. 설치기를 다시 실행하세요. {error}')


def _font(package, cmap, order, tags):
    # A small layout-only face. The stored OT glyph IDs refer to FL's glyph order.
    builder = FontBuilder(int(package.upm))
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap(cmap)
    font = builder.font
    font.recalcBBoxes = False
    for entry in fontpr.get_opentype_tables(font_id=package.fgId, tags=tags, include_data=True)['tables']:
        tag = entry['tag']
        font[tag] = DefaultTable(tag)
        font[tag].data = b64decode(entry['data_base64'])
    data = BytesIO()
    font.save(data)
    raw = data.getvalue()
    blob = hb.hb_blob_create(raw, len(raw), 0, None, None)
    face = hb.hb_face_create(blob, 0)
    hb.hb_blob_destroy(blob)
    available = set()
    for table in ('GSUB', 'GPOS'):
        tag = int.from_bytes(table.encode(), 'big')
        read = hb.hb_ot_layout_table_get_feature_tags
        count = C.c_uint32(read(face, tag, 0, None, None))
        features = (C.c_uint32 * count.value)()
        read(face, tag, 0, C.byref(count), features)
        available.update(t.to_bytes(4, 'big').decode('ascii', 'replace') for t in features)
    font = hb.hb_font_create(face)
    hb.hb_face_destroy(face)
    hb.hb_ot_font_set_funcs(font)
    return font, available


def _shape(font, codes, options, default_script=False):
    buf = hb.hb_buffer_create()
    try:
        n = len(codes)
        hb.hb_buffer_add_utf32(buf, (C.c_uint32 * n)(*codes), n, 0, n)
        hb.hb_buffer_set_direction(buf, 6)  # TTB
        if default_script:
            hb.hb_buffer_set_script(buf, int.from_bytes(b'Zzzz', 'big'))
        hb.hb_buffer_guess_segment_properties(buf)
        tags = {'vert': False, 'vrt2': False, 'vkrn': True, 'liga': True, 'clig': True, 'calt': True}
        tags.update(options)
        tags['kern'] = tags['vrtr'] = False
        features = ((C.c_uint32 * 4) * len(tags))()
        for index, (tag, enabled) in enumerate(tags.items()):
            features[index][:] = int.from_bytes(tag.encode(), 'big'), int(enabled), 0, 0xffffffff
        hb.hb_shape(font, buf, features, len(tags))
        infos = hb.hb_buffer_get_glyph_infos(buf, None)
        positions = hb.hb_buffer_get_glyph_positions(buf, None)
        result = []
        for i in range(hb.hb_buffer_get_length(buf)):
            gid, _, cluster, _, _ = infos[i]
            _, ay, x, y, _ = positions[i]
            # Remove the layout face's nominal metrics. Only OT adjustments survive.
            vx, vy = C.c_int32(), C.c_int32()
            hb.hb_font_get_glyph_v_origin(font, gid, C.byref(vx), C.byref(vy))
            x, y = x + vx.value, y + vy.value
            delta = hb.hb_font_get_glyph_v_advance(font, gid) - ay
            result.append((cluster, gid, delta, x, y))
        return result
    finally:
        hb.hb_buffer_destroy(buf)


def layout(package, names, lines, options):
    """Return input index, output glyph and vertical positioning adjustments."""
    rows = lines or (0,) * len(names)
    fg = package.fgPackage
    codes = {name: getattr(fg[name], 'unicode', None) if name and not name.endswith('.vert') else None
             for name in set(names)}
    cmap = {cp: name for name, cp in codes.items() if cp}
    runs = []
    for i, name in enumerate(names):
        cp = codes[name]
        kind = script(chr(cp)) if cp else None
        if kind in ('Zyyy', 'Zinh') and i and rows[i] == rows[i-1]:
            kind = runs[-1][1]
        runs.append((rows[i], kind, i if not cp else None))
    font = None
    available = set()
    try:
        stored = fg.tables.keys()
        tags = [t for t in ('GSUB', 'GPOS', 'GDEF') if t in stored]
        if hb and tags:
            order = package.glyphOrder
            font, available = _font(package, cmap, order, tags)
        result = []
        for (_, _, single), indices in groupby(range(len(names)), runs.__getitem__):
            group = list(indices)
            if font and single is None:
                text = [codes[names[i]] for i in group]
                shaped = _shape(font, text, options)
                # Some fonts register vrt2 only under DFLT and locl alone under latn.
                if options.get('vrt2') and 'vrt2' in available and all(
                        order[gid] == names[group[i]] for i, gid, *_ in shaped):
                    fallback = _shape(font, text, options, default_script=True)
                    if fallback != _shape(font, text, dict(options, vrt2=False), default_script=True):
                        shaped = fallback
                if shaped and all(0 < gid < len(order) for _, gid, *_ in shaped):
                    result.extend((group[index], order[gid], delta, x, y)
                                  for index, gid, delta, x, y in shaped)
                    continue
            result.extend((i, names[i], 0, 0, 0) for i in group)
        return result, available
    finally:
        if font:
            hb.hb_font_destroy(font)
