samplerCUBE environment : register(s13);
float4 envX : register(c212);
float4 envY : register(c213);
float4 envZ : register(c214);
float4 metal : register(c215);

float3 Probe(float3 direction)
{
    float3 world = -(direction.x * envX.xyz + direction.y * envY.xyz + direction.z * envZ.xyz);
    float4 sample = texCUBElod(environment, float4(world, 0));
    // Decode the game's squared HDR radiance and the fine detail in alpha.
    return min(sample.rgb * sample.rgb * 4 * lerp(1, sample.a * 4, 0.45), 2);
}
