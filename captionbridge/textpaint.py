"""Text layout shared by the live preview and exported transparent layers."""
from PySide6.QtCore import QRectF, QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPainter, QPainterPath, QPen

def prepare_fonts(project, cache):
    if QGuiApplication.instance() is None:
        raise RuntimeError("Qt application required for text rendering")
    for o in project.overlays:
        if o.kind=="Text":
            font_family(o.font,cache)

def font_family(path,cache):
    if path not in cache:
        ident=QFontDatabase.addApplicationFont(path)
        families=QFontDatabase.applicationFontFamilies(ident)
        if not families:
            raise ValueError("Unable to load font: "+path)
        cache[path]=families[0]
    return cache[path]

def paint_text(p,o,rect,scale,family):
    p.save()
    try:
        p.setClipRect(rect)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        font=QFont(family)
        font.setPixelSize(max(1,round(o.size*scale)))
        p.setFont(font)
        metrics=p.fontMetrics()
        lines=o.text.split("\n")
        width=max(metrics.horizontalAdvance(line) for line in lines)
        height=metrics.height()*len(lines)
        margin=round(20*scale)
        pos=o.position.lower()
        x=margin if pos.endswith("left") else rect.width()-width-margin if pos.endswith("right") else (rect.width()-width)/2
        y=margin if pos.startswith("top") else rect.height()-height-margin if pos.startswith("bottom") else (rect.height()-height)/2
        if o.position=="Custom":
            x=max(0,rect.width()-width)*o.x
            y=max(0,rect.height()-height)*o.y
        x+=rect.left()
        y+=rect.top()
        if o.background:
            pad=round(10*scale)
            p.fillRect(QRectF(x-pad,y-pad,width+2*pad,height+2*pad),QColor(0,0,0,128))
        colour=QColor(o.colour)
        p.setPen(colour)
        for i,line in enumerate(lines):
            baseline=y+metrics.ascent()+i*metrics.height()
            if o.outline:
                path=QPainterPath()
                path.addText(x,baseline,font,line)
                p.strokePath(path,QPen(QColor("black"),max(1,o.outline*scale*2)))
                p.fillPath(path,colour)
            else:
                p.drawText(QPointF(x,baseline),line)
        return (rect.left(),rect.top(),rect.width()-width,rect.height()-height,x,y,width,height)
    finally:
        p.restore()
