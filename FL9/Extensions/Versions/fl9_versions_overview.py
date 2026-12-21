"""Read-only document timeline and glyph comparisons for Versions."""
from collections import Counter
from datetime import datetime
from itertools import islice
from pathlib import Path

from PythonQt import QtCore, QtGui as Q

from fl9_versions_diff import changes, details, differences
from fl9_versions_store import Versions

Qt = QtCore.Qt
BEFORE, AFTER = '#cc6256', '#128375'


def label(text='', heading=False):
    item = Q.QLabel(text)
    item.setTextFormat(Qt.PlainText)
    if heading:
        item.setStyleSheet('font-size: 14px; font-weight: 600;')
    return item


def preview(old, new):
    from fl9_versions import painter_path
    width, height = 440, 310
    image = Q.QPixmap(width * 2, height * 2)
    image.setDevicePixelRatio(2)
    image.fill(Q.QColor('#ffffff'))
    shapes = []
    left = right = top = bottom = 0
    for layer, color in ((old, BEFORE), (new, AFTER)):
        if layer is None:
            continue
        path = painter_path(layer['points'])
        box = path.boundingRect()
        advance = layer['width']
        left, right = min(left, box.left(), advance), max(right, box.right(), advance)
        bottom, top = min(bottom, box.top()), max(top, box.bottom())
        shapes.append((path, advance, color))

    scale = min((width - 68) / max(1, right - left), (height - 64) / max(1, top - bottom))
    x = (width - scale * (left + right)) / 2
    y = (height + scale * (top + bottom)) / 2
    transform = Q.QTransform(scale, 0, 0, -scale, x, y)
    painter = Q.QPainter(image)
    try:
        painter.setRenderHint(Q.QPainter.Antialiasing, True)
        painter.setPen(Q.QPen(Q.QColor('#d6dbe2')))
        painter.drawLine(QtCore.QPointF(14, y), QtCore.QPointF(width - 14, y))
        for path, advance, color in shapes:
            pen = Q.QPen(Q.QColor(color))
            pen.setWidthF(1.4)
            painter.setPen(pen)
            fill = Q.QColor(color)
            fill.setAlpha(45)
            painter.setBrush(Q.QBrush(fill))
            painter.drawPath(transform.map(path))
            for pos in (x, x + advance * scale):
                painter.drawLine(QtCore.QPointF(pos, y - 18), QtCore.QPointF(pos, y + 10))
    finally:
        painter.end()
    return image


class Overview:
    def __init__(self, main):
        self.window = w = Q.QDialog(main)
        self.target = ()
        w.resize(1010, 650)
        w.setMinimumSize(900, 565)
        w.setStyleSheet("""
            QLabel, QLineEdit, QListWidget, QPlainTextEdit { font-size: 12px; }
            QListWidget, QPlainTextEdit, QLineEdit { background: palette(base);
                border: 1px solid rgba(110,120,135,60); border-radius: 6px; padding: 4px; }
            QListWidget::item { padding: 7px 6px; border-radius: 4px; }
            QListWidget::item:selected { background: rgba(89,133,190,48); color: palette(text); }
            QLineEdit { padding: 6px; }
        """)
        box = Q.QVBoxLayout(w)
        box.setContentsMargins(16, 12, 16, 16)
        header = Q.QHBoxLayout()
        self.status = label('', True)
        self.status.setMinimumWidth(1)
        header.addWidget(self.status, 1)
        self.refresh = Q.QPushButton('새로고침')
        self.refresh.setAutoDefault(False)
        header.addWidget(self.refresh)
        box.addLayout(header)
        columns = Q.QHBoxLayout()
        columns.setSpacing(12)
        box.addLayout(columns, 1)
        timeline_layout, files, view = Q.QVBoxLayout(), Q.QVBoxLayout(), Q.QVBoxLayout()
        for layout, ratio in ((timeline_layout, 25), (files, 25), (view, 50)):
            columns.addLayout(layout, ratio)
        self.timeline = Q.QListWidget()
        self.list = Q.QListWidget()
        for widget in (self.timeline, self.list):
            widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        timeline_layout.addWidget(label('버전', True))
        timeline_layout.addWidget(self.timeline)
        self.count = label('변경', True)
        files.addWidget(self.count)
        self.search = Q.QLineEdit()
        self.search.setPlaceholderText('글립 이름 검색')
        files.addWidget(self.search)
        files.addWidget(self.list)
        controls = Q.QHBoxLayout()
        self.title = label('', True)
        self.title.setMinimumWidth(1)
        controls.addWidget(self.title, 1)
        self.layers = Q.QComboBox()
        controls.addWidget(self.layers)
        view.addLayout(controls)
        self.picture = label()
        self.picture.setAlignment(Qt.AlignCenter)
        self.picture.setMinimumSize(440, 310)
        self.picture.setStyleSheet('background: white; color: #687386; border-radius: 6px;')
        view.addWidget(self.picture)
        legend = Q.QHBoxLayout()
        self.metrics = []
        for color in BEFORE, AFTER:
            item = label()
            item.setStyleSheet(f'color: {color}; font-weight: 600;')
            self.metrics.append(item)
            legend.addWidget(item)
        view.addLayout(legend)
        self.text = Q.QPlainTextEdit()
        self.text.setReadOnly(True)
        view.addWidget(self.text, 1)
        self.timeline.currentRowChanged.connect(self.compare)
        self.list.currentRowChanged.connect(self.select)
        self.layers.currentIndexChanged.connect(self.draw)
        self.search.textChanged.connect(self.filter)
        self.refresh.clicked.connect(self.reload)
        self.rows = []

    def show(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.reload()

    def reload(self, *_):
        from fl9_versions import current
        self.timeline.clear()
        self.clear()
        self.search.clear()
        try:
            self.target = current() or ()
            if not self.target:
                raise ValueError('먼저 VFC 문서를 열어 주세요.')
            path = self.target[1]
            self.window.setWindowTitle('Versions   ·   ' + Path(path).name)
            self.store = Versions(path)
            self.commits = self.store.timeline()
            self.timeline.addItem('현재 작업')
            for rev, stamp, title in self.commits:
                date = datetime.fromtimestamp(int(stamp)).strftime('%Y.%m.%d  %H:%M')
                self.timeline.addItem(f'{title}\n{date}   {rev[:7]}')
                self.timeline.item(self.timeline.count - 1).setToolTip(title)
            self.timeline.setCurrentRow(0)
        except Exception as error:
            self.status.setText(str(error))

    def clear(self):
        self.rows = []
        self.list.clear()
        self.count.setText('변경')
        self.select(-1)

    def compare(self, index):
        from fl9_versions import capture, current
        if index < 0:
            return
        self.clear()
        self.status.setText('비교 중…')
        self.status.repaint()
        try:
            base = self.commits[index][0] if index < len(self.commits) else None
            if index:
                rev = self.commits[index-1][0]
                self.rows = changes(self.store, base, revision=rev)
                end = rev[:7]
            else:
                if (current() or ())[:2] != self.target[:2]:
                    raise ValueError('활성 문서가 바뀌었습니다. 새로고침하세요.')
                self.rows = changes(self.store, base, working=capture(self.target))
                end = '현재 작업  ' + datetime.now().strftime('%H:%M:%S')
            start = base[:7] if base else '빈 문서'
            counts = Counter(row.state for row in self.rows)
            summary = '    '.join(f'{k} {counts[k]}' for k in ('추가', '수정', '윤곽만', '삭제') if counts[k])
            if counts['폰트 정보']:
                summary += '    폰트 정보'
            self.status.setText(f'{start}   →   {end}       {summary or "변경 없음"}')
            self.filter()
        except Exception as error:
            self.status.setText('비교 오류 · ' + str(error))

    def filter(self, *_):
        self.list.clear()
        query = self.search.text.strip().casefold()
        self.visible = [r for r in self.rows if query in (r.name or '폰트 정보').casefold()]
        self.count.setText(f'변경   {len(self.visible)}')
        if not self.visible:
            self.picture.setText('검색 결과 없음' if query else '')
            return
        self.list.addItems([f'{r.name}   ·   {r.state}' if r.name else r.state for r in self.visible])
        self.list.setCurrentRow(0)

    def select(self, index):
        self.layers.clear()
        self.layers.hide()
        self.title.clear()
        self.picture.clear()
        self.picture.show()
        for item in self.metrics:
            item.clear()
            item.hide()
        self.text.clear()
        if index < 0:
            return
        try:
            row = self.visible[index]
            self.title.setText(row.name or '폰트 정보')
            self.parts = details(self.store, row)
            self.layers.setVisible(len(self.parts) > 1 or row.name is not None)
            self.layers.addItems([part[0] for part in self.parts])
            self.layers.setCurrentIndex(next((i for i, part in enumerate(self.parts)
                                              if part[0] == self.target[3]), 0))
        except Exception as error:
            self.text.setPlainText(str(error))

    def draw(self, index):
        if index < 0:
            return
        try:
            _, old, new, before, after = self.parts[index]
            self.picture.setVisible(bool(before or after))
            if before or after:
                self.picture.setPixmap(preview(before, after))
            for label, title, outline in zip(self.metrics, ('이전', '이후'), (before, after)):
                label.setVisible(bool(outline))
                if outline:
                    label.setText(f"●  {title}    폭 {outline['width']:g}")
            lines = list(islice(differences(old, new), 301))
            if len(lines) > 300:
                lines[-1] = '… 300개까지 표시'
            if not lines and before != after:
                sources = []
                for element in new.get('elements', []):
                    if isinstance(element, dict):
                        data = element.get('elementData', element)
                        component = data.get('component') if isinstance(data, dict) else None
                        if isinstance(component, dict) and component.get('glyphName'):
                            sources.append(component['glyphName'])
                if sources:
                    lines.append('참조    ' + ', '.join(sources))
            self.text.setPlainText('\n'.join(lines))
        except Exception as error:
            self.text.setPlainText('미리보기 오류 · ' + str(error))
