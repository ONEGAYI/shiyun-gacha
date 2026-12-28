"""家庭包三餐分轨。直接编码审片换轨前的 PCM，不从影片解码或再次调音。"""
import os
import subprocess

import numpy as np

from tools.field_audio import RATE


def soundtrack(music, effects, samples):
    """午、晚餐与 field_audio.publish 一样，先取整分轨，再用宽位相加。"""
    for track in (music, effects):
        if track.shape != (samples, 2) or track.dtype != np.dtype('<i2'):
            raise ValueError('分轨与画面长度或 PCM 格式不符')
    total = music.astype(np.int32) + effects
    if np.max(abs(total)) > 29500:
        raise ValueError('请降低拟音电平，保留配乐原音量')
    return {'music': music, 'effects': effects, 'mix': total.astype('<i2')}


def encode(out, tracks):
    out.mkdir(parents=True, exist_ok=True)
    for name in ('music', 'effects', 'mix'):
        subprocess.run([
            os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error', '-nostdin', '-y',
            '-f', 's16le', '-ar', str(RATE), '-ac', '2', '-i', 'pipe:0',
            '-c:a', 'libvorbis', '-q:a', '6', '-fflags', '+bitexact', out / (name+'.ogg'),
        ], input=tracks[name].tobytes(), check=True)
