// Name and version of the mod. VERSION is changed here, by hand, at each release; BUILD (number of commits) comes from build.bat.
#pragma once
#define VERSION "0.10.0"
#ifndef BUILD
#define BUILD 0  // built without git
#endif
#define TEXT_OF(x) #x
#define TEXT_OF2(x) TEXT_OF(x)
static const char kVersion[] = "Rebricked " VERSION
#ifndef RELEASE
    " (build " TEXT_OF2(BUILD) ")"
#endif
    ;
