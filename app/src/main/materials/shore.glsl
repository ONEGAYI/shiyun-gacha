// 旧版桌面云层校准没有分镜参数。
#ifndef ISLAND_BOARD
#define ISLAND_BOARD 0.
#endif

// 湖与桌只在雾脊的最大消光面换边。来自原片 bank.cuh 的同一坐标系。
highp vec3 bankSpace13(highp vec3 p) {
    return vec3(.88235*p.x-.47059*p.z,p.y,.47059*p.x+.88235*p.z);
}
highp float bankOffset13(highp float h) {
    highp float y=h-3.75;
    return -.39+.3425*(y+sqrt(y*y+.21))+.119*sin(3.39*y+.4)+.046*sin(7.1*y);
}
highp float bankDrift13(highp float travel) {
    highp float phase=travel-159.;
    highp float left=min(0.,phase);
    // 机位在 F180 后已经加速。横风继续用同一速度会让相邻两帧跨过整条雾脊。
    highp float wake=max(0.,phase-10.);
    // 先露筷尖和碗口，再让风卷带出屋檐。选景与光程必须共用同一段风移。
    float pause=ISLAND_BOARD>.5 ? .87*smoothstep(137.,148.,travel)*(1.-smoothstep(160.,188.,travel)) : 0.;
    return phase*(.034+.00017*left*left)+.0022*wake*wake-pause;
}
highp vec3 bankCenter13(highp vec3 eye,highp vec3 ray,highp vec4 clock,out highp float mid) {
    highp vec3 origin=bankSpace13(eye)-vec3(0.,0.,2.25);
    highp vec3 dir=bankSpace13(ray);
    mid=min(.91*eye.y/max(.013,-ray.y),origin.z/max(.15,-dir.z));
    highp vec3 cut=origin+mid*dir+vec3(bankDrift13(clock.z),-.011*(clock.x-184.),0.);
    // 俯角很陡时桌面先于风卷中轴截断射线。把底缘沿桌边弯向镜头，别切掉雾芯。
    if(ISLAND_BOARD>.5) cut.z-=.76*max(0.,cut.z);
    // 瓷碗先从笼侧露出，随后穿过较高处的回卷。选景和密度同时沿弧面偏移。
    cut.x-=.57*smoothstep(1.5,4.85,cut.y);
    return cut;
}
bool street13(highp vec3 eye,highp vec3 ray,highp vec4 clock) {
    if(clock.z<=136.) return false;
    if(clock.z>=192.) return true;
    highp float mid;
    highp vec3 p=bankCenter13(eye,ray,clock,mid);
    return p.x>=bankOffset13(p.y);
}
