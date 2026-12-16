// En HDR plus rien n'est borne par le format : on borne ici ce que l'original supposait entre 0 et 1.
FragmentOutput fragmentProgram(PackedInterpolants packedInput)
{
	FragmentOutput o = original_fragmentProgram(packedInput);
	o.color[0] = float4(clamp(o.color[0].rgb, 0.0, 8.0), saturate(o.color[0].a));
	#if (NORMAL_RT != -1)
		o.color[NORMAL_RT] = saturate(o.color[NORMAL_RT]);
	#endif
	#if (ALBEDO_RT != -1)
		o.color[ALBEDO_RT] = saturate(o.color[ALBEDO_RT]);
	#endif
	return o;
}
