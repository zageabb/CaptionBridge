from pathlib import Path
import threading
from PySide6.QtCore import Qt, QUrl, Signal, QObject
from PySide6.QtGui import QPainter, QColor, QFont, QFontDatabase
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QVideoSink
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QFileDialog, QLabel, QSlider, QPlainTextEdit, QSpinBox, QComboBox,
    QCheckBox, QTableWidget, QTableWidgetItem, QMessageBox, QLineEdit, QProgressDialog)
from .project import Project, Overlay, POSITIONS, probe
from .engine import render

class Preview(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.image = None
        self.setMinimumSize(320, 180)

    def frame(self, frame):
        self.image = frame.toImage()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("black"))
        if self.image is None or self.image.isNull():
            return
        image = self.image.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        left, top = (self.width()-image.width())//2, (self.height()-image.height())//2
        p.drawImage(left, top, image)
        project = self.owner.project
        if not project:
            return
        scale = image.width()/project.width
        for overlay in project.overlays:
            if not overlay.start_ms <= self.owner.player.position() < overlay.end_ms:
                continue
            fontid = self.owner.font_ids.get(overlay.font)
            if fontid is None:
                fontid = QFontDatabase.addApplicationFont(overlay.font)
                self.owner.font_ids[overlay.font] = fontid
            families = QFontDatabase.applicationFontFamilies(fontid)
            font = QFont(families[0] if families else "Arial")
            font.setPixelSize(max(1, round(overlay.size*scale)))
            p.setFont(font)
            metrics = p.fontMetrics()
            lines = overlay.text.splitlines()
            width = max(metrics.horizontalAdvance(line) for line in lines)
            height = metrics.height()*len(lines)
            margin = round(20*scale)
            pos = overlay.position.lower()
            x = margin if pos.endswith("left") else image.width()-width-margin if pos.endswith("right") else (image.width()-width)//2
            y = margin if pos.startswith("top") else image.height()-height-margin if pos.startswith("bottom") else (image.height()-height)//2
            x += left
            y += top
            if overlay.background:
                pad = round(10*scale)
                p.fillRect(x-pad,y-pad,width+2*pad,height+2*pad,QColor(0,0,0,128))
            p.setPen(QColor(overlay.colour))
            for i,line in enumerate(lines):
                p.drawText(x,y+metrics.ascent()+i*metrics.height(),line)

class RenderSignals(QObject):
    progress = Signal(int)
    finished = Signal(str, bool)

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CaptionBridge")
        self.resize(1200, 800)
        self.project = None
        self.font_ids = {}
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoOutput(self.sink)
        self.signals = RenderSignals()
        self.signals.progress.connect(self.render_progress)
        self.signals.finished.connect(self.render_done)
        self.worker = None
        self.cancel = threading.Event()
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        for label, fn in [("Open video", self.open_video), ("Load project", self.load), ("Save project", self.save), ("Render video", self.start_render)]:
            self.button(bar,label,fn)
        split = QSplitter()
        layout.addWidget(split, 3)
        left = QWidget()
        lv = QVBoxLayout(left)
        self.preview = Preview(self)
        lv.addWidget(self.preview, 1)
        self.sink.videoFrameChanged.connect(self.preview.frame)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        lv.addWidget(self.seek)
        self.seek.sliderMoved.connect(self.player.setPosition)
        controls = QHBoxLayout()
        lv.addLayout(controls)
        for label, fn in [("-5s",lambda:self.jump(-5000)), ("Previous frame*",lambda:self.step(-1)), ("Play/Pause",self.play), ("Next frame*",lambda:self.step(1)), ("+5s",lambda:self.jump(5000))]:
            self.button(controls,label,fn)
        self.clock = QLabel("0.000 s")
        controls.addWidget(self.clock)
        split.addWidget(left)
        right = QWidget()
        rv = QVBoxLayout(right)
        split.addWidget(right)
        split.setSizes([800,400])
        self.text = QPlainTextEdit()
        rv.addWidget(QLabel("Overlay text"))
        rv.addWidget(self.text)
        self.start = QSpinBox()
        self.end = QSpinBox()
        for label, field in [("Start (ms)",self.start),("End (ms)",self.end)]:
            field.setRange(0, 2147483647)
            row = QHBoxLayout()
            rv.addLayout(row)
            row.addWidget(QLabel(label))
            row.addWidget(field)
            self.button(row,"Mark",self.mark_start if field is self.start else lambda: self.end.setValue(self.player.position()))
        self.start.valueChanged.connect(self.default_end)
        self.font = QLineEdit()
        rv.addWidget(self.font)
        self.button(rv,"Choose font file (.ttf/.otf)",self.choose_font)
        self.size = QSpinBox()
        self.size.setRange(8,300)
        self.size.setValue(48)
        rv.addWidget(QLabel("Font size (pixels)"))
        rv.addWidget(self.size)
        self.colour = QLineEdit("#FFFFFF")
        rv.addWidget(QLabel("Text colour (hex)"))
        rv.addWidget(self.colour)
        self.position = QComboBox()
        self.position.addItems(list(POSITIONS))
        self.position.setCurrentText("Bottom centre")
        rv.addWidget(self.position)
        self.background = QCheckBox("Black translucent background")
        self.background.setChecked(True)
        rv.addWidget(self.background)
        self.button(rv,"Add overlay",lambda:self.edit(False))
        self.button(rv,"Update selected",lambda:self.edit(True))
        self.button(rv,"Delete selected",self.delete)
        self.table = QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["Start (ms)","End (ms)","Text","Position"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellClicked.connect(self.select)
        layout.addWidget(self.table,1)
        self.player.positionChanged.connect(self.position_changed)
        self.player.durationChanged.connect(self.seek.setMaximum)
        self.player.errorOccurred.connect(lambda _,message:self.statusBar().showMessage(message))
        self.statusBar().showMessage("*Frame jumps are approximate on variable-frame-rate video")

    def button(self, layout, label, fn):
        b = QPushButton(label)
        b.clicked.connect(lambda checked=False: fn())
        layout.addWidget(b)

    def fail(self, error):
        QMessageBox.warning(self,"CaptionBridge",str(error))

    def open_video(self):
        path,_ = QFileDialog.getOpenFileName(self,"Open video")
        if path:
            try:
                self.set_project(probe(path))
            except Exception as e:
                self.fail(e)

    def set_project(self, project):
        self.player.stop()
        self.project = project
        self.player.setSource(QUrl.fromLocalFile(project.source))
        self.start.setValue(0)
        self.end.setValue(min(5000,project.duration_ms))
        self.refresh()

    def default_end(self, start):
        limit = min(self.project.duration_ms, self.end.maximum()) if self.project else self.end.maximum()
        self.end.setValue(min(start + 5000, limit))

    def mark_start(self):
        if self.project:
            start = min(self.player.position(), self.project.duration_ms)
            self.start.setValue(start)
            self.default_end(start)

    def load(self):
        path,_ = QFileDialog.getOpenFileName(self,"Load project",filter="JSON (*.json)")
        if path:
            try:
                self.set_project(Project.load(path))
            except Exception as e:
                self.fail(e)

    def save(self):
        if self.project:
            path,_ = QFileDialog.getSaveFileName(self,"Save project","project.captionbridge.json","JSON (*.json)")
            if path:
                try:
                    self.project.save(path)
                except Exception as e:
                    self.fail(e)

    def choose_font(self):
        path,_ = QFileDialog.getOpenFileName(self,"Choose font",filter="Fonts (*.ttf *.otf)")
        if path:
            self.font.setText(path)

    def play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def jump(self, amount):
        self.player.pause()
        self.player.setPosition(max(0,min(self.player.duration(),self.player.position()+amount)))

    def step(self, direction):
        if self.project:
            self.jump(direction*round(1000/self.project.fps))

    def position_changed(self, ms):
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.clock.setText(f"{ms/1000:.3f} s")
        self.preview.update()

    def edit(self, update):
        if not self.project:
            return
        try:
            overlay = Overlay(self.start.value(), self.end.value(), self.text.toPlainText(), self.font.text(), self.size.value(), self.colour.text(), self.position.currentText(), self.background.isChecked())
            overlay.validate(self.project.duration_ms)
            row = self.table.currentRow()
            if update:
                if row < 0:
                    raise ValueError("Select an overlay")
                self.project.overlays[row] = overlay
            else:
                self.project.overlays.append(overlay)
            self.refresh()
        except Exception as e:
            self.fail(e)

    def refresh(self):
        self.table.setRowCount(len(self.project.overlays))
        for row,o in enumerate(self.project.overlays):
            for col,value in enumerate([o.start_ms,o.end_ms,o.text,o.position]):
                self.table.setItem(row,col,QTableWidgetItem(str(value)))
        self.preview.update()

    def select(self,row,col):
        o = self.project.overlays[row]
        self.start.setValue(o.start_ms)
        self.end.setValue(o.end_ms)
        self.text.setPlainText(o.text)
        self.font.setText(o.font)
        self.size.setValue(o.size)
        self.colour.setText(o.colour)
        self.position.setCurrentText(o.position)
        self.background.setChecked(o.background)
        self.player.pause()
        self.player.setPosition(o.start_ms)

    def delete(self):
        row = self.table.currentRow()
        if self.project and row >= 0:
            del self.project.overlays[row]
            self.refresh()

    def start_render(self):
        if not self.project or (self.worker and self.worker.is_alive()):
            return
        path,_ = QFileDialog.getSaveFileName(self,"Render new video","finished.mp4","MP4 (*.mp4)")
        if not path:
            return
        import copy
        snapshot = copy.deepcopy(self.project)
        self.cancel.clear()
        self.dialog = QProgressDialog("Rendering video","Cancel",0,100,self)
        self.dialog.setAutoClose(False)
        self.dialog.canceled.connect(self.cancel.set)
        self.dialog.show()
        def job():
            try:
                result = render(snapshot,path,self.cancel,self.signals.progress.emit)
                self.signals.finished.emit(str(result),True)
            except Exception as e:
                self.signals.finished.emit(str(e),False)
        self.worker = threading.Thread(target=job)
        self.worker.start()

    def render_progress(self,value):
        self.dialog.setValue(value)

    def render_done(self,message,success):
        self.dialog.close()
        if success:
            QMessageBox.information(self,"Rendered",message)
        else:
            self.fail(message)

    def closeEvent(self,event):
        if self.worker and self.worker.is_alive():
            self.cancel.set()
            event.ignore()
        else:
            event.accept()
