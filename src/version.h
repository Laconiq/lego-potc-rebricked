// Nom et version du mod. VERSION se change ici, a la main, a chaque sortie ; BUILD (nombre de commits) vient de build.bat.
#pragma once
#define VERSION "0.9.0"
#ifndef BUILD
#define BUILD 0  // compile sans git
#endif
#define TEXT_OF(x) #x
#define TEXT_OF2(x) TEXT_OF(x)
static const char kVersion[] = "Rebricked " VERSION
#ifndef RELEASE
    " (build " TEXT_OF2(BUILD) ")"
#endif
    ;
