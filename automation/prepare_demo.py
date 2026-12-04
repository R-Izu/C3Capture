"""Generate three aligned synthetic point clouds; never uses user data."""
import math
from pathlib import Path

root = Path(__file__).resolve().parent.parent
folder = root / 'testdata'
folder.mkdir(exist_ok=True)
for label, stride, offset in [('gt', 1, 0), ('input', 3, 0), ('output', 1, 0.015)]:
    points = []
    for i in range(0, 100, stride):
        for j in range(0, 60, stride):
            a, b = 2*math.pi*i/100, 2*math.pi*j/60
            radius = 1 + 0.22*math.cos(b)
            points.append((radius*math.cos(a), radius*math.sin(a),
                           0.45*math.sin(b) + offset*math.sin(7*a),
                           int(127+127*math.cos(a)), int(127+127*math.sin(a)), 180))
    target = folder / (label+'.ply')
    if target.exists():
        continue
    header = ('ply\nformat ascii 1.0\nelement vertex '+str(len(points))+
        '\nproperty float x\nproperty float y\nproperty float z\n'
        'property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n')
    target.write_text(header+'\n'.join(' '.join(map(str,p)) for p in points)+'\n')
    print(target)

# A separate translated and stretched group demonstrates independent group framing.
for label in ('input', 'output', 'gt'):
    target=folder/('group_b_'+label+'.ply')
    if target.exists():
        continue
    source=(folder/(label+'.ply')).read_text().splitlines()
    start=source.index('end_header')+1
    rows=[]
    for row in source[start:]:
        x,y,z,r,g,b=map(float,row.split())
        rows.append(f'{20+3*x} {-8+0.7*y} {4+2*z} {int(r)} {int(g)} {int(b)}')
    target.write_text('\n'.join(source[:start]+rows)+'\n')
    print(target)
