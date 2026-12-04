"""Check that bootstrapping never overwrites local settings."""
import json
import tempfile
import unittest
from pathlib import Path
from c3capture.config_files import ensure_config

class ConfigFilesTests(unittest.TestCase):
    def test_bootstrap_example_and_preserve_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'nested'/'job.json'
            ensure_config(path)
            cfg=json.loads(path.read_text())
            self.assertIsNone(cfg['ffmpeg'])
            self.assertEqual(len(cfg['groups']),2)
            path.write_text('{"local_setting":"keep"}')
            ensure_config(path)
            self.assertEqual(json.loads(path.read_text()),{'local_setting':'keep'})

if __name__=='__main__':unittest.main()
