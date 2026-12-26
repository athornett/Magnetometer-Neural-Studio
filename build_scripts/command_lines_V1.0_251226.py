# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - test of the commands in chapter 11 of the manuals. V1.0_251226
# Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0.
"""python command_lines_V1.0_251226.py <release folder> <scratch folder> <a Python folder, for example the Standalone's or radioconda's>

Types the commands as the manuals give them, in the release's folder, with that Python after its activate.bat: makes the invented
recordings, runs the program on them with their network, and looks at single recordings. The report must have the same figures as the
one in the release. If that Python has no PyTorch, the run without --model must do everything but the network and say so."""
import json, os, re, shutil, subprocess, sys, time
sys.stdout.reconfigure(encoding='utf-8')
REL, HOME, RT = (os.path.abspath(p) for p in sys.argv[1:4]); bad = 0
EX = 'Invented_example_results_V1.2_251226'
want = json.load(open(os.path.join(REL, EX, 'Invented_example_report_V1.2_251226.json'), encoding='utf-8'))


def check(name, ok, detail=''):
    global bad
    bad += not ok; print('OK  ' if ok else 'FAIL', name, str(detail)[:500], flush=True)


def walk(x, y, p=''):
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y)): yield from walk(x.get(k), y.get(k), p + '/' + k)
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for i, (u, v) in enumerate(zip(x, y)): yield from walk(u, v, p + '/%d' % i)
    elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
        if abs(x - y) > 1e-9 * max(1, abs(x)): yield p, x, y
    elif x != y: yield p, x, y


sr = os.environ.get('SYSTEMROOT', r'C:\Windows')
env = dict(os.environ, PATH=r'%s\System32;%s;%s\System32\WindowsPowerShell\v1.0' % (sr, sr, sr), PYTHONDONTWRITEBYTECODE='1', QT_QPA_PLATFORM='offscreen')
env.pop('PYTHONUTF8', None)


def typed(rt, command, limit=1800):
    t = time.time()
    r = subprocess.run('cmd /d /s /c "call "%s" "%s" 2>nul && %s"' % (os.path.join(rt, 'Scripts', 'activate.bat'), rt, command), cwd=REL, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=limit)
    return r.returncode, r.stdout + r.stderr, time.time() - t


name = os.path.basename(RT)
rec, out = os.path.join(HOME, 'invented recordings'), os.path.join(HOME, 'command line output')
code, o, s = typed(RT, 'python python\\mg_example.py "%s"' % rec)
check('%s: python\\mg_example.py (%.0f s)' % (name, s), code == 0 and len([f for f in os.listdir(rec) if f.endswith('.spd')]) == want['clock']['files'], o[-200:])
code, o, s = typed(RT, 'python python\\mg_example.py "%s"' % HOME); check('%s: ... and it refuses a folder that holds other files' % name, code != 0 and 'needs a folder of its own' in o, o[-160:])
code, o, s = typed(RT, 'python python\\mg_pipeline.py "%s" "%s" --model python\\%s' % (rec, out, want['model']))
rep = sorted(f for f in os.listdir(out) if f.startswith('Invented_example_report_V1.2_')) if os.path.isdir(out) else []
check('%s: python\\mg_pipeline.py (%.0f s)' % (name, s), code == 0 and len(rep) == 1, o[-300:] if code else rep)
d = [x for x in walk(want, json.load(open(os.path.join(out, rep[0]), encoding='utf-8'))) if x[0] not in ('/seconds', '/data')]      # the time taken and the folder always differ
check('%s: the same figures as in the release' % name, not d, d[:4])
a, b = (open(os.path.join(p, '3D_model', 'data.js'), encoding='utf-8').read() for p in (os.path.join(REL, EX), out)); check('%s: the same data on the 3D page' % name, a == b, len(b))
for day, slow in (('180115', '01:00:0'), ('180410', '00:00:0')):
    f = [f for f in os.listdir(rec) if f.startswith('UT' + day)][0]; code, o, s = typed(RT, 'python python\\spd_reader.py "%s"' % os.path.join(rec, f)); line = ' '.join(o.split())
    check('%s: python\\spd_reader.py, %s' % (name, f), code == 0 and 'T%s' % slow in o and 'UTC' in o, re.sub(r'.*first reading', 'first reading', line)[:140])
code, o, s = typed(RT, 'python -c "import torch"')
if code:
    few = os.path.join(HOME, 'one week'); shutil.rmtree(few, ignore_errors=True); shutil.copytree(rec, few, ignore=lambda d, fs: [f for f in fs if not f.startswith('UT1801') and f.endswith('.spd')])
    code, o, s = typed(RT, 'python python\\mg_pipeline.py "%s" "%s"' % (few, out + ' 2')); check('%s: without PyTorch and without --model: everything but the network (%.0f s)' % (name, s), code == 0 and 'NO NEURAL NETWORK IN THIS RUN' in o and '3D model written' in o, [l for l in o.split('\n') if 'NO NEURAL' in l])
print('COMMAND LINES', 'OK' if not bad else 'FAILED: %d' % bad); sys.exit(bool(bad))
