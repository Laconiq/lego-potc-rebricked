// Commun a l'eau transparente (water_core) et a la pleine mer (sea_core).
float4 gAxX : register(c220);	// axe X du monde en espace camera ; w = translation x
float4 gAxZ : register(c221);	// axe Z ; w = translation y
float4 gSun : register(c222);	// direction du soleil ; w = translation z
float4 gSunC : register(c223);

float3 World(float3 p) { p -= float3(gAxX.w, gAxZ.w, gSun.w); return float3(dot(p, gAxX.xyz), dot(p, gUp.xyz), dot(p, gAxZ.xyz)); }

// 1 en plein soleil, 0 la nuit. Une lune peut etre aussi forte qu'un soleil, mais elle est bien plus bleue.
float Day() { return smoothstep(0.35, 0.90, gSunC.r) * smoothstep(0.76, 0.92, gSunC.r / max(gSunC.b, 0.01)); }

// Dentelle d'ecume : parois entre des cellules, en unites du monde, donc identique dans tous les niveaux.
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
