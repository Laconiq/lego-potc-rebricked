// Preuve de concept : teinte le decor en rouge.
FragmentOutput fragmentProgram(PackedInterpolants packedInput)
{
	FragmentOutput o = original_fragmentProgram(packedInput);
	o.color[0].rgb *= float3(1.0, 0.25, 0.25);
	return o;
}
