#include "metal.hlsl"
sampler2D sprite : register(s5);
float4 tint : register(c4);
float4 rim : register(c14);
float4 fog : register(c40);
float4 exposure : register(c45);
float4 farFog : register(c49);

float4 main(centroid float4 normal : TEXCOORD0, centroid float4 uv : TEXCOORD1) : COLOR
{
    float4 base = tex2D(sprite, uv.xy);
    // The animation contains its own highlights. Use the relief of each
    // frame to bend the reflection without changing the silhouette.
    float2 dx = float2(0.018, 0);
    float2 slope = float2(tex2D(sprite, uv.xy - dx).r - tex2D(sprite, uv.xy + dx).r,
                          tex2D(sprite, uv.xy + dx.yx).r - tex2D(sprite, uv.xy - dx.yx).r);
    float3 n = normalize(float3((uv.xy - 0.5) * float2(1.7, -1.7) + slope, 0.65));
    float3 env = Probe(reflect(float3(0, 0, 1), n));
    float3 colour = base.rgb * (0.90 + env * 0.58) + env * 0.11;
    colour += smoothstep(0.58, 0.96, base.r) * 0.34;
    colour = lerp(base.rgb, colour, metal.x) * tint.rgb * uv.z * uv.w;
    float3 haze = lerp(fog.rgb, farFog.rgb * (1 - uv.w), uv.z);
    float alpha = saturate(base.a * tint.a * normal.w * 1.01) - (uv.w >= 0.999 ? 0.005 : 0);
    return float4(clamp((colour + rim.w * haze) * exposure.y, 0, 1.25), saturate(alpha));
}
