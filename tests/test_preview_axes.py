import unittest
from c3capture.preview_axes import project_axes
from c3capture.camera_plan import build_path

class AxisTests(unittest.TestCase):
    def test_world_axes_follow_camera(self):
        cfg={'fps':1,'initial_view':{'yaw':0,'pitch':0},'loop':False,
             'rotations':[{'axis':'z','degrees':90,'seconds':1}]}
        frames=build_path(cfg)['frames']
        a={v[0]:v[1:] for v in project_axes(frames[0])}
        b={v[0]:v[1:] for v in project_axes(frames[-1])}
        self.assertEqual(a['Y'][:2],(1.,-0.))
        self.assertEqual(a['Z'][:2],(0.,-1.))
        self.assertAlmostEqual(b['X'][0],-1.)
        self.assertNotEqual(a,b)

if __name__=='__main__':unittest.main()
