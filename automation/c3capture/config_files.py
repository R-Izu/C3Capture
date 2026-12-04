"""Bootstrap editable local settings without tracking user paths in Git."""
import json
from pathlib import Path


def ensure_config(path):
    path=Path(path)
    if path.exists():return path
    example=Path(__file__).resolve().parents[1]/'job.example.json'
    data=json.loads(example.read_text(encoding='utf-8-sig'))
    path.parent.mkdir(parents=True,exist_ok=True)
    try:
        with path.open('x',encoding='utf-8') as file:
            json.dump(data,file,indent=2,ensure_ascii=False)
    except FileExistsError:
        pass
    return path
