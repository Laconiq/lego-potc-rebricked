// Anticrenelage par recherche d'aretes (principe FXAA), leger renforcement de nettete, tramage.
float4 gPix : register(c216);
sampler2D sLdr : register(s0);
float Y(float2 uv) { return tex2Dlod(sLdr, float4(uv, 0, 0)).a; }
float4 main(float2 uv : TEXCOORD0, float2 vpos : VPOS) : COLOR
{
	float2 p = gPix.xy;
	float4 c = tex2Dlod(sLdr, float4(uv, 0, 0));
	float m = c.a, n = Y(uv - float2(0, p.y)), s = Y(uv + float2(0, p.y)), w = Y(uv - float2(p.x, 0)), e = Y(uv + float2(p.x, 0));
	float hi = max(m, max(max(n, s), max(w, e))), lo = min(m, min(min(n, s), min(w, e))), rng = hi - lo;
	float3 col = c.rgb;
	if (rng > max(0.03, hi * 0.09))
	{
		float nw = Y(uv - p), se = Y(uv + p), ne = Y(uv + float2(p.x, -p.y)), sw = Y(uv + float2(-p.x, p.y));
		float eh = abs(nw + sw - 2 * w) + 2 * abs(n + s - 2 * m) + abs(ne + se - 2 * e);
		float ev = abs(nw + ne - 2 * n) + 2 * abs(w + e - 2 * m) + abs(sw + se - 2 * s);
		bool hz = eh >= ev;
		float a = hz ? n : w, b = hz ? s : e, ga = abs(a - m), gb = abs(b - m);
		bool neg = ga >= gb;
		float stp = (hz ? p.y : p.x) * (neg ? -1 : 1), avg = 0.5 * (m + (neg ? a : b)), g = 0.25 * max(ga, gb);
		float2 ed = uv + (hz ? float2(0, stp * 0.5) : float2(stp * 0.5, 0)), off = hz ? float2(p.x, 0) : float2(0, p.y);
		float2 u1 = ed - off, u2 = ed + off;
		float d1 = Y(u1) - avg, d2 = Y(u2) - avg;
		[unroll] for (int i = 0; i < 10; i++)
		{
			float k = i < 4 ? 1.0 : (i < 8 ? 2.0 : 6.0);
			if (abs(d1) < g) { u1 -= off * k; d1 = Y(u1) - avg; }
			if (abs(d2) < g) { u2 += off * k; d2 = Y(u2) - avg; }
		}
		float l1 = hz ? uv.x - u1.x : uv.y - u1.y, l2 = hz ? u2.x - uv.x : u2.y - uv.y;
		bool near1 = l1 < l2;
		bool good = ((near1 ? d1 : d2) < 0) != (m - avg < 0);
		float o = good ? 0.5 - min(l1, l2) / (l1 + l2) : 0;
		float sub = saturate(abs((2 * (n + s + w + e) + nw + ne + sw + se) / 12 - m) / rng);
		sub = sub * sub * (3 - 2 * sub); o = max(o, sub * sub * 0.6);
		col = tex2Dlod(sLdr, float4(uv + (hz ? float2(0, o * stp) : float2(o * stp, 0)), 0, 0)).rgb;
	}
	else
	{
		float3 nb = tex2Dlod(sLdr, float4(uv + float2(p.x, 0), 0, 0)).rgb + tex2Dlod(sLdr, float4(uv - float2(p.x, 0), 0, 0)).rgb
				  + tex2Dlod(sLdr, float4(uv + float2(0, p.y), 0, 0)).rgb + tex2Dlod(sLdr, float4(uv - float2(0, p.y), 0, 0)).rgb;
		col += clamp((col - nb * 0.25) * 0.25, -0.03, 0.03);
	}
	float d = frac(52.9829189 * frac(dot(vpos, float2(0.06711056, 0.00583715)))) - 0.5;
	return float4(saturate(col + d / 255.0), 1);
}
