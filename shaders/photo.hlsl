// Photo mode: depth of field focused on the center of the image, a color filter, brightness and vignette, on the finished
// image (after grading and anti-aliasing), before the downsample to the screen.
#include "common.hlsl"
sampler2D sImg : register(s0);
sampler2D sDepth : register(s1);
float4 look : register(c220);	// filter, brightness (-1 to 1), depth of field (0 to 1), vignette (0 to 1)
float4 lens : register(c221);	// linear depth, depth available, image aspect

float Z(float2 uv)
{
	float z = tex2Dlod(sDepth, float4(uv, 0, 0)).r;
	return lens.x ? z : gCam.x / (1 - z * gCam.y);
}
float3 C(float2 uv) { return tex2Dlod(sImg, float4(uv, 0, 0)).rgb; }
// Blur radius of a point, from 0 (in focus) to 1, as a lens focused at distance f would give it.
float Coc(float z, float f) { return saturate(abs(z - f) / max(z, 1e-3) * 1.6); }

float3 Focus(float2 uv)
{
	float f = Z(float2(0.5, 0.5));
	f = min(f, min(min(Z(float2(0.47, 0.5)), Z(float2(0.53, 0.5))), min(Z(float2(0.5, 0.46)), Z(float2(0.5, 0.54)))));
	float z = Z(uv), coc = Coc(z, f);
	float reach = look.z * 0.018;	// largest radius, as a fraction of the image width
	float2 unit = float2(reach, reach * lens.z);
	float px = gPix.x * 1.5 / reach;	// soft edge of a disc, in radius units
	float3 sum = C(uv); float w = 1;
	float spin = Ign(uv * gPix.zw) * 6.2832;
	[loop] for (int i = 1; i <= 48; i++)
	{
		float r = sqrt(i / 48.0), a = i * 2.39996 + spin;
		float2 o = float2(cos(a), sin(a)) * r;
		float2 at = uv + o * unit;
		float zt = Z(at), ct = Coc(zt, f);
		// A point behind this one spreads no further than this one's own blur: sharp edges keep the background off them.
		float reachT = zt < z ? ct : min(ct, coc);
		float k = saturate((reachT - r) / px + 1);
		sum += C(at) * k; w += k;
	}
	return sum / w;
}

float4 main(float2 uv : TEXCOORD0) : COLOR
{
	float3 c = look.z > 0 && lens.y ? Focus(uv) : C(uv);
	float y = dot(c, float3(0.299, 0.587, 0.114));
	int filter = (int)(look.x + 0.5);
	if (filter == 1) c = saturate((y - 0.5) * 1.08 + 0.5);	// black and white
	else if (filter == 2) c = saturate(y * float3(1.07, 0.88, 0.66) + float3(0.04, 0.02, 0));	// sepia
	else if (filter == 3) c = saturate(c * float3(1.07, 1.0, 0.86) + float3(0.012, 0.004, 0));	// warm
	else if (filter == 4) c = saturate(c * float3(0.88, 0.99, 1.1));	// cool
	else if (filter == 5) c = saturate((lerp(y, c, 1.35) - 0.45) * 1.08 + 0.45);	// vivid
	else if (filter == 6) c = lerp(0.07, 0.9, lerp(y, c, 0.7)) * float3(1.03, 1.0, 0.94);	// faded
	c = saturate(c * exp2(look.y * 0.8));
	float2 d = (uv - 0.5) * float2(lens.z, 1);
	float v = length(d) / length(float2(lens.z, 1) * 0.5);
	c *= 1 - look.w * 0.75 * smoothstep(0.3, 1.05, v);
	return float4(c, 1);
}
