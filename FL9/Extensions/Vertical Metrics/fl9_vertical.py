"""Vertical proofing and master-specific spacing for FontLab 9.1."""
from types import SimpleNamespace
from PythonQt import QtCore, QtGui
import fontlab as fl
import fontpr
from fl9_vertical_layout import DEFAULTS, hb, layout
from fl9_vertical_export import (LIB_KEY, ORIGIN, EXPORT_DISABLED, has_vertical_data,
                                 set_origin, metrics, vertical_name, vertical_source, install_auto_import)

Qt = QtCore.Qt
TITLE = 'Vertical Metrics'
PANEL_ID = 0x564D39
GUIDES = LIB_KEY + '.verticalGuideX'
_panel = None


def feature_source(text, names):
    """Replace only our generated section, respecting existing single substitutions."""
    import re
    from io import StringIO
    from fontlab_private.fontTools.feaLib import ast
    from fontlab_private.fontTools.feaLib.parser import Parser

    start, end = '# BEGIN Vertical Metrics', '# END Vertical Metrics'
    text = re.sub(r'\n' + start + r'\n(?:  sub [^\n]+;\n)+' + end + r'(?=\n)', '', text)
    if start in text or end in text:
        raise ValueError('Features에서 Vertical Metrics 자동 생성 영역을 확인하세요.')
    pairs = {n[:-5]: n for n in sorted(names) if n.endswith('.vert')
             and not n[:-5].endswith('.vert') and n[:-5] in names}
    if not pairs:
        raise ValueError('기본 글립과 .vert 쌍이 없습니다.')

    def singles(block):
        for rule in block.statements:
            if isinstance(rule, ast.LookupReferenceStatement):
                yield from singles(rule.lookup)
            elif isinstance(rule, ast.LookupBlock):
                yield from singles(rule)
            elif isinstance(rule, ast.SingleSubstStatement) and not (rule.prefix or rule.suffix):
                bases = rule.glyphs[0].glyphSet()
                targets = rule.replacements[0].glyphSet()
                yield from zip(bases, targets * len(bases) if len(targets) == 1 else targets)

    blocks = []
    if re.search(r'\bfeature\s+(vert|vrt2)\b', text):
        blocks = Parser(StringIO(text), glyphNames=names, followIncludes=False).parse().statements
    inserts = []
    for tag in ('vert', 'vrt2'):
        missing = pairs.copy()
        existing = None
        for block in blocks:
            if isinstance(block, ast.FeatureBlock) and block.name == tag:
                existing = block
                for base, dest in singles(block):
                    if base in pairs and dest != pairs[base]:
                        raise ValueError(f'{tag} 충돌 · {base} → {dest} / {pairs[base]}')
                    missing.pop(base, None)
        if missing:
            rules = '\n'.join(f'  sub {ast.asFea(base)} by {ast.asFea(dest)};'
                              for base, dest in missing.items())
            generated = f'\n{start}\n{rules}\n{end}'
            # FontLab discards a second feature block with the same tag on readback.
            if existing:
                loc = existing.location
                offset = sum(map(len, text.splitlines(True)[:loc.line-1])) + loc.column - 1
                brace = text.index('{', offset) + 1
                inserts.append((brace, generated))
            else:
                if text and not text.endswith('\n'):
                    text += '\n'
                text += f'feature {tag} {{{generated}\n}} {tag};\n'
    for pos, generated in sorted(inserts, reverse=True):
        newline = '' if text[pos:].startswith('\n') else '\n'
        text = text[:pos] + generated + newline + text[pos:]
    return text, len(pairs)


def current():
    ws = fl.flWorkspace.instance()
    canvas = ws.getActiveCanvas()
    block = ws.getActiveTextBlockModel() if canvas else None
    info = block.getActiveGlyph() if block else None
    if not info or info.isNullGlyph or not info.activeLayer or not canvas.viewPort.visible:
        return None
    if info.glyph.package.fgId != ws.currentPackage.fgId:
        return None
    return canvas, block, info


def selected_names(package):
    # currentGlyph can still be the last glyph edited in another tab.
    try:
        glyphs = fontpr.get_current_glyphs()['glyphs']
    except fontpr.Error:  # Empty selection
        return ()
    return tuple(dict.fromkeys(g['name'] for g in glyphs if g['package_id'] == package.fgId))


def identity(context):
    canvas, block, info = context
    return canvas.id, info.glyph.package.fgId, info.glyph.id, info.activeLayer.id


def active_index(items, active):
    for i, item in enumerate(items):
        if item.id == active.id:
            return i
    # FL9 can rebuild placements when native OpenType processing changes.
    for i, item in enumerate(items):
        if not item.isNullGlyph and item.transform == active.transform:
            return i


def source_slots(codes, native):
    # A native ligature retains the symbol of its first source character.
    slots = []
    start = 0
    for cp in native:
        start = next((i for i in range(start, len(codes)) if codes[i] == cp), start)
        slots.append(min(start, len(codes) - 1))
        start += 1
    return slots


def text_field(canvas, name='valueString'):
    window = canvas.viewPort
    while window and window.objectName != 'GlyphWindow':
        window = window.parentWidget()
    if window:
        return window.findChild('QLineEdit', name)


def guide_x(package, layer):
    if package.master == layer.name:
        value = package.masterLib.get(GUIDES)
        if value is not None:
            return round(value)
    return round(layer.advanceWidth / 2)


def spacing(package, layer):
    height, origin = metrics(package, layer)
    # FL9's layer bounds can include off-curve handles beyond the actual ink.
    path = outline(layer)
    box = layer.boundingBox if path.isEmpty() else path.boundingRect()
    # The smaller Qt rectangle coordinate is the lower font coordinate.
    return height, origin, origin - round(box.bottom()), height - origin + round(box.top())


def outline(layer):
    path = QtGui.QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for shape in layer.shapes:
        shape.ensurePaths()
        path.addPath(shape.transform.map(shape.closedPath))
    return path


def rotate_layer(layer, upm, origin):
    """Rotate the cloned layer clockwise after each shape's local transform."""
    shift = upm - origin
    for shape in layer.shapes:
        tr = shape.transform
        if not tr.isAffine():
            raise ValueError('원근 변환이 있는 요소는 회전 복제할 수 없습니다.')
        shape.transform = QtGui.QTransform(tr.m12(), -tr.m11(), tr.m22(), -tr.m21(),
                                           shift + tr.dy(), origin - tr.dx())
    for anchor in layer.anchors:
        point = QtCore.QPointF(shift + anchor.point.y(), origin - anchor.point.x())
        anchor.expressionX = anchor.expressionY = ''
        anchor.point = point
    layer.advanceHeight = layer.advanceWidth
    layer.advanceWidth = upm
    set_origin(layer, origin)


def columns(package, layers, shaped, anchor, lines, pitch, solo):
    """Position both views from one output run. The native editor owns the active outline."""
    rows = lines or (0,) * len(layers)
    master = layers[anchor].name
    placements = []
    y = 0.
    row = rows[0]
    for j, (source, name, delta, dx, dy) in enumerate(shaped):
        i = j if solo else source
        layer = layers[i]
        if not layer:
            continue
        if name != layer.glyph.name:
            layer = package[name].getLayerByName(master) or layer
        if row != rows[i]:
            row, y = rows[i], 0.
        x = (rows[anchor] - row) * pitch
        height, origin = metrics(package, layer)
        advance = height + delta
        # Align the left edges of the em squares, including narrow Latin glyphs.
        left = x - package.upm / 2 + dx
        baseline = y - origin + dy
        point = QtCore.QPointF(left + layer.advanceWidth / 2, baseline)
        path = outline(layer).translated(left, baseline)
        if i <= anchor:
            focus = point
            center = y - advance / 2
        placements.append((i, path, point, left, y, advance))
        y -= advance
    proof, cells, positions = [], [], {}
    bounds = QtCore.QRectF()
    for i, path, point, left, top, advance in placements:
        offset = i - anchor
        proof.append((offset, path.translated(0., -center)))
        positions[offset] = point - focus
        path = path.translated(-focus.x(), -focus.y())
        cells.append((offset, path))
        box = QtCore.QRectF(left - focus.x(), top - focus.y() - advance, package.upm, advance)
        bounds = bounds.united(box).united(path.boundingRect())
    return proof, cells, positions, bounds


def draw(painter, transform, cells, values, width, guide, preview):
    height, origin, top, bottom = values
    painter.save()
    try:
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        painter.setPen(Qt.NoPen)
        color = QtGui.QColor('#000000')
        for offset, path in cells:
            if not offset and not preview:
                continue
            painter.fillPath(transform.map(path), color)
        if preview:
            return
        pen = QtGui.QPen(QtGui.QColor(42, 144, 191, 155))
        pen.setWidthF(1)
        painter.setPen(pen)
        half = width / 2
        def line(x1, y1, x2, y2):
            painter.drawLine(transform.map(QtCore.QPointF(x1, y1)),
                             transform.map(QtCore.QPointF(x2, y2)))
        for y in (origin, origin - height):
            line(-half, y, half, y)
            handle = transform.map(QtCore.QPointF(half, y))
            painter.fillRect(QtCore.QRectF(handle.x()-4, handle.y()-2, 8, 4), pen.color())
        pen.setStyle(Qt.DashLine)
        pen.setColor(QtGui.QColor(42, 144, 191, 96))
        painter.setPen(pen)
        line(guide, origin + width * 2, guide, origin - height - width * 2)
        pen.setStyle(Qt.SolidLine)
        pen.setColor(QtGui.QColor(224, 126, 55, 218))
        pen.setWidthF(2)
        painter.setPen(pen)
        line(-half, origin, -half, origin - top)
        line(-half, origin - height, -half, origin - height + bottom)
    finally:
        painter.restore()


def canvas_transform(canvas, block, info):
    def point(x, y):
        local = info.transform.map(QtCore.QPointF(info.activeLayer.advanceWidth / 2 + x, y))
        return canvas.mapToViewportF(block.transform.map(local))
    o, x, y = point(0, 0), point(1, 0), point(0, 1)
    return QtGui.QTransform(x.x()-o.x(), x.y()-o.y(), y.x()-o.x(), y.y()-o.y(), o.x(), o.y())


class Proof(QtGui.QLabel):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.drag = None
        self.consumed = False
        self.pan = None
        self.space = False

    def navigation(self, window, event):
        E = QtCore.QEvent
        if event.type() == E.WindowDeactivate:
            self.space = False
        if event.type() not in (E.KeyPress, E.KeyRelease):
            return False
        key = event.key()
        if key == Qt.Key_Space and event.isAutoRepeat():
            return False
        if key == Qt.Key_Space and event.type() == E.KeyRelease and self.space:
            self.space = False
            ctx = current()
            if ctx:
                ctx[0].refresh()
                ctx[0].update()
            return False
        if event.modifiers() or key not in (Qt.Key_BracketLeft, Qt.Key_BracketRight, Qt.Key_Space):
            return False
        panel = self.panel
        ctx = current()
        if not ctx or not panel.window.visible or identity(ctx) != panel.key:
            return False
        viewport = ctx[0].viewPort
        if (viewport.window().windowHandle() != window or viewport.window().focusWidget() != viewport
                or (panel.text_tool and panel.text_tool.checked) or QtGui.QApplication.activePopupWidget()):
            return False
        if key == Qt.Key_Space:
            self.space = True
            ctx[0].refresh()
            ctx[0].update()
            return False
        event.accept()
        if event.type() == E.KeyPress:
            panel.move(-1 if key == Qt.Key_BracketLeft else 1)
        return True

    def scroll(self, view, dx, dy):
        if view is self:
            if not self.panel.key or (not dx and not dy):
                return False
            center = QtCore.QPointF(self.width / 2 - dx, self.height / 2 - dy)
            self.panel.pan_center = self.panel.proof_transform.inverted().map(center)
            self.panel.preview()
            return True
        ctx = current()
        if not ctx or identity(ctx) != self.panel.key or ctx[0].viewPort != view:
            return False
        canvas = ctx[0]
        rect = canvas.viewRect()
        # FL9's native scroll range only includes its single editable glyph.
        canvas.zoomTo(rect.translated(-dx * rect.width() / view.width, -dy * rect.height() / view.height))
        canvas.refresh()
        canvas.update()
        return True

    def eventFilter(self, view, event):
        E = QtCore.QEvent
        kind = event.type()
        panel = self.panel
        if view == panel.key_window:
            return self.navigation(view, event)
        if kind in (E.FocusOut, E.Hide, E.WindowDeactivate, E.UngrabMouse):
            if view is not self and kind != E.UngrabMouse:
                self.space = False
            if self.drag:
                self.drag = None
                panel.sync(True)
            self.consumed = False
            self.pan = None
            return False
        if kind == E.Wheel and not event.modifiers() and not self.drag:
            delta = event.pixelDelta()
            if not delta.isNull():
                return self.scroll(view, delta.x(), delta.y())
            delta = event.angleDelta()
            return self.scroll(view, delta.x() / 3, delta.y() / 3)
        if kind not in (E.MouseButtonPress, E.MouseButtonDblClick, E.MouseMove, E.MouseButtonRelease):
            return False
        if self.pan is not None and kind in (E.MouseMove, E.MouseButtonRelease):
            # PythonQt borrows localPos from the event. Keep a copy between events.
            point = QtCore.QPointF(event.localPos())
            delta = point - self.pan
            self.pan = None if kind == E.MouseButtonRelease else point
            if not delta.isNull():
                self.scroll(view, delta.x(), delta.y())
            return True
        if kind == E.MouseMove and not self.drag:
            return False
        if kind != E.MouseMove and event.button() != Qt.LeftButton:
            return False
        if kind == E.MouseButtonRelease and self.consumed:
            self.consumed = False
            return True
        if kind == E.MouseButtonRelease and not self.drag:
            return False
        if view is self and panel.selected:
            if kind == E.MouseButtonPress:
                self.pan = QtCore.QPointF(event.localPos())
                return True
            return False
        ctx = current()
        if not ctx or not panel.window.visible or identity(ctx) != panel.key:
            self.drag = None
            return False
        if self.drag:
            edge, start, inverse = self.drag
            pos = inverse.map(event.localPos())
            if edge == 'guide':
                guide = round(pos.x() + panel.half_advance - start)
                if kind == E.MouseButtonRelease:
                    self.drag = None
                    panel.change('guide', guide)
                else:
                    panel.guide = guide
                    panel.guide_edit.setText(str(guide))
                    ctx[0].update()
                return True
            delta = round(pos.y() - start)
            height, origin, top, bottom = panel.values
            if edge == 0:
                delta = max(delta, -height)
                height, origin, top = height + delta, origin + delta, top + delta
            else:
                delta = min(delta, height)
                height, bottom = height - delta, bottom - delta
            if kind == E.MouseButtonRelease:
                self.drag = None
                panel.change(6, (height, origin))
            else:
                panel.preview_drag(ctx, (height, origin, top, bottom))
            return True
        if kind not in (E.MouseButtonPress, E.MouseButtonDblClick) or event.modifiers():
            return False
        if self.space or fl.flWorkspace.instance().previewRender():
            if view is not self and kind == E.MouseButtonPress:
                self.pan = QtCore.QPointF(event.localPos())
                return True
            return False
        if view is not self and (not panel.token or ctx[0].viewPort != view):
            return False
        tr = panel.proof_transform if view is self else canvas_transform(*ctx)
        inverse = tr.inverted()
        pos = inverse.map(event.localPos())
        height, origin = panel.values[:2]
        scale = (tr.m21() ** 2 + tr.m22() ** 2) ** .5
        if view is not self and kind == E.MouseButtonPress and panel.edits[0].enabled:
            edge = min((0, 1), key=lambda n: abs(pos.y() - origin + n * height))
            distance = abs(pos.y() - origin + edge * height) * scale
            if distance <= 4 and (abs(pos.x()) - panel.width / 2) * scale <= 4:
                # Keep the current outline editable even at zero sidebearing.
                if (panel.width / 2 - pos.x()) * scale > 5:
                    point = event.pos()
                    hit = QtCore.QRectF(point.x()-4, point.y()-4, 8, 8)
                    if tr.map(dict(panel.cells)[0]).intersects(hit):
                        return False
                self.drag = edge, pos.y(), inverse
                return True
            if (panel.guide_edit.enabled and abs(pos.x() - panel.guide_offset) * scale <= 4
                    and origin - height < pos.y() < origin):
                point = event.pos()
                hit = QtCore.QRectF(point.x()-4, point.y()-4, 8, 8)
                if tr.map(dict(panel.cells)[0]).intersects(hit):
                    return False
                self.drag = 'guide', pos.x() - panel.guide_offset, inverse
                return True
        if view is self and kind == E.MouseButtonPress:
            self.pan = QtCore.QPointF(event.localPos())
            return True
        if not any(a.enabled for a in panel.arrows):
            return False
        for offset, path in (panel.proof_cells if view is self else panel.cells):
            if not offset or not path.boundingRect().contains(pos):
                continue
            if view is not self and origin - height < pos.y() < origin and abs(pos.x()) < panel.width / 2:
                continue
            self.consumed = True
            if kind == E.MouseButtonDblClick:
                panel.move(offset, keep_view=True)
            return True
        return False


class Number(QtGui.QLineEdit):
    def __init__(self, panel, index):
        super().__init__()
        self.panel, self.index = panel, index
        self.setAlignment(Qt.AlignRight)
        self.setMinimumWidth(50)
        self.setMaximumWidth(90)
        self.setMaxLength(6)
        self.returnPressed.connect(self.commit)

    def commit(self):
        try:
            self.panel.change(self.index, int(self.text))
        except ValueError:
            self.panel.sync(True)
            self.panel.note.setText('정수를 입력하세요.')
        self.selectAll()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Up, Qt.Key_Down):
            step = 10 if event.modifiers() & Qt.ShiftModifier else 1
            value = self.panel.guide if self.index == 'guide' else self.panel.values[self.index]
            delta = step if event.key() == Qt.Key_Up else -step
            relative = bool(self.panel.selected and self.index != 'guide')
            self.panel.change(self.index, delta if relative else value + delta, relative=relative)
            self.selectAll()
        elif event.key() == Qt.Key_Escape:
            self.panel.sync(True)
        else:
            QtGui.QLineEdit.keyPressEvent(self, event)


class Panel:
    def __init__(self, main, menu, previous):
        self.main, self.menu = main, menu
        self.key = self.token = self.signature = None
        self.key_window = None
        self.selected = ()
        self.font_stamp = None
        self.text_tool = main.findChild('QAction', 'actionText')
        self.point_size = getattr(previous, 'point_size', 24.)
        self.layout_key = self.feature_key = None
        self.options = getattr(previous, 'options', {})
        self.pan_center = self.preview_source = None
        self.solo = previous.solo if previous else {}
        self.cells = []
        self.values = (0, 0, 0, 0)
        if previous:
            previous.stop()
            self.window, self.action = previous.window, previous.action
            previous.body.hide()
            previous.body.deleteLater()
        else:
            self.window = fl.CreatePanel(PANEL_ID, TITLE)
            self.window.setObjectName('VerticalMetrics')
            self.window.setWindowTitle(TITLE)
            self.window.resize(310, 540)
            QtGui.QVBoxLayout(self.window).setContentsMargins(0, 0, 0, 0)
            main.registerCustomPanel(self.window)
            self.action = QtGui.QAction(TITLE, menu.parent())
        self.window.setMinimumSize(260, 314)
        self.body = QtGui.QWidget()
        self.window.layout().addWidget(self.body)
        self.body.setStyleSheet("""
            QWidget {font-size:11px;}
            QLabel#proof {background:white;}
            QLabel#glyph {font-size:12px; font-weight:600;}
            QLabel#position {color:#73787e; font-size:10px;}
            QLineEdit {background:palette(base); border:1px solid rgba(128,128,128,54); border-radius:4px; padding:3px;}
            QLineEdit:focus {border-color:#408cbd;}
            QPushButton, QToolButton {background:palette(button); border:0; border-radius:4px; padding:4px 5px;}
            QPushButton::menu-indicator {subcontrol-origin:padding; subcontrol-position:center right; right:7px;}
            QToolButton {background:transparent;}
            QToolButton:checked {background:palette(highlight); color:palette(highlighted-text);}
            QScrollArea {border:0; background:palette(base);}
            QWidget#features {background:palette(base);}
            QCheckBox {spacing:3px;}
            QPushButton:hover, QToolButton:hover {background:rgba(128,128,128,32);}
            QPushButton:pressed, QToolButton:pressed {background:rgba(128,128,128,54);}
            QPushButton#mode {background:#30343a; color:white; font-weight:600;}
            QPushButton#mode:hover {background:#4c535b;}
            QWidget#separator {background:rgba(128,128,128,54);}
        """)
        box = QtGui.QVBoxLayout(self.body)
        box.setContentsMargins(9, 8, 9, 16)
        box.setSpacing(4)
        self.text = QtGui.QLineEdit()
        self.text.setToolTip('Return으로 현재 글립 창의 문장을 교체합니다.')
        self.text.returnPressed.connect(self.set_text)
        text_row = QtGui.QHBoxLayout()
        text_row.setSpacing(4)
        text_row.addWidget(self.text, 1)
        self.ot = QtGui.QToolButton()
        self.ot.setText('OT')
        self.ot.setToolTip('OpenType 피처')
        self.ot.setCheckable(True)
        self.ot.setFixedSize(32, 22)
        text_row.addWidget(self.ot)
        box.addLayout(text_row)
        self.proof = Proof(self)
        self.proof.installEventFilter(self.proof)
        self.proof.setToolTip('더블클릭으로 글립 편집 · 드래그로 이동')
        self.proof.setObjectName('proof')
        self.proof.setAlignment(Qt.AlignCenter)
        self.proof.setMinimumSize(72, 90)
        self.proof.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Expanding)
        proof_row = QtGui.QHBoxLayout()
        proof_row.setSpacing(4)
        proof_row.addWidget(self.proof, 1)
        self.sidebar = QtGui.QScrollArea()
        self.sidebar.setFixedWidth(78)
        self.sidebar.setWidgetResizable(True)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar.hide()
        self.ot.toggled.connect(self.sidebar.setVisible)
        proof_row.addWidget(self.sidebar)
        box.addLayout(proof_row, 1)
        tools = QtGui.QHBoxLayout()
        tools.setSpacing(3)
        self.isolate = QtGui.QPushButton('세로 보기')
        self.isolate.setObjectName('mode')
        self.isolate.setToolTip('세로 보기에서는 OT 피처로 치환된 글립을 바로 편집합니다.')
        self.isolate.clicked.connect(self.toggle_solo)
        self.fit = QtGui.QToolButton()
        self.fit.setText('글줄 맞춤')
        self.fit.setToolTip('편집창에 세로 글줄 맞춤')
        self.fit.clicked.connect(self.fit_view)
        tools.addWidget(self.isolate)
        tools.addWidget(self.fit)
        self.selection_label = QtGui.QLabel()
        self.selection_label.hide()
        tools.addWidget(self.selection_label)
        tools.addStretch(1)
        self.size_edit = QtGui.QLineEdit()
        self.size_edit.setFixedSize(62, 22)
        self.size_edit.setAlignment(Qt.AlignCenter)
        self.size_edit.setText(f'{self.point_size:g} pt')
        self.size_edit.setToolTip('미리보기 글자 크기 (pt)')
        self.size_edit.editingFinished.connect(self.set_size)
        for label, factor in [('−', .8), ('+', 1.25)]:
            button = QtGui.QToolButton()
            button.setText(label)
            button.setFixedSize(22, 22)
            button.clicked.connect(lambda *_, f=factor: self.set_size(f))
            tools.addWidget(button)
            if factor < 1:
                tools.addWidget(self.size_edit)
        box.addLayout(tools)
        line = QtGui.QWidget()
        line.setObjectName('separator')
        line.setFixedHeight(1)
        box.addWidget(line)
        self.header = QtGui.QWidget()
        header = QtGui.QHBoxLayout(self.header)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(2)
        self.fold = QtGui.QToolButton()
        self.fold.setText('▾')
        self.fold.setFixedSize(20, 22)
        self.fold.setToolTip('세로 메트릭 접기 / 펼치기')
        self.fold.clicked.connect(self.toggle_controls)
        header.addWidget(self.fold)
        self.title = QtGui.QLabel()
        self.title.setObjectName('glyph')
        self.title.setMinimumWidth(10)
        self.title.setTextFormat(Qt.PlainText)
        header.addWidget(self.title, 1)
        self.note = QtGui.QLabel()
        self.note.setObjectName('position')
        self.note.setTextFormat(Qt.PlainText)
        self.note.setWordWrap(True)
        self.note.setMinimumWidth(46)
        self.note.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        header.addWidget(self.note)
        self.arrows = []
        for direction, label in [(-1, '↑'), (1, '↓')]:
            button = QtGui.QToolButton()
            button.setText(label)
            button.setFixedSize(28, 23)
            button.clicked.connect(lambda *_, n=direction: self.move(n))
            header.addWidget(button)
            self.arrows.append(button)
        box.addWidget(self.header)
        self.controls = QtGui.QWidget()
        box.addWidget(self.controls)
        grid = QtGui.QGridLayout(self.controls)
        grid.setContentsMargins(0, 1, 0, 0)
        grid.setSpacing(4)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        grid.setColumnMinimumWidth(2, 4)
        self.edits = []
        for n, label in enumerate(('진행 높이', '세로 원점', '위 여백', '아래 여백')):
            field = Number(self, n)
            field.setToolTip(('아래 경계 이동', '글자틀 위쪽 경계의 Y 좌표 · 진행 높이 유지', '높이를 유지하며 위 여백 조정',
                              '위 여백을 유지하며 높이 조정')[n] + ' · ↑↓ 1 / Shift 10')
            col = (n % 2) * 3
            grid.addWidget(QtGui.QLabel(label), n // 2, col)
            grid.addWidget(field, n // 2, col + 1)
            self.edits.append(field)
        self.guide_edit = Number(self, 'guide')
        self.guide_edit.setToolTip('현재 마스터의 FontLab X 좌표 · 글자틀 왼쪽이 0 · ↑↓ 1 / Shift 10')
        grid.addWidget(QtGui.QLabel('기준선 X'), 2, 0)
        grid.addWidget(self.guide_edit, 2, 1)
        self.tasks = QtGui.QPushButton('작업')
        actions = QtGui.QMenu(self.tasks)
        self.tasks.setMenu(actions)
        grid.addWidget(self.tasks, 2, 3, 1, 2)

        self.balance = actions.addAction('위아래 여백 균등')
        self.balance.triggered.connect(lambda *_: self.change(4, 0))
        self.em = actions.addAction('전각 높이')
        self.em.triggered.connect(lambda *_: self.change(5, 0))
        actions.addSeparator()
        self.create = actions.addAction('.vert 복제')
        self.create.triggered.connect(self.create_vertical)
        self.rotate = actions.addAction('90° 회전 복제')
        self.rotate.triggered.connect(lambda *_: self.create_vertical(rotate=True))
        self.build = actions.addAction('vert·vrt2 빌드')
        self.build.triggered.connect(self.build_features)
        actions.addSeparator()
        self.export_action = actions.addAction('세로쓰기 사본 출력')
        self.export_action.setCheckable(True)
        actions.aboutToShow.connect(self.sync_export)
        self.export_action.triggered.connect(self.toggle_export)
        if menu.menuAction() not in menu.parent().actions():
            menu.parent().addAction(menu.menuAction())
        menu.menuAction().setVisible(True)
        icon = QtGui.QPixmap()
        icon.loadFromData(b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
          <path d="M1.5 2h3.25v2.25Q4.75 6 2 6.5M7.25 1.25v6M7.25 4h1.75
                   M1.5 9.75v4h3.75M7.25 8.75v6M7.25 11.5h1.75M13 2v11.75m-1.75-2.25 1.75 2.25 1.75-2.25"
                fill="none" stroke="black" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
          </svg>''')
        icon.setDevicePixelRatio(2)
        self.action.setIcon(QtGui.QIcon(icon))
        self.action.setIconVisibleInMenu(True)
        self.window.setWindowIcon(self.action.icon)
        self.action.triggered.connect(self.open)
        menu.aboutToShow.connect(self.sync_menu)
        menu.parent().aboutToShow.connect(self.sync_menu)
        self.sync_menu()
        self.origins = previous.origins if previous and hasattr(previous, 'origins') else {}
        self.font_origins = getattr(previous, 'font_origins', {})
        self.export_states = getattr(previous, 'export_states', {})
        signals = fl.flItems.instance().qobject
        self.undo = signals.signalUndoRedo
        self.undo.connect(self.restore_origin)
        self.history = signals.historyIndexChanged
        self.history.connect(self.restore_font_origins)
        self.font_signals = (signals.glyphsSelectionChanged, signals.historyChanged)
        for signal in self.font_signals:
            signal.connect(self.selection_changed)
        self.timer = QtCore.QTimer(self.body)
        self.timer.timeout.connect(self.sync)
        self.timer.start(180)

    def feature_list(self, fid, tags):
        key = (fid, sorted(tags | {'vert'}))
        if self.feature_key == key:
            return
        self.feature_key = key
        self.checks = {}
        widget = QtGui.QWidget()
        widget.setObjectName('features')
        column = QtGui.QVBoxLayout(widget)
        column.setContentsMargins(5, 5, 5, 5)
        column.setSpacing(4)
        reset = QtGui.QToolButton()
        reset.setText('기본값 복원')
        reset.clicked.connect(lambda *_: self.feature_change(None))
        column.addWidget(reset)
        for tag in key[1]:
            check = QtGui.QCheckBox(tag)
            check.clicked.connect(lambda on, t=tag: self.feature_change(t, on))
            if tag in ('kern', 'vrtr'):
                check.setEnabled(False)
                check.setToolTip('가로 조판 또는 자동 회전 전용 피처')
            self.checks[tag] = check
            column.addWidget(check)
        column.addStretch(1)
        self.sidebar.setWidget(widget)
        self.update_checks(fid)

    def update_checks(self, fid):
        options = self.options.get(fid, {})
        for tag, check in self.checks.items():
            check.setChecked(options.get(tag, tag in DEFAULTS))

    def feature_change(self, tag, on=False):
        ctx = current()
        if not self.selected and (not ctx or identity(ctx) != self.key):
            return
        fid = self.key[1]
        options = self.options.setdefault(fid, {})
        if tag is None:
            options.clear()
        else:
            options[tag] = on
            if on and tag in ('vert', 'vrt2'):
                options['vert' if tag == 'vrt2' else 'vrt2'] = False
        self.update_checks(fid)
        if self.selected:
            self.sync(True)
            return
        view = self.remember_view(ctx)
        self.restore_view(view)

    def toggle_controls(self, *_):
        show = not self.controls.visible
        self.controls.setVisible(show)
        self.fold.setText('▾' if show else '▸')

    def sync_menu(self):
        for action in self.menu.actions():
            if action.data() == PANEL_ID:
                action.setVisible(False)
        if self.action not in self.menu.actions():
            self.menu.addAction(self.action)

    def open(self, *_):
        self.main.showPanel(PANEL_ID, True)
        dock = self.window.window()
        if type(dock).__name__ == 'YDock' and dock.width < self.window.minimumWidth:
            sections = dock.findChildren('YPanel')
            if len(sections) == 1:
                right = dock.geometry.right()
                dock.resize(310, 540)
                sections[0].resize(310, 540)
                dock.move(max(0, right - dock.width + 1), dock.y)
        self.sync(True)

    def stop(self):
        self.undo.disconnect(self.restore_origin)
        self.history.disconnect(self.restore_font_origins)
        for signal in self.font_signals:
            signal.disconnect(self.selection_changed)
        self.timer.stop()
        self.detach()
        self.menu.aboutToShow.disconnect(self.sync_menu)
        self.menu.parent().aboutToShow.disconnect(self.sync_menu)
        self.action.triggered.disconnect(self.open)

    def detach(self):
        self.proof.drag = None
        self.proof.consumed = False
        self.proof.pan = None
        self.proof.space = False
        if self.key_window is not None:
            self.key_window.removeEventFilter(self.proof)
            self.key_window = None
        if self.token:
            cid, token, overlay = self.token
            self.token = None
            for canvas in fl.flWorkspace.instance().canvases() or ():
                if canvas.id == cid:
                    canvas.viewPort.removeEventFilter(self.proof)
                    canvas.removePythonPainter(token)
                    canvas.removePythonPainter(overlay)
                    canvas.update()
                    break

    def shape(self, package, master, inputs, lines):
        revision = package.featuresContainer().currentHistoryState()
        options = self.options.get(package.fgId, {})
        layout_key = (package.fgId, package.glyphsCount, master, revision, inputs, lines,
                      tuple(sorted(options.items())))
        if self.layout_key != layout_key:
            shaped, tags = layout(package, inputs, lines, options)
            self.feature_list(package.fgId, tags)
            self.shaped = []
            for i, target, delta, dx, dy in shaped:
                if target and target == inputs[i] and options.get('vert', False):
                    target = vertical_name(package, target, master)
                if target != inputs[i]:
                    glyph = package[target]
                    if glyph is None or glyph.getLayerByName(master) is None:
                        target = inputs[i]
                self.shaped.append((i, target, delta, dx, dy))
            self.layout_key = layout_key
        return layout_key

    def selection_changed(self, *_):
        self.font_stamp = None

    def selection_mode(self, names):
        if bool(names) != bool(self.selected):
            self.selection_label.setVisible(bool(names))
            for button in (self.isolate, self.fit, *self.arrows):
                button.setVisible(not names)
            self.proof.setToolTip('드래그로 이동' if names else '더블클릭으로 글립 편집 · 드래그로 이동')
            self.text.setReadOnly(bool(names))
            self.text.setToolTip('폰트 창에서 선택한 글립' if names else 'Return으로 현재 글립 창의 문장을 교체합니다.')
            self.build.setText('vert·vrt2 빌드 (폰트 전체)' if names else 'vert·vrt2 빌드')
        self.selected = names

    def target_package(self):
        if self.selected:
            ws = fl.flWorkspace.instance()
            panel, package = ws.activeFontPanel, ws.currentPackage
            if (panel and panel.visible and package and not current()
                    and (None, package.fgId, package.master, selected_names(package)) == self.key):
                return package
        else:
            ctx = current()
            if ctx and identity(ctx) == self.key:
                return ctx[2].glyph.package

    def sync_font(self, package, force):
        stamp = (package.fgId, package.master, package.currentHistoryState(), package.glyphsCount,
                 package.featuresContainer().currentHistoryState(), self.proof.width, self.proof.height)
        if not force and self.font_stamp == stamp:
            return bool(self.selected)
        self.font_stamp = stamp
        names = selected_names(package)
        if not names:
            return False
        master = package.master
        layers = [package[name].getLayerByName(master) for name in names]
        if not all(layers):
            return False
        key = (None, package.fgId, master, names)
        enabled = all(layer.isMasterLayer and not layer.isLocked for layer in layers)
        if self.key != key:
            self.detach()
            self.pan_center = self.preview_source = None
            self.note.clear()
        self.selection_mode(names)
        self.key, self.signature = key, None
        self.header.show()
        self.body.setEnabled(True)
        self.text.setEnabled(True)
        codes = (package.fgPackage[name].unicode for name in names)
        self.text.setText(''.join(chr(cp) if cp and chr(cp).isprintable() else '/' + name + ' '
                                  for name, cp in zip(names, codes)))
        self.text.setCursorPosition(0)
        self.selection_label.setText(f'폰트 창 · {len(names)}개 선택')
        self.title.setText((names[0] if len(names) == 1 else '선택 글립') + '  ·  ' + master)
        self.title.setToolTip(self.title.text)
        can_create = enabled and any(not n.endswith('.vert') and package[n + '.vert'] is None for n in names)
        self.create.setEnabled(can_create)
        self.rotate.setEnabled(can_create)
        self.balance.setEnabled(enabled)
        self.em.setEnabled(enabled)
        self.upm = package.upm
        self.width = self.upm
        self.half_advance = layers[0].advanceWidth / 2
        self.guide = guide_x(package, layers[0])
        self.guide_edit.setText(str(self.guide))
        self.guide_edit.setEnabled(enabled)
        values = [spacing(package, layer) for layer in layers]
        self.values = values[0]
        for field, column in zip(self.edits, zip(*values)):
            field.setPlaceholderText('—')
            field.setText(str(column[0]) if len(set(column)) == 1 else '')
            field.setEnabled(enabled)
        self.shape(package, master, names, ())
        # Flow the selection down, then left. Keep the user's point size.
        scale = self.point_size * self.proof.logicalDpiY() / (72 * self.upm)
        height = (self.proof.height - 12) / scale
        x = y = tallest = 0
        cells = []
        for i, name, delta, dx, dy in self.shaped:
            layer = layers[i] if name == names[i] else package[name].getLayerByName(master)
            advance, origin = metrics(package, layer)
            advance += delta
            if y and y + advance > height:
                x -= self.upm
                y = 0
            cells.append((i, outline(layer).translated(x + dx, -y - origin + dy)))
            y += advance
            tallest = max(tallest, y)
        left = min((-x - self.upm) / 2, self.proof.width / (2 * scale) - self.upm)
        self.proof_cells = [(i, path.translated(left, tallest / 2)) for i, path in cells]
        if not enabled:
            self.note.setText('읽기 전용 레이어')
        elif all(path.isEmpty() for _, path in cells):
            self.note.setText('윤곽 없음')
        elif self.note.text in ('읽기 전용 레이어', '윤곽 없음'):
            self.note.clear()
        self.preview()
        return True

    def sync(self, force=False):
        ctx = current() if self.window.visible else None
        if self.window.visible and not ctx:
            ws = fl.flWorkspace.instance()
            panel = ws.activeFontPanel
            if panel and panel.visible and ws.currentPackage:
                if self.sync_font(ws.currentPackage, force):
                    return
            else:
                self.font_stamp = None
        else:
            self.font_stamp = None
        if self.selected:
            self.selection_mode(())
        if ctx:
            canvas, block, info = ctx
            placements = block.getAllGlyphs() or []
            pos = active_index(placements, info)
        if not ctx or pos is None:
            if not self.key and not self.body.enabled:
                return
            self.detach()
            self.key = self.signature = None
            self.header.hide()
            self.title.clear()
            self.note.clear()
            self.proof.clear()
            self.text.clear()
            self.guide_edit.clear()
            for field in self.edits:
                field.setPlaceholderText('')
                field.clear()
            self.body.setEnabled(False)
            return
        key = identity(ctx)
        layer, package = info.activeLayer, info.glyph.package
        values = spacing(package, layer)
        solo = self.solo.get(canvas.id)
        if solo and (len(placements) != 1 or info.glyph.name != solo.outputs[solo.index]):
            self.solo.pop(canvas.id)
            solo = None
        if solo:
            original, names, pos = solo.text, solo.outputs, solo.index
            lines, inputs, source_pos = solo.lines, solo.inputs, solo.source_pos
        else:
            inputs = tuple(v.glyph.name if not v.isNullGlyph else None for v in placements)
            rows = tuple(block.getLineIndex(item) for item in placements)
            lines = rows if len(set(rows)) > 1 else ()
        layout_key = self.shape(package, layer.name, inputs, lines)
        if solo:
            outputs = [item[1] for item in self.shaped]
            if names != outputs:
                pos = next((j for j in reversed(range(len(outputs))) if self.shaped[j][0] <= source_pos), 0)
                solo.outputs, solo.index = outputs, pos
                if outputs[pos] != info.glyph.name:
                    self.replace_text(canvas, '/' + outputs[pos])
                    self.sync(True)
                    return
            count = len(outputs)
            lines = tuple(lines[item[0]] for item in self.shaped) if lines else ()
            layers = []
            for name in outputs:
                neighbor = package[name]
                layers.append(neighbor.getLayerByName(layer.name) if neighbor is not None else None)
            layers[pos] = layer
        else:
            count = len(placements)
            layers = [v.activeLayer if not v.isNullGlyph else None for v in placements]
        name = info.glyph.name
        can_create = not name.endswith('.vert') and package[name + '.vert'] is None
        stamp = tuple((v.id, v.advanceWidth, metrics(package, v)) if v else None for v in layers)
        guide = guide_x(package, layer)
        leading = text_field(canvas, 'valueTrackingV') if lines else None
        try:
            percent = float(leading.text.rstrip('%')) if leading is not None else 100
        except ValueError:
            percent = 100
        pitch = package.upm * percent / 100
        signature = (key, values, guide, package.master, layout_key, stamp, bool(solo), lines, pitch, pos, count, info.glyph.lastModified.toMSecsSinceEpoch(),
                     self.proof.width, self.proof.height, layer.isLocked, info.isEditable, can_create,
                     fl.flWorkspace.instance().previewRender())
        if signature == self.signature and not force:
            return
        self.proof.drag = None
        self.header.show()
        self.body.setEnabled(True)
        if self.token and (self.token[0] != canvas.id or not solo):
            self.detach()
        self.key, self.signature = key, signature
        self.values = values
        self.width = max(layer.advanceWidth, package.upm * .5)
        self.title.setText(info.glyph.name + '  ·  ' + layer.name)
        self.title.setToolTip(self.title.text)
        self.arrows[0].setEnabled(pos > 0)
        self.arrows[1].setEnabled(pos + 1 < count)
        bar = text_field(canvas)
        source = (key, pos, original if solo else bar.text if bar is not None else '')
        if self.preview_source != source:
            self.pan_center = None
            self.preview_source = source
        self.upm = package.upm
        self.text.setEnabled(bar is not None)
        self.isolate.setText('가로 보기' if solo else '세로 보기')
        self.isolate.setEnabled(bar is not None)
        self.fit.setEnabled(bool(solo))
        if not self.text.hasFocus():
            self.text.setText(original if solo else bar.text if bar is not None else '')
        enabled = info.isEditable and layer.isMasterLayer and not layer.isLocked
        self.half_advance = layer.advanceWidth / 2
        self.guide = guide
        self.guide_edit.setText(str(guide))
        self.guide_edit.setEnabled(enabled and package.master == layer.name)
        for field, value in zip(self.edits, values):
            field.setText(str(value))
            field.setEnabled(enabled)
        self.create.setEnabled(enabled and can_create and bar is not None)
        self.rotate.setEnabled(self.create.enabled)
        self.balance.setEnabled(enabled)
        self.em.setEnabled(enabled)
        position = f'{pos + 1} / {count}' if count > 1 else ''
        self.note.setText(position if enabled else '읽기 전용 레이어')
        self.lines = lines
        self.anchor = pos
        self.proof_cells, self.cells, self.positions, self.frame = columns(
            package, layers, self.shaped, self.anchor, lines, pitch, bool(solo))
        self.display_values = values
        self.display_cells = self.cells
        self.preview()
        if not self.token and solo:
            self.key_window = canvas.viewPort.window().windowHandle()
            self.key_window.installEventFilter(self.proof)
            canvas.viewPort.installEventFilter(self.proof)
            self.token = (canvas.id, canvas.appendPythonPainter(self.paint, fl.flCanvas.UnderOwner),
                          canvas.appendPythonPainter(self.paint_proof, fl.flCanvas.OverOwner))
        canvas.update()

    def preview_drag(self, ctx, values):
        height, origin = self.values[:2]
        shift = values[1] - origin
        self.display_values = values
        self.display_cells = []
        for offset, path in self.cells:
            dy = shift if offset < 0 else shift + height - values[0]
            if self.lines and self.lines[self.anchor + offset] != self.lines[self.anchor]:
                dy = shift
            if len(self.cells) == 5 and not any(a.enabled for a in self.arrows):
                dy = offset * (height - values[0])
            self.display_cells.append((offset, path.translated(0., dy) if offset else path))
        for field, value in zip(self.edits, values):
            field.setText(str(value))
        ctx[0].update()

    @property
    def guide_offset(self):
        return self.guide - self.half_advance

    def set_size(self, factor=None):
        try:
            points = (self.point_size * factor if factor else
                      float(self.size_edit.text.strip().lower().removesuffix('pt')))
            if 0.1 <= points <= 9999:
                self.point_size = round(points, 2)
        except ValueError:
            pass
        self.size_edit.setText(f'{self.point_size:g} pt')
        if self.selected:
            self.pan_center = None
            self.sync(True)
        elif self.key:
            self.preview()

    def preview(self):
        w, h = self.proof.width, self.proof.height
        image = QtGui.QPixmap(2 * w, 2 * h)
        image.setDevicePixelRatio(2)
        image.fill(Qt.white)
        center = self.pan_center if self.pan_center is not None else QtCore.QPointF()
        scale = self.point_size * self.proof.logicalDpiY() / (72 * self.upm)
        tr = QtGui.QTransform(scale, 0., 0., -scale, w / 2 - scale * center.x(),
                              h / 2 + scale * center.y())
        self.proof_transform = tr
        painter = QtGui.QPainter(image)
        try:
            draw(painter, tr, self.proof_cells, self.values, self.width, self.guide_offset, True)
        finally:
            painter.end()
        self.proof.setPixmap(image)

    def paint(self, painter, canvas):
        ctx = current()
        if not ctx or identity(ctx) != self.key or canvas.id != self.key[0]:
            return
        if self.proof.space or fl.flWorkspace.instance().previewRender():
            return
        draw(painter, canvas_transform(*ctx), self.display_cells, self.display_values, self.width, self.guide_offset, False)

    def paint_proof(self, painter, canvas):
        if not self.proof.space and not fl.flWorkspace.instance().previewRender():
            return
        ctx = current()
        if not ctx or identity(ctx) != self.key or canvas.id != self.key[0]:
            return
        viewport = canvas.viewPort
        painter.fillRect(viewport.rect, viewport.palette.base())
        tr = canvas_transform(*ctx)
        draw(painter, tr, self.cells, self.values, self.width, self.guide_offset, True)

    def remember_view(self, ctx, offset=0):
        canvas, block, info = ctx
        target = self.positions.get(offset, QtCore.QPointF())
        local = QtCore.QPointF(info.activeLayer.advanceWidth / 2 + target.x(), target.y())
        return canvas.viewRect(), block.transform.map(info.transform.map(local))

    def restore_view(self, view, center=False):
        self.sync(True)
        ctx = current()
        if not ctx or identity(ctx) != self.key:
            return
        # FL9 replaces the text block when the editable glyph changes.
        rect, target = view
        canvas, block, info = ctx
        if center:
            height, origin = self.values[:2]
            middle = QtCore.QPointF(info.activeLayer.advanceWidth / 2, origin - height / 2)
            rect.moveCenter(block.transform.map(info.transform.map(middle)))
        else:
            _, active = self.remember_view(ctx)
            rect = rect.translated(active.x() - target.x(), active.y() - target.y())
        canvas.zoomTo(rect)
        canvas.refresh()
        canvas.update()

    def fit_view(self, *_):
        ctx = current()
        if not ctx or identity(ctx) != self.key:
            return
        canvas, block, info = ctx
        height, origin = self.values[:2]
        x = info.activeLayer.advanceWidth / 2
        if self.lines:
            margin = info.glyph.package.upm * .2
            frame = self.frame.adjusted(-margin, -margin, margin, margin).translated(x, 0.)
            rect = block.transform.mapRect(info.transform.mapRect(frame))
        else:
            def point(y):
                return block.transform.map(info.transform.map(QtCore.QPointF(x, y)))
            margin = info.glyph.package.upm * 1.25
            span = abs(point(origin + margin).y() - point(origin - height - margin).y())
            rect = QtCore.QRectF(0., 0., span * .4, span)
            rect.moveCenter(point(origin - height / 2))
        canvas.zoomTo(rect)
        canvas.refresh()
        canvas.update()

    def replace_text(self, canvas, text):
        field = text_field(canvas)
        ctx = current() if canvas.id in self.solo else None
        master = ctx[2].activeLayer.name if ctx else None
        field.setFocus()
        field.selectAll()
        field.insert(text)
        field.editingFinished()
        canvas.viewPort.setFocus()
        # FL9 can select the first master of a newly created glyph.
        if master:
            ctx = current()
            if ctx and ctx[0].id == canvas.id and ctx[2].activeLayer.name != master:
                layer = ctx[2].glyph.getLayerByName(master)
                if layer is not None:
                    ctx[2].setActiveLayer(layer)

    def create_vertical(self, *_, rotate=False):
        package = self.target_package()
        if not package or not self.create.enabled:
            return
        names = self.selected or (current()[2].glyph.name,)
        master = package.master if self.selected else current()[2].activeLayer.name
        title = 'Duplicate and Rotate Vertical Glyphs' if rotate else 'Duplicate Vertical Glyphs'
        created = []
        try:
            read = vertical_source(package)
            if rotate:
                masters = fontpr.get_font_info(font_id=package.fgId)['masters']
                origins = {m['fontMaster']['name']: m['fontMaster'].get('ascender', package.ascender_value)
                           for m in masters}
            # Prepare every copy before inserting any glyphs into the font.
            copies = []
            for name in names:
                target = name + '.vert'
                if name.endswith('.vert') or package[target] is not None:
                    continue
                source = package[name]
                layers = [layer.clone() for layer in source.layers if not layer.isService]
                if rotate:
                    data = fontpr.get_glyph(font_id=package.fgId, glyph_name=name)
                    if any(not isinstance(element.get('transform', {}), dict)
                           for item in data['layers'] for element in item.get('elements', ())):
                        raise ValueError('공유 변환이 있는 요소는 회전 복제할 수 없습니다.')
                    for layer in layers:
                        origin = origins.get(layer.name, package.ascender_value)
                        rotate_layer(layer, round(package.upm), round(origin))
                elif read and read(name, master) is not None:
                    for layer in layers:
                        if layer.name == master:
                            height, origin = metrics(package, source.getLayerByName(master))
                            layer.advanceHeight = height
                            set_origin(layer, origin)
                copies.append((target, layers))

            try:
                for target, layers in copies:
                    glyph = fl.flGlyph()
                    glyph.name = target
                    package.addGlyph(glyph)
                    # addGlyph creates a different, initially empty glyph in the package.
                    glyph = package[target]
                    if glyph is None:
                        raise ValueError(target + ' 생성 실패')
                    created.append(glyph)
                    glyph.addLayers(layers)
                    glyph.bindDependencies()
                    glyph.changed()
                    glyph.update()
            finally:
                if created:
                    fl.flItems.notifyChangesApplied(title, [package] + created, True)
                    fl.flItems.notifyPackageContentUpdated(package.fgId)
            self.feature_change('vert', True)
            if self.selected:
                self.note.setText(f'{len(created)}개 생성 · {len(names) - len(created)}개 제외')
            elif current() and current()[0].id not in self.solo:
                self.toggle_solo()
        except Exception as error:
            self.sync(True)
            self.note.setText(f'{len(created)}개 생성 · {error}')

    def sync_export(self):
        package = self.target_package()
        available = package is not None and has_vertical_data(package)
        self.export_action.setEnabled(available)
        self.export_action.setChecked(available and not package.packageLib.get(EXPORT_DISABLED))

    def toggle_export(self, *_):
        package = self.target_package()
        if not package:
            return
        disabled = not self.export_action.checked
        # A whole-package undo can roll back unrelated edits to feature source.
        masters = package.mastersContainer()
        self.export_states[package.fgId, masters.currentHistoryState()] = not disabled
        self.set_export_disabled(package, disabled)
        title = 'Disable Vertical Export' if disabled else 'Enable Vertical Export'
        fl.flItems.notifyChangesApplied(title, [masters], False)
        self.export_states[package.fgId, masters.currentHistoryState()] = disabled

    @staticmethod
    def set_export_disabled(package, disabled):
        lib = package.packageLib
        if bool(lib.get(EXPORT_DISABLED)) == disabled:
            return
        if disabled:
            lib[EXPORT_DISABLED] = True
        else:
            lib.pop(EXPORT_DISABLED, None)
        package.packageLib = lib

    def build_features(self, *_):
        package = self.target_package()
        if not package:
            return
        fid = package.fgId
        try:
            panel = next((w for w in QtGui.QApplication.allWidgets()
                          if w.objectName == 'FeaturesPanel' and hasattr(w, 'doCompile')), None)
            if not panel or fl.flWorkspace.instance().currentPackage.fgId != fid:
                raise ValueError('현재 폰트와 Features 패널을 확인하세요.')
            source = fontpr.get_features(font_id=fid)
            text, count = feature_source(source['data']['text'], set(package.glyphOrder))
            if text != source['data']['text']:
                from pathlib import Path
                from tempfile import TemporaryDirectory
                result = fontpr.set_features(font_id=fid, version=1, revision=source['revision'],
                                             data={'text': text}, validate=True, dry_run=True)
                # Native import snapshots the full source for Undo, including edits to existing tags.
                with TemporaryDirectory() as folder:
                    path = Path(folder) / 'Vertical Metrics.fea'
                    path.write_text(text, encoding='utf-8')
                    panel.doLoadFeaFile(str(path))
                source = fontpr.get_features(font_id=fid)
                # FL9 may prepend default language systems to a new Features source.
                if not source['data']['text'].endswith(text):
                    raise ValueError('Features 저장 결과가 다릅니다. 컴파일 전에 소스를 확인하세요.')
            else:
                result = fontpr.compile_features(font_id=fid, revision=source['revision'], dry_run=True)
            panel.doCompile()
            if 'GSUB' not in package.fgPackage.tables.keys() or (
                    hb and not {'vert', 'vrt2'} <= layout(package, (), (), {})[1]):
                raise ValueError('vert·vrt2 컴파일 결과를 Features와 Output에서 확인하세요.')
            if result['warnings']:
                print(TITLE, result['warnings'])
            self.layout_key = None
            self.sync(True)
            self.note.setText(f'vert·vrt2 빌드 완료 · {count}쌍')
        except Exception as error:
            print(TITLE, str(error))
            self.note.setText(str(error).splitlines()[0][:90])

    def toggle_solo(self, *_):
        ctx = current()
        if not ctx or identity(ctx) != self.key:
            return
        canvas, block, info = ctx
        view = self.remember_view(ctx)
        if canvas.id in self.solo:
            solo = self.solo.pop(canvas.id)
            self.replace_text(canvas, solo.text)
            items = block.getAllGlyphs() or []
            pos = solo.source_pos
            if solo.processing:
                codes = [g.symbol.unicode for g in items]
                block.layoutProcessing = True
                items = block.getAllGlyphs() or []
                slots = source_slots(codes, [g.symbol.unicode for g in items])
                pos = max((i for i, start in enumerate(slots) if start <= pos), default=0)
            if pos < len(items) and not items[pos].isNullGlyph:
                block.setActiveGlyph(items[pos])
        else:
            items = block.getAllGlyphs()
            text = text_field(canvas).text
            if not text and len(items) == 1:
                text = '/' + info.glyph.name
            if not text or any(v.isNullGlyph for v in items):
                self.note.setText('폰트에 있는 글립으로 문장을 입력하세요.')
                return
            pos = active_index(items, info)
            if pos is None:
                return
            processing = block.layoutProcessing
            if processing:
                native = [g.symbol.unicode for g in items]
                block.layoutProcessing = False
                items = block.getAllGlyphs()
                if not items or any(v.isNullGlyph for v in items):
                    block.layoutProcessing = True
                    return
                pos = source_slots([g.symbol.unicode for g in items], native)[pos]
            names = tuple(v.glyph.name for v in items)
            lines = tuple(block.getLineIndex(item) for item in items)
            self.solo[canvas.id] = SimpleNamespace(
                text=text, inputs=names, lines=lines if len(set(lines)) > 1 else (),
                outputs=names, index=pos, source_pos=pos, processing=processing)
            self.replace_text(canvas, '/' + names[pos])
        self.restore_view(view)

    def move(self, direction, *, keep_view=False):
        ctx = current()
        if ctx and identity(ctx) == self.key:
            canvas, block, info = ctx
            action = self.main.findChild('QAction', 'actionCenter_Glyph_or_Pair')
            center = not keep_view and action is not None and action.checked
            solo = self.solo.get(canvas.id)
            if solo:
                index = solo.index + direction
                if not 0 <= index < len(solo.outputs):
                    return
                if info.glyph.package[solo.outputs[index]] is None:
                    self.note.setText('글립이 변경됐습니다. 가로 보기를 눌러 주세요.')
                    return
                view = self.remember_view(ctx, direction)
                solo.index = index
                solo.source_pos = self.shaped[index][0]
                self.replace_text(canvas, '/' + solo.outputs[solo.index])
                self.restore_view(view, center)
                return
            items = block.getAllGlyphs()
            n = active_index(items, info)
            if n is not None and 0 <= n + direction < len(items):
                neighbor = items[n + direction]
                if not neighbor.isNullGlyph:
                    view = self.remember_view((canvas, block, neighbor))
                    block.setActiveGlyph(neighbor)
                    self.restore_view(view, center)

    def set_text(self):
        ctx = current()
        if not ctx or identity(ctx) != self.key or not self.text.text:
            return
        canvas = ctx[0]
        field = text_field(canvas)
        if field is not None and field.text != self.text.text:
            isolated = self.solo.pop(canvas.id, None)
            self.replace_text(canvas, self.text.text)
            if isolated and isolated.processing:
                ctx[1].layoutProcessing = True
            self.sync(True)
            if isolated and self.isolate.enabled:
                self.toggle_solo()

    def restore_font_origins(self, *_):
        self.font_stamp = None
        ws = fl.flWorkspace.instance()
        package = ws.currentPackage
        if package and self.export_states:
            key = package.fgId, package.mastersContainer().currentHistoryState()
            if key in self.export_states:
                self.set_export_disabled(package, self.export_states[key])
        # Font window undo can change the selection and emits no per-glyph undo signal.
        if package and ws.activeFontPanel:
            for name in self.font_origins.get(package.fgId, ()):
                self.restore_origin(package, package[name])

    def restore_origin(self, package, glyph):
        # FL9 can restore advanceHeight but leave the new lib key on an empty state.
        if glyph is None or not self.origins:
            return
        for layer in glyph.layers:
            key = layer.id, layer.currentHistoryState()
            if key not in self.origins:
                continue
            origin = self.origins[key]
            data = layer.lib
            if data.get(ORIGIN) != origin:
                if origin is None:
                    data.pop(ORIGIN, None)
                else:
                    data[ORIGIN] = origin
                layer.lib = data

    def change(self, index, number, relative=False):
        package = self.target_package()
        if not package:
            self.sync(True)
            return
        if self.selected:
            layers = [package[n].getLayerByName(package.master) for n in self.selected]
        else:
            info = current()[2]
            if not info.isEditable or spacing(package, info.activeLayer) != self.values:
                self.sync(True)
                return
            layers = [info.activeLayer]
        if any(not layer or not layer.isMasterLayer or layer.isLocked for layer in layers):
            self.sync(True)
            return
        layer = layers[0]
        if index == 'guide':
            lib = package.masterLib
            if package.master == layer.name and lib.get(GUIDES) != number:
                package.masterLib = {**lib, GUIDES: number}
                fl.flItems.notifyChangesApplied('Set Vertical Guide X', package.mastersContainer(), True)
            self.sync(True)
            return
        targets = []
        for layer in layers:
            values = spacing(package, layer)
            value = values[index] + number if relative else number
            height, origin = self.adjusted(package, values, index, value)
            if not (0 <= height <= 65535 and -32768 <= origin <= 32767
                    and -32768 <= origin - round(layer.boundingBox.bottom()) <= 32767):
                self.sync(True)
                self.note.setText('세로 메트릭 범위를 벗어났습니다.')
                return
            if (height, origin) != values[:2]:
                targets.append((layer, height, origin))

        batch = bool(self.selected)
        for layer, height, origin in targets:
            lib = layer.lib
            if batch:
                # A Font window selection may never have had a Glyph window undo state.
                glyph = layer.glyph
                if not glyph.hasHistoryStates:
                    glyph.checkInitHistoryState(glyph.currentHistoryState())
                if ORIGIN not in lib:
                    self.font_origins.setdefault(package.fgId, set()).add(glyph.name)
            self.origins[layer.id, layer.currentHistoryState()] = lib.get(ORIGIN)
            layer.advanceHeight = height
            set_origin(layer, origin)
        if targets:
            glyphs = [layer.glyph for layer, _, _ in targets]
            title = ('Set Advance Height', 'Set Vertical Origin', 'Set Top Sidebearing',
                     'Set Bottom Sidebearing', 'Balance Vertical Sidebearings',
                     'Set Advance Height to Em', 'Adjust Vertical Metrics')[index]
            fl.flItems.notifyChangesApplied(title, glyphs if batch else glyphs[0], True)
            for layer, _, origin in targets:
                self.origins[layer.id, layer.currentHistoryState()] = origin
            if not batch:
                fl.Update(glyphs[0])
        if self.selected:
            self.note.clear()
        self.sync(True)

    @staticmethod
    def adjusted(package, values, index, number):
        height, origin, top, bottom = values
        if index == 0:
            height = number
        elif index == 1:
            origin = number
        elif index == 2:
            origin += number - top
        elif index == 3:
            height += number - bottom
        elif index == 4:
            origin += (bottom - top) // 2
        elif index == 5:
            height = round(package.upm)
        elif index == 6:
            height, origin = number
        return height, origin


def install(show=False, previous=None):
    global _panel
    install_auto_import()
    if _panel is None:
        main = fl.MainWindow()
        menu = main.findChild('QMenu', 'menuCustomPanels') if main else None
        if menu is None:
            QtCore.QTimer.singleShot(300, lambda: install(show, previous))
            return
        _panel = Panel(main, menu, previous)
    if show:
        _panel.open()
