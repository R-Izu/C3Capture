"""Private output-location preferences, separate from shareable presets."""
from pathlib import Path

def preferences():
    from PyQt5.QtCore import QSettings
    settings = QSettings('C3Capture', 'Capture')
    if not settings.contains('last_output_dir'):
        legacy = QSettings('ClaudeCompare', 'Capture')
        previous = legacy.value('last_output_dir', '', type=str)
        if previous:
            settings.setValue('last_output_dir', previous)
    return settings

def picker_start(current,last,base):
    candidates=[]
    for value in (current,last):
        if not value:continue
        path=Path(value).expanduser()
        if not path.is_absolute():path=Path(base)/path
        candidates.append(path)
        if path.is_dir():return str(path.resolve())
    for path in candidates:
        for parent in path.parents:
            if parent.is_dir():return str(parent.resolve())
    return str(Path(base).resolve() if Path(base).is_dir() else Path.home())
