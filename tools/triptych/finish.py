"""按实际的三份放映表从安卓无损帧合片。对照只补片尾停留，不改变动作速度。"""
import argparse
import csv
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")


@dataclass(frozen=True)
class Take:
    number: int
    title: str
    slug: str

    @property
    def key(self):
        return f"V16.{self.number}"

    @property
    def filename(self):
        return f"{self.key}-{self.slug}.mp4"

    @property
    def count(self):
        with (HERE / f"take{self.number}.csv").open(encoding="utf-8-sig") as source:
            return int(list(csv.DictReader(source))[-1]["frame"])+1

    @property
    def sound(self):
        return f"t{self.number}.ogg"


TAKES = (Take(1,"第一筷，给你","for-you"), Take(2,"神筷偷嘴","caught"), Take(3,"千钧一葱","one-ring"))


def select_takes(sound, films, only, *, breakfast=False):
    """只按已知的混音标记换名。合成三联片时不需要原来的工作声轨。"""
    takes = TAKES
    if breakfast:
        takes = (TAKES[0], replace(TAKES[1],slug="手捏鲜肉包"),
                 Take(3,"揭盖见鲜","揭盖见鲜-肉末水蒸蛋"))
    if only in ("2", "3"):
        return takes
    editions = tuple(replace(TAKES[0], slug=slug) for slug in ("skyguest", "morning"))
    if only == "panels":
        first = next((t for t in editions if (films / t.filename).is_file()), TAKES[0])
    else:
        edition = subprocess.check_output([
            FFPROBE, "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream_tags=shiyun_mix", "-of", "default=nw=1:nk=1",
            sound / TAKES[0].sound,
        ])
        tag = edition.strip()
        first = next((t for t in editions if t.slug.encode() == tag), TAKES[0])
    return (first, *takes[1:])


def verify_roll(folder,count):
    expected={f"{i:04d}.png" for i in range(count)}
    actual={p.name for p in folder.glob("*.png") if p.is_file()}
    if expected != actual:
        raise ValueError(f"{folder} 底片不全或混入其他帧：{sorted(expected ^ actual)[:10]}")


def panels(takes):
    length=max(take.count for take in takes)
    parts=[]
    for k,take in enumerate(takes):
        extra=length-take.count
        # 三个画面均保持原生 9:20 的宽高比，不裁上端的袖口、下端的窥视。
        parts.append(f"[{k}:v]scale=540:1200:flags=lanczos+accurate_rnd,"
                     f"pad=548:1200:4:0:color=0x10191D,tpad=stop_mode=clone:stop={extra}[p{k}]")
    parts.append("[p0][p1][p2]hstack=inputs=3:shortest=1[shots]")
    parts.append("[3:v]scale=1644:64:out_color_matrix=bt709,format=yuv420p[captions]")
    parts.append("[captions][shots]vstack=inputs=2:shortest=1[view]")
    return ";".join(parts)


def header(path, takes=TAKES):
    # 仅用于三联对照。三支正片里没有片号、说明和遮幅。
    image=Image.new("RGB",(1644,64),"#10191d")
    painter=ImageDraw.Draw(image)
    name=os.environ.get("SHIYUN_CALLIGRAPHY","simkai.ttf")
    font=ImageFont.truetype(name,32)
    version=ImageFont.truetype(name,24)
    for i,take in enumerate(takes):
        w=painter.textlength(take.title,font=font)
        k=painter.textlength(take.key,font=version)
        start=i*548+(548-w-k-43)/2
        painter.text((start,33),take.key,anchor="lm",font=version,fill="#f0b56d")
        x=start+k+20
        painter.line((x,21,x,43),fill="#92734e",width=1)
        painter.text((x+23,32),take.title,anchor="lm",font=font,fill="#fff0d7")
    image.save(path)


def encode(inputs,path,title,compare=False,*,copy_audio=False):
    args=[FFMPEG,"-nostdin","-n","-hide_banner","-loglevel","warning",*inputs]
    if compare:
        args.extend(["-filter_complex",panels(TAKES),"-map","[view]","-map","1:a:0","-c:a","copy"])
    else:
        args.extend(["-map","0:v:0","-map","1:a:0"])
        args.extend(["-c:a","copy"] if copy_audio else ["-c:a","aac","-b:a","256k","-ar","48000"])
        args.extend(["-vf","scale=in_range=pc:out_range=tv:out_color_matrix=bt709:"
                     "flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p"])
    args.extend(["-c:v","libx264","-threads","7","-preset","slow","-crf","15" if compare else "14",
                 "-profile:v","high","-pix_fmt","yuv420p","-g","30","-keyint_min","1",
                 "-color_range","tv","-colorspace","bt709","-color_trc","bt709","-color_primaries","bt709",
                 "-video_track_timescale","90000","-metadata","title=食运降临 · "+title,
                 "-metadata:s:a:0","language=zho","-movflags","+faststart",str(path)])
    subprocess.run(args,check=True)


def inspect(path,count,dimensions):
    v,a=json.loads(subprocess.check_output(
        [FFPROBE,"-v","error","-show_streams","-of","json",str(path)]))["streams"]
    print(path.name,path.stat().st_size,v["width"],v["height"],v["nb_frames"],v["avg_frame_rate"],
          v["duration"],a["sample_rate"],a["channels"],a["duration"],flush=True)
    if ((v["width"],v["height"])!=dimensions or v["avg_frame_rate"]!="60/1" or
            int(v["nb_frames"])!=count or v["codec_name"]!="h264" or a["codec_name"]!="aac" or
            a["channels"]!=2 or int(a["sample_rate"])!=48000 or
            any(float(track["start_time"])!=0 or abs(float(track["duration"])-count/60)>.001 for track in (v,a))):
        raise ValueError(f"画幅、时长或编码不符：{path}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take_prefix",type=Path,help="三个逐帧目录的共同前缀，如 qa/reel；末尾分别加 -1、-2、-3")
    parser.add_argument("--out",type=Path,required=True,help="暂存成片的目录。不要对现有片库直接输出。")
    parser.add_argument("--sound",type=Path,
        default=HERE.parents[1]/"app/build/generated/three/assets/triptych")
    parser.add_argument("--only",choices=["1","2","3","panels"])
    parser.add_argument("--breakfast",action="store_true",help="给早餐精修分镜使用独立片名，不覆盖历史原片")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    takes = select_takes(args.sound, args.out, args.only, breakfast=args.breakfast)
    for take in takes:
        if args.only and args.only!=str(take.number):
            continue
        folder=Path(f"{args.take_prefix}-{take.number}")
        verify_roll(folder,take.count)
        out=args.out/take.filename
        encode(["-framerate","60","-i",str(folder/"%04d.png"),"-i",str(args.sound/take.sound)],
               out,take.key+" "+take.title)
        inspect(out,take.count,(720,1600))
    if args.only not in (None,"panels"):
        return
    with TemporaryDirectory(dir=args.out) as temp:
        strip=Path(temp)/"head.png"
        header(strip,takes)
        sources=[]
        for t in takes:
            sources.extend(["-i",str(args.out/t.filename)])
        sources.extend(["-loop","1","-framerate","60","-i",str(strip)])
        out=args.out/("V16-早餐精修三联.mp4" if args.breakfast else "V16-triptych.mp4")
        encode(sources,out,"天外一筷 · 三版同屏",True)
        inspect(out,max(t.count for t in TAKES),(1644,1264))


if __name__=="__main__":
    main()
