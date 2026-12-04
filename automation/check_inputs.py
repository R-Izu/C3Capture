"""Run with launch.py --script to check input loading using real CloudCompare."""
import json
from pathlib import Path
import pycc

root = Path(__file__).resolve().parent.parent
cfg_path = root / 'automation' / 'job.json'
cfg = json.loads(cfg_path.read_text())
cc = pycc.GetCmdLineInstance()
report = []
for item in [i for g in cfg['groups'] for i in g['inputs']]:
    path = (cfg_path.parent / item['path']).resolve()
    opts = pycc.ccCommandLineInterface.GlobalShiftOptions()
    success = cc.importFile(str(path), opts)
    report.append({'path': str(path), 'loaded': success})
    if not success:
        raise RuntimeError('Failed to load: ' + str(path))
(root / 'outputs' / 'input_check.json').write_text(json.dumps(report, indent=2))
