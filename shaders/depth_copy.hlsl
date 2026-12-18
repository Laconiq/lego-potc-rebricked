// Downsized copy for the depth blur: clamped, otherwise HDR flames bleed into big halos.
#include "tune.hlsl"	// depth_copy_ceiling
sampler2D s : register(s0);
float4 tint : register(c30);
float4 main(float2 a : TEXCOORD0, float2 b : TEXCOORD1) : COLOR { return float4((min(tex2D(s, a).rgb, depth_copy_ceiling) + min(tex2D(s, b).rgb, depth_copy_ceiling)) * tint.rgb * 0.5, 1); }
