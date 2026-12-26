"""采集晨光独立试映包的播放与图层时标。只操作已解锁、已装包的指定 USB 目标。"""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time

PACKAGE='com.suian.shiyungacha.probe.animatic.trio'
ACT='com.suian.shiyungacha.AnimaticActivity'
APP='run-as '+PACKAGE+' '


def request(count, mode, witness):
    if mode not in ('base','pace','direct','locked') or not 1 <= count <= 5 or (mode in ('direct','locked') and witness):
        raise ValueError("只读纹理窗口双标；完整图层用独立呈现时间测量")
    return f"{count} {mode} {'witness' if witness else 'plain'}"


def layer_names(raw, mode):
    """保留 #id，拒绝其他包、动画容器、背景、不可辨认的图层名。"""
    names=[]
    for line in raw.splitlines():
        s=line.strip().removeprefix('RequestedLayerState{').split(' parentId=',1)[0].rstrip('}')
        if PACKAGE+'/'+ACT not in s or not re.fullmatch(r'[A-Za-z0-9._/,\-: #@()\[\]+=]{1,300}',s):
            continue
        # 部分设备在 SurfaceView 前带短编号。查 --latency 时仍需传递完整原名。
        if mode in ('direct','locked'):
            match=re.match(r'^(?:[0-9a-fA-F]{1,16} )?SurfaceView(?:\[| - )',s)
        else:
            match=s.startswith('VRI-'+PACKAGE+'/')
        if match and s not in names:
            names.append(s)
    return sorted(names, key=lambda x: 'BLAST' not in x)


def presentation(raw):
    rows=set()
    for q in raw.splitlines():
        if re.fullmatch(r'\s*-?\d+\s+-?\d+\s+-?\d+\s*', q):
            actual=int(q.split()[1])
            if 0 < actual < 2**63-1:
                rows.add(actual)
    return sorted(rows)


def complete(body, index):
    lines=body.splitlines()
    if len(lines)<3: return False
    h=lines[0].split(',')
    last=lines[-1].split(',')
    return (len(h)==7 and h[:2]==['run',str(index)] and h[4]=='0' and h[-1]=='0'
            and 11_400_000_000 <= int(h[3])-int(h[2]) < 13_000_000_000
            and len(last)==7 and last[0]=='device')


class Session:
    def __init__(self, transport, dest):
        self.path=dest
        self.adb=Path(os.environ['ANDROID_HOME'])/'platform-tools'/('adb.exe' if os.name=='nt' else 'adb')
        devices=subprocess.check_output([self.adb,'devices','-l'],text=True,timeout=8)
        usb=[l for l in devices.splitlines() if re.match(r'^(?!emulator-)[\w-]+\s+device\s+',l)
             and re.search(r'\btransport_id:'+str(transport)+r'\b',l)]
        if len(usb)!=1:
            raise ValueError('请确认 USB 目标编号')
        self.select=[self.adb,'-t',str(transport)]
        self.trace=[]
        self.layer=None
        self.pool=[]
        self.owner=self.check()

    def sh(self, cmd, timeout=8, required=True):
        r=subprocess.run(self.select+['shell',cmd],capture_output=True,timeout=timeout)
        if r.returncode and required:
            raise RuntimeError('目标设备命令未完成，返回码 '+str(r.returncode))
        return r.stdout.decode('utf8','replace').strip()

    def check(self):
        s=self.sh('getprop ro.product.model; am get-current-user; '+APP+'id -u; '
                  'dumpsys package '+PACKAGE+" |grep -F 'versionName=' |head -n1").splitlines()
        if (len(s)!=4 or s[:2]!=['V2502DA','0'] or not s[2].isdigit()
                or s[3].strip() not in {'versionName=0.4.0-v17-morning','versionName=0.4.0-v18-vermilion',
                                        'versionName=0.4.0-v18.1-firstlight','versionName=0.4.0-v18.2-morninglane',
                                        'versionName=0.4.0-v18.3-breakfast'}):
            raise ValueError("手机、当前用户或测试包与目标不符")
        state=self.sh('dumpsys power |grep -c "mWakefulness=Awake"; '
                      'dumpsys window policy | grep -cE "^ +showing=false"', required=False)
        if state.splitlines()!=['1','1']:
            raise ValueError('请先手动解锁')
        return s[2]

    def store(self,name,value):
        with (self.path/name).open('x',encoding='utf8',newline='\n') as f:
            f.write(value if isinstance(value,str) else json.dumps(value,indent=2))

    def rest(self):
        return self.sh("dumpsys thermalservice |grep -E 'Thermal Status:'; "
                       "dumpsys battery |grep -E '^ +(USB powered|temperature):'; "
                       "echo -n 'display: '; dumpsys display |grep -oE 'renderFrameRate [0-9.]+' |head -n1")

    def focused(self):
        s=self.sh("dumpsys window displays |grep -F 'mCurrentFocus=' |grep -F '"+PACKAGE+"/' |wc -l")
        return s=='1'

    def sample(self,mode):
        before=time.monotonic()
        if self.layer is None:
            self.pool=layer_names(self.sh("dumpsys SurfaceFlinger --list |grep -F '"+PACKAGE+"/' || true"),mode)
        for label in ([self.layer] if self.layer else self.pool):
            raw=self.sh('dumpsys SurfaceFlinger --latency '+shlex.quote(label),required=False)
            raw='\n'.join(q for q in raw.splitlines() if re.fullmatch(r'[\s\d-]+',q))
            if not self.layer:
                if not presentation(raw): continue
                self.layer=label
                print('layer:',label,flush=True)
                self.store('layer.txt',label)
            index=len(self.trace)
            self.store(f'sf{index:04d}.txt',raw)
            self.trace.append((index,round(before-self.host,3),round(1000*(time.monotonic()-before),1),
                               len(raw.splitlines())))
            return

    def run(self,mode,count,witness,poll):
        plan=request(count,mode,witness)
        self.path.mkdir(parents=True)
        state=self.rest()
        self.store('before.txt',state)
        print(self.path.name,plan,state.replace('\n','; '),flush=True)
        heat=re.search(r'Thermal Status: *(\d+)',state)
        if heat and int(heat[1])>=2: raise RuntimeError('手机热状态超出目标范围')
        names=['morning-once','board.frames']+[f'morning-{i}.csv' for i in range(1,count+1)]
        if witness: names.extend(f'witness-{i}.csv' for i in range(1,count+1))
        existing=self.sh(APP+'ls cache').splitlines()
        if set(existing).intersection(names): raise ValueError('有上次保留的采集文件或未处理请求')
        self.sh(APP+'sh -c '+shlex.quote('echo '+plan+' > cache/morning-once'))
        if self.sh(APP+'cat cache/morning-once')!=plan:raise RuntimeError('播放请求写入失败')
        self.host=time.monotonic()
        start=self.sh('am start -S -W --user 0 -n '+PACKAGE+'/'+ACT+' --ei take 1',timeout=28)
        self.store('launch.txt','\n'.join(q for q in start.splitlines() if
                   re.match(r'(Status|LaunchState|TotalTime|WaitTime|Activity):',q)))
        if 'Status: ok' not in start:raise RuntimeError('试映未启动')
        pid=self.sh('pidof -s '+PACKAGE)
        if not pid.isdigit(): raise RuntimeError('进程未启动')
        exports=[]
        for n in range(1,count+1):
            deadline=time.monotonic()+(27 if n==1 else 17)
            check_at=time.monotonic()+(11.5 if n==1 else 12.4)
            while time.monotonic()<deadline:
                now=time.monotonic()
                if poll:self.sample(mode)
                if now>=check_at:
                    if self.sh('pidof -s '+PACKAGE)!=pid or not self.focused():
                        raise RuntimeError('放映被打断')
                    name=f'morning-{n}.csv'
                    body=self.sh(APP+'cat cache/'+name,required=False)
                    if complete(body,n):
                        self.store(f'r{n}.csv',body)
                        exports.append(name)
                        print('run',n,body.splitlines()[0],body.splitlines()[-1],flush=True)
                        if witness:
                            w=f'witness-{n}.csv'
                            for _ in range(8):
                                x=self.sh(APP+'cat cache/'+w,required=False)
                                if x.startswith('requestNs,'):break
                                time.sleep(.12)
                            if not x.startswith('requestNs,'):raise ValueError('未能读回见证记录')
                            self.store(w,x)
                            exports.append(w)
                            print('samples',len(x.splitlines())-1,flush=True)
                        break
                    check_at=now+.48
                time.sleep(min(.46 if poll else 1,max(.05,check_at-now)))
            else:raise RuntimeError(f'第 {n} 轮未产生完整时标')
            if int(body.splitlines()[-1].split(',')[-1])>=2:break
        if poll:self.sample(mode)
        self.store('probes.json',self.trace)
        self.store('after.txt',self.rest())
        if self.owner!=self.check():raise RuntimeError('用户已切换')
        # 只移除本次在空目录生成、且已读回本地的测试 CSV。
        self.sh(APP+'rm -f '+' '.join('cache/'+x for x in exports))
        if poll and not self.layer:
            self.store('candidates.txt','\n'.join(self.pool))
            print('NO MATCHING PRESENTATION DATA',self.pool)
        print('traces',len(self.trace),'elapsed',round(time.monotonic()-self.host,2),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('transport',type=int)
    p.add_argument('dest',type=Path)
    p.add_argument('mode',choices=['base','pace','direct','locked'])
    p.add_argument('--count',type=int,default=2)
    p.add_argument('--witness',action='store_true')
    p.add_argument('--no-poll',action='store_true')
    a=p.parse_args()
    Session(a.transport,a.dest).run(a.mode,a.count,a.witness,not a.no_poll)
