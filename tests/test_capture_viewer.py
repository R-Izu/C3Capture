"""Headless Qt checks for shared timing and persistence from editable controls."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import copy,json,tempfile,unittest
from pathlib import Path
from PyQt5.QtWidgets import QApplication
from capture_viewer import CaptureViewer
from c3capture import camera_plan

app=QApplication.instance() or QApplication([])

class ViewerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'preset.json'
        origin=Path(__file__).resolve().parents[1]/'automation'/'job.example.json'
        cfg=json.loads(origin.read_text(encoding='utf-8-sig'))
        for group in cfg['groups']:
            for item in group['inputs']:
                path=Path(self.temp.name)/Path(item['path']).name
                path.touch()
                item['path']=str(path)
        cfg['groups']=cfg['groups'][:1]
        other=copy.deepcopy(cfg['groups'][0]);other['name']='second_group'
        other['rotations']=[{'axis':'z','degrees':90,'seconds':1}]
        cfg['groups'].append(other)
        self.path.write_text(json.dumps(cfg))
        self.viewer=CaptureViewer(self.path)
    def tearDown(self):
        self.viewer.close();self.temp.cleanup()
    def test_advanced_controls_hidden_without_losing_values(self):
        self.assertTrue(self.viewer.advanced.isHidden())
        self.viewer.advanced_toggle.setChecked(True)
        self.assertFalse(self.viewer.advanced.isHidden())
        self.viewer.margin.setValue(1.35)
        self.viewer.loop.setChecked(False)
        self.viewer.advanced_toggle.setChecked(False)
        self.assertTrue(self.viewer.advanced.isHidden())
        self.assertEqual(self.viewer.current_config()['margin'],1.35)
        self.assertFalse(self.viewer.current_config()['loop'])

    def test_shared_duration_and_save_roundtrip(self):
        self.viewer.rotations.item(0,2).setText('12')
        cfg=self.viewer.current_config()
        groups=camera_plan.validate_config(cfg,self.path)
        self.assertEqual(groups[0]['path']['frames'],groups[1]['path']['frames'])
        self.assertEqual(groups[0]['path']['interval_seconds'],19)
        self.assertTrue(self.viewer.save_config())
        reloaded=CaptureViewer(self.path)
        self.assertEqual(reloaded.current_config()['rotations'][0]['seconds'],12)
        reloaded.close()
    def test_reorder_and_arbitrary_reverse_axis(self):
        self.viewer.rotations.selectRow(0);self.viewer.move_rotation(1)
        self.assertEqual(self.viewer.current_config()['rotations'][1]['axis'],'x')
        self.viewer.add_rotation(['0,1,1',-180,5,'一定'])
        segment=self.viewer.current_config()['rotations'][-1]
        self.assertEqual(segment['axis'],[0,1,1])
        self.assertEqual(segment['degrees'],-180)
        self.assertEqual(segment['easing'],'linear')
    def test_group_checkbox_excludes_whole_group(self):
        from PyQt5.QtCore import Qt
        self.viewer.tree.topLevelItem(0).setCheckState(0,Qt.Unchecked)
        cfg=self.viewer.current_config()
        self.assertEqual(len(cfg['groups']),1)
        self.assertEqual(cfg['groups'][0]['name'],'second_group')

    def test_individual_selection_and_select_all(self):
        from PyQt5.QtCore import Qt
        self.viewer.tree.topLevelItem(0).child(0).setCheckState(0,Qt.Unchecked)
        self.assertEqual(len(self.viewer.current_config()['groups'][0]['inputs']),2)
        self.viewer.select_all(True)
        self.assertEqual(len(self.viewer.current_config()['groups'][0]['inputs']),3)

    def test_scene_references_survive_save_without_source_files(self):
        cfg=self.viewer.current_config()
        cfg['groups'][0]['inputs']=[{'label':r,'scene_path':['category','sample',r],'object_id':10+i}
                                   for i,r in enumerate(['input','pred','gt'])]
        self.path.write_text(json.dumps(cfg))
        self.viewer.load_config(self.path)
        saved=self.viewer.current_config()
        self.assertEqual(saved['groups'][0]['inputs'][0]['scene_path'],['category','sample','input'])
        self.assertTrue(self.viewer.save_config())
        self.assertIn('scene_path',json.loads(self.path.read_text())['groups'][0]['inputs'][0])

    def test_invalid_axis_and_odd_resolution_are_rejected(self):
        self.viewer.rotations.item(0,0).setText('0,0,0')
        with self.assertRaises(ValueError):self.viewer.current_config()
        self.viewer.rotations.item(0,0).setText('x')
        self.viewer.width.setValue(1279)
        with self.assertRaises(ValueError):self.viewer.current_config()

if __name__=='__main__':unittest.main()
