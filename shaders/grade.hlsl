// Etalonnage : hautes lumieres recuperees, ombres lisibles, couleurs riches mais jamais criardes.
sampler2D sScene : register(s0);
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float3 x = clamp(tex2D(sScene, uv).rgb, 0, 16);
	float3 l = pow(x, 2.2) * 1.02;
	// Epaule filmique sur la luminance ET par canal : les teintes tiennent, les blancs ne brulent pas.
	const float a = 0.30, r = 0.66;
	float3 s = a + r * (1 - exp(-(l - a) / (r * 1.5)));
	l = l < a ? l : s;
	float y = dot(l, float3(0.2126, 0.7152, 0.0722));
	float hi = max(l.r, max(l.g, l.b)), sat = (hi - min(l.r, min(l.g, l.b))) / (hi + 1e-4);
	l = max(lerp(y, l, lerp(1.06, 0.80, sat * sat)), 0);		// vibrance : seules les couleurs extremes sont calmees
	float3 g = pow(l, 1 / 2.2);
	g += 0.030 * (1 - g) * (1 - g) * saturate(g * 10);
	float lum = dot(g, float3(0.299, 0.587, 0.114));
	g *= lerp(float3(0.975, 0.995, 1.03), float3(1.02, 1.0, 0.97), smoothstep(0.15, 0.75, lum));	// ombres froides, lumieres chaudes
	return float4(g, dot(g, float3(0.299, 0.587, 0.114)));
}
