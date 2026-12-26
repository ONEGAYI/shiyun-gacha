// 与 Lacquer.rows 同一传感器。筷尖定深，沿杆取圆截面，近边与梁、盖共同做深度测试。
float lacBell(highp float x) { return exp(-x*x); }

highp float lacDepth(highp vec2 px, highp float aspect) {
    highp vec2 uv=(px-vec2(360.,800.))/vec2(720.*aspect,-1600.)+.5;
    return .025/max(.0001,textureLod(materialParams_zMap,uv,0.).r);
}

// 双影被水面分割，风纹只扰动影子，不扰动实体。跟随两尖在湖面的垂足。
vec3 lacLake(vec3 rgb, highp vec2 px, highp float n, highp vec2 foot) {
    highp vec2 q=px-foot;
    float strength=smoothstep(130.,168.,n)*(1.-smoothstep(177.,192.,n));
    highp float h=dot(q,vec2(.52,.854));
    highp float x=dot(q,vec2(.854,-.52));
    if(h< -70. || h>575. || abs(x)>190.) return rgb;
    vec2 water=textureLod(materialParams_grain,px*vec2(.0024,.016)+vec2(.003,.009)*n,0.).rg;
    x+=19.*(water.r-.43)+5.*sin(px.y*.49+n*.32);
    float s=smoothstep(-64.,38.,h)*(1.-smoothstep(222.,565.,h));
    float bar=lacBell((abs(x)-29.-.053*h)/(17.+.036*h));
    float strip=lacBell((abs(x)-36.-.053*h)/6.)*smoothstep(.54,.84,water.g);
    return rgb*(1.-.38*s*bar*strength)+vec3(1.,.675,.31)*(.42*s*strip*strength);
}

// 侧光下偏红的深漆；近尖留出哑光的竹芯。金丝在漆内，各有亮边和下沿。
vec3 lacWood(highp float h, highp float side, highp float cap, float seed,
             float airLight, float impact, float blur) {
    highp float z=sqrt(max(.0,1.-side*side-cap*cap));
    highp vec2 uv=vec2(side*.18+seed+.004*sin(h*.48),h*.0037+seed);
    vec2 grain=textureLod(materialParams_grain,uv,0.).rg;
    float fibre=(grain.r-.43)*.17+(grain.g-.50)*.09;
    float along=clamp(.73*z-.56*side+.26*cap,0.,1.);
    float lip=smoothstep(-.92,-.71,side)*(1.-smoothstep(-.71,-.57,side));
    float shine=smoothstep(.7,5.4,h)*(1.-blur*.46);
    float key=lacBell((side+.44+.04*sin(h*.33+seed))/.114);
    float sky=lacBell((side-.72)/.18);
    float edge=smoothstep(.74,.99,-side);
    float honey=1.-smoothstep(.18,4.4,h);
    vec3 lacquer=mix(vec3(.129,.043,.038),vec3(.62,.195,.087),along);
    lacquer+=vec3(.24,.171,.071)*honey*(.25+.75*along);
    lacquer+=vec3(1.,.78,.54)*(fibre+.061*lip)*(.25+.75*z);
    lacquer+=vec3(.64,.76,.93)*(.19*sky+.07*(1.-z))*(1.+.47*airLight);
    lacquer+=vec3(1.,.84,.56)*(.17*key*shine+.26*edge+.17*cap*cap);
    lacquer+=vec3(1.,.64,.20)*(.52*impact*(1.-smoothstep(.0,4.1,h)));
    highp float band=min(abs(h-11.2)-.26,abs(h-12.06)-.09);
    float aa=.035+.12*blur;
    vec3 brass=mix(vec3(.41,.189,.033),vec3(1.,.785,.364),along);
    brass+=vec3(.27,.38,.61)*(.6*sky+key+.26*edge);
    lacquer*=.87+.13*smoothstep(.02,.16,band);
    return mix(lacquer,brass,1.-smoothstep(-aa,aa,band));
}

vec3 lacRod(vec3 rgb, highp vec2 px, highp vec4 tip, highp vec2 axis, highp vec4 clock,
            float transmit, float seed) {
    highp vec2 offset=px-tip.xy;
    highp float s=dot(offset,axis);
    highp float r=tip.w;
    highp float h=s/r;
    if(h< -5.) return rgb;
    highp vec4 gesture=materialParams.rod3;
    highp float bend=gesture.y*r*min(3.,max(h,0.)*.09)*smoothstep(.0,20.,h);
    highp float x=dot(offset,vec2(-axis.y,axis.x))-bend;
    highp float width=r*(1.+.64*smoothstep(-4.,26.,h));
    if(abs(x)>width*4.+12.) return rgb;
    highp float depth=lacDepth(px,clock.y);
    highp float f=max(materialParams.lens.x,640.);
    highp float surface=tip.z*(1.-min(s*.27/f,.26));
    highp float radiusZ=width*surface/f;
    float contact=materialParams.rod5.x;
    float flash=materialParams.rod5.y;
    if(h<5. && (contact>0. || flash>0.)) {
        highp vec2 shade=(offset-vec2(.47,.86)*r)/vec2(2.09*r,.99*r);
        float close=1.-smoothstep(.025,.19,abs(tip.z-depth));
        rgb*=1.-.57*contact*close*exp(-dot(shade,shade));
        highp float radial=length(offset)/r;
        float bounce=lacBell(radial*.39)*(1.-smoothstep(2.6,4.,radial));
        rgb+=vec3(1.,.592,.184)*(.23*flash*bounce);
    }
    // 横向快门，收尖处扩大积分范围。近端圆帽保留一条金暖的下缘。
    highp float cap=max(-s,0.)/width;
    highp float side=x/width;
    highp float dist=(length(vec2(side,cap))-1.)*width;
    highp float aa=1.08+gesture.z+gesture.w*.56;
    if(dist>aa) return rgb;
    highp float z=surface-radiusZ*sqrt(max(0.,1.-cap*cap-side*side));
    float cover=smoothstep(-.002,.002,depth-z);
    float alpha=(1.-smoothstep(-aa,aa,dist))*cover*transmit;
    vec3 wood=lacWood(h,clamp(side,-1.,1.),min(cap,1.),seed,gesture.w,flash,min(1.,aa/r));
    wood=mix(wood,vec3(.42,.52,.62),gesture.w*.15);
    return mix(rgb,wood,alpha);
}

// 葱白内壁比外表更透。椭圆底环接在顶环下方，保留中空和近侧切面。
vec3 lacOnion(vec3 rgb, highp vec2 px, highp vec4 ring, float amount) {
    highp vec2 p=(px-ring.xy)/ring.z;
    if(max(abs(p.x),abs(p.y))>1.35) return rgb;
    highp float aa=1.22/ring.z;
    p.y/=ring.w;
    highp float wave=.015*sin(9.*p.x+2.*p.y)+.011*sin(6.*p.y-2.*p.x);
    highp float outer=length(p)+wave;
    highp float inner=length(p+vec2(.023,-.009))+wave;
    highp float tall=.208*sqrt(1.-ring.w*ring.w)/ring.w;
    highp float body=length(p-vec2(0.,clamp(p.y,0.,tall)))+wave;
    highp float hole=max(inner,length(p-vec2(0.,tall))+wave);
    float mask=1.-smoothstep(-aa,aa,max(body-1.,.667-hole));
    vec3 green=mix(vec3(.12,.41,.10),vec3(.29,.69,.135),.5-.44*p.x);
    green=mix(green,vec3(.75,.90,.39),1.-smoothstep(.65-aa,.65+aa,inner));
    vec3 leaf=vec3(.596,.851,.267)+vec3(.17,.13,.12)*p.y;
    leaf+=.045*sin(p.x*31.+sin(p.y*20.));
    leaf+=vec3(.22,.19,.25)*lacBell((outer-.95)/.046);
    float cutFace=1.-smoothstep(-aa,aa,max(outer-1.,.667-inner));
    return mix(rgb,mix(green,leaf,cutFace),mask*amount);
}

vec3 lacquer16(vec3 rgb, highp vec2 px, highp vec4 clock, vec4 air, float visibility, float cut) {
    highp vec4 gesture=materialParams.rod3;
    if(gesture.x<=0.) return rgb;
    highp float n=clock.x;
    if(n>130. && n<192.) rgb=lacLake(rgb,px,n,materialParams.rod5.zw);
    float veil=mix(clamp(visibility,0.,1.),1.,smoothstep(99.,116.,n));
    float transmit=gesture.x*veil*(1.-.21*air.a*gesture.w);
    highp vec4 axes=materialParams.rod2;
    rgb=lacRod(rgb,px,materialParams.rod0,axes.xy,clock,transmit,.14);
    rgb=lacRod(rgb,px,materialParams.rod1,axes.zw,clock,transmit,.59);
    highp vec4 ring=materialParams.rod4;
    if(cut>2.5 && ring.z>0.) rgb=lacOnion(rgb,px,ring,transmit);
    return rgb;
}
