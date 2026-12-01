"""Build of the DLS GUI executable with cx_Freeze.

    python setup.py build_exe          Windows / Linux: folder build/exe.<platform>-<python>/
    python setup.py bdist_mac          macOS: build/DLS_GUI.app
    python setup.py bdist_dmg          macOS: disk image with DLS_GUI.app and a link to Applications

The installers (Windows setup.exe, Linux .deb, macOS .dmg) are built automatically by GitHub Actions
when a version tag is pushed: see RELEASING.md and .github/workflows/release.yml
"""
import sys

from cx_Freeze import setup, Executable

from version import __version__

packages = ['os', 'matplotlib', 'scipy', 'numpy', 'certifi']
# On Windows use the GUI base: double clicking the executable does not open a console window
# (errors are shown in a message box by the GUI itself)
executables = [Executable('DLS_GUI.py', base="gui" if sys.platform == "win32" else None,
                          target_name='DLS_GUI')]

options = {
    'build_exe': {
        "includes": ['numpy', 'tkinter', 'updater', 'version'],
        'packages': packages,
        'include_files': [('DLS GUI Manual.pdf', 'DLS GUI Manual.pdf'), ('TestDataFile.txt', 'TestDataFile.txt')],
        # Bundle the Microsoft Visual C++ runtime (vcruntime140.dll, ...): without it the
        # executable does not start on PCs where the VC++ Redistributable is not installed
        'include_msvcr': True,
        # Not used by the GUI: keeps the build smaller
        # (do not pass --excludes on the command line, it would replace this list)
        'excludes': ['matplotlib.tests', 'numpy.random._examples', 'pandas', 'statsmodels'],
    },
    'bdist_mac': {
        'bundle_name': 'DLS_GUI',
        'plist_items': [('CFBundleShortVersionString', __version__),
                        ('CFBundleVersion', __version__),
                        ('CFBundleIdentifier', 'io.github.mattiamerlo-bot.dlsgui'),
                        ('CFBundleDisplayName', 'DLS GUI'),
                        ('NSHighResolutionCapable', True)],
    },
    'bdist_dmg': {
        'volume_label': 'DLS_GUI',
        'applications_shortcut': True,
    },
}

setup(
    name='DLS_GUI',
    version=__version__,
    description='DLS GUI - Dynamic Light Scattering data analysis',
    options=options,
    executables=executables,
)
