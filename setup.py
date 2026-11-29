import os
import cx_Freeze
from cx_Freeze import setup, Executable
import sys

packages = ['os', 'matplotlib', 'scipy', 'numpy']
# On Windows use the GUI base: double clicking the executable does not open a console window
# (errors are shown in a message box by the GUI itself)
executables = [cx_Freeze.Executable('DLS_GUI.py', base="gui" if sys.platform == "win32" else None,
                                    target_name='DLS_GUI')]
options = {'build_exe': {"includes": ['numpy', 'tkinter'],
                         'packages': packages,
                         # Bundle the Microsoft Visual C++ runtime (vcruntime140.dll, ...): without it the
                         # executable does not start on PCs where the VC++ Redistributable is not installed
                         'include_msvcr': True,
                         # Not used by the GUI: keeps the build smaller
                         # (do not pass --excludes on the command line, it would replace this list)
                         'excludes': ['matplotlib.tests', 'numpy.random._examples', 'pandas', 'statsmodels'],

                         }, }

cx_Freeze.setup(
    name='Test1',
    options=options,
    description='Extraction of data',
    executables=executables
)

# To run must use this line in command window or terminal depending on type of operating system
# python setup.py build_exe --no-compress
#python setup.py bdist_mac
#Auto Pyinstaller
#CMD: auto-py-to-exe
