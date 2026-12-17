#include "common.hlsl"
sampler2D scene : register(s0);
sampler2D depth : register(s1);
float4 cfg : register(c220); // intensity, linear depth, aspect, sea-only shot
float4 light : register(c221);

float ViewZ(float2 uv)
{
	if (cfg.w) return 100;
	float z = tex2Dlod(depth, float4(uv, 0, 0)).r;
	return cfg.y ? z : gCam.x / (1 - z * gCam.y);
}

float Sky(float2 uv) { return smoothstep(25, 55, ViewZ(uv)); }
float Day() { return max(cfg.w, smoothstep(0.72, 0.95, light.r / max(0.001, light.b))); }
