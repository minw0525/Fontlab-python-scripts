#FLM: MW: Stroke and Texture
"""Current-glyph lettering for FontLab 8. Geometry uses a 2048 em, y down."""

import math
import sys
from bisect import bisect_right
from itertools import accumulate

import fontlab as fl
from PythonQt import QtCore, QtGui


app_version = '1.0.0'
TITLE = 'Stroke and Texture'
GROUPS = (
    ('획 굵기', ('굵기', '획 대비', '필압 변화', '획의 휨')),
    ('테두리 질감', ('결 깊이', '결 밀도', '각짐', '코너 반경')),
)
DEFAULTS = (5, 75, 72, 55, 40, 57, 55, 48)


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


def fit(points, tolerance=2.3):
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
        if len(ts) > 1:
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


def clean_and_fit(points):
    # Keep the main contour when an inward offset folds over at an acute corner.
    pieces = sorted(rings(polygon(points).simplified()), key=lambda ring: abs(area(ring)), reverse=True)
    if not pieces or (len(pieces) > 1 and abs(area(pieces[1])) > .03 * abs(area(pieces[0]))):
        raise ValueError('획이 갈라집니다. 굵기나 결 깊이를 조절하세요.')
    main = pieces[0]
    if area(main) * area(points) < 0:
        main.reverse()
    segments = fit(main)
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
            raise ValueError('잠금이나 요소 연결을 해제한 후 다시 불러오세요.')
        if (shape.isComponent or shape.hasComponents or shape.shapeData.isComposite
                or shape.shapeBuilder is not None or not shape.hasContours):
            raise ValueError('컴포넌트나 효과가 없는 일반 윤곽 글립을 선택하세요.')
        t = shape.transform
        if not t.isAffine() or not t.isInvertible():
            raise ValueError('요소 변환을 확정한 다음 다시 불러오세요.')
        signature.append((shape.id, t.m11(), t.m12(), t.m21(), t.m22(), t.dx(), t.dy()))
        for contour in shape.contours:
            if not contour.closed:
                raise ValueError('열린 윤곽을 닫은 다음 다시 불러오세요.')
            nodes = contour.nodes()
            if any(node.isSmartAngle() for node in nodes):
                raise ValueError('스마트 코너를 일반 윤곽으로 변환한 뒤 다시 불러오세요.')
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
        self.groups = []
        self.key = None
        self.multiple = sum(bool(l.isMasterLayer) for l in glyph.layers) > 1
        ordered = []
        for shape in layer.shapes:
            shape.ensurePaths()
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

    def render(self, controls, seed):
        values = [v / 100 for v in controls]
        key = seed * 7919 + self.code * 31
        if self.key != key:
            for loop in self.loops:
                loop.prepare_field(key, self.advance, self.top, self.height)
            self.key = key
        groups, index = [], 0
        preview = winding_path()
        for count, reverse in self.groups:
            contours = []
            for loop in self.loops[index:index + count]:
                points = loop.deform(values, self.stroke, key + index * 53)
                if reverse:
                    points.reverse()
                contours.append(clean_and_fit(points))
                index += 1
            path = curve_path(contours)
            if len(list(rings(path.simplified()))) != count:
                raise ValueError('윤곽이 겹칩니다. 굵기나 질감 강도를 낮춰 주세요.')
            preview.addPath(path)
            groups.append(contours)
        return preview, groups

    def apply(self, groups):
        glyph, layer, package = current()
        if self.signature != inspect_layer(glyph, layer, package):
            raise ValueError('글립이나 레이어가 바뀌었습니다. 현재 글립을 다시 불러오세요.')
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
            raise ValueError('현재 글립을 다시 불러오세요.')
        # On a freshly opened glyph FontLab may not have captured state 0 yet.
        if not glyph.hasHistoryStates:
            glyph.checkInitHistoryState(glyph.currentHistoryState())
        done = []
        try:
            for old, new in replacements:
                layer.replaceShape(old, new)
                done.append((old, new))
            glyph.changed()
            glyph.update()
            fl.flItems.notifyChangesApplied(TITLE, [glyph], True)
        except Exception:
            for old, new in reversed(done):
                layer.replaceShape(new, old)
            glyph.changed()
            glyph.update()
            raise


class LetteringDialog(QtGui.QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.setWindowFlags(QtCore.Qt.Tool)
        self.letter = self.preview = None
        self.seed = 7
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh_preview)
        self.groups, self.spins = [], []
        layout = QtGui.QGridLayout(self)
        layout.setSpacing(10)
        self.heading = QtGui.QLabel()
        self.heading.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
        layout.addWidget(self.heading, 0, 0)
        layout.addWidget(self.button('현재 글립 불러오기', self.load), 0, 1)
        self.canvas = QtGui.QLabel()
        self.canvas.setFixedSize(360, 360)
        self.canvas.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(self.canvas, 1, 0, 2, 1)
        for index, (title, labels) in enumerate(GROUPS):
            box = QtGui.QGroupBox(title)
            box.setCheckable(True)
            box.setChecked(True)
            grid = QtGui.QGridLayout(box)
            for row, label in enumerate(labels):
                i = len(self.spins)
                slider = QtGui.QSlider(QtCore.Qt.Horizontal)
                slider.setMinimumWidth(124)
                spin = QtGui.QSpinBox()
                spin.setSuffix('%')
                spin.setKeyboardTracking(False)
                spin.setMinimumWidth(78)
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
            box.toggled.connect(self.schedule)
            self.groups.append(box)
            layout.addWidget(box, index + 1, 1)
        self.overlay = QtGui.QCheckBox('원본 겹치기')
        self.overlay.toggled.connect(self.paint_preview)
        layout.addWidget(self.overlay, 3, 0)
        self.shuffle = self.button('다른 무늬', self.vary)
        layout.addWidget(self.shuffle, 3, 1)
        self.notice = QtGui.QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        layout.addWidget(self.notice, 4, 0, 1, 2)
        footer = QtGui.QHBoxLayout()
        footer.addWidget(self.button('초기화', self.reset))
        footer.addStretch()
        footer.addWidget(self.button('닫기', self.close))
        self.apply_button = self.button('적용', self.commit)
        footer.addWidget(self.apply_button)
        layout.addLayout(footer, 5, 0, 1, 2)
        self.finished.connect(lambda _: self.timer.stop())
        self.load()

    @staticmethod
    def button(title, action):
        button = QtGui.QPushButton(title)
        button.setAutoDefault(False)
        button.clicked.connect(action)
        return button

    def values(self):
        return tuple(s.value if self.groups[i // 4].isChecked() else 0
                     for i, s in enumerate(self.spins))

    def message(self, text=''):
        self.notice.setText(text)
        self.notice.setVisible(bool(text))

    def load(self):
        self.timer.stop()
        self.letter = self.preview = None
        self.apply_button.setEnabled(False)
        self.canvas.clear()
        self.heading.clear()
        try:
            self.letter = Letter()
        except Exception as error:
            self.message(str(error))
            self.shuffle.setEnabled(False)
            return
        self.heading.setText(self.letter.label)
        self.heading.setToolTip(self.letter.label)
        self.refresh_preview()

    def reset(self):
        self.seed = 7
        for group in self.groups:
            group.setChecked(True)
        for spin, value in zip(self.spins, DEFAULTS):
            spin.setValue(value)
        self.schedule()

    def vary(self):
        self.seed += 1
        self.schedule()

    def schedule(self, *_):
        self.preview = None
        self.apply_button.setEnabled(False)
        if self.letter:
            self.timer.start(45)

    def refresh_preview(self):
        self.timer.stop()
        self.preview = None
        self.apply_button.setEnabled(False)
        values = self.values()
        self.shuffle.setEnabled(any(values[2:5]))
        self.message()
        try:
            if any(values[:5]) or values[7]:
                self.preview = self.letter.render(values, self.seed)
                if self.letter.multiple:
                    self.message('현재 레이어만 바뀝니다. 다른 마스터와 노드 구성이 달라질 수 있습니다.')
            self.paint_preview()
            self.apply_button.setEnabled(self.preview is not None)
        except Exception as error:
            self.preview = None
            self.message(str(error))
            self.paint_preview()

    def paint_preview(self, *_):
        if not self.letter:
            return
        original = self.letter.original
        path = self.preview[0] if self.preview else original
        bounds = original.boundingRect()
        size = 720
        zoom = min(550 / max(1, bounds.width(), bounds.height()),
                   690 / max(1, path.boundingRect().width(), path.boundingRect().height()))
        image = QtGui.QPixmap(size, size)
        image.fill(QtGui.QColor('white'))
        painter = QtGui.QPainter()
        painter.begin(image)
        try:
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            painter.translate(size / 2, size / 2)
            painter.scale(zoom, zoom)
            painter.translate(-bounds.center().x(), -bounds.center().y())
            painter.fillPath(path, QtGui.QBrush(QtGui.QColor('#171717')))
            if self.preview and self.overlay.isChecked():
                painter.strokePath(original, QtGui.QPen(QtGui.QColor('#2689ed'), 2.2 / zoom))
        finally:
            painter.end()
        image.setDevicePixelRatio(2.)
        self.canvas.setPixmap(image)

    def commit(self):
        if not self.preview:
            return
        self.apply_button.setEnabled(False)
        try:
            self.letter.apply(self.preview[1])
        except Exception as error:
            self.message(str(error))
            return
        self.accept()


def show_lettering():
    # Keep one dialog across menu invocations, including MW Manager and Script Shelf.
    old = getattr(sys, '_mw_stroke_texture', None)
    if old is not None:
        old.load()
        old.show()
        old.raise_()
        old.activateWindow()
        return
    dialog = LetteringDialog()
    sys._mw_stroke_texture = dialog
    dialog.show()


if __name__ == '__main__':
    show_lettering()
