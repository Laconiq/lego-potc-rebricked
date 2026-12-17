float4 pixel : register(c0);
float4 params : register(c1);

void main(float4 center : POSITION, float4 data : TEXCOORD0, out float4 clip : POSITION,
          out float4 info : TEXCOORD0, out float4 shape : TEXCOORD1)
{
    float kind = center.w, phase = data.w;
    float size = kind == 4 ? .061 : kind == 3 ? .038 : kind == 2 ? .018 : kind == 5 ? .016 : .011;
    float radius = clamp(size / center.z, pixel.y * 3.8, size * .85);
    // Keep distant flakes readable at the same angular size with supersampling.
    bool ember = kind == 5 && params.w > 0;
    if (ember) {
        float variant = floor(phase * .5);
        radius = clamp(.038 / center.z, .009, .021) * (.75 + .12 * variant);
        phase = phase * 7;
    }
    float2 offset = data.xy;
    if (kind == 3 || kind == 5) {
        offset.y *= ember ? .47 + .33 * abs(sin(phase * 2)) : .25 + .35 * abs(sin(phase * 5));
        float2 rot;
        sincos(phase * 3, rot.x, rot.y);
        offset = float2(dot(offset, rot), dot(offset, float2(-rot.y, rot.x)));
    }
    clip = float4(center.xy + offset * radius * float2(params.y, 1) - pixel.xy * float2(1,-1), 0, 1);
    info = float4(center.z, kind, data.z * smoothstep(.5, 1.4, center.z), data.w);
    shape = float4(data.xy, center.xy * float2(.5, -.5) + .5);
}
