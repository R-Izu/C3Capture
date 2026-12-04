"""World-axis orientation overlay for preview images only."""

def project_axes(frame):
    f,u=frame['forward'],frame['up']
    right=(f[1]*u[2]-f[2]*u[1],f[2]*u[0]-f[0]*u[2],f[0]*u[1]-f[1]*u[0])
    return [(label,right[i],-u[i],-f[i]) for i,label in enumerate('XYZ')]

def draw_axes(image,frame):
    from PyQt5.QtCore import Qt,QPointF
    from PyQt5.QtGui import QPainter,QColor,QPen,QFont
    painter=QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing)
        scale=min(1.,image.width()/180,image.height()/160)
        length=34*scale
        origin=QPointF(58*scale,image.height()-58*scale)
        painter.setPen(Qt.NoPen);painter.setBrush(QColor(16,25,36,195))
        painter.drawEllipse(origin,52*scale,52*scale)
        painter.setFont(QFont('sans-serif',max(7,round(11*scale)),QFont.Bold))
        colors={'X':'#ff7373','Y':'#74df86','Z':'#80b8ff'}
        for label,x,y,depth in sorted(project_axes(frame),key=lambda axis:axis[3]):
            painter.setPen(QPen(QColor(colors[label]),max(1.,2*scale)))
            end=origin+QPointF(length*x,length*y)
            painter.drawLine(origin,end)
            painter.drawEllipse(end,2*scale,2*scale)
            # A view-aligned axis remains labeled at the origin.
            painter.drawText(end+QPointF(5*scale,-5*scale),label)
    finally:painter.end()
    return image
