// R = occlusion ambiante, G = ombre de contact, B = profondeur.
#include "common.hlsl"
sampler2D sDepth : register(s0);
float4 gLight : register(c180);
static const float kRadius = 0.16;
static const int kN = 20;

float3 P(float2 uv) { return EyePos(uv, LinZ(sDepth, uv)); }

float4 main(float2 uv : TEXCOORD0, float2 vpos : VPOS) : COLOR
{
	float z = LinZ(sDepth, uv);
	if (z > 200.0) return float4(1, 1, z, 1);
	float3 p = EyePos(uv, z);
	// Normale geometrique : on garde le cote le plus proche en profondeur pour ne pas deborder sur les aretes.
	float3 l = p - P(uv - float2(gPix.x, 0)), r = P(uv + float2(gPix.x, 0)) - p;
	float3 u = p - P(uv - float2(0, gPix.y)), d = P(uv + float2(0, gPix.y)) - p;
	float3 n = normalize(cross(abs(l.z) < abs(r.z) ? l : r, abs(u.z) < abs(d.z) ? u : d));
	if (dot(n, p) > 0) n = -n;

	float noise = Ign(vpos);
	float2 rad = min(kRadius / (z * 2.0 * abs(gInv.xy)), 0.12);
	float sum = 0;
	[unroll] for (int i = 0; i < kN; i++)
	{
		float k = (i + noise) / kN, a = i * 2.39996 + noise * 6.2831853, s, c;
		sincos(a, s, c);
		float3 v = P(uv + float2(c, s) * rad * k) - p;
		float vv = dot(v, v), vn = dot(v, n);
		sum += saturate(1.0 - vv / (kRadius * kRadius)) * max(0, vn - 0.0012 * z) / sqrt(vv + 1e-4);
	}
	float ao = saturate(1.0 - sum * 2.2 * oA.y / kN);

	// Petit lancer de rayon vers le soleil, pour les details trop fins pour la carte d'ombre.
	float3 L = -normalize(gLight.xyz);
	float contact = 1, len = 0.03;
	float3 o = p + n * (0.0006 + 0.0008 * z);
	[unroll] for (int j = 0; j < 12; j++)
	{
		float3 q = o + L * len * (j + noise) / 12.0;
		float dz = q.z - LinZ(sDepth, EyeUv(q));
		if (dz > 0.0005 + 0.0005 * z && dz < 0.02) contact = 0;
	}
	contact = lerp(contact, 1, saturate((z - 2.0) / 2.0));
	contact = lerp(1, contact, saturate(oA.y));
	return float4(ao, contact, z, 1);
}
