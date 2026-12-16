"""Checks the mod's texts (src/texts.h): every language filled in, every glyph already drawn by the game with that
language's font (stuff/text/text.csv, read from GAME.DAT), and the LanguageVal mapping identical to tools/guides.json."""
import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import guard
guard.limit()
sys.stdout.reconfigure(encoding='utf-8')
import dat

ROOT = Path(__file__).resolve().parent.parent
LANGS = ['en', 'fr', 'de', 'es', 'it', 'da', 'ru', 'cs', 'pl', 'sv', 'nb', 'pt-br', 'nl', 'en-us', 'fr-ca', 'es-la']
COLUMN = dict(zip(LANGS, ['ENGLISH', 'FRENCH', 'GERMAN', 'SPANISH', 'ITALIAN', 'DANISH', 'RUSSIAN', 'CZECH', 'POLISH', 'SWEDISH', 'NORWEGIAN',
                          'BRAZILIAN', 'DUTCH', 'AMERICAN', 'FRENCH CANADIAN', 'LA SPANISH']))
EXE = ROOT / 'build/texts-test/test_texts.exe'  # built by tools/test_texts.bat: LangOf() itself


def lang_of(lcids):
    out = subprocess.run([str(EXE), *map(str, lcids)], capture_output=True, text=True, check=True).stdout
    return {int(a): LANGS[int(b)] for a, b in (line.split() for line in out.splitlines())}


def main():
    source = (ROOT / 'src/texts.h').read_text(encoding='utf-8')
    texts = {}
    for name, body in re.findall(r'constexpr Tx (\w+)\{(.*?)\};', source, re.S):
        items = re.findall(r'"((?:[^"\\]|\\.)*)"|(nullptr)', body)
        values = [None if null else text.replace("\\'", "'") for text, null in items]
        texts[name] = values * 16 if len(values) == 1 else values + [None] * (16 - len(values))
    errors = []
    if len(texts) < 60: errors.append(f'only {len(texts)} texts parsed from texts.h')
    menu = (ROOT / 'src/menu.h').read_text(encoding='utf-8')
    for literal in re.findall(r'"([^"]*[A-Za-z][^"]*)"', menu[menu.index('struct OptRow'):]):
        if literal[0].isupper() and literal not in ('Rebricked', 'HD', 'Xbox', 'DualSense') and ' ' in literal:
            errors.append(f'menu.h: text outside texts.h: "{literal}"')

    table = dat.rd('stuff/text/text.csv')[0].decode('utf-8')
    rows = list(csv.reader(io.StringIO(table)))
    head = rows[0]
    drawn = {code: set(''.join(r[head.index(COLUMN[code])] for r in rows[1:] if len(r) == len(head))) for code in LANGS}
    # Russian has its own font (gui/font/font_rus_nxg.ft2), the other languages share one; counters draw every digit.
    latin = set().union(*(drawn[code] for code in LANGS if code != 'ru')) | set('0123456789')
    glyphs = {code: drawn[code] | set('0123456789') if code == 'ru' else latin for code in LANGS}
    for name, values in texts.items():
        for i, code in enumerate(LANGS):
            text = values[i] if values[i] is not None else values[LANGS.index(code.split('-')[0] if code != 'pt-br' else code)]
            if i < 13 and not values[i]:
                errors.append(f'{name}: no {code} text')
                continue
            missing = sorted(set(text) - glyphs[code] - {' '})
            if missing: errors.append(f'{name} [{code}] "{text}": the game never draws {missing}')

    guides = json.loads((ROOT / 'tools/guides.json').read_text(encoding='utf-8'))
    expected = {lcid: code for code, entry in guides.items() for lcid in entry['ids']} | {1041: 'en', 1038: 'en', 1035: 'en', 0: 'en'}
    got = lang_of(expected)  # 1041, 1038, 1035: Japanese, Hungarian, Finnish, offered by the installer without text
    for lcid, code in expected.items():
        if got[lcid] != code: errors.append(f'LanguageVal {lcid}: expected {code}, LangOf gives {got[lcid]}')

    print(f'{len(texts)} texts, {len(LANGS)} variants')
    for e in errors: print('FAIL', e)
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
