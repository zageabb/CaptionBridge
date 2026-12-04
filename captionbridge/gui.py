from pathlib import Path
import threading
import copy
from .controls import TimeSpin, format_time, default_font, font_folder
from .timeline import Timeline
from .shapes import paint_shape, endpoints, region
import uuid
from PySide6.QtCore import Qt, QUrl, Signal, QObject, QTimer, QSettings, QStandardPaths, QRectF, QPointF
from PySide6.QtGui import QPainter, QColor, QFont, QFontDatabase, QAction, QKeySequence, QPalette, QPen, QPainterPath
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QVideoSink
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QFileDialog, QLabel, QSlider, QPlainTextEdit, QSpinBox, QComboBox,
    QCheckBox, QTableWidget, QTableWidgetItem, QMessageBox, QLineEdit, QProgressDialog, QColorDialog, QApplication, QAbstractItemView, QDialog, QFormLayout, QDialogButtonBox, QInputDialog, QScrollArea)
from .project import Project, Overlay, POSITIONS, KINDS, probe
from .engine import render

class Preview(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.image = None
        self.drag = False
        self.shape_drag=None
        self.video_rect=None
        self.geometry_draft = None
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
        self.video_rect=QRectF(left,top,image.width(),image.height())
        scale = image.width()/project.width
        self.geometry_draft = None
        draft = self.owner.draft()
        selected = self.owner.table.currentRow()
        overlays = [(o,False) for i,o in enumerate(project.overlays) if i != selected or draft is None or self.owner.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState]
        if draft is not None and self.owner.player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
            overlays.append((draft,True))
        for overlay,is_draft in overlays:
            if not is_draft and not overlay.start_ms <= self.owner.player.position() < overlay.end_ms:
                continue
            if overlay.kind!="Text":
                paint_shape(p,overlay,self.video_rect,scale,image)
                if is_draft and not overlay.locked:
                    p.setPen(QPen(QColor("#ffffff"),1))
                    p.setBrush(QColor("#397ed0"))
                    a,b=endpoints(overlay,self.video_rect)
                    for point in (a,b):
                        p.drawRect(QRectF(point.x()-4,point.y()-4,8,8))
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
            if overlay.position == "Custom":
                x=round(max(0,image.width()-width)*overlay.x)
                y=round(max(0,image.height()-height)*overlay.y)
            x += left
            y += top
            if is_draft:
                self.geometry_draft=(left,top,image.width()-width,image.height()-height,x,y,width,height)
            if overlay.background:
                pad = round(10*scale)
                p.fillRect(x-pad,y-pad,width+2*pad,height+2*pad,QColor(0,0,0,128))
            p.setPen(QColor(overlay.colour))
            for i,line in enumerate(lines):
                if overlay.outline:
                    path=QPainterPath()
                    path.addText(x,y+metrics.ascent()+i*metrics.height(),font,line)
                    p.strokePath(path,QPen(QColor("black"),max(1,overlay.outline*scale*2)))
                    p.fillPath(path,QColor(overlay.colour))
                else:
                    p.drawText(x,y+metrics.ascent()+i*metrics.height(),line)

    def mousePressEvent(self,event):
        draft=self.owner.draft()
        if self.video_rect and draft and draft.kind!="Text" and not draft.locked and self.video_rect.contains(event.position()):
            self.owner.player.pause()
            a,b=endpoints(draft,self.video_rect)
            point=event.position()
            near=lambda q: (q-point).manhattanLength()<=14
            mode="a" if near(a) else "b" if near(b) else "move" if region(draft,self.video_rect).adjusted(-10,-10,10,10).contains(point) else "draw"
            self.shape_drag=(mode,self.normalized(point),self.owner.shape_coords)
            if mode=="draw":
                x,y=self.normalized(point)
                self.owner.shape_coords=(x,y,x,y)
                self.update()
            return
        if self.geometry_draft and draft and not draft.locked:
            _,_,_,_,x,y,w,h=self.geometry_draft
            if x-10 <= event.position().x() <= x+w+10 and y-10 <= event.position().y() <= y+h+10:
                self.drag=True
                self.offset=(event.position().x()-x,event.position().y()-y)

    def normalized(self,point):
        r=self.video_rect
        return (max(0,min(1,(point.x()-r.left())/r.width())),max(0,min(1,(point.y()-r.top())/r.height())))

    def mouseMoveEvent(self,event):
        if self.shape_drag:
            mode,(sx,sy),(a,b,c,d)=self.shape_drag
            x,y=self.normalized(event.position())
            if mode=="draw": coords=(sx,sy,x,y)
            elif mode=="a": coords=(x,y,c,d)
            elif mode=="b": coords=(a,b,x,y)
            else:
                dx=max(-min(a,c),min(1-max(a,c),x-sx))
                dy=max(-min(b,d),min(1-max(b,d),y-sy))
                coords=(a+dx,b+dy,c+dx,d+dy)
            self.owner.shape_coords=coords
            self.update()
            return
        if self.drag and self.geometry_draft:
            l,t,w,h,*_=self.geometry_draft
            self.owner.xy=(max(0,min(1,(event.position().x()-self.offset[0]-l)/max(1,w))),max(0,min(1,(event.position().y()-self.offset[1]-t)/max(1,h))))
            self.owner.position.setCurrentText("Custom")
            self.update()

    def mouseReleaseEvent(self,event):
        self.shape_drag=None
        self.drag=False

class RenderSignals(QObject):
    progress = Signal(int)
    finished = Signal(str, bool)

class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CaptionBridge")
        self.resize(1200, 800)
        self.project = None
        self.xy=(0.5,0.5)
        self.shape_coords=(0.25,0.25,0.75,0.75)
        self.clipboard_overlay=None
        self.group_id=""
        self.history=[]
        self.future=[]
        self.project_path=None
        self.dirty=False
        self.settings=QSettings("CaptionBridge","CaptionBridge")
        self.recovery=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))/"recovery.captionbridge.json"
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
        vertical=QSplitter(Qt.Orientation.Vertical)
        layout.addWidget(vertical,1)
        split=QSplitter()
        vertical.addWidget(split)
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
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(right)
        split.addWidget(scroll)
        split.setSizes([800,400])
        self.kind=QComboBox()
        self.kind.addItems(list(KINDS))
        rv.addWidget(QLabel("Annotation tool"))
        rv.addWidget(self.kind)
        self.text = QPlainTextEdit()
        self.text.setMaximumHeight(100)
        rv.addWidget(QLabel("Overlay text"))
        rv.addWidget(self.text)
        self.start = TimeSpin()
        self.end = TimeSpin()
        self.default_duration=QSpinBox()
        self.default_duration.setRange(1,600)
        self.default_duration.setValue(5)
        rv.addWidget(QLabel("Default duration (seconds)"))
        rv.addWidget(self.default_duration)
        for label, field in [("Start",self.start),("End",self.end)]:
            field.setRange(0, 2147483647)
            row = QHBoxLayout()
            rv.addLayout(row)
            row.addWidget(QLabel(label))
            row.addWidget(field)
            self.button(row,"Mark",self.mark_start if field is self.start else lambda: self.end.setValue(self.player.position()))
        self.start.valueChanged.connect(self.default_end)
        self.font = QLineEdit(default_font())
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
        self.button(rv,"Choose colour",self.choose_colour)
        self.outline=QSpinBox()
        self.outline.setRange(0,10)
        rv.addWidget(QLabel("Black outline (pixels)"))
        rv.addWidget(self.outline)
        self.position = QComboBox()
        self.position.addItems([*POSITIONS,"Custom"])
        self.position.setCurrentText("Bottom centre")
        rv.addWidget(self.position)
        self.background = QCheckBox("Black translucent background")
        self.background.setChecked(True)
        rv.addWidget(self.background)
        self.thickness=QSpinBox(); self.thickness.setRange(1,100); self.thickness.setValue(5)
        self.opacity=QSpinBox(); self.opacity.setRange(1,100); self.opacity.setValue(100)
        self.arrowhead=QSpinBox(); self.arrowhead.setRange(4,200); self.arrowhead.setValue(24)
        for label,widget in [("Stroke / blur strength",self.thickness),("Opacity (%)",self.opacity),("Arrowhead size",self.arrowhead)]:
            row=QHBoxLayout(); row.addWidget(QLabel(label)); row.addWidget(widget); rv.addLayout(row)
        self.fill=QCheckBox("Filled shape"); rv.addWidget(self.fill)
        self.locked=QCheckBox("Lock position"); rv.addWidget(self.locked)
        self.button(rv,"Add overlay",lambda:self.edit(False))
        self.button(rv,"Update selected",lambda:self.edit(True))
        self.button(rv,"Delete selected",self.delete)
        self.table = QTableWidget(0,4)
        self.table.setHorizontalHeaderLabels(["Start (ms)","End (ms)","Text","Position"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.cellClicked.connect(self.select)
        bottom=QWidget()
        bl=QVBoxLayout(bottom)
        self.timeline=Timeline(self)
        bl.addWidget(self.timeline)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setHorizontalHeaderLabels(["Start","End","Text","Position"])
        bl.addWidget(self.table)
        vertical.addWidget(bottom)
        vertical.setSizes([600,200])
        self.button(rv,"New overlay",self.new_overlay)
        self.kind.currentTextChanged.connect(self.kind_changed)
        for widget,signal in [(self.thickness,"valueChanged"),(self.opacity,"valueChanged"),(self.arrowhead,"valueChanged"),(self.fill,"toggled"),(self.locked,"toggled")]:
            getattr(widget,signal).connect(lambda *args:self.preview.update())
        for widget,signal in [(self.text,"textChanged"),(self.font,"textChanged"),(self.colour,"textChanged"),(self.size,"valueChanged"),(self.position,"currentTextChanged"),(self.background,"toggled"),(self.outline,"valueChanged"),(self.start,"valueChanged"),(self.end,"valueChanged"),(self.player,"playbackStateChanged")]:
            getattr(widget,signal).connect(lambda *args:self.preview.update())
        self.setup_menu()
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.autosave)
        self.timer.start(15000)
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
        self.autosave()
        self.player.stop()
        self.preview.image=None
        self.project=project
        self.history.clear()
        self.future.clear()
        self.project_path=None
        self.dirty=False
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        self.text.clear()
        self.kind.setCurrentText("Text")
        self.group_id=""
        self.player.setSource(QUrl.fromLocalFile(project.source))
        self.start.setValue(0)
        self.default_end(0)
        self.refresh()

    def default_end(self, start):
        limit = min(self.project.duration_ms, self.end.maximum()) if self.project else self.end.maximum()
        self.end.setValue(min(start + self.default_duration.value()*1000, limit))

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
                self.project_path=path
            except Exception as e:
                self.fail(e)

    def save(self):
        if self.project:
            path=self.project_path
            if not path:
                path,_=QFileDialog.getSaveFileName(self,"Save project","project.captionbridge.json","JSON (*.json)")
            if path:
                try:
                    self.project.save(path)
                    self.project_path=path
                    self.dirty=False
                except Exception as e:
                    self.fail(e)

    def choose_font(self):
        path,_ = QFileDialog.getOpenFileName(self,"Choose font",font_folder(self.font.text()),"Fonts (*.ttf *.otf)")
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
        self.clock.setText(format_time(ms))
        self.timeline.update()
        self.preview.update()

    def edit(self, update):
        if not self.project:
            return
        try:
            overlay=self.draft()
            if overlay is None:
                raise ValueError("Enter text and choose a valid font and colour, or select a graphical tool")
            overlay.validate(self.project.duration_ms)
            row = self.table.currentRow()
            if update:
                if row < 0:
                    raise ValueError("Select an overlay")
                self.checkpoint()
                self.project.overlays[row] = overlay
                if overlay.group:
                    for member in self.project.overlays:
                        if member.group==overlay.group:
                            member.start_ms,member.end_ms=overlay.start_ms,overlay.end_ms
            else:
                self.checkpoint()
                self.project.overlays.append(overlay)
            self.refresh()
            self.table.selectRow(row if update else len(self.project.overlays)-1)
        except Exception as e:
            self.fail(e)

    def refresh(self):
        self.table.setRowCount(len(self.project.overlays))
        for row,o in enumerate(self.project.overlays):
            for col,value in enumerate([format_time(o.start_ms),format_time(o.end_ms),o.label,o.position if o.kind=="Text" else o.kind]):
                self.table.setItem(row,col,QTableWidgetItem(str(value)))
        self.preview.update()
        self.timeline.update()

    def select(self,row,col):
        o = self.project.overlays[row]
        self.start.setValue(o.start_ms)
        self.end.setValue(o.end_ms)
        self.kind.setCurrentText(o.kind)
        self.text.setPlainText(o.text)
        self.shape_coords=(o.x,o.y,o.x2,o.y2)
        self.thickness.setValue(o.thickness)
        self.opacity.setValue(o.opacity)
        self.arrowhead.setValue(o.arrowhead)
        self.fill.setChecked(o.fill)
        self.locked.setChecked(o.locked)
        self.group_id=o.group
        self.font.setText(o.font)
        self.size.setValue(o.size)
        self.colour.setText(o.colour)
        self.position.setCurrentText(o.position)
        self.background.setChecked(o.background)
        self.xy=(o.x,o.y)
        self.outline.setValue(o.outline)
        self.preview.update()
        self.player.pause()
        self.player.setPosition(o.start_ms)

    def delete(self):
        row = self.table.currentRow()
        if self.project and row >= 0:
            self.checkpoint()
            del self.project.overlays[row]
            self.new_overlay()
            self.refresh()

    def start_render(self):
        if not self.project or (self.worker and self.worker.is_alive()):
            return
        path,_ = QFileDialog.getSaveFileName(self,"Render new video","finished.mp4","MP4 (*.mp4)")
        if not path:
            return
        settings=self.render_options()
        if settings is None:
            return
        snapshot = copy.deepcopy(self.project)
        self.cancel.clear()
        self.dialog = QProgressDialog("Rendering video","Cancel",0,100,self)
        self.dialog.setAutoClose(False)
        self.dialog.canceled.connect(self.cancel.set)
        self.dialog.show()
        def job():
            try:
                result = render(snapshot,path,self.cancel,self.signals.progress.emit,**settings)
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

    def draft(self):
        kind=self.kind.currentText()
        if not QColor(self.colour.text()).isValid():
            return None
        if kind=="Text" and (not self.text.toPlainText().strip() or not Path(self.font.text()).is_file()):
            return None
        a,b,c,d=self.shape_coords
        if kind=="Text":
            a,b=self.xy
        return Overlay(self.start.value(),self.end.value(),self.text.toPlainText(),self.font.text(),self.size.value(),self.colour.text(),self.position.currentText(),self.background.isChecked(),a,b,self.outline.value(),kind,c,d,self.thickness.value(),self.opacity.value(),self.fill.isChecked(),self.arrowhead.value(),self.locked.isChecked(),self.group_id)

    def kind_changed(self,kind):
        if kind!="Text":
            self.player.pause()
            self.colour.setText("#FF3333" if kind!="Highlight" else "#FFFF00")
            self.opacity.setValue(35 if kind=="Highlight" else 100)
        self.preview.update()

    def copy_object(self):
        row=self.table.currentRow()
        if self.project and 0<=row<len(self.project.overlays):
            self.clipboard_overlay=copy.deepcopy(self.project.overlays[row])

    def paste_object(self):
        if self.project and self.clipboard_overlay:
            o=copy.deepcopy(self.clipboard_overlay)
            duration=o.end_ms-o.start_ms
            o.start_ms=min(self.player.position(),self.project.duration_ms-1)
            o.end_ms=min(self.project.duration_ms,o.start_ms+duration)
            o.group=""
            self.checkpoint()
            self.project.overlays.append(o)
            self.refresh()
            row=len(self.project.overlays)-1
            self.table.selectRow(row)
            self.select(row,0)

    def duplicate_object(self):
        self.copy_object()
        self.paste_object()

    def reorder(self,delta):
        row=self.table.currentRow()
        if self.project and 0<=row<len(self.project.overlays) and 0<=row+delta<len(self.project.overlays):
            self.checkpoint()
            entries=self.project.overlays
            entries[row],entries[row+delta]=entries[row+delta],entries[row]
            self.refresh()
            self.table.selectRow(row+delta)
            self.select(row+delta,0)

    def group_objects(self):
        row=self.table.currentRow()
        if not self.project or row<0:
            return
        selected=self.project.overlays[row]
        choices=[f"{i+1}: {o.label}" for i,o in enumerate(self.project.overlays) if i!=row]
        if not choices:
            return
        choice,ok=QInputDialog.getItem(self,"Group timing","Link selected object to:",choices,0,False)
        if ok:
            other=self.project.overlays[int(choice.split(":")[0])-1]
            self.checkpoint()
            previous_groups={x for x in (selected.group,other.group) if x}
            group=selected.group or other.group or uuid.uuid4().hex
            for o in self.project.overlays:
                if o is selected or o is other or o.group in previous_groups:
                    o.group=group
                    o.start_ms,o.end_ms=selected.start_ms,selected.end_ms
            self.refresh()
            self.select(row,0)

    def ungroup_object(self):
        row=self.table.currentRow()
        if self.project and row>=0:
            self.checkpoint()
            self.project.overlays[row].group=""
            self.select(row,0)

    def new_overlay(self):
        self.table.clearSelection()
        self.table.setCurrentCell(-1,-1)
        self.text.clear()
        self.group_id=""
        self.locked.setChecked(False)
        self.mark_start()
        self.text.setFocus()

    def choose_colour(self):
        colour=QColorDialog.getColor(QColor(self.colour.text()),self)
        if colour.isValid():
            self.colour.setText(colour.name())

    def checkpoint(self):
        self.history.append(copy.deepcopy(self.project.overlays))
        self.history=self.history[-100:]
        self.future.clear()
        self.dirty=True

    def restore_history(self,source,target):
        if self.project and source:
            target.append(copy.deepcopy(self.project.overlays))
            self.project.overlays=source.pop()
            self.dirty=True
            self.new_overlay()
            self.refresh()

    def autosave(self):
        if self.project and self.dirty:
            try:
                self.recovery.parent.mkdir(parents=True,exist_ok=True)
                self.project.save(self.recovery)
            except Exception as error:
                self.statusBar().showMessage("Autosave failed: "+str(error))

    def recover(self):
        try:
            self.set_project(Project.load(self.recovery))
            self.dirty=True
        except Exception as error:
            self.fail(error)

    def theme(self,dark):
        app=QApplication.instance()
        app.setStyle("Fusion")
        palette=app.style().standardPalette()
        if dark:
            for role,colour in [(QPalette.ColorRole.Window,"#25282e"),(QPalette.ColorRole.Base,"#191c21"),(QPalette.ColorRole.Button,"#353a42"),(QPalette.ColorRole.WindowText,"#eeeeee"),(QPalette.ColorRole.Text,"#eeeeee"),(QPalette.ColorRole.ButtonText,"#eeeeee"),(QPalette.ColorRole.Highlight,"#3875ba"),(QPalette.ColorRole.HighlightedText,"#ffffff")]:
                palette.setColor(role,QColor(colour))
        app.setPalette(palette)
        self.settings.setValue("dark",dark)

    def setup_menu(self):
        def action(menu,label,fn,shortcut=None):
            item=QAction(label,self)
            if shortcut:
                item.setShortcut(shortcut)
            item.triggered.connect(lambda checked=False:fn())
            menu.addAction(item)
        file=self.menuBar().addMenu("File")
        action(file,"Open video",self.open_video,QKeySequence.StandardKey.Open)
        action(file,"Load project",self.load)
        action(file,"Save project",self.save,QKeySequence.StandardKey.Save)
        action(file,"Recover autosave",self.recover)
        action(file,"Render",self.start_render,"Ctrl+R")
        edit=self.menuBar().addMenu("Edit")
        action(edit,"New overlay",self.new_overlay)
        action(edit,"Undo overlay",lambda:self.restore_history(self.history,self.future))
        action(edit,"Redo overlay",lambda:self.restore_history(self.future,self.history))
        action(edit,"Delete overlay",self.delete)
        action(edit,"Copy object",self.copy_object)
        action(edit,"Paste object",self.paste_object)
        action(edit,"Duplicate object",self.duplicate_object)
        action(edit,"Bring forward",lambda:self.reorder(1))
        action(edit,"Send backward",lambda:self.reorder(-1))
        action(edit,"Group timing with object",self.group_objects)
        action(edit,"Ungroup object",self.ungroup_object)
        view=self.menuBar().addMenu("View")
        action(view,"Dark theme",lambda:self.theme(True))
        action(view,"Light theme",lambda:self.theme(False))
        self.theme(self.settings.value("dark",False,type=bool))

    def keyPressEvent(self,event):
        keys={Qt.Key.Key_Space:self.play,Qt.Key.Key_Left:lambda:self.jump(-5000) if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else self.step(-1),Qt.Key.Key_Right:lambda:self.jump(5000) if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else self.step(1),Qt.Key.Key_I:self.mark_start,Qt.Key.Key_O:lambda:self.end.setValue(self.player.position()),Qt.Key.Key_T:self.new_overlay,Qt.Key.Key_Delete:self.delete}
        if event.key() in keys and not isinstance(QApplication.focusWidget(),(QLineEdit,QPlainTextEdit,QSpinBox,QComboBox)):
            keys[event.key()]()
            event.accept()
        else:
            super().keyPressEvent(event)

    def render_options(self):
        dialog=QDialog(self)
        dialog.setWindowTitle("Render settings")
        form=QFormLayout(dialog)
        fields={}
        for key,label,values in [("crf","Quality (lower is higher)",["18","15","23","28"]),("preset","Speed",["medium","fast","slow"]),("resolution","Height (0 = original)",["0","480","720","1080","2160"]),("audio","Audio",["aac","copy","none"]),("encoder","Encoder",["libx264","libx265"])]:
            combo=QComboBox()
            combo.addItems(values)
            fields[key]=combo
            form.addRow(label,combo)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if not dialog.exec():
            return None
        return {k:int(v.currentText()) if k in ("crf","resolution") else v.currentText() for k,v in fields.items()}

    def closeEvent(self,event):
        self.autosave()
        if self.worker and self.worker.is_alive():
            self.cancel.set()
            event.ignore()
        else:
            event.accept()
