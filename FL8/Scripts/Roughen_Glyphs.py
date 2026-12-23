#FLM: MW: Roughen Glyphs
"""Current-glyph lettering for FontLab 8. Geometry uses a 2048 em, y down."""

import hashlib
import json
import math
import os
import sys
from bisect import bisect_right
from itertools import accumulate
from typing import NamedTuple

import fontlab as fl
from PythonQt import QtCore, QtGui


app_version = '1.4.1'
TITLE = 'Roughen Glyphs'
app_name = f'Minwoo | {TITLE}'
LIB_KEY = 'com.Minwoo.RoughenGlyphs'
GROUPS = (
    ('획 굵기', ('굵기', '획 대비', '필압 변화', '획의 휨')),
    ('테두리 질감', ('결 깊이', '결 밀도', '각짐', '코너 반경')),
)
DEFAULTS = (5, 75, 72, 55, 40, 57, 55, 48)
BATCH = 6


# Keep the stylesheet local to this dialog and its child widgets.
STYLE = """
QDialog, QWidget {
    background: #202020;
    color: #ddd;
    font-size: 15px;
}
QLabel, QCheckBox, QSlider { background: transparent; }
QLabel[heading="true"], QGroupBox { font-weight: 600; }
QLabel#seed, QLabel#notice { font-size: 13px; color: #c7c9cc; }
QGroupBox {
    background: #313233;
    border: 1px solid #464849;
    border-radius: 5px;
    margin-top: 22px;
    padding: 2px 3px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    spacing: 6px;
}
QCheckBox { spacing: 6px; }
QCheckBox::indicator, QGroupBox::indicator { width: 15px; height: 15px; }
QPushButton {
    min-height: 30px;
    padding: 0 12px;
    border: 1px solid #5e5e5e;
    border-radius: 5px;
}
QPushButton:hover { background: #393a3c; border-color: #858585; }
QPushButton:pressed { background: #484a4d; }
QPushButton#newSeed { min-height: 23px; padding: 0 6px; }
QPushButton#apply { background: #2469c8; border-color: #397ddd; color: white; font-weight: 600; }
QPushButton#apply:hover { background: #2874dc; }
QPushButton#apply:pressed { background: #1956ae; }
QPushButton:disabled, QPushButton#apply:disabled {
    background: #2a2a2a; color: #888; border-color: #404040;
}
QPushButton:focus, QPushButton#apply:focus, QSpinBox:focus { border-color: #85baff; }
QLabel:disabled, QCheckBox:disabled, QSpinBox:disabled { color: #909194; }
QSpinBox {
    min-height: 23px;
    padding-left: 6px;
    background: #1a1b1c;
    border: 1px solid #48494b;
    border-radius: 3px;
    selection-background-color: #2469c8;
}
QSpinBox QLineEdit { background: transparent; }
QSlider::groove:horizontal { height: 4px; border-radius: 2px; background: #64676b; }
QSlider::sub-page:horizontal { background: #91b9ec; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 14px; margin: -5px 0; background: #f0f0f0; border-radius: 7px;
}
QSlider::handle:horizontal:focus { background: #a5d1ff; }
QSlider::handle:horizontal:disabled { background: #838485; }
QSlider::sub-page:horizontal:disabled { background: #64676b; }
QTableWidget { border: 1px solid #494a4b; background: #292a2b; selection-background-color: #3585fd; }
QTableWidget::item:selected { background: #3585fd; }
QFrame#divider { color: #494a4b; background: #494a4b; border: none; }
"""


class Settings(NamedTuple):
    """Immutable snapshot, including values behind disabled groups."""
    values: tuple = DEFAULTS
    enabled: tuple = (True, True)
    seeds: tuple = (7, 7)
    collapse: bool = False
    simplify: bool = False

    def controls(self):
        return tuple(v if self.enabled[i // 4] else 0 for i, v in enumerate(self.values))

    def variable(self, locks=(False, False)):
        values = self.controls()
        return (not locks[0] and bool(values[2] or values[3]),
                not locks[1] and bool(values[4]))

    def variant(self, locks, new_seed):
        seeds = tuple(new_seed if vary else seed
                      for seed, vary in zip(self.seeds, self.variable(locks)))
        return self._replace(seeds=seeds)


class Preferences(NamedTuple):
    effect: Settings = Settings()
    locks: tuple = (False, False)
    nodes: bool = False
    overlay: bool = False
    mask: bool = False
    serial: int = 7

    def to_lib(self):
        # FontLab stores these as nested dictionaries and arrays, including booleans.
        return dict(self._asdict(), effect=self.effect._asdict())

    @classmethod
    def decode(cls, data):
        # FontLab 8 reads VFJ numbers as floats, including integral slider values.
        def integer(value):
            if type(value) is int or (type(value) is float and value.is_integer()):
                return int(value)
            raise ValueError('Expected a whole number')

        # Ignore malformed or incompatible entries without writing over them on open.
        try:
            if isinstance(data, str):  # v1.2.0 local settings
                data = json.loads(data)
            effect = data['effect']
            values = tuple(map(integer, effect['values']))
            enabled = tuple(effect['enabled'])
            seeds = tuple(map(integer, effect['seeds']))
            locks = tuple(data['locks'])
            serial = integer(data['serial'])
            flags = enabled + locks + (effect['collapse'], effect['simplify'],
                                       data['nodes'], data['overlay'], data['mask'])
            if (len(values) != len(DEFAULTS) or not len(enabled) == len(seeds) == len(locks) == 2
                    or any(type(v) is not bool for v in flags)
                    or any(not (-100 if i == 0 else 0) <= v <= 100
                           for i, v in enumerate(values))
                    or not 7 <= serial <= 2**31 - 1
                    or any(not 0 <= v <= serial for v in seeds)):
                return cls()
            settings = Settings(values, enabled, seeds, effect['collapse'], effect['simplify'])
            return cls(settings, locks, data['nodes'], data['overlay'], data['mask'], serial)
        except (KeyError, TypeError, ValueError):
            return cls()


def legacy_font_key(path):
    if not path or not os.path.isabs(path):
        return None
    path = os.path.normcase(os.path.realpath(path))
    return 'Minwoo/RoughenGlyphs/fonts/' + hashlib.sha256(path.encode('utf-8')).hexdigest()


def active_package():
    package = fl.flWorkspace.instance().currentPackage
    if package is None or fl.CurrentFont() is None:
        return None
    return package


def read_preferences(package):
    library = package.packageLib
    if LIB_KEY in library:
        return Preferences.decode(library[LIB_KEY])
    key = legacy_font_key(str(package.path or ''))
    if key:
        return Preferences.decode(QtCore.QSettings().value(key, ''))
    return Preferences()


def write_preferences(package, state):
    # Read the current library on every write so edits by other scripts survive.
    library = dict(package.packageLib)
    library[LIB_KEY] = state.to_lib()
    package.packageLib = library
    package.changed()


def mix(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = min(1., max(0., t))
    return t * t * (3 - 2 * t)


def noise(i, key):
    # Stable across previews, independent of FontLab's global random state.
    z = ((131 + i) * 0x9E3779B1 ^ (173 + key) * 0x85EBCA77) & 0xFFFFFFFF
    z = ((z ^ (z >> 16)) * 0x7FEB352D) & 0xFFFFFFFF
    z = ((z ^ (z >> 15)) * 0x846CA68B) & 0xFFFFFFFF
    return (z ^ (z >> 16)) / 4294967296


def field(x, y, key):
    i, j = math.floor(x), math.floor(y)
    u, v = smooth(x - i), smooth(y - j)
    a = i + j * 8191
    return 2 * mix(mix(noise(a, key), noise(a + 1, key), u),
                   mix(noise(a + 8191, key), noise(a + 8192, key), u), v) - 1


def blur(values, radius):
    """Periodic box filter with a fractional radius, including across the seam."""
    n = len(values)
    radius = min(radius, (n - 3) / 2)
    if radius <= 0:
        return values
    k = int(radius)
    f = radius - k
    total = sum(values[i] for i in range(-k, k + 1))
    out = []
    for i in range(n):
        right = values[(i + k + 1) % n]
        out.append((total + f * (values[i - k - 1] + right)) / (2 * radius + 1))
        total += right - values[i - k]
    return out


def soften(values, radius):
    return blur(blur(values, radius), radius)


def grain(n, length, key, density, sharpness):
    """Fade extra knots into a fixed pattern as the density increases."""
    count = max(4, round(length / 51))
    knots = []
    for j in range(count):
        weight = smooth((density * 1.12 - noise(j, key + 1)) / .16) if j % 6 else 1
        if weight:
            s = (j + .18 + .64 * noise(j, key)) * n / count
            depth = (.22 + .78 * noise(j, key + 2)) * (1 if noise(j, key + 3) < .5 else -1)
            knots.append((s, depth, weight, noise(j, key + 4)))
    pts = [(s + shift, d, w, bias) for shift in (-n, 0, n) for s, d, w, bias in knots]
    j = 0
    result = []
    for i in range(n):
        while pts[j + 1][0] < i:
            j += 1
        a, b, covered, value = j, j + 1, 0, 0
        while covered < 1:
            s, d, w, bias = pts[a]
            end, target, other, _ = pts[b]
            visible = min(w, other)
            if visible > covered:
                t = (i - s) / (end - s)
                kink = t ** 3 if bias < .2 else 1 - (1 - t) ** 3 if bias > .8 else t
                value += (visible - covered) * mix(d, target, mix(smooth(t), kink, sharpness))
                covered = visible
            if w <= other:
                a -= 1
            else:
                b += 1
        result.append(value)
    return result


def edges(points):
    return zip(points, points[1:] + points[:1])


def area(points):
    return sum((a.conjugate() * b).imag for a, b in edges(points)) / 2


def contains(ring, p):
    inside = False
    for a, b in edges(ring):
        if (a.imag > p.imag) != (b.imag > p.imag):
            if p.real < a.real + (p.imag - a.imag) * (b.real - a.real) / (b.imag - a.imag):
                inside = not inside
    return inside


def clearance(point, normal, segments):
    # The right-hand normal of our ordered contours always points out of ink.
    ink = gap = 800.
    for start, vector in segments:
        det = normal.real * vector.imag - normal.imag * vector.real
        if abs(det) < 1e-8:
            continue
        r = start - point
        u = (r.real * normal.imag - r.imag * normal.real) / det
        if 0 <= u <= 1:
            d = (r.real * vector.imag - r.imag * vector.real) / det
            if d > 1:
                gap = min(gap, d)
            elif d < -1:
                ink = min(ink, -d)
    return ink, gap


class Boundary:
    def __init__(self, ring, segments):
        parts = [(a, b - a) for a, b in edges(ring) if abs(b - a) > .001]
        starts = list(accumulate((abs(v) for _, v in parts), initial=0.))
        self.length = starts[-1]
        n = max(12, math.ceil(self.length / 7))
        self.step = self.length / n
        self.points, self.limits, self.contrast = [], [], []
        normals = []
        for i in range(n):
            s = self.step * i
            j = bisect_right(starts, s) - 1
            a, segment = parts[j]
            tangent = segment / abs(segment)
            p = a + tangent * (s - starts[j])
            normal = -1j * tangent
            self.points.append(p)
            normals.append(normal)
            square = normal * normal
            self.contrast.append(-.225 * square.imag + .126 * square.real - .04)
            self.limits.append(clearance(p, normal, segments))
        self.normals = blur(normals, 1.5)

    def prepare_field(self, key, advance, top, height):
        self.pressure, self.bend = [], []
        for p in self.points:
            x, y = p.real, p.imag
            u, v = x / advance - .5, (y - top) / height - .5
            self.pressure.append(.273 * field(x / 380 + .73, y / 450 + .43, key + 231))
            dx = 80 * field(x / 880 + .23, y / 960 + .51, key + 59) - 110 * u * v
            dy = 61 * field(x / 780 + .65, y / 900 + .31, key + 61) - 62 * u * (1 - 3 * v * v)
            self.bend.append(complex(dx, dy))

    def deform(self, values, stroke, key):
        weight, contrast, pressure, bend, depth, density, angle, rounding = values
        n = len(self.points)
        texture = grain(n, self.length, key, density, angle) if depth else [0.] * n
        radius = rounding * min(stroke * .44, self.length / 11) / self.step
        points = soften(self.points, radius)
        grain_normals = blur(self.normals, 2 + radius * .54)
        offsets, detail = [], []
        for i, (ink, gap) in enumerate(self.limits):
            width = min(stroke, 1.08 * ink)
            lower, upper = -.285 * width, min(.30 * gap, .35 * width)
            strength = .24 * weight + contrast * self.contrast[i] + pressure * self.pressure[i]
            move = max(lower, min(upper, width * strength))
            delta = texture[i] * depth * min(41, width * .158)
            offsets.append(move * self.normals[i])
            detail.append(max(lower - move, min(upper - move, delta)) * grain_normals[i])
        offsets = soften(offsets, stroke * .29 / self.step)
        return [p + offsets[i] + bend * self.bend[i] + detail[i] for i, p in enumerate(points)]


def fit(points, tolerance=2.3, lines_only=False):
    """Fit by chord length, splitting at the largest error. Output lines and cubics."""
    result = []
    stack = [points + points[:1]]
    while stack:
        pts = stack.pop()
        a, b = pts[0], pts[-1]
        if len(pts) == 2:
            if abs(b - a) > .01:
                result.append((a, b))
            continue
        lengths = list(accumulate(abs(q - p) for p, q in zip(pts, pts[1:])))
        if lengths[-1] < .01:
            continue
        ts = [d / lengths[-1] for d in lengths[:-1]]
        errors = [p - mix(a, b, t) for p, t in zip(pts[1:], ts)]
        if max(map(abs, errors)) <= tolerance and a != b:
            result.append((a, b))
            continue
        if not lines_only and len(ts) > 1:
            # Solve for two handle offsets relative to a straight cubic.
            uu = uv = vv = 0.
            ue = ve = 0j
            basis = []
            for t, error in zip(ts, errors):
                u, v = 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t)
                basis.append((u, v))
                uu += u * u
                uv += u * v
                vv += v * v
                ue += u * error
                ve += v * error
            det = uu * vv - uv * uv
            if det > 1e-10:
                h, k = (vv * ue - uv * ve) / det, (uu * ve - uv * ue) / det
                errors = [e - u * h - v * k for e, (u, v) in zip(errors, basis)]
                if max(map(abs, errors)) <= tolerance and a != b:
                    result.append((a, mix(a, b, 1/3) + h, mix(a, b, 2/3) + k, b))
                    continue
        split = max(range(len(errors)), key=lambda i: abs(errors[i])) + 1
        stack.extend((pts[split:], pts[:split + 1]))
    return result


def winding_path():
    path = QtGui.QPainterPath()
    path.setFillRule(QtCore.Qt.WindingFill)
    return path


def polygon(points):
    path = winding_path()
    path.moveTo(points[0].real, points[0].imag)
    for p in points[1:]:
        path.lineTo(p.real, p.imag)
    path.closeSubpath()
    return path


def rings(path):
    for poly in path.toSubpathPolygons():
        points = [complex(p.x(), p.y()) for p in poly.toList()]
        if points and points[0] == points[-1]:
            points.pop()
        if len(points) >= 3 and abs(area(points)) > .01:
            yield points


def curve_path(contours):
    path = winding_path()
    for segments in contours:
        start = segments[0][0]
        path.moveTo(start.real, start.imag)
        for segment in segments:
            if len(segment) == 2:
                path.lineTo(segment[1].real, segment[1].imag)
            else:
                _, a, b, c = segment
                path.cubicTo(a.real, a.imag, b.real, b.imag, c.real, c.imag)
        path.closeSubpath()
    return path


def clean_and_fit(points, settings):
    # Keep the main contour when an inward offset folds over at an acute corner.
    pieces = sorted(rings(polygon(points).simplified()), key=lambda ring: abs(area(ring)), reverse=True)
    if not pieces or (len(pieces) > 1 and abs(area(pieces[1])) > .03 * abs(area(pieces[0]))):
        raise ValueError('획이 갈라집니다. 굵기나 결 깊이를 조절하세요.')
    main = pieces[0]
    if area(main) * area(points) < 0:
        main.reverse()
    segments = fit(main, tolerance=5.5 if settings.simplify else 2.3,
                   lines_only=settings.collapse)
    if len(segments) < 2:
        raise ValueError('너무 작은 윤곽이 있습니다. 변형량을 줄여 주세요.')
    return segments


def current():
    fg = fl.CurrentGlyph()
    if fg is None or not fg.name:
        raise ValueError('폰트 창이나 글립 창에서 글립 하나를 선택하세요.')
    glyph = fl.flGlyph(fg, fl.CurrentFont())
    layer = glyph.activeLayer
    if not layer or not layer.shapesCount:
        raise ValueError('윤곽이 있는 글립을 선택하세요.')
    if layer.isLocked or layer.isLockedI or layer.autoLayer or layer.isMaskLayer or layer.isImgLayer:
        raise ValueError('잠기지 않은 일반 윤곽 레이어를 선택하세요.')
    return glyph, layer, fl.flWorkspace.instance().currentPackage


def inspect_layer(glyph, layer, package):
    """Keep no editable FontLab references between preview and Apply."""
    signature = [package.id, glyph.id, layer.id, layer.advanceWidth, package.upm]
    for shape in layer.shapes:
        if shape.contentLocked or shape.shapeData.referenceCount > 1:
            raise ValueError('잠금이나 요소 연결을 해제한 후 글립을 다시 선택하세요.')
        if (shape.isComponent or shape.hasComponents or shape.shapeData.isComposite
                or shape.shapeBuilder is not None or not shape.hasContours):
            raise ValueError('컴포넌트나 효과가 없는 일반 윤곽 글립을 선택하세요.')
        t = shape.transform
        if not t.isAffine() or not t.isInvertible():
            raise ValueError('요소 변환을 확정한 다음 글립을 다시 선택하세요.')
        signature.append((shape.id, t.m11(), t.m12(), t.m21(), t.m22(), t.dx(), t.dy()))
        for contour in shape.contours:
            if not contour.closed:
                raise ValueError('열린 윤곽을 닫은 다음 글립을 다시 선택하세요.')
            nodes = contour.nodes()
            if any(node.isSmartAngle() for node in nodes):
                raise ValueError('스마트 코너를 일반 윤곽으로 변환한 뒤 글립을 다시 선택하세요.')
            signature.append(tuple((p.x, p.y, p.type, p.smooth) for p in nodes))
    return signature


class Letter:
    def __init__(self):
        glyph, layer, package = current()
        self.signature = inspect_layer(glyph, layer, package)
        self.code = glyph.fgGlyph.unicode
        char = chr(self.code) if self.code and 0 < self.code <= 0x10FFFF else ''
        name = '{}  ({})'.format(char, glyph.name) if char and char != glyph.name else glyph.name
        self.label = '{}   /   {}'.format(name, layer.name)
        self.scale = 2048 / package.upm
        if not self.code:
            self.code = sum(map(ord, glyph.name))
        self.original = winding_path()
        self.nodes = []
        self.groups = []
        self.key = None
        self.multiple = sum(bool(l.isMasterLayer) for l in glyph.layers) > 1
        ordered = []
        for shape in layer.shapes:
            shape.ensurePaths()
            for contour in shape.contours:
                nodes = []
                for node in contour.nodes():
                    p = shape.transform.map(QtCore.QPointF(node.x, node.y))
                    nodes.append((complex(p.x(), -p.y()) * self.scale, node.isOn()))
                self.nodes.append(nodes)
            path = shape.transform.map(shape.closedPath)
            path = QtGui.QTransform().scale(self.scale, -self.scale).map(path)
            source = list(rings(path))
            if not source:
                raise ValueError('닫힌 윤곽이 없는 요소가 있습니다.')
            reverse = area(max(source, key=lambda r: abs(area(r)))) < 0
            flat = winding_path()
            for ring in source:
                flat.addPath(polygon(ring))
            # Union within an element only. Retain separate elements and their transforms.
            union = list(rings(flat.simplified()))
            if not union:
                raise ValueError('겹친 윤곽의 방향을 확인하세요.')
            for ring in union:
                hole = sum(contains(other, ring[0]) for other in union if other is not ring) % 2
                if (area(ring) < 0) != bool(hole):
                    ring.reverse()
                ordered.append(ring)
                self.original.addPath(polygon(ring))
            self.groups.append((len(union), reverse))
        bounds = self.original.boundingRect()
        self.top, self.height = bounds.y(), max(1., bounds.height())
        self.advance = max(layer.advanceWidth * self.scale, bounds.width(), 1.)
        segments = [(a, b - a) for ring in ordered for a, b in edges(ring)]
        self.loops = [Boundary(ring, segments) for ring in ordered]
        widths = sorted(d for loop in self.loops for d, _ in loop.limits if 35 < d < 540)
        self.stroke = min(320., widths[int(.42 * len(widths))] if widths else 230.)

    def render(self, settings):
        values = [v / 100 for v in settings.controls()]
        stroke_key, texture_key = (s * 7919 + self.code * 31 for s in settings.seeds)
        if self.key != stroke_key:
            for loop in self.loops:
                loop.prepare_field(stroke_key, self.advance, self.top, self.height)
            self.key = stroke_key
        groups, index = [], 0
        preview = winding_path()
        for count, reverse in self.groups:
            contours = []
            for loop in self.loops[index:index + count]:
                points = loop.deform(values, self.stroke, texture_key + index * 53)
                if reverse:
                    points.reverse()
                contours.append(clean_and_fit(points, settings))
                index += 1
            path = curve_path(contours)
            if len(list(rings(path.simplified()))) != count:
                raise ValueError('윤곽이 겹칩니다. 굵기나 질감 강도를 낮춰 주세요.')
            preview.addPath(path)
            groups.append(contours)
        return preview, groups

    def apply(self, groups, save_mask=False):
        glyph, layer, package = current()
        if self.signature != inspect_layer(glyph, layer, package):
            raise ValueError('글립이나 레이어가 바뀌었습니다. 글립을 다시 선택하세요.')
        if save_mask:
            mask = layer.getMaskLayer(False)
            if mask is not None and (mask.shapesCount or mask.isLocked or mask.isLockedI):
                raise ValueError('마스크가 잠겨 있거나 사용 중입니다. 원본 마스크 저장을 해제하세요.')
        replacements = []
        for shape, contours in zip(layer.shapes, groups):
            inverse = shape.transform.inverted()
            def node(p, kind):
                point = QtCore.QPointF(p.real / self.scale, -p.imag / self.scale)
                return fl.flNode(inverse.map(point), nodeType=kind)

            converted = []
            for segments in contours:
                nodes = []
                for segment in segments:
                    nodes.append(node(segment[0], 'on'))
                    nodes.extend(node(p, 'curve') for p in segment[1:-1])
                converted.append(fl.flContour(nodes, closed=True))
            copy = shape.clone()
            if copy.shapeData.id == shape.shapeData.id:
                raise ValueError('요소를 독립적으로 복제할 수 없습니다.')
            copy.contours = converted
            replacements.append((shape, copy))
        if not replacements or len(replacements) != layer.shapesCount:
            raise ValueError('글립을 다시 선택하세요.')
        # On a freshly opened glyph FontLab may not have captured state 0 yet.
        if not glyph.hasHistoryStates:
            glyph.checkInitHistoryState(glyph.currentHistoryState())
        done = []
        backups = []
        try:
            if save_mask:
                mask = layer.getMaskLayer(True)
                for old, _ in replacements:
                    backup = old.clone()
                    mask.addShape(backup)
                    backups.append(backup)
            for old, new in replacements:
                layer.replaceShape(old, new)
                done.append((old, new))
            glyph.changed()
            glyph.update()
            fl.flItems.notifyChangesApplied(TITLE, [glyph], True)
        except Exception:
            for old, new in reversed(done):
                layer.replaceShape(new, old)
            for backup in backups:
                mask.removeShape(backup)
            glyph.changed()
            glyph.update()
            raise


def result_nodes(groups):
    return [[(p, i == 0) for segment in contour for i, p in enumerate(segment[:-1])]
            for group in groups for contour in group]


def draw_nodes(painter, contours, zoom):
    def point(p):
        return QtCore.QPointF(p.real, p.imag)

    painter.setPen(QtGui.QPen(QtGui.QColor('#718397'), 1.6 / zoom))
    for contour in contours:
        for (a, on_a), (b, on_b) in edges(contour):
            if on_a != on_b:
                painter.drawLine(point(a), point(b))
    painter.setPen(QtGui.QPen(QtGui.QColor('#203447'), 1.5 / zoom))
    for on, color, radius in [(False, '#ffce62', 3.2), (True, '#fa795f', 4.7)]:
        painter.setBrush(QtGui.QBrush(QtGui.QColor(color)))
        r = radius / zoom
        for contour in contours:
            for p, is_on in contour:
                if on == is_on:
                    painter.drawEllipse(QtCore.QRectF(p.real - r, p.imag - r, 2*r, 2*r))


def picture(original, path, size, nodes=None, overlay=False, frame=None):
    "Use one framing for the two canvases, including asymmetric extensions."
    bounds = original.boundingRect()
    center = bounds.center()
    box = (frame if frame is not None else path).boundingRect()
    span = max(1, bounds.width(), bounds.height(),
               1.6 * abs(box.left() - center.x()), 1.6 * abs(box.right() - center.x()),
               1.6 * abs(box.top() - center.y()), 1.6 * abs(box.bottom() - center.y()))
    zoom = size * 1.52 / span
    image = QtGui.QPixmap(size * 2, size * 2)
    image.fill(QtGui.QColor('white'))
    painter = QtGui.QPainter()
    painter.begin(image)
    try:
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.translate(size, size)
        painter.scale(zoom, zoom)
        painter.translate(-center.x(), -center.y())
        painter.fillPath(path, QtGui.QBrush(QtGui.QColor('#ebedf0' if nodes else '#171717')))
        if nodes:
            painter.strokePath(path, QtGui.QPen(QtGui.QColor('#263848'), 2 / zoom))
        if overlay:
            painter.strokePath(original, QtGui.QPen(QtGui.QColor('#2689ed'), 2.2 / zoom))
        if nodes:
            draw_nodes(painter, nodes, zoom)
    finally:
        painter.end()
    image.setDevicePixelRatio(2.)
    return image


class LetteringDialog(QtGui.QDialog):
    version = app_version
    size_px = 318

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'{app_name} {app_version}')
        self.setWindowFlags(QtCore.Qt.Window | QtCore.Qt.WindowStaysOnTopHint)
        self.setStyleSheet(STYLE)
        self.font_ref = self.saved_state = None
        self.restoring = False
        self.letter = self.preview = None
        self.seeds = Settings().seeds
        self.serial = 7
        self.history = {}
        self.cards = []
        self.peeking = False
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh_preview)
        self.batch_timer = QtCore.QTimer(self)
        self.batch_timer.setSingleShot(True)
        self.batch_timer.timeout.connect(self.generate_one)
        self.remaining = 0
        self.sync_timer = QtCore.QTimer(self)
        self.sync_timer.setSingleShot(True)
        self.sync_timer.timeout.connect(self.sync_source)
        self.source_signals = []
        self.groups, self.spins, self.locks = [], [], []
        self.seed_labels, self.seed_buttons = [], []
        layout = QtGui.QGridLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSizeConstraint(QtGui.QLayout.SetFixedSize)
        layout.setHorizontalSpacing(16)
        layout.setVerticalSpacing(12)
        workspace = QtGui.QVBoxLayout()
        workspace.setSpacing(10)
        workspace.addLayout(self.navigation())
        workspace.addLayout(self.comparison())
        workspace.addLayout(self.candidate_actions())
        layout.addLayout(workspace, 0, 0)
        layout.addLayout(self.effect_controls(), 0, 1)
        self.strip = self.candidate_strip()
        layout.addWidget(self.strip, 1, 0, 1, 2)
        line = QtGui.QFrame()
        line.setFrameShape(QtGui.QFrame.HLine)
        line.setObjectName('divider')
        line.setFixedHeight(1)
        layout.addWidget(line, 2, 0, 1, 2)
        layout.addLayout(self.footer(), 3, 0, 1, 2)

        for option in (self.overlay, self.show_nodes, self.save_mask):
            option.toggled.connect(self.save_preferences)

        # Filter only our own widgets. Space in FontLab's editor still pans the canvas.
        for widget in (self,) + self.findChildren('QWidget'):
            widget.installEventFilter(self)
        self.load()

    @staticmethod
    def title(text):
        label = QtGui.QLabel(text)
        label.setProperty('heading', True)
        return label

    @staticmethod
    def button(title, action):
        button = QtGui.QPushButton(title)
        button.setAutoDefault(False)
        button.setFocusPolicy(QtCore.Qt.TabFocus)
        # PythonQt passes clicked(bool) to native slots, including QWidget.close().
        button.clicked.connect(lambda *_: action())
        return button

    def navigation(self):
        row = QtGui.QHBoxLayout()
        row.setSpacing(6)
        self.previous = self.button('‹  이전', lambda: self.navigate(-1))
        self.next = self.button('다음  ›', lambda: self.navigate(1))
        for button, name in ((self.previous, '이전 글립'), (self.next, '다음 글립')):
            button.setAccessibleName(name)
            button.setToolTip(name)
            row.addWidget(button)
        row.addSpacing(6)
        self.heading = self.title('')
        self.heading.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
        row.addWidget(self.heading, 1)
        self.show_nodes = QtGui.QCheckBox('노드 보기')
        self.show_nodes.setToolTip('스페이스바를 누르는 동안 노드와 핸들을 표시합니다.')
        self.overlay = QtGui.QCheckBox('원본 겹치기')
        for box in (self.show_nodes, self.overlay):
            box.toggled.connect(self.paint_preview)
            row.addSpacing(6)
            row.addWidget(box)
        return row

    def comparison(self):
        panels = QtGui.QGridLayout()
        panels.setHorizontalSpacing(12)
        panels.setVerticalSpacing(5)
        self.before, self.canvas = QtGui.QLabel(), QtGui.QLabel()
        self.before_title, self.after_title = self.title('원본'), self.title('미리보기')
        for i, (label, canvas) in enumerate(((self.before_title, self.before),
                                             (self.after_title, self.canvas))):
            canvas.setFixedSize(self.size_px, self.size_px)
            canvas.setAccessibleName(label.text)
            panels.addWidget(label, 0, i)
            panels.addWidget(canvas, 1, i)
        return panels

    def effect_controls(self):
        controls = QtGui.QVBoxLayout()
        controls.setSpacing(8)
        for group, (title, labels) in enumerate(GROUPS):
            box = QtGui.QGroupBox(title)
            box.setCheckable(True)
            box.setChecked(True)
            grid = QtGui.QGridLayout(box)
            grid.setContentsMargins(10, 6, 10, 6)
            grid.setVerticalSpacing(4)
            grid.setHorizontalSpacing(10)
            grid.setColumnMinimumWidth(0, 60)
            for row, label in enumerate(labels):
                i = len(self.spins)
                slider = QtGui.QSlider(QtCore.Qt.Horizontal)
                slider.setMinimumWidth(132)
                spin = QtGui.QSpinBox()
                spin.setSuffix('%')
                spin.setKeyboardTracking(False)
                spin.setMinimumWidth(74)
                for widget in (slider, spin):
                    widget.setAccessibleName(label)
                    widget.setRange(-100 if i == 0 else 0, 100)
                    widget.setValue(DEFAULTS[i])
                slider.connect('valueChanged(int)', spin.setValue)
                spin.connect('valueChanged(int)', slider.setValue)
                spin.connect('valueChanged(int)', self.schedule)
                self.spins.append(spin)
                grid.addWidget(QtGui.QLabel(label), row, 0)
                grid.addWidget(slider, row, 1)
                grid.addWidget(spin, row, 2)
            lock = QtGui.QCheckBox('시드 고정')
            lock.setAccessibleName(title + ' 시드 고정')
            lock.setToolTip('6개 생성 시 이 그룹의 시드를 유지합니다.')
            lock.toggled.connect(self.lock_changed)
            self.locks.append(lock)
            seed = QtGui.QLabel()
            seed.setObjectName('seed')
            seed.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
            self.seed_labels.append(seed)
            seed_row = QtGui.QHBoxLayout()
            seed_row.addWidget(lock)
            seed_row.addWidget(seed, 1)
            grid.addLayout(seed_row, 4, 0, 1, 2)
            button = self.button('새 시드', lambda i=group: self.vary(i))
            button.setObjectName('newSeed')
            button.setAccessibleName(title + ' 새 시드')
            self.seed_buttons.append(button)
            grid.addWidget(button, 4, 2)
            box.toggled.connect(self.schedule)
            self.groups.append(box)
            controls.addWidget(box)
        outline = QtGui.QGroupBox('윤곽 처리')
        options = QtGui.QHBoxLayout(outline)
        options.setContentsMargins(10, 6, 10, 6)
        self.collapse = QtGui.QCheckBox('핸들 접기')
        self.collapse.setToolTip('곡선을 짧은 직선으로 바꿉니다.')
        self.simplify = QtGui.QCheckBox('윤곽 단순화')
        for box in (self.collapse, self.simplify):
            box.toggled.connect(self.schedule)
            options.addWidget(box)
        controls.addWidget(outline)
        return controls

    def candidate_actions(self):
        row = QtGui.QHBoxLayout()
        self.count = self.title('시안')
        row.addWidget(self.count)
        self.remove_button = self.button('시안 삭제', self.remove_card)
        row.addWidget(self.remove_button)
        row.addStretch()
        self.add_button = self.button('시안 추가', self.add_card)
        self.batch_button = self.button('6개 생성', self.generate)
        row.addWidget(self.add_button)
        row.addWidget(self.batch_button)
        return row

    def candidate_strip(self):
        strip = QtGui.QTableWidget(1, 0)
        strip.setAccessibleName('저장한 시안')
        strip.horizontalHeader().hide()
        strip.verticalHeader().hide()
        strip.setShowGrid(False)
        strip.setSelectionMode(QtGui.QAbstractItemView.SingleSelection)
        strip.setEditTriggers(QtGui.QAbstractItemView.NoEditTriggers)
        strip.setHorizontalScrollMode(QtGui.QAbstractItemView.ScrollPerPixel)
        strip.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        strip.setIconSize(QtCore.QSize(150, 150))
        strip.setRowHeight(0, 158)
        strip.setFixedHeight(176)
        strip.currentCellChanged.connect(self.select_card)
        return strip

    def footer(self):
        row = QtGui.QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.button('설정 초기화', self.reset))
        self.notice = QtGui.QLabel()
        self.notice.setObjectName('notice')
        self.notice.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
        self.notice.setWordWrap(True)
        row.addWidget(self.notice, 1)
        self.save_mask = QtGui.QCheckBox('원본 마스크 저장')
        self.save_mask.setToolTip('적용할 때 원본을 빈 마스크에 복사합니다.')
        row.addWidget(self.save_mask)
        row.addSpacing(8)
        self.close_button = self.button('닫기', self.close)
        self.apply_button = self.button('적용', self.commit)
        self.apply_button.setObjectName('apply')
        for button in (self.close_button, self.apply_button):
            button.setMinimumWidth(78)
            row.addWidget(button)
        return row

    def settings(self):
        return Settings(tuple(s.value for s in self.spins),
                        tuple(g.isChecked() for g in self.groups), self.seeds,
                        self.collapse.isChecked(), self.simplify.isChecked())

    def locks_state(self):
        return tuple(lock.isChecked() for lock in self.locks)

    def preferences(self):
        return Preferences(self.settings(), self.locks_state(), self.show_nodes.isChecked(),
                           self.overlay.isChecked(), self.save_mask.isChecked(), self.serial)

    def save_preferences(self, *_, on_apply=False):
        if self.restoring or self.font_ref is None:
            return
        state = self.preferences()
        if state == self.saved_state and not on_apply:
            return
        package = active_package()
        if package is None or package.id != self.font_ref:
            return
        if state == self.saved_state and LIB_KEY in package.packageLib:
            return
        try:
            write_preferences(package, state)
        except Exception as error:
            self.message('폰트 설정을 저장하지 못했습니다. {}'.format(error))
            return
        self.saved_state = state

    def switch_font(self, package):
        target = package.id if package is not None else None
        if self.font_ref == target:
            return
        # Disconnect writes while signals fire for the newly selected font.
        self.font_ref = self.saved_state = None
        if package is None:
            return
        state = read_preferences(package)
        self.serial = state.serial
        self.restore(state.effect, state.locks)
        self.show_nodes.setChecked(state.nodes)
        self.overlay.setChecked(state.overlay)
        self.save_mask.setChecked(state.mask)
        self.saved_state = state
        self.font_ref = target

    def update_buttons(self):
        ready = self.letter is not None and not self.remaining
        settings = self.settings()
        for label, seed, button, varies in zip(self.seed_labels, self.seeds,
                                               self.seed_buttons, settings.variable()):
            label.setText('#{}'.format(seed))
            button.setEnabled(ready and varies)
        self.count.setText('시안 {}개'.format(len(self.cards)))
        self.batch_button.setEnabled(ready and any(settings.variable(self.locks_state())))
        self.batch_button.setText('생성 중 {}/6'.format(BATCH - self.remaining)
                                  if self.remaining else '6개 생성')
        self.add_button.setEnabled(self.preview is not None and not self.remaining
                                   and self.strip.currentColumn() < 0)
        self.apply_button.setEnabled(self.preview is not None and not self.remaining)
        self.remove_button.setEnabled(self.strip.currentColumn() >= 0 and not self.remaining)

    def message(self, text=''):
        self.notice.setText(text)
        self.notice.setToolTip(text)

    def stop(self, *_):
        self.timer.stop()
        self.batch_timer.stop()
        self.remaining = 0

    def navigate(self, direction):
        font, glyph = fl.CurrentFont(), fl.CurrentGlyph()
        if font is not None and glyph is not None and glyph.name:
            index = glyph.index + direction
            if 0 <= index < len(font):
                package = fl.flWorkspace.instance().currentPackage
                target = package[font[index].name]
                fl.flItems.requestGlyphActivate(font.id, target.fgGlyphId)
        self.load()

    def load(self, after_apply=False):
        self.sync_timer.stop()
        self.stop()
        self.letter = self.preview = None
        self.cards = []
        self.strip.setColumnCount(0)
        self.canvas.clear()
        self.before.clear()
        self.switch_font(active_package())
        self.before_title.setText('원본')
        self.after_title.setText('미리보기')
        fg = fl.CurrentGlyph()
        # A valid fgGlyph may be falsey even when it contains outlines.
        name = fg.name if fg is not None else ''
        self.heading.setText(name)
        self.heading.setToolTip(name)
        self.previous.setEnabled(bool(name and fg.index > 0))
        self.next.setEnabled(bool(name and fg.index + 1 < len(fl.CurrentFont())))
        try:
            self.letter = Letter()
        except Exception as error:
            self.message(str(error))
            self.update_buttons()
            return
        self.heading.setText(self.letter.label)
        self.heading.setToolTip(self.letter.label)
        # Cache only settings and preview paths. Discard stale source revisions.
        key = tuple(self.letter.signature[:3])
        signature, cards = self.history.get(key, (None, []))
        self.cards = cards if signature == self.letter.signature else []
        if not self.cards:
            self.history.pop(key, None)
        self.restore_strip()
        if after_apply:
            self.message('적용했습니다.')
            self.paint_preview()
            self.update_buttons()
        else:
            self.refresh_preview()

    def restore(self, settings, locks=None):
        self.restoring = True
        try:
            self.seeds = settings.seeds
            for group, checked in zip(self.groups, settings.enabled):
                group.setChecked(checked)
            for spin, value in zip(self.spins, settings.values):
                spin.setValue(value)
            self.collapse.setChecked(settings.collapse)
            self.simplify.setChecked(settings.simplify)
            if locks is not None:
                for lock, checked in zip(self.locks, locks):
                    lock.setChecked(checked)
        finally:
            self.restoring = False
        self.save_preferences()
        if self.letter:
            self.refresh_preview()
        else:
            self.update_buttons()

    def reset(self):
        self.stop()
        self.restore(Settings(), (False, False))

    def lock_changed(self, *_):
        if self.restoring:
            return
        self.save_preferences()
        self.batch_timer.stop()
        self.remaining = 0
        self.update_buttons()

    def next_variant(self):
        self.serial += 1
        return self.settings().variant(self.locks_state(), self.serial)

    def vary(self, group):
        # Locks only affect batch generation. A manual change sets the new fixed seed.
        self.serial += 1
        self.seeds = tuple(self.serial if i == group else seed
                           for i, seed in enumerate(self.seeds))
        self.schedule()

    def schedule(self, *_):
        if self.restoring:
            return
        self.save_preferences()
        self.stop()
        self.preview = None
        self.update_buttons()
        if self.letter:
            self.timer.start(45)

    def refresh_preview(self):
        self.timer.stop()
        self.preview = None
        self.message()
        settings = self.settings()
        values = settings.controls()
        try:
            if any(values[:5]) or values[7] or settings.collapse or settings.simplify:
                self.preview = self.letter.render(settings)
                if self.letter.multiple:
                    self.message('현재 레이어만 바뀝니다. 다른 마스터와 노드 구성이 달라질 수 있습니다.')
        except Exception as error:
            self.message(str(error))
        self.mark_card()
        self.paint_preview()
        self.update_buttons()

    def paint_preview(self, *_):
        if not self.letter:
            return
        original = self.letter.original
        path = self.preview[0] if self.preview else original
        show = self.show_nodes.isChecked() or self.peeking
        source = self.letter.nodes
        result = result_nodes(self.preview[1]) if self.preview else source
        for label, title, nodes in ((self.before_title, '원본', source),
                                    (self.after_title, '미리보기', result)):
            label.setText(title + ('  ·  노드 {}개'.format(sum(map(len, nodes))) if show else ''))
        self.before.setPixmap(picture(original, original, self.size_px, source if show else None,
                                      frame=path))
        self.canvas.setPixmap(picture(original, path, self.size_px, result if show else None,
                                      self.overlay.isChecked() and self.preview is not None))

    def eventFilter(self, watched, event):
        kind = event.type()
        types = QtCore.QEvent
        if watched is self:
            if kind == types.Show:
                self.watch_source()
            elif kind == types.Hide:
                self.unwatch_source()
            elif kind == types.WindowActivate:
                self.queue_sync()
            elif kind == types.WindowDeactivate and self.peeking:
                self.peeking = False
                self.paint_preview()
        if kind not in (types.KeyPress, types.KeyRelease):
            return False
        if event.key() == QtCore.Qt.Key_Space:
            pressed = kind == types.KeyPress
            if not event.isAutoRepeat() and self.peeking != pressed:
                self.peeking = pressed
                self.paint_preview()
            event.accept()
            return True
        if kind == types.KeyPress and event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            if isinstance(watched, QtGui.QAbstractButton):
                watched.click()
                return True
            if isinstance(watched, QtGui.QGroupBox) and watched.isCheckable():
                watched.setChecked(not watched.isChecked())
                return True
        return False

    def watch_source(self):
        if self.source_signals:
            return
        items = fl.flItems.instance().qobject
        for name in ('glyphActivated', 'glyphDeactivated', 'layerActivated', 'glyphsSelectionChanged',
                     'packageActivated', 'signalPackageClosed', 'historyIndexChanged',
                     'signalUndoRedo', 'signalPackageSaved'):
            signal = getattr(items, name, None)
            if signal is not None:
                signal.connect(self.queue_sync)
                self.source_signals.append(signal)
        self.queue_sync()

    def unwatch_source(self):
        for signal in self.source_signals:
            signal.disconnect(self.queue_sync)
        self.source_signals.clear()
        self.sync_timer.stop()
        self.peeking = False
        self.stop()

    def queue_sync(self, *_):
        # A single glyph change can send several signals before its layer is active.
        if self.visible:
            self.sync_timer.start(60)

    def sync_source(self):
        if not self.visible:
            return
        package = active_package()
        if self.letter and package is not None and self.font_ref == package.id:
            try:
                if self.letter.signature == inspect_layer(*current()):
                    return
            except ValueError:
                pass
        self.load()

    def insert_thumbnail(self, column, settings, path):
        image = picture(self.letter.original, path, 150)
        item = QtGui.QTableWidgetItem()
        item.setIcon(QtGui.QIcon(image))
        item.setToolTip('시안 {}  ·  획 시드 {}  ·  질감 시드 {}'.format(column + 1, *settings.seeds))
        self.strip.setItem(0, column, item)
        self.strip.setColumnWidth(column, 161)
        return item

    def restore_strip(self):
        self.strip.blockSignals(True)
        try:
            self.strip.setColumnCount(0)
            self.strip.setColumnCount(len(self.cards))
            for i, (settings, path) in enumerate(self.cards):
                self.insert_thumbnail(i, settings, path)
        finally:
            self.strip.blockSignals(False)

    def mark_card(self):
        settings = self.settings()
        index = next((i for i, (saved, _) in enumerate(self.cards) if saved == settings), -1)
        self.strip.blockSignals(True)
        try:
            self.strip.setCurrentCell(0 if index >= 0 else -1, index)
            if index < 0:
                self.strip.clearSelection()
        finally:
            self.strip.blockSignals(False)

    def select_card(self, row, column, *_):
        if row == 0 and 0 <= column < len(self.cards):
            self.stop()
            self.restore(self.cards[column][0])

    def remove_card(self):
        index = self.strip.currentColumn()
        if 0 <= index < len(self.cards):
            self.cards.pop(index)
            self.restore_strip()
            self.mark_card()
            self.update_buttons()

    def append_card(self, settings, path):
        index = len(self.cards)
        if not index:
            signature = self.letter.signature
            self.history[tuple(signature[:3])] = (signature, self.cards)
        self.cards.append((settings, path))
        self.strip.setColumnCount(index + 1)
        item = self.insert_thumbnail(index, settings, path)
        self.strip.scrollToItem(item)

    def add_card(self):
        if self.preview:
            settings = self.settings()
            if not any(s == settings for s, _ in self.cards):
                self.append_card(settings, self.preview[0])
            self.mark_card()
            self.update_buttons()

    def generate(self):
        # Yield between candidates so the user can change settings or leave the glyph.
        if self.timer.isActive():
            self.refresh_preview()
        self.remaining = BATCH
        self.attempts = 0
        self.update_buttons()
        self.batch_timer.start(1)

    def generate_one(self):
        if not self.remaining:
            return
        settings = self.next_variant()
        self.attempts += 1
        try:
            path, _ = self.letter.render(settings)
        except ValueError as error:
            if self.attempts >= 3 * BATCH:
                self.message('{}개 생성됨. {}'.format(BATCH - self.remaining, error))
                self.remaining = 0
        except Exception as error:
            self.remaining = 0
            self.message(str(error))
        else:
            self.append_card(settings, path)
            self.remaining -= 1
        if self.remaining:
            self.batch_timer.start(1)
        else:
            self.save_preferences()
        self.update_buttons()

    def commit(self):
        if not self.preview:
            return
        self.apply_button.setEnabled(False)
        try:
            self.letter.apply(self.preview[1], self.save_mask.isChecked())
        except Exception as error:
            self.message(str(error))
            self.update_buttons()
            return
        self.load(after_apply=True)
        # Also embed a legacy preset when applied without moving any controls.
        self.save_preferences(on_apply=True)


def show_lettering():
    old = getattr(sys, '_mw_roughen_glyphs', None)
    if old is not None and getattr(old, 'version', None) == app_version:
        old.load()
        old.show()
        old.raise_()
        old.activateWindow()
        return
    if old is not None and hasattr(old, 'preference_timer'):
        old.save_preferences()
    dialog = LetteringDialog()
    if old is not None:
        if hasattr(old, 'history'):
            dialog.history = old.history
            dialog.load()
            # Carry the previous version's session across the first upgrade only.
            if (old.letter and dialog.font_ref and old.letter.signature[0] == dialog.font_ref
                    and not hasattr(old, 'font_ref')):
                dialog.serial = old.serial
                dialog.restore(old.settings())
                for lock, checked in zip(dialog.locks, old.locks_state()):
                    lock.setChecked(checked)
                for name in ('overlay', 'show_nodes', 'save_mask'):
                    getattr(dialog, name).setChecked(getattr(old, name).isChecked())
                dialog.save_preferences()
        elif old.visible and hasattr(old, 'seed'):
            dialog.serial = max(dialog.serial, old.seed)
            dialog.restore(Settings(tuple(s.value for s in old.spins),
                                    tuple(g.isChecked() for g in old.groups),
                                    (old.seed, old.seed)))
            dialog.overlay.setChecked(old.overlay.isChecked())
        old.close()
        # Keep the previous PythonQt timer owner alive until FontLab exits.
        dialog.previous_version = old
    sys._mw_roughen_glyphs = dialog
    dialog.show()


if __name__ == '__main__':
    show_lettering()
