// La position du jeu est deja projetee par les quatre lignes de c0..c3.
row_major float4x4 projection : register(c0);
struct Particle {
    float4 position : POSITION;
    float2 uv : TEXCOORD0;
    float distance : TEXCOORD1;
    float4 tint : COLOR0;
};
Particle main(float4 p : POSITION, float2 uv : TEXCOORD0, float4 tint : COLOR0)
{
    Particle o;
    o.position = mul(p, projection);
    o.distance = o.position.w;
    o.uv = uv;
    o.tint = tint;
    return o;
}
