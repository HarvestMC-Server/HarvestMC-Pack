#version 330
#extension GL_ARB_separate_shader_objects : require

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
#include <minecraft:fog.glsl>
#include <minecraft:sample_lightmap.glsl>
#endif

#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
layout(location = 3) in ivec2 UV2;
#endif

#if !defined(IS_GUI) && !defined(IS_SEE_THROUGH)
uniform sampler2D Sampler2;
layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
#endif

layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec2 texCoord0;
#ifdef IS_GUI

// HarvestMC farm HUD (tools/farm_hud.py). The HUD boss bar's glyphs are coloured #01KKRR (their shadows #02KKRR):
// KK = boss bars drawn above the HUD bar (19 px each), RR = role: 0 art, 1 the player head (8x8, drawn x4),
// 2+ a text colour. The plugin parks the HUD 8192 px left of the bar; it is moved back to the top-left here.
// Glyphs drawn far below (design y 4000..6000) are pinned to the bottom edge instead (hm_anchor): the hotbar
// decoration, and the pause menu's white title glyphs. The logo bar's title is #FFFEFn (n = which logo size): on a
// narrow screen it slides right (and only if it still doesn't fit, shrinks) so it never sits under the HUD.
const vec3 HM_PALETTE[10] = vec3[](vec3(1.0000, 1.0000, 1.0000), vec3(1.0000, 1.0000, 1.0000), vec3(1.0000, 0.8471, 0.2902), vec3(0.9843, 0.9098, 0.7765), vec3(0.7059, 0.9412, 0.4784), vec3(1.0000, 0.6588, 0.8235), vec3(1.0000, 0.8235, 0.2471), vec3(1.0000, 0.6235, 0.2706), vec3(0.6627, 0.8706, 1.0000), vec3(0.9137, 0.8118, 0.6510));
const vec3 HM_SHADOW = vec3(0.2275, 0.1059, 0.0392);
const float HM_LOGO_W[6] = float[](145.0, 193.0, 241.0, 257.0, 321.0, 385.0);

// design y 5000 = the screen bottom; x below 3000 from the left edge, 3000..5000 from the centre (4000),
// 5000 and up from the right edge (8000)
vec2 hm_anchor(vec2 d, float width, float height, float halfWidth) {
    float x = d.x < 3000.0 ? d.x : (d.x < 5000.0 ? halfWidth + d.x - 4000.0 : width - 8000.0 + d.x);
    return vec2(x, d.y - 5000.0 + height);
}

void hm_hud(inout vec4 pos, inout vec4 color, vec2 uv) {
    ivec3 c = ivec3(round(color.rgb * 255.0));
    bool logo = c.r == 255 && c.g == 254 && c.b >= 240 && c.b < 240 + 6;
    bool white = c.r == 255 && c.g == 255 && c.b == 255;
    bool marked = (c.r == 1 || c.r == 2) && c.g <= 31 && c.b < 10;
    if (!logo && !white && !marked) return;
    float sx = ProjMat[0][0];
    float sy = ProjMat[1][1];
    if (sx <= 0.0 || sy >= 0.0 || ProjMat[2][3] != 0.0) return;
    vec2 v = vec2((pos.x / pos.w + 1.0) / sx, (pos.y / pos.w - 1.0) / sy);
    float width = ceil(2.0 / sx - 0.01);
    float height = ceil(-2.0 / sy - 0.01);
    float halfWidth = floor(width * 0.5);
    if (logo) {
        float w = HM_LOGO_W[c.b - 240];
        float s = clamp((2.0 * halfWidth - 172.0 - 2.0) / w, 0.4, 1.0);
        float x = max(halfWidth, 172.0 + w * s * 0.5);
        v = vec2(x + (v.x - halfWidth) * s, v.y * s);
        color = vec4(1.0, 1.0, 1.0, color.a);
    } else if (white) {
        if (v.y < 3000.0) return;
        v = hm_anchor(vec2(v.x - halfWidth + 4000.0, v.y), width, height, halfWidth);
    } else {
        vec2 d = vec2(v.x + 8192.0 - halfWidth, v.y - 19.0 * float(c.g));
        if (d.y >= 3000.0) {
            v = hm_anchor(d, width, height, halfWidth);
        } else {
            if (v.x > -2048.0) return;
            v = d;
            if (c.r == 1 && c.b == 1) {
                // which corner of the 8x8 head this is, from where it sits (not its UVs, which change between
                // versions), then the head is redrawn 4x as big inside the frame
                vec2 f = clamp(floor((d - vec2(6.0, 2.0)) / 8.0 + 0.5), 0.0, 1.0);
                v = vec2(6.0, 6.0) + 4.0 * 8.0 * f;
            }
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
