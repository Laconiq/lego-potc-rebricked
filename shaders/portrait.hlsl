// Portrait studio (development): the scene beyond the key distance becomes a flat colour.
#include "common.hlsl"
sampler2D scene : register(s0);
sampler2D depth : register(s1);
float4 key : register(c214);   // rgb background, w distance from the camera
float4 mode : register(c215);  // x: the depth is already linear

float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 base = tex2Dlod(scene, float4(uv, 0, 0));
	float z = mode.x ? tex2Dlod(depth, float4(uv, 0, 0)).r : LinZ(depth, uv);
	return z < key.w ? base : float4(key.rgb, 1);
}
