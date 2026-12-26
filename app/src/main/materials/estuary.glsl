#include "dawn.glsl"

// V12 shore 的远湖。grain 的 G、B 两段空间频率取代逐像素 3D FBM。
// 先按射线反光和消光，再做一次柔肩；雾脊、边缘余雾和流星都在镜头层处理。
vec3 lake13(highp vec2 q,highp vec3 ray,highp vec4 clock,float dist) {
    highp vec2 st=vec2(q.x-.17*q.y,q.y+.06*q.x);
    highp vec2 drift=vec2(.00021,-.00045)*clock.x;
    vec2 field=texture(materialParams_grain,st*vec2(.284,.18)+drift).gb-.5;
    float rough=1.13*field.x+.4*field.y;
    float fine=field.y;
    if(clock.w>.25) {
        highp vec2 sub=vec2(q.x+.11*q.y,q.y-.15*q.x)*vec2(.68,1.12);
        fine+=.94*(texture(materialParams_grain,sub-drift).g-.5);
    }
    float r=length(q);
    float side=ray.x-.237*ray.z;
    float warm=bell13((side+.115*rough+.036*fine)/.123);
    float sky=bell13((ray.y+.426+.197*rough+.071*fine)/.246);
    float shine=smoothstep(-.23,.55,rough+.65*fine);
    float crest=bell13((ray.y+.33+.1*rough)/.31);
    float gold=warm*sky*(.032+.224*shine+.574*shine*shine*shine*shine);
    gold*=smoothstep(94.,117.,clock.x)*(1.-smoothstep(-.22,.09,ray.y))*
          smoothstep(1.24,4.8,-q.y)*(1.-smoothstep(38.,61.,dist));
    vec3 light=vec3(.066,.096,.146)*(1.+.33*rough+.14*fine);
    // 高处侧逆光只留碎金，波谷映深水，远天亮度单独保留。
    float trough=bell13((ray.y+.59)/.215);
    light*=1.-.29*trough;
    light+=vec3(.043,.023,.011)*smoothstep(-.44,-.231,ray.y);
    light+=vec3(1.,.482,.194)*gold;
    light+=vec3(.024,.032,.053)*(smoothstep(-.32,.5,rough+.42*fine)*crest);
    float wisps=dawnCloud13(ray,clock.x);
    vec3 tint=mix(vec3(.059,.123,.193),vec3(.141,.151,.172),wisps*bell13((ray.y+.201)/.22)*1.08);
    float air=.063+smoothstep(2.8,12.5,r)*.26+.11*smoothstep(14.,23.,dist);
    light=mix(light,tint,air);
    if(ISLAND_BOARD>.5) {
        // 逆光从岛后掠过，银线断在波谷；近岸保留笼屉投下的冷影。
        float axis=q.x-.48*q.y;
        float silver=bell13((axis+.39*rough+.15*fine)/(.98+.105*r));
        float rear=smoothstep(-1.1,1.7,-q.y)*(1.-smoothstep(14.,37.,r));
        float crestLight=smoothstep(-.28,.38,rough+.51*fine);
        float rim=bell13((r-1.08+.05*rough)*9.);
        float skyFall=1.-smoothstep(168.,187.,clock.x);
        light*=mix(vec3(1.),vec3(.53,.74,.91),skyFall);
        light+=vec3(.52,.71,.79)*skyFall*silver*rear*(.13+.76*crestLight*crestLight);
        light*=1.-.68*skyFall*bell13((r-.78)*1.56);
        light+=vec3(.105,.134,.162)*rim*(.19+crestLight)*skyFall;
    }
    light=mix(light,horizon13(ray,wisps),smoothstep(-.241,-.07,ray.y));
    vec3 grade=vec3(.85+.11*smoothstep(133.,184.,clock.z),.956,1.034)*.97;
    if(ISLAND_BOARD>.5) grade=mix(grade,vec3(.825,.927,1.003),smoothstep(-.241,-.07,ray.y));
    return display13(light*grade);
}

// 实桌与岛沿共享同一层漆、窗影、笼底水痕。桌沿在湖景中不构成边界。
vec3 varnish13(highp vec2 q,highp vec3 ray,highp vec4 clock,float edge) {
    highp vec2 st=vec2(q.x-.165*q.y,q.y+.165*q.x);
    vec4 n=texture(materialParams_grain,st*.171);
    vec2 wet=texture(materialParams_grain,st*vec2(.84,.99)).gb-.5;
    float micro=.39*(n.g-.5)+.68*wet.x+.32*wet.y;
    float r=length(q);
    float sheen=1.-clamp(-ray.y,0.,1.);
    vec3 rgb=vec3(.041,.082,.101)+vec3(.046,.054,.067)*(n.r+.61*micro);
    rgb+=vec3(.15,.143,.18)*sheen*sheen;
    rgb+=vec3(-.021,.062,.164)*(1.-smoothstep(151.,182.,clock.z));
    // 暖窗的虚像固定在桌后，掠射角下被表面细纹打散。
    vec3 gap=normalize(vec3(1.34-q.x,5.,-3.78-q.y));
    float line=bell13((ray.x-gap.x+.194*micro)/.072)*bell13((ray.z-gap.z+.145*micro)/.411);
    float glint=smoothstep(-.19,.28,micro);
    float amber=line*(.092+.84*glint*glint);
    float arch=bell13((ray.x-gap.x+.15*micro)/.28);
    float damp=smoothstep(194.,206.,clock.z);
    rgb+=vec3(.103,.105,.136)*arch*(1.-.74*damp);
    float room=smoothstep(253.,277.,clock.x)*(1.-smoothstep(380.,406.,clock.x));
    rgb+=vec3(.114,.077,.054)*room*(.41+.59*arch);
    float angle=atan(q.y,q.x);
    float dr=abs(r-1.19+.004*sin(angle*17.)+.004*micro);
    float ring=(1.-smoothstep(.003,.014,dr))*smoothstep(.26,.74,n.r+.06*sin(angle*32.));
    float spec=ring*(.086+1.12*bell13((angle-.41)/.56)*(.47+.83*line));
    // 老漆上的压痕：湖心时只读到掠射的细波，俯冲后能辨出一道道手擦的木纹。
    vec3 wear=texture(materialParams_grain,vec2(.061,.865)*st+vec2(.11,.49)).rgb;
    float grain=.41*(wear.g-.5)+.39*(wear.b-.5);
    float scratched=clamp(.68+1.41*grain,.27,1.24);
    rgb*=1.+.18*grain;
    rgb+=vec3(.91,.493,.215)*(amber*scratched+spec);
    rgb+=vec3(.57,.412,.23)*arch*smoothstep(.76,.963,wet.x+.48)*(.29+.55*sheen);
    if(clock.w>.25) {
        float dew=smoothstep(.808,.965,n.a)*smoothstep(.42,.63,n.r);
        rgb+=vec3(.65,.61,.447)*dew*(.21+line)*clock.w;
    }
    rgb*=1.-.54*bell13((r-.92)/.24)-.36*bell13(length(q-vec2(-1.55,-1.07))*1.85);
    float brass=bell13((edge+.046)/.022)*(.32+.68*max(0.,ray.x+.48));
    vec3 strip=vec3(.213,.106,.069)+vec3(.39,.243,.136)*brass+.18*micro;
    rgb=mix(rgb,strip,smoothstep(-.096,-.081,edge));
    // 天上的筷子还握在手里，同一桌上不再放第二双。
    if(ISLAND_BOARD>1.5) return rgb;
    // 先在笼边露出两枚朱漆尖，再顺着筷身辨出全长。
    for(int j=0;j<2;j++) {
        highp vec2 tip=j==0 ? vec2(-.36,1.125) : vec2(-.215,1.185);
        highp vec2 ab=q-tip;
        vec2 dir=normalize(vec2(-1.035,1.98));
        float len=dot(ab,dir);
        float side=dot(ab,vec2(dir.y,-dir.x));
        float width=.024+.014*clamp(len*.44,0.,1.);
        float d=length(vec2(side,len-clamp(len,0.,2.21)))-width;
        float aa=max(.0008,fwidth(d));
        vec3 red=vec3(.28,.019,.017)+vec3(.29,.089,.043)*(.41+.26*n.g+micro*.6);
        red+=vec3(.31,.121,.067)*bell13((side-.24*width)/(.37*width));
        float show=1.;
        if(ISLAND_BOARD>.5) {
            float delay=clamp(len,0.,2.21)*3.2;
            show=smoothstep(174.+delay,180.+delay,clock.x);
        }
        rgb*=1.-.57*show*bell13(d/.031);
        rgb=mix(rgb,.84*red,show*(1.-smoothstep(-aa,aa,d)));
    }
    return rgb;
}
