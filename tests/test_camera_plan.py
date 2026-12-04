"""Camera invariants: closure, rotations, bounding coverage and input validation."""
import copy
import itertools
import json
import math
import unittest
from pathlib import Path
from c3capture.camera_plan import build_path, rotate, fit_sphere, validate_config, safe_name


class CameraPlanTests(unittest.TestCase):
    def settings(self, **changes):
        value={'fps':30,'loop':True,'loop_close_seconds':2,
               'initial_view':{'yaw':0,'pitch':25},
               'rotations':[{'axis':'x','degrees':360,'seconds':3},
                            {'axis':'y','degrees':360,'seconds':3},
                            {'axis':[1,1,1],'degrees':120,'seconds':2}]}
        value.update(changes)
        return value

    def test_closed_continuous_orthonormal_path(self):
        path=build_path(self.settings())
        self.assertEqual(path['closing_frames'],60)
        self.assertEqual(len(path['frames']),301)
        self.assertEqual(path['frames'][0],path['frames'][-1])
        for frame in path['frames']:
            f,u=frame['forward'],frame['up']
            self.assertAlmostEqual(sum(x*x for x in f),1)
            self.assertAlmostEqual(sum(x*x for x in u),1)
            self.assertAlmostEqual(sum(x*y for x,y in zip(f,u)),0)
        for a,b in zip(path['frames'],path['frames'][1:]):
            self.assertLess(math.dist(a['forward'],b['forward']),0.12)

    def test_full_turn_does_not_collapse_to_static_view(self):
        path=build_path(self.settings(rotations=[{'axis':'x','degrees':360,'seconds':2}]))
        self.assertEqual(path['closing_frames'],0)
        self.assertEqual(len(path['frames']),61)
        self.assertGreater(math.dist(path['frames'][0]['up'],path['frames'][30]['up']),1)
        self.assertEqual(path['frames'][0],path['frames'][-1])

    def test_axis_sign_and_open_path(self):
        a=build_path(self.settings(loop=False,initial_view={'yaw':0,'pitch':0},
                                  rotations=[{'axis':'z','degrees':90,'seconds':1}]))
        self.assertAlmostEqual(a['frames'][-1]['forward'][0],0)
        self.assertAlmostEqual(a['frames'][-1]['forward'][1],-1)
        self.assertNotEqual(a['frames'][0],a['frames'][-1])

    def test_all_bbox_corners_fit_during_every_rotation(self):
        bounds=([-4,-1,-8],[5,6,2])
        for width,height in [(1920,1080),(1080,1920),(800,800)]:
            fit=fit_sphere(bounds,width,height,1.12)
            for frame in build_path(self.settings())['frames']:
                f,u=frame['forward'],frame['up']
                right=(f[1]*u[2]-f[2]*u[1],f[2]*u[0]-f[0]*u[2],f[0]*u[1]-f[1]*u[0])
                for corner in itertools.product(*zip(*bounds)):
                    p=[v-c for v,c in zip(corner,fit['center'])]
                    self.assertLess(abs(sum(x*y for x,y in zip(p,right))),fit['world_width']/2)
                    self.assertLess(abs(sum(x*y for x,y in zip(p,u))),fit['world_height']/2)

    def test_group_overrides_and_independent_centers(self):
        path=Path(__file__).resolve().parents[1]/'automation'/'job.example.json'
        cfg=json.loads(path.read_text(encoding='utf-8-sig'))
        if len(cfg['groups'])<2:
            other=copy.deepcopy(cfg['groups'][0]);other['name']='second_group';cfg['groups'].append(other)
        cfg['groups'][1]['width']=1920
        for group in cfg['groups']:
            for item in group['inputs']:
                item.pop('path', None)
                item['scene_path'] = [group['name'], item['label']]
        groups=validate_config(cfg,path)
        self.assertEqual(groups[0]['width'],1280)
        self.assertEqual(groups[1]['width'],1920)
        self.assertEqual(fit_sphere(([19,-9,3],[22,-7,5]),800,600,1.1)['center'],(20.5,-8,4))

    def test_invalid_parameters_fail_before_render(self):
        for axis in [(0,0,0),[1,2],'bad']:
            with self.assertRaises(ValueError):
                build_path(self.settings(rotations=[{'axis':axis,'degrees':90,'seconds':1}]))
        with self.assertRaises(ValueError):
            build_path(self.settings(loop_close_seconds=0))
        for name in ['../x','A/B','CON','x:bad','x.']:
            with self.assertRaises(ValueError):
                safe_name(name)
        path=Path(__file__).resolve().parents[1]/'automation'/'job.example.json'
        cfg=json.loads(path.read_text(encoding='utf-8-sig'))
        for width in [0,1279,True]:
            changed=copy.deepcopy(cfg)
            changed['width']=width
            with self.assertRaises(ValueError):
                validate_config(changed,path)


if __name__=='__main__':
    unittest.main()
