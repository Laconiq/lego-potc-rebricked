#include "particle_light.hlsl"
sampler2D depth : register(s13);
sampler2D surface : register(s2);
float4 camera : register(c216);
float4 params : register(c217);

float4 main(float4 info : TEXCOORD0, float4 shape : TEXCOORD1, float2 pixel : VPOS) : COLOR
{
    float2 uv = (pixel + .5) * camera.xy;
    float d = tex2D(depth, uv).r;
    float z = params.x ? d : camera.z / (1 - d * camera.w);
    float water = params.x ? tex2D(surface, uv).g : 0;
    float kind = info.y;
    float alpha = info.z * smoothstep(.01, .12, z - info.x);
    float2 p = shape.xy;
    float r = dot(p,p);
    float soft = saturate(1-r);
    float3 light = smokeLight(shape.zw, info.x);
    if (water > 0) alpha *= smoothstep(0, .08, water - info.x);
    if (kind > 4.5) {
        if (params.w == 0)
            return float4(float3(1.19,.67,.31)*light, alpha * soft * (.48+.28*sin(info.w*2)));
        float age = frac(info.w);
        float heat = 1 - smoothstep(.07, .8, age);
        float3 coal = float3(.52,.38,.28) * light;
        float3 ember = float3(2.4,.85,.16) * (1 + .18 * sin(info.w*24));
        return float4(lerp(coal, ember, heat), alpha * saturate(soft * 1.55));
    }
    if (kind > 3.5) {
        float glow = .12*exp2(-7*r) + .88*exp2(-108*r);
        return float4(float3(1.28,1.42,.34) * (.8 + .2*light), alpha * glow);
    }
    if (kind > 2.5) {
        float3 leaf = lerp(float3(.43,.48,.12), float3(.82,.59,.19), saturate(p.y+.4));
        return float4(leaf*light, alpha * .92 * saturate((1-abs(p.x)-p.y*p.y)*5));
    }
    if (kind > 1.5) {
        float2 wing = float2(abs(p.x)-.45, p.y-.27*sin(25*info.w));
        float wings = saturate(1-dot(wing,wing)*5);
        float body = saturate(1-10*p.x*p.x-3*p.y*p.y);
        return float4(lerp(float3(.12,.078,.03), light, wings), alpha * max(wings*.65,body));
    }
    float sun = saturate((light.r - .72) * 2.8);
    if (kind > .5) return float4(float3(1.03,1,.54)*light, alpha*soft*(.36 + .52*sun));
    return float4(float3(1,.87,.61)*light, alpha*soft*(.29 + .59*sun));
}
