"""Regression: an encoder that never reads must time out without blocking UI callbacks."""
import io,threading,time,unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from c3capture.video import VideoWriter

class StalledProcess:
    def __init__(self,*args,**kwargs):
        self.event=threading.Event();self.killed=False;self.stdin=self
        self.options=kwargs;self.args=args
    def write(self,data):
        self.event.wait(5)
        raise BrokenPipeError('stalled encoder was killed')
    def close(self):pass
    def poll(self):return -1 if self.killed else None
    def kill(self):self.killed=True;self.event.set()
    def wait(self,timeout=None):return -1

class EncoderTimeoutTests(unittest.TestCase):
    def test_timeout_kills_only_encoder_and_pumps_ui(self):
        callbacks=[]
        with TemporaryDirectory() as tmp,patch('c3capture.video.subprocess.Popen',StalledProcess):
            writer=VideoWriter(Path(tmp)/'out.mp4',30,1280,720,ffmpeg='fake_ffmpeg.exe',
                               on_wait=lambda:callbacks.append(True),pipe_timeout=0.2)
            started=time.monotonic()
            try:
                with self.assertRaises(TimeoutError):
                    for _ in range(8):writer.write(b'x'*10000)
                self.assertTrue(writer.proc.killed)
                self.assertTrue(callbacks)
                self.assertLess(time.monotonic()-started,2)
                self.assertNotEqual(Path(writer.proc.options['cwd']),Path(tmp))
            finally:
                writer.abort()
                import shutil
                shutil.rmtree(writer.local_dir)

if __name__=='__main__':unittest.main()
