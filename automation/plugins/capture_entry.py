"""Dedicated plugin entry for the capture viewer."""
import sys
from pathlib import Path
folder=str(Path(__file__).resolve().parent.parent)
if folder not in sys.path:
    sys.path.insert(0,folder)
from capture_plugin import CapturePlugin
