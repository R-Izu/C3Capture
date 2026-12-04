"""Hierarchy discovery and isolation regression checks without CloudCompare."""
import unittest
from scene_groups import discover,resolve,isolate,snapshot,restore,role

class Node:
    serial=0
    def __init__(self,name,*kids,enabled=True,visible=True):
        Node.serial+=1;self.uid=Node.serial;self.name=name;self.kids=list(kids)
        self.parent=None;self.enabled=enabled;self.visible=visible
        for kid in kids:kid.parent=self
    def getName(self):return self.name
    def getUniqueID(self):return self.uid
    def getChildrenNumber(self):return len(self.kids)
    def getChild(self,i):return self.kids[i]
    def getParent(self):return self.parent
    def isEnabled(self):return self.enabled
    def setEnabled(self,v):self.enabled=v
    def isVisible(self):return self.visible
    def setVisible(self,v):self.visible=v

def sample(name='sample'):
    return Node(name,*[Node(name+'_'+r+'.ply',Node(name+'_'+r+' - Cloud')) for r in ['gt','input','pred']])

class SceneTests(unittest.TestCase):
    def test_nested_wrappers_and_disabled_categories(self):
        a=sample('q000');b=sample('q050');c=sample('q000')
        root=Node('DB',Node('category_A',a,b,enabled=False),Node('category_B',c))
        groups,warnings=discover(root)
        self.assertEqual(len(groups),3);self.assertEqual(warnings,[])
        self.assertEqual(len({g['name'] for g in groups}),3)
        self.assertEqual(resolve(root,groups[0]['inputs'][0]),a.kids[1])
        self.assertEqual(len(discover(root,[a.uid])[0]),1)
        self.assertEqual(len(discover(root,[a.parent.uid])[0]),2)
        before=snapshot(root);isolate(root,[a.kids[1]])
        self.assertTrue(a.parent.enabled);self.assertTrue(a.enabled)
        self.assertTrue(a.kids[1].enabled);self.assertFalse(a.kids[0].enabled)
        self.assertFalse(b.enabled);self.assertFalse(root.kids[1].enabled)
        restore(before);self.assertFalse(a.parent.enabled);self.assertTrue(b.enabled)
    def test_simple_role_names_and_incomplete_groups(self):
        root=Node('DB',Node('shape',Node('gt'),Node('input'),Node('pred')),Node('bad',Node('gt'),Node('input')))
        groups,warnings=discover(root)
        self.assertEqual(len(groups),1);self.assertEqual(len(warnings),1)
        self.assertEqual([i['label'] for i in groups[0]['inputs']],['input','pred','gt'])
    def test_ambiguous_roles_are_not_silently_chosen(self):
        root=Node('DB',Node('bad',Node('gt'),Node('input'),Node('pred'),Node('output')))
        groups,warnings=discover(root)
        self.assertFalse(groups);self.assertEqual(len(warnings),1)
        self.assertIsNone(role('prediction_input'))
        self.assertIsNone(role('target'))
    def test_mismatched_sample_ids_require_review(self):
        root=Node('DB',Node('sample',Node('A_input.ply'),Node('A_pred.ply'),Node('B_gt.ply')))
        groups,warnings=discover(root)
        self.assertEqual(len(groups),1)
        self.assertFalse(groups[0]['enabled'])
        self.assertEqual(len(warnings),1)

    def test_renamed_or_removed_items_are_rejected(self):
        root=Node('DB',sample())
        item=discover(root)[0][0]['inputs'][0]
        root.kids[0].name='renamed'
        with self.assertRaises(ValueError):resolve(root,item)

if __name__=='__main__':unittest.main()
