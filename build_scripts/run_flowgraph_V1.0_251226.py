# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - end-to-end test of a flowgraph: presses the window's own buttons, invisibly. V1.0_251226
# Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0.
"""python run_flowgraph_V1.0_251226.py <flowgraph.grc | GNU Radio's generated .py> --home <scratch folder> --out <folder> [--data <folder>]

The window is built but never shown (Qt's WA_DontShowOnScreen), no web browser is opened, and settings, log and manuals go
to the scratch folder, so the test does not disturb a copy of the program that is in use. Without --data it presses "Try the
invented example"; with --data it runs the program on the recordings of that folder.
  --engine FOLDER   the Standalone's magnetometer_gui folder (for a .grc file); a .py is run by GNU Radio itself
  --cache FOLDER    recordings of --data already reduced by the program: linked into the output folder, to save reading them again
  --expect FILE     a report (.json) whose figures the run must give
  --network FILE    a saved network (.mgnn) to use for --data
  --counts A,B,C    for --data: recordings, those whose times must be put right, those that must agree with their save time
  --parts LIST      which parts: example (without --data, always), inside, train, notorch, few, bundle, manuals; with --data: utc, until, recorded, inside, train
  --manuals FOLDER  the Word files that the manuals inside the program must match, part by part
  --pictures FOLDER pictures of the tabs"""
import argparse, json, os, sys, time, traceback

ap = argparse.ArgumentParser()
ap.add_argument('flowgraph'); ap.add_argument('--home', required=True); ap.add_argument('--out', required=True); ap.add_argument('--data'); ap.add_argument('--network'); ap.add_argument('--counts')
ap.add_argument('--engine'); ap.add_argument('--cache'); ap.add_argument('--expect'); ap.add_argument('--parts', default=''); ap.add_argument('--pictures'); ap.add_argument('--manuals')
A = ap.parse_args(); PARTS = [p for p in A.parts.split(',') if p]
for d in (A.home, A.out) + ((A.pictures,) if A.pictures else ()): os.makedirs(d, exist_ok=True)
HOME, OUT = os.path.abspath(A.home), os.path.abspath(A.out)
os.environ['LOCALAPPDATA'] = HOME; sys.dont_write_bytecode = True

import numpy as np, matplotlib; matplotlib.use('Qt5Agg')
import webbrowser
from PyQt5 import Qt, QtCore as QC, QtWidgets as QW, QtGui as QG
qa = QW.QApplication(sys.argv[:1]); qa.setStyle('Fusion')
opened, boxes, answer = [], [], [QW.QMessageBox.No]
QG.QDesktopServices.openUrl = staticmethod(lambda u: opened.append(u.toLocalFile() or u.toString()) or True)
webbrowser.open = lambda u, *a, **k: opened.append(u) or True
_QS = QC.QSettings; ini = os.path.join(HOME, 'settings.ini')
if os.path.exists(ini): os.remove(ini)
QC.QSettings = Qt.QSettings = lambda *a, **k: _QS(ini, _QS.IniFormat)          # not the settings of a copy in use
_show = QW.QWidget.show
def hidden_show(w):
    if w.isWindow(): w.setAttribute(QC.Qt.WA_DontShowOnScreen, True)
    _show(w)
QW.QWidget.show = hidden_show
for box in ('warning', 'critical', 'information', 'question'):                 # a message box would wait for ever
    setattr(QW.QMessageBox, box, staticmethod(lambda *a, _b=box: (boxes.append([x for x in a if isinstance(x, str)]), print('MESSAGE BOX', _b, boxes[-1], flush=True), answer[0])[2]))

if os.environ.get('MG_TEST_ABOVE_NORMAL'):    # on a busy PC: a little ahead of the other programs, still with the threads given in OMP_NUM_THREADS
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(ctypes.windll.kernel32.GetCurrentProcess()), 0x8000)
T0 = time.time(); R = dict(flowgraph=os.path.basename(A.flowgraph), checks=[], seconds={})
def say(*a): print('[%6.1f s]' % (time.time() - T0), *a, flush=True)
def check(name, ok, detail=''):
    R['checks'].append([name, bool(ok), str(detail)[:900]]); say('OK  ' if ok else 'FAIL', name, str(detail)[:900])
def spin(sec):
    e = time.time() + sec
    while time.time() < e: qa.processEvents(QC.QEventLoop.AllEvents, 50); time.sleep(0.01)

if A.flowgraph.endswith('.grc'):
    eng = os.path.abspath(A.engine); sys.path[:0] = [os.path.join(eng, 'grlite', 'compat'), eng]
    from grlite.flowgraph import Flowgraph
    mods = os.path.join(HOME, 'modules'); os.makedirs(mods, exist_ok=True)
    tb = Flowgraph(os.path.abspath(A.flowgraph), module_dir=mods); R['engine'] = 'Standalone engine'
else:
    import importlib.util
    sys.path.insert(0, os.path.dirname(os.path.abspath(A.flowgraph))); name = os.path.splitext(os.path.basename(A.flowgraph))[0]
    spec = importlib.util.spec_from_file_location(name, A.flowgraph); m = importlib.util.module_from_spec(spec); sys.modules[name] = m; spec.loader.exec_module(m)
    from gnuradio import gr
    tb = getattr(m, name)(); m.snippets_main_after_init(tb); R['engine'] = 'GNU Radio ' + gr.version()      # as in GNU Radio's own main()
R['python'] = sys.version.split()[0]; say('window built by', R['engine'], 'Python', R['python'])
tb.setAttribute(QC.Qt.WA_DontShowOnScreen, True); tb.resize(1360, 860); tb.start(); tb.show(); spin(0.5)
app = tb._mg_app; core = app.core

def pic(name, tab):
    """A picture of a tab for the manuals: with the folders a user would see, not the test's"""
    if not A.pictures: return
    app.tabs.setCurrentIndex(tab); boxes_ = (app.e_data, app.e_out, app.e_bundle); keep = [e.text() for e in boxes_]; log = app.logbox.toPlainText()
    pub = 'D:\\Radio_Astro_Data\\Magnetometer_Model'; here = os.path.dirname(OUT)
    for e, t in zip(boxes_, keep): e.setText(t.replace(here, pub))
    app.logbox.setPlainText('\n'.join(l for l in log.replace(here, pub).split('\n') if ' Reduced ' not in l or l.split(' Reduced ')[1].split(' ')[0] in ('1', '102')))
    app.logbox.moveCursor(QG.QTextCursor.End); app.logbox.moveCursor(QG.QTextCursor.StartOfLine); spin(0.5); tb.grab().save(os.path.join(A.pictures, name))
    for e, t in zip(boxes_, keep): e.setText(t)
    app.logbox.setPlainText(log)
def select(combo, key):
    i = combo.findData(key); assert i >= 0, key; combo.setCurrentIndex(i)
def link_cache(out):
    os.makedirs(os.path.join(out, 'cache'), exist_ok=True)
    for f in (os.listdir(A.cache) if A.cache else []):
        t = os.path.join(out, 'cache', f)
        if f.endswith('.npz') and '.part' not in f and not os.path.exists(t):
            try: os.link(os.path.join(A.cache, f), t)
            except OSError: import shutil; shutil.copy2(os.path.join(A.cache, f), t)
def run(what, out, data=None, limit=5400, network=True):      # seconds; training can take 25 minutes on a very busy PC
    """Presses Run the model (data: the folder) or Try the invented example (data None) and waits for the end"""
    if data and data == A.data: link_cache(out)
    done = {}; slot = lambda r, ex: done.update(r=r, ex=ex); app.sig.done.connect(slot)
    app.e_out.setText(out); app.logbox.clear(); k = len(opened); t = time.time()
    if data: app.e_data.setText(os.path.abspath(data)); app.b_run.click()
    else: answer[0] = QW.QMessageBox.Yes; app.b_example.click(); answer[0] = QW.QMessageBox.No; boxes.clear(); out = app.e_out.text()
    check('%s: Run starts, the buttons are off while it runs' % what, not app.b_run.isEnabled() and not app.b_example.isEnabled())
    while 'r' not in done and time.time() - t < limit and not boxes: spin(0.1)
    spin(0.5); app.sig.done.disconnect(slot); R['seconds'][what] = round(time.time() - t, 1)
    check('%s: finished without an error in %.0f s' % (what, time.time() - t), done.get('ex') is None and done.get('r') is not None, done.get('ex') or '')
    if done.get('r') is None: raise SystemExit('run failed: ' + what)
    r = done['r']; page = os.path.join(out, '3D_model')
    data = open(os.path.join(page, 'data.js'), encoding='utf-8').read(); D = json.loads(data[data.index('=') + 1:].rstrip().rstrip(';'))
    check('%s: report, network and 3D page written, page offered to the browser' % what, os.path.exists(r.report_path) and (os.path.exists(r.model_path) if network else r.model is None and r.model_path is None) and
          all(os.path.getsize(os.path.join(page, f)) > 1000 for f in ('index.html', 'data.js', 'lib/three.min.js', 'lib/OrbitControls.js')) and any('3D_model/index.html' in u.replace('\\', '/') for u in opened[k:]),
          (os.path.basename(r.report_path), os.path.basename(r.model_path or '-')))
    check('%s: the 3D page and the Clock tab say what was done to the clock' % what, D['meta']['clock']['files_put_right'] == r.R['clock']['files_put_right'] and app.txt_c.toPlainText().split('\n')[0] == r.R['clock']['text'][0], r.R['clock']['text'])
    check('%s: buttons on again, Results drawn' % what, app.b_run.isEnabled() and app.b_example.isEnabled() and app.tabs.currentIndex() == 1 and len(app.fig_r.axes) == 4 and len(app.fig_c.axes) == 1 and len(app.fig_i.axes) == 2)
    rep = json.load(open(r.report_path, encoding='utf-8')); t = rep['metrics'].get('test'); R[what] = dict(network=rep['model'], test=t, clock=rep['clock']['text'])
    inv = any('INVENTED_EXAMPLE' in q['file'] for q in rep['files']); banner = app.l_mark.text() if not app.l_mark.isHidden() else ''
    check('%s: the invented example is labelled as such, real recordings are not' % what, (rep['invented_example'], D['meta']['invented'], 'INVENTED' in D['meta']['station'], banner.startswith('INVENTED EXAMPLE'), os.path.basename(r.report_path).startswith('Invented_example_report')) == (inv,) * 5, banner or 'no banner')
    if not network: return r, rep
    say('   network %s; test weeks: jumps %.2f%%, noise %.2f%% (rhythm alone %.2f%%, %.2f%%)' % (rep['model'], 100 * t['jumps_explained_network'], 100 * t['noise_explained_network'], 100 * t['jumps_explained_rhythm'], 100 * t['noise_explained_rhythm']))
    return r, rep

def same(a, b, tol, path=''):
    """differences between two reports: figures more than tol apart"""
    if isinstance(a, dict) and isinstance(b, dict): return [x for k in sorted(set(a) | set(b)) for x in (same(a.get(k), b.get(k), tol, path + '/' + str(k)))]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b): return [x for i, (p, q) in enumerate(zip(a, b)) for x in same(p, q, tol, '%s[%d]' % (path, i))]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return [] if a == b or abs(a - b) <= tol or (a != a and b != b) else ['%s: %r %r' % (path, a, b)]
    return [] if a == b else ['%s: %r %r' % (path, str(a)[:60], str(b)[:60])]
KEYS = ('clock', 'first_minute', 'last_minute', 'instrument', 'adc_step_mV', 'quiet_noise_mV', 'settings', 'daily_curve', 'activity_profile', 'metrics', 'model', 'model_rhythm_clock')

try:
    check('title and version', 'V1.2 BETA (251226)' in tb.windowTitle(), tb.windowTitle())
    names = [app.tabs.tabText(i) for i in range(app.tabs.count())]; check('tabs', names == ['Run', 'Results', 'Instrument', 'Clock', 'Offline bundle', 'About'], names)
    check('starts with UK clock time and training on your own recordings', app.clock() == ('uk', None) and app.c_mode.currentData() == 'train', app.c_mode.currentText())
    i = app.c_mode.findData('inside'); check('the network inside is offered last, as the one of the invented example', i == app.c_mode.count() - 1 and 'invented example' in app.c_mode.itemText(i) and app.model['invented'] and app.model['name'].startswith('Invented_example_network'), app.c_mode.itemText(i))
    check('the day box works only with "UTC from the day given"', not app.d_utc.isEnabled()); select(app.c_clock, 'until'); check('... and then it does', app.d_utc.isEnabled()); select(app.c_clock, 'uk')
    app.e_data.setText(os.path.join(HOME, 'no such folder')); app.b_run.click(); check('a data folder that is not there is reported', len(boxes) == 1 and app.b_run.isEnabled(), boxes); boxes.clear()
    alt = OUT + '_other'
    if not A.data:
        app.e_out.setText(OUT); app.b_example.click(); check('"Try the invented example" asks first, and No does nothing', len(boxes) == 1 and '150 MB' in boxes[0][1] and app.b_run.isEnabled() and not os.path.exists(app.example_folder()), boxes[0][1][:80] if boxes else ''); boxes.clear()
        r, rep = run('example', OUT); rec = app.e_data.text(); check('the example leaves the saved choices alone, and a second press uses the same folder', app.qs.value('data') is None and app.qs.value('mode') is None and app.example_folder() == os.path.dirname(rec), rec)
        for k, name in enumerate(('1_run.png', '2_results.png', '3_instrument.png', '4_clock.png', '5_bundle.png', '6_about.png')): pic(name, k)
        ck = rep['clock']; check('its clock: every file agrees with its save time, the winter ones are put right', ck['files'] == ck['save_time_agrees'] == 102 and [p['minutes_added'] for p in ck['periods']] == [60] and ck['files_put_right'] == 80, ck['periods'])
        p = [rep['activity_profile'][c]['jumps_per_hour_Mon_to_Sun'] for c in ('CH1', 'CH2')]; check('the program finds the workshop\'s open days', all(min(q[1:4]) > 3 * max(q[0], *q[4:]) for q in p), p)
        check('... and part of the daily curve hidden in both channels', all(d['explained_left_out_days'] > 0.15 and abs(d['sq_amplitude_V'] - v) < 0.02 for d, v in zip(rep['daily_curve'], core.CURVE)), [(d['days'], round(d['sq_amplitude_V'], 3), round(d['explained_left_out_days'], 3)) for d in rep['daily_curve']])
    else:
        select(app.c_mode, 'saved' if A.network else 'train'); app.e_model.setText(A.network or ''); r, rep = run('uk', OUT, A.data)
        ck = rep['clock']
        if A.counts: check('files, those put right, those that agree with their save time', [ck['files'], ck['files_put_right'], ck['save_time_agrees']] == [int(x) for x in A.counts.split(',')], ck['text'])
        check('the choices are kept for the next start', (app.qs.value('data'), app.qs.value('mode')) == (os.path.abspath(A.data), app.c_mode.currentData()))
    n = app.tab_c.rowCount(); app.k_changed.setChecked(True); check('Clock tab: table of all files, and of the changed ones', (n, app.tab_c.rowCount()) == (ck['files'], ck['files_put_right']), [app.tab_c.item(0, j).text() for j in range(5)]); app.k_changed.setChecked(False)
    if A.expect:
        want = json.load(open(A.expect, encoding='utf-8')); d = [x for k in KEYS for x in same(rep[k], want[k], 1e-6, k)]; check('the same figures as %s' % os.path.basename(A.expect), not d, d[:6])
    if 'utc' in PARTS:
        select(app.c_clock, 'utc'); r, q = run('utc', alt, A.data); check('PC on UTC: only SkyPipe\'s setting is put right, and the check warns about the summer', q['clock']['files_put_right'] == sum(x['setting_h'] != 0 for x in r.R['clock_rows']) and q['clock']['save_time_hours_out'] > 0 and any('WARNING' in l for l in q['clock']['text']), q['clock']['text'])
    if 'until' in PARTS:
        select(app.c_clock, 'until'); app.d_utc.setDate(QC.QDate(2025, 12, 1)); check('choice "UTC from 1 December 2025"', app.clock() == ('uk', '2025-12-01'), app.clock()); r, q = run('until', alt, A.data)
        rows = r.R['clock_rows']; late = [x for x in rows if x['rule'] == 'utc']; check('files before that day by UK clock time, later ones as UTC', len(late) > 0 and all(x['start_utc'] >= 1764547200 - 7200 for x in late) and all(x['save_check'] == 0 for x in rows if x['rule'] == 'uk') and q['clock']['utc_from'] == '2025-12-01', q['clock']['text'])
    if 'recorded' in PARTS:
        select(app.c_clock, 'recorded'); r, q = run('recorded', alt, A.data); check('left as recorded: nothing changed, the slow files reported', q['clock']['files_put_right'] == 0 and q['clock']['save_time_hours_out'] >= ck['files_put_right'] - 2, q['clock']['text'])
    select(app.c_clock, 'uk')
    if A.data: rec = A.data
    if 'inside' in PARTS:
        select(app.c_mode, 'inside'); r, q = run('inside', alt, rec); log = app.logbox.toPlainText()
        check('the example\'s network on other recordings: a warning in the log, over the tabs and on the 3D page', not A.data or ('means nothing for your recordings' in log.replace('mean nothing', 'means nothing') and 'INVENTED EXAMPLE, not of your place' in app.l_mark.text() and '"network_invented":true' in open(os.path.join(alt, '3D_model', 'data.js'), encoding='utf-8').read()), app.l_mark.text())
    if 'train' in PARTS:
        select(app.c_mode, 'train'); r, q = run('train', alt, rec); t = q['metrics']['test']; check('a new network is trained and saved', q['model'].startswith(('Magnetometer' if A.data else 'Invented_example') + '_network_V1.2_') and q['model_rhythm_clock'] == 'uk' and 0 < t['jumps_explained_network'] < 0.9, (q['model'], t))
        s = core.load(r.model_path); check('the saved file reads back and gives the same scores', not same(core.evaluate(s, r.H), q['metrics'], 1e-9), s['name'])
        if not A.data: check('... close to the network inside the program', abs(t['jumps_explained_network'] - rep['metrics']['test']['jumps_explained_network']) < 0.03, (t['jumps_explained_network'], rep['metrics']['test']['jumps_explained_network']))
        select(app.c_mode, 'saved'); app.e_model.setText(r.model_path); r, q2 = run('saved', alt, rec); check('used again as a saved network: the same scores', not same(q2['metrics'], q['metrics'], 1e-9), q2['model'])
    if 'notorch' in PARTS:                 # a Python without PyTorch: no network can be trained; the rest is done, and the program says so plainly
        select(app.c_mode, 'train'); r, q = run('train without PyTorch', alt, rec, network=False); log = app.logbox.toPlainText()
        check('training without PyTorch: everything but the network, and a plain message', 'NO NEURAL NETWORK IN THIS RUN: PyTorch is not installed' in log and q['model'] is None and 'PyTorch' in q['model_note'] and 'No neural network' in app.fig_r.axes[2].get_title() and not same(q['daily_curve'], rep['daily_curve'], 1e-9), q['model_note'])
    if 'few' in PARTS:                     # too few hours in range to train
        import shutil
        few = os.path.join(HOME, 'few recordings'); shutil.rmtree(few, ignore_errors=True); os.makedirs(few)
        for f in [f for f in sorted(os.listdir(rec)) if f.endswith('.spd')][:2]: shutil.copy2(os.path.join(rec, f), few)
        select(app.c_mode, 'train'); r, q = run('two days only', alt + '_few', few, network=False); check('too few hours to train: everything but the network, and a plain message', 'too few hours in range' in app.logbox.toPlainText() and q['model'] is None and q['instrument'][0]['logged'] > 2500, q['model_note'])
    if 'bundle' in PARTS:                  # what the Offline bundle tab hands over (nothing is downloaded here)
        got = []; real = core.make_offline_bundle; core.make_offline_bundle = lambda dst, out=None, **k: got.append(out) or dst
        app.make_bundle(); spin(1); app.k_results.setChecked(True); app.make_bundle(); spin(1); app.k_results.setChecked(False); core.make_offline_bundle = real
        check('Offline bundle: your results go in only when ticked', got == [None, app.e_out.text().strip()], got)
    if 'manuals' in PARTS:
        import zipfile, re
        check('three manual buttons', len(app.b_docs) == 3, [b.text() for b in app.b_docs])
        for b, d in zip(app.b_docs, app.docs):
            k = len(opened); b.click(); f = opened[-1] if len(opened) > k else ''; ok = f.replace('\\', '/').startswith(HOME.replace('\\', '/')) and os.path.basename(f) == d['name'] and zipfile.is_zipfile(f)
            txt = re.sub('<[^>]+>', '', zipfile.ZipFile(f).read('word/document.xml').decode('utf-8')) if ok else ''
            check('button "%s" opens %s' % (b.text(), d['name']), ok and 'V1.2 BETA' in txt and 'at your own risk' in txt and 'contact@astronomy.me.uk' in txt and len(txt) > 10000, '%d characters' % len(txt))
            if A.manuals:
                a, b2 = zipfile.ZipFile(f), zipfile.ZipFile(os.path.join(A.manuals, d['name'])); check('... and it is the same as the file in the folder Manuals', a.namelist() == b2.namelist() and all(a.read(n) == b2.read(n) for n in a.namelist()), '%d parts' % len(a.namelist()))
    about = app.tabs.widget(5).findChild(QW.QPlainTextEdit).toPlainText(); check('About: version, what is new, the example and the disclaimer', 'V1.2 BETA (251226)' in about and 'V1.2 leaves out the results that showed the daily and weekly pattern of local disturbance.' in ' '.join(about.split()) and 'THE INVENTED EXAMPLE' in about and 'PERMANENT BETA' in about and 'contact@astronomy.me.uk' in about, len(about))
except BaseException:
    traceback.print_exc(); check('no crash', False, traceback.format_exc()[-1500:])
R['total_seconds'] = round(time.time() - T0); R['ok'] = all(c[1] for c in R['checks'])
json.dump(R, open(os.path.join(OUT, 'test_flowgraph.json'), 'w', encoding='utf-8'), indent=1, default=str)
say('TEST', 'OK' if R['ok'] else 'FAILED', '- %s, %s, %d checks, %d failed' % (R['flowgraph'], R['engine'], len(R['checks']), sum(not c[1] for c in R['checks'])))
tb.stop(); tb.close(); sys.stdout.flush(); os._exit(0 if R['ok'] else 1)
