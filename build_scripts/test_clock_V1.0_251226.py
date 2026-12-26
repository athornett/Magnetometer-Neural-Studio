# The clock rule on made-up recordings whose true times are known: SkyPipe is imitated (PC clock less the time setting; it
# writes nothing until its clock has passed the last time written), the files are written and read by the program's own reader. V1.0_251226
import os, sys, struct, tempfile, shutil
sys.dont_write_bytecode = True
import datetime as dt, zoneinfo
import numpy as np
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(W, 'blocks')); sys.path.insert(0, W)
import mg_spd as S, mg_clock as K, spd_reader
UK = zoneinfo.ZoneInfo('Europe/London'); BASE = tempfile.mkdtemp(prefix='mg_clock_'); fails = []
def check(name, ok, detail=''):
    print('%s  %s %s' % ('OK  ' if ok else 'FAIL', name, detail)); fails.append(name) if not ok else None
def off(u):          # the UK offset from Python's own time-zone data, not from the program
    return np.array([dt.datetime.fromtimestamp(float(x), UK).utcoffset().total_seconds() for x in u])
def record(name, start, hours, pc, setting, step=2.0, change=None, saved=True):
    """one made-up recording: start (UTC), length, the PC's clock ('uk' or 'utc'), SkyPipe's setting; change = (hour, new setting)"""
    t0 = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc).timestamp() + 0.3; utc = t0 + np.arange(int(hours * 3600 / step)) * step
    q = 60 * np.floor(utc / 60); u, i = np.unique(q, return_inverse=True)
    wall = utc + (off(u)[i] if pc == 'uk' else 0); s = np.full(len(utc), float(setting))
    if change: s[utc >= t0 + change[0] * 3600] = change[1]
    f = wall - s * 3600; keep = f > np.r_[-np.inf, np.maximum.accumulate(f)[:-1]]        # nothing until the clock has passed the last time
    utc, f, last = utc[keep], f[keep], int(s[-1])
    x = 2.0 + 0.5 * np.sin(2 * np.pi * utc / 86400); d = os.path.join(BASE, name); os.makedirs(d, exist_ok=True)
    ole = f / 86400 + 25569; head = bytearray(156); head[:10] = b'0207340000'; note = b'Test\r\n*[[*MetaData_Requested Sample Period: \xc82000*]]*'
    struct.pack_into('<dd', head, 10, ole[0], ole[-1]); struct.pack_into('<h', head, 58, last); struct.pack_into('<h', head, 150, 2); struct.pack_into('<i', head, 152, len(note))
    fn = os.path.join(d, 'UT%s_TEST.spd' % dt.datetime.fromtimestamp(f[0], dt.timezone.utc).strftime('%y%m%d%H%M%S'))
    open(fn, 'wb').write(bytes(head) + note + np.column_stack([ole, x, utc / 1e9]).astype('<f8').tobytes())
    if saved: os.utime(fn, (utc[-1] + 1, utc[-1] + 1))
    return fn, utc
# --- 1. single recordings: every reading must come back to its true time
cases = [('UK PC, setting 1, summer', '2026-07-01', 24, 'uk', 1, None, 0), ('UK PC, setting 1, winter', '2027-01-10', 24, 'uk', 1, None, 60),
         ('UK PC, setting 0, winter', '2027-01-10', 24, 'uk', 0, None, 0), ('UK PC, setting 0, summer', '2026-07-01', 24, 'uk', 0, None, -60),
         ('UK PC, clocks go back 25 Oct 2026', '2026-10-25', 24, 'uk', 1, None, 60), ('UK PC, clocks go forward 28 Mar 2027', '2027-03-28', 24, 'uk', 1, None, 60),
         ('UK PC, clocks go back 31 Oct 2027', '2027-10-31', 24, 'uk', 1, None, 60), ('UK PC, clocks go forward 26 Mar 2028', '2028-03-26', 24, 'uk', 1, None, 60),
         ('UK PC, setting changed from 1 to 0 at 10:00 in winter', '2027-01-12', 24, 'uk', 1, (10, 0), 60),
         ('UTC PC, setting 0, winter', '2027-01-10', 24, 'utc', 0, None, 0), ('UTC PC, setting 0, 28 Mar 2027', '2027-03-28', 24, 'utc', 0, None, 0),
         ('UTC PC, setting 0, 25 Oct 2026', '2026-10-25', 24, 'utc', 0, None, 0), ('UTC PC, setting 1, summer', '2026-07-01', 24, 'utc', 1, None, 60), ('UTC PC, setting 1, 28 Mar 2027', '2027-03-28', 24, 'utc', 1, None, 60)]
for i, (name, start, h, pc, setting, change, most) in enumerate(cases):
    fn, utc = record('one%d' % i, start, h, pc, setting, change=change)
    t, x, hd = S.read_spd(fn, pc); r = S.with_clock(S.reduce_file(fn), pc); tr = np.unique(np.floor((utc + 1e-3) / 60).astype(np.int64))
    m = (r['minute'] == tr).all() if len(tr) == len(r['minute']) else False
    lv = np.array([np.mean(x[np.floor((utc + 1e-3) / 60) == q, 0]) for q in tr[[0, 30, 90, 700, -1]]]); g = r['stats'][:, 0, 0][[0, 30, 90, 700, -1]] if m else lv + 9
    t2 = (spd_reader.read_spd(fn, pc)[0].astype('datetime64[ms]').astype(np.int64)) / 1e3
    check(name, np.abs(t - utc).max() < 0.01 and m and np.abs(lv - g).max() < 1e-3 and np.abs(t2 - utc).max() < 0.01 and int(np.abs(r['shift']).max()) == abs(most) and abs(r['ends_utc'] - utc[[0, -1]]).max() < 0.01,
          '(largest error %.3f s, %d minutes, up to %+d minutes added)' % (np.abs(t - utc).max(), len(r['minute']), r['shift'][np.argmax(np.abs(r['shift']))]))
    q = S.with_clock(S.reduce_file(fn), 'recorded'); f = S.read_spd(fn, 'recorded')[0]
    check('   left as recorded: no minute changed or lost', np.array_equal(q['minute'], np.unique(np.floor(f / 60).astype(np.int64))) and not q['shift'].any() and q['n'].sum() == len(f))
# --- 1b. a known limit: a setting RAISED while recording leaves no jump in the file, only a hole of an hour
fn, utc = record('raised', '2026-06-12', 24, 'uk', 0, change=(15, 1)); t = S.read_spd(fn, 'uk')[0]; e = np.round(np.abs(t - utc) / 3600)
check('KNOWN LIMIT: setting raised from 0 to 1 at 15:00: the part after it is right, the 15 hours before it are an hour out', (e[utc >= utc[0] + 16 * 3600 - 1] == 0).all() and (e[utc < utc[0] + 15 * 3600 - 1] == 1).all())
# --- 2. a folder: the PC was changed to UTC on 1 March 2027, SkyPipe's setting left at 1
d = os.path.join(BASE, 'folder'); truth = []
for day, pc in (('2027-02-26', 'uk'), ('2027-02-27', 'uk'), ('2027-02-28', 'uk'), ('2027-03-01', 'utc'), ('2027-03-28', 'utc'), ('2027-06-05', 'utc')):
    fn, utc = record('folder', day, 24, pc, 1); truth.append(utc)
true = np.unique(np.floor((np.concatenate(truth) + 1e-3) / 60).astype(np.int64))
def folder(clock, utc_from=None):
    R = S.reduce_all(d, os.path.join(BASE, 'cache'), None, clock, utc_from); return R, R['minute'][R['n'] > 0], R['clock']
R, got, ck = folder('uk', '2027-03-01'); check('PC changed to UTC on 1 March: all six files right', np.array_equal(got, true) and ck['save_time_agrees'] == 6 and ck['save_time_hours_out'] == 0, ck['text'])
R, got, ck = folder('uk'); check('... and if the change is not given, the summer file is reported as slow', ck['save_time_hours_out'] == 2 and any('WARNING' in l for l in ck['text']) and any('If the PC ran on UTC then' in l for l in ck['text']), ck['text'][-3:])
R, got, ck = folder('utc'); check('... taken as UTC throughout: right, as in winter UK clock time is UTC', np.array_equal(got, true) and ck['save_time_agrees'] == 6)
R, got, ck = folder('recorded'); check('... left as recorded: all six reported as an hour slow, none changed', ck['files_put_right'] == 0 and ck['save_time_hours_out'] == 6, ck['text'][-2:])
# --- 3. copied files (no original save time) and a header number that cannot be a time setting
fn, utc = record('copied', '2027-01-10', 24, 'uk', 1, saved=False); R = S.reduce_all(os.path.join(BASE, 'copied'), os.path.join(BASE, 'cache2'), None)
check('a copied file: put right, and said to have no save time to check', R['clock']['no_save_time'] == 1 and R['clock']['files_put_right'] == 1, R['clock']['text'][-1])
t = np.arange(0, 86400, 2.0) + 1.7e9; check('a header number beyond 14 hours counts as 0', np.array_equal(K.skypipe_to_utc(t, 4608, 'utc'), t))
# --- 4. the UK clock changes of 1996-2060 against Python's time-zone data
g = np.arange(dt.datetime(1996, 1, 1, tzinfo=dt.timezone.utc).timestamp(), dt.datetime(2037, 12, 31, tzinfo=dt.timezone.utc).timestamp(), 6 * 3600.0) + 1800
check('UK clock changes 1996-2037 agree with Python\'s time-zone data (every 6 hours)', np.array_equal(K.uk_offset_utc(g), off(g)), '%d times' % len(g))
shutil.rmtree(BASE); print('RESULT:', 'all %s passed' % 'checks' if not fails else 'FAILED: %s' % fails)
