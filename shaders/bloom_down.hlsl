// Halo : reduction de moitie a 13 lectures. Premiere reduction : passage en lineaire, seuil doux, moyenne ponderee par
// la luminosite (un reflet d'un pixel ne scintille pas d'une image a l'autre).
float4 gSrc : register(c221);	// 1/l, 1/h de la source ; z = premiere reduction
static const float kSeuil = 2.0;	// en lumiere lineaire : seul ce qui depasse le blanc rayonne
static const float kPlafond = 2.0;	// energie maximale d'un pixel dans le halo
float4 gTint : register(c222);	// teinte du halo voulue par le niveau
sampler2D sSrc : register(s0);
float3 S(float2 uv) { return tex2Dlod(sSrc, float4(uv, 0, 0)).rgb; }
float3 Pre(float3 c)
{
	float3 l = pow(clamp(c, 0, 8), 2.2);
	float m = max(l.r, max(l.g, l.b)), k = kSeuil * 0.5;
	float s = clamp(m - kSeuil + k, 0, 2 * k); s = s * s / (4 * k + 1e-4);	// genou : la transition ne se voit pas
	float e = max(s, m - kSeuil);
	return l / max(m, 1e-4) * (e / (1 + e / kPlafond)) * clamp(gTint.rgb, 0, 1.5);	// au-dela, compresse : un objet tres clair ne devient pas un soleil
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
