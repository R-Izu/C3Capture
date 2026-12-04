"""Attach the capture viewer to the scene already open in CloudCompare."""
import importlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
if str(HERE) not in sys.path:sys.path.insert(0,str(HERE))
from c3capture.config_files import ensure_config
import pycc,capture_viewer
from c3capture import scene_groups,camera_plan
importlib.reload(scene_groups);importlib.reload(camera_plan);importlib.reload(capture_viewer)
cc=pycc.GetGUIInstance()
if cc is None:raise RuntimeError('Run within the currently open CloudCompare GUI')
groups,warnings=scene_groups.discover(cc.dbRootObject())
if not groups:raise ValueError('No point clouds found in the scene')
ensure_config(HERE/'job.json')
HERE.parent.joinpath('outputs').mkdir(exist_ok=True)
config_path=HERE/'job_scene.json'
base=config_path if config_path.exists() else HERE/'job.json'
config=json.loads(base.read_text(encoding='utf-8-sig'))
config['groups']=groups
config['output_dir']='../outputs/current_scene'
config_path.write_text(json.dumps(config,indent=2,ensure_ascii=False),encoding='utf-8')
inventory={'groups':groups,'warnings':warnings,'count':len(groups),'clouds':sum(len(g['inputs']) for g in groups),
           'tree':[{'id':node.getUniqueID(),'path':list(path),'enabled':node.isEnabled(),'visible':node.isVisible()} for node,path in scene_groups.walk(cc.dbRootObject())]}
HERE.parent.joinpath('outputs/current_scene_inventory.json').write_text(json.dumps(inventory,indent=2,ensure_ascii=False),encoding='utf-8')
viewer=capture_viewer.show_viewer(config_path,import_scene=True)
print('Capture viewer: '+str(len(groups))+' groups / '+str(inventory['clouds'])+' clouds')
