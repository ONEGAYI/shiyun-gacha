// 世界对流与局部卷边分开采样。x 向右、y 向上，y=0 是器皿口。
float wisp14(highp vec2 p,highp float t,float detail) {
    float y=p.y;
    float lift=y-t*.265;
    float drift=.19*sin(y*3.1-t*1.22)+.09*sin(5.4*y-t*.81);
    vec2 a=vec2(p.x-drift,lift);
    vec4 low=textureLod(materialParams_grain,a*vec2(.231,.353),.8);
    vec4 swirl=textureLod(materialParams_grain,a*vec2(.19,.28)+vec2(.457,t*.025),1.1);
    float x=a.x+.74*(low.r-.5)+.49*(swirl.r-.5);
    float edge=sin(4.5*y+7.7*x-t*1.14)*.14;
    float r=x+edge;
    float body=exp(-r*r*3.)*(.17+.96*smoothstep(.28,.84,low.r));
    float thin=exp(-abs(.25-r)*17.)+.97*exp(-abs(r+.22)*20.);
    float filaments=mix(.0,.36,detail)*exp(-abs(.32+x+.133*sin(y*12.-1.79*t))*38.);
    float life=smoothstep(-.155,.105,y)*(1.-smoothstep(.43,1.58,y));
    return clamp((body*.59+thin*.45+filaments)*(.26+.98*swirl.r+.31*low.g)*life,0.,1.);
}
