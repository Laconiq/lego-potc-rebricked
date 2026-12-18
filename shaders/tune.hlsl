// Tunable parameters of our shaders: TUNE(name, default, minimum, maximum, step), one per line.
// A shader includes this file and uses the name as a constant. In a development build, remaster/tune.ini replaces a
// default while the game runs (tools/dev.sh tune <name> <value>, docs/sdk.md). The release build reads no tuning
// file: the defaults below are compiled in. The C++ reads the same lines as Tuned::<name> (src/d3d9.cpp).
#ifndef TUNE_READ
#define TUNE_READ
#ifndef TUNE
#define TUNE(name, value, lo, hi, step) static const float name = value;
#endif
TUNE(bloom_threshold, 2.0, 0.5, 6.0, 0.1)	// in linear light: only what exceeds white glows
TUNE(bloom_ceiling, 2.0, 0.5, 8.0, 0.1)	// maximum energy of a pixel in the bloom
TUNE(bloom_falloff, 0.73, 0.4, 1.0, 0.01)	// applied at each step: the widest halo gets only 0.73^5 of its original weight
TUNE(bloom_strength, 0.8, 0.0, 2.0, 0.05)	// weight of the bloom added to the image
TUNE(depth_copy_ceiling, 1.1, 1.0, 4.0, 0.05)	// brightest value kept in the copy the depth blur starts from
TUNE(water_glitter, 9.0, 0.0, 30.0, 0.5)	// rivers, harbors and shores: sharp glitter of the sun
TUNE(water_glitter_wide, 0.35, 0.0, 2.0, 0.05)	// and its wide glow
TUNE(water_scatter, 0.6, 0.0, 2.0, 0.05)	// light scattered in the waves facing the sun
TUNE(water_clarity, 0.27, 0.05, 1.0, 0.01)	// brightest the depths may get: above, the water turns milky
TUNE(sea_ripple, 0.35, 0.0, 1.5, 0.05)	// open sea: weight of the fine ripples
TUNE(sea_swell, 0.70, 0.0, 2.0, 0.05)	// of the swell
TUNE(sea_swell_wide, 0.45, 0.0, 2.0, 0.05)	// and of the widest swell
TUNE(sea_glint, 1.5, 0.0, 6.0, 0.1)	// sharp reflection of the sun or the moon
TUNE(sea_crest_light, 0.35, 0.0, 1.5, 0.05)	// light passing through the crests
TUNE(sea_foam, 0.45, 0.0, 1.0, 0.05)	// how much the lace foam covers the highest waves
TUNE(wind_strength, 0.0028, 0.0, 0.01, 0.0002)	// sway of the foliage per step of the wind setting (read by the C++)
#endif
