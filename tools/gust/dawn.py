"""《早雀打滑》V26.5–7：保留原画与《扑进晨光》，选用原拟音、实录拂帘或全实录。"""
import argparse
import json
from pathlib import Path
import subprocess
import wave

import numpy as np

import cues
from lens import COUNT, FPS, W, H


MASTER = Path(__file__).resolve().parents[2] / 'art/audio/sparrow-sun.wav'
RATE = cues.RATE
SAMPLES = COUNT * RATE // FPS


def music():
    with wave.open(str(MASTER), 'rb') as src:
        if src.getparams()[:4] != (2, 2, RATE, SAMPLES):
            raise ValueError('《扑进晨光》需要完整 10 秒、48 kHz 双声道 PCM16')
        take = np.frombuffer(src.readframes(SAMPLES), '<i2').reshape(SAMPLES, 2)

    # 只在休止处移动整句。先听见滑脚与 F93 勾沿，木管才接着翅膀的扑腾起跳。
    a, b = round(2.5*RATE), round(4.65*RATE)
    delay = 9*RATE//FPS
    pcm = take.astype(float)
    pcm[a:a+delay] = 0
    pcm[a+delay:b] = take[a:b-delay]
    edge = np.linspace(0, 1, round(.03*RATE))[:,None]
    for cut in (a, a+delay, b):
        pcm[cut-len(edge):cut] *= 1-edge
        pcm[cut:cut+len(edge)] *= edge

    # 两啄与擦帘正好落在原曲的呼吸里。推帘后首音软起，拉开整句而非逐音压低。
    marks = ((0,-6), (.82,-6), (1.32,-3), (2.6,-3),
             (3.18,-1), (3.65,-2), (4.16,-3.5), (4.78,-5.5),
             (5.24,-5.5), (5.6,-2), (7.39,-9), (7.65,-6),
             (8.12,-4.5), (8.88,-4), (9.42,-2))
    t, db = np.array(marks).T
    gain = np.interp(np.arange(SAMPLES)/RATE, t, db)
    pcm *= np.power(10., gain/20.)[:,None]
    pcm[:len(edge)] *= edge
    pcm[-len(edge):] *= 1-edge
    return np.rint(pcm).astype('<i2')


def mixdown(effects, score):
    if effects.shape != (SAMPLES, 2) or score.shape != effects.shape:
        raise ValueError('拟音与配乐都应从首帧起计，恰好 480000 个立体声采样帧')
    total = effects.astype('i4') + score
    if np.abs(total).max() > 29000:
        raise ValueError('余量不足，请先调整配乐')
    return total.astype('<i2')


def select_effects(*, linen=False, recorded=False):
    if recorded:
        if linen:
            raise ValueError('请选择一种拟音版本')
        from field_sound import effects
        return 'V26.7', effects()
    version = 'V26.6' if linen else 'V26.5'
    return version, (cues.sound(linen=linen) * 32767).astype('<i2')


def produce(picture, out, *, linen=False, recorded=False):
    video = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_streams', '-of', 'json', picture]))['streams'][0]
    if (video['codec_name'], video['width'], video['height'], video['r_frame_rate'],
            int(video['nb_frames']), float(video['start_time']), float(video['duration'])) != (
            'h264', W, H, f'{FPS}/1', COUNT, 0, COUNT/FPS):
        raise ValueError('请选择 V26.4 至 V26.6 画版，720×1280、30 fps、首帧 0、共 300 帧')
    version, fx = select_effects(linen=linen, recorded=recorded)
    score = music()
    full = mixdown(fx, score)
    out.mkdir(parents=True, exist_ok=False)
    for name, track in (('effects', fx), ('music', score), (version, full)):
        with wave.open(str(out / (name+'.wav')), 'wb') as dest:
            dest.setparams((2, 2, RATE, 0, 'NONE', ''))
            dest.writeframes(track.tobytes())
    film = out / f'{version}.mp4'
    subprocess.run([
        'ffmpeg', '-nostdin', '-v', 'error', '-n', '-i', picture, '-i', out/f'{version}.wav',
        '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k',
        '-movflags', '+faststart', film], check=True)
    print(film)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('picture', type=Path, help='V26.4 至 V26.6 画版')
    parser.add_argument('out', type=Path, help='新的输出目录')
    tracks = parser.add_mutually_exclusive_group()
    tracks.add_argument('--recorded', action='store_true', help='V26.7 全实录拟音')
    tracks.add_argument('--linen', action='store_true', help='换成 V26.6 的拂帘实录')
    args = parser.parse_args()
    produce(args.picture, args.out, linen=args.linen, recorded=args.recorded)
