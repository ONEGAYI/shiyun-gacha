// 归一化视线 q.xy，z=1，w=逆深度。向量已在 Kotlin 端按本帧焦距、快门积分时间求差。
highp vec2 drift13(highp vec4 q) {
    highp vec3 v;
    highp vec4 actor=materialParams.actor;
    highp vec3 r=q.xyz-actor.xyz*q.w;
    if(actor.w>0. && dot(r,r)<actor.w*actor.w*q.w*q.w &&
        abs(dot(r,materialParams.cap.xyz))<materialParams.cap.w*q.w) {
        v=vec3(dot(q,materialParams.moveX),dot(q,materialParams.moveY),dot(q,materialParams.moveZ));
    } else {
        v=vec3(dot(q,materialParams.viewX),dot(q,materialParams.viewY),dot(q,materialParams.viewZ));
    }
    highp vec2 delta=v.xy-v.z*q.xy;
    return delta*min(1.,72./max(1.,length(delta)));
}

highp float inverseZ13(highp vec2 uv) {
    return textureLod(materialParams_zMap,uv,0.).r*materialParams.lens.w;
}

// 焦平面为零，负值为近景。正值对应远街屋脊和天空。
highp float disk13(highp float invZ) {
    return clamp(materialParams.lens.z*(1.-materialParams.lens.y*invZ),-32.,28.);
}

vec3 exposure13(highp vec2 uv,highp vec4 clock) {
    highp vec2 sensor=vec2(720.*clock.y,1600.);
    highp float z=inverseZ13(uv);
    highp vec4 q=vec4((uv-.5)*sensor/materialParams.lens.x,1.,z);
    highp float coc=disk13(z);
    highp float radius=abs(coc);
    highp vec2 sweep=drift13(q);
    // 失手后盖沿往屏幕下方退。只按中心深度聚拢会把焦外的盖沿剪成硬边；
    // 朝下探一次实景深度，让近景的光圈和快门足迹也覆盖到上方的后景像素。
    float spill=0.;
    if(clock.x>348. && clock.x<=374.) {
        highp float probe=inverseZ13(uv-vec2(0.,32./sensor.y));
        highp float lid=materialParams.actor.z;
        if(abs(1.-lid*probe)<.23*probe) {
            highp float blur=-disk13(probe);
            spill=smoothstep(4.,15.,blur);
            radius=mix(radius,max(radius,blur),spill);
            sweep=mix(sweep,drift13(vec4(q.xyz,probe)),spill);
        }
    }
    highp float speed=length(sweep);
    vec3 rgb=textureLod(materialParams_plate,uv,0.).rgb;
    if(radius<.58 && speed<.88) return rgb;

    // 均匀穿过快门的时间序列与黄金角取点交错；每个清晰度档保留透视和遮挡。
    float size=max(radius,speed*.53);
    int taps=size<2. ? 4 : (size<5. ? 7 : (clock.w<.25 ? 8 : (clock.w<.75 ? 14 : 22)));
    highp float stride=1./float(taps);
    highp vec2 polar=vec2(.932327,.361615);
    highp float weight=clamp(1.5-.33*size,.28,1.);
    highp vec3 accum=rgb*rgb*weight;
    bool broad=radius>4.25;
    for(int i=0; i<22; i++) {
        if(i==taps) break;
        highp float time=(float(i)+.5)*stride;
        highp float rad=sqrt(fract(float(i)*.381966+.29));
        highp vec2 locator=uv+((time-.5)*sweep+polar*rad*radius)/sensor;
        polar=mat2(-.737369,.67549,-.67549,-.737369)*polar;
        highp float other=disk13(inverseZ13(locator));
        // 锐利的竹梁不能被后景抹掉；遮住巷子的是实体，不能当作远处散景的光源。
        float reach=smoothstep(-.35,1.35,abs(other)-rad*radius+1.12);
        float separate=1.-smoothstep(1.5,6.0,abs(coc-other));
        float allow=mix(mix(reach,separate,smoothstep(0.,4.,coc)),1.,spill);
        float blend=mix(allow,1.,clamp((speed*.085)/(1.+radius),0.,.68));
        vec3 c;
        if(broad) c=textureLod(materialParams_bokeh,locator,0.).rgb;
        else c=textureLod(materialParams_plate,locator,0.).rgb;
        float gain=blend*(1.+.64*smoothstep(.54,.93,max(c.r,c.g)));
        accum+=c*c*gain;
        weight+=gain;
    }
    return sqrt(accum/weight);
}
