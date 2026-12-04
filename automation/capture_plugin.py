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
            capture_viewer.show_viewer(Path(__file__).parent/'job.json')
        except Exception:
            Path(__file__).parent.parent.joinpath('outputs/viewer_startup_error.txt').write_text(traceback.format_exc())


class CapturePlugin(pycc.PythonPluginInterface):
    def __init__(self):
        super().__init__()
        if os.environ.get('CC_CAPTURE_VIEWER')=='1':
            self.starter=_Starter()
            self.starter.requested.emit()

    def getActions(self):
        return [pycc.Action(name='点群撮影の設定',target=self.open)]

    def open(self):
        import capture_viewer
        capture_viewer.show_viewer(Path(__file__).parent/'job.json')
