import tempfile,unittest
from pathlib import Path
from c3capture.directory_input import directory_groups

class DirectoryTests(unittest.TestCase):
    def test_preserves_nested_names_without_roles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in ['category/sample/scan.ply','category/sample/scan.xyz','other/single/custom.PLY','ignore.md']:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.touch()
            groups=directory_groups(root)
            self.assertEqual(groups[0]['scene_group_path'],['category','sample'])
            self.assertEqual([i['label'] for i in groups[0]['inputs']],['scan','scan.xyz'])
            self.assertEqual(len(groups),2)
    def test_empty_directory_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):directory_groups(tmp)

if __name__=='__main__':unittest.main()
