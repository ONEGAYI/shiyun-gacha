// V12 volume.cu 的世界坐标云场。没有相机、屏幕、帧编号索引或颜色信息。
// 把未穿孔/已穿孔两个密度边界和沿日光/散射光方向的光深压到四个通道。
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>

using std::clamp;
using std::min;
using std::max;

struct Vec {
    float x,y,z;
    Vec operator+(Vec p) const { return {x+p.x,y+p.y,z+p.z}; }
    Vec operator*(float a) const { return {x*a,y*a,z*a}; }
};

float sq(float x) { return x*x; }
float len(float x,float y) { return sqrtf(x*x+y*y); }
float mix(float a,float b,float x) { return a+(b-a)*x; }
float hermite(float x) { return x*x*(3-2*x); }
float ss(float a,float b,float x) { return hermite(clamp((x-a)/(b-a),0.f,1.f)); }
float random01(uint32_t a) {
    a ^= a>>16; a *= 0x7feb352dU;
    a ^= a>>15; a *= 0x846ca68bU;
    a ^= a>>16;
    return a*2.3283064365386963e-10f;
}

float noise(Vec p) {
    int x=floorf(p.x), y=floorf(p.y), z=floorf(p.z);
    float a=hermite(p.x-x),b=hermite(p.y-y),d=hermite(p.z-z);
    uint32_t k=x*59u+y*2179u+z*65537u;
    auto face=[=](uint32_t i){
        return mix(mix(random01(i),random01(i+59),a),
                   mix(random01(i+2179),random01(i+2238),a),b);
    };
    return mix(face(k),face(k+65537),d);
}

float fbm(Vec p,int octaves) {
    float sum=0,amp=1;
    for(int i=0;i<octaves;i++){
        sum+=(noise(p)-.5f)*amp;
        Vec q={.8f*p.y+.6f*p.z,-.8f*p.x+.36f*p.y-.48f*p.z,-.6f*p.x-.48f*p.y+.64f*p.z};
        p=q*2.09f+Vec{12,5,8};
        amp*=.517f;
    }
    return sum;
}

struct Cloud {float solid, carved;};
Cloud field(Vec p,int octaves,bool hollow=true) {
    Vec q=p+Vec{.234f,0,-.156f};
    float macro=noise({q.x*.097f,4.91f,q.z*.097f})-.5f;
    float x=p.x-.295f*(p.y-1), z=p.z-.087f*(p.y-1);
    float crown=mix(.17f,5.3f*macro,ss(1,6,len(x,z)));
    float body=min(1.26f,.58f*min(.77f+crown-p.y,p.y+11.45f+3.9f*macro));
    if(body < -2.8f) return {-3,-3};
    Vec q0=q*.333f;
    float k=noise(q0*.86f+Vec{9,12,0})-.5f;
    q0=q0+Vec{k,.66f*k,-.8f*k};
    float billow=fbm(q0,octaves);
    float mass=body+2.46f*billow;
    if(!hollow) return {mass,mass};

    // 斜向沟谷先沿着流星，入云后向摄影机一侧延长。通道前端由着色器控制。
    float t=clamp((1-p.y)/13,0.f,1.f);
    float u=-3.18f+t*(.36f+2.81f*t), v=6.8f+7.7f*t;
    float a=clamp((x*u+z*v)/(u*u+v*v),0.f,1.f);
    float rho=len(x-a*u,z-a*v);
    float spread=1.42f+1.88f*(1-a)+.34f*sinf(1.12f*p.y+3.432f)
             +1.26f*ss(.39f,.85f,t)*ss(.62f,.93f,a);
    float turbulent=fbm(q0*2.42f+Vec{4,-3.432f,3},octaves-1);
    float wall=min(rho-spread+2*billow+1.37f*turbulent,rho-.94f+.42f*turbulent);
    return {mass,min(mass,wall)};
}

float sunlight(Vec p) {
    float optical=0;
    for(float step=.16f;step<6 && optical<7;step*=1.74f) {
        p=p+Vec{-.327f,.231f,-.916f}*step;
        optical+=step*clamp(field(p,step<.8f?4:3,false).solid*1.68f,0.f,1.f);
    }
    return expf(-.68f*optical);
}

float skylight(Vec p,float density) {
    const Vec sky={-.46f,.77f,.45f};
    float face=ss(.43f,-.38f,field(p+sky*.34f,5).carved-density);
    float side=ss(1.1f,-1.f,field(p+sky*1.65f,4).carved);
    return face*side;
}

uint8_t quant(float v) {return uint8_t(255*clamp(v,0.f,1.f)+.5f);}
float expand(int texel, float scale) {
    float u=(2.f*texel/191.f-1.f)*.8f;
    return scale*u/(1-std::abs(u));
}

int main(int argc,char** argv) {
    if(argc!=2) return 1;
    static uint8_t voxels[1344][1536][4];
    #pragma omp parallel for schedule(dynamic) num_threads(4)
    for(int slice=0;slice<56;slice++){
        for(int row=0;row<192;row++) for(int col=0;col<192;col++){
            Vec p={expand(col,13.f),slice*.4f-16.f,expand(row,18.f)};
            Cloud c=field(p,6);
            uint8_t* v=voxels[slice/8*192+row][slice%8*192+col];
            v[0]=quant(.5f+.35f*c.solid);
            v[1]=quant(sunlight(p));
            v[2]=quant(.5f+.35f*c.carved);
            v[3]=quant(skylight(p,c.carved));
        }
    }
    std::ofstream file(argv[1],std::ios::binary);
    file.write(reinterpret_cast<char*>(voxels),sizeof(voxels));
    return file.good()?0:2;
}
