"""Description of the Nexus Mods page: the "Description" section of release/nexus.md, as BBCode, on standard output.

    python -B tools/nexus_description.py           # BBCode
    python -B tools/nexus_description.py --json    # the same as a JSON string, to paste into a script
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'release/nexus.md'
RAW = 'https://raw.githubusercontent.com/Laconiq/lego-potc-rebricked'


def online(markdown):
    """Images of media/ at the commit that last changed them: the page keeps showing those until the next release."""
    for path in re.findall(r'\]\(\.\./(media/[^)\s]+)\)', markdown):
        if not (ROOT / path).is_file():
            sys.exit(f'nexus_description: {path} is shown on the page but missing from the repository')
    git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    sha = git('log', '-1', '--format=%H', '--', 'media')
    if git('status', '--porcelain', '--', 'media') or not git('branch', '-r', '--contains', sha):
        sys.exit('nexus_description: commit and push media/ first, the page reads its images from GitHub')
    return markdown.replace('](../media/', f']({RAW}/{sha}/media/')


def inline(text):
    text = re.sub(r'!\[[^\]]*\]\((https?://[^)]+)\)', r'[img]\1[/img]', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'[b]\1[/b]', text)
    text = re.sub(r'\*([^*]+)\*', r'[i]\1[/i]', text)
    text = re.sub(r'`([^`]+)`', r'[b]\1[/b]', text)
    text = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)', r'[url=\2]\1[/url]', text)
    return re.sub(r'(?<![=\]])\bhttps?://(\S+)', r'[url=https://\1]\1[/url]', text)


def convert(markdown):
    out = []
    for block in re.split(r'\n\s*\n', re.sub(r'^(### .*)\n', r'\1\n\n', markdown, flags=re.M)):
        block = block.strip()
        if block.startswith('### '):
            out.append(f'\n[size=4][b]{block[4:]}[/b][/size]')
        elif block.startswith('- '):
            items = (' '.join(i.split()) for i in re.split(r'\n- ', block[2:]))
            out.append('[list]\n' + '\n'.join(f'[*]{inline(i)}' for i in items) + '\n[/list]')
        elif block:
            out.append(inline(' '.join(block.split())))
    return '\n'.join(out)


if __name__ == '__main__':
    m = re.search(r'^## Description\n(.*?)(?=^## |\Z)', PAGE.read_text(encoding='utf-8'), re.M | re.S)
    if not m:
        sys.exit('nexus_description: no "## Description" section in release/nexus.md')
    sys.stdout.reconfigure(encoding='utf-8', newline='\n')
    text = convert(online(m.group(1)))
    print(json.dumps(text) if '--json' in sys.argv else text)
