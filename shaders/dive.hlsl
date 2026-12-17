#include "common.hlsl"
sampler2D scene : register(s0);
sampler2D depth : register(s1);
float4 bubbles[8] : register(c190); // screen center, view depth, projected radius
float4 eye : register(c212);        // world x, immersion, world z, seconds
float4 axisX : register(c213);      // w selects clear, cave or marsh water
float4 axisZ : register(c214);      // w is the player's light shaft setting
float4 trail : register(c215);      // number of bubbles still below the surface

// Intersect two moving wave trains on a tilted projection of the actual receiver.
float Caustics(float2 p, float t)
{
    p = p * 13 + 1.15 * sin(p.yx * 7.3 + float2(t,-t*.73));
    float2 q = p + .75 * cos(p.yx * .81 - t*.57);
    float v = sin(q.x + t*.7) + cos(q.y - t*.9) + .58*sin(dot(q,float2(.72,.49))+t);
    float u = cos(q.x*.74 - t*.41) - sin(q.y*1.14 + t*.58) + .4*cos(q.x+q.y);
    float2 edge = saturate(1 - abs(float2(v,u))*2.35);
    return dot(edge*edge, float2(.56,.44)) * (.72 + .28*sin(p.x*.48+p.y*.63+t));
}

float4 main(float2 uv : TEXCOORD0) : COLOR
{
    float t = eye.w;
    float dip = smoothstep(-.02,.16,eye.y);
    float crossing = smoothstep(-.035,0,eye.y) * (1-smoothstep(0,.09,eye.y));
    float2 wobble = sin(uv.yx*float2(31,19)+float2(13,-9)*eye.y*20+t*4);
    float2 st = saturate(uv + crossing*wobble*float2(.0028,.004));
    float4 base = tex2D(scene,st);
    float z = tex2D(depth,st).r;
    float3 p = EyePos(st,min(z,40));
    float3 dir = normalize(p);
    float height = eye.y-dot(p,gUp.xyz);
    float travel = min(length(p),max(eye.y,0)/max(.001,dot(dir,gUp.xyz)));
    float2 world = eye.xz + float2(dot(p,axisX.xyz),dot(p,axisZ.xyz));
    bool cave = axisX.w == 1, marsh = axisX.w == 2;
    float3 scatter = cave ? float3(.035,.186,.244) : marsh ? float3(.132,.221,.147) : float3(.042,.35,.438);
    float haze = cave ? .29 : marsh ? .55 : .164;
    // Preserve nearby faces and the color of bright collectibles in low light.
    float nearField = 1 - smoothstep(2.4,5.5,travel);
    float bright = smoothstep(.16,.58,max(base.r,max(base.g,base.b)));
    float3 lit = base.rgb;
    if (cave) lit *= 1 + nearField*(1-bright)*.88;
    float path = (travel+.58*max(height,0)) * (1-nearField*(.24+.52*bright));
    float3 tr = exp2(-haze*path*float3(2.3,1.05,.81));
    float3 color = lerp(scatter,lit,tr);
    float light = cave ? .42 : marsh ? .29 : 1;
    float ca = Caustics(world + float2(.29,.13)*height,t);
    ca *= oB.y*light*smoothstep(.03,.25,height)*saturate((5.5-z)*.45)*exp2(-.52*abs(height));
    color += ca*(color*.65+float3(.045,.127,.121));

    // Integrate light bands along the refracted view ray. The seabed stops the beam.
    float2 lateral = float2(dot(dir,axisX.xyz),dot(dir,axisZ.xyz));
    float up = dot(dir,gUp.xyz);
    float beams = 0;
    [unroll] for (int i=0;i<5;++i) {
        float s = min(travel,4)*(.1+.2*i);
        float below = eye.y-up*s;
        float2 q = eye.xz + lateral*s + float2(.42,.12)*below;
        float f = dot(q,float2(8.7,2.1)) + .8*sin(q.y*4.7+t*.61)+t*.29;
        float band = saturate(.47+.32*sin(f)+.2*cos(f*1.6-t*.86));
        beams += band*band*exp2(-1.6*max(0,below));
    }
    // Narrower shafts appear where the swell focuses the light.
    float2 focus = eye.xz + lateral*min(1.65,travel) + float2(.42,.12)*(eye.y-up*min(1.65,travel));
    float wave = dot(focus,float2(9.2,2.1)) + .62*sin(focus.y*4.8 + t*.61) + t*.32;
    float shaft = saturate(.48+.42*sin(wave)+.21*cos(wave*2.7-t*.85));
    shaft = shaft*shaft*exp2(-2*max(0,eye.y-up*1.65));
    color += light*axisZ.w*(beams*.16+shaft*.74)*saturate(travel*.63)*float3(.145,.25,.23);
    [loop] for (int b=0;b<trail.x;++b) {
        float4 bubble = bubbles[b];
        if (bubble.z > z) continue;
        float2 delta = (uv-bubble.xy)*float2(gPix.y/gPix.x,1)/bubble.w;
        float r = length(delta);
        float rim = saturate(1-abs(r-.78)*5);
        float shine = saturate(1-length(delta+float2(.29,.47))*3);
        color += float3(.63,.91,.98)*(.30*rim+.64*shine);
    }
    return float4(lerp(base.rgb,color,dip),base.a);
}
