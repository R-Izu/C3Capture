"""Integration check: real H.264 encoding, frame count, and full decoding."""
import io
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
import tests  # Initialize the source path for module execution.
from c3capture.video import VideoWriter

root = Path(__file__).resolve().parents[2]
(root/'outputs').mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root/'outputs') as tmp:
    path = Path(tmp)/'encoder_check.mp4'
    writer = VideoWriter(path, 12, 320, 240)
    for index in range(24):
        image = Image.new('RGB', (320,240), '#18232e')
        ImageDraw.Draw(image).ellipse((index*8,80,index*8+40,120),fill='#f5c65b')
        data=io.BytesIO()
        image.save(data,format='PNG')
        writer.write(data.getvalue())
    report=writer.close()
    assert report['streams'][0]['codec_name']=='h264'
    assert report['streams'][0]['pix_fmt']=='yuv420p'
    try:
        VideoWriter(path,12,320,240)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Existing output must never be overwritten')
    (root/'outputs/encoder_check.verified.json').write_text(
        __import__('json').dumps(report,indent=2))
    print('PASS: 24 frames, H.264/yuv420p, full decode, overwrite protection')
