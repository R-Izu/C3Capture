"""Build capture groups from a portable directory hierarchy."""
import hashlib
from pathlib import Path
from c3capture.friendly_errors import UserError
from c3capture.scene_groups import slug

EXTENSIONS={'.ply','.pcd','.las','.laz','.xyz','.asc','.txt','.e57','.bin'}

def directory_groups(directory):
    root=Path(directory).expanduser().resolve(strict=True)
    if not root.is_dir():raise UserError('入力先にフォルダを指定してください。')
    grouped={}
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in EXTENSIONS:continue
        # Do not import files reached through a symlinked directory outside the input.
        try:path.resolve().relative_to(root)
        except ValueError:continue
        parent=path.relative_to(root).parent.parts
        grouped.setdefault(parent,[]).append(path)
    groups=[];names=set()
    for parts,files in grouped.items():
        name='__'.join(slug(p) for p in parts) or slug(root.name)
        if name.casefold() in names:
            name+='__'+hashlib.sha256('/'.join(parts).encode()).hexdigest()[:10]
        names.add(name.casefold());labels=set();inputs=[]
        for file in files:
            label=slug(file.stem)
            if label.casefold() in labels:label=slug(file.name)
            if label.casefold() in labels:raise ValueError('Ambiguous input filenames: '+str(file))
            labels.add(label.casefold());inputs.append({'label':label,'path':str(file)})
        groups.append({'name':name,'scene_group_path':list(parts),'inputs':inputs})
    if not groups:raise UserError('入力先に対応する点群ファイルがありません。フォルダとファイル形式を確認してください。')
    return groups


def load_directory_scene(cc,groups):
    """Assemble a hierarchy off-screen, then register its roots with CloudCompare."""
    import pycc
    nodes={};roots=[];retained=[];result=[]
    params=pycc.FileIOFilter.LoadParameters()
    params.alwaysDisplayLoadDialog=False
    for group in groups:
        parts=tuple(group.get('scene_group_path',[]))
        parent=None
        for depth,part in enumerate(parts):
            key=parts[:depth+1]
            if key not in nodes:
                node=pycc.ccHObject(part);retained.append(node)
                if parent is None:roots.append(node)
                elif not parent.addChild(node):raise RuntimeError('Cannot create directory group')
                nodes[key]=node
            parent=nodes[key]
        items=[]
        for item in group['inputs']:
            obj=pycc.FileIOFilter.LoadFromFile(item['path'],params)
            if obj is None:raise RuntimeError('Cannot load point cloud: '+item['path'])
            retained.append(obj)
            name=Path(item['path']).name
            obj.setName(name);obj.setMetaData('codex.capture.source',item['path'])
            if parent is None:roots.append(obj)
            elif not parent.addChild(obj):raise RuntimeError('Cannot attach point cloud to directory group')
            items.append({'label':item['label'],'scene_path':list(parts)+( [name]),'object_id':obj.getUniqueID()})
        result.append(dict(group,inputs=items))
    # PythonRuntime does not transfer Python-created groups' ownership on addChild.
    # Keep wrappers alive for the GUI session, including their loaded descendants.
    if not hasattr(pycc,'_capture_directory_entities'):pycc._capture_directory_entities=[]
    pycc._capture_directory_entities.extend(retained)
    for obj in roots:cc.addToDB(obj)
    cc.redrawAll()
    return result
