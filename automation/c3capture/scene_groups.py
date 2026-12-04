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


def is_cloud(node):
    return callable(getattr(node, 'getPoint', None)) and callable(getattr(node, 'size', None))


def cloud_member(node):
    if is_cloud(node):return node
    kids=children(node)
    if (len(kids)==1 and is_cloud(kids[0]) and
            re.search(r'\.(ply|pcd|bin|las|laz|e57|xyz|txt|asc)(?:\s|$)',node.getName(),re.I)):
        return node
    return None


def discover(root, scopes=None):
    """Discover clouds without role names; collapse single-cloud wrappers."""
    entries=list(walk(root))
    paths={node.getUniqueID():path for node,path in entries}
    selected=[paths[uid] for uid in (scopes or []) if uid in paths]
    groups=[];names=set()
    def visit(node,path):
        members=[]
        for child in children(node):
            child_path=path+(child.getName(),)
            if cloud_member(child) is not None:
                if scopes and not any(child_path[:len(p)]==p or p[:len(child_path)]==child_path for p in selected):continue
                members.append((child,child_path))
            else:visit(child,child_path)
        if not members:return
        name='__'.join(slug(p) for p in path) or 'scene'
        if name.casefold() in names:name+='__'+str(node.getUniqueID())
        names.add(name.casefold())
        labels=set();items=[]
        for child,child_path in members:
            label=re.sub(r'\.(ply|pcd|bin|las|laz|e57|xyz|txt|asc)$','',child.getName().split(' (',1)[0],flags=re.I)
            # A repeated parent prefix is structural, independent of role names.
            prefix=node.getName()
            if label.casefold().startswith(prefix.casefold()) and label[len(prefix):len(prefix)+1] in ('_','-',' '):
                label=label[len(prefix)+1:] or label
            label=slug(label)
            if label.casefold() in labels:label+='__'+str(child.getUniqueID())
            labels.add(label.casefold())
            items.append({'label':label,'scene_path':list(child_path),'object_id':child.getUniqueID()})
        groups.append({'name':name,'scene_group_path':list(path),'enabled':True,'warnings':[],'inputs':items})
    visit(root,())
    return groups,[]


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
