// Bloom: half-size downsample with 13 taps. First downsample: conversion to linear, soft threshold, average weighted by
// brightness (a one-pixel highlight does not flicker from frame to frame).
float4 gSrc : register(c221);	// 1/w, 1/h of the source; z = first downsample
static const float kThreshold = 2.0;	// in linear light: only what exceeds white glows
static const float kCeiling = 2.0;	// maximum energy of a pixel in the bloom
float4 gTint : register(c222);	// bloom tint wanted by the level
sampler2D sSrc : register(s0);
float3 S(float2 uv) { return tex2Dlod(sSrc, float4(uv, 0, 0)).rgb; }
float3 Pre(float3 c)
{
	float3 l = pow(clamp(c, 0, 8), 2.2);
	float m = max(l.r, max(l.g, l.b)), k = kThreshold * 0.5;
	float s = clamp(m - kThreshold + k, 0, 2 * k); s = s * s / (4 * k + 1e-4);	// knee: the transition is not visible
	float e = max(s, m - kThreshold);
	return l / max(m, 1e-4) * (e / (1 + e / kCeiling)) * clamp(gTint.rgb, 0, 1.5);	// beyond that, compressed: a very bright object does not become a sun
}
float W(float3 c) { return 1 / (1 + max(c.r, max(c.g, c.b))); }
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float2 p = gSrc.xy;
	float3 a = S(uv + p * float2(-2, -2)), b = S(uv + p * float2(0, -2)), c = S(uv + p * float2(2, -2));
	float3 d = S(uv + p * float2(-1, -1)), e = S(uv + p * float2(1, -1));
	float3 f = S(uv + p * float2(-2, 0)), g = S(uv), h = S(uv + p * float2(2, 0));
	float3 i = S(uv + p * float2(-1, 1)), j = S(uv + p * float2(1, 1));
	float3 k = S(uv + p * float2(-2, 2)), l = S(uv + p * float2(0, 2)), m = S(uv + p * float2(2, 2));
	if (gSrc.z > 0)
	{
		float3 q0 = Pre((d + e + i + j) * 0.25), q1 = Pre((a + b + f + g) * 0.25), q2 = Pre((b + c + g + h) * 0.25), q3 = Pre((f + g + k + l) * 0.25), q4 = Pre((g + h + l + m) * 0.25);
		float w0 = W(q0) * 0.5, w1 = W(q1) * 0.125, w2 = W(q2) * 0.125, w3 = W(q3) * 0.125, w4 = W(q4) * 0.125;
		return float4((q0 * w0 + q1 * w1 + q2 * w2 + q3 * w3 + q4 * w4) / (w0 + w1 + w2 + w3 + w4), 1);
	}
	return float4((d + e + i + j) * 0.125 + (a + c + k + m) * 0.03125 + (b + f + h + l) * 0.0625 + g * 0.125, 1);
}
