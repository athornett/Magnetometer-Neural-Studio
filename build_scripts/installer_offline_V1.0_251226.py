# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - test of the installer (.bat) with an offline bundle, without touching the Python that LRO programs share. V1.0_251226
# Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0.
"""python installer_offline_V1.0_251226.py <offline bundle .zip> <scratch folder, no spaces in its path> <7z.exe>

The installer puts its private Python in %SystemDrive%\\EzRA_GUI_runtime\\miniforge3, or uses the one that is there already, as other LRO
programs do. (It would take %LOCALAPPDATA%\\EzRA_GUI for a folder name without spaces, but its test for a space always says yes: the space
before the bar in "echo ... | find" counts as well.) This test tells it that the system drive is the scratch folder and builds the bundle's
own Miniforge there: 7-Zip unpacks it and its _conda.exe puts the packages in place, as the Miniforge installer does. Before the .bat is
started, its own lines are asked which folder they pick, and the test stops if that is not the scratch folder. The unchanged .bat then
installs the packages from the bundle and runs its self-test. The network is shut for it (a proxy that does not exist), so anything
not in the bundle would show up.
Not covered: the Miniforge installer itself, because it writes to the registry and the Start menu. Its SHA-256 is compared with the one
that the .bat asks for."""
import hashlib, os, re, subprocess, sys, time, zipfile
sys.stdout.reconfigure(encoding='utf-8')
ZIP, HOME, Z7 = (os.path.abspath(p) for p in sys.argv[1:4])
assert ' ' not in HOME, 'conda does not like a space in this path'
bad = 0


def check(name, ok, detail=''):
    global bad
    bad += not ok
    print('OK  ' if ok else 'FAIL', name, str(detail)[:600], flush=True)


t0 = time.time()
APP = os.path.join(HOME, 'appdata')
RT = os.path.join(HOME, 'EzRA_GUI_runtime', 'miniforge3')
SHARED = os.path.join(os.environ.get('SYSTEMDRIVE', 'C:') + os.sep, 'EzRA_GUI_runtime', 'miniforge3')


def shared():
    """when the folders of the shared Python that hold its packages last changed"""
    return [os.path.getmtime(p) for p in (os.path.join(SHARED, d) for d in ('', 'conda-meta', r'Lib\site-packages', 'Scripts')) if os.path.exists(p)]


BEFORE = shared()
B = os.path.join(HOME, 'a folder with spaces')
assert not os.path.exists(RT) and not os.path.exists(B), 'the scratch folder has been used already'
os.makedirs(os.path.join(HOME, 'tmp'), exist_ok=True)
os.makedirs(os.path.join(HOME, 'user', 'Roaming'), exist_ok=True)
with zipfile.ZipFile(ZIP) as z:
    z.extractall(B)
root = os.path.join(B, os.listdir(B)[0])
sa = [os.path.join(root, d) for d in os.listdir(root) if d.endswith('_Standalone')][0]
bat = os.path.join(sa, '_1_INSTALL_MAGNETOMETER_STUDIO_RUN_AS_ADMINISTRATOR.bat')
print('unpacked in %.0f s: %s' % (time.time() - t0, root), flush=True)
want = re.search(r'MF_SHA=([0-9a-f]{64})', open(bat, encoding='utf-8').read()).group(1)
h = hashlib.sha256(open(os.path.join(root, 'offline', 'Miniforge3-Windows-x86_64.exe'), 'rb').read()).hexdigest()
check('the Miniforge installer in the bundle is the one that the installer asks for', h == want, h[:16])

keep = ('SYSTEMROOT', 'SYSTEMDRIVE', 'WINDIR', 'COMSPEC', 'PATHEXT', 'USERPROFILE', 'APPDATA', 'PROGRAMDATA', 'NUMBER_OF_PROCESSORS', 'PROCESSOR_ARCHITECTURE', 'OS', 'HOMEDRIVE', 'HOMEPATH', 'USERNAME')
env = {k: v for k, v in os.environ.items() if k.upper() in keep}
sr = os.environ.get('SYSTEMROOT', r'C:\Windows')
env.update(USERPROFILE=os.path.join(HOME, 'user'), HOMEDRIVE=HOME[:2], HOMEPATH=os.path.join(HOME, 'user')[2:], APPDATA=os.path.join(HOME, 'user', 'Roaming'), PATH=r'%s\System32;%s;%s\System32\WindowsPowerShell\v1.0' % (sr, sr, sr), LOCALAPPDATA=APP, SYSTEMDRIVE=HOME, TEMP=os.path.join(HOME, 'tmp'), TMP=os.path.join(HOME, 'tmp'), QT_QPA_PLATFORM='offscreen',
           HTTP_PROXY='http://127.0.0.1:9', HTTPS_PROXY='http://127.0.0.1:9', ALL_PROXY='http://127.0.0.1:9', OMP_NUM_THREADS='2', PIP_NO_CACHE_DIR='1', PIP_CONFIG_FILE='nul')
MF = os.path.join(root, 'offline', 'Miniforge3-Windows-x86_64.exe')
t0 = time.time()
os.makedirs(RT)
subprocess.check_call([Z7, 'x', '-y', '-o' + RT, MF, '-x!$PLUGINSDIR', '-x!$R0'], stdout=subprocess.DEVNULL)
e2 = dict(env, CONDA_PKGS_DIRS=os.path.join(RT, 'pkgs'), CONDA_ROOT_PREFIX=RT, CONDA_QUIET='1', CONDA_SAFETY_CHECKS='disabled', CONDA_EXTRA_SAFETY_CHECKS='no')
for a in (['constructor', '--prefix', RT, '--extract-conda-pkgs', '--num-processors', '2'],
          ['install', '--offline', '-yp', RT, '--file', os.path.join(RT, 'conda-meta', 'initial-state.explicit.txt'), '--no-shortcuts']):
    q = subprocess.run([os.path.join(RT, '_conda.exe')] + a, env=e2, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if q.returncode:
        print(q.stdout[-1500:], q.stderr[-1500:])
        raise SystemExit('Miniforge could not be built in the scratch folder')
q = subprocess.run([os.path.join(RT, 'python.exe'), '-c', "import sys, importlib.util as u; print(sys.version.split()[0], sys.prefix, [n for n in ('numpy', 'scipy', 'PyQt5', 'matplotlib', 'torch') if u.find_spec(n)])"],
                   env=env, capture_output=True, text=True)
check('the bundle\'s own Miniforge, without the packages of the program (%.0f s)' % (time.time() - t0), q.returncode == 0 and q.stdout.strip().endswith('[]') and RT in q.stdout, q.stdout + q.stderr)
pick = [l for l in open(bat, encoding='utf-8').read().splitlines() if l.startswith(('set "RT=', 'echo "%RT%"', r'if not exist "%RT%\python.exe" if exist'))]
probe = os.path.join(HOME, 'tmp', 'which_python.bat')
with open(probe, 'w', encoding='utf-8', newline='\r\n') as fh:
    fh.write('\n'.join(['@echo off'] + pick + ['echo %RT%']) + '\n')
q = subprocess.run(['cmd', '/c', probe], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
check('the .bat picks the Python in the scratch folder', len(pick) >= 2 and q.stdout.strip() == RT, q.stdout.strip())
if q.stdout.strip() != RT:
    raise SystemExit('stopped: the installer was not started')
t0 = time.time()
r = subprocess.run(['cmd', '/c', bat], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=3000)
open(os.path.join(HOME, 'installer_output.txt'), 'w', encoding='utf-8').write(r.stdout + '\n--- messages ---\n' + r.stderr)
o = r.stdout
check('the installer uses that one', 'Python runtime folder: ' + RT in o, RT)
check('it finds the offline bundle', 'Offline bundle found' in o)
check('nothing is downloaded', 'Downloading' not in o and 'http' not in o.replace('contact@', ''))
check('it installs the packages', 'Successfully installed' in o, ' '.join(re.findall(r'Successfully installed .*', o)))
check('its self-test passes', 'Self-test: OK' in o and 'FAILED' not in o and 'MISSING' not in o)
check('"Installation finished", exit code 0 (%.0f s)' % (time.time() - t0), 'Installation finished' in o and r.returncode == 0, r.returncode)
rt = os.path.join(sa, 'ra_runtime.txt')
check('it writes down which Python to use', os.path.exists(rt) and open(rt).read().strip() == RT)
lock = os.path.join(sa, 'installed_packages_lock.txt')
txt = open(lock, errors='replace').read() if os.path.exists(lock) else ''
check('it lists the packages', all(w in txt for w in ('numpy==', 'PyQt5==', 'matplotlib==', 'torch==')), ' '.join(txt.split())[:500])
check('the Python that other LRO programs share was not touched', shared() == BEFORE, SHARED)
if r.stderr.strip():
    print('     messages:', r.stderr.strip()[-600:])
print('STANDALONE FOLDER', sa)
print('PYTHON', RT)
print('INSTALLER', 'OK' if not bad else 'FAILED: %d' % bad)
sys.exit(bool(bad))
