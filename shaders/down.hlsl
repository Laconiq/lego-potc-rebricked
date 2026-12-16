// Reduction 4K -> ecran : moyenne de 9 lectures ponderees, leger renfort de nettete borne, tramage anti-bandes.
float4 gOut : register(c217);
float4 oC : register(c210);
sampler2D sImg : register(s0);
float3 S(float2 uv) { return tex2Dlod(sImg, float4(uv, 0, 0)).rgb; }
float4 main(float2 vpos : VPOS) : COLOR	// position tiree du pixel : marche avec n'importe quel maillage du jeu
{
	float2 p = gOut.xy, uv = (vpos + 0.5) * p;
	float3 c = 0.25 * (S(uv + p * float2(-0.25, -0.25)) + S(uv + p * float2(0.25, -0.25)) + S(uv + p * float2(-0.25, 0.25)) + S(uv + p * float2(0.25, 0.25)));
	float3 l = S(uv - float2(p.x, 0)), r = S(uv + float2(p.x, 0)), u = S(uv - float2(0, p.y)), d = S(uv + float2(0, p.y));
	float3 lo = min(c, min(min(l, r), min(u, d))), hi = max(c, max(max(l, r), max(u, d)));
	c = clamp(c + (c - (l + r + u + d) * 0.25) * oC.w, lo, hi);
	float n = frac(52.9829189 * frac(dot(vpos, float2(0.06711056, 0.00583715)))) - 0.5;
	return float4(saturate(c + n / 255.0), 1);
}
