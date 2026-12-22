"""Write vertical metrics to a separate static or variable OpenType file."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from fontlab_private.fontTools.fontBuilder import FontBuilder
from fontlab_private.fontTools.pens.boundsPen import BoundsPen
from fontlab_private.fontTools.ttLib import TTFont
from fontlab_private.fontTools.ttLib.tables.DefaultTable import DefaultTable

LIB_KEY = 'com.Minwoo.VerticalMetrics'
ORIGIN = LIB_KEY + '.verticalOrigin'
EXPORT_DISABLED = LIB_KEY + '.exportDisabled'
_sources = {}
_installed = False


def _master_location(font, package, master):
    from fontlab_private.fontTools.misc.fixedTools import floatToFixedToFloat

    # FL9 locations are design coordinates. Applying avar again would move them.
    axes = {a.tag: a for a in package.axes}
    position = package.location(master)
    location = {}
    for axis in font['fvar'].axes:
        a = axes.get(axis.axisTag)
        if a is None or position[a.shortName] is None:
            raise ValueError(f'{master} · {axis.axisTag} 좌표 없음')
        location[a.tag] = floatToFixedToFloat(a.normalize(position[a.shortName]), 14)

    return location


def _master_metrics(font, package, master):
    from fontlab_private.fontTools.misc.roundTools import otRound
    from fontlab_private.fontTools.varLib.models import supportScalar
    from fontlab_private.fontTools.varLib.varStore import VarStoreInstancer

    location = _master_location(font, package, master)
    vvar = font['VVAR'].table if 'VVAR' in font else None
    if vvar:
        deltas = VarStoreInstancer(vvar.VarStore, font['fvar'].axes, location)
    gvar = font.get('gvar')

    def adjust(name, height, origin):
        if gvar:
            # The last two phantom points give the vertical origin and end.
            top = bottom = 0
            for variation in gvar.variations[name]:
                scalar = supportScalar(location, variation.axes)
                if scalar:
                    upper, lower = variation.coordinates[-2:]
                    if upper is not None:
                        top += upper[1] * scalar
                    if lower is not None:
                        bottom += lower[1] * scalar
            origin += top
            if not vvar:
                height += top - bottom
        if vvar:
            index = (vvar.AdvHeightMap.mapping[name] if vvar.AdvHeightMap is not None
                     else font.getGlyphID(name))
            height += deltas[index]
            if vvar.VOrgMap is not None and 'CFF2' in font:
                origin += deltas[vvar.VOrgMap.mapping[name]]
        return otRound(height), otRound(origin)
    return adjust


def _read_vertical(package, path):
    font = TTFont(BytesIO(Path(path).read_bytes()), lazy=True)
    if 'vmtx' not in font or font['head'].unitsPerEm != package.upm:
        return None
    adjustments = {}
    if 'fvar' in font:
        adjustments = {m: _master_metrics(font, package, m) for m in package.masters}
    elif len(package.masters) != 1:
        return None
    vertical = font['vmtx'].metrics
    vorg = font.get('VORG')
    order = font.getGlyphOrder()
    names = package.glyphOrder
    # FL9 can rename CID glyphs. Verify the order against cmap before using
    # it for unencoded alternates, and keep the mapping stable across edits.
    aliases = {}
    aligned = len(names) == len(order)
    for cp, name in (font.getBestCmap() or {}).items():
        glyph = package.findUnicode(cp)
        if glyph is None:
            aligned = False
            continue
        aliases[glyph.name] = name
        if aligned and names[font.getGlyphID(name)] != glyph.name:
            aligned = False
    if aligned and aliases:
        aliases.update(zip(names, order))
    glyphs = font.getGlyphSet() if vorg is None and 'glyf' not in font else None

    @lru_cache(maxsize=None)
    def base(name):
        if name not in vertical:
            return None
        height, top = vertical[name]
        if vorg is not None:
            return height, vorg[name]
        if glyphs is None:
            ymax = getattr(font['glyf'][name], 'yMax', 0)
        else:
            pen = BoundsPen(glyphs)
            glyphs[name].draw(pen)
            ymax = round(pen.bounds[3]) if pen.bounds else 0
        return height, ymax + top

    def read(glyph_name, master):
        name = aliases.get(glyph_name, glyph_name)
        pair = base(name)
        if not adjustments or pair is None:
            return pair
        adjust = adjustments.get(master)
        return adjust(name, *pair) if adjust else None
    return read


def vertical_source(package):
    path = package.path
    if not path or not path.lower().endswith(('.otf', '.ttf')):
        return None
    key = package.fgId, path, package.upm
    if key not in _sources:
        if len(_sources) >= 4:
            _sources.pop(next(iter(_sources)))
        try:
            _sources[key] = _read_vertical(package, path)
        except Exception as error:
            print('Vertical Metrics · 원본 vmtx 읽기 실패', path, error)
            _sources[key] = None
    return _sources[key]


def set_origin(layer, origin):
    layer.lib = {**layer.lib, ORIGIN: origin}


def metrics(package, layer):
    height = layer.advanceHeight if layer.hasAdvanceHeight else package.upm
    origin = layer.lib.get(ORIGIN)
    if origin is not None:
        return round(height), round(origin)
    read = vertical_source(package)
    source = read(layer.glyph.name, layer.name) if read else None
    if source is not None:
        # FL9 9.1 can import the ascender as an explicit advance on every layer.
        if not layer.hasAdvanceHeight or height == package.ascender_value:
            return source
        return round(height), source[1]
    return round(height), round(package.ascender_value)


def import_vertical(package):
    try:
        read = vertical_source(package)
        if not read:
            return
        # Enumerating layers loads lazy masters, including unencoded alternates.
        for name in package.glyphOrder:
            for layer in package[name].layers:
                if not layer.isMasterLayer or layer.isLocked:
                    continue
                saved = layer.lib.get(ORIGIN)
                if saved is not None and layer.hasAdvanceHeight:
                    continue
                pair = read(name, layer.name)
                if pair is None:
                    continue
                height, origin = pair
                if not layer.hasAdvanceHeight or layer.advanceHeight == package.ascender_value:
                    layer.advanceHeight = height
                if saved is None:
                    set_origin(layer, origin)
    except Exception as error:
        print('Vertical Metrics · vmtx 자동 적용 실패', error)


def _after_read(package):
    import fontlab as fl
    from PythonQt import QtCore
    # TTF master layers may still be missing inside packageReaded.
    font_id = package.fgId

    def apply():
        current = fl.flWorkspace.instance().findPackageId(font_id)
        if current is not None:
            import_vertical(current)
    QtCore.QTimer.singleShot(0, apply)


def install_auto_import():
    global _installed
    if _installed:
        return
    import fontlab as fl
    fl.flItems.instance().qobject.packageReaded.connect(_after_read)
    _installed = True
    for item in fl.flWorkspace.instance().packages() or ():
        _after_read(fl.flPackage(item))


def vertical_name(package, name, master):
    if not name.endswith('.vert'):
        alternate = package[name + '.vert']
        if alternate is not None and alternate.getLayerByName(master) is not None:
            return alternate.name
    return name


def add_vertical_features(font, pairs):
    """Append missing singles without replacing unrelated lookups or language systems."""
    if not pairs:
        return
    from fontlab_private.fontTools.varLib.featureVars import (
        buildFeatureRecord, buildGSUB, buildSubstitutionLookups, sortFeatureList)

    if 'GSUB' not in font:
        font['GSUB'] = buildGSUB()
    table = font['GSUB'].table
    scripts = table.ScriptList.ScriptRecord
    if not any(s.ScriptTag == 'DFLT' for s in scripts):
        scripts.append(buildGSUB().table.ScriptList.ScriptRecord[0])
        scripts.sort(key=lambda s: s.ScriptTag)
    features = table.FeatureList.FeatureRecord
    lookups = table.LookupList.Lookup
    generated = {}

    def lookup_for(mapping):
        key = tuple(sorted(mapping.items()))
        if key not in generated:
            generated.update(buildSubstitutionLookups(table, [key], processLast=True))
        return generated[key]

    for tag in ('vert', 'vrt2'):
        for record in features:
            if record.FeatureTag != tag:
                continue
            missing = pairs.copy()
            indices = record.Feature.LookupListIndex
            for index in indices:
                lookup = lookups[index]
                for sub in lookup.SubTable:
                    if lookup.LookupType == 7:
                        sub = sub.ExtSubTable
                    for base, dest in getattr(sub, 'mapping', {}).items():
                        if base in pairs:
                            if pairs[base] != dest:
                                raise ValueError(f'{tag} 충돌 · {base} → {dest} / {pairs[base]}')
                            missing.pop(base, None)
            if missing:
                indices.append(lookup_for(missing))

        fallback = None
        for item in scripts:
            script = item.Script
            if script.DefaultLangSys is None:
                script.DefaultLangSys = buildGSUB().table.ScriptList.ScriptRecord[0].Script.DefaultLangSys
            for lang in [script.DefaultLangSys] + [r.LangSys for r in script.LangSysRecord]:
                ids = lang.FeatureIndex
                if any(features[n].FeatureTag == tag for n in ids + [lang.ReqFeatureIndex] if n != 0xFFFF):
                    continue
                if fallback is None:
                    fallback = len(features)
                    features.append(buildFeatureRecord(tag, [lookup_for(pairs)]))
                ids.append(fallback)
    sortFeatureList(table)


def _variation_model(font, package, masters):
    from fontlab_private.fontTools.varLib.models import VariationModel

    axes = {a.tag: a for a in package.axes}
    tags = [a.axisTag for a in font['fvar'].axes]
    if len(masters) < 2 or set(tags) != set(axes):
        raise ValueError('가변 폰트의 축과 원본 마스터 구성을 확인하세요.')
    for axis in font['fvar'].axes:
        a = axes[axis.axisTag]
        ranges = zip((a.minimal, a.default, a.maximum),
                     (axis.minValue, axis.defaultValue, axis.maxValue))
        if any(abs(x - y) > .01 for x, y in ranges):
            raise ValueError(f'{a.tag} 축 범위 또는 기본값이 다릅니다.')
    locations = [_master_location(font, package, m) for m in masters]
    if not any(not any(loc.values()) for loc in locations):
        raise ValueError('가변 폰트의 기본 위치에 해당하는 마스터가 없습니다.')
    return VariationModel(locations, axisOrder=tags)


def _set_phantoms(font, name, supports, heights, origins):
    from fontlab_private.fontTools.ttLib.tables.TupleVariation import TupleVariation

    gvar = font['gvar']
    variations = gvar.variations[name]
    # Preserve outline and horizontal deltas. Replace only the last two Y deltas.
    for var in variations:
        for i in (-2, -1):
            point = var.coordinates[i]
            if point is not None and point[1]:
                var.coordinates[i] = (point[0], 0)
    for support, height, origin in zip(supports, heights, origins):
        if not height and not origin:
            continue
        var = next((v for v in variations if v.axes == support), None)
        if var is None:
            count = gvar.getNumPoints_(font['glyf'][name])
            var = TupleVariation(support, [None] * count)
            variations.append(var)
        for i, dy in ((-2, origin), (-1, origin - height)):
            point = var.coordinates[i]
            var.coordinates[i] = (point[0] if point else 0, dy)


def _write_variations(font, model, values):
    from fontlab_private.fontTools.misc.roundTools import otRound
    from fontlab_private.fontTools.ttLib import newTable
    from fontlab_private.fontTools.ttLib.tables import otTables
    from fontlab_private.fontTools.varLib.builder import buildVarIdxMap
    from fontlab_private.fontTools.varLib.varStore import OnlineVarStoreBuilder

    order = font.getGlyphOrder()
    store = OnlineVarStoreBuilder(model.axisOrder)
    store.setModel(model)
    advances, origins = [], []
    for name in order:
        heights, tops = zip(*values[name])
        dh = model.getDeltas(heights, round=otRound)[1:]
        dy = model.getDeltas(tops, round=otRound)[1:]
        advances.append(store.storeDeltas(dh))
        if 'glyf' in font:
            _set_phantoms(font, name, model.supports[1:], dh, dy)
        else:
            origins.append(store.storeDeltas(dy))

    font['VVAR'] = newTable('VVAR')
    table = font['VVAR'].table = otTables.VVAR()
    table.Version = 0x00010000
    table.VarStore = store.finish()
    table.AdvHeightMap = buildVarIdxMap(advances, order)
    table.TsbMap = table.BsbMap = None
    table.VOrgMap = buildVarIdxMap(origins, order) if origins else None


def export_copy(filename, package, master):
    source = Path(filename)
    target = source.with_name(source.stem + '-vertical' + source.suffix)
    if master is None:
        number = 2
        while target.exists():
            target = source.with_name(f'{source.stem}-vertical-{number}{source.suffix}')
            number += 1
    elif target.exists():
        raise ValueError('이미 있는 파일입니다 · ' + target.name)
    original = source.read_bytes()
    font = TTFont(BytesIO(original), recalcTimestamp=False)
    variable = 'fvar' in font
    if font.flavor or not ('glyf' in font or 'CFF ' in font or 'CFF2' in font):
        raise ValueError('TTF 또는 OTF를 선택하세요.')
    if variable:
        if not ('CFF2' in font or ('glyf' in font and 'gvar' in font)):
            raise ValueError('가변 윤곽 테이블을 찾을 수 없습니다.')
        masters = package.masters
        model = _variation_model(font, package, masters)
        master = masters[model.reverseMapping[0]]
        values = {}
    elif master is None:
        master = package.master
        if len(package.masters) > 1:
            style = font['name'].getBestSubFamilyName()
            if style != master:
                raise ValueError(f'출력 스타일 {style}과 활성 마스터 {master}가 다릅니다.')
    upm = int(package.upm)
    if font['head'].unitsPerEm != upm:
        raise ValueError('현재 폰트와 UPM이 다릅니다.')
    cmap = {name: cp for cp, name in font.getBestCmap().items()}
    glyphs = font.getGlyphSet()
    vertical, origins, exported = {}, {}, {}
    for name in font.getGlyphOrder():
        glyph = package.findUnicode(cmap[name]) if name in cmap else package[name]
        # FontLab adds null, CR and space to exports even when absent in the source.
        if glyph is None and cmap.get(name) in (0, 13, 32):
            advance = font['hmtx'][name][0] if cmap[name] == 32 else 0
            vertical[name] = (advance, 0)
            origins[name] = 0
            if variable:
                values[name] = [(advance, 0)] * len(masters)
            continue
        if variable:
            layers = {l.name: l for l in glyph.layers if l.isMasterLayer} if glyph is not None else {}
            for m in masters:
                if m not in layers:
                    raise ValueError(f'{m}에서 {name}을 찾지 못했습니다.')
            values[name] = [metrics(package, layers[m]) for m in masters]
            layer = layers[master]
        else:
            layer = glyph.getLayerByName(master) if glyph is not None else None
        if layer is None:
            raise ValueError(f'{master}에서 {name}을 찾지 못했습니다.')
        if abs(layer.advanceWidth - font['hmtx'][name][0]) > 1:
            raise ValueError(f'{name} 폭이 다릅니다. 같은 마스터로 다시 출력하세요.')
        exported[glyph.name] = name
        height, origin = metrics(package, layer)
        if 'glyf' in font:
            ymax = getattr(font['glyf'][name], 'yMax', 0)
        else:
            pen = BoundsPen(glyphs)
            glyphs[name].draw(pen)
            ymax = round(pen.bounds[3]) if pen.bounds else 0
        vertical[name] = (height, origin - ymax)
        origins[name] = origin
    pairs = {base: exported[name + '.vert'] for name, base in exported.items()
             if not name.endswith('.vert') and name + '.vert' in exported}
    add_vertical_features(font, pairs)
    fb = FontBuilder(font=font)
    fb.setupVerticalMetrics(vertical)
    if 'vhea' not in font:
        fb.setupVerticalHeader(tableVersion=0x00011000, ascent=upm // 2,
                               descent=upm // 2 - upm, caretSlopeRun=1)
    if 'CFF ' in font or 'CFF2' in font:
        fb.setupVerticalOrigins(origins)
    if variable:
        _write_variations(font, model, values)
    if 'DSIG' in font and font['DSIG'].usNumSigs:
        raise ValueError('서명된 폰트입니다. 서명 전 파일을 선택하세요.')
    # Compile vmtx before vhea, which needs the resulting numberOfVMetrics.
    # Leave all other tables raw so CFF outlines and layout are not recompiled.
    output = TTFont(BytesIO(original), recalcTimestamp=False)
    tags = ['vmtx', 'vhea', 'VORG']
    if variable:
        tags.append('VVAR')
        if 'glyf' in font:
            tags.append('gvar')
    if pairs:
        tags.append('GSUB')
    for tag in tags:
        if tag in font:
            output[tag] = DefaultTable(tag)
            output[tag].data = font.getTableData(tag)
    data = BytesIO()
    output.save(data)
    data.seek(0)
    check = TTFont(data)
    if check['vmtx'].metrics != vertical or check['hmtx'].metrics != font['hmtx'].metrics:
        raise ValueError('출력 메트릭 확인 실패')
    if 'VORG' in check and any(check['VORG'][n] != v for n, v in origins.items()):
        raise ValueError('세로 원점 확인 실패')
    if variable:
        for i, m in enumerate(masters):
            adjust = _master_metrics(check, package, m)
            for name, expected in values.items():
                if adjust(name, vertical[name][0], origins[name]) != expected[i]:
                    raise ValueError(f'{m} · {name} 가변 세로 메트릭 확인 실패')
    if pairs:
        records = check['GSUB'].table.FeatureList.FeatureRecord
        if not {'vert', 'vrt2'}.issubset(r.FeatureTag for r in records):
            raise ValueError('세로쓰기 피처 확인 실패')
    with target.open('xb') as out:
        out.write(data.getvalue())
    return target


def has_vertical_data(package):
    names = set(package.glyphOrder)
    if any(n.endswith('.vert') and not n.endswith('.vert.vert') and n[:-5] in names for n in names):
        return True
    if vertical_source(package) is not None:
        return True
    # FL9 also sets hasAdvanceHeight on plain horizontal fonts.
    return any(layer.isMasterLayer and layer.lib.get(ORIGIN) is not None
               for name in names for layer in package[name].layers)


def postprocess(data):
    import json
    import fontlab as fl

    job = json.loads(data)
    paths = [Path(output['path']) for output in job.get('outputs', ())
             if not output.get('web') and output['path'].lower().endswith(('.ttf', '.otf'))]
    if not paths:
        return
    source = job.get('font')
    if not source:
        print('Vertical Metrics · 먼저 원본 폰트를 저장하세요.')
        return
    packages = [fl.flPackage(obj) for obj in fl.flWorkspace.instance().packages()]
    matches = [p for p in packages if p.path and Path(p.path).resolve() == Path(source).resolve()]
    if len(matches) != 1:
        print('Vertical Metrics · 내보낸 원본 문서를 식별할 수 없습니다.', source)
        return
    if matches[0].packageLib.get(EXPORT_DISABLED) or not has_vertical_data(matches[0]):
        return
    for path in paths:
        try:
            target = export_copy(path, matches[0], None)
            print('Vertical Metrics ·', target)
        except Exception as error:
            print('Vertical Metrics ·', path.name, str(error))
