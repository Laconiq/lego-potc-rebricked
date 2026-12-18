// The game's bloom extraction: outputs black in the remaster. The mod's bloom starts from the final HDR image (BloomPass, src/fx.h),
// after the flames and particles that the game's bloom ignored; this pass only serves to know that the game wants one.
float4 main(float2 a : TEXCOORD0) : COLOR { return float4(0, 0, 0, 1); }
