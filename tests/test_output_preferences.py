import tempfile,unittest
from pathlib import Path
from c3capture.output_preferences import picker_start

class PreferenceTests(unittest.TestCase):
    def test_relative_current_and_previous_location(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);current=base/'current';last=base/'previous'
            current.mkdir();last.mkdir()
            self.assertEqual(picker_start('current',str(last),base),str(current.resolve()))
            self.assertEqual(picker_start('missing',str(last),base),str(last.resolve()))
            self.assertEqual(picker_start('current/deleted/subfolder','',base),str(current.resolve()))

if __name__=='__main__':unittest.main()
