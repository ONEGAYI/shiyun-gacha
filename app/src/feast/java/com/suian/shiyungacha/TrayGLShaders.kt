package com.suian.shiyungacha

internal object TrayGLShaders {
    // 直接在窗口坐标上裁切预乘色，食器和投影共用同一道帘沿或开匣纸翼。
    // 原幅 720px 宽，绢边透光带 6px。整幅一起缩放，避免边缘错开一圈。
    private const val curtain = """
uniform vec4 hem;
uniform sampler2D paper;
uniform vec3 paperUV;
float uncovered() {
    float visible = 1.;
    if (paperUV.x != 0.) {
        vec2 uv = vec2(gl_FragCoord.x * paperUV.x, paperUV.z - gl_FragCoord.y * paperUV.y);
        visible = texture(paper, uv).r;
    } else if (hem.x != 0.) {
        float x = gl_FragCoord.x * hem.x - .5;
        float y = hem.y + hem.z * x + hem.w * sin(6.2831853 * x);
        visible = clamp(.5 + (y - gl_FragCoord.y) * (120. * hem.x), 0., 1.);
    }
    return visible;
}
"""

    const val dishVert = """#version 300 es
layout(location=0) in vec3 position;
layout(location=1) in vec3 normal;
layout(location=2) in vec4 baseRough;
layout(location=3) in vec4 aoMotionUV;
uniform mat3 eye;
uniform mat4 clip;
uniform vec2 lag;
out vec3 toEye;
out vec3 n;
out vec4 paint;
out vec4 aoUV;
out vec3 localPoint;

void main() {
    localPoint = position;
    vec3 p = position;
    p.xz += aoMotionUV.y * lag;
    vec3 q = eye * p;
    gl_Position = clip * vec4(q, 1.);
    toEye = vec3(-q.xy, gl_Position.w);
    n = eye * normal;
    paint = baseRough;
    // TR01 无纹理顶点用 v 存面皮柔光权重，旧模型的 -1 不补光。
    float flour = aoMotionUV.z < 0. ? max(aoMotionUV.w, 0.) : 0.;
    aoUV = vec4(aoMotionUV.xzw, flour);
}
"""

    const val dishFrag = """#version 300 es
precision highp float;
in vec3 toEye;
in vec3 n;
in vec4 paint;
in vec4 aoUV;
in vec3 localPoint;
uniform vec3 up;
uniform sampler2D atlas;
uniform bool textured;
uniform float opacity;
out vec4 color;
$curtain

void main() {
    vec3 v = normalize(toEye);
    vec3 N = normalize(n);
    // 按三角形朝向翻面。轮廓处插值法线掠过视线时，碗底不会闪出白点。
    if (!gl_FrontFacing) N = -N;
    vec3 base = paint.rgb;
    if (textured && aoUV.y >= 0.) base *= texture(atlas, aoUV.yz).rgb;
    float ao = aoUV.x * (.27 + .73 * aoUV.x);
    float gloss = 1. - clamp(paint.a, 0., 1.);

    // 右后方朝阳，暗面保留青釉桌面的反射光。基色先相乘再近似转线性。
    vec3 light = normalize(vec3(.56, .8 * up.y + .42 * up.z, .8 * up.z - .42 * up.y));
    float key = max(0., .12 + .88 * dot(N, light));
    float sky = .5 + .5 * dot(N, up);
    vec3 fill = mix(vec3(.24, .29, .29), vec3(.54, .56, .57), sky);
    vec3 rgb = base * base * ao * (fill + key * vec3(.73, .61, .47));

    // 面皮内散射把朝阳绕到褶背，米白反光托住暗面，贴盘处仍由原始遮挡收暗。
    float flour = aoUV.w;
    if (flour > 0.) {
        float wrap = .5 + .5 * dot(N, light);
        vec3 dough = mix(base, vec3(1., .97, .93), .47);
        vec3 bounce = vec3(.51, .505, .495) + .15 * sky + vec3(.55, .515, .47) * wrap;
        float shade = mix(aoUV.x, sqrt(aoUV.x), .30);
        rgb = mix(rgb, dough * dough * bounce * shade, flour);
        gloss *= 1. - .38 * flour;
    }

    // 湿润的弧面上分开朝阳的亮点和窗格长光；粗糙的面食只留宽而柔的高光。
    float shine = gloss * gloss;
    float nh = max(0., dot(N, normalize(light + v)));
    float sun = pow(nh, 14. + 240. * shine) * (.025 + .57 * shine);
    vec3 r = reflect(-v, N);
    float pane = smoothstep(.79, .97, dot(r, vec3(-.81, .55, .20)));
    float strip = (1. - smoothstep(.025, .185, abs(r.x - .51))) * smoothstep(-.37, .12, r.z);
    strip *= smoothstep(.62, .75, gloss) * (1. - smoothstep(.12, .58, dot(N,up)));
    float rim = 1. - clamp(dot(N,v), 0., 1.);
    float fresnel = rim * rim * rim;
    rgb += ao * ((sun + strip * shine * shine * .42) * vec3(1., .91, .72) +
        (.28 * shine * pane + fresnel * (.032 + .17 * shine) * sky) * vec3(.85, .95, 1.));
    // 白瓷高光留出过渡，不切成一块白。输出预乘色，保留透明边。
    vec3 peak = max(rgb - .79, vec3(0.));
    rgb -= peak * peak / (.21 + peak);
    vec3 lit = sqrt(max(rgb, vec3(0.)));
    float visible = opacity;
    if (opacity < 1.) {
        // 前景水汽先从高处露出食物，沿盘面渐薄；近侧盘唇最后显露。
        float air = 1. - opacity;
        float eddy = sin(14.*localPoint.x + 4.*opacity + 2.*sin(9.*localPoint.z));
        float layer = localPoint.y - .18 - .24*localPoint.z + .09*eddy;
        visible = smoothstep(0., 1., opacity + 3.*air*opacity*layer);
        lit = mix(lit, vec3(.94, .81, .65), .58*air);
    }
    color = vec4(lit * visible, visible) * uncovered();
}
"""

    // 预热时俯视一次。MAX 混合让 R 保存盛器轮廓，G 保存最靠近桌面的足圈。
    const val maskVert = """#version 300 es
layout(location=0) in vec3 position;
out float height;
void main() {
    gl_Position = vec4(position.xz, 0., 1.);
    height = position.y;
}
"""
    const val maskFrag = """#version 300 es
precision highp float;
in float height;
out vec4 mask;
void main() {
    mask = vec4(1., 1. - smoothstep(.008, .105, height), 0., 1.);
}
"""

    const val shadowVert = """#version 300 es
uniform mat3 eye;
uniform mat4 clip;
uniform vec2 lift; // 抬升量：NDC、盘径
out vec2 foot;
out vec2 castUV;
void main() {
    vec2 xz = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.;
    vec3 q = eye * vec3(xz.x, 0., xz.y);
    q.z -= lift.y * eye[1].z;
    gl_Position = clip * vec4(q, 1.);
    gl_Position.y -= lift.x * gl_Position.w;
    // 影子走向固定在桌上；转动器皿时不能带着太阳一起转。
    vec2 right = vec2(eye[0].x, eye[2].x);
    vec2 front = vec2(-right.y, right.x);
    foot = xz * .5 + .5;
    castUV = foot + right * (.035 + lift.y * .29) - front * (.032 + lift.y * .20);
}
"""
    const val shadowFrag = """#version 300 es
precision highp float;
uniform sampler2D footprint;
uniform vec2 lift;
uniform float opacity;
in vec2 foot;
in vec2 castUV;
out vec4 color;
$curtain
void main() {
    float air = min(1., lift.y * 3.5);
    float lod = 2.2 + 1.5 * air;
    vec2 d = vec2(.014 + .036 * air, .006 + .015 * air);
    vec2 e = vec2(-d.y, d.x);
    float wash = (textureLod(footprint, castUV+d, lod).r +
                  textureLod(footprint, castUV-d, lod).r +
                  textureLod(footprint, castUV+e, lod).r +
                  textureLod(footprint, castUV-e, lod).r) * (.111 - .078 * air);
    float contact = textureLod(footprint, foot, 1. + air).g * .70 *
                    (1. - smoothstep(0., .103, lift.y));
    float a = opacity * (wash + (1. - wash) * contact);
    color = vec4(vec3(.018, .035, .033) * a, a) * uncovered();
}
"""
}
