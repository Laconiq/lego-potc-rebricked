// Halo : agrandissement en tente 3x3 du niveau inferieur, ajoute (melange additif) au niveau courant.
float4 gSrc : register(c221);	// 1/l, 1/h de la source ; z = poids de ce niveau
sampler2D sSrc : register(s0);
float3 S(float2 uv) { return tex2Dlod(sSrc, float4(uv, 0, 0)).rgb; }
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float2 p = gSrc.xy;
	float3 c = S(uv) * 4 + (S(uv + float2(p.x, 0)) + S(uv - float2(p.x, 0)) + S(uv + float2(0, p.y)) + S(uv - float2(0, p.y))) * 2
	         + S(uv + p) + S(uv - p) + S(uv + float2(p.x, -p.y)) + S(uv + float2(-p.x, p.y));
	return float4(c / 16 * gSrc.z, 1);
}
