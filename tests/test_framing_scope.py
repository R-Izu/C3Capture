import unittest
from c3capture.camera_plan import framing_inputs,fit_sphere

class FramingTests(unittest.TestCase):
    def test_scope_membership_uses_hierarchy_and_selected_inputs(self):
        groups=[dict(name=n,scene_group_path=p,inputs=[{'label':n}]) for n,p in
                [('a',['one','sample']),('b',['one','other']),('c',['two','sample'])]]
        g=groups[0];item=g['inputs'][0]
        for scope,count in [('cloud',1),('group',1),('ancestor',2),('all',3)]:
            g['framing_scope']=scope
            self.assertEqual(len(framing_inputs(groups,g,item)),count)
        g.update(framing_scope='ancestor',framing_depth=3)
        with self.assertRaises(ValueError):framing_inputs(groups,g,item)
    def test_sphere_covers_any_rotation(self):
        fit=fit_sphere([[-10,-2,-1],[20,3,5]],640,360,1.12)
        self.assertGreater(fit['world_height'],2*fit['radius'])

if __name__=='__main__':unittest.main()
