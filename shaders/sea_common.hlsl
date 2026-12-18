// Shared by the transparent water (water_core) and the open sea (sea_core).
float4 gAxX : register(c220);	// world X axis in camera space; w = x translation
float4 gAxZ : register(c221);	// Z axis; w = y translation
float4 gSun : register(c222);	// sun direction; w = z translation
float4 gSunC : register(c223);
#include "cloud_layers.hlsl"
#include "tune.hlsl"	// water_*, sea_*
float3 CloudReflection(float3 sky, float3 direction)
{
	// Ripples blur the edges. Keep the two largest scales at the
	// same world coordinates as the visible clouds.
	float y = dot(direction, gUp.xyz);
	float2 p = CloudPlane(direction);
	float a = CloudNoise(p * 0.21 + drift.xy).r;
	float b = CloudNoise(CirrusUV(p)).r;
	float cover = smoothstep(0.50, 0.65, a + 0.13 * (b - 0.5) + 0.095 * weather.y);
	float3 lit = lerp(float3(0.04,0.07,0.12), float3(0.68,0.78,0.89), weather.w);
	return lerp(sky, lit, cover * smoothstep(0.002, 0.075, y) * weather.x * 0.75);
}

float3 World(float3 p) { p -= float3(gAxX.w, gAxZ.w, gSun.w); return float3(dot(p, gAxX.xyz), dot(p, gUp.xyz), dot(p, gAxZ.xyz)); }

// 1 in full sun, 0 at night. A moon can be as strong as a sun, but it is much bluer.
float Day() { return smoothstep(0.35, 0.90, gSunC.r) * smoothstep(0.76, 0.92, gSunC.r / max(gSunC.b, 0.01)); }

// Foam lace: walls between cells, in world units, so identical in every level.
float Cells(float2 p, float t)
{
	float2 i = floor(p), f = p - i; float m = 1;
	[unroll] for (int y = -1; y <= 1; y++) [unroll] for (int x = -1; x <= 1; x++)
	{
		float2 g = float2(x, y), h = frac(sin(float2(dot(i + g, float2(127.1, 311.7)), dot(i + g, float2(269.5, 183.3)))) * 43758.5453);
		float2 r = g + 0.5 + 0.42 * sin(t + 6.2831853 * h) - f;
		m = min(m, dot(r, r));
	}
	return sqrt(m);
}
