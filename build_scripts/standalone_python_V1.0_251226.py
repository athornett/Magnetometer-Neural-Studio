# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - runs the end-to-end test with the Standalone's own Python, started as the start files do. V1.0_251226
# Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0.
"""python standalone_python_V1.0_251226.py <folder of the Standalone's Python> <arguments of run_flowgraph ...>

The start files call activate.bat before they start Python, so this test does the same. It matters: started directly, that Python can pick up
an old libiomp5md.dll from C:\\Windows\\System32 (other programs leave one there) and numpy's maths library then stops the program."""
import os, subprocess, sys
RT, args = os.path.abspath(sys.argv[1]), sys.argv[2:]
here = os.path.dirname(os.path.abspath(__file__))
env = dict(os.environ, PYTHONNOUSERSITE='1', PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
sr = os.environ.get('SYSTEMROOT', r'C:\Windows')
env['PATH'] = r'%s\System32;%s;%s\System32\WindowsPowerShell\v1.0' % (sr, sr, sr)          # nothing of the PC's other programs
line = 'call "%s" "%s" 2>nul && "%s" "%s" %s' % (os.path.join(RT, 'Scripts', 'activate.bat'), RT, os.path.join(RT, 'python.exe'), os.path.join(here, 'run_flowgraph_V1.0_251226.py'),
                                                 subprocess.list2cmdline(args))
sys.exit(subprocess.call('cmd /d /s /c "%s"' % line, env=env))
