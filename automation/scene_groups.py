"""Discover comparison groups in an arbitrary-depth CloudCompare DB Tree."""
import re


def children(node):
    return [node.getChild(i) for i in range(node.getChildrenNumber())]


def walk(node, path=()):
    for child in children(node):
        here=path+(child.getName(),)
        yield child,here
        yield from walk(child,here)


def role(name):
    name=name.split(' (',1)[0].replace(' - Cloud','').strip()
    name=re.sub(r'\.(ply|pcd|bin|las|laz|e57|xyz|txt|asc)$','',name,flags=re.I)
    # Whole tokens only: "input" or "sample_input.ply", never a substring.
    tokens=[v for v in re.split(r'[^a-z0-9]+',name.lower()) if v]
    aliases={'gt':'gt','groundtruth':'gt','input':'input','pred':'pred','prediction':'pred','output':'pred'}
    found={aliases[t] for t in tokens if t in aliases}
    return next(iter(found)) if len(found)==1 else None


def sample_key(name):
    name=name.split(' (',1)[0].replace(' - Cloud','').strip()
    name=re.sub(r'\.(ply|pcd|bin|las|laz|e57|xyz|txt|asc)$','',name,flags=re.I)
    match=re.match(r'(.+)[_\- ](?:gt|input|pred|output|prediction)$',name,re.I)
    return match.group(1).casefold() if match else None


def member_role(node):
    direct=role(node.getName())
    if direct:return direct
    found={role(obj.getName()) for obj,_ in walk(node)}-{None}
    return next(iter(found)) if len(found)==1 else None


def slug(name):
    result=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip(' .')
    if not result:result='group'
    if re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])',result,re.I):result='_'+result
    return result


def discover(root, scopes=None):
    """Return complete gt/input/pred sibling groups, independent of checkbox state."""
    entries=list(walk(root))
    paths={node.getUniqueID():path for node,path in entries}
    selected=set(scopes or [])
    if selected:
        selected_paths=[paths[uid] for uid in selected if uid in paths]
    else:selected_paths=[]
    groups=[];warnings=[];seen=set();names=set()
    for node,path in entries:
        if selected and not any(path[:len(p)]==p for p in selected_paths):continue
        if any(uid in seen for uid in _ancestor_ids(node,root)):continue
        members={}
        duplicates=set()
        for child in children(node):
            label=member_role(child)
            if label:
                if label in members:duplicates.add(label)
                members[label]=child
        if not {'gt','input','pred'}<=set(members):
            if len(members)>=2:
                warnings.append('/'.join(path)+': GT・input・predが揃っていません')
            continue
        if duplicates:
            warnings.append('/'.join(path)+': 同じ役割の点群が複数あります');continue
        name='__'.join(slug(p) for p in path)
        if name.casefold() in names:name+='__'+str(node.getUniqueID())
        names.add(name.casefold());seen.add(node.getUniqueID())
        keys={sample_key(obj.getName()) for obj in members.values()}-{None}
        notices=[]
        if len(keys)>1:
            notices.append('input・pred・GTのファイルIDが一致していません')
            warnings.append('/'.join(path)+': '+notices[0])
        groups.append({'name':name,'scene_group_path':list(path),'enabled':not notices,'warnings':notices,'inputs':[
            {'label':label,'scene_path':list(path+(members[label].getName(),)),
             'object_id':members[label].getUniqueID()} for label in ('input','pred','gt')]})
    return groups,warnings


def _ancestor_ids(node,root):
    parent=node.getParent()
    while parent is not None and parent.getUniqueID()!=root.getUniqueID():
        yield parent.getUniqueID()
        parent=parent.getParent()


def resolve(root,item):
    """Resolve a live scene item by exact path; IDs disambiguate duplicate names."""
    path=tuple(item['scene_path'])
    matches=[node for node,here in walk(root) if here==path]
    exact=[node for node in matches if node.getUniqueID()==item.get('object_id')]
    if len(exact)==1:return exact[0]
    if len(matches)==1:return matches[0]
    raise ValueError('DB Treeの対象が見つからない、または同名で曖昧です: '+' / '.join(path))


def snapshot(root):
    return [(node,node.isEnabled(),node.isVisible()) for node,_ in walk(root)]


def selection_snapshot(root):
    return [(node,node.isSelected()) for node,_ in walk(root)]


def clear_selection(root):
    for node,_ in walk(root):node.setSelected(False)


def restore_selection(states):
    for node,selected in states:node.setSelected(selected)


def restore(states):
    for node,enabled,visible in states:
        node.setEnabled(enabled);node.setVisible(visible)


def isolate(root,objects):
    """Enable the target subtree and its ancestors, hiding all unrelated branches."""
    allowed=set()
    for obj in objects:
        allowed.add(obj.getUniqueID())
        allowed.update(node.getUniqueID() for node,_ in walk(obj))
        allowed.update(_ancestor_ids(obj,root))
    for obj,_ in walk(root):
        obj.setEnabled(obj.getUniqueID() in allowed)
