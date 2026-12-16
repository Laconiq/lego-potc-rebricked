#include "common.hlsl"
sampler2D scene : register(s0);
sampler2D depth : register(s1);
sampler2D water : register(s2);
float4 wet : register(c220); // strength, rainfall, water mesh, linear depth

float Z(float2 uv)
{
	float z = tex2Dlod(depth, float4(uv, 0, 0)).r;
	return wet.w ? z : gCam.x / (1 - z * gCam.y);
}

float3 Position(float2 uv) { return EyePos(uv, Z(uv)); }
float3 ColorAt(float2 uv) { return tex2Dlod(scene, float4(uv, 0, 0)).rgb; }

float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float4 base = tex2Dlod(scene, float4(uv, 0, 0));
	float3 p = Position(uv);
	if (p.z <= 0 || p.z > 40) return base;
	float2 surface = tex2Dlod(water, float4(uv, 0, 0)).rg;
	float height = dot(p, gUp.xyz) - surface.x;
	float edge = 0;
	if (wet.z && surface.y > 0) {
		// Skip water pixels and the scenery seen through them.
		if (height < 0.002 || p.z >= surface.y - 0.002 * p.z) return base;
		edge = smoothstep(0.002, 0.012, height) * (1 - smoothstep(0.035, 0.19, height));
		edge *= 1 - smoothstep(0.35, 1.1, length(p) * (surface.y / p.z - 1));
	}
	[branch] if (edge + wet.y <= 0) return base;

	// Use the nearest depth neighbour on each axis at silhouettes.
	float2 dx = float2(gPix.x, 0) * 2, dy = float2(0, gPix.y) * 2;
	float3 a = Position(uv + dx) - p, b = p - Position(uv - dx);
	float3 c = Position(uv + dy) - p, d = p - Position(uv - dy);
	float3 n = normalize(cross(abs(a.z) < abs(b.z) ? a : b, abs(c.z) < abs(d.z) ? c : d));
	float3 v = normalize(-p);
	if (dot(n, v) < 0) n = -n;
	float rain = wet.y * smoothstep(0.72, 0.96, dot(n, gUp.xyz)) * (1 - smoothstep(9, 18, p.z));
	float amount = max(edge, rain) * wet.x * (1 - smoothstep(18, 40, p.z));
	[branch] if (amount <= 0) return base;

	// Trace a short reflection in the current view. At the edges fade to a
	// muted highlight tinted with the local light, including in dark caves.
	float3 r = reflect(-v, n);
	float fresnel = pow(1 - saturate(dot(n, v)), 3);
	float luminance = dot(base.rgb, float3(0.30, 0.59, 0.11));
	float3 reflection = lerp(base.rgb, luminance.xxx, 0.65) * (1.25 + 0.75 * saturate(dot(r, gUp.xyz)));
	float t = max(0.025, 0.018 * p.z), previous = 0;
	[loop] for (int i = 0; i < 12; ++i) {
		float3 q = p + r * t;
		float2 at = EyeUv(q);
		if (q.z < gCam.x || any(abs(at - 0.5) >= 0.5)) break;
		float dz = q.z - Z(at);
		if (dz > 0 && dz < 0.05 + t * 0.3) {
			[unroll] for (int j = 0; j < 3; j++) {
				float mid = (previous + t) * 0.5;
				float3 test = p + r * mid;
				float2 sampleUV = EyeUv(test);
				if (test.z > Z(sampleUV)) { t = mid; at = sampleUV; }
				else previous = mid;
			}
			float2 fade = smoothstep(0, 0.08, 0.5 - abs(at - 0.5));
			float3 reflected = (ColorAt(at) * 2 + ColorAt(at + dx) + ColorAt(at - dx)) * 0.25;
			reflection = lerp(reflection, min(reflected * 1.4, 1.4), fade.x * fade.y);
			break;
		}
		previous = t; t *= 1.45;
	}
	float gloss = 0.10 + 0.30 * fresnel + 0.16 * rain;
	float3 film = lerp(base.rgb * (0.63 + 0.15 * rain), reflection, gloss);
	return float4(max(0, lerp(base.rgb, film, amount)), base.a);
}
