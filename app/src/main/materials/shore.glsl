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
    return phase*(.111+.000225*left*left);
}
highp vec3 bankCenter13(highp vec3 eye,highp vec3 ray,highp vec4 clock,out highp float mid) {
    highp vec3 origin=bankSpace13(eye)-vec3(0.,0.,2.25);
    highp vec3 dir=bankSpace13(ray);
    mid=min(.91*eye.y/max(.013,-ray.y),origin.z/max(.15,-dir.z));
    return origin+mid*dir+vec3(bankDrift13(clock.z),-.011*(clock.x-184.),0.);
}
bool street13(highp vec3 eye,highp vec3 ray,highp vec4 clock) {
    if(clock.z<=141.) return false;
    if(clock.z>=178.) return true;
    highp float mid;
    highp vec3 p=bankCenter13(eye,ray,clock,mid);
    return p.x>=bankOffset13(p.y);
}
