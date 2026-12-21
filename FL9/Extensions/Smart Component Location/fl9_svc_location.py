"""Smart Component Location widget for FontLab 9."""
import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from PythonQt import QtCore, QtGui
import fontlab as fl

_panel = None
_setting = "SmartComponentLocation/shown"
_placement = "SmartComponentLocation/placement"
_title = "Smart Component Location"
_input_style = (
    "QLineEdit:enabled{background:palette(base);border:1px solid rgba(128,128,128,26);"
    "border-radius:4px;padding:0 4px;}"
    "QLineEdit:enabled:hover{border-color:rgba(128,128,128,108);}"
    "QLineEdit:enabled:focus{border-color:palette(highlight);}"
    "QLineEdit:disabled{background:transparent;border:1px solid transparent;}"
)


def split_location(text):
    """Keep the source prefix intact (e.g. '#' or 'Thin:')."""
    text = text.strip()
    pos = max(text.rfind("#"), text.rfind(":")) + 1
    prefix, body = text[:pos], text[pos:]
    if not body or ("=" not in body and not pos):
        return text, {}
    values = {}
    for pair in body.split(","):
        key, sep, raw = pair.partition("=")
        key = key.strip()
        if not key or not sep or key in values:
            raise ValueError("Use each axis once, as axis=value.")
        try:
            value = float(raw)
        except ValueError:
            raise ValueError(f"Enter a number for {key}.") from None
        if not math.isfinite(value):
            raise ValueError(f"Enter a finite value for {key}.")
        values[key] = value
    return prefix, values


def number(value):
    return str(int(value)) if value.is_integer() else str(value)


def compose(prefix, values):
    return prefix + ",".join(f"{key}={number(value)}" for key, value in values.items())


def selection():
    block = fl.flWorkspace.instance().getActiveTextBlockModel()
    info = block.getActiveGlyph() if block else None
    if not info or info.isNullGlyph or not info.isEditable:
        return None
    glyph = info.glyph
    layer = info.activeLayer or glyph.activeLayer
    if not layer or layer.isLocked or layer.autoLayer:
        return None
    selected = [s for s in layer.shapes if s.selected]
    if len(selected) > 1:
        return None
    if selected:
        shape = selected[0]
    else:
        active = layer.getActiveShape(False)
        shape = active[0] if active else None
    if shape and shape.isComponent:
        return block.package, glyph, layer, shape
    return None


def axis_ranges(font, source, values):
    ranges = {}
    for layer in source.layers:
        if ":" not in layer.name:
            continue
        try:
            _, coords = split_location(layer.name)
        except ValueError:
            continue
        for key, value in coords.items():
            lo, hi = ranges.get(key, (0., 0.))
            ranges[key] = min(lo, value), max(hi, value)
    for axis in font.axes:
        ranges[axis.shortName] = (axis.designMin, axis.designMax)
    for key, value in values.items():
        lo, hi = ranges.get(key, (0., 1000.))
        ranges[key] = min(lo, value), max(hi, value)
    return ranges


class AxisNumber(QtGui.QLineEdit):
    def __init__(self, apply_step):
        super().__init__()
        self.apply_step = apply_step

    def keyPressEvent(self, event):
        # PythonQt can wrap ShortcutOverride as a plain QEvent without key data.
        qt = QtCore.Qt
        modifiers = event.modifiers() & ~qt.KeypadModifier
        step = {qt.NoModifier: 1, qt.ShiftModifier: 10, qt.ControlModifier: 100}.get(modifiers)
        if step and event.key() in (qt.Key_Up, qt.Key_Down):
            event.accept()
            self.apply_step(self, step if event.key() == qt.Key_Up else -step)
            return
        QtGui.QLineEdit.keyPressEvent(self, event)


class AxisSlider(QtGui.QSlider):
    # The handle is 10px wide plus a 1px border on both sides.
    radius = 6

    def mousePressEvent(self, event):
        if event.button() != QtCore.Qt.LeftButton:
            event.ignore()
            return
        # Keep the midpoint reachable even on tracks with an odd pixel width.
        self.span = max(1, 2 * (self.width // 2 - self.radius))
        offset = event.pos().x() - (self.radius + self.span * self.value / 1000)
        self.offset = offset if abs(offset) <= self.radius else 0
        self.setSliderDown(True)
        self.seek(event)

    def seek(self, event):
        self.setValue(round(1000 * (event.pos().x() - self.radius - self.offset) / self.span))
        event.accept()

    def mouseMoveEvent(self, event):
        if self.sliderDown:
            self.seek(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.sliderDown:
            self.seek(event)
            self.setSliderDown(False)


class CardHeader(QtGui.QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.anchor = None

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.anchor = event.globalPos() - self.panel.card.pos
            event.accept()

    def mouseMoveEvent(self, event):
        if self.anchor is not None:
            self.panel.move_to(event.globalPos() - self.anchor)

    def mouseReleaseEvent(self, event):
        if self.anchor is not None:
            self.panel.save_position()
        self.anchor = None


class Panel:
    def __init__(self, main, menu):
        self.key = self.raw = None
        self.controls = {}
        self.ranges = {}
        self.drag = None
        self.main = main
        self.host = None
        self.placement = QtCore.QSettings().value(_placement)
        self.reset_action = main.findChild("QAction", "actionWidgetsResetLocation")
        if self.reset_action is not None:
            self.reset_action.triggered.connect(self.reset_position)
        self.card = QtGui.QWidget(main)
        self.card.setObjectName("fl9SmartComponentLocation")
        self.card.setFixedWidth(280)
        self.card.hide()
        stack = QtGui.QVBoxLayout(self.card)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(0)
        self.action = menu.addAction(_title)
        icon = QtGui.QPixmap()
        icon.loadFromData(b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
          <g stroke="black" stroke-width="1.4" stroke-linecap="round" fill="none">
            <path d="M1.5 5V3q0-1.5 1.5-1.5h10q1.5 0 1.5 1.5v2M1.5 10v3q0 1.5 1.5 1.5h10q1.5 0 1.5-1.5v-3"/>
            <path d="M1.5 6h7.25M12.25 6h2.25M1.5 10h2.25M7.25 10h7.25"/>
            <circle cx="10.5" cy="6" r="1.75"/><circle cx="5.5" cy="10" r="1.75"/>
          </g></svg>''')
        icon.setDevicePixelRatio(2)
        self.action.setIcon(QtGui.QIcon(icon))
        self.action.setIconVisibleInMenu(True)
        self.action.setCheckable(True)
        self.header = CardHeader(self)
        self.header.setObjectName("widgetBg")
        self.header.setAttribute(QtCore.Qt.WA_StyledBackground)
        self.header.setFixedHeight(22)
        bar = QtGui.QHBoxLayout(self.header)
        bar.setContentsMargins(4, 0, 4, 0)
        bar.setSpacing(2)
        self.close_button = QtGui.QToolButton()
        self.close_button.setFixedSize(14, 20)
        self.close_button.setText("×")
        self.close_button.setAccessibleName("Close")
        self.close_button.clicked.connect(self.action.trigger)
        bar.addWidget(self.close_button)
        self.caption = QtGui.QLabel(_title)
        self.caption.setAlignment(QtCore.Qt.AlignCenter)
        self.caption.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.caption.setStyleSheet("QLabel{font-weight:bold;background:transparent;}")
        self.caption.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Preferred)
        bar.addWidget(self.caption, 1)
        bar.addSpacing(14)
        stack.addWidget(self.header)
        body = QtGui.QWidget()
        body.setObjectName("widgetPreviewBg")
        body.setAttribute(QtCore.Qt.WA_StyledBackground)
        body.setMinimumWidth(235)
        layout = QtGui.QVBoxLayout(body)
        layout.setContentsMargins(6, 4, 6, 5)
        layout.setSpacing(3)
        self.scroll = QtGui.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtGui.QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        rows = QtGui.QWidget()
        self.grid = QtGui.QGridLayout(rows)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(5)
        self.grid.setVerticalSpacing(2)
        self.grid.setColumnStretch(1, 1)
        self.grid.setAlignment(QtCore.Qt.AlignTop)
        self.scroll.setWidget(rows)
        rows.setAutoFillBackground(False)
        self.scroll.viewport().setAutoFillBackground(False)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:0;}")
        layout.addWidget(self.scroll)
        self.field = QtGui.QLineEdit()
        self.field.setStyleSheet(_input_style + "QLineEdit:enabled{padding:0 2px;}")
        self.field.setPlaceholderText("Location")
        self.field.setToolTip("Enter a component location and press Return.")
        self.field.returnPressed.connect(self.apply_text)
        layout.addWidget(self.field)
        app = QtGui.QApplication.instance()
        app.focusChanged.connect(self.focus_changed)
        self.card.destroyed.connect(lambda *_: app.focusChanged.disconnect(self.focus_changed))
        self.field.setFixedHeight(20)
        stack.addWidget(body)
        self.body = body
        # One click emits several signals before the new selection settles.
        self.pending = QtCore.QTimer(self.card)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.refresh)
        events = fl.flItems.instance().qobject
        self.signals = (
            events.shapeActivated, events.shapeDeactivated, events.selectionChanged,
            events.glyphActivated, events.glyphDeactivated, events.layerActivated,
            events.glyphsUpdated, events.glyphUpdated, events.signalUndoRedo,
            events.canvasAttached, events.canvasRemoved, events.canvasEnterFocus,
            events.canvasLeaveFocus, events.signalFontPanelActivated, events.signalCanvasResized,
        )
        for signal in self.signals:
            signal.connect(self.schedule_refresh)
        self.action.toggled.connect(self.visibility)
        self.action.setChecked(QtCore.QSettings().value(_setting, "on") != "off")

    def schedule_refresh(self, *_):
        if self.action.checked and not self.pending.isActive():
            self.pending.start(0)

    def release_host(self, *_):
        self.card.hide()
        self.card.setParent(self.main)
        self.host = None

    def sync_host(self):
        canvas = fl.flWorkspace.instance().getActiveCanvas()
        host = canvas.viewPort if canvas else None
        while host and host.objectName != "GlyphWindow":
            host = host.parentWidget()
        if self.host != host:
            if self.host:
                self.host.destroyed.disconnect(self.release_host)
                self.release_host()
            if host:
                self.card.setParent(host)
                self.host = host
                host.destroyed.connect(self.release_host)
                self.use_widget_style()
        if host and host.visible:
            self.place()
            self.card.show()
            return True
        self.card.hide()
        return False

    def save_position(self):
        if not self.host:
            return
        # Store distances to the nearest edge or center, not the top-left pixel.
        dx = self.host.width - self.card.width
        dy = self.host.height - self.card.height
        x = self.card.x
        y = self.card.y
        ax = 2 if x > dx / 2 else 0
        ay = min(2, int(3 * (y + self.card.height / 2) / max(1, self.host.height)))
        self.placement = f"{ax},{ay},{x - ax * dx // 2},{y - ay * dy // 2}"
        QtCore.QSettings().setValue(_placement, self.placement)

    def reset_position(self, *_):
        self.placement = None
        QtCore.QSettings().remove(_placement)
        self.place()

    def move_to(self, point):
        self.card.move(max(0, min(point.x(), self.host.width - self.card.width)),
                       max(0, min(point.y(), self.host.height - self.card.height)))

    def place(self):
        if not self.host or self.header.anchor is not None:
            return
        dx = self.host.width - self.card.width
        dy = self.host.height - self.card.height
        if self.placement:
            ax, ay, x, y = map(int, self.placement.split(","))
            self.move_to(QtCore.QPoint(ax * dx // 2 + x, ay * dy // 2 + y))
        else:
            self.move_to(QtCore.QPoint(dx - 16, 36))

    def use_widget_style(self):
        native = self.host.findChild("QWidget", "GW_Variations")
        header = "QWidget#widgetBg{background:palette(window);border-top-left-radius:8px;border-top-right-radius:8px;}"
        body = "QWidget#widgetPreviewBg{border-bottom-left-radius:8px;border-bottom-right-radius:8px;}"
        base = "*{font-size:11px;}"
        if native:
            base = native.styleSheet
            top = native.findChild("QWidget", "widgetBg")
            content = native.findChild("QWidget", "widgetPreviewBg")
            if top and content:
                header, body = top.styleSheet, content.styleSheet
            button = native.findChild("QToolButton", "buttonClose")
            if button:
                self.close_button.setIcon(button.icon)
                self.close_button.setIconSize(button.iconSize)
                self.close_button.setStyleSheet(button.styleSheet)
        self.card.setStyleSheet(base)
        self.header.setStyleSheet(header + "QWidget#widgetBg{border:1px solid rgba(128,128,128,54);border-bottom:0;}")
        self.body.setStyleSheet(body + "QWidget#widgetPreviewBg{background:palette(window);border:1px solid rgba(128,128,128,54);border-top:0;}")

    def fit_rows(self):
        count = len(self.controls)
        self.scroll.setVisible(count > 0)
        self.scroll.setFixedHeight(min(count, 8) * 24 - 2 if count else 0)
        self.card.setFixedHeight(22 + 9 + 20 + (self.scroll.height + 3 if count else 0))
        self.place()

    def focus_changed(self, previous, current):
        if current is not None and any(current == edit for _, edit in self.controls.values()):
            # Select after Qt has positioned the caret for the initial mouse press.
            QtCore.QTimer.singleShot(0, current.selectAll)

    def visibility(self, visible):
        QtCore.QSettings().setValue(_setting, "on" if visible else "off")
        if visible:
            self.refresh(True)
            self.card.raise_()
        else:
            self.card.hide()
            self.pending.stop()
            self.finish_drag()

    def remove(self):
        if self.reset_action is not None:
            self.reset_action.triggered.disconnect(self.reset_position)
        self.finish_drag()
        for signal in self.signals:
            signal.disconnect(self.schedule_refresh)
        self.pending.stop()
        if self.host:
            self.host.destroyed.disconnect(self.release_host)
        self.card.hide()
        self.card.deleteLater()
        self.action.deleteLater()

    def clear_rows(self):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.blockSignals(True)
            widget.hide()
            widget.deleteLater()
        self.controls.clear()

    @staticmethod
    def identity(target):
        return tuple(obj.id for obj in target) if target else None

    def refresh(self, force=False):
        target = selection() if self.sync_host() else None
        key = self.identity(target)
        raw = target[-1].shapeData.componentLayer if target else ""
        if not force and (key, raw) == (self.key, self.raw):
            return
        self.drag = None
        self.key, self.raw = key, raw
        self.clear_rows()
        QtCore.QTimer.singleShot(0, self.fit_rows)
        self.display_location(raw)
        self.field.setDisabled(True)
        self.caption.setText("Select a variable component")
        if not target:
            return
        font, glyph, layer, shape = target
        data = shape.shapeData
        self.caption.setText(data.componentGlyph)
        self.caption.setToolTip(data.componentGlyph)
        source = font.findName(data.componentGlyph)
        if not source or data.referenceCount > 1:
            self.caption.setText("Shared element · Read only" if source else "Missing component source")
            return
        try:
            self.prefix, values = split_location(raw)
        except ValueError as error:
            self.caption.setText(str(error))
            return
        self.ranges = axis_ranges(font, source, values)
        if not self.ranges:
            self.caption.setText(f"{data.componentGlyph} · No axes")
            return
        self.values = values.copy()
        base = source.findLayer(raw) if raw and not values else None
        position = (base or layer).getMasterPosition()
        self.defaults = {}
        for axis in font.axes:
            self.defaults[axis.shortName] = position[axis.shortName] if position is not None else axis.designDef
        self.field.setEnabled(True)
        for key in dict.fromkeys([*values, *self.ranges]):
            lo, hi = self.ranges[key]
            v = values.get(key, self.defaults.get(key, min(hi, max(lo, 0.))))
            self.add_row(key, lo, hi, v)

    def add_row(self, key, lo, hi, value):
        row = len(self.controls)
        slider = AxisSlider(QtCore.Qt.Horizontal)
        slider.setTracking(True)
        slider.setFocusPolicy(QtCore.Qt.NoFocus)
        slider.setRange(0, 1000)
        slider.setEnabled(hi > lo)
        if hi > lo:
            slider.setValue(round(1000 * (value-lo)/(hi-lo)))
        edit = AxisNumber(lambda field, step: self.apply_number(key, field, step))
        font = edit.font
        font.setPixelSize(11)
        edit.setFont(font)
        edit.setText(number(float(value)))
        edit.setAlignment(QtCore.Qt.AlignRight)
        edit.setFixedSize(56, 22)
        edit.setStyleSheet(_input_style)
        edit.setAccessibleName(key)
        label = QtGui.QLabel(key)
        label.setStyleSheet("QLabel{font-weight:bold;}")
        self.grid.addWidget(label, row, 0)
        self.grid.addWidget(slider, row, 1)
        self.grid.addWidget(edit, row, 2)
        slider.setStyleSheet(
            "QSlider::groove:horizontal{height:2px;background:rgba(128,128,128,78);border-radius:1px;}"
            "QSlider::handle:horizontal{width:10px;margin:-5px 0;background:palette(base);"
            "border:1px solid palette(text);border-radius:6px;}"
        )
        self.controls[key] = (slider, edit)
        edit.editingFinished.connect(lambda: self.apply_number(key, edit))
        slider.valueChanged.connect(lambda pos: self.slide(key, pos))
        slider.sliderReleased.connect(self.finish_drag)

    def slide(self, axis, pos):
        lo, hi = self.ranges[axis]
        value = round(lo + (hi-lo)*pos/1000, 9)
        value = float(Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP))
        self.set_axis(axis, value, self.controls[axis][0].sliderDown)

    def apply_number(self, axis, edit, step=0):
        if not step and not edit.isModified():
            return
        try:
            value = float(Decimal(edit.text.strip()) + step) if step else float(edit.text.strip())
            if not math.isfinite(value):
                raise ValueError
        except (InvalidOperation, ValueError):
            self.refresh(True)
            self.caption.setText(f"Enter a finite number for {axis}.")
            return
        if self.set_axis(axis, value, False):
            slider = self.controls[axis][0]
            lo, hi = self.ranges[axis]
            lo, hi = min(lo, value), max(hi, value)
            self.ranges[axis] = lo, hi
            if hi > lo:
                slider.setEnabled(True)
                blocked = slider.blockSignals(True)
                try:
                    slider.setValue(round((value-lo)/(hi-lo)*1000))
                finally:
                    slider.blockSignals(blocked)

    def set_axis(self, axis, value, dragging):
        coords = dict(self.values)
        prefix = self.prefix
        if not coords:
            coords.update(self.defaults)
            prefix = "#"
        coords[axis] = value
        raw = compose(prefix or "#", coords)
        if dragging:
            # FontLab creates an undo entry for every SVC recomputation.
            # Keep the drag local until the slider is released.
            self.drag = raw
        elif not self.write(raw):
            return False
        self.prefix, self.values = prefix or "#", coords
        self.controls[axis][1].setText(number(value))
        self.display_location(raw)
        return True

    def display_location(self, raw):
        self.field.setText(raw)
        self.field.setCursorPosition(0)
        self.field.setToolTip(raw or "Enter a component location and press Return.")

    def apply_text(self):
        typed = self.field.text.strip()
        try:
            prefix, coords = split_location(typed)
            if not coords or coords.keys() - self.ranges.keys():
                raise ValueError("Use the displayed axis names, as axis=value.")
            if not prefix:
                prefix = self.prefix if self.values else "#"
            raw = compose(prefix or "#", coords)
        except ValueError as error:
            self.caption.setText(str(error))
            self.field.selectAll()
            return
        if self.write(raw):
            self.refresh(True)

    def write(self, raw):
        target = selection()
        if self.identity(target) != self.key or not target:
            self.refresh(True)
            return False
        font, glyph, layer, shape = target
        data = shape.shapeData
        if data.componentLayer != self.raw or data.referenceCount > 1:
            self.refresh(True)
            return False
        if raw == self.raw:
            return True
        data.componentLayer = raw
        shape.update()
        self.raw = raw
        fl.flItems.notifyChangesApplied(_title, glyph, True)
        fl.Update(glyph)
        return True

    def finish_drag(self):
        raw, self.drag = self.drag, None
        if raw is not None:
            self.write(raw)


def install():
    global _panel
    if _panel is not None:
        return
    for main in QtGui.QApplication.topLevelWidgets():
        if main.objectName == "MainWindow":
            menu = main.findChild("QMenu", "menuWidgets")
            if menu:
                _panel = Panel(main, menu)
                return
    QtCore.QTimer.singleShot(300, install)
