"""Prepare a new version of DLS GUI.

    python scripts/release.py 1.2.0          update version.py and CHANGELOG.md, commit, tag v1.2.0
    python scripts/release.py 1.2.0 --push   ... and push the branch and the tag to GitHub

Pushing the tag starts .github/workflows/release.yml, which builds the installers and publishes the
GitHub release; the installed programs then find the new version with the automatic update.
Before running it write the changes in the "## [Unreleased]" section of CHANGELOG.md.
"""
import datetime
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
REMOTE = os.environ.get('DLS_GUI_REMOTE', 'fork')  # remote of github.com/mattiamerlo-bot/DLS_GUI


def Git(*args, capture=False):
    result = subprocess.run(['git'] + list(args), cwd=ROOT, check=True, text=True,
                            capture_output=capture)
    return result.stdout.strip() if capture else None


def Fail(message):
    print('Error: ' + message)
    sys.exit(1)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    push = '--push' in sys.argv
    if len(args) != 1 or not re.fullmatch(r'\d+\.\d+\.\d+', args[0]):
        Fail('usage: python scripts/release.py X.Y.Z [--push]')
    version = args[0]
    tag = 'v' + version

    if Git('status', '--porcelain', '--untracked-files=no', capture=True):
        Fail('there are uncommitted changes: commit them first')
    if tag in Git('tag', '--list', tag, capture=True).split():
        Fail('tag %s already exists' % tag)

    sys.path.insert(0, ROOT)
    from version import __version__
    if tuple(map(int, version.split('.'))) <= tuple(map(int, __version__.split('.'))) and version != __version__:
        Fail('%s is not newer than the current version %s' % (version, __version__))

    # version.py
    path = os.path.join(ROOT, 'version.py')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    text = re.sub(r'__version__ = "[^"]*"', '__version__ = "%s"' % version, text)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)

    # CHANGELOG.md: the Unreleased section becomes the section of the new version
    path = os.path.join(ROOT, 'CHANGELOG.md')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    today = datetime.date.today().isoformat()
    if '## [Unreleased]' in text:
        unreleased = re.search(r'^## \[Unreleased\]\s*$(.*?)(?=^## |\Z)', text, re.M | re.S).group(1).strip()
        if not unreleased:
            Fail('the [Unreleased] section of CHANGELOG.md is empty: describe the changes first')
        text = text.replace('## [Unreleased]', '## [Unreleased]\n\n## [%s] - %s' % (version, today), 1)
    elif '## [%s]' % version not in text:
        Fail('CHANGELOG.md has no [Unreleased] section')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)

    Git('add', 'version.py', 'CHANGELOG.md')
    if Git('diff', '--cached', '--name-only', capture=True):
        Git('commit', '-m', 'Release ' + tag)
    Git('tag', '-a', tag, '-m', 'DLS GUI ' + version)
    print('Created commit and tag ' + tag)

    if push:
        branch = Git('rev-parse', '--abbrev-ref', 'HEAD', capture=True)
        Git('push', REMOTE, branch)
        Git('push', REMOTE, tag)
        print('Pushed: GitHub Actions is building the installers -> '
              'https://github.com/mattiamerlo-bot/DLS_GUI/actions')
    else:
        print('To publish:  git push %s HEAD %s' % (REMOTE, tag))


if __name__ == '__main__':
    main()
