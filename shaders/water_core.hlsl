// Eau : reflets du decor (lancer de rayons dans l'image), absorption selon la profondeur,
// ecume au rivage, caustiques sur le fond et scintillement du soleil.
#include "common.hlsl"
float4 gAxX : register(c220);	// axe X du monde en espace camera ; w = translation x
float4 gAxZ : register(c221);	// axe Z ; w = translation y
float4 gSun : register(c222);	// direction du soleil ; w = translation z
float4 gSunC : register(c223);

// Constantes du materiau d'origine
float4 mSpec : register(c8);
float4 mSpecP : register(c10);
float4 mSurf : register(c11);
float4 mRim : register(c14);
float4 mFres : register(c15);
float4 mTint : register(c19);
float4 mVtf : register(c22);
float4 mBrdf : register(c24);
float4 mFog : register(c40);
float4 mEnv0 : register(c42);
float4 mEnv1 : register(c43);
float4 mEnv2 : register(c44);
float4 mExpo : register(c45);
float4 mFog2 : register(c49);

float4 mEnvP : register(c17);
samplerCUBE sEnv : register(ENV_REG);
#ifdef LAYERS		// mer a deux couches de matiere (Isla Cruces...)
	sampler2D sLay0 : register(s5);
	sampler2D sLay1 : register(s6);
	sampler2D sSurf : register(s7);
	sampler2D sVtf : register(s8);
	float4 mLay0 : register(c4);
	float4 mLay1 : register(c5);
	#define VTF_K mSurf2.x
	float4 mSurf2 : register(c12);
#else
	sampler2D sSurf : register(s5);
	sampler2D sVtf : register(s6);
	#define VTF_K mVtf.x
#endif
sampler2D sScene : register(s12);
sampler2D sZ : register(s13);

float Z(float2 uv) { return tex2Dlod(sZ, float4(uv, 0, 0)).r; }
float3 Scene(float2 uv) { return tex2Dlod(sScene, float4(uv, 0, 0)).rgb; }
float3 World(float3 p) { p -= float3(gAxX.w, gAxZ.w, gSun.w); return float3(dot(p, gAxX.xyz), dot(p, gUp.xyz), dot(p, gAxZ.xyz)); }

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

float Caustic(float2 p, float t)
{
	float2 i = p; float c = 1;
	[unroll] for (int n = 0; n < 4; n++)
	{
		float k = t * (1.0 - 3.5 / (n + 1));
		i = p + float2(cos(k - i.x) + sin(k + i.y), sin(k - i.y) + cos(k + i.x));
		c += 1.0 / length(float2(p.x / (sin(i.x + k) / 0.005), p.y / (cos(i.y + k) / 0.005)));
	}
	c = 1.17 - pow(c / 4, 1.4);
	return saturate(pow(abs(c), 8));
}

float4 main(float4 v0 : TEXCOORD0_centroid, float4 v1 : TEXCOORD1_centroid, float4 v2 : TEXCOORD2_centroid, float4 v3 : TEXCOORD3_centroid,
			float4 v4 : TEXCOORD4_centroid, float2 v5 : TEXCOORD5_centroid,
#ifdef LAYERS
			float3 vCol : COLOR0, float vLay : COLOR1,
#endif
			float2 vpos : VPOS) : COLOR
{
	float3 P = v0.xyz, V = normalize(-P);
	float2 uv = (vpos + 0.5) * gPix.xy;
	float time = gUp.w, noise = Ign(vpos);

	// Normale : les deux couches du jeu, plus deux plus fines ; aplatie au loin contre le fourmillement.
	float3 T = normalize(v2.xyz), B = normalize(v3.xyz), N0 = normalize(v1.xyz);
	float2 a = (tex2D(sSurf, v4.xy).xy * 2 - 1) * mSurf.x, b = (tex2D(sVtf, v4.zw).xy * 2 - 1) * VTF_K;
	float2 d1 = tex2D(sSurf, v4.yx * 2.7 + time * float2(0.013, 0.021)).xy * 2 - 1, d2 = tex2D(sSurf, v4.xy * 5.3 - time * float2(0.027, 0.017)).xy * 2 - 1;
	float2 w = a * 0.5 + b * 0.5 + (d1 * 0.30 + d2 * 0.16) * mSurf.x;
	// Objets qui percent la surface : on cherche tout autour un point du decor pose sur le plan d'eau.
	float near_ = 0; float2 away = 0;
	float rot = noise * 6.2831853;
	[loop] for (int o = 0; o < 14; o++)
	{
		float sn, cs; sincos(o * 2.39996 + rot, sn, cs);
		float rd = 0.14 * sqrt((o + 0.5) / 14);
		float3 q = P + (T * cs + B * sn) * rd;
		float2 quv = EyeUv(q); float3 E = EyePos(quv, Z(quv)) - q;
		float hh = saturate(1 - abs(E.z) / 0.075) * saturate(1.15 - rd / 0.15);
		near_ = max(near_, hh); away += float2(cs, sn) * hh;
	}
	near_ *= saturate(3 - P.z * 0.4);
	float ring = sin(near_ * 26 + time * 5.5) * near_ * (1 - near_) * 4;
	w += away / (length(away) + 0.3) * ring * 0.55;
	float flat_ = 1 / (1 + P.z * 0.06);
	float3 N = normalize(N0 + (T * w.x + B * w.y) * flat_);
	float3 Nr = normalize(N0 + (T * w.x + B * w.y) * flat_ * 0.55);	// plus calme, pour des reflets lisibles

	// Ce qu'on voit a travers : refraction proportionnelle a l'epaisseur d'eau.
	float z0 = Z(uv), thick = max(0, z0 - P.z);
	float2 off = (N - N0).xy * float2(1, -1) * saturate(thick * 3) * 0.06 / max(P.z * 0.25, 0.6);
	float2 ruv = saturate(uv + off); float z1 = Z(ruv);
	if (z1 < P.z) { ruv = uv; z1 = z0; }
	float3 Q = EyePos(ruv, min(z1, 400));
	float len = max(0, length(Q) - length(P));
	float3 floorC = Scene(ruv);
	float sunL = dot(gSunC.rgb, 0.3333);

	float depthV = max(0, dot(P - Q, gUp.xyz));
	float3 wq = World(Q);
	float ca = Caustic(fmod(abs(wq.xz) * 9.0, 6.2831853) - 250.0, time * 0.7 + 23.0);
	ca *= oB.y * sunL * saturate(depthV * 18) * exp(-depthV * 0.7) * saturate(2.2 - P.z * 0.22);
	floorC = floorC * (1 + ca * 1.8) + ca * gSunC.rgb * float3(0.16, 0.24, 0.22);

	float trans = v5.x * v5.y;
	float3 fog = lerp(mFog.rgb, mFog2.rgb * (1 - v5.y), v5.x) * mRim.w * mExpo.y;
	float3 deep = mTint.rgb * mExpo.y;
	float dl = dot(deep, 0.3333);
	deep = lerp(deep, dl * float3(0.35, 1.30, 1.35), 0.45) * (1.15 + 0.75 * sunL);
	float day = saturate(gSunC.r); day *= day;
	deep = max(deep, float3(0.07, 0.33, 0.37) * day);		// turquoise, sans trahir la teinte du niveau
	float3 absorb = exp(-lerp(len, depthV * 2.2, 0.6) * float3(1.15, 0.36, 0.30));
	deep *= min(1, 0.34 / max(dot(deep, 0.3333), 0.001));		// jamais laiteux, quelle que soit la teinte du niveau
	float3 body = lerp(deep, floorC, absorb * (1 - mTint.a * 0.35));
	body += ca * deep * 0.45;
	// Lumiere diffusee dans les vagues face au soleil
	float3 L = -normalize(gSun.xyz);
	body += deep * gSunC.rgb * pow(saturate(dot(V, -L) * 0.5 + 0.5), 3) * saturate(dot(N - N0, V) * 2 + 0.2) * 0.6;

	// Reflet : decor visible a l'ecran, sinon ciel du niveau
	float3 R = reflect(-V, Nr);
	if (dot(R, N0) < 0.02) R = normalize(R + N0 * (0.02 - dot(R, N0)));
	float3 er = -(mEnv0.xyz * R.x + mEnv1.xyz * R.y + mEnv2.xyz * R.z);
	float4 e = texCUBElod(sEnv, float4(er, 0));
#ifdef ENV_PLAIN
	float3 env = e.rgb * mEnvP.y * mSpec.rgb * mSpecP.y * mExpo.y;
#else
	float3 env = e.rgb * e.rgb * 4 * lerp(4 * e.a, 1, mBrdf.x) * mSpec.rgb * mSpecP.y * mExpo.y;
#endif
	env = max(env, lerp(float3(0.66, 0.78, 0.84), float3(0.30, 0.54, 0.74), saturate(dot(R, gUp.xyz) * 1.6)) * day * 0.72);
	env *= 0.80 / (1 + 0.45 * dot(env, 0.3333));
	float t = 0.015 * P.z + 0.01, prev = 0, hit = 0, sky = 0; float2 huv = 0;
	float s = t * (0.6 + 0.8 * noise); t = s;
	[loop] for (int i = 0; i < 18; i++)
	{
		float3 q = P + R * t; float2 quv = EyeUv(q);
		if (q.z < 0.1 || any(abs(quv - 0.5) > 0.5)) break;
		float sz = Z(quv), dz = q.z - sz;
		if (dz > 0 && dz < max(0.12, (t - prev) * 1.6)) { hit = 1; huv = quv; break; }
		if (sz > 300) { sky = 1; huv = quv; } else sky = 0;
		prev = t; t += s; s *= 1.42;
	}
	if (hit > 0)
	{
		float lo = prev, up = t;
		[loop] for (int j = 0; j < 6; j++) { float m = (lo + up) * 0.5; float3 q = P + R * m; float2 quv = EyeUv(q); if (q.z > Z(quv)) { up = m; huv = quv; } else lo = m; }
	}
	float2 ed = saturate((0.5 - abs(huv - 0.5)) * float2(8, 8));
	float k = max(hit, sky * 0.85) * ed.x * ed.y * saturate(1.5 - R.z * -2.0);
	float3 refl = lerp(env, min(Scene(huv), 2.0), saturate(k));

	float f1 = 1 - saturate(dot(Nr, V));
	float F = max(0.04 + 0.96 * pow(f1, 4.0), lerp(pow(f1, max(mFres.z, 1)), 1, mFres.x) * 0.30);
	float3 c = lerp(body, refl, min(F * 0.95 * oB.x, 0.80));

	// Scintillement du soleil
	float3 H = normalize(L + V); float nh = saturate(dot(N, H));
	float spec = pow(nh, 420) * 9.0 + pow(nh, 60) * 0.35;
	c += gSunC.rgb * spec * saturate(dot(N0, L) * 4) * (0.15 + F);

	// Ecume au rivage et autour des objets : deux vaguelettes qui avancent vers le bord
	float2 wp = World(P).xz + (N - N0).xz * 0.02;
	float nse = Cells(wp * 17, time * 0.7) * 0.85 + Cells(wp * 41 + 7, time * 1.1) * 0.45;
	float shore = saturate(1 - depthV / 0.075);
	float wave = saturate(sin(depthV * 80 + time * 1.5 + nse * 3) * 0.5 + 0.5);
	float cover = shore * (0.35 + 0.50 * wave);
	// Collier vivant autour des personnages, pontons et rochers : plein contre l'objet, dentelle ensuite
	cover = max(cover, near_ * (0.72 + 0.22 * sin(near_ * 24 + time * 4)));
	float foam = smoothstep(0, 0.22, nse - lerp(1.02, 0.30, saturate(cover))) * saturate(cover * 4);
	foam = saturate(foam * oB.z);
	c = lerp(c, float3(0.86, 0.90, 0.92) * (0.35 + 0.65 * sunL) * mExpo.y, foam * 0.85 * saturate(v0.w + near_ * 2));

#ifdef LAYERS
	float4 l1 = tex2D(sLay1, v4.zw), l0 = tex2D(sLay0, v4.xy) * mLay0; float la = saturate(l1.a * mLay1.a * vLay);
	c = lerp(c, lerp(l0.rgb, l1.rgb, la) * vCol * mExpo.y, saturate(lerp(l0.a, la, la)) * 0.10);
#endif
	c = c * trans + fog;
	c = lerp(Scene(uv), c, max(saturate(len * 60) * v0.w, foam * saturate(near_ * 3) * 0.9));		// bord fondu, sans ligne de coupe
#ifdef LAYERS
	return float4(max(c, 0), 1);
#else
	return float4(max(c, 0), 0);
#endif
}
