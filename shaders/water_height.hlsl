// Camera-relative height and distance of the water behind the scenery.
float4 up : register(c218);
float4 main(float4 p : TEXCOORD0_centroid) : COLOR
{
	return float4(dot(p.xyz, up.xyz), p.z, 0, 1);
}
