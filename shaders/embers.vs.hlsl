// Une braise plus fine suit chaque eclat chaud des grosses gerbes.
// Les quatre coins du fragment ont des UV distincts de ceux des torches.
row_major float4x4 projection : register(c0);
struct Ember {
    float4 position : POSITION;
    float2 local : TEXCOORD0;
    float4 tint : COLOR0;
};
Ember main(float4 p : POSITION, float2 uv : TEXCOORD0, float4 tint : COLOR0)
{
    Ember o;
    float2 corner = (uv - float2(0.0078125, 0.7868652)) / float2(0.0966797, 0.1975098);
    float2 side = step(0.5, corner);
    bool fragment = all(abs(corner - side) < 0.002);
    // Variation continue dans l'espace du jeu, sans bruit lie a l'image
    // ni a l'ordre des particules. La braise se detache en refroidissant.
    float angle = dot(p.xyz, float3(4.3, 0.7, -3.1));
    float2 drift;
    sincos(angle, drift.y, drift.x);
    drift.y += 0.7;
    p.xy += drift * (0.035 + 0.07 * (1 - tint.a));
    o.position = fragment ? mul(p, projection) : float4(0, 0, -1, 1);
    o.local = 2 * side - 1;
    o.tint = tint;
    return o;
}
