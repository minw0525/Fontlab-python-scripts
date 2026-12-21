"""Prepare one detached, non-master layer from a Font History record."""
from copy import deepcopy
import json


def backup_name(master, revision, taken):
    if not master or any(mark in master for mark in ('@', '#', '|temp|')):
        raise ValueError('일반 마스터를 선택하세요.')
    stem = f'{master} backup {revision[:7]}'
    used = {name.casefold() for name in taken}
    name = stem
    i = 2
    while name.casefold() in used:
        name = f'{stem} ({i})'
        i += 1
    return name


def native_sources(value, master):
    """Resolve implicit source layers before renaming the detached backup."""
    if isinstance(value, list):
        for item in value:
            yield from native_sources(item, master)
    if not isinstance(value, dict):
        return
    if value.keys() & {'image', 'imageId', 'sticker', 'imageData', 'svg', 'SVG'}:
        raise ValueError('이미지가 포함된 레이어는 지원하지 않습니다.')
    if (value.keys() & {'reference', 'ref', 'href'} or
            isinstance(value.get('elementData'), str)):
        raise ValueError('공유 요소의 원본 정의가 필요합니다.')
    if 'component' in value:
        component = value['component']
        if not isinstance(component, dict) or not component.get('glyphName'):
            raise ValueError('컴포넌트 원본을 확인하세요.')
        if not component.get('layerName'):
            component['layerName'] = master
        yield component['glyphName'], component['layerName']
    for skin in value.get('skinShapes', {}).values():
        if not skin.get('glyph'):
            raise ValueError('스킨 원본을 확인하세요.')
        if skin.get('layer') and skin['layer'] != master:
            raise ValueError('다른 마스터를 참조하는 스킨은 지원하지 않습니다.')
        yield skin['glyph'], master
    for child in value.values():
        yield from native_sources(child, master)


def prepare(data, glyph, master):
    if data['glyph']['name'] != glyph:
        raise ValueError('글립 이름이 일치하지 않습니다.')
    layers = [layer for layer in data['glyph']['layers'] if layer.get('name') == master]
    outline = data['outlines'].get(master)
    if len(layers) != 1 or outline is None:
        raise ValueError('같은 이름의 마스터를 찾을 수 없습니다.')
    raw = deepcopy(layers[0])
    elements = raw.get('elements', [])
    if (raw.get('autoRecipe') and not elements) or any(not isinstance(e, dict) for e in elements):
        raise ValueError('독립된 편집 요소가 없습니다.')
    sources = list(native_sources(elements, master))
    for key in ('active', 'autoRecipe', 'sourceLocation', 'id', 'label', 'metricsLeft',
                'metricsRight', 'metricsWidth'):
        raw.pop(key, None)
    raw.update(flags=4, advanceWidth=outline['width'])
    return raw, sources


def restore(target, revision, raw, sources, panel_title):
    import fontlab as fl
    from PythonQt import QtCore

    font_id, source, name, master = target
    pkg = fl.flWorkspace.instance().currentPackage
    font = fl.CurrentFont()
    if pkg.path != source or font.id != font_id or pkg.fgId != font_id:
        raise ValueError('문서가 바뀌었습니다.')
    glyph = fl.flGlyph(font[name])
    current = glyph.getLayerByName(master)
    if glyph.name != name or not current or not current.isMasterLayer:
        raise ValueError('복원할 마스터를 선택하세요.')
    title = backup_name(master, revision, [l.name for l in glyph.layers] +
                        list(pkg.masters))
    for base, source_layer in sources:
        if base == name or font[base] is None:
            raise ValueError('원본 글립을 확인하세요 · ' + base)
        if source_layer in pkg.masters and not fl.flGlyph(font[base]).getLayerByName(source_layer):
            raise ValueError('원본 레이어가 없습니다 · ' + base + ' / ' + source_layer)
    # FL resolves skin sources against the layer name during deserialization.
    payload = dict(dataType='com.fontlab.objects', upm=int(pkg.upm), layer=raw)
    buf = QtCore.QByteArray(json.dumps(payload, allow_nan=False).encode('utf-8'))
    objects = fl.flModelProducer.getObjectsFromJsonData(buf)
    if not objects or len(objects) != 1 or not isinstance(objects[0], fl.flLayer):
        raise ValueError('FontLab에서 레이어를 읽지 못했습니다.')
    layer = objects[0]
    layer.name = title
    if (layer.name != title or not layer.isService or layer.isMasterLayer or layer.autoLayer
            or abs(layer.advanceWidth - raw['advanceWidth']) > .001
            or len(layer.anchors) != len(raw.get('anchors', []))
            or len(layer.shapes) != len(raw.get('elements', []))):
        raise ValueError('복원 데이터 불일치로 추가를 취소했습니다.')
    # addLayer activates the new layer even when appending to the end.
    glyph.addLayer(layer)
    try:
        current.setActive()
        if sources:
            # Only shapes attached after their layer has an owner get live component paths.
            clones = [s.clone() for s in layer.shapes]
            # FL's clone() can set a component lock even for an unlocked source.
            for shape, element in zip(clones, raw['elements']):
                shape.contentLocked = bool(element.get('locked', False))
            layer.removeAllShapes()
            layer.addShapes(clones)
            layer.bindDependencies()
            glyph.changed()
            glyph.update()
    except Exception:
        glyph.removeLayer(layer)
        current.setActive()
        raise
    fl.flItems.notifyChangesApplied(panel_title + ' · ' + title, glyph, True)
    fl.Update(glyph)
    return title
