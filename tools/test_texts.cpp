// Prints the language index LangOf() gives each LanguageVal passed as argument (tools/test_texts.py).
#include "../src/texts.h"
#include <cstdio>
#include <cstdlib>
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) printf("%s %d\n", argv[i], LangOf(strtoul(argv[i], nullptr, 10)));
}
