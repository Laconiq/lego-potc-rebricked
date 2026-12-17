#include "disc_common.hlsl"
sampler2D tiles : register(s2);
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 m = 0;
	[loop] for (int i = 0; i < 144; ++i) {
		float2 p = (float2(frac(i / 16.0) * 16, floor(i / 16.0)) + 0.5) / float2(16, 9);
		m += tex2Dlod(tiles, float4(p,0,0));
	}
	float3 mean = m.xyz / max(0.001, m.w);
	float variance = max(0, mean.z - dot(mean.xy, mean.xy));
	float visible = smoothstep(6, 40, m.w) * (1 - smoothstep(300, 700, m.w));
	visible *= 1 - smoothstep(0.002, 0.007, variance);
	return float4(0.5 + mean.xy / float2(cfg.z,1), visible, m.w);
}
