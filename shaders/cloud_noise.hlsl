// One periodic tile, baked once. The lower octaves give the cloud banks
// their silhouettes. The ridges break up the edges at grazing angles.
float Noise(float2 uv, float period)
{
	float2 p = uv * period, f = frac(p);
	f = f * f * (3 - 2 * f);
	float4 cell = frac((floor(p).xyxy + float4(0,0,1,1)) / period) * period;
	float4 h = frac((cell.xzxz * 0.1031 + cell.yyww * 0.11369) * 0.73);
	h = frac((h + 19.19) * h * (h + 7.13));
	return lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y);
}

// Distance to the nearest bubble in a toroidal grid. Three sizes of
// bubbles carve rounded lobes into the banks of fractal noise.
float Cell(float2 uv, float period)
{
	float2 p = uv * period, center = floor(p);
	float dist = 1;
	[loop] for (int i = 0; i < 9; ++i) {
		float row = floor(i / 3.0);
		float2 cell = center + float2(i - 3 * row, row) - 1;
		float2 q = frac(cell / period) * period;
		float2 h = frac(q * float2(0.1031, 0.1137));
		h += dot(h, h.yx + 19.19);
		float2 r = cell + 0.1 + 0.8 * frac(h * (h + h.yx)) - p;
		dist = min(dist, dot(r, r));
	}
	return 1 - sqrt(dist);
}

float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float sum = 0;
	float weight = 1, total = 0, period = 8;
	[unroll] for (int i = 0; i < 7; ++i) {
		float n = Noise(uv + float2(0.351, 0.723) * i, period);
		period *= 2;
		sum += weight * n;
		total += weight;
		weight *= 0.65;
	}
	return float4(sum / total, Cell(uv, 16), Cell(uv, 32), Cell(uv, 64));
}
