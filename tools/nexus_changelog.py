"""Release notes (Markdown, standard input) -> Nexus Mods changelog (plain text, one entry per line).

    gh release view v0.9.1 --json body -q .body | python -B tools/nexus_changelog.py
"""
import re
import sys


def convert(notes):
    lines, section = [], ''
    for block in re.split(r'\n(?=- |#|\n)', notes.replace('\r\n', '\n')):
        text = ' '.join(block.split())
        if not text or text.startswith('!['):  # before / after captures: the page has its own gallery
            continue
        if text.startswith('#'):
            section = text.lstrip('# ')
            continue
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text.removeprefix('- ')).replace('**', '').replace('`', '')
        lines.append(f'{section} - {text}' if section else text)
    return '\n'.join(lines)


if __name__ == '__main__':
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8', newline='\n')
    out = convert(sys.stdin.read())
    if not out:
        sys.exit('nexus_changelog: the release has no notes')
    print(out)
