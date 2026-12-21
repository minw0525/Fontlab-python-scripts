"""One-row contour editing widget for FontLab 9.1."""
from PythonQt import QtCore, QtGui
import fontlab as fl

TITLE = "Node Utilities"
COMMANDS = (
    ("X", "Set X Distance", ":/images/resources/node-w.png", "↔", "Separate each equal-X pair by 10 units"),
    ("Y", "Set Y Distance", ":/images/resources/node-h.png", "↕", "Separate each equal-Y pair by 10 units"),
    ("D", "Duplicate Nodes", ":/images/resources/clone-black.png", "D", "Duplicate the selected on-curve nodes"),
    ("E", "Select Entire Contour", ":/images/resources/pref-contour.png", "○", "Select every node of each touched contour"),
    ("R", "Form Symmetrical Circle", ":/menu_tool/resources/menu_tool_rotate.png", "↻", "Complete a contour from a point-symmetric copy of the selected arc"),
)
_controller = None
_on_ready = None


def edit_nodes(key, nodes):
    """Validate the complete selection before returning the edit to apply."""
    if not nodes:
        raise ValueError("Select nodes in an editable contour.")
    contours = {n.contour.id: n.contour for n in nodes}
    if key == "E":
        def select_contours():
            for contour in contours.values():
                for n in contour.nodes():
                    n.selected = True
        return select_contours

    if key == "D":
        if any(not n.isOn() for n in nodes):
            raise ValueError("Select only on-curve nodes to duplicate.")
        selected = {n.id for n in nodes}
        insertions = []
        for contour in contours.values():
            on_curve = [n for n in contour.nodes() if n.isOn()]
            insertions.extend((contour, i) for i in reversed(range(len(on_curve)))
                              if on_curve[i].id in selected)

        def duplicate():
            for contour, index in insertions:
                contour.insertNodeTo(float(index))
        return duplicate

    if key in ("X", "Y"):
        axis = key.lower()
        on_curve = [n for n in nodes if n.isOn()]
        if not on_curve or len(on_curve) % 2:
            raise ValueError("Select an even number of on-curve nodes.")
        moves = []
        for first, second in zip(on_curve[::2], on_curve[1::2]):
            value = getattr(first, axis)
            if value != getattr(second, axis):
                raise ValueError(f"Each pair must have equal {key} coordinates.")
            prev = first.prevNode()
            offset = -5 if prev and getattr(prev, axis) < value else 5
            moves.append((first, second, value, offset))

        def separate():
            for first, second, value, offset in moves:
                setattr(first, axis, value + offset)
                setattr(second, axis, value - offset)
                first.setPrevSmooth()
                second.setNextSmooth()
        return separate

    if len(contours) != 1 or len(nodes) < 2:
        raise ValueError("Select one continuous arc including its two endpoints.")
    contour = nodes[0].contour
    ring = contour.nodes()
    selected = {n.id for n in nodes}
    starts = [i for i, n in enumerate(ring) if n.id in selected and
              (ring[i - 1].id not in selected or (i == 0 and not contour.closed))]
    if len(starts) != 1:
        raise ValueError("Select one continuous arc, including its handles.")
    start = starts[0]
    arc = (ring[start:] + ring[:start])[:len(selected)]
    if not all(n.id in selected for n in arc) or not (arc[0].isOn() and arc[-1].isOn()):
        raise ValueError("Select the arc from one on-curve endpoint to the other, including its handles.")
    first, last = arc[0], arc[-1]
    copies = []
    for n in arc[1:-1]:
        copy = n.clone()
        copy.x = first.x + last.x - n.x
        copy.y = first.y + last.y - n.y
        copies.append(copy)

    def complete_arc():
        contour.setStartPoint(first.index)
        contour.removeNodesBetween(last, first)
        if copies:
            contour.insert(last.index + 1, copies)
    return complete_arc


class NodeBar(QtGui.QFrame):
    def __init__(self, controller):
        super().__init__(controller.main)
        self.controller = controller
        self.origin = None
        self.hovered = False
        self.close_button = QtGui.QToolButton(self)
        self.close_button.setGeometry(166, 11, 16, 16)
        self.close_button.setFocusPolicy(QtCore.Qt.NoFocus)
        self.close_button.setToolTip("Close Node Utilities")
        self.close_button.setText("×")
        self.close_button.hide()

    def eventFilter(self, watched, event):
        if event.type() in (QtCore.QEvent.Move, QtCore.QEvent.Resize, QtCore.QEvent.Show, QtCore.QEvent.Hide):
            self.controller.schedule_sync()
        return False

    def enterEvent(self, event):
        self.hovered = True
        self.close_button.show()
        self.update()

    def leaveEvent(self, event):
        self.hovered = False
        self.close_button.hide()
        self.update()

    def hideEvent(self, event):
        self.origin = None
        self.hovered = False
        self.close_button.hide()

    def paintEvent(self, event):
        QtGui.QFrame.paintEvent(self, event)
        if self.hovered:
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(self.palette.windowText().color())
            painter.setOpacity(0.7)
            for y in (-4, 0, 4):
                painter.drawEllipse(QtCore.QRectF(7, self.height / 2 + y - 1, 2, 2))
            painter.end()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and event.pos().x() < 14:
            self.origin = event.globalPos() - self.pos

    def mouseMoveEvent(self, event):
        if self.origin is not None:
            self.controller.position = event.globalPos() - self.origin
            self.controller.place()

    def mouseReleaseEvent(self, event):
        if self.origin is not None:
            self.controller.settings.setValue("position", self.pos)
            self.origin = None


class Controller:
    def __init__(self, main, menu, contour_menu):
        self.main = main
        self.host = None
        self.tool = None
        self.settings = QtCore.QSettings()
        self.settings.beginGroup("NodeUtilities")
        self.position = self.settings.value("position")
        self.bar = NodeBar(self)
        self.bar.setObjectName("NodeUtilitiesBar")
        self.style_bar(None)
        self.bar.hide()
        layout = QtGui.QHBoxLayout(self.bar)
        layout.setContentsMargins(13, 2, 23, 2)
        layout.setSpacing(2)
        self.bar.setFixedSize(186, 38)
        self.actions = []
        self.separator = contour_menu.addSeparator()
        for key, name, icon, fallback, hint in COMMANDS:
            action = contour_menu.addAction(name)
            action.setObjectName("NodeUtilities_" + key)
            action.setShortcutContext(QtCore.Qt.WindowShortcut)
            seq = QtGui.QKeySequence("Ctrl+Alt+Shift+" + key)
            conflict = next((a for a in main.findChildren("QAction")
                             if a != action and seq in a.shortcuts()), None)
            if conflict is None:
                action.setShortcut(seq)
            else:
                print(f"{TITLE}: {name} shortcut is assigned to {conflict.text}.")
            action.triggered.connect(lambda checked=False, k=key, title=name: self.invoke(k, title))
            action.setToolTip(hint)
            main.addAction(action)
            self.actions.append(action)
            button = QtGui.QToolButton(self.bar)
            button.setFixedSize(28, 32)
            button.setFocusPolicy(QtCore.Qt.NoFocus)
            button.clicked.connect(action.trigger)
            button.setToolTip(hint + (" (" + seq.toString(QtGui.QKeySequence.NativeText) + ")" if conflict is None else ""))
            resource = QtGui.QIcon(icon)
            if resource.availableSizes():
                button.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
                button.setIcon(resource)
                button.setIconSize(QtCore.QSize(16, 16))
            else:
                button.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
                button.setText(fallback)
            button.setAccessibleName(name)
            layout.addWidget(button)
        self.toggle = menu.addAction(TITLE)
        icon = QtGui.QPixmap()
        icon.loadFromData(b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
          <path d="M2.5 12.5Q3 3 12.5 3" fill="none" stroke="black" stroke-width="1.4"/>
          <path d="M1 11h3.5v3.5H1zM11 1.25h3.5v3.5H11zM10 8h1.5v6H10zM7.75 10.25h6v1.5h-6z"/>
          <circle cx="5.5" cy="6" r="1.8"/></svg>''')
        icon.setDevicePixelRatio(2)
        self.toggle.setIcon(QtGui.QIcon(icon))
        self.toggle.setIconVisibleInMenu(True)
        self.toggle.setCheckable(True)
        self.bar.close_button.clicked.connect(self.toggle.trigger)
        self.toggle.toggled.connect(self.visibility)
        self.pending = QtCore.QTimer(self.bar)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.sync)
        events = fl.flItems.instance().qobject
        # In FL 9.1.9829 even a passive toolChanged callback breaks canvas input.
        # The Toolbox event filter already tracks visibility and position changes.
        self.signals = (
            events.canvasAttached, events.canvasRemoved, events.canvasEnterFocus,
            events.canvasLeaveFocus, events.signalFontPanelActivated,
            events.signalCanvasResized,
        )
        for signal in self.signals:
            signal.connect(self.schedule_sync)
        self.toggle.setChecked(self.settings.value("shown", "on") != "off")
        self.sync()

    def schedule_sync(self, *_):
        if not self.pending.isActive():
            self.pending.start(0)

    def visibility(self, shown):
        self.settings.setValue("shown", "on" if shown else "off")
        self.sync()

    def release_host(self, *_):
        self.bar.hide()
        self.bar.setParent(self.main)
        self.host = None

    def toolbox(self):
        return next((w for w in QtGui.QApplication.topLevelWidgets()
                     if w.objectName == "WidgetNodes"), None)

    def release_tool(self, *_):
        self.tool = None
        self.schedule_sync()

    def style_bar(self, tool):
        native = tool.styleSheet if tool else ""
        self.has_toolbox_style = bool(native)
        close = tool.findChild("QToolButton", "buttonClose") if tool else None
        if close:
            self.bar.close_button.setIcon(close.icon)
            self.bar.close_button.setIconSize(close.iconSize)
            self.bar.close_button.setStyleSheet(close.styleSheet)
        self.bar.setStyleSheet(
            "QToolButton{background:transparent;border:0;}" + native +
            "QFrame#NodeUtilitiesBar{background:palette(window);"
            "border:1px solid palette(dark);border-radius:8px;"
            "border-top-color:transparent;border-bottom-color:rgba(128,128,128,54);}")

    def place(self):
        pos = self.position
        if pos is None:
            tool = self.tool
            pos = (self.host.mapFromGlobal(tool.mapToGlobal(QtCore.QPoint(0, tool.height + 3)))
                   if tool else QtCore.QPoint(8, 42))
        self.bar.move(max(0, min(pos.x(), self.host.width - self.bar.width)),
                      max(0, min(pos.y(), self.host.height - self.bar.height)))

    def sync(self):
        ws = fl.flWorkspace.instance()
        canvas = ws.getActiveCanvas()
        host = canvas.viewPort if canvas else None
        while host and host.objectName != "GlyphWindow":
            host = host.parentWidget()
        if host != self.host:
            if self.host:
                self.host.removeEventFilter(self.bar)
                self.host.destroyed.disconnect(self.release_host)
                for action in self.actions:
                    self.host.removeAction(action)
                self.release_host()
            if host:
                self.host = host
                self.bar.setParent(host)
                host.installEventFilter(self.bar)
                for action in self.actions:
                    host.addAction(action)
                host.destroyed.connect(self.release_host)
        tool = self.toolbox() if host else None
        if tool != self.tool:
            if self.tool:
                self.tool.removeEventFilter(self.bar)
                self.tool.destroyed.disconnect(self.release_tool)
            self.tool = tool
            if tool:
                tool.installEventFilter(self.bar)
                tool.destroyed.connect(self.release_tool)
            self.style_bar(tool)
        elif tool and not self.has_toolbox_style:
            self.style_bar(tool)
        visible = bool(host and host.visible)
        for action in self.actions:
            if action.enabled != visible:
                action.setEnabled(visible)
        if visible and self.toggle.checked:
            self.place()
            if not self.bar.visible:
                self.bar.show()
                self.bar.raise_()
        else:
            self.bar.hide()

    def invoke(self, key, title):
        ws = fl.flWorkspace.instance()
        block = ws.getActiveTextBlockModel()
        info = block.getActiveGlyph() if block else None
        canvas = ws.getActiveCanvas()
        if not canvas or not info or info.isNullGlyph or not info.isEditable:
            return
        glyph = info.glyph
        layer = info.activeLayer or glyph.activeLayer
        if not layer or layer.isLocked or layer.autoLayer:
            return
        selected = canvas.selectedNodes() or ()
        layer_contours = {c.id for c in layer.getContours()}
        for item in selected:
            shape = item.shape()
            if item.node.contour.id not in layer_contours or (shape and (shape.isComponent or shape.contentLocked)):
                print(f"{TITLE}: select editable outlines on the active layer.")
                return
        nodes = [n.node for n in selected]
        try:
            apply = edit_nodes(key, nodes)
        except ValueError as error:
            print(f"{TITLE}: {error}")
            return
        contours = {n.contour.id: n.contour for n in nodes}
        apply()
        if key != "E":
            for contour in contours.values():
                contour.changed()
            fl.flItems.notifyChangesApplied(title, glyph, True)
        fl.flItems.notifySelectionChanged()
        fl.Update(glyph)

    def remove(self):
        for signal in self.signals:
            signal.disconnect(self.schedule_sync)
        self.pending.stop()
        if self.tool:
            self.tool.removeEventFilter(self.bar)
            self.tool.destroyed.disconnect(self.release_tool)
        if self.host:
            self.host.removeEventFilter(self.bar)
            self.host.destroyed.disconnect(self.release_host)
        self.bar.hide()
        self.bar.deleteLater()
        for action in [self.toggle, self.separator, *self.actions]:
            action.setShortcut(QtGui.QKeySequence())
            for widget in action.associatedWidgets():
                widget.removeAction(action)
            action.deleteLater()


def install(show=False):
    global _controller, _on_ready
    if _controller is None:
        main = fl.MainWindow()
        widgets = main.findChild("QMenu", "menuWidgets") if main else None
        contour = main.findChild("QMenu", "menuContour") if main else None
        events = fl.flItems.instance().qobject
        startup = (events.workspaceInitialized, events.signalAppActivated, events.canvasAttached)
        if not widgets or not contour:
            if _on_ready is None:
                _on_ready = lambda *_: install(show)
                for signal in startup:
                    signal.connect(_on_ready)
            return
        if _on_ready is not None:
            for signal in startup:
                signal.disconnect(_on_ready)
            _on_ready = None
        _controller = Controller(main, widgets, contour)
    if show:
        _controller.toggle.setChecked(True)
