// Scatter only along sightlines that open onto the sky around the disk.
#include "disc_common.hlsl"
sampler2D source : register(s2);
float4 main(float2 uv : TEXCOORD0, float2 pixel : VPOS) : COLOR
{
	float4 disk = tex2Dlod(source, float4(0.5, 0.5, 0, 0));
	float2 d = uv - disk.xy;
	float r = length(d * float2(cfg.z,1));
	if (disk.z <= 0 || r >= 0.95) return 0;
	if (cfg.w) {
		// In the unobstructed sky the disk produces a smooth aureole.
		float glow = exp(-6.5*r) * (1 - smoothstep(0.65,0.95,r));
		float sky = smoothstep(0.13,0.50,tex2Dlod(scene,float4(uv,0,0)).g);
		return float4(float3(1,0.69,0.32) * disk.z * cfg.x * glow * sky * 0.26, 0);
	}
	// Use a narrow region outside the disk. Otherwise the bright disk itself
	// contributes to every direction and turns the whole shaft into a halo.
	float gap = 0;
	float radius = min(r, 0.13);
	float2 span = d * (radius / max(r, 0.001));
	float noise = Ign(pixel);
	[loop] for (int i = 0; i < 48; ++i) {
		float t = (i + noise) / 48;
		float2 p = disk.xy + span * t;
		float3 c = tex2Dlod(scene, float4(p,0,0)).rgb;
		gap += Sky(p) * smoothstep(0.032,0.044,radius*t) * saturate(c.g * 4);
	}
	float beam = smoothstep(0.035,0.34,gap/48) * exp(-3.1*r) * (1 - smoothstep(0.66,0.95,r));
	beam *= lerp(1,0.18,Sky(uv)) * smoothstep(-0.1,0.1,d.y);
	float fade = smoothstep(0.35, 2.4, ViewZ(uv));
	float3 tint = lerp(float3(0.40,0.74,1), float3(1,0.80,0.50), Day());
	return float4(tint * (beam * disk.z * fade * cfg.x * lerp(0.43,0.28,Day())), 0);
}
