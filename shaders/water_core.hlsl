// Water: scenery reflections (ray casting in the image), depth-based absorption,
// shore foam, caustics on the bottom and sun glitter.
#include "common.hlsl"
#include "sea_common.hlsl"
// Original material. Registers change from one water to another: the mod reads the game shader's table
// and puts a "#define R_<name> <register>" at the top for each constant or texture present (see WaterDetect).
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
#elif defined(R_surface2_sampler)
	sampler2D sVtf : register(R_surface2_sampler);
	MAT(mVtf, R_fs_surface_params2)
#else
	#define ONE_WAVE	// middle of a pond
#endif
// The waves and the materials do not read the same pair of coordinates in every water (ZW_...: see WaterLayout).
#ifdef ZW_surface_sampler
	#define UV_WAVE v4.zw
	#define UV_BASE v4.xy
	#define UV_OVER v4.xy
#else
	#define UV_WAVE v4.xy
	#define UV_BASE v4.xy
	#define UV_OVER v4.zw
#endif
#if defined(POND)
	sampler2D sLay0 : register(R_layer0_sampler);
	MAT(mLay0, R_fs_layer0_diffuse)
	#ifdef R_layer1_sampler
		sampler2D sLay1 : register(R_layer1_sampler);
		MAT(mLay1, R_fs_layer1_diffuse)
	#endif
#elif defined(R_layer0_sampler) && defined(R_layer1_sampler) && defined(IN_COLOR0) && defined(IN_COLOR1)
	#define LAYERS		// sea with two material layers (Isla Cruces...)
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

// Level sky, as the game decodes it.
float3 Sky(float4 e)
{
#ifdef R_sceneEnvmap_samplerCube
	return e.rgb * e.rgb * 4 * lerp(4 * e.a, 1, mBrdf.x);
#else
	return e.rgb * mEnvP.y;
#endif
}
float3 EnvDir(float3 n, float3 v) { float3 r = reflect(-v, n); return mEnv0.xyz * r.x + mEnv1.xyz * r.y + mEnv2.xyz * r.z; }

// Focus light along the curved boundaries between moving cells. Work in
// seabed coordinates so the pattern stays put when the camera moves.
float Caustic(float2 p, float t)
{
	float2 swell = sin(p.yx * 1.65 + float2(t, -t * 0.81));
	p += 0.29 * swell + 0.095 * sin(p.yx * 4.3 + swell - t);
	float2 i = floor(p), f = frac(p);
	float first = 4, second = 4;
	[unroll] for (int y = -1; y <= 1; y++) [unroll] for (int x = -1; x <= 1; x++)
	{
		float2 g = float2(x, y), cell = i + g;
		float2 phase = frac(cell * float2(0.1031, 0.1137));
		phase += dot(phase, phase.yx + 19.19);
		phase = frac(phase * (phase.x + phase.y)) * 6.2831853;
		float2 r = g + 0.5 + 0.34 * sin(phase + float2(t, -t * 0.82)) - f;
		float d = dot(r, r);
		second = min(second, max(first, d));
		first = min(first, d);
	}
	float gap = sqrt(second) - sqrt(first);
	// Fine bright filaments sit inside a softer band. Leave a little
	// less light in the gaps as the waves focus it onto their edges.
	float band = 1 - smoothstep(0, 0.26, gap);
	float core = 1 - smoothstep(0, 0.095, gap);
	float focus = smoothstep(0.04, 0.42, first) * (1 + 0.42 * swell.x * swell.y);
	return (0.48 * band + 0.82 * core) * focus - 0.13;
}

float4 main(float4 v0 : TEXCOORD0_centroid, float4 v1 : TEXCOORD1_centroid, float4 v2 : TEXCOORD2_centroid, float4 v3 : TEXCOORD3_centroid,
			float4 v4 : TEXCOORD4_centroid,
#ifdef IN_TEXCOORD5
			float2 v5 : TEXCOORD5_centroid,
#endif
#if defined(LAYERS) || (defined(POND) && defined(IN_COLOR0))
			float3 vCol : COLOR0,
#endif
#if defined(LAYERS) || (defined(POND) && defined(IN_COLOR1))
			float vLay : COLOR1,
#endif
			float2 vpos : VPOS) : COLOR
{
	float3 P = v0.xyz, V = normalize(-P);
	float2 uv = (vpos + 0.5) * gPix.xy;
	float time = gUp.w, noise = Ign(vpos);

	// Use the undistorted depth for the shoreline. The swell builds up in
	// open water, even when the camera is close to the surface.
	float z0 = Z(uv), thick = max(0, z0 - P.z);
	float depth = max(0, dot(P - EyePos(uv, z0), gUp.xyz));
	float offshore = smoothstep(0.06, 1.65, depth);
	float distant = smoothstep(4, 18, P.z);
	// Lakes, ponds, rivers, canals and cave pools (gCam.w = 1, see WaterPass): no swell, no breakers, a surface that
	// barely quivers and sharper reflections. Never a perfect mirror.
	float calm = gCam.w;
	float3 T = normalize(v2.xyz), B = normalize(v3.xyz), N0 = normalize(v1.xyz);
	float2 uvw = UV_WAVE;
	float2 a = (tex2D(sSurf, uvw).xy * 2 - 1) * mSurf.x;
#ifdef ONE_WAVE
	float2 b = 0;
#else
	float2 b = (tex2D(sVtf, UV_OVER).xy * 2 - 1) * mVtf.x;
#endif
	float2 d1 = tex2D(sSurf, uvw.yx * 2.7 + time * float2(0.013, 0.021)).xy * 2 - 1, d2 = tex2D(sSurf, uvw.xy * 5.3 - time * float2(0.027, 0.017)).xy * 2 - 1;
	float2 w = (a + b) * 0.30 + (d1 * 0.13 + d2 * 0.06) * mSurf.x;
	float2 d3 = tex2D(sSurf, uvw.yx * 0.23 + time * float2(0.004, -0.003)).xy * 2 - 1, d4 = tex2D(sSurf, uvw.xy * 0.071 - time * float2(0.0015, 0.002)).xy * 2 - 1;
	float2 ripple = a + b;
	w *= lerp(0.48, 0.85, offshore) * (1 - 0.65 * distant);
	w += (d3 * 0.50 + d4 * 0.36) * mSurf.x * (0.12 + 0.32 * offshore + 0.56 * distant);
	w *= 1 - 0.55 * calm;
#ifndef POND
	// Read here, before the loops: the mipmaps keep the distant ripples from shimmering.
	float4 skyWave = texCUBE(sEnv, EnvDir(normalize(N0 * 2 + T * ripple.x + B * ripple.y), V));
#endif
	// Fit the local seabed slope on a wider ring than the contact ripples.
	// A beach has a continuous bottom. Floating strands have deep gaps
	// between them, while a hull or a pier rises above the plane.
	float2 slope = 0;
	float bed = 0, bank = 0, solid = 0, continuity = 0;
	[loop] for (int j = 0; j < 8; j++)
	{
		float sn, cs; sincos((j + noise) * 0.785398, sn, cs);
		float3 probe = P + (gAxX.xyz * cs + gAxZ.xyz * sn) * 0.24;
		float2 at = EyeUv(probe);
		float h = dot(P - EyePos(at, Z(at)), gUp.xyz);
		// Reject sudden depth jumps and scatter the samples around small objects.
		float weight = 1 - smoothstep(0.10, 0.24, abs(h - depth));
		float dh = (h - depth) * weight;
		continuity += weight;
		slope += float2(cs, sn) * dh;
		bed += dh;
		bank += 1 - smoothstep(0.10, 0.42, h);
		solid += 1 - smoothstep(-0.14, -0.05, h);
	}
	float shoal = smoothstep(0.05, 0.20, length(slope)) * smoothstep(3.5, 6.5, continuity);
	float2 seaward = slope / max(length(slope), 0.045);
	float2 surface = World(P).xz;
	// Phase increases with depth and time, so crests travel uphill. Shorter
	// wavelengths in the shallows slow the front as it reaches the sand.
	float coast = max(0, depth + bed * 0.075);
	float drift = sin(dot(surface, float2(2.4, 1.7)) + 0.39 * time);
	float phase = 17 * coast / (coast + 0.55) + time * 1.95 + 0.48 * drift;
	float wave, crest;
	sincos(phase, wave, crest);
	float swell = shoal * (1 - smoothstep(0.30, 0.75, depth)) * (1 - distant) * (1 - calm);
	float peak = smoothstep(0.48, 1, crest);
	float rise = swell * (0.024 * crest + 0.014 * peak);
	float3 tilt = (gAxX.xyz * seaward.x + gAxZ.xyz * seaward.y) * wave * (0.18 + 0.24 * peak) * swell;

	// Objects piercing the surface: search all around for a scenery point resting on the water plane.
	// In the distance (a docked ship seen from the pier), the collar widens to stay readable, up to four times.
	float near_ = 0; float2 away = 0;
	float rot = noise * 6.2831853, wide = clamp(P.z * 0.25, 1, 4);
	[loop] for (int o = 0; o < 14; o++)
	{
		float sn, cs; sincos(o * 2.39996 + rot, sn, cs);
		float rd = 0.14 * wide * sqrt((o + 0.5) / 14);
		float3 q = P + (T * cs + B * sn) * rd;
		float2 quv = EyeUv(q);
		float hh = saturate(1 - abs(Z(quv) - q.z) / (0.075 * wide)) * saturate(1.15 - rd / (0.15 * wide));
		near_ = max(near_, hh); away += float2(cs, sn) * hh;
	}
	float support = max(smoothstep(4, 7.5, bank), smoothstep(0.5, 2.5, solid));
	near_ *= saturate(2 - P.z * 0.025) * lerp(0.15, 1, support);
	support *= 1 - calm;	// no wash on a calm bank
	float ring = sin(near_ * 12 + time * 3.5) * near_ * (1 - near_) * 4 * (1 - calm);
	w += away / (length(away) + 0.3) * ring * 0.085;
	float flat_ = rsqrt(1 + 4 * dot(w, w)) / (1 + P.z * 0.04);
	float3 bend = (T * w.x + B * w.y) * flat_ + tilt;
	float3 N = normalize(N0 + bend);
	float3 Nr = normalize(N0 + bend * lerp(0.67, 0.45, calm));	// calmer, for readable reflections

	// Project the change in refraction relative to still water. Limit the
	// travel so the bottom ripples without pulling apart submerged studs.
	float3 ray = refract(-V, Nr, 0.75) - refract(-V, N0, 0.75);
	float2 off = (ray.xy + V.xy * ray.z / max(0.2, -V.z)) * float2(0.5, -0.5) / gInv.xy;
	off *= min(0.14, 0.80 * thick / z0) / (1 + 7 * length(off));
	float2 ruv = saturate(uv + off); float z1 = Z(ruv);
	if (z1 < P.z || dot(P - EyePos(ruv, z1), gUp.xyz) < 0) { ruv = uv; z1 = z0; }
	float3 Q = EyePos(ruv, min(z1, 400));
	float len = max(0, length(Q) - length(P));
	float3 floorC = Scene(ruv);
	float sunL = dot(gSunC.rgb, 0.3333);

	float depthV = max(0, dot(P - Q, gUp.xyz) + rise);
	float day = Day();
	float ca = oB.y * day * smoothstep(0.02, 0.19, depthV) * exp(-depthV * 0.52) * (1 - smoothstep(6, 15, P.z));
	[branch] if (ca > 0.001)
	{
		float2 sunXZ = float2(dot(gSun.xyz, gAxX.xyz), dot(gSun.xyz, gAxZ.xyz));
		ca *= Caustic((World(Q).xz - depthV * sunXZ * 0.75) * 4.0, time * 0.82);
		floorC += gSunC.rgb * (ca * floorC + max(0, ca) * float3(0.025, 0.055, 0.06));
	}

#if defined(IN_TEXCOORD5) && defined(R_fs_fog_color2)
	float trans = v5.x * v5.y;
	float3 fog = lerp(mFog.rgb, mFog2.rgb * (1 - v5.y), v5.x) * mRim.w * mExpo.y;
#else		// water without fog
	float trans = 1; float3 fog = 0;
#endif
	float3 deep = mTint.rgb * mExpo.y;
	float dl = dot(deep, 0.3333);
	// Estimate local light over a disk. A fixed sampling radius draws a
	// bright ring around every stud. Keep foreground silhouettes and
	// isolated highlights out of the estimate, especially in dark caves.
	float3 ambC = floorC;
	[branch] if (day < 1) // Full sun overrides the ambient estimate.
	{
		float weightSum = 1;
		float jitter = Ign(vpos.yx + 17);
		[unroll] for (int g = 0; g < 6; g++)
		{
			float sg, cg; sincos(g * 2.39996 + rot, sg, cg);
			float radius = sqrt((g + jitter) / 6);
			float2 at = saturate(uv + float2(cg * gPix.w / gPix.z, sg) * (0.112 * radius));
			float3 sampleC = min(Scene(at), 1);
			float3 delta = sampleC - floorC;
			float below = dot(P - EyePos(at, Z(at)), gUp.xyz);
			float weight = smoothstep(0, 0.035, below) / (1 + 80 * dot(delta, delta));
			ambC += sampleC * weight;
			weightSum += weight;
		}
		ambC /= weightSum;
	}
	float amb = dot(ambC, 0.3333);
	float lit = saturate(max(day * 1.6, amb * 2.4));
	deep = lerp(dl * ambC / max(amb, 0.001), deep, 0.45 + 0.55 * day);
	deep = lerp(deep, dl * float3(0.35, 1.30, 1.35), 0.45 * day) * (1.15 + 0.75 * sunL) * lit;
	deep = max(deep, float3(0.07, 0.33, 0.37) * day);		// turquoise, without betraying the level's hue
	// The game already tints submerged scenery. Keep more of it in clear
	// daylight, with stronger red absorption as the light path grows.
	float path = lerp(max(0, len + rise / max(0.15, dot(V, gUp.xyz))), depthV * 2.2, 0.6);
	float3 absorb = exp(-path * lerp(float3(1.15, 0.36, 0.30), float3(0.45, 0.135, 0.105), day));
	deep *= min(1, water_clarity / max(dot(deep, 0.3333), 0.001));		// never milky, whatever the level's hue
	float3 body = lerp(deep, floorC, absorb * (1 - mTint.a * 0.12 * saturate(path)));
#ifdef POND
	// Silt and floating leaves of the level, as opaque as in the game. They hide the bottom and dull the reflection.
	float4 skin = tex2D(sLay0, UV_BASE) * mLay0;
	float leaf = 0;
	#ifdef R_layer1_sampler
		float4 over = tex2D(sLay1, UV_OVER);
		leaf = over.a * mLay1.a;
		#ifdef IN_COLOR1
			leaf *= vLay;
		#endif
		leaf = saturate(leaf);
		skin = float4(lerp(skin.rgb, over.rgb, leaf), lerp(skin.a, 1, leaf));
	#endif
	#ifdef IN_COLOR0
		skin.rgb *= vCol;
	#endif
	body = lerp(body, skin.rgb * mExpo.y, saturate(skin.a * v0.w));
#endif
	// Light scattered in the waves facing the sun
	float3 L = -normalize(gSun.xyz);
	body += deep * gSunC.rgb * pow(saturate(dot(V, -L) * 0.5 + 0.5), 3) * saturate(dot(N - N0, V) * 2 + 0.2) * water_scatter;

	// Reflection: scenery visible on screen, otherwise the level's sky
	float3 R = reflect(-V, Nr);
	if (dot(R, N0) < 0.02) R = normalize(R + N0 * (0.02 - dot(R, N0)));
	float3 sp = mSpec.rgb * mSpecP.y * mExpo.y;
#ifdef R_specular_sampler
	sp *= tex2D(sSpec, v4.xy).rgb;
#endif
	float3 env = Sky(texCUBElod(sEnv, float4(mEnv0.xyz * R.x + mEnv1.xyz * R.y + mEnv2.xyz * R.z, 0))) * sp;
	env = max(env, lerp(float3(0.66, 0.78, 0.84), float3(0.30, 0.54, 0.74), saturate(dot(R, gUp.xyz) * 1.6)) * day * 0.72);
	env *= 0.72 / (1 + 0.60 * dot(env, 0.3333));
	// At night, the fallback sky must not be brighter than the scenery, otherwise reflections make patches there.
	env *= lerp(min(1, (amb * 1.3 + 0.015) / max(dot(env, 0.3333), 0.001)), 1, day);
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
	// Nothing hit: the sky is read at the ray's vanishing point, which varies smoothly from one pixel to the next.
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
	// Both the cube and the distant screen sample predate the cloud pass.
	if (!hit) refl = CloudReflection(refl, R);

	float f1 = 1 - saturate(dot(Nr, V));
	float F = max(0.035 + 0.965 * pow(f1, 4.5), lerp(pow(f1, max(mFres.z, 1)), 1, mFres.x) * 0.22);
#ifdef POND
	F *= 1 - 0.75 * leaf;
#endif
	float3 c = lerp(body, refl, min(F * 0.95 * oB.x, 0.80));

#ifndef POND
	// From a height the reflection above fades out and the sea turns into a flat color. The game never lets go of the sky there:
	// its ripples show by what they reflect of it. Give them back with the distance, and darken the water as much.
	float facing = 1, open_ = smoothstep(8, 22, P.z);
	#ifdef R_fs_fresnel_params
		facing = lerp(pow(1 - saturate(dot(N0, V)), max(mFres.z, 1)), 1, mFres.x);
	#endif
	c = c * (1 - 0.35 * open_) + Sky(skyWave) * sp * facing * open_;
#endif

	// Sun glitter
	float3 H = normalize(L + V); float nh = saturate(dot(N, H));
	float spec = pow(nh, 420) * water_glitter + pow(nh, 60) * water_glitter_wide;
	c += gSunC.rgb * spec * saturate(dot(N0, L) * 4) * (0.15 + F);

	// A thin contact line on steep sides, a moving wash on sloping sand.
	// Only evaluate the foam cells where something meets the surface.
	float breaker = swell * (1 - smoothstep(0.09, 0.29, depth)) * peak * smoothstep(3, 6, bank);
	float foam = 0;
	[branch] if (oB.z > 0 && (near_ > 0.08 || depth < 0.08 || breaker > 0.01))
	{
		float2 wp = surface + w * 0.018 + seaward * wave * swell * 0.035;
		float wash = (1 - smoothstep(0, 0.05, depth + rise)) * support;
		float contact = smoothstep(0.10, 0.85, near_);
		float cover = max(contact * smoothstep(0, 0.06, depth), wash * 0.72);
		cover = max(cover, breaker * (0.80 + 0.14 * drift));
		float coarse = Cells(wp * 9, time * 0.65);
		float fine = Cells(wp * 31 + 7, time * 1.1);
		float lace = lerp(coarse * 0.55 + fine * 0.60, coarse * 1.15, distant);
		float bubbles = smoothstep(0.80, 1.04, lace + 0.40 * cover);
		foam = saturate(oB.z * cover * (0.12 + 0.66 * bubbles + 0.10 * contact + 0.18 * breaker));
		float3 white = float3(0.90, 0.97, 1) * (0.35 + 0.65 * sunL) * lerp(0.22, 1, max(day, lit * 0.6));
		c = lerp(c, max(c, white * max(mExpo.y, day * 1.45)), foam * saturate(v0.w + near_ * 2));
	}

#ifdef LAYERS
	float4 l1 = tex2D(sLay1, UV_OVER), l0 = tex2D(sLay0, UV_BASE) * mLay0; float la = saturate(l1.a * mLay1.a * vLay);
	c = lerp(c, lerp(l0.rgb, l1.rgb, la) * vCol * mExpo.y, saturate(lerp(l0.a, la, la)) * 0.10);
#endif
	c = c * trans + fog;
	// A trough exposes a strip of damp sand before the next crest rolls in.
	float edge = smoothstep(-0.006, 0.006, depth + rise);
	c = lerp(Scene(uv), c, edge * max(saturate(len * 60) * v0.w, foam * saturate(near_ * 3) * 0.9));
#if defined(LAYERS) || defined(POND)	// drawn with alpha blending
	return float4(max(c, 0), 1);
#else
	return float4(max(c, 0), 0);
#endif
}
