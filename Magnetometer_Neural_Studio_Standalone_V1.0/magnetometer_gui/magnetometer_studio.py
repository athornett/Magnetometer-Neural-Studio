# SPDX-License-Identifier: AGPL-3.0-only
# Part of Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio Standalone - runs the Magnetometer Neural Studio flowgraph without GNU Radio.

Author: Andrew Thornett, with the assistance of Claude AI (Anthropic).
This launcher and the engine (grlite) come from 143MHz Meteor Scatter Studio Standalone / 1420MHz Neural Studio
Standalone / RadioScope Standalone (Andrew Thornett).

Usage:
    python magnetometer_studio.py [flowgraph.grc]      start Magnetometer Neural Studio
    python magnetometer_studio.py --small-blocks       start the small blocks version
    python magnetometer_studio.py --selftest           check the installation and the calculations, then exit
    python magnetometer_studio.py --check              list which packages are available
"""
import os
import sys
import time
import argparse
import datetime
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'grlite', 'compat'))   # gnuradio / pmt stand-ins
sys.path.insert(0, HERE)

DEFAULT_GRC = os.path.join(ROOT, 'Magnetometer_Neural_Studio_V1.0.grc')
SMALL_BLOCKS_GRC = os.path.join(ROOT, 'Magnetometer_Neural_Studio_V1.0_small_blocks.grc')
VERSION = 'V1.0 BETA (16 Dec 2026)'
os.environ.setdefault('MG_ROOT', os.path.dirname(ROOT))


def log_dir():
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~/.local/share')
    d = os.path.join(base, 'Magnetometer_Neural_Studio')
    os.makedirs(d, exist_ok=True)
    return d


class _Tee(object):
    def __init__(self, *streams):
        self.streams = [s for s in streams if s is not None]

    def write(self, s):
        for st in self.streams:
            try:
                st.write(s)
                st.flush()
            except Exception:
                pass

    def flush(self):
        pass


def setup_logging():
    fn = os.path.join(log_dir(), 'magnetometer_studio.log')
    fh = open(fn, 'w', encoding='utf-8', buffering=1)
    sys.stdout = _Tee(sys.__stdout__, fh)
    sys.stderr = _Tee(sys.__stderr__, fh)
    print('Magnetometer Neural Studio %s  -  %s  -  Python %s' % (VERSION, datetime.datetime.now().isoformat(timespec='seconds'),
                                                            sys.version.split()[0]))
    print('Copyright (C) 2026 Andrew Thornett. Free software under the GNU AGPL-3.0, with ABSOLUTELY NO WARRANTY;'
          ' see LICENSE.txt and LICENSING.txt.')
    print('Log file:', fn)
    return fn


ESSENTIAL = ('numpy', 'scipy', 'yaml', 'PyQt5', 'matplotlib')      # Magnetometer Neural Studio cannot start without these
OPTIONAL = (('torch', 'training a new network; a saved .mgnn model works without it'), ('pyqtgraph', 'not needed'))


def gui_test():
    """Opens and closes a Qt window off-screen, to show that the window can start."""
    try:
        from PyQt5 import QtWidgets
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['neural-studio-check'])
        w = QtWidgets.QWidget()
        w.resize(10, 10)
        w.show()
        app.processEvents()
        w.close()
        import matplotlib  # noqa: F401
        return True, ''
    except Exception as ex:
        return False, str(ex)


def check_packages(verbose=True):
    import importlib.util
    ok = {}
    for m, what in [(m, 'essential') for m in ESSENTIAL] + list(OPTIONAL):
        try:
            ok[m] = importlib.util.find_spec(m) is not None
        except Exception:
            ok[m] = False
        if verbose and m != 'pyqtgraph':
            tag = 'OK' if ok[m] else ('MISSING' if m in ESSENTIAL else '--')
            print('  %-11s: %-7s %s' % (m, tag, '' if m in ESSENTIAL else '(' + what + ')'))
    return ok


def _fake_spd(fn, t0_unix, x):
    """Writes a Radio-SkyPipe .spd file: x is (n, channels) volts, one sample every 0.1 s from t0_unix."""
    import struct
    import numpy as np
    n, nch = x.shape
    note = b'Self-test\r\n*[[*MetaData_Requested Sample Period: \xc8100*]]*'
    head = bytearray(156)
    head[0:10] = b'0207340000'
    t_ole = t0_unix / 86400.0 + 25569.0
    struct.pack_into('<dd', head, 10, t_ole, t_ole + n * 0.1 / 86400.0)
    struct.pack_into('<h', head, 150, nch)
    struct.pack_into('<i', head, 152, len(note))
    t = t_ole + np.arange(n) * 0.1 / 86400.0
    rec = np.column_stack([t, x]).astype('<f8')
    with open(fn, 'wb') as fh:
        fh.write(bytes(head) + note + rec.tobytes())


def selftest():
    """Reads a synthetic .spd file with a known off-scale stretch, a step and a spike, checks the states found, the
    daily-curve fit and the network's forward pass."""
    print('\nSelf-test of the calculations:')
    try:
        import importlib.util
        import tempfile
        import yaml
        import numpy as np
        d = yaml.safe_load(open(DEFAULT_GRC, encoding='utf-8'))
        code = [b for b in d['blocks'] if b['name'] == 'mg_core'][0]['parameters']['source_code']
        spec = importlib.util.spec_from_loader('mg_core_selftest', loader=None)
        core = importlib.util.module_from_spec(spec)
        sys.modules['mg_core_selftest'] = core
        exec(compile(code, 'mg_core', 'exec'), core.__dict__)
        good = True
        rng = np.random.default_rng(1)
        n = 6 * 3600 * 10                                   # six hours at 0.1 s
        t = np.arange(n) * 0.1
        x1 = 2.0 + 0.02 * np.sin(2 * np.pi * t / 7200) + rng.normal(0, 0.004, n)
        x1[int(3600 * 10 * 1.5):int(3600 * 10 * 2)] = 5.03   # 30 minutes off scale (top)
        x1[int(3600 * 10 * 3):] += 0.5                       # a step at 3 h
        k = int(3600 * 10 * 4.5)
        x1[k:k + 200] += 0.8                                 # a 20-s spike at 4.5 h
        x2 = 1.5 + rng.normal(0, 0.004, n)
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, 'data', '2509', '250901'))
        _fake_spd(os.path.join(tmp, 'data', '2509', '250901', 'UT250901000000_TEST.spd'), 1756684800.0, np.column_stack([x1, x2]))
        R = core.reduce_all(os.path.join(tmp, 'data'), os.path.join(tmp, 'cache'), None)
        F = core.clean(R)
        st = F.state[:, 0]
        off = int((st == 2).sum())
        steps = np.nonzero(st == 3)[0]
        spikes = np.nonzero(st == 4)[0]
        print('  synthetic file: %d minutes read (should be 360)' % len(R['minute']))
        good &= len(R['minute']) == 360
        print('  off-scale minutes found: %d (should be 30)' % off)
        good &= 29 <= off <= 31
        print('  step found at minute %s (should be 180)' % (steps.tolist()[:3]))
        good &= any(abs(s - 180) <= 1 for s in steps)
        print('  spike found at minute %s (should be 270)' % (spikes.tolist()[:3]))
        good &= any(abs(s - 270) <= 1 for s in spikes) or any(abs(s - 270) <= 1 for s in steps)
        print('  CH2 (clean): %d good minutes, %d clean run(s) (should be 360 and 1)' % ((F.state[:, 1] == 0).sum(), len(F.spans[1])))
        good &= (F.state[:, 1] == 0).sum() == 360 and len(F.spans[1]) == 1
        print('  10-minute spectra of the fast data: %d (should be 36)' % len(R['spec_t']))
        good &= len(R['spec_t']) == 36
        # the Sq fit recovers a known curve
        m = np.arange(20000 * 1440, 20005 * 1440)
        co_true = np.zeros(core.basis(m[:2]).shape[1]); co_true[0] = 0.03; co_true[1] = -0.02
        y = core.sq(co_true, m) + rng.normal(0, 0.002, len(m))
        days = [(m[i * 1440:(i + 1) * 1440], y[i * 1440:(i + 1) * 1440] + 0.1 * i) for i in range(5)]
        co = np.asarray(core.fit(days))
        e = float(np.abs(co - co_true).max())
        print('  daily-curve (Sq) fit recovers a known curve to %.4f V (should be under 0.003)' % e)
        good &= e < 0.003
        sizes = [5, 4, 2]
        p = rng.standard_normal(5 * 4 + 4 + 4 * 2 + 2)
        xx = rng.standard_normal((3, 5))
        W1, b1 = p[:20].reshape(4, 5), p[20:24]
        W2, b2 = p[24:32].reshape(2, 4), p[32:34]
        ref = np.tanh(xx @ W1.T + b1) @ W2.T + b2
        dif = float(np.abs(core.mlp_forward(xx, sizes, p) - ref).max())
        print('  network forward pass against a direct calculation: %.1e (should be under 1e-12)' % dif)
        good &= dif < 1e-12
        print('  Self-test: %s' % ('OK' if good else 'FAILED'))
        return bool(good)
    except Exception:
        traceback.print_exc()
        print('  Self-test: FAILED')
        return False


BUNDLED_GRC_SHA256 = {'Magnetometer_Neural_Studio_V1.0.grc': '82581e87684e009f8cfe9cc231175e13eb9c175e0e3adef23911f755e47c61d8', 'Magnetometer_Neural_Studio_V1.0_small_blocks.grc': '475fa35c2593d887dab26bc32e4859e189275e2d83dae2ce9b9c4e5b8354a551'}      # written by the package build


def grc_trust(path):
    """(trusted, reason): True only for the flowgraphs shipped with this program, unchanged."""
    import hashlib
    name = os.path.basename(path)
    want = BUNDLED_GRC_SHA256.get(name)
    if not want or os.path.normcase(os.path.dirname(os.path.abspath(path))) != os.path.normcase(ROOT):
        return False, 'This is not one of the flowgraphs shipped with Magnetometer Neural Studio.'
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    if h.hexdigest() != want:
        return False, 'This flowgraph has been changed since it was shipped (its SHA-256 differs).'
    return True, ''


def main():
    ap = argparse.ArgumentParser(description='Magnetometer Neural Studio Standalone - Magnetometer Neural Studio without GNU Radio')
    ap.add_argument('grc', nargs='?', default=DEFAULT_GRC)
    ap.add_argument('--small-blocks', action='store_true', help='start the small blocks version')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.small_blocks:
        a.grc = SMALL_BLOCKS_GRC
    setup_logging()
    if a.check or a.selftest:
        print('Packages:')
        ok = check_packages()
        missing = [m for m in ESSENTIAL if not ok.get(m)]
        good = not missing
        if missing:
            print('\n  MISSING essential packages: %s - Magnetometer Neural Studio cannot start without them.' % ', '.join(missing))
        headless = sys.platform.startswith('linux') and not (os.environ.get('DISPLAY') or
                                                             os.environ.get('WAYLAND_DISPLAY') or
                                                             os.environ.get('QT_QPA_PLATFORM'))
        if not missing and headless:
            print('  Window test : skipped - no display (run the check on the desktop to test the window)')
        elif not missing:
            gok, gerr = gui_test()
            print('  Window test : %s' % ('OK' if gok else 'FAILED - %s' % gerr))
            good = good and gok
        if a.selftest and not missing:
            good = selftest() and good
        print('\nAll done.' if good else '\nThe check FAILED - see the lines marked MISSING or FAILED above.')
        return 0 if good else 1
    if not os.path.exists(a.grc):
        print('Flowgraph not found:', a.grc)
        return 2
    trusted, why = grc_trust(a.grc)
    try:
        import matplotlib
        matplotlib.use('Qt5Agg')
    except Exception:
        pass
    from PyQt5 import Qt, QtCore, QtWidgets
    try:
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    except Exception:
        pass
    app = Qt.QApplication(sys.argv)
    app.setApplicationName('Magnetometer Neural Studio')
    app.setStyle('Fusion')
    if not trusted:
        # a .grc file is a program - its Python blocks and snippets run when it is opened
        r = QtWidgets.QMessageBox.warning(
            None, 'Magnetometer Neural Studio', '%s\n\n%s\n\nA .grc flowgraph contains Python code that runs when it '
            'is opened, with your permissions. Only open flowgraphs from people you trust.\n\nOpen it?' % (a.grc, why),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if r != QtWidgets.QMessageBox.Yes:
            return 0
    from grlite.flowgraph import Flowgraph
    print('Loading', a.grc)
    try:
        fg = Flowgraph(a.grc)
    except SystemExit:
        return 0
    except Exception as ex:
        traceback.print_exc()
        QtWidgets.QMessageBox.critical(None, 'Magnetometer Neural Studio', 'Could not load the flowgraph:\n\n%s\n\nSee the log '
                                       'file in %s' % (ex, log_dir()))
        return 1
    fg.setWindowTitle(fg.windowTitle() + '   [Magnetometer Neural Studio Standalone]')
    fg.start()
    fg.show()
    import signal

    def sig_handler(*args):
        fg.close()
        Qt.QApplication.quit()
    signal.signal(signal.SIGINT, sig_handler)
    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)
    rc = app.exec_()
    fg.stop()
    return rc


if __name__ == '__main__':
    sys.exit(main())
