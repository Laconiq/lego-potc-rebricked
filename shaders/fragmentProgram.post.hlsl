// In HDR nothing is bounded by the format anymore: here we clamp what the original assumed to be between 0 and 1.
FragmentOutput fragmentProgram(PackedInterpolants packedInput)
{
	FragmentOutput o = original_fragmentProgram(packedInput);
	#if (NORMAL_RT != -1)
		const float top = 8.0;
	#else
		const float top = 1.25;	// transparents: the original clipped at 1 before blending, otherwise candle halos burn out
	#endif
	o.color[0] = float4(clamp(o.color[0].rgb, 0.0, top), saturate(o.color[0].a));
	#if (NORMAL_RT != -1)
		o.color[NORMAL_RT] = saturate(o.color[NORMAL_RT]);
	#endif
	#if (ALBEDO_RT != -1)
		o.color[ALBEDO_RT] = saturate(o.color[ALBEDO_RT]);
	#endif
	return o;
}
