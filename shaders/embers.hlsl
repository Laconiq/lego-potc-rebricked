float4 particle : register(c217);
float4 main(float2 local : TEXCOORD0, float4 tint : COLOR0) : COLOR
{
    float r2 = dot(local, local);
    float core = exp2(-17 * r2);
    float halo = saturate(1 - r2);
    float heat = saturate(tint.r * 2.5) * tint.a * smoothstep(8, 20, particle.z);
    return float4(float3(1.0, 0.43, 0.09) * (1.7 * core + 0.34 * halo * halo), heat);
}
