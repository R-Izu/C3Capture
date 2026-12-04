"""Hierarchy discovery and isolation regression checks without CloudCompare."""
import unittest
from c3capture.scene_groups import discover,resolve,isolate,snapshot,restore,role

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

class Cloud(Node):
    def size(self):return 1
    def getPoint(self,i):return (0,0,0)

class SceneTests(unittest.TestCase):
    def test_parent_prefix_is_removed_without_role_rules(self):
        root=Node('DB',Node('sample',Cloud('sample_reference.ply'),Cloud('sample_scan.ply')))
        groups,_=discover(root)
        self.assertEqual([i['label'] for i in groups[0]['inputs']],['reference','scan'])
    def test_arbitrary_names_and_counts(self):
        root=Node('DB',Node('category',Node('sample',Cloud('a'),Cloud('b'),Cloud('c'),Cloud('d'))))
        groups,warnings=discover(root)
        self.assertEqual(len(groups),1)
        self.assertEqual(len(groups[0]['inputs']),4)
        self.assertEqual(warnings,[])
        self.assertEqual(groups[0]['scene_group_path'],['category','sample'])
        self.assertEqual(len(discover(root,[root.kids[0].kids[0].kids[0].uid])[0][0]['inputs']),1)
        self.assertEqual(discover(root,[99999])[0],[])
    def test_wrappers_and_duplicates(self):
        a=Node('scan.ply',Cloud('points'))
        root=Node('DB',Node('sample',a,Cloud('scan'),Node('empty')))
        groups,_=discover(root)
        self.assertEqual(len(groups[0]['inputs']),2)
        self.assertEqual(resolve(root,groups[0]['inputs'][0]),a)
        self.assertEqual(len({i['label'] for i in groups[0]['inputs']}),2)
        before=snapshot(root);isolate(root,[a]);self.assertFalse(root.kids[0].kids[1].enabled)
        restore(before);self.assertTrue(root.kids[0].kids[1].enabled)

if __name__=='__main__':unittest.main()
