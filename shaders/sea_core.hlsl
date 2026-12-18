// Open sea (Pearl, Kraken, Maelstrom, Queen Anne): opaque surface drawn before lighting, into three targets.
// Waves at four scales, reflected sky and sun/moon, foam on the crests. Registers: "#define R_..." set by the mod.
#include "common.hlsl"
#include "sea_common.hlsl"
#define MAT(v, r) float4 v : register(r);
MAT(mLay0, R_fs_layer0_diffuse)
MAT(mSpec, R_fs_specular_specular)
MAT(mSpecP, R_fs_specular_params)
MAT(mSurf, R_fs_surface_params)
MAT(mFres, R_fs_fresnel_params)
MAT(mEnvP, R_fs_envmap_params)
MAT(mEnv0, R_fs_envRotation0)
MAT(mEnv1, R_fs_envRotation1)
MAT(mEnv2, R_fs_envRotation2)
MAT(mExpo, R_fs_exposure)
#ifdef R_fs_misc_flags
	MAT(mFlags, R_fs_misc_flags)
#else
	static const float4 mFlags = 0;
#endif
#ifdef R_fs_fog_color2
	MAT(mRim, R_fs_rimLightColour)
	MAT(mFog, R_fs_fog_color)
	MAT(mFog2, R_fs_fog_color2)
#endif
sampler2D sSurf : register(R_surface_sampler);
samplerCUBE sEnv : register(R_envmap_samplerCube);
#ifdef R_vtfNormal_sampler
	sampler2D sSurf2 : register(R_vtfNormal_sampler);
	MAT(mSurf2, R_fs_vtf_kNormal)
#else
	sampler2D sSurf2 : register(R_surface2_sampler);
	MAT(mSurf2, R_fs_surface_params2)
#endif
#ifdef R_layer0_sampler
	sampler2D sLay0 : register(R_layer0_sampler);
#endif
#ifdef R_layer1_sampler
	sampler2D sLay1 : register(R_layer1_sampler);
	MAT(mLay1, R_fs_layer1_diffuse)
#endif

struct Out { float4 c : COLOR0; float4 n : COLOR1; float4 a : COLOR2; };

float2 Wave(float2 uv) { return tex2D(sSurf, uv).xy * 2 - 1; }

Out main(float4 v0 : TEXCOORD0_centroid, float4 v1 : TEXCOORD1_centroid, float4 v2 : TEXCOORD2_centroid, float4 v3 : TEXCOORD3_centroid,
		 float4 v4 : TEXCOORD4_centroid, float3 vCol : COLOR0
#ifdef IN_COLOR1
		 , float vLay : COLOR1
#endif
		 )
{
#ifdef IN_TEXCOORD4_XY	// a single set of coordinates: both layers share it
	v4.zw = v4.xy;
#endif
#if defined(IN_COLOR0_X) && !defined(IN_COLOR1)	// no tint: the only value is the weight of the second layer
	float vLay = vCol.x; vCol = 1;
#define IN_COLOR1
#endif
	float3 P = v0.xyz, V = normalize(-P), N0 = normalize(v1.xyz), T = normalize(v2.xyz), B = normalize(v3.xyz);
	float time = gUp.w, day = Day(), far_ = saturate(P.z * 0.02);

	float2 a = Wave(v4.xy) * mSurf.x, b = (tex2D(sSurf2, v4.zw).xy * 2 - 1) * mSurf2.x;
	float2 fine = Wave(v4.yx * 3.1 + time * float2(0.017, 0.023));
	float2 swell = Wave(v4.yx * 0.21 + time * float2(0.004, -0.003)), swell2 = Wave(v4.xy * 0.063 - time * float2(0.0015, 0.002));
	float2 w = (a + b) * 0.65 + (fine * sea_ripple * (1 - far_) + swell * sea_swell + swell2 * sea_swell_wide) * mSurf.x;
	float3 N = normalize(N0 + T * w.x + B * w.y);
	float3 Nr = normalize(N0 + (T * w.x + B * w.y) * lerp(0.8, 0.45, far_));	// calmer in the distance: no crawling

	float4 base = mLay0;
#ifdef R_layer0_sampler
	base *= tex2D(sLay0, v4.xy);
#endif
#if defined(R_layer1_sampler) && defined(IN_COLOR1)
	float4 l1 = tex2D(sLay1, v4.zw); float la = saturate(l1.a * mLay1.a * vLay);
	base = float4(lerp(base.rgb, l1.rgb, la), lerp(base.a, 1, la));
#endif
	float3 body = base.rgb * vCol;

	float3 R = reflect(-V, Nr); R = normalize(R + N0 * max(0, 0.02 - dot(R, N0)));
	float3 sky = texCUBE(sEnv, mEnv0.xyz * R.x + mEnv1.xyz * R.y + mEnv2.xyz * R.z).rgb * mEnvP.y;
	sky = CloudReflection(sky, R) * mSpec.rgb * mSpecP.y;
	float f1 = 1 - saturate(dot(Nr, V)), F = lerp(pow(f1, max(mFres.z, 1)), 1, mFres.x);
	float3 c = body * (1 - 0.5 * F * oB.x) + sky * F * lerp(1, 1.25, oB.x);

	// Light path of the sun or the moon. Its wide glow stays low: the reflected sky already holds the halo around them.
	float3 L = -normalize(gSun.xyz), H = normalize(L + V); float nh = saturate(dot(N, H));
	c += gSunC.rgb * (pow(nh, 240) * sea_glint + pow(nh, 36) * 0.12) * saturate(dot(N0, L) * 4) * (0.10 + F) * oB.x;
	// Light passing through the crests
	float crest = saturate(dot(w, w) * 1.4 / max(mSurf.x * mSurf.x, 0.01));
	c += body * gSunC.rgb * crest * sea_crest_light;

	// Lace foam on the highest waves
	float2 wp = World(P).xz + w * 0.05;
	float lace = Cells(wp * 2.3, time * 0.5) * 0.8 + Cells(wp * 6.1 + 7, time * 0.8) * 0.45;
	float foam = smoothstep(0.05, 0.35, lace - 0.55) * smoothstep(0.55, 1.0, crest) * saturate(1.3 - P.z * 0.02) * oB.z;
	float3 lit = dot(gSunC.rgb, 0.3333) * 0.35 + dot(sky, 0.3333) * 0.6;
	c = lerp(c, lit, saturate(foam * sea_foam));

	Out o;
#ifdef R_fs_fog_color2
	float trans = v1.w * v2.w;
	float3 fog = lerp(mFog.rgb, mFog2.rgb * (1 - v2.w), v1.w) * mRim.w;
#else
	float trans = 1; float3 fog = 0;
#endif
	c = max(c, 0) * trans;
	o.c = float4((c + fog) * mExpo.y, saturate(base.a * v0.w * 1.01) - (v2.w >= 0.999 ? 0.005 : 0));
	o.n = float4(sign(N.xy) * sqrt(1 - 0.9999 * abs(N.xy)) * 0.5 + 0.5, 0, mSpecP.x * 0.0078125);	// z: sun reflection already done here
	o.a = float4(c, mFlags.x * 0.250980407 + 0.501960814);
	return o;
}
