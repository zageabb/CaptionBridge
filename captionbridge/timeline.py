from PySide6.QtCore import Qt,QRectF
from PySide6.QtGui import QPainter,QColor
from PySide6.QtWidgets import QWidget
from .controls import format_time

class Timeline(QWidget):
    def __init__(self,owner):
        super().__init__()
        self.owner=owner
        self.active=None
        self.setMinimumHeight(120)

    def boxes(self):
        project=self.owner.project
        if not project:
            return []
        scale=max(1,self.width()-20)/project.duration_ms
        ends=[]
        result=[]
        for i,o in sorted(enumerate(project.overlays),key=lambda item:item[1].start_ms):
            lane=next((j for j,end in enumerate(ends) if end<=o.start_ms),len(ends))
            if lane==len(ends):
                ends.append(o.end_ms)
            else:
                ends[lane]=o.end_ms
            result.append((i,o,QRectF(10+o.start_ms*scale,24+lane*23,max(3,(o.end_ms-o.start_ms)*scale),20)))
        return result

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.fillRect(self.rect(),QColor("#20252c"))
        project=self.owner.project
        if not project:
            return
        painter.setPen(QColor("#eeeeee"))
        for i in range(6):
            x=10+(self.width()-20)*i/5
            painter.drawText(int(max(0,min(x,self.width()-90))),15,format_time(project.duration_ms*i/5))
        for i,o,r in self.boxes():
            painter.fillRect(r,QColor("#477ec1" if i==self.owner.table.currentRow() else "#347e74"))
            painter.setPen(QColor("white"))
            painter.save()
            painter.setClipRect(r)
            painter.drawText(r.adjusted(3,0,-3,0),Qt.AlignmentFlag.AlignVCenter,o.label)
            painter.restore()
        x=10+(self.width()-20)*self.owner.player.position()/project.duration_ms
        painter.setPen(QColor("#ff6565"))
        painter.drawLine(int(x),20,int(x),self.height())

    def mousePressEvent(self,event):
        project=self.owner.project
        if not project:
            return
        for i,o,r in reversed(self.boxes()):
            if r.contains(event.position()):
                self.owner.table.selectRow(i)
                self.owner.select(i,0)
                x=event.position().x()
                mode="start" if x-r.left()<min(5,r.width()/3) else "end" if r.right()-x<min(5,r.width()/3) else "move"
                self.active=(i,mode,x,o.start_ms,o.end_ms)
                self.changed=False
                return
        self.owner.player.pause()
        self.owner.player.setPosition(max(0,min(project.duration_ms,round((event.position().x()-10)*project.duration_ms/max(1,self.width()-20)))))

    def mouseMoveEvent(self,event):
        if self.active is None:
            return
        i,mode,x,a,b=self.active
        project=self.owner.project
        delta=round((event.position().x()-x)*project.duration_ms/max(1,self.width()-20))
        if not delta and not self.changed:
            return
        if not self.changed:
            self.owner.checkpoint()
            self.changed=True
        o=project.overlays[i]
        if mode=="start":
            o.start_ms=max(0,min(b-1,a+delta))
        elif mode=="end":
            o.end_ms=min(project.duration_ms,max(a+1,b+delta))
        else:
            o.start_ms=max(0,min(project.duration_ms-(b-a),a+delta))
            o.end_ms=o.start_ms+b-a
        if o.group:
            for member in project.overlays:
                if member.group==o.group:
                    member.start_ms,member.end_ms=o.start_ms,o.end_ms
        self.owner.start.setValue(o.start_ms)
        self.owner.end.setValue(o.end_ms)
        self.owner.refresh()

    def mouseReleaseEvent(self,event):
        self.active=None
