// Tunable parameters of our shaders: TUNE(name, default, minimum, maximum, step), one per line.
// A shader includes this file and uses the name as a constant. In a development build, remaster/tune.ini replaces a
// default while the game runs (tools/dev.sh tune <name> <value>, docs/sdk.md). The release build reads no tuning
// file: the defaults below are compiled in.
#ifndef TUNE
#define TUNE(name, value, lo, hi, step) static const float name = value;
TUNE(bloom_threshold, 2.0, 0.5, 6.0, 0.1)	// in linear light: only what exceeds white glows
TUNE(bloom_ceiling, 2.0, 0.5, 8.0, 0.1)	// maximum energy of a pixel in the bloom
TUNE(bloom_falloff, 0.73, 0.4, 1.0, 0.01)	// applied at each step: the widest halo gets only 0.73^5 of its original weight
TUNE(bloom_strength, 0.8, 0.0, 2.0, 0.05)	// weight of the bloom added to the image
TUNE(depth_copy_ceiling, 1.1, 1.0, 4.0, 0.05)	// brightest value kept in the copy the depth blur starts from
#endif
