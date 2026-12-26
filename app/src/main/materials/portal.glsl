// 柱面是唯一分界。桌、远景、菜、倒影和热汽都用这次交点；不在两个场景之间混色。
highp float portalDistance(highp vec2 uv) {
    highp vec4 portal=materialParams.portal;
    return (uv.x-.5)*portal.x/(portal.y+(uv.y-.5)*portal.z)-portal.w;
}
