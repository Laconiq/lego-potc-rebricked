// Les deux images de commandes portent toujours le suffixe "english".
// LanguageVal est le DWORD choisi par installScript.vdf pour le jeu PC 32 bits.
#pragma once
#include <windows.h>
#include <cstdio>
#include <string>
#pragma comment(lib, "advapi32.lib")

namespace Guides {
static DWORD GameLanguage() {
    DWORD id = 0, size = sizeof id;
    LSTATUS result = RegGetValueA(HKEY_LOCAL_MACHINE,
        "SOFTWARE\\Disney Interactive Studios\\LEGOPirates", "LanguageVal",
        RRF_RT_REG_DWORD | RRF_SUBKEY_WOW6432KEY, nullptr, &id, &size);
    return result == ERROR_SUCCESS ? id : 0;
}
static std::string Lookup(const std::string &dir, DWORD language) {
    FILE *f = fopen((dir + "guides.txt").c_str(), "r");
    if (!f) return {};
    std::string code;
    char line[64], tag[16];
    unsigned id;
    while (fgets(line, sizeof line, f)) {
        if (sscanf(line, "%u %15[a-z-]", &id, tag) == 2 && id == language) {
            code = tag;
            break;
        }
    }
    fclose(f);
    return code;
}
static std::string File(const std::string &dir, const std::string &code, const char *base) {
    if (code.empty()) return {};
    bool ps = !strcmp(base, "commandes-controller_ps3_english.png");
    if (!ps && strcmp(base, "commandes-controller_360_english.png")) return {};
    const std::string file = (ps ? "guide-dual-" : "guide-xbox-") + code + ".png";
    return GetFileAttributesA((dir + file).c_str()) == INVALID_FILE_ATTRIBUTES ? std::string() : file;
}
}
