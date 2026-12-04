"""CloudCompare PythonRuntime entry point for opening the capture viewer."""
import os
from pathlib import Path
import pycc
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot, Qt, QTimer
from PyQt5.QtWidgets import QApplication


class _Starter(QObject):
    requested=pyqtSignal()

    def __init__(self):
        super().__init__()
        self.moveToThread(QApplication.instance().thread())
        self.requested.connect(self.schedule,Qt.QueuedConnection)

    @pyqtSlot()
    def schedule(self):
        QTimer.singleShot(1500,self.open)

    def open(self):
        import traceback
        try:
            import capture_viewer
            config_path=Path(__file__).parent/'job.json'
            directory=os.environ.pop('CC_CAPTURE_INPUT_DIR',None)
            if directory:
                import json
                from c3capture.directory_input import directory_groups,load_directory_scene
                from c3capture.config_files import ensure_config
                config=json.loads(ensure_config(config_path).read_text(encoding='utf-8-sig'))
                config['groups']=load_directory_scene(pycc.GetGUIInstance(),directory_groups(directory))
                config_path=config_path.with_name('job_directory.json')
                config_path.write_text(json.dumps(config,indent=2,ensure_ascii=False),encoding='utf-8')
            capture_viewer.show_viewer(config_path)
        except Exception as error:
            Path(__file__).parent.parent.joinpath('outputs/viewer_startup_error.txt').write_text(traceback.format_exc())
            from c3capture.friendly_errors import show_error
            show_error(error, '点群の読み込み・設定画面の起動')


class CapturePlugin(pycc.PythonPluginInterface):
    def __init__(self):
        super().__init__()
        if os.environ.get('CC_CAPTURE_VIEWER')=='1':
            self.starter=_Starter()
            self.starter.requested.emit()

    def getActions(self):
        return [pycc.Action(name='C³ — 点群撮影の設定',target=self.open)]

    def open(self):
        import capture_viewer
        capture_viewer.show_viewer(Path(__file__).parent/'job.json')
