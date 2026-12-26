// 取自 V12 volume.cu 的噪声与 bank.cuh 的近岸雾脊。保留融合乘加及无符号溢出。
struct V { float x,y,z; };
inline V v(float x,float y,float z){return {x,y,z};}
inline V operator+(V a,V b){return v(a.x+b.x,a.y+b.y,a.z+b.z);}
inline V operator*(V a,float b){return v(a.x*b,a.y*b,a.z*b);}
inline float sat(float t){return std::clamp(t,0.f,1.f);}
inline float ss(float a,float b,float t){t=sat((t-a)/(b-a));return t*t*(3-2*t);}
inline float mix(float a,float b,float t){return fmaf(t,b-a,a);}
inline float sq(float a){return a*a;}
inline unsigned avalanche(unsigned a){
    a^=a>>16;a*=0x7feb352dU;a^=a>>15;a*=0x846ca68bU;a^=a>>16;
    return a;
}
inline float rand01(unsigned a){return avalanche(a)*2.3283064365386963e-10f;}
inline float noise(V p){
    int x=floorf(p.x), y=floorf(p.y),z=floorf(p.z);
    float a=ss(0,1,p.x-x), b=ss(0,1,p.y-y), d=ss(0,1,p.z-z);
    unsigned k=x*59u+y*2179u+z*65537u;
    float e=mix(mix(rand01(k),rand01(k+59),a),mix(rand01(k+2179),rand01(k+2238),a),b);
    k+=65537;
    return mix(e,mix(mix(rand01(k),rand01(k+59),a),mix(rand01(k+2179),rand01(k+2238),a),b),d);
}
inline V spin(V p){
    return v(.80f*p.y+.60f*p.z,-.8f*p.x+.36f*p.y-.48f*p.z,-.60f*p.x-.48f*p.y+.64f*p.z);
}
inline float fbm(V q,int oct){
    float t=0,a=1;
    for(int i=0;i<oct;i++){
        t+=(noise(q)-.5f)*a;
        q=spin(q)*2.09f+v(12,5,8); a*=.517f;
    }
    return t;
}

inline float bankOffset(float height){
    float y=height-3.75f;
    float bend=.5f*(y+sqrtf(y*y+.21f));
    return -.39f+.685f*bend+.119f*sinf(3.39f*y+.4f)+.046f*sinf(7.1f*y);
}

// 雾心是连续的密实纤维；不规则涡旋只撕开它外侧的薄纱。
inline float bankDensity(V p,int oct){
    float u=p.x-bankOffset(p.y);
    float z=p.z+.23f*u-.103f*sinf(4.11f*p.y);
    // 高处街景扫得更快，给云梢多留一截不透光的肩部。
    float tip=ss(-.12f,-.58f,u)*ss(4.87f,4.27f,p.y)*ss(3.32f,3.93f,p.y);
    float width=mix(3.21f,2.64f,ss(4.3f,5.5f,p.y));
    float core=sq(u*width*(1.f-.22f*tip))+sq(z*3.85f);
    if(core>18.f)return 0;
    V q=v(3.94f*u+.65f*p.y,2.69f*p.y-.61f*z,4.37f*z)+v(4,7,12);
    float swirl=fbm(q*.69f,2);
    q=q+v(-z,u*.72f,u)*swirl*2.64f;
    float curl=fbm(q,oct);
    float eddy=fbm(v(2.f*u-.65f*p.y,1.53f*p.y+z,z*1.92f),3);
    float folds=.86f-core*.233f+1.68f*swirl+1.61f*(curl+eddy);
    // 迎风面在盖后缘前分叉，细丝先掠过去，厚处再压住竹圈。
    if(u<-.40f && p.y<5.f && p.y>2.84f){
        float fringe=ss(5.f,3.95f,p.y)*ss(2.84f,3.61f,p.y)*ss(-.40f,-.89f,u);
        float wisp=ss(-.24f,.42f,fbm(q*.8f+v(8,5,4),3)+.47f*swirl);
        folds+=fringe*(.1f+2.03f*wisp);
    }
    float fluff=ss(.02f,.98f,folds)*ss(18,7,core);
    return expf(-core)*(1.16f+.68f*curl)*ss(5.3f,2.2f,core-.82f*swirl)+.155f*fluff;
}
