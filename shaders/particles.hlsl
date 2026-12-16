sampler2D atlas : register(s0);
sampler2D depth : register(s13);
float4 camera : register(c216); // taille du pixel, plan proche, 1 - proche / loin
float4 particle : register(c217); // planche, soleil disponible
sampler2D shadows : register(s12);
row_major float4x4 lightMatrix : register(c204);
float4 minRadius : register(c208);
float4 maxRadius : register(c209);
float4 uvScale : register(c210);
float4 zScale : register(c211);
float4 zOffset : register(c212);
float4 projection : register(c213);
float4 shadowParams : register(c214); // force, debut et pente du fondu, taille du texel
float4 sunlight : register(c215);    // couleur directe, decalage de la camera

float3 smokeLight(float2 screen, float distance)
{
    // Projeter la volute elle-meme dans les cascades de sun.hlsl.
    float2 xy = ((screen - 0.5) * float2(2, -2) * projection.xy + projection.zw) * distance;
    float3 p = mul(float4(xy + float2(sunlight.w, 0), distance, 1), lightMatrix).xyz;
    float r = max(p.x*p.x, p.y*p.y);
    float4 m = (r.xxxx >= minRadius) * (r.xxxx < maxRadius);
    float scale = dot(m, uvScale);
    float tile = dot(m, float4(0, 0.25, 0.5, 0.75));
    float2 uv = p.xy * scale * float2(0.5, -0.125) + float2(0.5, tile + 0.125);
    float z = p.z * dot(m, zScale) + dot(m, zOffset);
    // Echantillonner une petite epaisseur de fumee pour adoucir les ombres.
    float width = max(0.00001, length(float3(lightMatrix[0].z, lightMatrix[1].z, lightMatrix[2].z)) * dot(m, zScale) * 0.06);
    float radius = max(shadowParams.w, scale * 0.014);
    float shade = 0;
    // Disque de Vogel fixe pour ne pas faire scintiller les volutes.
    const int samples = 12;
    [unroll] for (int i = 0; i < samples; ++i) {
        float2 dir;
        sincos(2.39996 * i, dir.y, dir.x);
        float2 delta = dir * (radius * sqrt((i + 0.5) / samples)) * float2(1, 0.25);
        float2 tap = clamp(uv + delta, float2(0, tile) + shadowParams.w, float2(1, tile + 0.25) - shadowParams.w);
        float blocker = tex2Dlod(shadows, float4(tap, 0, 0)).r;
        shade += smoothstep(-width, width, z - blocker) / samples;
    }
    float fade = 1 - saturate((distance - shadowParams.y) * shadowParams.z);
    float sun = 1 - shade * saturate(shadowParams.x) * fade * dot(m, 1);
    float3 sky = float3(0.72, 0.76, 0.81);
    return sky + sun * saturate(sunlight.rgb) * float3(0.52, 0.44, 0.35);
}

float4 main(centroid float2 uv : TEXCOORD0, float particleZ : TEXCOORD1,
            float4 tint : COLOR0, float2 pixel : VPOS) : COLOR
{
    float4 color = 2.0 * tex2D(atlas, uv) * tint;
    float sheet = particle.x;
    float2 screen = (pixel + 0.5) * camera.xy;
    float z = tex2D(depth, screen).r;
    float sceneZ = camera.z / (1.0 - z * camera.w);
    // Cases de fumee des planches communes (tools/particles.py). Les icones
    // et debris partagent le meme dessin. Le feu garde un fondu plus court.
    bool smoke = sheet == 1 ? ((uv.x < 0.25 && uv.y < 0.5) || (uv.x >= 0.5 && uv.y >= 0.75))
                            : (uv.y >= 0.5 && uv.y < 0.625);
    bool fire = sheet == 2 && uv.y < 0.5;
    if (smoke || fire)
        color.a *= smoothstep(0.0, smoke ? 0.16 : 0.055, sceneZ - particleZ);
    [branch] if (smoke && particle.y > 0 && color.a > 0)
        color.rgb *= smokeLight(screen, particleZ);
    return color;
}
