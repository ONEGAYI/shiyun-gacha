// 凝珠留在镜片坐标，不跟着竹纹爬。盖沿在相机空间扫过镜片，擦开刚凝起的水膜。
vec3 condensation(vec3 scene,highp vec2 uv,highp vec4 clock) {
    float n=clock.x;
    highp vec2 px=(uv-.5)*vec2(720.*clock.y,1600.);
    float first=exp(-max(0.,n-288.)*.24);
    float steam=smoothstep(287.5,291.,n)*(1.-smoothstep(364.,397.,n));
    vec2 damp=textureLod(materialParams_grain,uv*vec2(.54,1.12)+vec2(.22,.043),1.4).rg;
    highp vec4 lid=materialParams.actor;
    highp float rim=-960.;
    if(lid.w>.8) {
        highp float scale=materialParams.lens.x/max(.025,lid.z);
        highp float dx=px.x/scale-lid.x;
        rim=scale*(lid.y+sqrt(max(0.,1.-dx*dx)));
    }
    float trail=px.y-rim;
    float wiped=smoothstep(-8.,21.,trail)*(1.-smoothstep(631.,739.,px.y+.28*abs(px.x)));
    float line=textureLod(materialParams_grain,px*vec2(.00249,.00009),1.13).r;
    float edge=smoothstep(134.,379.,abs(px.x)+92.*(damp.g-.53));
    float fog=.073+.22*edge+.17*damp.r;
    fog*=1.-wiped*(.87-.31*smoothstep(.54,.62,line));
    float front=exp(-abs(trail)*.027)*(.5+.48*damp.r);
    if(materialParams.board>.5) {
        // 水膜先聚成一道湿边，刮过处只剩断续细线。珠光不能把两次回抓糊成一坨。
        float threads=smoothstep(.52,.675,line)*smoothstep(.22,.59,damp.g);
        float wake=smoothstep(2.,27.,trail)*(1.-smoothstep(94.,325.,trail));
        fog*=.67;
        fog+=wake*threads*.33;
        front+=exp(-abs(trail-5.-5.*damp.g)*.19)*(.37+.81*threads);
    }
    vec3 pearl=vec3(.995,.904,.738);
    vec3 result=mix(scene,vec3(.83,.84,.793),steam*fog*.81);
    result+=pearl*((.047+.077*damp.r)*first+steam*.13*front);
    // 不规则小水珠，亮弧与暗边分居两侧，擦过处只余极细的滑痕。
    if(clock.w>.25) {
        highp vec2 grid=px/48.;
        vec4 seeds=textureLod(materialParams_grain,(floor(grid)+vec2(41.5,203.5))/512.,0.);
        vec2 q=(fract(grid)-.5)*48.-clamp(seeds.ba-.5,-.45,.45)*35.;
        float size=1.+3.*smoothstep(.47,.91,seeds.a);
        float present=smoothstep(.59,.77,seeds.b)*steam*(1.-wiped)*(.42+.48*edge);
        vec2 delta=q/size;
        float drop=1.-smoothstep(.79,1.32,length(delta));
        float shine=exp(-13.*dot(delta-vec2(-.35,.44),delta-vec2(-.35,.44)));
        result+=present*drop*(pearl*(.52*shine+.11*length(delta))-vec3(.091));
    }
    return clamp(result,0.,1.);
}
