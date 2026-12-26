// 《天外一筷》上空。像素空间从筷尖指向虎口，前端透视放大，远端退焦。
// 先按拍点采样腕姿和活动筷的开合，再把像素反投到手部原画上。
vec3 celestial16(vec3 rgb, highp vec2 px, highp vec4 clock, vec4 air, float visibility, float cut) {
    highp float n=clock.x;
    if(n>=92.) return rgb;
    float enter=smoothstep(19.,36.,n);
    float openJaw=smoothstep(32.,41.,n);
    float click=smoothstep(41.,46.,n);
    float release=smoothstep(46.,54.,n);
    float fall=smoothstep(53.,70.,n);
    float chase=smoothstep(62.,86.,n);
    float through=smoothstep(68.,89.,n);
    highp float gap, angle, offset=0.;
    highp vec2 tip;
    highp float scale;
    if(cut<1.5) {
        // 第一筷：一根短半截，先提、后墩。筷尖碰齐的瞬间只顿一次。
        float lift=smoothstep(34.,42.,n);
        float bump=smoothstep(46.,50.,n);
        tip=mix(vec2(312.,878.),vec2(246.,1168.),enter);
        tip+=vec2(36.*lift-9.*click,-78.*lift+162.*click-59.*bump);
        angle=.24-.14*enter-.087*lift+.09*release;
        gap=74.+16.*openJaw-74.*click+40.*release;
        offset=43.*(1.-click);
        scale=.79+.053*enter;
    } else if(cut<2.5) {
        // 偷嘴：斜探、蓄势张开、突然试夹；松开后再压腕。
        tip=mix(vec2(413.,863.),vec2(146.,1108.),enter);
        tip+=vec2(64.*openJaw-76.*click+29.*release,-36.*openJaw+91.*click-85.*release);
        angle=.12+.212*enter-.069*openJaw+.113*click-.068*release;
        gap=82.+85.*openJaw-147.*click+109.*release;
        scale=.83+.066*enter;
    } else {
        // 揭盖见鲜：空筷轻合，手腕反向纠偏；近桌后只挑笼盖。
        float correct=smoothstep(37.,46.,n);
        tip=mix(vec2(253.,1030.),vec2(347.,1238.),enter);
        tip+=vec2(-58.,-59.)*correct+vec2(12.,26.)*release;
        angle=.22-.24*enter+.138*correct-.045*release;
        gap=76.+14.*openJaw-57.*click+29.*release;
        scale=.86+.071*enter;
    }
    // 推镜追至筷缝：杆身与握处的放大率不同，腕部先离画，筷尖再掠镜。
    tip=mix(tip,vec2(232.,1350.),fall);
    tip=mix(tip,vec2(336.3,545.),chase);
    angle=mix(angle,.282,fall);
    gap=mix(gap,83.,fall);
    scale+=.55*fall+4.72*through*through;
    highp vec2 across=vec2(cos(angle),sin(angle));
    highp vec2 d=px-tip;
    highp float height=dot(d,vec2(across.y,-across.x));
    highp float mag=max(.56,scale-height*(.000076+.00156*through));
    highp vec2 q=vec2(dot(d,across),-height)/mag;
    highp float up=-q.y;

    // 原画下端两中心 x=167.5 / 243.5，食指是活动支点；杆尾向反方向转。
    highp float lever=clamp(1.-up/1080.,-.27,1.03);
    highp float spread=(gap-76.)*lever;
    highp float width=max(.42,27.+.5*spread-.010*max(0.,up));
    float side=clamp(q.x/width,-1.,1.);
    float grip=1.-smoothstep(70.,270.,abs(q.x));
    highp vec2 src=vec2(205.5+.063*up,1481.)+q;
    src.x-=.5*spread*side*grip;
    src.y-=offset*(.5-.5*side)*grip;
    // 压下的指节和收紧的虎口；袖缘带半拍回摆。
    float press=click-release;
    highp vec2 joint=(src-vec2(158.,398.))/vec2(106.,125.);
    src+=vec2(-8.,-12.)*press*exp(-dot(joint,joint));
    float cuff=smoothstep(565.,944.,src.x)*smoothstep(373.,840.,src.y);
    src.y+=cuff*(17.*sin(.21*n)+24.*(press-fall));
    highp vec2 uv=src/vec2(1024.,1536.);
    float focus=clamp(up*.0011,0.,1.);
    float lod=clamp(.67*focus+.58*fall+1.16*through*focus-log2(mag),.0,3.);
    vec4 hand=textureLod(materialParams_hand,uv,lod);
    float edge=textureLod(materialParams_hand,uv-vec2(.0024,.00076),lod).a;
    float rim=max(.0,hand.a-edge);
    vec4 figure=hand;

    // 晨光斜穿云顶，随推镜移过虎口，漆杆左缘有窄金色反光。
    highp vec2 gust=(px-vec2(105.,316.))/vec2(532.,993.);
    gust.x-=.57*gust.y+.115*enter;
    float dawn=(1.-smoothstep(57.,83.,n))*(cut<1.5?1.:.53);
    float shafts=textureLod(materialParams_grain,vec2(.21*gust.x,.043*gust.y+.002*n),1.).r;
    float sun=dawn*exp(-1.45*dot(gust,gust))*(.39+.88*shafts);
    rgb+=vec3(.37,.18,.065)*sun*(1.-rgb);
    figure.rgb+=vec3(.125,.052,.021)*sun*figure.a;
    figure.rgb+=vec3(.46,.24,.045)*rim;
    vec3 medium=mix(vec3(.39,.52,.68),air.rgb,.45);
    float haze=focus*(.15-.085*enter+.20*fall);
    vec3 seen=mix(figure.rgb,medium*figure.a,haze);
    vec3 scene=rgb*(1.-figure.a)+seen;

    // 筷尖先入雾，视点稍后跟进。沿原体积云透射率遮挡，不依赖地面深度。
    if(n>73.) {
        float fog=smoothstep(73.,86.,n);
        highp vec2 streak=(px-tip)/vec2(1024.,2048.);
        vec2 curls=textureLod(materialParams_grain,streak+vec2(.0,.025*n),.65).rg;
        float mist=clamp(.56+1.24*(curls.r-.434)+.68*(curls.g-.508),0.,1.);
        float engulf=smoothstep(78.,88.,n+3.*(mist-.5)+1.2*streak.y);
        float veil=mix(1.,.66+.34*visibility,fog)*(1.-engulf);
        scene=mix(rgb,scene,veil);
        float wisp=mist*fog*(1.-smoothstep(86.,92.,n));
        scene=mix(scene,air.rgb*.76+vec3(.18,.225,.26),.43*wisp);
    }
    return scene;
}
