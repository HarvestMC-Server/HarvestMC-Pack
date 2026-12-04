#version 330

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:sample_lightmap.glsl>
#endif

#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
in ivec2 UV2;
#endif

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
uniform sampler2D Sampler2;
out float sphericalVertexDistance;
out float cylindricalVertexDistance;
#endif

out vec4 vertexColor;
out vec2 texCoord0;
#ifdef IS_GUI

// HarvestMC farm HUD (tools/farm_hud.py). The HUD boss bar's glyphs are coloured #01KKRR (their shadows #02KKRR):
// KK = boss bars drawn above the HUD bar (19 px each), RR = role: 0 art, 1 the player head (8x8, drawn x4),
// 2+ a text colour. The plugin parks the HUD 8192 px left of the bar; it is moved back to the top-left here.
// The logo bar's title is #FFFEFn (n = which logo size): on a narrow screen it slides right (and only if it still
// doesn't fit, shrinks) so it never sits under the HUD.
const vec3 HM_PALETTE[10] = vec3[](vec3(1.0000, 1.0000, 1.0000), vec3(1.0000, 1.0000, 1.0000), vec3(1.0000, 0.8471, 0.2902), vec3(0.9843, 0.9098, 0.7765), vec3(0.7059, 0.9412, 0.4784), vec3(1.0000, 0.6588, 0.8235), vec3(1.0000, 0.8235, 0.2471), vec3(1.0000, 0.6235, 0.2706), vec3(0.6627, 0.8706, 1.0000), vec3(0.9137, 0.8118, 0.6510));
const vec3 HM_SHADOW = vec3(0.2275, 0.1059, 0.0392);
const float HM_LOGO_W[6] = float[](145.0, 193.0, 241.0, 257.0, 321.0, 385.0);

void hm_hud(inout vec4 pos, inout vec4 color, vec2 uv) {
    ivec3 c = ivec3(round(color.rgb * 255.0));
    bool logo = c.r == 255 && c.g == 254 && c.b >= 240 && c.b < 240 + 6;
    if (!logo && ((c.r != 1 && c.r != 2) || c.g > 31 || c.b >= 10)) return;
    float sx = ProjMat[0][0];
    float sy = ProjMat[1][1];
    if (sx <= 0.0 || sy >= 0.0 || ProjMat[2][3] != 0.0) return;
    vec2 v = vec2((pos.x / pos.w + 1.0) / sx, (pos.y / pos.w - 1.0) / sy);
    float halfWidth = floor(ceil(2.0 / sx - 0.01) * 0.5);
    if (logo) {
        float w = HM_LOGO_W[c.b - 240];
        float s = clamp((2.0 * halfWidth - 172.0 - 2.0) / w, 0.4, 1.0);
        float x = max(halfWidth, 172.0 + w * s * 0.5);
        v = vec2(x + (v.x - halfWidth) * s, v.y * s);
        color = vec4(1.0, 1.0, 1.0, color.a);
    } else {
        if (v.x > -2048.0) return;
        v += vec2(8192.0 - halfWidth, -19.0 * float(c.g));
        if (c.r == 1 && c.b == 1) {
            vec2 t = uv * 64.0;
            vec2 f = vec2((t.x >= 32.0 ? t.x - 40.0 : t.x - 8.0) / 8.0, (t.y - 8.0) / 8.0);
            v += (4.0 - 1.0) * 8.0 * f + vec2(0.0, 4.0);
        }
        color = vec4(c.r == 2 ? HM_SHADOW : HM_PALETTE[c.b], color.a);
    }
    pos.xy = vec2(v.x * sx - 1.0, v.y * sy + 1.0) * pos.w;
}

#endif

void main() {
    gl_Position = ProjMat * ModelViewMat * vec4(Position, 1.0);

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
#else
    vertexColor = Color;
#endif
#ifdef IS_GUI
    hm_hud(gl_Position, vertexColor, UV0);
#endif
    texCoord0 = UV0;
}
