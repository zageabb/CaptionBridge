"""Shared geometry and raster drawing for preview and final render."""
import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

def endpoints(o, rect):
    return (QPointF(rect.left()+o.x*rect.width(),rect.top()+o.y*rect.height()),
            QPointF(rect.left()+o.x2*rect.width(),rect.top()+o.y2*rect.height()))

def region(o, rect):
    a,b=endpoints(o,rect)
    return QRectF(a,b).normalized()

def paint_shape(p,o,rect,scale=1,frame=None):
    a,b=endpoints(o,rect)
    r=QRectF(a,b).normalized()
    colour=QColor(o.colour)
    colour.setAlphaF(o.opacity/100)
    p.save()
    p.setClipRect(rect)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen=QPen(colour,max(1,o.thickness*scale))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(colour if o.fill else Qt.BrushStyle.NoBrush)
    if o.kind in ("Arrow","Line"):
        p.drawLine(a,b)
        if o.kind=="Arrow":
            dx,dy=b.x()-a.x(),b.y()-a.y()
            length=math.hypot(dx,dy)
            if length:
                ux,uy=dx/length,dy/length
                head=min(length,o.arrowhead*scale)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(colour)
                p.drawPolygon(QPolygonF([b,QPointF(b.x()-head*ux-head*.45*uy,b.y()-head*uy+head*.45*ux),QPointF(b.x()-head*ux+head*.45*uy,b.y()-head*uy-head*.45*ux)]))
    elif o.kind=="Box":
        p.drawRect(r)
    elif o.kind=="Ellipse":
        p.drawEllipse(r)
    elif o.kind=="Highlight":
        p.fillRect(r,colour)
    elif o.kind=="Blur":
        # Preview approximation: pixelation makes the intended region obvious.
        if frame is not None:
            source=r.translated(-rect.left(),-rect.top()).toAlignedRect().intersected(frame.rect())
            if not source.isEmpty():
                patch=frame.copy(source)
                tiny=patch.scaled(max(1,patch.width()//max(2,o.thickness)),max(1,patch.height()//max(2,o.thickness)))
                p.drawImage(r,tiny)
        else:
            p.fillRect(r,QColor("#555555"))
    p.restore()

def save_shape(o,width,height,path, family=None):
    image=QImage(width,height,QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter=QPainter(image)
    try:
        if o.kind=="Text":
            from .textpaint import paint_text
            if not family:
                raise ValueError("Font family required for text layer")
            paint_text(painter,o,QRectF(0,0,width,height),1,family)
        else:
            paint_shape(painter,o,QRectF(0,0,width,height))
    finally:
        painter.end()
    if not image.save(str(path),"PNG"):
        raise RuntimeError("Could not write annotation PNG")
