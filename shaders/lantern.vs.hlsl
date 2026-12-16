row_major float4x4 view : register(c4);
float4 inv : register(c10);

void main(float4 p : POSITION, float2 uv : TEXCOORD0,
          out float4 clip : POSITION, out float4 light : TEXCOORD0)
{
    float2 corner = (uv - 0.5) * float2(2, -2);
    float3 eye = mul(p, view).xyz;
    // Remove the half extents of the camera-facing flame.
    float3 offset = float3(corner * float2(0.06, 0.095), 0);
    float3 center = eye - offset;
    float3 world = p.xyz - mul((float3x3)view, offset);
    light = float4(center, dot(world, float3(7, 11, 5)));
    clip = float4((center.xy + corner * 1.9 - inv.zw * center.z) / inv.xy, 0, center.z);
}
