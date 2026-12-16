// Multiplies the ambient light already laid down in the image.
sampler2D sAo : register(s1);
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float ao = tex2D(sAo, uv).r;
	return float4(lerp(float3(0.30, 0.32, 0.36), 1.0, ao), 1);
}
