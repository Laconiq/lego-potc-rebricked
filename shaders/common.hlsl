float4 gPix  : register(c216);	// 1/l, 1/h, l, h
float4 gInv  : register(c217);	// projection inverse xy, decalage zw
float4 gUp   : register(c218);	// direction du haut, espace camera ; w = image
float4 gCam  : register(c219);	// zNear, (zFar-zNear)/zFar, decalage x

// Reglages du menu
float4 oA : register(c208);	// douceur des ombres, occlusion, vernis, texels d'une cascade
float4 oB : register(c209);	// reflets, caustiques, ecume
float4 oC : register(c210);	// saturation, contraste, luminosite, nettete
float4 oD : register(c211);	// anticrenelage

float Ign(float2 p) { return frac(52.9829189 * frac(dot(p, float2(0.06711056, 0.00583715)))); }
float LinZ(sampler2D t, float2 uv) { return gCam.x / (1.0 - tex2Dlod(t, float4(uv, 0, 0)).r * gCam.y); }
float3 EyePos(float2 uv, float z) { return float3(((uv - 0.5) * float2(2, -2) * gInv.xy + gInv.zw) * z + float2(gCam.z, 0), z); }
float2 EyeUv(float3 p) { return ((p.xy - float2(gCam.z, 0)) / p.z - gInv.zw) / gInv.xy * float2(0.5, -0.5) + 0.5; }
