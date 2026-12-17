// Scattering between the camera and the first obstacle, in the game's cascades.
#include "common.hlsl"
sampler2D sDepth : register(s0);
sampler2D sShadow : register(s4);
float4 gShadow : register(c150);
row_major float4x4 gLightMtx : register(c153);
float4 gMinR : register(c157);
float4 gMaxR : register(c158);
float4 gUvS : register(c159);
float4 gZS : register(c160);
float4 gZO : register(c161);
float4 gDir : register(c180);
float4 gCol : register(c181);

float4 main(float2 uv : TEXCOORD0, float2 pixel : VPOS) : COLOR
{
	float z = LinZ(sDepth, uv);
	float3 ray = EyePos(uv, 1) - EyePos(uv, 0);
	// The directional light stays continuous off screen.
	float mu = dot(normalize(ray), -normalize(gDir.xyz));
	float phase = 0.05 + 0.20 * smoothstep(-0.2, 0.6, mu) + 0.25 * pow(saturate(mu), 4);
	float day = smoothstep(0.72, 0.95, gCol.r / max(0.001, gCol.b));
	if (z > 200) return float4(0, z, 0, 0);

	const int steps = 32;
	float dz = max(0, min(z, 8) - gCam.x) / steps;
	float3 start = mul(float4(EyePos(uv, gCam.x), 1), gLightMtx).xyz;
	float3 delta = mul(float4(ray * dz, 0), gLightMtx).xyz;
	// Fixed offset from one pixel to the next to break banding without temporal noise.
	float noise = Ign(pixel), lit = 0, shafts = 0;
	float2 turn = float2(cos(noise * 6.283185), sin(noise * 6.283185));
	[loop] for (int i = 0; i < steps; i++) {
		float3 p = start + delta * (i + noise);
		float r = max(p.x * p.x, p.y * p.y);
		float4 m = (r.xxxx >= gMinR) * (r.xxxx < gMaxR);
		float tile = dot(m, float4(0, 0.25, 0.5, 0.75));
		float2 scale = dot(m, gUvS) * float2(0.5, -0.125);
		float2 st = p.xy * scale + float2(0.5, tile + 0.125);
		float depth = p.z * dot(m, gZS) + dot(m, gZO);
		float4 shadow = tex2Dlod(sShadow, float4(st, 0, 0));
		// Little scattering in front of the lens to avoid a uniform veil.
		float t = (i + noise) / steps;
		float open = dot(shadow >= depth, 0.25) * dot(m, 1);
		lit += open * (t * t);
#ifdef SUN_GAPS
		// In light space a shaft is a gap between occluders. Suppress uniform
		// daylight by testing the surroundings of each illuminated sample.
		turn = turn * -0.73737 + float2(-turn.y,turn.x) * 0.67549;
		float2 offset = turn * (0.16 + 0.44 * frac(i * 0.75488 + noise));
		float2 tap = st + scale * offset;
		float4 side = tex2Dlod(sShadow, float4(tap, 0, 0));
		float valid = all(abs(tap - float2(0.5, tile + 0.125)) < float2(0.5, 0.125));
		shafts += (open - 0.84 * dot(side >= depth, 0.25) - 0.16) * valid * smoothstep(0.2, 0.85, t);
#endif
	}
	// Limit the brightness of long daylight gaps.
	float scatter = 0.12 * (1 - exp(-1.65 * lit * dz * phase)) * day * saturate(gShadow.x);
#ifdef SUN_GAPS
	float beam = max(0, shafts * dz) * (0.15 + 0.36 * smoothstep(-0.45, 0.85, mu));
	float gaps = 0.24 * (1 - exp(-2.2 * beam)) * day * saturate(gShadow.x);
	scatter = lerp(scatter, scatter * 0.72 + gaps, smoothstep(0,0.28,-gDir.z));
#endif
	return float4(scatter, z, 0, 0);
}
