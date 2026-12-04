"""Plan collision-safe output paths before rendering any frames."""
from pathlib import Path
from c3capture.scene_groups import slug

def output_paths(root,groups):
    root=Path(root).resolve();result={};seen=set()
    for group in groups:
        parts=group.get('scene_group_path')
        if parts is None:parts=group['inputs'][0].get('scene_path',[])[:-1] or [group['name']]
        if not isinstance(parts,list) or not all(isinstance(p,str) and p for p in parts):
            raise ValueError('Output hierarchy must be a list of names')
        folder=root.joinpath(*(slug(p) for p in parts))
        if not folder.resolve().is_relative_to(root):raise ValueError('Output path escapes destination')
        for item in group['inputs']:
            path=folder/(slug(item['label'])+'.mp4')
            key=str(path).casefold()
            if key in seen:raise ValueError('Output names collide: '+str(path))
            if path.exists():
                raise FileExistsError(path)
            partial = path.with_name(path.name + '.part')
            if partial.exists():
                raise FileExistsError(partial)
            seen.add(key);result[(group['name'],item['label'])]=path
    return result
