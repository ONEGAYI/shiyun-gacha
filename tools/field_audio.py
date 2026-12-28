"""审片用的实录剪辑与无损换轨。选段的录音者和授权见 art/audio/table/README.md。"""
import argparse
import json
from pathlib import Path
import subprocess
import wave

import numpy as np


RATE = 48000
ROOT = Path(__file__).resolve().parents[1] / 'art/audio/table'


def pcm(track):
    if not np.isfinite(track).all() or np.max(abs(track)) > 1:
        raise ValueError('请检查录音片段与拟音总线的峰值')
    return np.rint(track*32767).astype('<i2')


class Session:
    """以原录音里的接触点对画面，不把文件起始位置当成击点。"""

    def __init__(self, duration):
        self.bus = np.zeros((round(duration*RATE), 2))
        self.tapes = {}

    def read(self, name):
        if name not in self.tapes:
            with wave.open(str(ROOT/(name+'.wav')), 'rb') as f:
                if f.getnchannels() not in (1,2) or f.getsampwidth()!=2 or f.getframerate()!=RATE:
                    raise ValueError(f'{name} 应为 48 kHz PCM16 单声道或立体声')
                self.tapes[name] = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(
                    -1, f.getnchannels()).astype(float)
        return self.tapes[name]

    def play(self, name, cut, at, db, speed=1., pan=0., fade=(.006,.025)):
        start, contact, end = cut
        tape = self.read(name)
        if not 0 <= start <= contact < end <= len(tape)/RATE:
            raise ValueError(f'{name} 的切点超出素材')
        src = tape[round(start*RATE):round(end*RATE)]
        t = np.arange(0, len(src), speed)
        x = np.column_stack([np.interp(t, np.arange(len(src)), ch) for ch in src.T])
        i = round((at-(contact-start)/speed)*RATE)
        if i < 0 or i+len(x) > len(self.bus):
            raise ValueError(f'{name} 超出影片范围')
        elapsed = np.arange(len(x))/RATE
        envelope = np.minimum(elapsed/fade[0], elapsed[::-1]/fade[1])
        x *= np.sin(.5*np.pi*np.minimum(1.,envelope))[:,None]**2
        x *= 10**(db/20) / np.max(abs(x))
        if isinstance(pan,tuple):
            pan = np.linspace(*pan,len(x))
        self.bus[i:i+len(x),0] += x[:,0]*np.sqrt(1-pan)
        self.bus[i:i+len(x),1] += x[:,-1]*np.sqrt(1+pan)

    def reflect(self, start, end, taps):
        """取一份干声做左右反射；不把尾音递归反馈回去。"""
        i,j = round(start*RATE),round(end*RATE)
        dry = self.bus[i:j].copy()
        for n,(ms,amount) in enumerate(taps):
            delay = round(ms*RATE/1000)
            self.bus[i+delay:j+delay] += amount * (dry[:,::-1] if n%2==0 else dry)


def _probe(path):
    return json.loads(subprocess.check_output([
        'ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,start_time,duration,sample_rate,channels',
        '-of','json',path]))['streams']


def publish(version, width, height, fps, frames, stems):
    parser = argparse.ArgumentParser(description=f'{version} 实录审片，只使用输入片的画面')
    parser.add_argument('picture',type=Path)
    parser.add_argument('out',type=Path,help='尚不存在的新目录')
    args = parser.parse_args()
    video = next(x for x in _probe(args.picture) if x['codec_type']=='video')
    if (video['codec_name'], video['width'], video['height'], video['r_frame_rate'],
            int(video['nb_frames']), float(video['start_time']), float(video['duration'])) != (
            'h264',width,height,f'{fps}/1',frames,0.,frames/fps):
        raise ValueError(f'请使用 {width}×{height}、{fps} fps、{frames} 帧的原片')
    music, fx = stems()
    for track in (music,fx):
        if track.shape != (frames*RATE//fps, 2) or track.dtype != np.dtype('<i2'):
            raise ValueError('分轨与画面长度或 PCM 格式不符')
    total = music.astype(np.int32) + fx
    if np.max(abs(total)) > 29500:
        raise ValueError('请降低拟音电平，保留配乐原音量')
    args.out.mkdir(parents=True,exist_ok=False)
    for name,data in (('music',music),('effects',fx),(version,total.astype('<i2'))):
        with wave.open(str(args.out/(name+'.wav')), 'wb') as out:
            out.setparams((2,2,RATE,0,'NONE',''))
            out.writeframes(data.tobytes())
    film = args.out/(version+'.mp4')
    subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-i',args.picture,
                    '-i',args.out/(version+'.wav'),'-map','0:v:0','-map','1:a:0',
                    '-c:v','copy','-c:a','aac','-b:a','256k','-movflags','+faststart',film],check=True)
    saved, audio = _probe(film)
    if saved!=video or (audio['codec_name'],audio['channels'],int(audio['sample_rate']),
                       float(audio['start_time']),float(audio['duration']))!=('aac',2,RATE,0.,frames/fps):
        raise RuntimeError('封装后时间轴或分轨规格不符')
    print(film,frames, 'frames, original H.264, stereo AAC')
