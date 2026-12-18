// The cloud floor is curved, so distant banks approach the horizon.
// Both water shaders project their reflection rays into the same field.
sampler2D cloudMap : register(s13);
float4 drift : register(c212);       // lower and upper offsets, in turns of the noise tile
float4 weather : register(c213);     // opacity, storm, warmth, sunlight
float4 CloudNoise(float2 at) { return tex2Dlod(cloudMap, float4(at, 0, 0)); }

float2 CloudPlane(float3 ray)
{
	float y = max(0, dot(ray, gUp.xyz));
	// A fixed displacement on the deck covers a smaller angle near the horizon.
	return float2(dot(ray, gAxX.xyz), dot(ray, gAxZ.xyz)) / (sqrt(y*y + 0.056) + y);
}

float2 CirrusUV(float2 p) { return float2(p.x - p.y, p.x + p.y) * 0.19 + drift.zw; }

// Height within the cumulus layer runs from zero to one. A flat base
// and rounded tops leave gaps between billows at different distances.
float Density(float2 at, float h, float front)
{
	float4 shape = CloudNoise(at + h * float2(0.013, -0.009));
	float4 fold = CloudNoise(at * 3 + h * float2(-0.04, 0.05) + shape.r * 0.06);
	float crown = h - 0.34;
	float lobes = dot(shape.gba - 0.58, float3(0.24, 0.13, 0.065));
	float mass = shape.r + lobes + 0.29 * (fold.r - 0.5);
	return saturate((mass + front - 0.553 - crown * crown * 0.65) * 12) * smoothstep(0,0.14,h);
}

float4 Clouds(float3 ray, float jitter)
{
	float y = dot(ray, gUp.xyz);
	float horizon = smoothstep(0.004, 0.078, y);
	[branch] if (horizon * weather.x <= 0) return 0;
	float2 p = CloudPlane(ray);
	float2 low = p * 0.21 + drift.xy;
	float4 cirrus = CloudNoise(CirrusUV(p));
	float front = 0.095 * weather.y + 0.13 * (cirrus.r - 0.5);
	low += 0.021 * (CloudNoise(low * 2).rg - 0.55);
	float2 sun = -float2(dot(gSun.xyz, gAxX.xyz), dot(gSun.xyz, gAxZ.xyz));
	float sunHeight = max(0.18, -dot(gSun.xyz, gUp.xyz));
	float forward = saturate(-dot(ray, gSun.xyz));
	float silver = pow(forward, 10);
	float day = weather.w;
	float3 tint = lerp(float3(0.44,0.64,1), float3(1.12,1.02,0.86), day);
	tint = lerp(tint, float3(1,0.55,0.28), weather.z);
	float3 base = lerp(float3(0.015,0.026,0.051), float3(0.22,0.34,0.52), day);
	float3 direct = tint * lerp(0.105, 1.24, day);
	float trans = 1;
	float3 sum = 0;
	// Integrate extinction and scattered light from front to back.
	// Two more density samples follow the sun ray out of each lit cell.
	[loop] for (int i = 0; i < 24; ++i) {
		float h = (i + jitter) / 24;
		float2 at = low + p * (h - 0.43) * 0.026;
		float rho = Density(at, h, front);
		[branch] if (rho > 0) {
			float erosion = CloudNoise(at * 8 + h * float2(0.14,0.12)).r;
			rho = saturate(rho + (erosion - 0.55) * min(0.76, 2 * rho));
			float nearD = Density(at + sun * 0.012, h + sunHeight * 0.23, front);
			float farD = Density(at + sun * 0.037, h + sunHeight * 0.71, front);
			float shadow = exp2(-2.2 * nearD - 3.2 * farD);
			float edge = saturate(0.48 + rho - nearD);
			float3 scatter = base * (0.65 + 0.85 * h)
			               + direct * (0.10 + 0.90 * shadow + 0.34 * edge + silver * (0.35 + shadow));
			float absorb = 1 - exp2(-rho * 0.61);
			sum += trans * absorb * scatter;
			trans *= 1 - absorb;
			if (trans < 0.012) break;
		}
	}
	// A second bank farther from the eye shares the wind of the cumulus.
	// Its greater distance reduces its apparent speed to 62% along the same ray.
	float4 bank = CloudNoise(p * 0.34 + drift.xy + 0.37);
	float distant = smoothstep(0.52, 0.67, bank.r + 0.20 * (bank.g - 0.58) + front);
	distant *= 0.58 * (1 - smoothstep(0.07, 0.26, y));
	sum += trans * distant * (base * 1.21 + direct * (0.32 + bank.b * 0.53));
	trans *= 1 - distant;
	float veil = smoothstep(0.46, 0.72, cirrus.r + 0.15 * (cirrus.g - 0.55)) * 0.46;
	sum += trans * veil * (base + direct * (0.54 + silver));
	float alpha = 1 - trans * (1 - veil);
	return float4(sum / max(alpha, 0.001) * (1 - 0.48 * weather.y), alpha * horizon * weather.x);
}
