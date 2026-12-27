"""单机渲染导演小样。完整视频经解码检查后才可放进样片室；中间文件只放工作目录。"""
import argparse
import importlib
import json
import os
from pathlib import Path
import subprocess
import time
import wave
from dataclasses import dataclass

for library in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[library] = "1"

import cv2
import numpy as np
from PIL import Image
from studio import Studio, W, H

cv2.setNumThreads(1)
FPS, RATE = 30, 48000
FFMPEG = os.environ.get('FFMPEG', 'ffmpeg')


@dataclass(frozen=True)
class Cut:
    version: str
    title: str
    reveal: float
    duration: float
    fps: int = FPS


CUTS = {
    "glaze": Cut("20.1", "釉里行舟", 5.9, 9.2),
    "skiff": Cut("20.2", "穿柳泊席", 5.8, 9.4),
    "wind": Cut("20.3", "推窗走牌", 5.7, 8.8),
    "broth": Cut("20.4", "一勺金澜", 5.7, 9.0),
    "sunfish": Cut("20.5", "瓷匙捞日", 6.5, 9.5),
}


PAIR = {
    "return_glaze": Cut("21.1", "滑釉归桌", 5.45, 9., 60),
    "through_window": Cut("21.2", "借桥穿窗", 5.45, 9., 60),
}
EDITIONS = CUTS | PAIR


def validate_frame(im):
    if not isinstance(im, Image.Image) or im.size != (W,H) or im.mode != 'RGB':
        raise ValueError(f"应输出 {W}×{H} 的 RGB PIL 画面，收到 {im!r}")


def stereo(samples, seconds):
    data = np.asarray(samples)
    if data.shape != (round(seconds*RATE), 2) or not np.isfinite(data).all():
        raise ValueError(f"无效的立体声样本：{data.shape}")
    if np.max(np.abs(data)) > 1.0001:
        raise ValueError("拟音输出削波")
    return (np.clip(data,-1,1)*32767).round().astype('<i2').tobytes()


def film(name, folder, preview):
    if name in PAIR:
        from functools import partial
        from glaze_pair import camera, exposure
        render = partial(exposure, camera(name))
    else:
        render = importlib.import_module(name).render
    studio, cut = Studio(), EDITIONS[name]
    if preview:
        panel = Image.new('RGB',(6*162,2*360))
        for i,t in enumerate([.0,.87,1.72,2.7,3.48,4.23,4.95,cut.reveal-.34,
                              cut.reveal,cut.reveal+.24,cut.reveal+.81,cut.duration-.1]):
            im = render(t,studio)
            validate_frame(im)
            panel.paste(im.resize((162,360), Image.Resampling.LANCZOS), (i%6*162,i//6*360))
        panel.save(folder/(name+'-look.jpg'), quality=87)
        return

    encode(name,folder,cut,lambda i: render(i/cut.fps,studio))


def encode(name,folder,cut,fetch):
    """按绝对帧取样。二、三维机位共用帧率、色域与文件命名。"""
    count = round(cut.duration*cut.fps)
    path = folder/(name+'.video.mp4')
    cmd = [FFMPEG, '-loglevel','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24',
           '-video_size',f'{W}x{H}','-framerate',str(cut.fps),'-i','pipe:0','-an',
           '-c:v','libx264','-crf','15','-threads','3','-pix_fmt','yuv420p','-g',str(cut.fps),
           '-vf','scale=out_color_matrix=bt709','-color_primaries','bt709','-colorspace','bt709',
           '-color_trc','bt709','-preset','fast',str(path)]
    begin = time.monotonic()
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as encoder:
        try:
            for frame in range(count):
                image = fetch(frame)
                validate_frame(image)
                encoder.stdin.write(image.tobytes())
                if frame%cut.fps == 0:
                    print(name,frame,count,round(time.monotonic()-begin,2),flush=True)
        finally:
            encoder.stdin.close()
    if encoder.returncode:
        raise RuntimeError('视频编码失败')
    print(name,'video complete',count,flush=True)


def mix(name, folder):
    from foley import sound
    cut = EDITIONS[name]
    mux(name,folder,cut,sound(name,RATE))


def mux(name,folder,cut,samples):
    pcm = stereo(samples,cut.duration)
    wav = folder/(name+'.wav')
    with wave.open(str(wav),'wb') as stream:
        stream.setparams((2,2,RATE,0,'NONE',''))
        stream.writeframes(pcm)
    target = folder/f'V{cut.version}-{cut.title}.mp4'
    subprocess.run([FFMPEG,'-nostdin','-loglevel','error','-y','-i',str(folder/(name+'.video.mp4')),
                    '-i',str(wav),'-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac',
                    '-b:a','192k','-metadata','title='+cut.title,'-movflags','+faststart',str(target)],
                   check=True)
    streams = json.loads(subprocess.check_output([os.getenv("FFPROBE","ffprobe"),'-v','error',
        '-show_streams','-of','json',str(target)]))['streams']
    v, a = streams
    assert (v['codec_name'],v['width'],v['height'],v['avg_frame_rate']) == ('h264',W,H,f'{cut.fps}/1')
    assert int(v['nb_frames'])==round(cut.duration*cut.fps) and a['codec_name']=='aac' and a['channels']==2
    assert abs(float(v['duration'])-float(a['duration'])) < .035
    cap=cv2.VideoCapture(str(target))
    steps=[]
    last=None
    checks = [0, .85, 1.58, 2.32, 3.12, 4.28, cut.reveal-.56, cut.reveal-.09,
              cut.reveal+.15,cut.reveal+.4,cut.reveal+1.03,cut.duration-.12]
    checks = [round(t*cut.fps) for t in checks]
    contact = Image.new("RGB",(6*180,800))
    i=0
    while True:
        ok, bgr = cap.read()
        if not ok:break
        if i in checks:
            k = checks.index(i)
            rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            contact.paste(Image.fromarray(rgb).resize((180,400),Image.Resampling.LANCZOS),(180*(k%6),400*(k//6)))
        tiny=cv2.resize(bgr,(90,200),interpolation=cv2.INTER_AREA)
        if last is not None: steps.append(float(cv2.absdiff(tiny,last).mean()))
        last=tiny
        i+=1
    cap.release()
    assert i==round(cut.duration*cut.fps)
    contact.save(folder/(name+'-cut.jpg'),quality=88)
    print(name, i,'frames; max step at',int(np.argmax(steps))+1,'; pixel delta',round(max(steps),2),
          'median',round(float(np.median(steps)),2),'bytes',target.stat().st_size)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('name',choices=EDITIONS)
    ap.add_argument('destination',type=Path)
    ap.add_argument('--step',choices=['look','film','mix','all'],default='all')
    args=ap.parse_args()
    args.destination.mkdir(exist_ok=True,parents=True)
    if args.step!='mix':
        film(args.name,args.destination,args.step=='look')
    if args.step in ('mix','all'):
        mix(args.name,args.destination)
