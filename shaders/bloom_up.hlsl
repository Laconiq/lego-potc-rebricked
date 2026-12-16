// Bloom: 3x3 tent upsample of the lower level, added (additive blend) to the current level.
float4 gSrc : register(c221);	// 1/w, 1/h of the source; z = weight of this level
static const float kFalloff = 0.73;	// Applied at each step, the widest halo gets only 0.73^5 of its original weight.
sampler2D sSrc : register(s0);
float3 S(float2 uv) { return tex2Dlod(sSrc, float4(uv, 0, 0)).rgb; }
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float2 p = gSrc.xy;
	float3 c = S(uv) * 4 + (S(uv + float2(p.x, 0)) + S(uv - float2(p.x, 0)) + S(uv + float2(0, p.y)) + S(uv - float2(0, p.y))) * 2
	         + S(uv + p) + S(uv - p) + S(uv + float2(p.x, -p.y)) + S(uv + float2(-p.x, p.y));
	return float4(c * (kFalloff / 16) * gSrc.z, 1);
}
