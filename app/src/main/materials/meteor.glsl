// V12 的逻辑像素与辐射单位。场景、体积层已编码；只在叠光时反解一次柔肩。
highp vec3 cometLinear(highp vec3 rgb) {
    highp vec3 y=pow(clamp(rgb,0.,1.),vec3(2.2));
    highp vec3 b=.59*y-.03;
    highp vec3 a=2.51-2.43*y;
    return (b+sqrt(b*b+.56*y*a))/(1.64*a);
}
highp vec3 cometFilm(highp vec3 light) {
    highp vec3 s=.82*light;
    return min(vec3(1.),pow(s*(2.51*s+.03)/(s*(2.43*s+.59)+.14),vec3(1./2.2)));
}
float cometG(highp float x) {
    return exp(-x*x);
}
float cometBeam(highp float x,highp float y,float span,float width) {
    return exp(-abs(y)/width-2.3*abs(x)/span);
}

// 六级降采样光晕近似为等能高斯扩散。卷积后方差相加，面积不随星远去而膨胀。
vec3 cometBloom(highp float d2,float size,float hot,float power,float glow) {
    highp float w2=.78*size*size;
    highp vec4 inv=1./(w2+vec4(73.,760.,7300.,29200.));
    float energy=dot(exp(-d2*inv)*inv,vec4(.63,.64,.57,.40))*size*size;
    vec3 flux=vec3(12.2,12.2,11.1)+mix(vec3(.10,.575,1.),vec3(1.,.334,.049),hot)*19.;
    // 大角径时白核比高温外焰窄，不能把等能近似的蓝光推到同样远。
    flux*=1.-vec3(.01,.10,.29)*hot*smoothstep(17.,32.,size);
    return flux*(energy*glow*power*smoothstep(.025,.49,power));
}

// 光芒在镜片坐标系展开，不随尾巴转动。保持高精度直到指数衰减。
vec3 cometHead(highp vec2 p,highp vec2 axis,float size,vec3 temp,vec3 edge,
               float flash,highp float tilt,float detail) {
    highp float z=dot(p,axis)/size;
    highp float s=dot(p,vec2(axis.y,-axis.x))/size;
    highp float r2=dot(p,p)/(size*size);
    vec3 white=vec3(1.,1.,.92);
    vec3 core=(temp*11.5+white*2.1)*exp(-.4006*z*z-1.2769*s*s)
        +temp*(2.3/(.16+r2*1.15))+edge*(.24*exp(-.22*sqrt(r2)))
        +white*(29.*exp(-2.89*r2));
    float span=180.+5.47619*size;
    highp vec2 h=p+tilt*vec2(-p.y,p.x);
    float crossLight=2.15*cometBeam(p.x,h.y,span*1.46,1.36)
        +.86*cometBeam(p.x,h.y,span,5.4+.04*size)
        +1.68*cometBeam(h.y,h.x,span*.56,1.92);
    if(detail>.25) {
        highp vec2 v=vec2(.802*p.x+.597*p.y,.802*p.y-.597*p.x);
        core+=temp*flash*(cometBeam(v.x,v.y,.435*span,1.31)+cometBeam(v.y,v.x,.46*span,1.44));
    }
    return core+mix(temp,white,.38)*(crossLight*flash);
}

// 颗粒沿流场移动，胞元种子决定偏心、亮度、虚焦和曝光长度。
// 避免在非一致分支内依赖隐式纹理导数，固定采样原噪声场的层级。
float cometFlecks(highp vec2 cell,highp vec2 pitch,highp float n,float swell) {
    highp vec2 id=floor(cell);
    highp vec4 seed=textureLod(materialParams_grain,(id*vec2(83.,139.)+.5)/512.,0.);
    highp vec2 d=(fract(cell)-.5-clamp((seed.rg-.48)*1.24,-.33,.33))*pitch;
    float blur=.86+1.73*seed.b*seed.b;
    float speed=3.+28.*pow(seed.g,4.)+8.*swell;
    float pulse=.77+.23*sin(.196*n+seed.a*12.);
    return cometG((d.x+.11*d.y*(seed.r-.5))/blur)*cometG(d.y/min(speed,pitch.y*.16))
        *(.08+3.16*pow(seed.a,4.))*pulse;
}

// 追近时原片中最清楚的五粒飞焰。来自 descent.flecks 随机种子 715 的
// 第 13/33/53/147/155 号粒子：初相、左右臂、抛角、粒径，另存亮度和闪烁相位。
// 只保留发射初值；位置以原轨尾长和当前星心为准，不存屏幕坐标。
vec3 cometRush(highp float z,highp float side,highp float n,highp vec4 seed,vec2 pulse) {
    highp float t=fract(seed.x+.0016*(n-40.)*(5.2+seed.y*3.));
    highp float along=t*min(1420.,materialParams.streak.y);
    highp float dz=z-along;
    if(abs(dz)>32.) return vec3(0.);
    highp float normal=seed.y*(.48*materialParams.streak.x+28.+(.11+.52*seed.z)*along)
        +sin(.073*n-6.*t+6.*seed.w)*(.3*pow(along,.76));
    highp float dx=side-normal-.035*seed.y*dz;
    float width=1.22+1.13*seed.w*seed.w*seed.w;
    float speed=length(materialParams.shutterStar.xy-materialParams.shutterStar.zw);
    float halfSpan=1.7+16.*pow(seed.z,4.)+.29*speed;
    float trace=cometG(dx/width)*cometG(max(0.,abs(dz)-halfSpan)/3.2);
    float light=pulse.x*(.77+.23*sin(.196*n+12.*pulse.y));
    return (vec3(1.,.515,.14)+.33*pulse.y)*(trace*light*smoothstep(.015,.2,t));
}

vec3 cometTail(highp float z,highp float side,highp float n,float detail,vec3 temp,
               vec3 edge,float hot,float glow,float smear) {
    highp vec4 u=materialParams.streak;
    if(u.y<1. || z<=0. || z>=u.y) return vec3(0.);
    highp float t=z/u.y;
    float start=smoothstep(0.,.7*u.x,z);
    float tail=(1.-smoothstep(.08,1.,t))*start;
    float swell=materialParams.optics.x;
    highp float wake=.074*n;
    highp float warp=u.z*t*t+u.x*(.27*sin(t*8.-wake)+.09*sin(18.*t+.073*n))*t;
    highp float width=(.38*u.x+z*.038)*(1.-.52*t);
    highp float s=(side-warp)/width;
    vec3 color=vec3(0.);
    // 将横向快门投影到细丝法向，拓宽窄芯时同比降低峰值。
    if(abs(s)<9.) {
        highp vec2 uv=vec2(s*.056+n*.0014,z*.00057+wake*.098);
        highp vec4 noise=textureLod(materialParams_grain,uv,0.);
        float rough=1.57*(noise.r-.434)+.71*(noise.g-.508)+.32*(noise.b-.505);
        float flame=cometG(s*.61)*(.82+.53*rough);
        vec3 sheath=mix(vec3(.113,.40,1.),vec3(.85,.174,.096),hot);
        vec3 white=vec3(1.,1.,.92);
        float aa=smear/width;
        float blur=inversesqrt(1.+6.5*aa*aa);
        color=tail*(sheath*(.89*flame+.19*cometG(s*.263))
            +temp*(cometG(s+rough*.44)*3.6)
            +white*(cometG(2.55*(s+.33*rough)*blur)*blur*(1.63-.95*t))
            +edge*(cometG((s-.4*rough)*.77)*max(0.,rough+.78)*.86));
        if(abs(s)<5.5) {
            float rot=t*6.18+.031*n;
            float breadth=.23+.77*smoothstep(0.,.29,t);
            float taper=start*(1.-smoothstep(.27,.999,t))*(1.-.65*smoothstep(.07,.93,t));
            for(int j=0;j<7;j++) {
                if(detail<.25 && j==4) break;
                float l=float(j);
                float phase=2.36*l+rot;
                float w=sin(phase)*(1.06+t*.6)+(mod(l,2.)*2.-1.)*(.61+.39*l);
                float gap=s-w*breadth-.14*rough;
                float k=cos(phase+2.1*l);
                float thin=.046+.11*k*k;
                float inv=inversesqrt(thin*thin+aa*aa);
                float br=.61+.39*sin(phase*1.57+2.41*l);
                vec3 strand=j==5?mix(temp,vec3(.10,.575,1.),.59):mix(temp,white,.26);
                color+=strand*((2.3*thin*inv*cometG(gap*inv)+.31*cometG(gap*1.87))*br*taper);
            }
        }
    }
    // 细长光源的扩散按一维卷积计算，外焰继续延伸到丝束之外。
    highp vec3 inv=inversesqrt(width*width+vec3(112.,2260.,19200.));
    highp vec3 d=(side-warp)*inv;
    float spread=dot(exp(-d*d)*inv,vec3(.69,.91,.75))*width;
    color+=(temp*3.25+vec3(.68,.68,.62))*(spread*glow*tail*tail);
    if(abs(side)<.68*z+46. && z>12.) {
        highp vec2 pitch=vec2(41.+z*.03,76.);
        highp vec2 coord=vec2(side,z-n*8.1)/pitch;
        float dust=cometFlecks(coord,pitch,n,swell);
        if(detail>.75) dust+=cometFlecks(coord*1.24+vec2(.23,n*.057),pitch/1.24,n,swell);
        color+=mix(vec3(.32,.82,1.13),vec3(1.13,.645,.27),hot)*1.32
            *(dust*smoothstep(22.,34.,n)*smoothstep(.015,.2,t)*(1.-smoothstep(.61,1.,t))
            *cometG(side/(38.+.45*z)));
    }
    if(n>185. && n<199. && side>75. && side<330. && z>160. && z<750.) {
        float chase=smoothstep(185.,187.,n)*(1.-smoothstep(196.,199.,n));
        vec3 sparks=cometRush(z,side,n,vec4(.589745,.757716,.582804,.943705),vec2(2.13328,.71769))
                   +cometRush(z,side,n,vec4(.926276,.509390,.361389,.895728),vec2(1.71083,.76538))
                   +cometRush(z,side,n,vec4(.286491,.966184,.524728,.723494),vec2(3.19526,.76603))
                   +cometRush(z,side,n,vec4(.433351,.961910,.752511,.172008),vec2(2.52241,.12527))
                   +cometRush(z,side,n,vec4(.579591,.694449,.565498,.742799),vec2(1.79229,.15053));
        color+=sparks*(.68*chase);
    }
    return max(color,vec3(0.));
}

vec3 burn13(highp vec2 screen,highp vec4 clock,vec3 base,vec4 air,float visible) {
    highp float n=clock.x;
    float detail=clock.w;
    highp vec2 pixel=screen*vec2(720.,1600.);
    highp vec2 p=pixel-materialParams.star.xy;
    highp vec2 axis=normalize(materialParams.star.zw);
    highp float d2=dot(p,p);
    highp float d=sqrt(d2);
    float hot=materialParams.birth.x;
    float size=materialParams.streak.x;
    float power=materialParams.streak.w;
    float hit=materialParams.optics.x;
    float prism=materialParams.optics.y;
    float glow=.34-.08*smoothstep(128.,222.,n);
    vec3 temp=mix(vec3(.10,.575,1.),vec3(1.,.334,.049),hot);
    vec3 edge=mix(vec3(.046,.15,1.),vec3(1.,.112,.021),hot);
    float flash=(.44+materialParams.birth.y*1.22+hit*.8)*
        (1.-.79*smoothstep(77.,86.,n)*(1.-smoothstep(106.,123.,n)));
    highp float tilt=.046*sin(n*.042);
    highp vec2 a=pixel-materialParams.shutterStar.xy;
    highp vec2 b=pixel-materialParams.shutterStar.zw;
    // 端点是原片首末曝光时刻，不是整帧位移。只给星核和细衍射线加采。
    highp float motion2=dot(a-b,a-b);
    int samples=1;
    if(detail>.25 && motion2>.25 && d<470.+size*5. &&
       (d<5.*size || abs(p.y+tilt*p.x)<80. || abs(p.x-tilt*p.y)<32.))
        samples=(motion2>16. || detail>.75)?5:3;
    vec3 flux=vec3(0.);
    for(int j=0;j<5;j++) {
        if(j>=samples) break;
        highp vec2 point=j==0?p:(j==1?a:(j==2?b:.5*(p+(j==3?a:b))));
        flux+=cometHead(point,axis,size,temp,edge,flash,tilt,detail);
    }
    flux/=float(samples);
    highp vec2 normal=vec2(axis.y,-axis.x);
    float smear=length(vec2(.44,.47*dot(a-b,normal)));
    flux+=cometTail(dot(p,axis),dot(p,normal),n,detail,temp,edge,hot,glow,smear);
    highp float phi=atan(p.y,p.x+.00001);
    if(d<15.*size && detail>.25) {
        float rays=pow(abs(cos(phi*9.+.14*n)),15.)*cometG(d*.175/size);
        flux+=temp*(.24*flash*rays);
    }
    if(prism>.001) {
        float gap=d/materialParams.optics.z-1.;
        float arc=pow(abs(cos(phi-1.06-.015*n)),6.);
        flux+=vec3(cometG((gap-.041)*24.),cometG(gap*25.),cometG((gap+.043)*24.))*(arc*prism*.44);
    }
    flux*=power;
    if(n<32.) {
        float mask=smoothstep(0.,6.,n)*(1.-smoothstep(16.,32.,n));
        highp float radius=d/(1.-.87*smoothstep(0.,22.,n));
        highp vec2 dir=p/max(d,.01);
        float seed=textureLod(materialParams_grain,dir*.29+radius*.00024,0.).r*2.-.87;
        float ring=cometG((radius-229.+seed*66.)/108.);
        float swirl=pow(max(0.,sin(3.*phi+radius*.018-n*.078+seed*.65)),5.);
        flux+=vec3(.09,.5,1.)*(ring*(.046+.35*swirl)*mask);
        if(n<24.) {
            float shrink=1.-smoothstep(0.,24.,n);
            highp vec2 pitch=vec2(6.283185*max(d,1.)/29.,64.);
            highp vec2 cell=vec2(fract((phi-.063*n)/6.283185)*29.,(d/max(.01,shrink)-n*7.6)/64.);
            float dust=cometFlecks(cell,pitch,n,0.)*.49*smoothstep(0.,10.,n)*(1.-smoothstep(15.,24.,n));
            flux+=vec3(.36,.86,1.17)*dust*cometG((d-379.*shrink)/(219.*shrink+.1));
        }
    }
    vec3 direct=vec3(0.);
    if(n>=75. && n<=95.) {
        float age=(n-75.)*.05;
        float strength=smoothstep(75.,80.,n)*(1.-smoothstep(83.,95.,n));
        highp vec2 q=(pixel-materialParams.birth.zw)/vec2(1.,.73-.24*age);
        highp float r=length(q);
        highp float radius=42.+511.*age*(2.-age);
        highp vec2 uv=q/max(r,.01)*.57+r*.00097+n*.004;
        vec2 tex=textureLod(materialParams_grain,uv,0.).rg;
        float curls=1.54*(tex.x-.434)+.59*(tex.y-.508);
        float gap=r-radius-38.*curls;
        float fog=cometG(gap/(radius*.12+11.))*max(.0,.37+.58*curls);
        float shock=cometG(gap/(radius*.038+4.))*max(.0,.81+curls);
        direct+=strength*(vec3(1.,.61,.263)*shock*.64+vec3(1.,.93,.84)*fog*1.31);
    }
    if(n>75. && n<155.) {
        float local=exp(-d2/14792.);
        direct+=vec3(.24,.091,.024)*((1.-visible)*local);
        visible=max(visible,.30*local);
    }
    // F208 之后的梁前暖反照在环境层之上；F249 星核功率归零时只留下实物。
    if(n>208.) {
        highp vec2 t=p/vec2(318.,246.);
        float bounce=.43*smoothstep(208.,239.,n)*(1.-smoothstep(240.,249.,n));
        direct+=vec3(.94,.35,.06)*(bounce*exp(-dot(t,t)));
        // 撞梁的二次反照随接触点发亮，不能把梁上方的天幕整屏漂白。
        if(n>239.) {
            highp vec2 impact=p/vec2(207.,104.);
            float pulse=smoothstep(239.,242.,n)*(1.-smoothstep(243.,248.,n));
            direct+=vec3(2.05,1.17,.24)*(pulse*exp(-dot(impact,impact)));
        }
    }
    flux+=cometBloom(d2,size,hot,power,glow);
    direct+=flux*pow(clamp(visible,0.,1.),.76);
    vec3 scene=air.rgb+(1.-air.a)*base;
    return cometFilm(cometLinear(scene)+direct);
}
