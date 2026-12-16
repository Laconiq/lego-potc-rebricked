// Extraction du bloom : l'original eleve la couleur a la puissance 5, ingerable une fois l'image en HDR.
sampler2D s : register(s0);
float4 tint : register(c30);
float3 B(float3 c) { float m = max(c.r, max(c.g, c.b)); return min(c, 3.0) * saturate((m - 0.85) * 0.8); }
float4 main(float2 a : TEXCOORD0, float2 b : TEXCOORD1) : COLOR { return float4((B(tex2D(s, a).rgb) + B(tex2D(s, b).rgb)) * tint.rgb * 0.30, 1); }
