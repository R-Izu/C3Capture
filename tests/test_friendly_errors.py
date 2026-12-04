import tempfile
import unittest
from pathlib import Path

from c3capture.friendly_errors import describe_error
from c3capture.output_layout import output_paths


class FriendlyErrorTests(unittest.TestCase):
    def test_preflight_distinguishes_video_from_partial(self):
        groups = [{'name': 'sample', 'inputs': [{'label': 'scan'}]}]
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder) / 'sample'
            parent.mkdir()
            for name, expected in [('scan.mp4', '同名'), ('scan.mp4.part', '作業ファイル')]:
                with self.subTest(name=name):
                    existing = parent / name
                    existing.write_bytes(b'keep')
                    with self.assertRaises(FileExistsError) as raised:
                        output_paths(folder, groups)
                    self.assertIn(expected, describe_error(raised.exception, '撮影'))
                    self.assertEqual(existing.read_bytes(), b'keep')
                    existing.unlink()

    def test_unknown_exception_names_operation_and_points_to_details(self):
        message = describe_error(RuntimeError('internal failure'), 'プレビュー')
        self.assertIn('プレビュー', message)
        self.assertIn('詳細を表示', message)
        self.assertNotIn('internal failure', message)
