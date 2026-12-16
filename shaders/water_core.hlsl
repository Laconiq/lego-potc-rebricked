// Eau : reflets du decor (lancer de rayons dans l'image), absorption selon la profondeur,
// ecume au rivage, caustiques sur le fond et scintillement du soleil.
#include "common.hlsl"
#include "sea_common.hlsl"
// Materiau d'origine. Les registres changent d'une eau a l'autre : le mod lit la table du shader du jeu
// et place en tete un "#define R_<nom> <registre>" par constante ou texture presente (voir WaterDetect).
#define MAT(v, r) float4 v : register(r);
#ifdef R_fs_specular_specular
	MAT(mSpec, R_fs_specular_specular)
#else
	static const float4 mSpec = 1;
#endif
MAT(mSpecP, R_fs_specular_params)
MAT(mSurf, R_fs_surface_params)
#ifdef R_fs_fresnel_params
	MAT(mFres, R_fs_fresnel_params)
#else
	static const float4 mFres = float4(0.04, 0, 5, 0);
#endif
MAT(mTint, R_fs_refraction_color)
#ifdef R_fs_fog_color2
	MAT(mRim, R_fs_rimLightColour)
	MAT(mFog, R_fs_fog_color)
	MAT(mFog2, R_fs_fog_color2)
#endif
MAT(mEnv0, R_fs_envRotation0)
MAT(mEnv1, R_fs_envRotation1)
MAT(mEnv2, R_fs_envRotation2)
MAT(mExpo, R_fs_exposure)
#ifdef R_sceneEnvmap_samplerCube
	samplerCUBE sEnv : register(R_sceneEnvmap_samplerCube);
	MAT(mBrdf, R_fs_brdf_params)
#else
	samplerCUBE sEnv : register(R_envmap_samplerCube);
	MAT(mEnvP, R_fs_envmap_params)
#endif
sampler2D sSurf : register(R_surface_sampler);
#ifdef R_vtfNormal_sampler
	sampler2D sVtf : register(R_vtfNormal_sampler);
	MAT(mVtf, R_fs_vtf_kNormal)
#else
	sampler2D sVtf : register(R_surface2_sampler);
	MAT(mVtf, R_fs_surface_params2)
#endif
#if defined(R_layer0_sampler) && defined(R_layer1_sampler) && defined(IN_COLOR0) && defined(IN_COLOR1)
	#define LAYERS		// mer a deux couches de matiere (Isla Cruces...)
	sampler2D sLay0 : register(R_layer0_sampler);
	sampler2D sLay1 : register(R_layer1_sampler);
	MAT(mLay0, R_fs_layer0_diffuse)
	MAT(mLay1, R_fs_layer1_diffuse)
#endif
#ifdef R_specular_sampler
	sampler2D sSpec : register(R_specular_sampler);
#endif
sampler2D sScene : register(s14);
sampler2D sZ : register(s15);

float Z(float2 uv) { return tex2Dlod(sZ, float4(uv, 0, 0)).r; }
float3 Scene(float2 uv) { return tex2Dlod(sScene, float4(uv, 0, 0)).rgb; }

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
			float4 v4 : TEXCOORD4_centroid,
#ifdef IN_TEXCOORD5
			float2 v5 : TEXCOORD5_centroid,
#endif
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
	float2 a = (tex2D(sSurf, v4.xy).xy * 2 - 1) * mSurf.x, b = (tex2D(sVtf, v4.zw).xy * 2 - 1) * mVtf.x;
	float2 d1 = tex2D(sSurf, v4.yx * 2.7 + time * float2(0.013, 0.021)).xy * 2 - 1, d2 = tex2D(sSurf, v4.xy * 5.3 - time * float2(0.027, 0.017)).xy * 2 - 1;
	float2 w = a * 0.5 + b * 0.5 + (d1 * 0.30 + d2 * 0.16) * mSurf.x;
	// Vue de loin, la petite houle se moyenne a zero : deux ondes larges prennent le relais.
	float2 d3 = tex2D(sSurf, v4.yx * 0.23 + time * float2(0.004, -0.003)).xy * 2 - 1, d4 = tex2D(sSurf, v4.xy * 0.071 - time * float2(0.0015, 0.002)).xy * 2 - 1;
	w += (d3 * 0.8 + d4 * 0.6) * mSurf.x * saturate(P.z * 0.05 - 0.15);
	// Objets qui percent la surface : on cherche tout autour un point du decor pose sur le plan d'eau.
	// Au loin (navire a quai vu du ponton), le collier s'elargit pour rester lisible, jusqu'a quatre fois.
	float near_ = 0; float2 away = 0;
	float rot = noise * 6.2831853, wide = clamp(P.z * 0.25, 1, 4);
	[loop] for (int o = 0; o < 14; o++)
	{
		float sn, cs; sincos(o * 2.39996 + rot, sn, cs);
		float rd = 0.14 * wide * sqrt((o + 0.5) / 14);
		float3 q = P + (T * cs + B * sn) * rd;
		float2 quv = EyeUv(q); float3 E = EyePos(quv, Z(quv)) - q;
		float hh = saturate(1 - abs(E.z) / (0.075 * wide)) * saturate(1.15 - rd / (0.15 * wide));
		near_ = max(near_, hh); away += float2(cs, sn) * hh;
	}
	near_ *= saturate(2 - P.z * 0.025);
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

#if defined(IN_TEXCOORD5) && defined(R_fs_fog_color2)
	float trans = v5.x * v5.y;
	float3 fog = lerp(mFog.rgb, mFog2.rgb * (1 - v5.y), v5.x) * mRim.w * mExpo.y;
#else		// eau sans brouillard
	float trans = 1; float3 fog = 0;
#endif
	float3 deep = mTint.rgb * mExpo.y;
	float dl = dot(deep, 0.3333);
	float day = Day();
	// Lumiere ambiante lue dans l'image autour du point : un marais ou une grotte gardent une eau sombre.
	float3 ambC = floorC;
	[unroll] for (int g = 0; g < 6; g++) { float sg, cg; sincos(g * 1.0472 + rot, sg, cg); ambC += min(Scene(saturate(uv + float2(cg, sg * 1.6) * 0.07)), 1); }
	float amb = dot(ambC, 0.3333);
	float lit = saturate(max(day * 1.6, amb / 7 * 2.4));
	deep = lerp(dl * ambC / max(amb, 0.001), deep, 0.45 + 0.55 * day);
	deep = lerp(deep, dl * float3(0.35, 1.30, 1.35), 0.45 * day) * (1.15 + 0.75 * sunL) * lit;
	deep = max(deep, float3(0.07, 0.33, 0.37) * day);		// turquoise, sans trahir la teinte du niveau
	float3 absorb = exp(-lerp(len, depthV * 2.2, 0.6) * float3(1.15, 0.36, 0.30));
	deep *= min(1, 0.27 / max(dot(deep, 0.3333), 0.001));		// jamais laiteux, quelle que soit la teinte du niveau
	float3 body = lerp(deep, floorC, absorb * (1 - mTint.a * 0.12));
	body += ca * deep * 0.45;
	// Lumiere diffusee dans les vagues face au soleil
	float3 L = -normalize(gSun.xyz);
	body += deep * gSunC.rgb * pow(saturate(dot(V, -L) * 0.5 + 0.5), 3) * saturate(dot(N - N0, V) * 2 + 0.2) * 0.6;

	// Reflet : decor visible a l'ecran, sinon ciel du niveau
	float3 R = reflect(-V, Nr);
	if (dot(R, N0) < 0.02) R = normalize(R + N0 * (0.02 - dot(R, N0)));
	float3 er = -(mEnv0.xyz * R.x + mEnv1.xyz * R.y + mEnv2.xyz * R.z);
	float4 e = texCUBElod(sEnv, float4(er, 0));
	float3 sp = mSpec.rgb * mSpecP.y * mExpo.y;
#ifdef R_specular_sampler
	sp *= tex2D(sSpec, v4.xy).rgb;
#endif
#ifdef R_sceneEnvmap_samplerCube
	float3 env = e.rgb * e.rgb * 4 * lerp(4 * e.a, 1, mBrdf.x) * sp;
#else
	float3 env = e.rgb * mEnvP.y * sp;
#endif
	env = max(env, lerp(float3(0.66, 0.78, 0.84), float3(0.30, 0.54, 0.74), saturate(dot(R, gUp.xyz) * 1.6)) * day * 0.72);
	env *= 0.72 / (1 + 0.60 * dot(env, 0.3333));
	// La nuit, le ciel de secours ne doit pas etre plus clair que le decor, sinon les reflets y font des plaques.
	env *= lerp(min(1, (amb / 7 * 1.3 + 0.015) / max(dot(env, 0.3333), 0.001)), 1, day);
	float t = 0.015 * P.z + 0.01, prev = 0, hit = 0; float2 huv = 0;
	float s = t * (0.6 + 0.8 * noise); t = s;
	[loop] for (int i = 0; i < 18; i++)
	{
		float3 q = P + R * t; float2 quv = EyeUv(q);
		if (q.z < 0.1 || any(abs(quv - 0.5) > 0.5)) break;
		float sz = Z(quv), dz = q.z - sz;
		if (dz > 0 && dz < max(0.12, (t - prev) * 1.6)) { hit = 1; huv = quv; break; }
		prev = t; t += s; s *= 1.42;
	}
	if (hit > 0)
	{
		float lo = prev, up = t;
		[loop] for (int j = 0; j < 6; j++) { float m = (lo + up) * 0.5; float3 q = P + R * m; float2 quv = EyeUv(q); if (q.z > Z(quv)) { up = m; huv = quv; } else lo = m; }
	}
	// Rien touche : le ciel se lit au point de fuite du rayon, qui varie sans saut d'un pixel a l'autre.
	float sky = 0;
	if (hit == 0 && R.z > 0.03)
	{
		huv = EyeUv(R * 1000);
		[unroll] for (int m4 = 0; m4 < 4; m4++) { float sn4, cs4; sincos(m4 * 1.5708 + 0.7854, sn4, cs4); sky += Z(saturate(huv + float2(cs4, sn4) * 0.016)) > 300 ? 0.25 : 0; }
		sky *= saturate(R.z * 6 - 0.2);
	}
	float2 ed = smoothstep(0, 0.16, 0.5 - abs(huv - 0.5));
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
	// Au loin, la dentelle fine fourmille : une dentelle trois fois plus grosse prend le relais.
	float far_ = saturate((wide - 1) * 0.5);	// 0 a 4 unites, 1 a partir de 12
	[branch] if (far_ > 0) nse = lerp(nse, Cells(wp * 6 + 3, time * 0.5) * 0.85 + Cells(wp * 14 + 11, time * 0.8) * 0.45, far_);
	float shore = saturate(1 - depthV / 0.075);
	float wave = saturate(sin(depthV * 80 + time * 1.5 + nse * 3) * 0.5 + 0.5);
	float cover = shore * (0.35 + 0.50 * wave);
	// Collier vivant autour des personnages, pontons et rochers : plein contre l'objet, dentelle ensuite
	cover = max(cover, near_ * (0.72 + 0.15 * far_ + 0.22 * sin(near_ * 24 + time * 4)));
	float foam = smoothstep(0, 0.26, nse - lerp(1.02, 0.50, saturate(cover)) + 0.22 * far_ * near_) * saturate(cover * 4);	// jamais pleine : la dentelle reste visible
	foam = saturate(foam * oB.z);
	c = lerp(c, float3(0.86, 0.90, 0.92) * (0.35 + 0.65 * sunL) * lerp(0.22, 1, max(day, lit * 0.6)) * mExpo.y, foam * 0.85 * saturate(v0.w + near_ * 2));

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
