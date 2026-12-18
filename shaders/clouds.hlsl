#include "common.hlsl"
#include "sea_common.hlsl"
sampler2D scene : register(s0);
sampler2D depth : register(s1);
float4 mode : register(c214);

float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 base = tex2Dlod(scene, float4(uv, 0, 0));
	float z = mode.x ? tex2Dlod(depth, float4(uv,0,0)).r : LinZ(depth, uv);
	if (!mode.y) z = 1000;
	// Each split-screen view leaves the other player's half cleared.
	float peak = max(base.r, max(base.g, base.b));
	[branch] if (z < 90 || peak <= 0) return base;
	float3 ray = normalize(float3((uv - 0.5) * float2(2, -2) * gInv.xy + gInv.zw, 1));
	float4 layer = Clouds(ray, Ign(uv * gPix.zw));
	layer.a *= smoothstep(90, 160, z);
	float disk = smoothstep(0.85, 1.8, peak);
	float height = saturate(dot(ray, gUp.xyz));
	float clear = smoothstep(0.01, 0.30, height) * saturate((base.b - base.r) * 4) * weather.w;
	base.rgb *= 1 + clear * float3(-0.38, -0.16, 0.13);
	base.rgb = lerp(base.rgb, layer.rgb * mode.z, layer.a * (1 - 0.92 * disk));
	return base;
}
