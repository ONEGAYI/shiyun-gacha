"""从安卓朱砂版的真实底片制两支片；V16.1 的声音原封不动，不二次压缩。"""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import finish
import rescore

EDITS=("morning","skyguest")


def tracks(folder):
    inputs=[(edit,folder/f'V16.1-{edit}.mp4') for edit in EDITS]
    for _,path in inputs:
        if not path.is_file():
            raise FileNotFoundError(path)
    return inputs


def check_inputs(frames,out):
    finish.verify_roll(frames,finish.TAKES[0].count)
    for edit in EDITS:
        dest=out/f'V18-{edit}.mp4'
        if dest.exists():
            raise FileExistsError(dest)


def sound(path):
    return subprocess.check_output([finish.FFMPEG,'-nostdin','-v','error','-i',path,
                                    '-map','0:a:0','-c:a','copy','-f','adts','pipe:1'])


def make(frames,originals,out):
    check_inputs(frames,out)
    inputs=tracks(originals)
    for _,source in inputs:
        finish.inspect(source,684,(720,1600))
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out) as work:
        first,second=(Path(work)/f'V18-{edit}.mp4' for edit in EDITS)
        finish.encode(['-framerate','60','-i',str(frames/'%04d.png'),'-i',str(inputs[0][1])],
                      first,'朱砂拓印 · 晨光版',copy_audio=True)
        subprocess.run([finish.FFMPEG,'-nostdin','-n','-v','error','-i',first,'-i',inputs[1][1],
                        '-map','0:v:0','-map','1:a:0','-c','copy','-movflags','+faststart',
                        '-metadata','title=食运降临 · 朱砂拓印 · 云上来客',second],check=True)
        rescore.verify(first,second)
        for (_,source),clip in zip(inputs,(first,second)):
            finish.inspect(clip,684,(720,1600))
            if sound(source)!=sound(clip):
                raise ValueError(f'{clip.name} 的原声音轨有变动')
        for clip in (first,second):
            (out/clip.name).hardlink_to(clip)
        print('两片 684 个视频包及时间戳一致，两条原声均已逐字节核对。')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frames',type=Path)
    parser.add_argument('originals',type=Path,help='V16.1 晨光版和云上来客 MP4 所在目录')
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    make(args.frames,args.originals,args.out)
