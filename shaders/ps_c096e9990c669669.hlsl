// Extraction du halo du jeu : rend du noir en remaster. Le halo du mod part de l'image finale en HDR (BloomPass, src/fx.h),
// apres les flammes et les particules que celui du jeu ignorait ; ce passage sert seulement a savoir que le jeu en veut un.
float4 main(float2 a : TEXCOORD0) : COLOR { return float4(0, 0, 0, 1); }
