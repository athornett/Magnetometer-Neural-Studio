# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - test of the Standalone's start files (.bat), without a visible window. V1.0_251226
# Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0.
"""python start_files_V1.0_251226.py <Standalone folder, a copy for tests> <scratch folder> <folder of the private Python>

Runs each .bat as Windows does (cmd.exe), with Qt's "offscreen" platform, so that no window appears, and with the log and the
settings in the scratch folder. The installer itself is not run: its result, ra_runtime.txt, is written instead. Every program
that is stopped at the end is one that this test started (found by the folder in its command line)."""
import json, os, subprocess, sys, time
SA, HOME, RT = (os.path.abspath(p) for p in sys.argv[1:4])
os.makedirs(HOME, exist_ok=True)
open(os.path.join(SA, 'ra_runtime.txt'), 'w').write(RT + '\n')
env = dict(os.environ, QT_QPA_PLATFORM='offscreen', LOCALAPPDATA=HOME, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2')
log = os.path.join(HOME, 'Magnetometer_Neural_Studio', 'magnetometer_studio_V1.2.log')
bad = 0


def mine():
    """The Python processes that run the launcher of this very folder: [(id, command line)]"""
    q = "Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"
    r = json.loads(subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True).stdout or '[]')
    key = os.path.join(SA, 'magnetometer_gui', 'magnetometer_studio.py').lower()
    return [(p['ProcessId'], p['CommandLine']) for p in (r if isinstance(r, list) else [r]) if key in (p['CommandLine'] or '').lower()]


def check(name, ok, detail=''):
    global bad
    bad += not ok
    print('OK  ' if ok else 'FAIL', name, str(detail)[:700], flush=True)


# 1 the Check file: packages and self-test. "pause" at its end gets an empty input
t = time.time()
r = subprocess.run(['cmd', '/c', os.path.join(SA, 'Check_Magnetometer_Neural_Studio.bat')], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                   encoding='utf-8', errors='replace', timeout=900)
lines = [l for l in r.stdout.splitlines() if l.strip()]
check('Check_Magnetometer_Neural_Studio.bat (%.0f s)' % (time.time() - t), 'Self-test: OK' in r.stdout and 'All done.' in r.stdout and not any(w in r.stdout for w in ('FAILED', 'MISSING', 'Traceback')), ' | '.join(lines[-12:]))
if r.stderr.strip():
    print('     messages:', r.stderr.strip()[-500:])
# 2 the three start files
for bat, want in (('_2_RUN_MAGNETOMETER_STUDIO.bat', 'Magnetometer_Neural_Studio_V1.2_251226.grc'), ('_2_RUN_MAGNETOMETER_STUDIO_SMALL_BLOCKS.bat', 'Magnetometer_Neural_Studio_V1.2_251226_small_blocks.grc'),
                  ('Magnetometer_Neural_Studio_with_console.bat', 'Magnetometer_Neural_Studio_V1.2_251226.grc')):
    assert not mine(), 'a copy is running already'
    if os.path.exists(log):         # the program writes a new log at every start
        os.remove(log)
    t = time.time()
    p = subprocess.Popen(['cmd', '/c', os.path.join(SA, bat)], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    text = ''
    while time.time() - t < 400 and 'flowgraph started and running' not in text and 'Traceback' not in text:
        time.sleep(2)
        if os.path.exists(log):
            text = open(log, encoding='utf-8', errors='replace').read()
    time.sleep(3)
    run = mine()
    check('%s starts the window (%.0f s)' % (bat, time.time() - t), 'flowgraph started and running' in text and 'Traceback' not in text and want in text and len(run) >= 1, ' | '.join(l for l in text.splitlines() if l.strip())[-420:])
    for pid, _ in run:
        subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
    try:
        p.wait(30)
    except subprocess.TimeoutExpired:
        p.kill()
# 3 the launcher trusts its own flowgraphs, and not a changed copy
sys.dont_write_bytecode = True
import importlib.util
spec = importlib.util.spec_from_file_location('ms', os.path.join(SA, 'magnetometer_gui', 'magnetometer_studio.py'))
ms = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ms)
for g in ('Magnetometer_Neural_Studio_V1.2_251226.grc', 'Magnetometer_Neural_Studio_V1.2_251226_small_blocks.grc'):
    check('trusted: %s' % g, ms.grc_trust(os.path.join(SA, g))[0], ms.grc_trust(os.path.join(SA, g))[1])
    d = os.path.join(HOME, 'changed')
    os.makedirs(d, exist_ok=True)
    c = os.path.join(d, g)
    open(c, 'wb').write(open(os.path.join(SA, g), 'rb').read() + b'\n# changed\n')
    check('not trusted when changed: %s' % g, not ms.grc_trust(c)[0], ms.grc_trust(c)[1])
print('START FILES', 'OK' if not bad else 'FAILED: %d' % bad)
sys.exit(bool(bad))
