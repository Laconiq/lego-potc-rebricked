// Copie reduite pour le flou de profondeur : bornee, sinon les flammes HDR bavent en gros halos.
sampler2D s : register(s0);
float4 tint : register(c30);
float4 main(float2 a : TEXCOORD0, float2 b : TEXCOORD1) : COLOR { return float4((min(tex2D(s, a).rgb, 1.1) + min(tex2D(s, b).rgb, 1.1)) * tint.rgb * 0.5, 1); }
