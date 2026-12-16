// Diffusion entre la camera et le premier obstacle, dans les cascades du jeu.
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
	// La direction reste continue hors champ. Ecarter les lunes bleues du jeu.
	float mu = dot(normalize(ray), -normalize(gDir.xyz));
	float phase = 0.05 + 0.20 * smoothstep(-0.2, 0.6, mu) + 0.25 * pow(saturate(mu), 4);
	float day = smoothstep(0.72, 0.95, gCol.r / max(0.001, gCol.b));
	if (z > 200) return float4(0, z, 0, 0);

	const int steps = 32;
	float dz = max(0, min(z, 8) - gCam.x) / steps;
	float3 start = mul(float4(EyePos(uv, gCam.x), 1), gLightMtx).xyz;
	float3 delta = mul(float4(ray * dz, 0), gLightMtx).xyz;
	// Decalage fixe d'un pixel a l'autre pour casser les bandes sans bruit temporel.
	float noise = Ign(pixel), lit = 0;
	[loop] for (int i = 0; i < steps; i++) {
		float3 p = start + delta * (i + noise);
		float r = max(p.x * p.x, p.y * p.y);
		float4 m = (r.xxxx >= gMinR) * (r.xxxx < gMaxR);
		float tile = dot(m, float4(0, 0.25, 0.5, 0.75));
		float2 scale = dot(m, gUvS) * float2(0.5, -0.125);
		float2 st = p.xy * scale + float2(0.5, tile + 0.125);
		float depth = p.z * dot(m, gZS) + dot(m, gZO);
		float4 shadow = tex2Dlod(sShadow, float4(st, 0, 0));
		// Peu de diffusion devant l'objectif pour eviter un voile uniforme.
		float t = (i + noise) / steps;
		lit += dot(shadow >= depth, 0.25) * dot(m, 1) * (t * t);
	}
	// Limiter l'eclat des longues trouees de plein jour.
	float scatter = 0.12 * (1 - exp(-1.65 * lit * dz * phase)) * day * saturate(gShadow.x);
	return float4(scatter, z, 0, 0);
}
