"""Encode locally with bounded pipe waits, then publish a validated MP4."""
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from c3capture.friendly_errors import UserError


def _process_options(cwd):
    options={'cwd':str(cwd),'creationflags':getattr(subprocess,'CREATE_NO_WINDOW',0)}
    return options


class VideoWriter:
    def __init__(self,output,fps,width,height,ffmpeg=None,on_wait=None,pipe_timeout=20,keep_diagnostics=False):
        self.keep_diagnostics=keep_diagnostics
        self.output=Path(output).absolute()
        if self.output.exists():raise FileExistsError(self.output)
        if fps<=0 or min(width,height)<=0 or width%2 or height%2:
            raise ValueError('fps must be positive; dimensions must be positive even integers')
        executable=ffmpeg or shutil.which('ffmpeg')
        if not executable:raise UserError('FFmpegが見つかりません。FFmpegとffprobeを同じフォルダに置き、PATHに追加してください。')
        self.ffmpeg=str(Path(executable).absolute())
        self.output.parent.mkdir(parents=True,exist_ok=True)
        self.local_dir=Path(tempfile.mkdtemp(prefix='cc-video-'))
        self.local_video=self.local_dir/'video.mp4'
        self.local_log=self.local_dir/'ffmpeg.log'
        self.log=self.local_log.open('wb')
        self.count=0
        self.on_wait=on_wait
        self.pipe_timeout=pipe_timeout
        self.pending=queue.Queue(maxsize=2)
        self.error=None
        self.closed=False
        self.proc=subprocess.Popen([
            self.ffmpeg,'-hide_banner','-loglevel','error','-nostdin','-n',
            '-f','image2pipe','-framerate',str(fps),'-vcodec','png','-i','pipe:0',
            '-an','-vf',f'scale={width}:{height}:force_original_aspect_ratio=decrease,'
            f'pad={width}:{height}:(ow-iw)/2:(oh-ih)/2',
            '-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart',
            str(self.local_video)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
            stderr=self.log,**_process_options(self.local_dir))
        self.thread=threading.Thread(target=self._feed,name='cc-ffmpeg-feed',daemon=True)
        self.thread.start()

    def _feed(self):
        try:
            while True:
                data=self.pending.get()
                if data is None:break
                self.proc.stdin.write(data)
            self.proc.stdin.close()
        except BaseException as error:
            self.error=error

    def _enqueue(self,data,pump):
        deadline=time.monotonic()+self.pipe_timeout
        while True:
            if self.error is not None or self.proc.poll() is not None:
                raise RuntimeError('FFmpeg stopped accepting frames. Local log: '+str(self.local_log)) from self.error
            try:
                self.pending.put(data,timeout=0.05)
                return
            except queue.Full:
                if pump and self.on_wait:self.on_wait()
                if time.monotonic()>=deadline:
                    self.abort()
                    raise TimeoutError('FFmpeg did not accept frames within '+str(self.pipe_timeout)+
                                       ' seconds. Local log: '+str(self.local_log))

    def write(self,png):
        if self.closed:raise RuntimeError('Writer is closed')
        self._enqueue(png,True)
        self.count+=1

    def close(self):
        if not self.count:raise RuntimeError('No frames were rendered')
        self._enqueue(None,False)
        self.thread.join(timeout=self.pipe_timeout)
        if self.thread.is_alive():
            self.abort()
            raise TimeoutError('FFmpeg input did not finish. Local files: '+str(self.local_dir))
        if self.error is not None:
            self.abort()
            raise RuntimeError('FFmpeg input failed. Local log: '+str(self.local_log)) from self.error
        try:
            code=self.proc.wait(timeout=120)
        except subprocess.TimeoutExpired:
            self.abort()
            raise TimeoutError('FFmpeg encoding timed out. Local files: '+str(self.local_dir))
        self.log.close();self.closed=True
        if code:raise RuntimeError('Encoding failed. Local log: '+str(self.local_log))
        report=verify(self.local_video,self.count,self.ffmpeg)
        # All network filesystem work happens after encoding, on the caller's worker thread.
        partial=self.output.with_name(self.output.name+'.part')
        if self.output.exists():
            raise FileExistsError(self.output)
        if partial.exists():
            raise FileExistsError(partial)
        try:
            with self.local_video.open('rb') as source,partial.open('xb') as dest:
                shutil.copyfileobj(source,dest,1024*1024)
            # Windows rename refuses replacement; other platforms use an exclusive link.
            if os.name=='nt':os.rename(partial,self.output)
            else:
                os.link(partial,self.output)
                partial.unlink()
            if self.keep_diagnostics:
                Path(str(self.output)+'.verified.json').write_text(json.dumps(report,indent=2))
                shutil.copyfile(self.local_log,str(self.output)+'.ffmpeg.log')
        except BaseException as error:
            raise RuntimeError('Could not publish the video. Validated local video retained at: '+
                               str(self.local_video)) from error
        shutil.rmtree(self.local_dir)
        return report

    def abort(self):
        if self.proc.poll() is None:
            self.proc.kill()
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:pass
        try:self.pending.put_nowait(None)
        except queue.Full:pass
        self.thread.join(timeout=2)
        if not self.log.closed:self.log.close()
        self.closed=True
        # Preserve local diagnostics; never wait on a network share during cancellation.


def verify(path,expected_frames=None,ffmpeg=None):
    ffmpeg=ffmpeg or shutil.which('ffmpeg')
    if not ffmpeg:raise UserError('FFmpegが見つかりません。FFmpegとffprobeを同じフォルダに置き、PATHに追加してください。')
    probe=Path(ffmpeg).with_name('ffprobe.exe' if Path(ffmpeg).suffix.lower()=='.exe' else 'ffprobe')
    if not probe.is_file():raise UserError('ffprobeが見つかりません。FFmpegと同じフォルダにあることを確認してください。')
    options=_process_options(tempfile.gettempdir())
    result=subprocess.run([str(probe),'-v','error','-count_frames','-select_streams','v:0',
        '-show_entries','stream=codec_name,pix_fmt,width,height,nb_read_frames,r_frame_rate:format=duration',
        '-of','json',str(Path(path).absolute())],check=True,capture_output=True,text=True,timeout=120,**options)
    report=json.loads(result.stdout)
    if expected_frames is not None and int(report['streams'][0]['nb_read_frames'])!=expected_frames:
        raise RuntimeError('Frame count mismatch')
    subprocess.run([str(ffmpeg),'-v','error','-xerror','-i',str(Path(path).absolute()),'-f','null','-'],
                   check=True,capture_output=True,timeout=120,**options)
    Path(str(path)+'.verified.json').write_text(json.dumps(report,indent=2))
    return report
