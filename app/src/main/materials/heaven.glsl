// V12 bank.cuh：输入为桌景的世界坐标。RGB 预乘 sqrt(density/2)，
// 保留稀疏边沿；31 个深度切面，最后一格留给笼腰的风切噪声及高空卷丝。
highp vec2 stratusTile(highp vec2 xy) {
    highp vec2 local=clamp((xy+vec2(2.25,.5))/vec2(6.,8.),0.,1.);
    return (local*vec2(191.,223.)+.5)/vec2(1536.,896.);
}
vec4 stratusVoxel(highp vec3 p) {
    highp float k=clamp(p.z/.075+15.,0.,29.999);
    highp vec2 index=floor(k)+vec2(0.,1.);
    highp vec2 col=mod(index,8.)*.125;
    highp vec2 row=floor(index*.125)*.25;
    highp vec2 tile=stratusTile(p.xy);
    vec4 a=textureLod(materialParams_bankField,tile+vec2(col.x,row.x),0.);
    vec4 b=textureLod(materialParams_bankField,tile+vec2(col.y,row.y),0.);
    return mix(a,b,fract(k));
}

float stratusSkim(highp vec2 foot,highp vec3 center,highp float drift) {
    float r=length(foot);
    if(r>=1.36) return 1.;
    float knot=textureLod(materialParams_bankField,stratusTile(center.xy)+vec2(.875,.75),0.).r*2.-1.;
    float rake=mix(.76,-.91,smoothstep(-.83,-.40,drift))*foot.x-.47*foot.y;
    float skim=smoothstep(-.11,.86,rake+.74*knot);
    float veil=smoothstep(.82,1.21-.19*smoothstep(.02,.84,-foot.x),r)*skim;
    float thread=smoothstep(.16,.71,r)*smoothstep(-.39,.47,knot+.36*skim)*.16;
    float fringe=smoothstep(.82,1.36,r+.33*knot*smoothstep(.82,1.02,r)*(1.-smoothstep(1.22,1.36,r)));
    return mix(veil+(1.-veil)*thread,1.,fringe);
}

// 按 shore.glsl 的同一条射线、同一深度求掠过量；不再把雾当作选景权重。
// 返回线性预乘；星光穿过雾的相位项在外部计算，不让岸边云纱压灭星核。
vec4 stratusBank(highp vec3 eye,highp vec3 ray,highp vec4 clock,highp float dist) {
    if(clock.z<=136. || clock.z>=192.) return vec4(0.);
    highp float mid;
    highp vec3 center=bankCenter13(eye,ray,clock,mid);
    highp float radius=abs(center.x-bankOffset13(center.y));
    if(radius>1.84) return vec4(0.);
    float skim=stratusSkim(bankSpace13(eye+ray*dist).xz,center,bankDrift13(clock.z));
    if(ISLAND_BOARD>.5) {
        skim*=.14+.86*smoothstep(1.12,1.36,length((eye+ray*dist).xz));
        float release=smoothstep(191.,194.,clock.x);
        float gust=1.-smoothstep(189.,191.,clock.x);
        skim*=1.-smoothstep(.65+.13*(gust+release),1.02+.26*gust+.64*release,radius);
    }
    if(skim<=0.) return vec4(0.);
    highp vec3 dir=bankSpace13(ray);
    highp float halfDepth=min(1.52,.84/max(.23,-dir.z));
    int count=8+int(8.*clock.w);
    highp float dt=2.*halfDepth/float(count);
    vec3 sum=vec3(0.);
    float trans=1.;
    // 短曝光。以相邻深度对称分配快门两侧的微量风移，不改中间时刻的脊线。
    float wake=.47*smoothstep(168.,180.,clock.z);
    highp float shift=.019+.009*(1.-smoothstep(152.,159.,clock.z));
    for(int i=0;i<16;i++){
        highp float t=dt*(float(i)+.5)-halfDepth;
        if(i>=count || trans<.002 || mid+t>dist) break;
        highp vec3 p=center+dir*t;
        // 只拓宽靠近上沿的厚云截面，不放大笼腰的细丝。
        float shoulder=.17*smoothstep(2.1,4.45,p.y);
        p.x=mix(p.x,bankOffset13(p.y),shoulder+wake*(1.-shoulder));
        p.x+=shift;
        shift=-shift;
        vec4 field=stratusVoxel(p);
        float absorb=trans*(1.-exp(-42.*dt*field.a*field.a));
        sum+=field.rgb*(.4*absorb/max(.001,field.a));
        trans-=absorb;
    }
    return vec4(sum,1.-trans)*skim;
}

// sRGB 显示域中的预乘层。使用原片柔肩曲线一次，避免对透明处的余辉二次曝光。
vec4 stratusEncode(vec3 rgb,float alpha) {
    vec3 s=.82*rgb/max(.001,alpha);
    vec3 mapped=s*(2.51*s+.03)/(s*(2.43*s+.59)+.14);
    return vec4(pow(clamp(mapped,0.,1.),vec3(1./2.2))*alpha,alpha);
}

// 云底的斜光和近岸浮絮来自两段空间。远处由高空坐标决定散射色，
// 近处沿桌景坐标推进。压低共用笼屉上的雾量，让竹纹从中心透出。
vec4 stratusShore(highp vec2 screen,highp vec3 ray,highp vec4 clock) {
    highp float n=clock.x;
    highp float travel=clock.z;
    highp vec3 eye=materialParams.eye;
    highp float dist=eye.y/max(.013,-ray.y);
    highp vec3 foot=eye+ray*min(68.,dist);
    float r=length(foot.xz);
    float edge=smoothstep(.29,.98,abs(2.*screen.x-1.));
    highp vec3 q=eye+ray*(.67*min(dist,10.8));
    vec2 wind=textureLod(materialParams_grain,
        (q.xz+vec2(.016*n,.37*q.y))*.079,0.).rg;
    float gust=(wind.r-.434)*1.56;
    float pass=(1.-smoothstep(153.,184.,travel));
    float haze=(.084+.115*edge+.09*(wind.g-.51))*pass;
    float fleck=0.;
    vec3 mist=vec3(0.);
    float fade=smoothstep(101.,128.,n)*(1.-smoothstep(155.,220.,n));
    int count=3+int(4.*clock.w);
    for(int i=0;i<7;i++){
        if(i>=count) break;
        float k=(float(i)+.47)/float(count);
        if(travel<184.) {
            highp vec3 a=eye+ray*((.244+.64*k)*min(12.1,dist));
            highp vec3 adv=a+vec3(.016,-.001,.027)*n;
            vec2 curl=textureLod(materialParams_grain,
                (adv.xz+adv.y*vec2(.65,-.83))*.084,0.).rg;
            float pad=smoothstep(.05,.63,1.3*(curl.r-.434)+.78*(curl.g-.51)-.124*(a.y-4.));
            fleck+=pad*smoothstep(.83,3.15,length(a.xz));
        }
        highp vec3 a=materialParams.airEye.xyz+ray*(9.84*k);
        vec2 dust=textureLod(materialParams_grain,
            (a.xz+vec2(-.34,.30)*a.y+vec2(0.,.012*n))*.054,0.).rg;
        vec3 tint=mix(vec3(.034,.073,.148),vec3(.20,.124,.052),smoothstep(.38,.7,dust.g));
        mist+=tint*smoothstep(.35,.77,dust.r);
    }
    fleck*=11./float(count)*smoothstep(100.,123.,travel)*(1.-smoothstep(142.,184.,travel));
    haze+=fleck*(.067+.15*edge)*(.43+.38*edge)*smoothstep(1.2,3.5,r);
    float opacity=1.-exp(-max(haze,0.));
    vec3 blue=mix(vec3(.092,.166,.239),vec3(.289,.323,.37),clamp(.33+gust,0.,1.));
    vec4 air=vec4(blue,1.)*opacity;
    if(street13(eye,ray,clock)){
        float soft=(.12+.058*gust)*smoothstep(-.51,-.128,ray.y)*(1.-smoothstep(7.1,16.,eye.y))
                  *(1.-smoothstep(195.,219.,travel));
        air=mix(air,vec4(.096,.155,.216,1.),soft);
        // 豆浆蒸汽：限于杯口附近，在视线穿过杯后前缘的深度区间取样。
        if(travel>=154. && travel<207. && ray.z<-.05) {
            highp vec3 a=eye+ray*((1.07+eye.z)/(-ray.z));
            if(abs(a.x+1.54)<1.5 && a.y>-.25 && a.y<3.1){
                float steam=0.;
                for(int i=0;i<5;i++){
                    highp vec3 b=a+ray*((float(i)-2.)*.198/(-ray.z));
                    float rise=b.y-.349;
                    float waft=textureLod(materialParams_grain,
                        (b.xy+vec2(.009,-.061)*n+b.z*vec2(.42,.69))*.186,0.).g*1.57-.79;
                    vec2 uv=(b.xz+vec2(1.54-.116*rise-.149*sin(4.*rise-.089*n)+.163*waft,
                        1.07+.092*waft))/max(.18,.33+.074*rise);
                    steam+=exp(-dot(uv,uv))*smoothstep(-.376,.67,waft)*
                        (1.-smoothstep(.29,2.04,rise))*step(0.,rise)*.39;
                }
                air=mix(air,vec4(.46,.36,.276,1.),min(1.,steam*smoothstep(154.,177.,travel)));
            }
        }
    }
    // 笼口的热流把冷雾托向两边；按笼盖和碗口各自的高度求射线交点，
    // 否则俯角变缓时，用落在地面的影子避让会让第二道风卷重新盖住提梁。
    float cap=0., cup=0.;
    if(ISLAND_BOARD>.5 && ray.y<-.24) {
        vec2 roof=(eye+ray*((eye.y-1.10)/-ray.y)).xz;
        vec2 lip=(eye+ray*((eye.y-.46)/-ray.y)).xz;
        cap=1.-smoothstep(.81,1.21,length(roof));
        cup=1.-smoothstep(.57,.87,length(lip+vec2(1.55,1.07)));
    }
    // 同一片横雾抵住碗口，向左后方卷走。青花碗从它后面露出，桌沿稍后才到。
    if(n>117. && n<191. && ray.y<-.24) {
        float height=ISLAND_BOARD>.5 ? .57 : 1.31;
        vec2 a=(eye+ray*((eye.y-height)/-ray.y)).xz;
        vec2 rel=a+vec2(1.12,.47);
        float distToEdge=dot(rel,vec2(.84,.543));
        float sweep=ISLAND_BOARD>.5 ? smoothstep(176.,186.,n) : smoothstep(164.,184.,n);
        if(distToEdge<1.73 && dot(rel,rel)<11.) {
            vec2 adv=(a+vec2(.012*n+.44*sweep,-.009*n+.68*sweep))*.18;
            vec3 roll=textureLod(materialParams_grain,adv,1.12).rgb;
            float lace=textureLod(materialParams_grain,adv*1.8+.14*roll.gr,1.4).r;
            float ridge=distToEdge+1.83*sweep+.36*(roll.r-.43)+.149*(lace-.45);
            if(ISLAND_BOARD>.5) ridge+=.29*(1.-sweep);
            float sheet=1.-smoothstep(.525,1.15,ridge);
            sheet*=1.-smoothstep(1.52,3.25,length(rel)+.36*roll.g);
            sheet*=smoothstep(117.,140.,n)*(1.-smoothstep(183.,191.,n));
            sheet*=1.-.95*cap*(1.-cup);
            vec3 pearl=mix(vec3(.064,.121,.213),vec3(.35,.392,.41),
                clamp(roll.r+.44*(lace-.44)+.32*(roll.g-.48),0.,1.));
            air=mix(air,vec4(pearl,1.),sheet);
        }
    }
    vec4 bank=stratusBank(eye,ray,clock,dist);
    if(ISLAND_BOARD>.5) bank*=1.-.92*max(cap,cup);
    if(bank.a>0.) {
        vec3 delta=normalize(materialParams.airStar.xyz-materialParams.airEye.xyz)-ray;
        float amber=exp(-23.62*dot(delta,delta))*(.57+.63*(1.-bank.a)*(1.-bank.a));
        bank.rgb+=vec3(.179,.068,.016)*(amber*bank.a);
    }
    air=bank+air*(1.-bank.a);
    air.rgb*=vec3(.85+.11*smoothstep(133.,184.,travel),.956,1.034)*.97;
    // 将空气中的加性斜光折算到显示域的低消光散射层。
    mist*=2.24/float(count)*fade*(.13+.54*smoothstep(.06,.43,abs(screen.x-.5)));
    float alpha=.84*max(mist.r,max(mist.g,mist.b))*(1.-air.a);
    air.rgb+=mist+.13*alpha;
    air.a+=alpha;
    return stratusEncode(air.rgb,air.a);
}

// 单层积云，Y 向上。高度切片采用非均匀平面坐标：云孔附近每格约 0.11，
// 向边缘渐疏；相邻切片各作一次双线性查询，始终在格内半个纹素处截止。
vec4 stratusField(highp vec3 p) {
    highp float layer=clamp((p.y+16.)*2.5,0.,54.999);
    highp vec2 uv=clamp(p.xz/(abs(p.xz)+vec2(13.,18.))*.625+.5,0.,1.);
    highp vec2 local=(uv*191.+.5)/192.;
    highp vec2 index=floor(layer)+vec2(0.,1.);
    highp vec2 col=mod(index,8.);
    highp vec2 row=floor(index*.125);
    highp vec2 scale=vec2(.125,1./7.);
    vec4 a=textureLod(materialParams_cloud,(local+vec2(col.x,row.x))*scale,0.);
    vec4 b=textureLod(materialParams_cloud,(local+vec2(col.y,row.y))*scale,0.);
    return mix(a,b,fract(layer));
}

vec4 heaven(highp vec2 screen, highp vec4 clock, out float starVisibility) {
    highp float n=clock.x;
    starVisibility=1.;
    if(n>=220.) return vec4(0.);
    highp vec3 eye=materialParams.airEye.xyz;
    highp vec3 star=materialParams.airStar.xyz;
    highp vec2 focal=(screen-.5)*vec2(720.,-1600.)/materialParams.airEye.w;
    highp vec3 ray=normalize(materialParams.airFront+
        focal.x*materialParams.airRight+focal.y*materialParams.airUp);
    vec4 shore=vec4(0.);
    if(n>99.) shore=stratusShore(screen,ray,clock)*smoothstep(99.,105.,n);
    if(n>=157.) return shore;
    highp float depth=materialParams.airStar.w/dot(ray,materialParams.airFront);
    // 云底退出不是透明度淡化：相机沿实际轨道下落，云体随上升气流抬高。
    highp float rise=4.62*smoothstep(109.,148.,n);
    highp float slope=max(.042,-ray.y);
    highp float entry=max(.25,(eye.y-rise-5.1)/slope);
    highp float limit=min(72.,(eye.y-rise+16.)/slope);
    if(limit<=entry) return shore;
    float wave=smoothstep(75.,86.,n);
    float cut=smoothstep(75.,83.,n);
    float impact=smoothstep(72.,80.,n)*(1.-smoothstep(80.,94.,n));
    float inside=smoothstep(79.,88.,n);
    float silver=inside*(1.-smoothstep(128.,147.,n));
    // 只在穿越近壁时积分散焦光瓣。背光面按视线朝向接收穿透的暖光。
    float passage=smoothstep(84.,91.,n)*(1.-smoothstep(99.,112.,n));
    float backlight=passage*(1.-smoothstep(90.,101.,n))*smoothstep(.61,.94,
        dot(ray,vec3(-.41,.14,-.9)));
    float morning=smoothstep(47.,91.,n);
    vec3 sunTint=mix(vec3(.123,.209,.363),vec3(.78,.86,1.08),morning);
    float phase=pow(max(0.,dot(ray,vec3(-.327,.231,-.916))),6.);
    float across=smoothstep(79.,88.,n)*(1.-smoothstep(99.,116.,n));
    highp float elapsed=n-80.;
    highp float front=1.-.374375*elapsed+.0008391*elapsed*elapsed;
    highp vec2 pixel=screen*vec2(720.,1600.);
    float jitter=textureLod(materialParams_grain,pixel/512.,0.).a;
    float detail=clock.w;
    float spacing=1./(1.+detail);
    // 穿入云腹后，省电档的 12 步在浅俯角会先耗尽。仅延长仍在云内的远段，
    // 保留近壁步距；最后一次采样仍按下面的实际云底截断。
    float farStride=detail==0. ? .24*smoothstep(0.,3.,rise-eye.y)*smoothstep(16.,24.,limit) : 0.;
    highp float t=entry;
    float trans=1.;
    vec3 sum=vec3(0.);
    int count=12+int(12.*detail);
    for(int i=0;i<24;i++) {
        if(i>=count || t>=limit || trans<.009) break;
        // 近壁小步追踪，进入云腹后沿视线逐步拉开间距，确保三档都到达远壁。
        highp float dt=spacing*mix(1./max(slope,.27),min(4.2,.51+.075*t+.012*t*t),inside);
        dt*=1.+farStride*smoothstep(5.,10.,t);
        // 积分最后一段只走到云底；越过末端切片时不会整步跳变。
        dt=min(dt,limit-t);
        highp float sampleT=t+(.46+.08*jitter)*dt;
        highp vec3 world=eye+ray*sampleT;
        highp vec3 p=world-vec3(0.,rise,0.);
        t+=dt;
        // 沿通道壁卷起的气流改变世界采样点。用同一风场打散体素格边缘。
        highp vec3 q=p+vec3(.003,0.,-.002)*(n-78.);
        vec3 wind=textureLod(materialParams_grain,
            (q.xz+q.y*vec2(.31,-.47))*.066,0.).rgb-vec3(.434,.508,.504);
        // 向云底的陡射线掠过近壁，随光程增加收窄滤波，不影响出云后的湖面。
        float range=sampleT/depth;
        float defocus=passage*max(.20*(1.-smoothstep(.30,.89,range)),
            .68*smoothstep(.64,.94,-ray.y)*(1.-smoothstep(1.08,1.8,range)));
        wind*=1.-.95*defocus;
        q+=wind*(.23+.11*inside);
        float bend=0.,advance=0.,hole=0.;
        if(wave>0.) {
            vec2 radialOffset=p.xz-vec2(.295,.087)*(p.y-1.);
            float lip=(length(radialOffset)-3.35)*.87;
            float head=wave*exp(-lip*lip)*smoothstep(-4.,0.,p.y);
            q.y-=1.64*head;
            // 云孔与星核共用轴线；按原片沿高度增加开口，弯曲只发生在近壁。
            float shear=clamp((1.-p.y)/13.,0.,1.);
            vec2 slopeAxis=vec2(-3.18+shear*(.36+2.81*shear),6.8+7.7*shear);
            float alongAxis=clamp(dot(radialOffset,slopeAxis)/dot(slopeAxis,slopeAxis),0.,1.);
            float rho=length(radialOffset-alongAxis*slopeAxis);
            float gap=rho-2.65;
            bend=.72*cut*exp(-gap*gap*.6724)*sin(.83*p.y+.16*n);
            q.xz+=vec2(1.,.69)*bend;
            float under=min(0.,p.y-front);
            advance=length(vec2(rho,under))-rho;
            hole=cut*smoothstep(-4.6,-.42,under);
        }
        vec4 field=stratusField(q);
        float tunnel=(field.b-.5)*2.857+advance+.33*bend;
        float solid=(field.r-.5)*2.857;
        float raw=mix(solid,min(solid,tunnel),hole)+.16*wind.g+.07*wind.b;
        float wisp=0.;
        // 星核前掠过的一绺，入口湍流由三层世界空间切面内插。
        if(across>0. && abs(p.y)<2.) {
            highp vec3 c=p*1.28+vec3(.034*n,0.,0.);
            vec2 uv=clamp((c.xz+vec2(4.,1.))/vec2(11.,6.),0.,1.);
            vec3 layers=textureLod(materialParams_bankField,
                vec2(.875,.75)+(uv*vec2(191.,223.)+.5)/vec2(1536.,896.),0.).gba;
            float curl=2.*mix(layers.y,c.y<0.?layers.x:layers.z,min(1.,abs(c.y)/.62))-1.;
            vec3 puff=vec3((p.x+1.56)/2.36,(p.y-.16-.25*sin(p.x*1.7+.043*n)+curl*.72)/.43,
                           (p.z-1.59-.34*curl)/.76);
            wisp=1.98*max(0.,exp(-dot(puff,puff))*(.65+.43*curl)*across-.017);
        }
        // 有限步长覆盖的界面宽度。按本段光程软化亚体素轮廓，抑制斜向穿层的条纹。
        float footprint=min(.35,.109*dt)+.21*defocus;
        float density=max(wisp,smoothstep(-.082-footprint,.55+footprint,raw))*smoothstep(.22,1.68,sampleT);
        float mist=.009*clamp(.58+1.28*wind.r,0.,1.)*smoothstep(-17.,-9.,p.y)*(1.-smoothstep(0.,5.,p.y));
        density=max(density,mist*hole);
        density*=smoothstep(-16.,-14.7,p.y+wind.b*.31);
        if(density<.001) continue;
        float scatter=trans*(1.-exp(-2.55*dt*density));
        trans-=scatter;
        // 星核落在步内时只积分前半段，避免穿出云壁瞬间透光率跳变。
        if(t<=depth) starVisibility=trans;
        else if(t-dt<depth) starVisibility*=exp(-2.55*(depth-t+dt)*density);

        // G 存向日光深的指数，A 为斜射蓝光可见度。近壁暖光只来自同一颗星。
        float direct=field.g*field.g*field.g;
        float bounce=sqrt(field.g);
        float face=smoothstep(.012,.13,density);
        field.a=mix(field.a,.29,.66*defocus);
        direct=mix(.044,direct,face);
        bounce=mix(.536,bounce,face);
        vec3 ambient=mix(vec3(.009,.020,.055),vec3(.082,.196,.522),smoothstep(-4.,4.2,p.y));
        vec3 lit=ambient*(.68+.32*bounce)+vec3(.20,.092,.0428)*bounce+
             vec3(1.,.695,.425)*(direct*(1.29+2.4*phase));
        lit*=sunTint;
        lit+=vec3(.55,.43,.33)*backlight;
        // 切开云壁后增加的间接光按可见天光和薄层散射计算。
        lit+=vec3(.058,.068,.104)*cut*(.25+.75*field.a)*(1.-.6*density);
        lit+=vec3(.085,.27,.66)*(silver*field.a*face);
        lit+=vec3(.051,.143,.19)*(1.-smoothstep(-14.,-5.,p.y));
        highp vec3 delta=world-star;
        float dist=length(delta);
        vec3 axis=vec3(.282,.956,.083);
        float along=max(0.,dot(delta,axis));
        float radial=length(delta-axis*along);
        float hot=(9.5+13.*impact)*exp(-dist*.246)/(dist*dist+.92);
        float wake=2.4*exp(-radial*.53-along*.19)*smoothstep(0.,2.,along);
        float rim=1.-density*.63;
        float wall=mix(.82,.88+.89*field.a+.48*rim*rim,silver);
        lit+=vec3(1.,.39,.093)*((hot+wake)*wall);
        vec3 diffuse=vec3(.235,.153,.163)+vec3(.15,.16,.18)*smoothstep(-5.,3.,p.y);
        lit=mix(lit,diffuse,.28*defocus);
        sum+=mix(lit,vec3(.056,.12,.247),1.-exp(-max(sampleT-14.,0.)*.009))*scatter;
    }

    // 在云腹后仍有远侧云墙；星先冲破底缘，随后打开通向真实湖面的视线。
    float blocked=trans*(1.-smoothstep(92.,102.,n));
    sum+=blocked*mix(vec3(.019,.028,.074),vec3(.095,.126,.241),morning);
    float alpha=1.-trans+blocked;
    float dip=smoothstep(115.,132.,n)*smoothstep(-.77,-.18,ray.y);
    float remain=1.-smoothstep(139.,181.,n);
    vec3 shade=sum/(1.+2.9*max(max(sum.r,sum.g),sum.b));
    sum=mix(sum,(.69*shade+vec3(.044,.081,.135)*alpha)*(.83*remain),dip);
    alpha*=mix(1.,remain*.78,dip);
    // 明亮的薄云叠到暗湖时，线性混合后的柔肩曲线比两个显示色直接插值更亮。
    // 用透射率和局部散射估计混色响应；全透明和全不透明两端不作修正。
    float thin=alpha*(1.-alpha);
    sum+=vec3(.085,.095,.12)*thin;
    alpha+=.18*thin;
    vec4 cloud=stratusEncode(sum,alpha);
    return cloud+shore*(1.-alpha);
}
