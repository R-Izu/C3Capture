import tempfile,unittest
from pathlib import Path
from c3capture.output_layout import output_paths

class OutputTests(unittest.TestCase):
    def test_nested_path_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            groups=[{'name':'flattened','scene_group_path':['category','sample'],'inputs':[{'label':'scan'}]}]
            path=output_paths(tmp,groups)[('flattened','scan')]
            self.assertEqual(path.relative_to(Path(tmp).resolve()).as_posix(),'category/sample/scan.mp4')
            path.parent.mkdir(parents=True);path.touch()
            with self.assertRaises(FileExistsError):output_paths(tmp,groups)
    def test_sanitized_names_cannot_collide(self):
        groups=[{'name':'g','inputs':[{'label':'a?'},{'label':'a*'}]}]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):output_paths(tmp,groups)

if __name__=='__main__':unittest.main()
