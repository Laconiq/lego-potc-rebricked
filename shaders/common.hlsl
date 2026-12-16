float4 gPix  : register(c216);	// 1/w, 1/h, w, h
float4 gInv  : register(c217);	// inverse projection xy, offset zw
float4 gUp   : register(c218);	// up direction, camera space; w = frame
float4 gCam  : register(c219);	// zNear, (zFar-zNear)/zFar, x offset

// Menu settings
float4 oA : register(c208);	// shadow softness, occlusion, gloss, texels of a cascade
float4 oB : register(c209);	// reflections, caustics, foam
float4 oC : register(c210);	// saturation, contrast, brightness, sharpness
float4 oD : register(c211);	// anti-aliasing, translucency

float Ign(float2 p) { return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715)))); }
float LinZ(sampler2D t, float2 uv) { return gCam.x / (1.0 - tex2Dlod(t, float4(uv, 0, 0)).r * gCam.y); }
float3 EyePos(float2 uv, float z) { return float3(((uv - 0.5) * float2(2, -2) * gInv.xy + gInv.zw) * z + float2(gCam.z, 0), z); }
float2 EyeUv(float3 p) { return ((p.xy - float2(gCam.z, 0)) / p.z - gInv.zw) / gInv.xy * float2(0.5, -0.5) + 0.5; }
