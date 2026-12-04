"""CloudCompare-independent camera geometry and validated capture configuration."""
import math
from pathlib import Path
from c3capture.friendly_errors import UserError


def finite(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError('Camera values must be finite')
    return value


def unit(v):
    if len(v) != 3:
        raise ValueError('Axis must have three coordinates')
    v = tuple(finite(x) for x in v)
    norm = math.sqrt(sum(x*x for x in v))
    if norm < 1e-12:
        raise ValueError('Axis must not be zero')
    return tuple(x/norm for x in v)


def multiply(a, b):
    w, x, y, z = a
    v, i, j, k = b
    return (w*v-x*i-y*j-z*k, w*i+x*v+y*k-z*j,
            w*j-x*k+y*v+z*i, w*k+x*j-y*i+z*v)


def normalized(q):
    norm = math.sqrt(sum(x*x for x in q))
    return tuple(x/norm for x in q)


def axis_rotation(axis, degrees):
    axis = unit(axis)
    angle = math.radians(finite(degrees))/2
    return (math.cos(angle), *(math.sin(angle)*x for x in axis))


def rotate(q, v):
    result = multiply(multiply(q, (0, *v)), (q[0], -q[1], -q[2], -q[3]))
    return result[1:]


def slerp(a, b, t):
    dot = sum(x*y for x,y in zip(a,b))
    if dot < 0:
        b = tuple(-v for v in b)
        dot = -dot
    dot = min(1.0, dot)
    if dot > 0.9995:
        return normalized(tuple(x+(y-x)*t for x,y in zip(a,b)))
    angle = math.acos(dot)
    return tuple((math.sin((1-t)*angle)*x + math.sin(t*angle)*y)/math.sin(angle)
                 for x,y in zip(a,b))


def ease(t, mode):
    if mode == 'linear':
        return t
    if mode == 'smooth':
        return t*t*(3-2*t)
    raise ValueError('easing must be linear or smooth')


def safe_name(name):
    if not isinstance(name, str) or not name or name in ('.', '..'):
        raise ValueError('Labels must be nonempty filenames')
    if any(c in name for c in '<>:"/\\|?*') or name.endswith((' ', '.')):
        raise ValueError('Unsafe filename: '+name)
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:
        raise ValueError('Reserved filename: '+name)
    return name


def build_path(settings):
    fps = settings['fps']
    initial = settings.get('initial_view', {'yaw': 0, 'pitch': 25})
    yaw, pitch = (math.radians(finite(initial.get(k, d))) for k,d in [('yaw',0),('pitch',25)])
    forward = (-math.cos(pitch)*math.cos(yaw), -math.cos(pitch)*math.sin(yaw), -math.sin(pitch))
    up = (-math.sin(pitch)*math.cos(yaw), -math.sin(pitch)*math.sin(yaw), math.cos(pitch))
    q = (1.,0.,0.,0.)
    frames = [{'forward':forward, 'up':up}]
    boundaries = [0]
    def append(quaternion):
        frames.append({'forward':rotate(quaternion,forward), 'up':rotate(quaternion,up)})
    rotations = settings.get('rotations', [])
    if not rotations:
        raise ValueError('At least one rotation segment required')
    for segment in rotations:
        axis = segment['axis']
        if isinstance(axis, str):
            axes = {'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}
            if axis.lower() not in axes:
                raise ValueError('Named axis must be x, y or z')
            axis = axes[axis.lower()]
        axis = unit(axis)
        degrees = finite(segment['degrees'])
        seconds = finite(segment['seconds'])
        if seconds <= 0:
            raise ValueError('Segment seconds must be positive')
        count = max(1, round(seconds*fps))
        space = segment.get('space', 'world')
        if space not in ('world', 'camera'):
            raise ValueError('space must be world or camera')
        # Camera-local axes are represented in the initial camera basis.
        if space == 'camera':
            right = (forward[1]*up[2]-forward[2]*up[1],
                     forward[2]*up[0]-forward[0]*up[2],
                     forward[0]*up[1]-forward[1]*up[0])
            axis = tuple(axis[0]*right[i]+axis[1]*up[i]-axis[2]*forward[i] for i in range(3))
        for i in range(1,count+1):
            angle = degrees*ease(i/count,segment.get('easing','smooth'))
            delta = axis_rotation(axis,angle)
            append(normalized(multiply(delta,q) if space=='world' else multiply(q,delta)))
        delta = axis_rotation(axis,degrees)
        q = normalized(multiply(delta,q) if space=='world' else multiply(q,delta))
        boundaries.append(len(frames)-1)
    closing_frames = 0
    if settings.get('loop',True):
        if abs(q[0]) < 1-1e-12:
            seconds = finite(settings.get('loop_close_seconds',2))
            if seconds <= 0:
                raise ValueError('loop_close_seconds must be positive for an open path')
            closing_frames = max(1,round(seconds*fps))
            for i in range(1,closing_frames+1):
                append(slerp(q,(1.,0.,0.,0.),ease(i/closing_frames,'smooth')))
            boundaries.append(len(frames)-1)
        frames[-1] = dict(frames[0])
    return {'frames':frames,'stills':sorted(set(boundaries)), 'closing_frames':closing_frames,
            'interval_seconds':(len(frames)-1)/fps,'video_seconds':len(frames)/fps}


def fit_sphere(bounds, width, height, margin):
    low, high = bounds
    if any(not math.isfinite(v) for v in (*low,*high)) or any(a>b for a,b in zip(low,high)):
        raise ValueError('Invalid group bounds')
    center = tuple((a+b)/2 for a,b in zip(low,high))
    radius = max(1e-6,math.sqrt(sum((b-a)**2 for a,b in zip(low,high)))/2)
    world_per_pixel = 2*radius*margin/min(width,height)
    return {'center':center,'radius':radius,'world_per_pixel':world_per_pixel,
            'world_width':world_per_pixel*width,'world_height':world_per_pixel*height}


def validate_config(config, config_path):
    base = Path(config_path).resolve().parent
    if not config.get('groups'):
        raise UserError('撮影する点群が選択されていません。対象を選択してください。')
    groups=[]
    for source in config['groups']:
        settings={k:v for k,v in config.items() if k!='groups'}
        settings.update(source)
        safe_name(settings['name'])
        for field in ('width','height'):
            value=settings[field]
            if isinstance(value,bool) or not isinstance(value,int) or value<=0 or value%2:
                raise UserError('撮影解像度の幅と高さに正の偶数を指定してください。')
        settings['fps']=finite(settings['fps'])
        settings['margin']=finite(settings.get('margin',1.12))
        settings['point_size']=finite(settings.get('point_size',2))
        if settings['fps']<=0 or settings['margin']<=1 or settings['point_size']<=0:
            raise ValueError('fps/point_size must be positive and margin must exceed 1')
        if not settings.get('inputs'):
            raise ValueError('Each group requires inputs')
        inputs=[]
        for item in settings['inputs']:
            safe_name(item['label'])
            if 'scene_path' in item:
                if not isinstance(item['scene_path'],list) or not item['scene_path'] or not all(isinstance(v,str) and v for v in item['scene_path']):
                    raise ValueError('scene_path must be a nonempty list of DB Tree names')
                inputs.append(dict(item))
                continue
            path=Path(item['path'])
            path=path if path.is_absolute() else base/path
            if not path.is_file():
                raise FileNotFoundError(path)
            inputs.append(dict(item,path=str(path.resolve())))
        if len({i['label'].casefold() for i in inputs})!=len(inputs):
            raise ValueError('Duplicate labels in group')
        settings['inputs']=inputs
        settings['path']=build_path(settings)
        groups.append(settings)
    if len({g['name'].casefold() for g in groups})!=len(groups):
        raise ValueError('Duplicate group names')
    for group in groups:
        framing_inputs(groups,group,group['inputs'][0])
    return groups


def framing_inputs(groups, group, member):
    """Selected inputs sharing a fixed camera, independently of output grouping."""
    scope=group.get('framing_scope','group')
    if scope=='cloud':return [member]
    if scope=='group':return group['inputs']
    if scope=='all':return [item for g in groups for item in g['inputs']]
    if scope!='ancestor':raise ValueError('Unknown framing scope')
    depth=group.get('framing_depth',1)
    if isinstance(depth,bool) or not isinstance(depth,int) or depth<1:raise ValueError('Framing depth must be a positive integer')
    def hierarchy(g):
        return g.get('scene_group_path') or g['inputs'][0].get('scene_path',[])[:-1] or [g['name']]
    path=hierarchy(group)
    if len(path)<depth:raise UserError('指定した階層番号が対象の階層より深いため、番号を小さくしてください。')
    return [item for g in groups if hierarchy(g)[:depth]==path[:depth] for item in g['inputs']]
