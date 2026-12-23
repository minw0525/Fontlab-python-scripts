"""Script Shelf, a dockable single-column launcher for FontLab 9."""
from pathlib import Path
import tokenize
from xml.etree import ElementTree

from PythonQt import QtCore, QtGui
import fontlab

TITLE = "Script Shelf"
PANEL_ID = 0x534846
SETTINGS = "ScriptShelf/slots"
_shelf = None


def script_title(path):
    try:
        with tokenize.open(path) as stream:
            for _ in range(12):
                line = stream.readline().strip()
                if line.startswith("#FLM:"):
                    return line[5:].strip() or path.stem
    except (OSError, SyntaxError, UnicodeError):
        pass
    return path.stem


def dropped_scripts(event):
    urls = event.mimeData().urls()
    paths = [Path(url.toLocalFile()) for url in urls if url.isLocalFile()]
    if len(paths) == len(urls) and all(
        path.suffix.lower() in (".py", ".vfpy") and path.is_file() for path in paths
    ):
        return paths
    return []


class AddButton(QtGui.QToolButton):
    def __init__(self, shelf):
        super().__init__(shelf.panel)
        self.shelf = shelf
        self.setText("+")
        self.setStyleSheet("QToolButton{font-size:14px;}")
        self.setToolTip("Add scripts…")
        self.setAccessibleName("Add scripts")
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setAcceptDrops(True)
        self.clicked.connect(self.choose)

    def choose(self):
        dialog = QtGui.QFileDialog(self, "Add scripts")
        dialog.setFileMode(QtGui.QFileDialog.ExistingFiles)
        prefs = fontlab.flPreferences()
        data = Path(prefs.dataPath or prefs.dataPathDefault).expanduser()
        scripts = data / "Scripts"
        dialog.setDirectory((scripts if scripts.is_dir() else data).as_posix())
        dialog.setNameFilter("FontLab scripts (*.py *.vfpy)")
        if dialog.exec():
            self.shelf.add_paths(Path(name) for name in dialog.selectedFiles())

    def dragEnterEvent(self, event):
        if dropped_scripts(event):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = dropped_scripts(event)
        if paths:
            self.shelf.add_paths(paths)
            event.acceptProposedAction()


class ScriptButton(QtGui.QToolButton):
    def __init__(self, shelf, index):
        super().__init__(shelf.panel)
        self.shelf = shelf
        self.index = index
        self.press_pos = None
        self.dragging = False
        self.setAcceptDrops(True)
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
        self.setSizePolicy(QtGui.QSizePolicy.Ignored, QtGui.QSizePolicy.Fixed)
        self.setFixedHeight(24)
        self.clicked.connect(self.activate)

    def load(self):
        self.path = self.shelf.settings.value(f"{self.index}/path", "")
        self.label = self.shelf.settings.value(f"{self.index}/label", "") or Path(self.path).stem
        self.setToolTip(f"{self.label}\n{self.path}")
        self.setAccessibleName(self.label)
        self.setText(self.label)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.press_pos = event.globalPos()
            self.dragging = False
        QtGui.QToolButton.mousePressEvent(self, event)

    def mouseMoveEvent(self, event):
        if self.press_pos is not None and event.buttons() & QtCore.Qt.LeftButton:
            pos = event.globalPos()
            if not self.dragging:
                distance = (pos - self.press_pos).manhattanLength()
                if distance >= QtGui.QApplication.instance().startDragDistance:
                    self.dragging = True
                    self.setDown(False)
                    self.shelf.drag_timer.start()
            if self.dragging:
                self.shelf.preview_drop(pos)
                event.accept()
                return
        QtGui.QToolButton.mouseMoveEvent(self, event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.press_pos = None
            if self.dragging:
                boundary = self.shelf.drop_boundary(event.globalPos())
                self.end_drag()
                if boundary is not None:
                    self.shelf.move_button(self, boundary)
                event.accept()
                return
        QtGui.QToolButton.mouseReleaseEvent(self, event)

    def end_drag(self):
        if self.dragging:
            self.dragging = False
            self.shelf.drag_timer.stop()
            self.shelf.drop_line.hide()

    def hideEvent(self, event):
        self.press_pos = None
        self.end_drag()
        QtGui.QToolButton.hideEvent(self, event)

    def dragEnterEvent(self, event):
        if len(dropped_scripts(event)) == 1:
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = dropped_scripts(event)
        if len(paths) == 1:
            self.assign(paths[0])
            event.acceptProposedAction()

    def assign(self, path):
        self.shelf.store(self.index, path)
        self.shelf.refresh_buttons()

    def choose(self):
        dialog = QtGui.QFileDialog(self, "Choose a FontLab script")
        dialog.setFileMode(QtGui.QFileDialog.ExistingFile)
        dialog.setNameFilter("FontLab scripts (*.py *.vfpy)")
        if dialog.exec():
            self.assign(Path(dialog.selectedFiles()[0]))

    def activate(self):
        if not self.path:
            return
        if Path(self.path).is_file():
            # Use the same host runner and Python context as FontLab's Script menu.
            self.shelf.main.doRunScript(self.path)
        else:
            QtGui.QMessageBox.information(self, TITLE, f"Choose the new location of this script.\n{self.path}")
            self.choose()

    def contextMenuEvent(self, event):
        if not self.path:
            return
        menu = QtGui.QMenu(self)
        rename = menu.addAction("Rename Button…")
        replace = menu.addAction("Replace Script…")
        remove = menu.addAction("Remove from Shelf")
        action = menu.exec(event.globalPos())
        if action == rename:
            dialog = QtGui.QInputDialog(self)
            dialog.setWindowTitle(TITLE)
            dialog.setLabelText("Button name")
            dialog.setTextValue(self.label)
            if dialog.exec() and dialog.textValue.strip():
                self.shelf.settings.setValue(f"{self.index}/label", dialog.textValue.strip())
                self.load()
        elif action == replace:
            self.choose()
        elif action == remove:
            self.shelf.remove(self.index)


class Shelf:
    def __init__(self, main, custom_menu, previous=None):
        self.main = main
        self.settings = QtCore.QSettings()
        self.settings.beginGroup(SETTINGS)
        self.panel = previous.panel if previous else fontlab.CreatePanel(PANEL_ID, TITLE)
        self.panel.setObjectName("ScriptShelf")
        self.panel.setWindowTitle(TITLE)
        self.panel.setMinimumSize(180, 88)
        if not previous:
            self.panel.resize(250, 124)
        self.panel.setStyleSheet("QWidget{font-size:11px;}")
        if previous:
            layout = self.panel.layout()
            while layout.count():
                widget = layout.takeAt(0).widget()
                widget.hide()
                widget.deleteLater()
        else:
            layout = QtGui.QVBoxLayout(self.panel)
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll = QtGui.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtGui.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        layout.addWidget(scroll)
        body = QtGui.QWidget()
        self.rows = QtGui.QVBoxLayout(body)
        self.rows.setAlignment(QtCore.Qt.AlignTop)
        self.rows.setContentsMargins(6, 4, 6, 4)
        self.rows.setSpacing(3)
        scroll.setWidget(body)
        body.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.scroll = scroll
        self.drop_line = QtGui.QFrame(body)
        self.drop_line.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.drop_line.setStyleSheet("background:palette(highlight);")
        self.drop_line.hide()
        self.drag_timer = QtCore.QTimer(body)
        self.drag_timer.setInterval(80)
        self.drag_timer.timeout.connect(self.scroll_drag)
        self.add_button = AddButton(self)
        footer = QtGui.QWidget()
        bar = QtGui.QHBoxLayout(footer)
        bar.setContentsMargins(6, 2, 6, 4)
        self.add_button.setAutoRaise(True)
        self.add_button.setFixedSize(24, 22)
        bar.addWidget(self.add_button)
        bar.addStretch(1)
        layout.addWidget(footer)
        self.buttons = []
        self.refresh_buttons()
        self.custom_menu = custom_menu
        menu = custom_menu.parent()
        if previous:
            if getattr(previous, "window_menu", None) is not None:
                previous.window_menu.aboutToShow.disconnect(previous.sync_menu)
            menu.aboutToShow.disconnect(previous.sync_menu)
            custom_menu.aboutToShow.disconnect(previous.sync_menu)
            self.action = previous.action
            self.action.triggered.disconnect(previous.open)
            menu.removeAction(self.action)
        else:
            main.registerCustomPanel(self.panel)
            self.action = QtGui.QAction(TITLE, menu)
        if custom_menu.menuAction() not in menu.actions():
            menu.addAction(custom_menu.menuAction())
        custom_menu.menuAction().setVisible(True)
        icon = QtGui.QPixmap()
        icon.loadFromData(b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
          <path d="M4.5 3L1.5 6l3 3M11.5 3l3 3-3 3M9.25 2l-2.5 8M1.5 11.75v2h13v-2"
                fill="none" stroke="black" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>
          </svg>''')
        icon.setDevicePixelRatio(2)
        self.action.setIcon(QtGui.QIcon(icon))
        self.action.setIconVisibleInMenu(True)
        self.action.triggered.connect(self.open)
        menu.aboutToShow.connect(self.sync_menu)
        custom_menu.aboutToShow.connect(self.sync_menu)
        self.sync_menu()

    def sync_menu(self):
        # FontLab rebuilds the submenu with an unnamed entry for this panel.
        actions = self.custom_menu.actions()
        for action in actions:
            if action.data() == PANEL_ID:
                action.setVisible(False)
        if self.action not in actions:
            self.custom_menu.addAction(self.action)

    def store(self, index, path):
        self.settings.setValue(f"{index}/path", str(path))
        self.settings.setValue(f"{index}/label", script_title(path))

    def add_paths(self, paths):
        index = max((button.index for button in self.buttons), default=-1) + 1
        for path in paths:
            self.store(index, path)
            index += 1
        self.refresh_buttons()

    def remove(self, index):
        self.settings.remove(str(index))
        self.save_order([b.index for b in self.buttons if b.index != index])
        self.refresh_buttons()

    def drop_boundary(self, pos):
        view = self.scroll.viewport()
        if not view.rect.contains(view.mapFromGlobal(pos)):
            return None
        y = self.scroll.widget().mapFromGlobal(pos).y()
        return next((i for i, button in enumerate(self.buttons)
                     if y < button.geometry.center().y()), len(self.buttons))

    def preview_drop(self, pos):
        boundary = self.drop_boundary(pos)
        if boundary is None or not self.buttons:
            self.drop_line.hide()
            return
        last = boundary == len(self.buttons)
        rect = self.buttons[-1 if last else boundary].geometry
        y = rect.bottom() + 1 if last else rect.top() - 2
        self.drop_line.setGeometry(rect.left(), y, rect.width(), 2)
        self.drop_line.show()
        self.drop_line.raise_()

    def scroll_drag(self):
        pos = QtGui.QCursor.pos()
        view = self.scroll.viewport()
        point = view.mapFromGlobal(pos)
        if view.rect.contains(point):
            bar = self.scroll.verticalScrollBar()
            margin = min(16, view.height // 3)
            if point.y() < margin:
                bar.setValue(bar.value - 12)
            elif point.y() >= view.height - margin:
                bar.setValue(bar.value + 12)
        self.preview_drop(pos)

    def save_order(self, indices):
        self.settings.setValue("order", ",".join(map(str, indices)))

    def move_button(self, button, boundary):
        start = self.buttons.index(button)
        target = boundary - int(boundary > start)
        if start != target:
            self.buttons.pop(start)
            self.buttons.insert(target, button)
            self.rows.insertWidget(target, button)
            self.save_order([b.index for b in self.buttons])

    def refresh_buttons(self):
        available = {int(key) for key in self.settings.childGroups() if key.isdecimal()}
        saved = self.settings.value("order", "").split(",")
        indices = [int(key) for key in saved if key.isdecimal() and int(key) in available]
        indices.extend(sorted(available.difference(indices)))
        current = {button.index: button for button in self.buttons}
        self.buttons = []
        for row, index in enumerate(indices):
            button = current.pop(index, None)
            if button is None:
                button = ScriptButton(self, index)
                self.rows.insertWidget(row, button)
            button.load()
            self.buttons.append(button)
        for button in current.values():
            self.rows.removeWidget(button)
            button.hide()
            button.deleteLater()
        self.scroll.widget().setMinimumHeight(self.rows.minimumSize().height())

    def restore_on_startup(self):
        # FL 9.1 can restore docks before Python panels are registered.
        # An inactive tab already has a parent even though it isn't visible.
        if self.panel.parentWidget() is not None or not hasattr(self.main, "doWorkspaceActivated"):
            return
        state = QtCore.QSettings().value("window.state", "")
        if not isinstance(state, str) or not state:
            return
        try:
            layout = ElementTree.fromstring(state)
        except ElementTree.ParseError:
            return
        if layout.tag == "WindowManager" and layout.find(f".//Panel[@id='{PANEL_ID}']") is not None:
            self.main.doWorkspaceActivated(state)

    def open(self):
        self.main.showPanel(PANEL_ID, True)
        # FL 9.1 can initially allocate only 50x50 to custom panel content.
        # Size the standalone dock once, leaving existing panel groups alone.
        dock = self.panel.window()
        if type(dock).__name__ != "YDock" or dock.width >= self.panel.minimumWidth:
            return
        sections = dock.findChildren("YPanel")
        if len(sections) == 1:
            right = dock.geometry.right()
            dock.resize(246, 111)
            sections[0].resize(246, 111)
            dock.move(right - dock.width + 1, dock.y)


def install(show=False, previous=None):
    global _shelf
    if _shelf is None:
        main = fontlab.MainWindow()
        menu = main.findChild("QMenu", "menuCustomPanels") if main else None
        if menu is None:
            QtCore.QTimer.singleShot(300, lambda: install(show, previous))
            return
        _shelf = Shelf(main, menu, previous)
        if not show and previous is None:
            QtCore.QTimer.singleShot(0, _shelf.restore_on_startup)
    if show:
        _shelf.open()
