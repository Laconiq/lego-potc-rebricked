// First and second moments of bright sky pixels on a 256 x 108 grid.
#include "disc_common.hlsl"
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 sum = 0;
	[loop] for (int i = 0; i < 192; ++i) {
		float2 p = uv + (float2(frac(i / 16.0) * 16, floor(i / 16.0)) - float2(7.5, 5.5)) / float2(256,108);
		float3 c = tex2Dlod(scene, float4(p, 0, 0)).rgb;
		float level = lerp(min(c.g, c.b), min(c.g, c.r), Day());
		float w = Sky(p) * smoothstep(0.76, 0.95, level) * (1 - smoothstep(0.55,0.7,p.y));
		if (cfg.w) w = smoothstep(0.87,1.02,c.r) * smoothstep(0.68,0.83,c.g) * smoothstep(0.02,0.1,c.r-c.b);
		float2 q = (p - 0.5) * float2(cfg.z, 1);
		sum += w * float4(q, dot(q,q), 1);
	}
	return sum;
}
