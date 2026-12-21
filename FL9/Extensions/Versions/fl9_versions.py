"""Versions for FontLab 9.1. Native document edits stay in FontLab."""
from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
import tempfile
from xml.etree import ElementTree

import fontlab as fl
import fontpr
from PythonQt import QtCore, QtGui
from fl9_versions_store import Versions, snapshot
from fl9_versions_backup import prepare, restore
from fl9_versions_overview import Overview

PANEL_ID = 0x464849
TITLE = 'Versions'
_window = None
Qt = QtCore.Qt


def renderer(font, doc):
    """Keep native smart paths. Refresh ordinary references from their sources."""
    definitions = {g['name']: g for g in doc['font']['glyphs']}
    visiting = set()

    @lru_cache(maxsize=512)
    def layer_path(name, master):
        if (name, master) in visiting:
            raise ValueError('컴포넌트 순환 참조 · ' + name)
        visiting.add((name, master))
        layer = fl.flGlyph(font[name]).getLayerByName(master)
        raw = next((l for l in definitions[name].get('layers', []) if l.get('name') == master), {})
        shapes, elements = layer.shapes, raw.get('elements', [])
        path = QtGui.QPainterPath()
        for i, shape in enumerate(shapes):
            item = elements[i] if len(elements) == len(shapes) else {}
            element = item.get('elementData', item) if isinstance(item, dict) else None
            component = element.get('component') if isinstance(element, dict) else None
            base = component.get('glyphName') if isinstance(component, dict) else None
            # A nested component's cached paths can lag behind its edited source.
            if (shape.isComponent and base in definitions and len(component) == 1
                    and shape.shapeData.componentGlyph == base
                    and shape.shapeData.componentLayer == master
                    and any(l.get('name') == master for l in definitions[base].get('layers', []))):
                path.addPath(shape.transform.map(layer_path(base, master)))
            else:
                shape.ensurePaths()
                path.addPath(shape.transform.map(shape.closedPath))
                path.addPath(shape.transform.map(shape.openedPath))
        visiting.remove((name, master))
        return path

    def render(name):
        glyph = fl.flGlyph(font[name])
        if glyph.name != name:
            raise ValueError('글립 이름 불일치 · ' + name)
        layers = {}
        for layer in glyph.layers:
            if not layer.isMasterLayer:
                continue
            if layer.name in layers:
                raise ValueError('마스터 이름 중복 · ' + layer.name)
            path = layer_path(name, layer.name)
            points = []
            for index in range(path.elementCount()):
                e = path.elementAt(index)
                points.append((int(e.type), e.x or 0., e.y or 0.))
            layers[layer.name] = dict(width=layer.advanceWidth, points=points)
        return layers
    return render


def painter_path(points):
    path = QtGui.QPainterPath()
    for i, (kind, x, y) in enumerate(points):
        if kind == 0:
            path.moveTo(x, y)
        elif kind == 1:
            path.lineTo(x, y)
        elif kind == 2:
            path.cubicTo(x, y, *points[i+1][1:], *points[i+2][1:])
    return path


def current():
    ws = fl.flWorkspace.instance()
    pkg = ws.currentPackage
    if not pkg or not pkg.path or not pkg.path.lower().endswith('.vfc'):
        return None
    block = ws.getActiveTextBlockModel() if ws.getActiveCanvas() else None
    info = block.getActiveGlyph() if block else None
    if info and not info.isNullGlyph and info.activeLayer and info.glyph.package.fgId == pkg.fgId:
        return pkg.fgId, pkg.path, info.glyph.name, info.activeLayer.name
    glyph = fl.CurrentGlyph()
    if glyph is not None:
        g = fl.flGlyph(glyph)
        return pkg.fgId, pkg.path, g.name, g.activeLayer.name
    return pkg.fgId, pkg.path, '', ''


def capture(target):
    font_id = target[0]
    font = fl.CurrentFont()
    if font.id != font_id:
        raise ValueError('활성 폰트가 변경됐습니다.')
    # An explicit fresh path keeps the VFC and its dirty state untouched.
    with tempfile.TemporaryDirectory(prefix='fl9-versions-') as folder:
        copy = Path(folder) / 'snapshot.vfj'
        result = fontpr.save_font(font_id=font_id, path=str(copy))
        if result['status'] != 'ok':
            raise RuntimeError('VFJ 사본을 저장하지 못했습니다.')
        doc = json.loads(copy.read_bytes())
    return snapshot(doc, renderer(font, doc))


def record(target, message):
    return Versions(target[1]).commit(message, capture(target))


class Panel:
    def __init__(self, main, menu, previous=None):
        self.main, self.menu = main, menu
        self.target = self.path = self.token = None
        self.rows = []
        self.window = w = previous.window if previous else fl.CreatePanel(PANEL_ID, TITLE)
        w.setObjectName('Versions')
        w.setWindowTitle(TITLE)
        w.setMinimumSize(185, 240)
        if previous:
            previous.stop()
            previous.timer.deleteLater()
            box = w.layout()
            while box.count():
                child = box.takeAt(0).widget()
                child.hide()
                child.deleteLater()
        else:
            w.resize(250, 375)
            box = QtGui.QVBoxLayout(w)
        w.setStyleSheet("""
            QWidget { font-size: 11px; }
            QLabel#title { font-size: 14px; font-weight: 600; }
            QListWidget, QLineEdit { background: palette(base); border: 1px solid
               rgba(128,128,128,60); border-radius: 6px; padding: 3px; }
            QListWidget::item { padding: 5px; border-radius: 4px; }
            QListWidget::item:selected { background: rgba(92,127,180,40); color: palette(text); }
            QLineEdit { padding: 6px; }
            QPushButton#commit { background: #315ec8; color: white; border-radius: 6px;
               padding: 5px 8px; font-weight: 600; }
            QPushButton#commit:disabled { background: rgba(128,128,128,80); }
            QPushButton#commit:pressed { background: #244796; }
        """)
        box.setContentsMargins(7, 6, 7, 6)
        box.setSpacing(4)
        self.overview = None
        header = QtGui.QWidget()
        line = QtGui.QHBoxLayout(header)
        line.setContentsMargins(0, 0, 0, 0)
        self.source = QtGui.QLabel()
        line.addWidget(self.source, 1)
        self.browse = QtGui.QPushButton('전체 개괄…')
        self.browse.clicked.connect(self.open_overview)
        line.addWidget(self.browse)
        self.title = QtGui.QLabel()
        self.title.setObjectName('title')
        self.versions = QtGui.QListWidget()
        self.versions.setMinimumHeight(40)
        self.versions.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.backup = QtGui.QPushButton('백업 레이어로 가져오기')
        self.backup.setToolTip('활성 마스터를 유지하고 이전 버전을 새 레이어로 추가합니다.')
        self.backup.clicked.connect(self.add_backup)
        self.selected = None
        self.compare = QtGui.QCheckBox('이전 윤곽 겹치기')
        self.compare.setToolTip('이전 윤곽과 좌우 사이드베어링 기준선을 표시합니다.')
        self.compare.setChecked(True)
        self.note = QtGui.QLabel()
        self.note.setWordWrap(True)
        self.message = QtGui.QLineEdit()
        self.message.setPlaceholderText('버전 설명')
        self.button = QtGui.QPushButton('현재 폰트 전체 커밋')
        self.button.setObjectName('commit')
        for label in (self.source, self.title, self.note):
            label.setTextFormat(Qt.PlainText)
            label.setMinimumWidth(1)
        for item in (header, self.title, self.versions, self.compare,
                     self.note, self.backup, self.message, self.button):
            box.addWidget(item)
        self.versions.currentRowChanged.connect(self.select)
        self.compare.toggled.connect(self.toggle)
        self.button.clicked.connect(self.commit)
        self.timer = QtCore.QTimer(w)
        self.timer.timeout.connect(self.sync)
        parent = menu.parent()
        if previous:
            parent.aboutToShow.disconnect(previous.sync_menu)
            menu.aboutToShow.disconnect(previous.sync_menu)
            self.action = previous.action
            self.action.triggered.disconnect(previous.start)
        else:
            main.registerCustomPanel(w)
            self.action = QtGui.QAction(TITLE, parent)
        if menu.menuAction() not in parent.actions():
            parent.addAction(menu.menuAction())
        menu.menuAction().setVisible(True)
        self.action.setText(TITLE)
        icon = QtGui.QPixmap()
        icon.loadFromData(b'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 16 16">
          <g fill="none" stroke="black" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">
            <path d="M2 10.5V2h8.5"/>
            <rect x="5" y="5" width="9" height="9" rx="1.25"/>
            <path d="M7.5 9.5l1.5 1.6 2.75-3.2"/>
          </g></svg>''')
        icon.setDevicePixelRatio(2)
        self.action.setIcon(QtGui.QIcon(icon))
        self.action.setIconVisibleInMenu(True)
        w.setWindowIcon(self.action.icon)
        self.action.triggered.connect(self.start)
        parent.aboutToShow.connect(self.sync_menu)
        menu.aboutToShow.connect(self.sync_menu)
        self.sync_menu()
        self.refresh()
        self.rename_tab()
        self.timer.start(350)

    def rename_tab(self):
        # A saved workspace keeps its old tab caption even after setWindowTitle.
        stack = self.window.parentWidget()
        tabs = stack.parentWidget() if stack else None
        if tabs and hasattr(tabs, 'tabText'):
            index = tabs.indexOf(self.window)
            if index >= 0 and tabs.tabText(index) != TITLE:
                tabs.setTabText(index, TITLE)

    def sync_menu(self):
        for action in self.menu.actions():
            if action.data() == PANEL_ID:
                action.setVisible(False)
        if self.action not in self.menu.actions():
            self.menu.addAction(self.action)

    def restore_layout(self):
        # Script Shelf uses the same startup-only fallback for late registrations.
        self.rename_tab()
        if self.window.parentWidget() is not None or not hasattr(self.main, 'doWorkspaceActivated'):
            return
        state = QtCore.QSettings().value('window.state', '')
        if not isinstance(state, str) or not state:
            return
        try:
            layout = ElementTree.fromstring(state)
        except ElementTree.ParseError:
            return
        if layout.tag == 'WindowManager' and layout.find(f".//Panel[@id='{PANEL_ID}']") is not None:
            self.main.doWorkspaceActivated(state)
            self.rename_tab()

    def start(self, *_):
        self.main.showPanel(PANEL_ID, True)
        self.rename_tab()
        dock = self.window.window()
        if type(dock).__name__ == 'YDock' and dock.width < self.window.minimumWidth:
            sections = dock.findChildren('YPanel')
            if len(sections) == 1:
                right = dock.geometry.right()
                dock.resize(265, 390)
                sections[0].resize(265, 390)
                dock.move(max(0, right - dock.width + 1), dock.y)
        self.sync()

    def stop(self, *_):
        self.timer.stop()
        if self.overview:
            self.overview.window.close()
            self.overview.window.deleteLater()
        self.detach()
        self.target = self.path = None
        self.message.clear()

    def detach(self):
        if self.token:
            canvas_id, token = self.token
            self.token = None
            for c in fl.flWorkspace.instance().canvases() or ():
                if c.id == canvas_id:
                    c.removePythonPainter(token)
                    c.update()
                    break

    def sync(self, force=False):
        try:
            reviewing = self.overview and self.overview.window.visible
            if not self.window.visible and not reviewing:
                self.detach()
                return
            target = current()
            if reviewing and (target or ())[:2] != self.overview.target[:2]:
                self.overview.window.close()
            if not self.window.visible:
                self.detach()
                return
            if force or target != self.target:
                if (self.target or ())[:2] != (target or ())[:2]:
                    self.message.clear()
                self.target = target
                self.refresh()
            self.attach()
        except Exception as e:
            self.detach()
            self.note.setText(str(e))

    def refresh(self):
        self.path = None
        self.detach()
        self.rows = []
        self.selected = None
        self.backup.setEnabled(False)
        self.backup.setText('백업 레이어로 가져오기')
        self.versions.clear()
        self.button.setEnabled(bool(self.target))
        self.browse.setEnabled(bool(self.target))
        self.compare.setEnabled(False)
        self.source.setText('')
        self.source.setToolTip('')
        self.title.setText(TITLE)
        if not self.target:
            self.note.setText('먼저 VFC 문서를 열어 주세요.')
            return
        _, filename, name, master = self.target
        self.source.setText(Path(filename).name)
        self.source.setToolTip(filename)
        self.title.setText((name + '   ·   ' + master) if name else '글립을 선택하세요')
        self.rows = Versions(filename).glyph_versions(name) if name else []
        for revision, stamp, title in self.rows:
            date = datetime.fromtimestamp(int(stamp)).strftime('%Y.%m.%d  %H:%M')
            self.versions.addItem(f'{title}\n{date}    {revision[:7]}')
        self.note.setText('' if self.rows or not name else '이력 없음')

    def open_overview(self, *_):
        try:
            if not self.overview:
                self.overview = Overview(self.main)
            self.overview.show()
        except Exception as error:
            self.note.setText('전체 개괄 오류 · ' + str(error))

    def commit(self, *_):
        message = self.message.text.strip()
        if not message:
            self.message.setFocus()
            self.note.setText('버전 설명을 입력하세요.')
            return
        try:
            if not self.target or current() != self.target:
                self.sync(True)
                self.note.setText('문서나 글립이 바뀌었습니다. 다시 확인하세요.')
                return
            self.button.setEnabled(False)
            self.note.setText('현재 폰트를 기록하는 중…')
            self.note.repaint()
            revision = record(self.target, message)
            if revision:
                self.message.clear()
                self.refresh()
                if self.overview and self.overview.window.visible:
                    self.overview.reload()
                self.note.setText('커밋 완료 · ' + revision[:7] + '  /  VFC 저장은 별도입니다.')
            else:
                self.note.setText('마지막 커밋과 같습니다.')
        except Exception as e:
            self.note.setText('커밋 오류 · ' + str(e))
        finally:
            self.button.setEnabled(bool(self.target))

    def select(self, row):
        self.path = None
        self.detach()
        self.compare.setEnabled(False)
        self.selected = None
        self.backup.setEnabled(False)
        self.backup.setText('백업 레이어로 가져오기')
        if row < 0 or not self.target:
            return
        try:
            _, filename, name, master = self.target
            rev = self.rows[row][0]
            data = Versions(filename).glyph(rev, name)
            layer = data['outlines'].get(master)
            if not layer:
                self.note.setText('이 버전에 같은 이름의 마스터 윤곽이 없습니다.')
                return
            self.path = painter_path(layer['points'])
            self.width = layer['width']
            self.compare.setEnabled(True)
            hint = '   ·   빈 윤곽' if self.path.isEmpty() else ''
            if not fl.flWorkspace.instance().getActiveCanvas():
                hint = '\n글립 편집 창을 열어 주세요.'
            self.note.setText(f"{rev[:7]}   ·   이전 폭 {layer['width']:g}" + hint)
            self.attach()
            try:
                raw, sources = prepare(data, name, master)
            except ValueError as e:
                self.note.setText('비교만 가능 · ' + str(e))
                return
            self.selected = (self.target, rev, raw, sources)
            if sources:
                self.note.setText(f"이전 폭 {self.width:g}  ·  현재 원본에 연결")
            self.backup.setEnabled(True)
        except Exception as e:
            self.note.setText('비교 오류 · ' + str(e))

    def add_backup(self, *_):
        if not self.selected:
            return
        target, revision, raw, sources = self.selected
        try:
            if current() != target:
                self.sync(True)
                self.note.setText('선택이 바뀌었습니다. 버전을 다시 선택하세요.')
                return
            self.backup.setEnabled(False)
            title = restore(target, revision, raw, sources, TITLE)
            self.note.setText(title + (' · 참조 유지' if sources else ' · 추가됨'))
        except Exception as e:
            self.note.setText('복원 오류 · ' + str(e))
        finally:
            self.backup.setEnabled(bool(self.selected))

    def toggle(self, *_):
        self.attach()

    def attach(self):
        canvas = fl.flWorkspace.instance().getActiveCanvas()
        if self.token and (not canvas or self.token[0] != canvas.id or not self.compare.checked):
            self.detach()
        if self.path is not None and self.compare.checked and canvas and not self.token:
            self.token = (canvas.id, canvas.appendPythonPainter(self.paint, fl.flCanvas.UnderOwner))
            canvas.update()

    def paint(self, painter, canvas):
        if self.path is None or not self.target or not self.token or self.token[0] != canvas.id:
            return
        ws = fl.flWorkspace.instance()
        active = ws.getActiveCanvas()
        if not active or active.id != canvas.id:
            return
        block = ws.getActiveTextBlockModel()
        info = block.getActiveGlyph() if block else None
        if not info or info.isNullGlyph or not info.activeLayer:
            return
        fid, _, name, master = self.target
        if (info.glyph.package.fgId, info.glyph.name, info.activeLayer.name) != (fid, name, master):
            return
        # Map three basis points, keeping curves intact under pan and zoom.
        def point(x, y):
            p = info.transform.map(QtCore.QPointF(x, y))
            return canvas.mapToViewportF(block.transform.map(p))
        o = point(0, 0)
        x, y = point(1, 0), point(0, 1)
        tr = QtGui.QTransform(x.x()-o.x(), x.y()-o.y(), y.x()-o.x(), y.y()-o.y(), o.x(), o.y())
        painter.save()
        try:
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            pen = QtGui.QPen(QtGui.QColor(181, 77, 115, 122))
            pen.setWidthF(1.05)
            painter.setPen(pen)
            painter.setBrush(QtGui.QBrush())
            painter.drawPath(tr.map(self.path))
            # Keep the old sidebearing marks short at every zoom, even for spaces.
            pen.setColor(QtGui.QColor(181, 77, 115, 175))
            pen.setWidthF(1.25)
            painter.setPen(pen)
            for pos, direction in ((0, 1), (self.width, -1)):
                origin = point(pos, 0)
                left, base = origin.x(), origin.y()
                top = QtCore.QPointF(left, base - 22)
                painter.drawLine(top, QtCore.QPointF(left, base + 5))
                painter.drawLine(top, QtCore.QPointF(left + 5 * direction, base - 22))
        finally:
            painter.restore()


def install(show=False, previous=None):
    global _window
    if _window is None:
        main = fl.MainWindow()
        menu = main.findChild('QMenu', 'menuCustomPanels') if main else None
        if menu is None:
            QtCore.QTimer.singleShot(300, lambda: install(show, previous))
            return
        _window = Panel(main, menu, previous)
        if not show and previous is None:
            QtCore.QTimer.singleShot(0, _window.restore_layout)
    if show:
        _window.start()


def show():
    install(show=True)
