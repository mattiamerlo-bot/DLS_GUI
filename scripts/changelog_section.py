"""Print the release notes of a version: its section of CHANGELOG.md plus the download table.
Used by .github/workflows/release.yml:  python scripts/changelog_section.py 1.2.0 > notes.md"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from version import GITHUB_REPO  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def Section(version):
    with open(os.path.join(ROOT, 'CHANGELOG.md'), encoding='utf-8') as f:
        text = f.read()
    match = re.search(r'^## \[?v?' + re.escape(version) + r'\]?.*?$(.*?)(?=^## |\Z)', text, re.M | re.S)
    return match.group(1).strip() if match else ''


def Downloads(version):
    base = 'https://github.com/%s/releases/download/v%s/' % (GITHUB_REPO, version)
    rows = [('Windows 10/11 (installer)', 'DLS_GUI-windows-x64-setup.exe'),
            ('Windows (portable zip)', 'DLS_GUI-windows-x64-portable.zip'),
            ('Debian / Ubuntu (.deb)', 'DLS_GUI-linux-amd64.deb'),
            ('Linux (portable tar.gz)', 'DLS_GUI-linux-x86_64-portable.tar.gz'),
            ('macOS Apple Silicon (M1/M2/...)', 'DLS_GUI-macos-arm64.dmg'),
            ('macOS Intel', 'DLS_GUI-macos-x86_64.dmg')]
    lines = ['### Download', '', '| System | File |', '|---|---|']
    lines += ['| %s | [%s](%s%s) |' % (system, name, base, name) for system, name in rows]
    return '\n'.join(lines)


if __name__ == '__main__':
    version = sys.argv[1]
    section = Section(version)
    print(section if section else 'DLS GUI ' + version)
    print()
    print(Downloads(version))
