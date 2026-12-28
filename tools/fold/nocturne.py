"""《折夜成席》V30.1 / V30.2。画面直拷，《月归灯下》配原拟音或新纸声。"""
import argparse
import json
from pathlib import Path
import subprocess
import wave

import numpy as np

from tools.fold import acoustics
from tools.fold.score import COUNT, FPS
from tools.lunch.foley import RATE


MASTER = Path(__file__).resolve().parents[2] / 'art/audio/fold-light.wav'
SAMPLES = COUNT * RATE // FPS


def music():
    with wave.open(str(MASTER), 'rb') as src:
        if src.getparams()[:4] != (2, 2, RATE, SAMPLES):
            raise ValueError('《月归灯下》应为十秒的 48 kHz 双声道 PCM16')
        take = np.frombuffer(src.readframes(SAMPLES), '<i2').reshape(SAMPLES, 2)

    # 原曲第二句钢琴起音正撞 F239。只在两句之间的休止处腾出 11 帧，
    # 让回声和小回弹先落稳。尾端收短的是已衰减的余响，不做变速。
    delay = 11 * RATE // FPS
    cut = round(5.82*RATE)
    pcm = np.zeros_like(take, dtype=np.float64)
    pcm[:cut] = take[:cut]
    pcm[cut+delay:] = take[cut:-delay]

    # 保留一个长乐句。不是按四个纸折分别切断音乐；大部分让位靠配器和休止。
    marks = (
        (0, -3.0), (1.18, -3.0), (1.91, -6.6), (2.34, -6.6),
        (2.78, -5.2), (3.48, -3.0), (4.25, -1.0),
        (6.28, 1.8), (7.05, 2.2), (7.25, .35), (7.40, .35),
        (7.66, 1.9), (7.91, -.5), (8.21, -.5), (8.32, -3.7),
        (8.81, -3.7), (9.38, -1.0)
    )
    times, db = np.array(marks).T
    t = np.arange(SAMPLES)/RATE
    i = np.clip(np.searchsorted(times, t)-1, 0, len(times)-2)
    u = np.clip((t-times[i])/(times[i+1]-times[i]),0.,1.)
    gain_db = db[i]+(db[i+1]-db[i])*u*u*(3.-2.*u)
    pcm *= np.power(10., gain_db/20)[:,None]
    pcm[:480] *= np.linspace(0,1,480)[:,None]
    pcm[cut-960:cut] *= np.linspace(1,0,960)[:,None]
    pcm[cut+delay:cut+delay+960] *= np.linspace(0,1,960)[:,None]
    pcm[-14400:] *= np.cos(np.linspace(0, np.pi/2, 14400))[:,None]**2
    return np.rint(pcm).astype('<i2')


def mixdown(effects, score):
    if effects.shape != (SAMPLES,2) or score.shape != effects.shape:
        raise ValueError('两轨必须从第一帧开始，均为 480000 个立体声采样帧')
    total = effects.astype(np.int32) + score
    if np.abs(total).max() > 29000:
        raise ValueError('母线余量不足；请先降低配乐电平')
    return total.astype('<i2')


def write(path, pcm):
    with wave.open(str(path), 'wb') as out:
        out.setparams((2,2,RATE,0,'NONE',''))
        out.writeframes(pcm.tobytes())


def streams(path):
    probe = subprocess.check_output([
        'ffprobe','-v','error','-show_entries',
        'stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,start_time,duration,sample_rate,channels',
        '-of','json',path])
    return json.loads(probe)['streams']


def produce(picture, out, *, new_paper=False):
    video = next(s for s in streams(picture) if s['codec_type']=='video')
    if (video['codec_name'], video['width'], video['height'], video['r_frame_rate'],
            int(video['nb_frames']),float(video['start_time']),float(video['duration'])) != (
            'h264',1080,1920,f'{FPS}/1',COUNT,0,COUNT/FPS):
        raise ValueError('请使用 V30 原片：1080×1920，30 fps，300 帧，起点 0')
    score = music()
    if new_paper:
        from tools.fold.crease import effects
        version, fx = 'V30.2', effects()
    else:
        version, fx = 'V30.1', acoustics.track()
    full = mixdown(fx, score)
    out.mkdir(parents=True, exist_ok=False)
    write(out/'music.wav', score)
    write(out/'effects.wav', fx)
    master = out / f'{version}.wav'
    write(master, full)
    film = out / f'{version}.mp4'
    subprocess.run([
        'ffmpeg','-nostdin','-v','error','-n','-i',picture,'-i',master,
        '-map','0:v:0','-map','1:a:0','-c:v','copy','-c:a','aac','-b:a','256k',
        '-movflags','+faststart',film], check=True)
    saved, audio = streams(film)
    if saved != video or (audio['codec_name'],audio['channels'],int(audio['sample_rate']),
            float(audio['start_time']),float(audio['duration'])) != ('aac',2,RATE,0,COUNT/FPS):
        raise RuntimeError('合片未保留影像时基或声音未对齐')
    print(film, 'video copy, 300 frames, stereo AAC, 10.000 s')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('picture', type=Path, help='V30 原片')
    parser.add_argument('out', type=Path, help='新的输出目录')
    parser.add_argument('--crease', action='store_true', help='使用新折纸拟音，输出 V30.2')
    args = parser.parse_args()
    produce(args.picture, args.out, new_paper=args.crease)
