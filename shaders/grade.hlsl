// Etalonnage : hautes lumieres recuperees, ombres lisibles, couleurs riches mais jamais criardes.
float4 oC : register(c210);	// reglages : saturation, contraste, luminosite
float4 oBloom : register(c223);	// x : halo actif (0 ou 1)
static const float kHalo = 1.5;
sampler2D sScene : register(s0);
sampler2D sBloom : register(s1);	// halo, deja en lumiere lineaire
float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float3 x = clamp(tex2D(sScene, uv).rgb, 0, 16);
	float3 l = pow(x, 2.2) * 1.02 + tex2D(sBloom, uv).rgb * (oBloom.x * kHalo);
	// Epaule filmique : moitie par canal (douceur), moitie sur le maximum (la teinte du ciel tient).
	const float a = 0.32, r = 0.62;
	float3 pc = l < a ? l : a + r * (1 - exp(-(l - a) / (r * 1.35)));
	float m = max(l.r, max(l.g, l.b)), mc = m < a ? m : a + r * (1 - exp(-(m - a) / (r * 1.35)));
	l = lerp(pc, l * mc / max(m, 1e-4), 0.6);
	float y = dot(l, float3(0.2126, 0.7152, 0.0722));
	float hi = max(l.r, max(l.g, l.b)), sat = (hi - min(l.r, min(l.g, l.b))) / (hi + 1e-4);
	l = max(lerp(y, l, lerp(1.06, 0.84, sat * sat)), 0);		// vibrance : seules les couleurs extremes sont calmees
	float3 g = pow(l, 1 / 2.2);
	g += 0.030 * (1 - g) * (1 - g) * saturate(g * 10);
	float lum = dot(g, float3(0.299, 0.587, 0.114));
	g *= lerp(float3(0.985, 0.998, 1.015), 1.0, smoothstep(0.10, 0.45, lum));	// ombres a peine plus froides
	g = lerp(dot(g, float3(0.299, 0.587, 0.114)), g, oC.x);
	g = saturate((g - 0.42) * oC.y + 0.42) * oC.z;
	return float4(g, dot(g, float3(0.299, 0.587, 0.114)));
}
