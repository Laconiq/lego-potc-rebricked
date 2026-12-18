// Sun: 4096 cascaded shadows with penumbra, GGX reflections and sky fill light.
#include "common.hlsl"
#include "metal.hlsl"
sampler2D sDepth  : register(s0);
sampler2D sNormal : register(s2);
sampler2D sShadow : register(s4);	// Fetch4 : 4 texels per fetch
sampler2D sAlbedo : register(s6);
sampler2D sAo     : register(s9);
float4 gShadow      : register(c150);
row_major float4x4 gLightMtx : register(c153);
float4 gMinR : register(c157);
float4 gMaxR : register(c158);
float4 gUvS  : register(c159);
float4 gZS   : register(c160);
float4 gZO   : register(c161);
float4 gDir  : register(c180);
float4 gCol  : register(c181);
float4 gPar  : register(c182);
float4 gFall : register(c183);
float4 cloudLight : register(c207);
sampler2D cloudMap : register(s12);

#define kSize (oA.w * float2(1, 4))
static const int kPcf = 16, kBlock = 6;

float2 Vogel(int i, float n, float phi) { float s, c; sincos(i * 2.39996 + phi, s, c); return float2(c, s) * sqrt((i + 0.5) / n); }

float Shadow(float3 p, float3 n, float ndl, float noise)
{
	float3 q0 = mul(float4(p, 1), gLightMtx).xyz;
	float rr = max(q0.x * q0.x, q0.y * q0.y);
	// Cascade edge softened by dithering.
	float rd = rr * (1.0 + 0.12 * noise);
	float4 m = (rd.xxxx >= gMinR) * (rd.xxxx < gMaxR);
	if (dot(m, 1) < 0.5) return 1;
	float uvs = dot(m, gUvS), zs = dot(m, gZS), zo = dot(m, gZO), tile = dot(m, float4(0, 0.25, 0.5, 0.75));
	float texel = 2.0 / (oA.w * uvs);						// size of a texel, in world units
	float zUnit = length(float3(gLightMtx[0].z, gLightMtx[1].z, gLightMtx[2].z)) * zs;

	float3 q = mul(float4(p + n * (texel * 1.5 + 0.0008) * (1.5 - ndl), 1), gLightMtx).xyz;
	float2 uv = q.xy * uvs * float2(0.5, -0.125) + float2(0.5, 0.125 + tile);
	float z = min(q.z * zs + zo, 0.99);
	float2 toUv = uvs * float2(0.5, 0.125);
	float phi = noise * 6.2831853;

	// Average distance of whatever casts the shadow.
	float search = max(0.006, texel * 2.0), sum = 0, cnt = 0;
	[unroll] for (int i = 0; i < kBlock; i++)
	{
		float4 s = tex2Dlod(sShadow, float4(uv + Vogel(i, kBlock, phi) * search * toUv, 0, 0));
		float4 b = s < z - search * zUnit * 0.25;
		sum += dot(s, b); cnt += dot(b, 1);
	}
	float dist = cnt > 0 ? max(0, z - sum / cnt) / zUnit : 0;
	// Deliberately short penumbra: distant foliage and lattices must stay readable.
	float r = clamp(dist * 0.0012 * oA.x, texel * 1.25 * max(oA.x, 0.6), max(texel * 1.25, 0.0035 * oA.x));

	float lit = 0, bias = r * zUnit * 0.6 * sqrt(saturate(1 - ndl * ndl)) / max(ndl, 0.25);
	[unroll] for (int j = 0; j < kPcf; j++)
	{
		float2 t = uv + Vogel(j, kPcf, phi) * r * toUv;
		float4 s = tex2Dlod(sShadow, float4(t, 0, 0));
		float2 f = frac(t * kSize);
		float4 w = float4(f.x * (1 - f.y), (1 - f.x) * f.y, f.x * f.y, (1 - f.x) * (1 - f.y));
		lit += dot(s >= z - bias, w);
	}
	return lit / kPcf;
}

float4 main(float4 v0 : TEXCOORD0, float4 v1 : TEXCOORD1, float2 vpos : VPOS) : COLOR
{
	float2 uv = v0.xy;
	float z = v1.x / (1.0 - tex2Dlod(sDepth, float4(uv, 0, 0)).r * v1.y);
	float3 p = float3(v0.zw * z + float2(v1.w, 0), z);
	float4 nt = tex2Dlod(sNormal, float4(uv, 0, 0)), al = tex2Dlod(sAlbedo, float4(uv, 0, 0));
	float4 ao = tex2Dlod(sAo, float4(uv, 0, 0));

	float3 n;
	n.xy = nt.xy * 2 - 1;
	n.xy = sign(n.xy) * (1 - n.xy * n.xy);
	n.z = -sqrt(saturate(1 - dot(n.xy, n.xy)));
	n = normalize(n);

	float3 L = -normalize(gDir.xyz), V = normalize(-p), H = normalize(L + V);
	float ndl = saturate(dot(n, L)), ndv = saturate(dot(n, V)) + 1e-3, ndh = saturate(dot(n, H)), vdh = saturate(dot(V, H));

	// ThinSurface marks only the material byte. Keep the high shadow bit.
	float tag = al.a * 255 - (al.a > 0.5 ? 128 : 0);
	float2 thin = 1 - step(0.25, abs(tag - float2(48.5, 52.5)));
	float day = smoothstep(0.72, 0.95, gCol.r / max(0.001, gCol.b));
	float back = saturate(-dot(n, L));
	// Foliage cards share smoothed normals across many little blades.
	// Wrap directional light around the card and favour sunward views.
	float wrap = saturate(1.0 - dot(n, L));
	float scatter = smoothstep(-0.45, 0.75, -dot(V, L));
	float through = oD.y * day * dot(thin, float2(0.52, 0.36))
	              * (wrap * 0.55 + scatter * (0.32 + 0.38 * back));
	float sh = 1;
	if (al.a > 0.5 && (ndl > 0 || through > 0))
	{
		float3 facing = ndl > 0 ? n : -n;
		sh = lerp(1, Shadow(p, facing, ndl + back, Ign(vpos)) * ao.g, gShadow.x * (1 - saturate((z - gShadow.y) * gShadow.z)));
	}

	// GGX, roughness derived from the original exponent
	float power = nt.a * 128.0, rough = clamp(pow(2.0 / (power + 2.0), 0.25), 0.22, 1.0), a2 = rough * rough * rough * rough;
	float dn = ndh * ndh * (a2 - 1) + 1, D = a2 / (3.14159 * dn * dn), k = (rough + 1) * (rough + 1) / 8;
	float G = 1.0 / ((ndl * (1 - k) + k) * (ndv * (1 - k) + k) * 4.0);
	float f0 = saturate(nt.b) * 0.5, F = f0 + (max(f0, 0.5 * nt.b) - f0) * pow(1 - vdh, 5);
	float spec = min(D * G * F, 4.0) * gPar.x;

	float cover = 0;
	[branch] if (cloudLight.z > 0)
		cover = smoothstep(0.44, 0.68, tex2Dlod(cloudMap, float4(cloudLight.xy, 0, 0)).r);
	float3 sun = gCol.rgb * float3(1.05, 0.985, 0.90) * (1 - cloudLight.z * cover);
	float3 c = al.rgb * (sun * (gPar.z * ndl * sh * 1.06 + gPar.y)) + sun * spec * ndl * sh;

	// Scattered light retains the leaf veins, stitching and cast shadows.
	c += al.rgb * sun * float3(1.35, 1, 0.54) * (through * gPar.z * sh * ao.r);

	// Fill: sky from above, warm bounce from below.
	float up = dot(n, normalize(gUp.xyz)) * 0.5 + 0.5;
	c += al.rgb * lerp(float3(0.034, 0.029, 0.023), float3(0.045, 0.060, 0.078), up) * ao.r * gPar.z * dot(gCol.rgb, 0.3333);

	// Sky reflection (grazing) and LEGO plastic gloss, marked by the albedo alpha.
	float3 R = reflect(-V, n), upv = normalize(gUp.xyz);
	float isChar = step(0.2, frac(al.a * 255.0 / 128.0) - 0.0) * step(0.45, frac(al.a * 255.0 / 128.0));
	float gloss = saturate(nt.b * 1.2) * (1 - rough * 0.6) + isChar * 0.35;
	float fr = 0.04 + 0.96 * pow(1 - saturate(dot(n, V)), 5);
	float3 env = lerp(float3(0.10, 0.09, 0.08), float3(0.62, 0.74, 0.88), smoothstep(-0.25, 0.55, dot(R, upv)));
	c += oA.z * env * fr * gloss * ao.r * dot(gCol.rgb, 0.3333) * gPar.z * lerp(0.45, 1, sh);

	float hi = max(al.r, max(al.g, al.b)), lo = min(al.r, min(al.g, al.b));
	// Combine the LEGO colour ranges and the original specular response.
	// Discard grazing highlights on plastic and keep very shiny scenery.
	float neutral = 1 - smoothstep(0.12, 0.30, (hi - lo) / max(hi, 0.01));
	float gold = smoothstep(0.33, 0.45, al.r) * smoothstep(0.56, 0.72, al.g / max(al.r, 0.01))
	           * smoothstep(0.14, 0.22, al.g - al.b) * step(al.g, al.r);
	float polished = smoothstep(0.62, 0.78, nt.a) * smoothstep(0.04, 0.06, nt.b) * smoothstep(0.23, 0.41, ndv);
	// Weathered grey wood shares the gloss of metal (Maelstrom deck): a mid grey counts as silver only when
	// almost perfectly neutral, otherwise it needs the brighter albedo of polished metal.
	float grey = 1 - smoothstep(0.04, 0.08, (hi - lo) / max(hi, 0.01));
	float silver = max(grey * smoothstep(0.20, 0.28, hi), neutral * smoothstep(0.38, 0.50, hi)) * (1 - smoothstep(0.69, 0.77, hi));
	float roughMetal = (1 - smoothstep(0.32, 0.65, nt.a)) * smoothstep(0.32, 0.62, nt.b);
	float amount = metal.x * max(polished * max(silver, gold), roughMetal * max(neutral, gold));
	[branch] if (amount > 0) {
		float3 tint = lerp(float3(0.92, 0.96, 1), float3(1, 0.67, 0.2), gold);
		c += Probe(R) * tint * amount * (0.16 + 0.14 * fr) * ao.r;
	}
	c += sun * gPar.z * ao.a * float3(1, 0.91, 0.74);
	float fade = 1 - saturate((z - gFall.x) * gFall.y);
	return float4(c * fade, 1);
}
