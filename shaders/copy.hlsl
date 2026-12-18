// Plain copy, to an 8-bit target: the photo is read back from it.
sampler2D sImg : register(s0);
float4 main(float2 uv : TEXCOORD0) : COLOR { return float4(saturate(tex2Dlod(sImg, float4(uv, 0, 0)).rgb), 1); }
