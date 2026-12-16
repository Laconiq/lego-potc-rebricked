#include "common.hlsl"
sampler2D sDepth : register(s0);
float4 main(float2 uv : TEXCOORD0) : COLOR { return LinZ(sDepth, uv); }
