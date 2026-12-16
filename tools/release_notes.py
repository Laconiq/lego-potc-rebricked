"""Notes of the version to publish, taken from CHANGELOG.md: the first '## x.y.z (YYYY-MM-DD)' section.

    python -B tools/release_notes.py <output file>

Writes the section to the file and prints the version. Fails if no section is numbered ("Unreleased" has not been
renamed yet) or if its number differs from VERSION in src/version.h: an invented number is never published.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    m = re.search(r'^## (\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})\)[ \t]*\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not m:
        sys.exit("release_notes: no '## x.y.z (YYYY-MM-DD)' section in CHANGELOG.md; rename the \"Unreleased\" section before publishing")
    code = re.search(r'#define VERSION "([^"]+)"', (ROOT / 'src/version.h').read_text(encoding='utf-8')).group(1)
    if m.group(1) != code:
        sys.exit(f'release_notes: CHANGELOG.md announces {m.group(1)}, src/version.h says {code}')
    Path(sys.argv[1]).write_text(m.group(3).strip() + '\n', encoding='utf-8')
    print(code)


if __name__ == '__main__':
    main()
