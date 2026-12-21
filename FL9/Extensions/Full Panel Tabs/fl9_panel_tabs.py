"""Keep adaptive titles on the vertical panel tabs in FontLab 9."""
import fontlab
from PythonQt import QtCore, QtGui


RULE = (
    "\n/* Full Panel Tabs Adaptive */ "
    "QTabBar { font-size: 9px; font-weight: bold; "
    "text-transform: uppercase; letter-spacing: 1px; } "
    "QTabBar::tab { padding: 16px 0; }"
)
Event = QtCore.QEvent
_watcher = None
_events = None


def vertical(bar):
    tabs = bar.parentWidget()
    return (type(tabs).__name__ == "YTabWidget"
            and type(tabs.parentWidget()).__name__ == "YPanel"
            and tabs.tabPosition in (QtGui.QTabWidget.West, QtGui.QTabWidget.East))


class PanelTabs(QtGui.QFrame):
    def __init__(self, main):
        super().__init__(main)
        self.hide()
        self.pending = QtCore.QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.timeout.connect(self.sync)
        for name in ("menuWorkspaces", "menuPanels"):
            menu = main.findChild("QMenu", name)
            if menu:
                menu.triggered.connect(self.schedule)

    def schedule(self, *_):
        # Let Qt finish attaching and positioning new docks first.
        if not self.pending.isActive():
            self.pending.start(0)

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind in (Event.Show, Event.ParentChange, Event.ChildAdded, Event.ChildRemoved):
            self.schedule()
        elif kind in (Event.Resize, Event.StyleChange, Event.LayoutRequest) and type(watched).__name__ == "YTabBar":
            if vertical(watched) != (RULE in watched.styleSheet):
                self.schedule()
        return False

    def sync(self):
        for window in QtGui.QApplication.topLevelWidgets():
            if type(window).__name__ not in ("YFrameWindow", "YDock"):
                continue
            window.installEventFilter(self)
            for dock in window.findChildren("YDock"):
                dock.installEventFilter(self)
            for bar in window.findChildren("YTabBar"):
                style = bar.styleSheet
                if vertical(bar):
                    if RULE not in style:
                        bar.setStyleSheet(style + RULE)
                elif RULE in style:
                    bar.setStyleSheet(style.replace(RULE, ""))
                tabs = bar.parentWidget()
                if tabs and type(tabs.parentWidget()).__name__ == "YPanel":
                    tabs.installEventFilter(self)
                    bar.installEventFilter(self)


def install(*_):
    global _watcher, _events
    if _events is None:
        _events = fontlab.flItems.instance().qobject
        _events.workspaceInitialized.connect(install)
    if _watcher is None:
        main = fontlab.MainWindow()
        if not main:
            return
        _watcher = PanelTabs(main)
    _watcher.schedule()
