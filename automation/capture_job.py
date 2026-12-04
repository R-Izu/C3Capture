"""Run from CloudCompare Python Plugin > File Runner; settings: job.json."""
import shutil
import hashlib
import importlib
import json
import sys
import tempfile
import time
import traceback
from datetime import datetime
from pathlib import Path
from c3capture.friendly_errors import UserError

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0,str(HERE))
from c3capture import camera_plan
from c3capture import video
from c3capture import scene_groups
from c3capture.output_layout import output_paths
importlib.reload(camera_plan)
importlib.reload(video)


def _children(root):
    return [root.getChild(i) for i in range(root.getChildrenNumber())]


def _enable_only(root, objects):
    scene_groups.isolate(root,objects)
    scene_groups.clear_selection(root)


def _load_member(cc,item,name):
    import pycc
    root=cc.dbRootObject()
    if 'scene_path' in item:
        return scene_groups.resolve(root,item)
    obj=next((node for node,_ in scene_groups.walk(root)
              if node.getMetaData('codex.capture.source')==item['path']),None)
    if obj is None:
        params=pycc.FileIOFilter.LoadParameters()
        params.alwaysDisplayLoadDialog=False
        obj=cc.loadFile(item['path'],params)
        obj.setMetaData('codex.capture.source',item['path'])
        obj.setName(name+'/'+item['label'])
    return obj


def framing_bounds(cc,groups,group,member,w):
    objects=[_load_member(cc,item,group['name']) for item in camera_plan.framing_inputs(groups,group,member)]
    _enable_only(cc.dbRootObject(),objects)
    boxes=[obj.getDisplayBB_recursive(False,w) for obj in objects]
    if any(not box.isValid() for box in boxes):raise ValueError('Empty or invalid point cloud')
    return [[min(box.minCorner()[i] for box in boxes) for i in range(3)],
            [max(box.maxCorner()[i] for box in boxes) for i in range(3)]]


def _png_bytes(image, width, height):
    """Crop an actually rendered larger image; never upscale screenshots."""
    from PyQt5.QtCore import QBuffer, QIODevice
    if image.isNull() or image.width()<width or image.height()<height:
        raise RuntimeError('CloudCompare rendered fewer pixels than requested')
    cropped=image.copy((image.width()-width)//2,(image.height()-height)//2,width,height)
    buffer=QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not cropped.save(buffer,'PNG'):
        raise RuntimeError('PNG encoding failed')
    return bytes(buffer.data())


def _capture(config_path, cc, run_state):
    import pycc
    import cccorelib
    from PyQt5.QtCore import Qt
    from PyQt5.QtGui import QImage
    from PyQt5.QtWidgets import QProgressDialog, QApplication
    cfg_path=Path(config_path).resolve()
    config=json.loads(cfg_path.read_text(encoding='utf-8-sig'))
    groups=camera_plan.validate_config(config,cfg_path)
    out_root=Path(config['output_dir'])
    if not out_root.is_absolute():
        out_root=cfg_path.parent/out_root
    out_root.mkdir(parents=True,exist_ok=True)
    out=out_root.resolve()
    destinations=output_paths(out,groups)
    keep_diagnostics=config.get('keep_diagnostics',False)
    state_dir=(out/'.capture_diagnostics'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')) if keep_diagnostics else Path(tempfile.mkdtemp(prefix='cc-capture-state-'))
    state_dir.mkdir(parents=True,exist_ok=True)
    run_state['out']=state_dir
    manifest={'status':'running','config':config,'groups':[],'output_directory':str(out.absolute())}
    run_state['manifest']=manifest
    def checkpoint():
        (state_dir/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    checkpoint()
    print('Capture output: '+str(out),flush=True)
    total=sum(len(g['path']['frames'])*len(g['inputs']) for g in groups)
    progress=QProgressDialog('Loading groups','Cancel',0,total)
    run_state['progress']=progress
    progress.setWindowTitle('C³ — 点群撮影')
    progress.setWindowModality(Qt.ApplicationModal)
    progress.setMinimumDuration(0)
    progress.setAutoClose(False)
    progress.show()
    finished=0
    last_update=0
    def update(text,force=False):
        nonlocal last_update
        if force or time.monotonic()-last_update>0.15:
            progress.setLabelText(text+'\n'+str(out))
            progress.setValue(finished)
            QApplication.processEvents()
            last_update=time.monotonic()
        if progress.wasCanceled():
            raise RuntimeError('Capture cancelled; partial output: '+str(out))
    w=cc.getActiveGLWindow()
    root=cc.dbRootObject()
    w.setPerspectiveState(False,True)
    w.setPivotVisibility(pycc.ccGLWindowInterface.PIVOT_HIDE)
    w.setClippingPlanesEnabled(False)
    with tempfile.TemporaryDirectory(prefix='cc-capture-') as tmp:
        png=Path(tmp)/'frame.png'
        for group in groups:
            group_out=state_dir/group['name']
            group_out.mkdir(exist_ok=True)
            loaded=[]
            for item in group['inputs']:
                update(group['name']+': loading '+item['label'],True)
                obj=_load_member(cc,item,group['name'])
                loaded.append(obj)
            bounds=framing_bounds(cc,groups,group,group['inputs'][0],w)
            bbox=pycc.ccBBox(cccorelib.CCVector3(*bounds[0]),
                             cccorelib.CCVector3(*bounds[1]),True)
            width,height=group['width'],group['height']
            fit=camera_plan.fit_sphere(bounds,width,height,group['margin'])
            w.updateConstellationCenterAndZoom(bbox)
            w.setPointSize(group['point_size'])
            saved=pycc.cc2DViewportObject('Group camera')
            saved.setParameters(w.getViewportParameters())
            base=saved.getParameters()
            size=w.getScreenSize()
            if min(size.width(),size.height())<=0:
                raise UserError('CloudCompareの3D画面を表示してから撮影してください。')
            zoom=max(width/size.width(),height/size.height())*1.002
            if not w.renderToFile(str(png),zoom,True,False):
                raise RuntimeError('Render resolution calibration failed')
            calibration=QImage(str(png))
            if calibration.isNull():
                raise RuntimeError('Cannot read calibration image')
            rendered=(calibration.width(),calibration.height())
            if min(rendered[0]/width,rendered[1]/height)<1:
                raise UserError('指定の解像度で描画できません。幅と高さを下げて再試行してください。')
            desired_world_width=fit['world_per_pixel']*rendered[0]
            frames=group['path']['frames']
            report={'name':group['name'],'bounds':bounds,'fit':fit,
                    'resolution':[width,height],'render_resolution':rendered,
                    'frame_count':len(frames),'fps':group['fps'],
                    'interval_seconds':group['path']['interval_seconds'],
                    'video_seconds':group['path']['video_seconds'],
                    'closing_frames':group['path']['closing_frames'],'videos':[]}
            manifest['groups'].append(report)
            if keep_diagnostics:(group_out/'camera_path.json').write_text(json.dumps(group['path'],indent=2))
            checkpoint()
            for item,obj in zip(group['inputs'],loaded):
                bounds=framing_bounds(cc,groups,group,item,w)
                fit=camera_plan.fit_sphere(bounds,width,height,group['margin'])
                bbox=pycc.ccBBox(cccorelib.CCVector3(*bounds[0]),cccorelib.CCVector3(*bounds[1]),True)
                w.updateConstellationCenterAndZoom(bbox)
                saved.setParameters(w.getViewportParameters());base=saved.getParameters()
                desired_world_width=fit['world_per_pixel']*rendered[0]
                _enable_only(root,[obj])
                destination=destinations[(group['name'],item['label'])]
                destination.parent.mkdir(parents=True,exist_ok=True)
                writer=video.VideoWriter(destination,group['fps'],
                                         width,height,group.get('ffmpeg'),
                                         on_wait=lambda:update('動画エンコーダーの応答を待っています',True),keep_diagnostics=keep_diagnostics)
                first=None
                first_hash=None
                last_hash=None
                try:
                    for index,frame in enumerate(frames):
                        update(f'{group["name"]}/{item["label"]}: {index}/{len(frames)} frames')
                        if index==len(frames)-1 and group.get('loop',True):
                            data=first
                        else:
                            w.setViewportParameters(base)
                            w.setCustomView(cccorelib.CCVector3d(*frame['forward']),
                                            cccorelib.CCVector3d(*frame['up']),False)
                            w.setCameraFocalToFitWidth(desired_world_width)
                            cc.redrawAll()
                            if not w.renderToFile(str(png),zoom,True,False):
                                raise RuntimeError(f'Render failed at frame {index}')
                            image=QImage(str(png))
                            if (image.width(),image.height())!=rendered:
                                raise UserError('撮影中に3D画面のサイズが変わりました。画面サイズを固定して再試行してください。')
                            data=_png_bytes(image,width,height)
                        if index==0:
                            first=data
                            first_hash=hashlib.sha256(data).hexdigest()
                        if index==len(frames)-1:
                            last_hash=hashlib.sha256(data).hexdigest()
                        if group.get('save_stills',False) and index in group['path']['stills']:
                            still=destination.with_name(destination.stem+f'_view_{index:06d}.png')
                            with still.open('xb') as handle:handle.write(data)
                        writer.write(data)
                        finished+=1
                    update(group['name']+'/'+item['label']+': 動画の検証・保存中',True)
                    verification=pycc.RunInThread(writer.close)
                except BaseException:
                    writer.abort()
                    raise
                report['videos'].append({'label':item['label'],'verification':verification,
                    'first_source_sha256':first_hash,'last_source_sha256':last_hash,
                    'loop_source_frames_identical':first_hash==last_hash})
                checkpoint()
    manifest['status']='complete'
    checkpoint()
    (HERE/'last_capture_result.json').write_text(json.dumps({'output_directory':manifest['output_directory'],
        'groups':[]},indent=2,ensure_ascii=False),encoding='utf-8')
    if not keep_diagnostics:shutil.rmtree(state_dir)
    print('Capture complete: '+str(out),flush=True)
    return manifest


def capture(config_path):
    import pycc
    if getattr(pycc,'_codex_capture_running',False):
        raise RuntimeError('Capture is already running')
    cc=pycc.GetGUIInstance()
    if cc is None:
        raise RuntimeError('Run from the GUI Python File Runner')
    root=cc.dbRootObject()
    states=scene_groups.snapshot(root)
    selection=scene_groups.selection_snapshot(root)
    w=cc.getActiveGLWindow()
    saved=pycc.cc2DViewportObject('Camera before capture')
    saved.setParameters(w.getViewportParameters())
    pivot=w.getPivotVisibility()
    clipping=w.clippingPlanesEnabled()
    run_state={}
    pycc._codex_capture_running=True
    try:
        return _capture(config_path,cc,run_state)
    except BaseException:
        if 'out' in run_state:
            manifest=run_state['manifest']
            manifest['status']='failed'
            manifest['error']=traceback.format_exc()
            (run_state['out']/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False))
        if 'out' in run_state:print('Capture diagnostics retained: '+str(run_state['out']),flush=True)
        raise
    finally:
        try:
            original_ids={obj.getUniqueID() for obj,_,_ in states}
            for obj in _children(root):
                if obj.getUniqueID() not in original_ids and obj.hasMetaData('codex.capture.source'):
                    obj.setEnabled(True)
            scene_groups.restore(states)
            scene_groups.restore_selection(selection)
            w.setViewportParameters(saved.getParameters())
            w.setPivotVisibility(pivot)
            w.setClippingPlanesEnabled(clipping)
            if 'progress' in run_state:
                run_state['progress'].close()
            cc.redrawAll()
        finally:
            pycc._codex_capture_running=False


if __name__=='__main__':
    import capture_viewer
    importlib.reload(capture_viewer)
    capture_viewer.show_viewer(HERE/'job.json',import_scene=True)
