"""Draw a glyph's own color flag at each occurrence in a FontLab 9 canvas."""

from PythonQt import QtCore, QtGui
import fontlab

_pending = None
_signals = ()
_tokens = {}
_action = None
_setting = "GlyphFlagDots/visible"


def flag_color(mark):
    if mark <= 360:
        return QtGui.QColor.fromHsv(mark - 1, 205, 225)
    gray = min(255, 112 + max(0, mark - 1000) // 2)
    return QtGui.QColor(gray, gray, gray)


def draw_flags(painter, canvas):
    viewport = canvas.viewPortRect().adjusted(-10, -10, 10, 10)
    painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
    painter.setCompositionMode(QtGui.QPainter.CompositionMode_Multiply)
    painter.setOpacity(0.5)
    painter.setPen(QtCore.Qt.NoPen)
    for block in canvas.textBlocks() or ():
        placement = block.transform
        for info in block.getAllGlyphs() or ():
            if info.isNullGlyph:
                continue
            corner = placement.map(info.metricsRectOnCanvas.topLeft())
            point = canvas.mapToViewportF(corner)
            if not viewport.contains(point.toPoint()):
                continue
            mark = info.glyph.glyphMark
            if mark > 0:
                painter.setBrush(flag_color(mark))
                painter.drawEllipse(QtCore.QRectF(point.x() + 2, point.y() + 2, 10, 10))


def set_visible(visible):
    QtCore.QSettings().setValue(_setting, "on" if visible else "off")
    attach_canvases()


def install_view_action():
    global _action
    for window in QtGui.QApplication.topLevelWidgets():
        if window.objectName != "MainWindow":
            continue
        for item in window.menuBar().actions():
            menu = item.menu()
            if menu and menu.objectName == "menuView":
                _action = menu.addAction("Show Glyph Flag Dots")
                _action.setCheckable(True)
                _action.setChecked(QtCore.QSettings().value(_setting, "on") != "off")
                _action.toggled.connect(set_visible)
                return


def attach_canvases():
    if _action is None:
        install_view_action()
    if _action is None or (not _action.checked and not _tokens):
        return
    workspace = fontlab.flWorkspace.instance()
    if workspace is None:
        return
    live = set()
    for canvas in workspace.canvases() or ():
        live.add(canvas.id)
        if _action.checked and canvas.id not in _tokens:
            _tokens[canvas.id] = canvas.appendPythonPainter(draw_flags, fontlab.flCanvas.UnderOwner)
        elif not _action.checked and canvas.id in _tokens:
            canvas.removePythonPainter(_tokens.pop(canvas.id))
    for closed in _tokens.keys() - live:
        del _tokens[closed]


def schedule_attach(*_):
    # Let FontLab finish adding or removing canvases before reading the list.
    if not _pending.isActive():
        _pending.start(0)


def remove():
    global _pending
    for signal in _signals:
        signal.disconnect(schedule_attach)
    _pending.stop()
    _pending = None


def install():
    global _pending, _signals
    if _pending is None:
        _pending = QtCore.QTimer()
        _pending.setSingleShot(True)
        _pending.timeout.connect(attach_canvases)
        events = fontlab.flItems.instance().qobject
        _signals = (events.canvasAttached, events.canvasRemoved, events.workspaceInitialized)
        for signal in _signals:
            signal.connect(schedule_attach)
    attach_canvases()
