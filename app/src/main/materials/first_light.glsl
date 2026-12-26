// 同一片近景蒸汽涌向镜头，又从同一颗星的背光中分开。
// 两台机位共用 1600 高的传感器坐标；遮挡期间只绘制其中一个场景。
vec4 firstLight(highp vec2 uv,highp float aspect,highp vec4 launch) {
    highp float n=launch.x;
    highp vec2 p=(uv-.5)*vec2(aspect,1.)*(1600./720.);
    highp vec2 toSpark=p-launch.zw/720.;
    float distanceToSpark=length(toSpark);
    bool follow=materialParams.board>.5;
    float chill=follow ? smoothstep(11.,24.,n) : smoothstep(9.,21.,n);
    float gap=smoothstep(2.,8.,n)*(1.-smoothstep(10.,18.,n));
    float lift=smoothstep(6.,22.,n);
    vec2 source=p-vec2(.036,-.046-.18*lift);
    // 盖沿的散射只留在真实缝隙附近。先亮一点，而后是窄缝两侧。
    // 相机越过提梁，发光的缝跟着笼身向下退出；只让脱离的火星穿过近景。
    float seam=source.y-.44*source.x*source.x;
    if(follow) seam+=.91*smoothstep(8.,20.,n)-.064*smoothstep(3.,8.,n);
    float edge=exp(-abs(seam)*20.)*exp(-7.*source.x*source.x);
    vec3 amber=vec3(1.,.58,.22);
    vec3 gleam=amber*edge*gap*.54;
    if(n<=5.) return vec4(gleam,0.);
    // 三个不同流速的体层，卷边各自按视差扩张，避免整屏调透明度。
    float air=launch.y;
    if(follow && n<22.) air=smoothstep(7.,20.,n);
    float rise=(n-6.)*.031;
    vec2 core=mix(source,toSpark,smoothstep(9.,23.,n));
    float r=length(core);
    vec2 q=core/(.72+.64*rise);
    vec2 bent=q+vec2(-q.y,q.x)*(.53*exp(-2.3*r)+.075*rise);
    highp vec2 wind=vec2(.423+.043*rise,.61-.186*rise);
    vec2 roll=textureLod(materialParams_grain,.48*bent+wind,1.25).rg-vec2(.43,.50);
    vec2 twist=vec2(.26*roll.x-.099*roll.y,.31*roll.x);
    vec3 eddy=textureLod(materialParams_grain,1.05*bent+twist+wind*1.43,1.15).rgb;
    float curl=roll.x+.51*(eddy.r-.43)+.26*roll.y;
    float lace=textureLod(materialParams_grain,
        vec2(-.51*bent.x+.61*bent.y,bent.y+.21*bent.x)+twist*1.6-wind*.87,1.9).r;
    float body=clamp(.53+curl+.4*(lace-.44),0.,1.);
    // 靠近时沿两肩扑向镜头；越过镜片后，中心空腔先露出背后的天。
    float wave=.24*curl+.105*(lace-.5);
    float front=n<22. ? air*1.92-.32-length(source*vec2(.75,1.04))+wave :
        distanceToSpark+.31-(1.-air)*2.52+wave;
    if(follow && n<22.) {
        float slant=p.y+.23*p.x;
        front=air*2.84-1.33-slant-.12*abs(p.x)+1.41*wave;
    }
    float mask=smoothstep(-.26,.25,front);
    mask=mix(mask,1.,smoothstep(.94,1.,air));
    mask*=smoothstep(0.,.10,air);
    float silver=exp(-abs(front)*12.)*smoothstep(.18,.73,body);
    vec3 dark=mix(vec3(.243,.168,.111),vec3(.025,.071,.17),chill);
    vec3 light=mix(vec3(.99,.76,.52),vec3(.56,.765,.96),chill);
    vec3 cloud=mix(dark,light,.11+.72*body);
    cloud+=light*(.26*silver+.09*(eddy.g-.54));
    if(follow) {
        // 两色光在不同深度交棒。远侧先蓝，近面还沾着提梁的暖光，避免逐像素
        // 在同一时刻穿过中灰。切面随升汽掠过镜头，不是全屏改色。
        float bank=.46+1.04*p.y-.21*p.x+1.64*wave-.24*(body-.5);
        float cool=smoothstep(.33,.95,(n-10.)*.104+.36*bank);
        float facing=.075+.83*body*body;
        vec3 night=mix(vec3(.031,.074,.185),vec3(.48,.71,.952),facing);
        vec3 warm=mix(vec3(.143,.068,.034),vec3(1.,.707,.399),.21+.76*body);
        cloud=mix(warm,night,cool);
        float crest=exp(-abs(bank-.14)*4.3)*(1.-smoothstep(14.,23.,n));
        cloud+=vec3(1.,.44,.136)*(.2+.64*body)*crest;
        cloud+=mix(vec3(1.,.69,.38),vec3(.47,.768,1.),cool)*(.32*silver+.11*(eddy.g-.54));
    }
    // 暖色反照逐步交给高空青焰。只有一颗光心，最后十格逐像素露出原星。
    vec3 flame=mix(vec3(1.,.48,.11),vec3(.23,.61,1.),chill);
    if(follow) flame=mix(vec3(1.,.48,.09),vec3(.173,.639,1.),smoothstep(18.,23.,n));
    float born=smoothstep(5.,12.,n);
    float halo=exp(-distanceToSpark*6.7);
    cloud+=flame*(.91*halo)*(1.5-.74*body);
    float hot=exp(-distanceToSpark*72.)+1.12*exp(-distanceToSpark*190.);
    float streak=exp(-abs(toSpark.y+.043*toSpark.x)*161.)*exp(-abs(toSpark.x)*9.);
    float star=born*(1.-smoothstep(24.,31.,n));
    if(follow) {
        float sprint=smoothstep(7.,13.,n)*(1.-smoothstep(14.,20.,n));
        vec2 tail=vec2(toSpark.x-.37*toSpark.y,toSpark.y);
        float thread=exp(-abs(tail.x)*141.-abs(tail.y)*7.)*step(tail.y,0.);
        gleam+=flame*sprint*(.12*halo+.62*thread);
        cloud*=.82+.23*body;
    }
    gleam+=star*(vec3(1.,.99,.92)*hot+flame*(.41*halo+.42*streak));
    return vec4(cloud*mask+gleam,mask);
}
