"""在 CPU 上烘焙近岸风卷；可选传入 V12 source 目录对比原始公式。"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BUILD = HERE.parents[2] / 'app/build'
TARGET = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'bankField.rgba'
WORK = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/heaven'))

PRELUDE = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
"""

# 仅用于显式指定旧稿时，把 CUDA 内联函数编译为 CPU 代码。
LEGACY = r"""
struct float3 { float x,y,z; };
#define make_float3(x,y,z) float3{x,y,z}
#define __device__
#define __forceinline__ inline
#define __saturatef(x) std::clamp((x),0.f,1.f)
#define __float2int_rd(x) static_cast<int>(floorf(x))
inline float rsqrtf(float x){ return 1.f/sqrtf(x); }
"""

BAKE = r"""
uint8_t encode(float x){ return uint8_t(sat(x)*255.f+.5f); }

int main(int argc, char **argv){
    static uint8_t voxels[896][1536][4];
    #pragma omp parallel for num_threads(4) schedule(dynamic)
    for(int k=0;k<32;k++) for(int y=0;y<224;y++) for(int x=0;x<192;x++){
        uint8_t *dest=voxels[k/8*224+y][k%8*192+x];
        V p=v(6.f*x/191-2.25f,8.f*y/223-.5f,(k-15)*.075f);
        if(k==31){
            // 靠近共用笼腰的切面中心 z=0；另存三层高空入云口的湍流噪声。
            dest[0]=encode(.5f+.5f*fbm(v(p.x,p.y,0)*6.35f,4));
            for(int i=0;i<3;i++){
                V q=v(11.f*x/191-4.f,.62f*(i-1),6.f*y/223-1.f);
                dest[1+i]=encode(.5f+.5f*fbm(q,5));
            }
            continue;
        }
        float den=bankDensity(p,5);
        // 只在含雾的体元里使用晨光；与消光一起预乘可避免薄丝插值到空体时发黑。
        float a=sqrtf(den*.5f);
        if(a<.5f/255.f) continue;
        V sun=v(-.113f,.162f,-.109f);
        float gold=expf(-3.75f*bankDensity(p+sun,3)-2.38f*bankDensity(p+sun*2.56f,2));
        float sky=ss(-.10f,.27f,den-bankDensity(p+v(-.091f,.08f,.053f),4));
        float rim=ss(-.5f,.4f,fbm(p*2.91f,3));
        V lit=v(.024f,.052f,.101f)+v(.064f,.094f,.135f)*sky
             +v(.104f,.077f,.043f)*gold+v(.074f,.081f,.103f)*rim;
        dest[0]=encode(a*lit.x*2.5f);
        dest[1]=encode(a*lit.y*2.5f);
        dest[2]=encode(a*lit.z*2.5f);
        dest[3]=encode(a);
    }
    std::ofstream out(argv[1],std::ios::binary);
    out.write(reinterpret_cast<const char*>(voxels),sizeof(voxels));
    return out.good() ? 0 : 1;
}
"""


def density(source):
    if source is None:
        return (HERE/'density.hpp').read_text(encoding='utf8')
    volume = (source/'volume.cu').read_text(encoding='utf8')
    bank = (source/'bank.cuh').read_text(encoding='utf8')
    return LEGACY + volume[:volume.index('D float field(')] + bank[:bank.index('D float bankSkim(')]


def bake(source=None):
    cpp = PRELUDE + density(source) + BAKE
    TARGET.parent.mkdir(exist_ok=True,parents=True)
    WORK.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as work:
        exe = Path(work)/'bake.exe'
        # 编译器中间文件也放在本次隔离目录中，避免 MinGW 在命令行转码目录名。
        env = dict(os.environ, TMP='.', TEMP='.', TMPDIR='.')
        subprocess.run([os.environ.get('CXX', 'g++'),'-O3','-std=c++17','-fopenmp','-x','c++','-','-o',exe.name],
                       input=cpp.encode('utf8'),cwd=work,env=env,check=True)
        subprocess.run([exe,TARGET],check=True)
    assert TARGET.stat().st_size==1536*896*4
    print(TARGET, TARGET.stat().st_size)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, nargs='?')
    bake(parser.parse_args().source)
