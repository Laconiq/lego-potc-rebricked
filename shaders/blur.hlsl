// Flou separable qui respecte les aretes (profondeur dans B).
#include "common.hlsl"
sampler2D sAo : register(s1);
float4 gDir : register(c220);
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 c = tex2Dlod(sAo, float4(uv, 0, 0));
	float2 sum = c.rg; float w = 1;
	[unroll] for (int i = -4; i <= 4; i++)
	{
		if (i == 0) continue;
		float4 s = tex2Dlod(sAo, float4(uv + gDir.xy * i, 0, 0));
		float k = exp(-i * i / 10.0) * saturate(1.0 - abs(s.b - c.b) / (0.015 * c.b + 0.01));
		sum += s.rg * k; w += k;
	}
	return float4(sum / w, c.b, 1);
}
