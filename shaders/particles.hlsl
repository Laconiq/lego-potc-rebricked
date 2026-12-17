sampler2D atlas : register(s0);
sampler2D depth : register(s13);
float4 camera : register(c216); // pixel size, near plane, 1 - near / far
float4 particle : register(c217); // sheet, sun available
#include "particle_light.hlsl"

float4 main(centroid float2 uv : TEXCOORD0, float particleZ : TEXCOORD1,
            float4 tint : COLOR0, float2 pixel : VPOS) : COLOR
{
    float4 color = 2.0 * tex2D(atlas, uv) * tint;
    float sheet = particle.x;
    float2 screen = (pixel + 0.5) * camera.xy;
    float z = tex2D(depth, screen).r;
    float sceneZ = camera.z / (1.0 - z * camera.w);
    // Smoke cells of the shared sheets (tools/particles.py). The icons
    // and debris share the same drawing. Fire keeps a shorter fade.
    bool smoke = sheet == 1 ? ((uv.x < 0.25 && uv.y < 0.5) || (uv.x >= 0.5 && uv.y >= 0.75))
                            : (uv.y >= 0.5 && uv.y < 0.625);
    bool fire = sheet == 2 && uv.y < 0.5;
    if (smoke || fire)
        color.a *= smoothstep(0.0, smoke ? 0.16 : 0.055, sceneZ - particleZ);
    [branch] if (smoke && particle.y > 0 && color.a > 0)
        color.rgb *= smokeLight(screen, particleZ);
    return color;
}
