#include "common.hlsl"
sampler2D depth : register(s13);

float4 main(float4 light : TEXCOORD0, float2 pixel : VPOS) : COLOR
{
    float2 uv = (pixel + 0.5) * gPix.xy;
    float3 p = EyePos(uv, LinZ(depth, uv));
    float3 delta = light.xyz - p;
    float d2 = dot(delta, delta);
    float3 n = normalize(cross(ddy(p), ddx(p)));
    if (dot(n, p) > 0) n = -n;
    [branch] if (d2 >= 1.44 || light.z < 0.15) return 0;
    float facing = saturate(dot(n, delta) * rsqrt(max(d2, 0.0001)));
    // Leave room for the cage immediately around the flame.
    float visible = 1 - smoothstep(0.09, 0.18, light.z - LinZ(depth, EyeUv(light.xyz)));
    [unroll] for (int i = 1; i <= 6; ++i) {
        float3 q = p + delta * (i * 0.125);
        float gap = q.z - LinZ(depth, EyeUv(q));
        float block = smoothstep(0.012, 0.07, gap) * smoothstep(0.08, 0.18, length(q - light.xyz));
        visible = min(visible, 1 - block);
    }
    float t = gPix.z;
    float flicker = 1 + 0.055 * sin(8 * t + light.w) + 0.035 * sin(17 * t - 2 * light.w)
                      + 0.02 * sin(31 * t + 3 * light.w);
    float falloff = (1 - smoothstep(0.12, 1.44, d2)) / (1 + 6 * d2);
    float strength = visible * falloff * (0.25 + 0.75 * facing) * flicker * gPix.w;
    return float4(float3(1.48, 0.67, 0.18) * strength, 0);
}
