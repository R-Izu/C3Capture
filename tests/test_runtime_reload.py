"""Regression for a viewer reopened in an existing CloudCompare session."""
import sys
import types
import unittest
from unittest.mock import patch
from capture_viewer import load_capture_job


class RuntimeReloadTests(unittest.TestCase):
    def test_stale_processing_module_is_refreshed(self):
        stale=types.ModuleType('capture_job')
        self.assertFalse(hasattr(stale,'framing_bounds'))
        with patch.dict(sys.modules,{'capture_job':stale}):
            refreshed=load_capture_job()
            self.assertIs(refreshed,stale)
            self.assertTrue(callable(refreshed.framing_bounds))
            self.assertTrue(callable(refreshed.capture))


if __name__=='__main__':unittest.main()
