// Bloom: 3x3 tent upsample of the lower level, added (additive blend) to the current level.
#include "tune.hlsl"	// bloom_falloff
float4 gSrc : register(c221);	// 1/w, 1/h of the source; z = weight of this level
sampler2D sSrc : register(s0);
float3 S(float2 uv) { return tex2Dlod(sSrc, float4(uv, 0, 0)).rgb; }
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float2 p = gSrc.xy;
	float3 c = S(uv) * 4 + (S(uv + float2(p.x, 0)) + S(uv - float2(p.x, 0)) + S(uv + float2(0, p.y)) + S(uv - float2(0, p.y))) * 2
	         + S(uv + p) + S(uv - p) + S(uv + float2(p.x, -p.y)) + S(uv + float2(-p.x, p.y));
	return float4(c * (bloom_falloff / 16) * gSrc.z, 1);
}
