#include "common.hlsl"
sampler2D depth : register(s13);

// Trace toward one side of the flame. Give the visible depth layer finite
// thickness so a distant foreground silhouette cannot switch off the light.
float Visibility(float3 p, float3 delta, float dist, float facing)
{
    const int steps = 18;
    float blocked = 0;
    float bias = lerp(0.025, 0.007, facing);
    [loop] for (int i = 1; i < steps; ++i) {
        float t = i * (1.0 / steps);
        float3 q = p + delta * t;
        float2 uv = EyeUv(q);
        float2 border = min(uv, 1 - uv);
        float edge = min(border.x, border.y);
        if (edge <= 0) break;
        float gap = q.z - LinZ(depth, uv);
        float hit = smoothstep(bias, bias + 0.026, gap) * (1 - smoothstep(0.10, 0.19, gap));
        // Ignore the cage and fade out blockers at the edge of the view.
        hit *= smoothstep(0.075, 0.16, (1 - t) * dist) * saturate(edge * 65);
        blocked = max(blocked, hit);
        if (blocked > 0.99) break;
    }
    return 1 - blocked;
}

float4 main(float4 light : TEXCOORD0, float2 pixel : VPOS) : COLOR
{
    float2 uv = (pixel + 0.5) * gPix.xy;
    float3 p = EyePos(uv, LinZ(depth, uv));
    float3 delta = light.xyz - p;
    float d2 = dot(delta, delta);
    float3 n = normalize(cross(ddy(p), ddx(p)));
    if (dot(n, p) > 0) n = -n;
    [branch] if (d2 >= 3.42 || light.z < 0.15) return 0;
    float dist = sqrt(max(d2, 0.0001));
    float facing = saturate(dot(n, delta) / dist);

    // Both samples sway with the same flame, spreading the shadow edge
    // further as the figure moves away from the receiving surface.
    float t = gPix.z;
    float slow = sin(8 * t + light.w), fast = sin(17 * t - 2 * light.w);
    float flicker = 1 + 0.055 * slow + 0.035 * fast + 0.02 * sin(31 * t + 3 * light.w);
    float3 right = cross(gUp.xyz, light.xyz);
    right *= rsqrt(max(dot(right, right), 0.0001));
    float3 drift = right * (0.008 * slow + 0.003 * fast) + gUp.xyz * (0.004 * slow - 0.003 * fast);
    float3 halfWidth = right * 0.014 + gUp.xyz * 0.005;
    float visible = 0.5 * (Visibility(p, delta + drift - halfWidth, dist, facing) +
                           Visibility(p, delta + drift + halfWidth, dist, facing));

    // Carry light to the walls behind hanging lanterns without flooding the floor.
    float wall = 1 - saturate(abs(dot(n, gUp.xyz)));
    float nearLight = (1 - smoothstep(0.12, 1.44, d2)) / (1 + 5 * d2);
    float reach = (1 - smoothstep(1.05, 3.42, d2)) / (1 + 1.55 * d2);
    float falloff = lerp(nearLight, reach, smoothstep(0.08, 0.75, d2) * wall);
    float strength = visible * falloff * (0.28 + 0.72 * facing) * flicker * gPix.w;
    return float4(float3(1.48, 0.67, 0.18) * strength, 0);
}
