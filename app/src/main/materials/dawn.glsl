// 天际与水面共用视线，不随屏幕平移。以下辐亮度与 V12 的 volume.cu 同域。
float bell13(float x) { return exp(-x*x); }

vec3 display13(vec3 light) {
    vec3 s=max(vec3(0.),light*.82);
    return pow(clamp(s*(2.51*s+.03)/(s*(2.43*s+.59)+.14),0.,1.),vec3(1./2.2));
}

float dawnCloud13(highp vec3 dir,highp float n) {
    highp vec2 uv=vec2(dir.x*.92-.32*dir.z,dir.y*2.65)+vec2(.201-.00019*n,.614);
    vec2 drift=texture(materialParams_grain,uv).rg;
    return smoothstep(.45,.88,drift.x+.34*(drift.y-.5));
}

vec3 horizon13(vec3 ray,float streak) {
    vec3 sky=mix(vec3(.103,.166,.243),vec3(.033,.078,.173),smoothstep(-.09,.262,ray.y));
    return sky+vec3(.139,.067,.038)*(streak*bell13((ray.y-.06)/.14));
}
