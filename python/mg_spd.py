# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_spd - reads the Radio-SkyPipe .spd files of the magnetometer logger and reduces
them to one-minute statistics, with a spectrum of every 10 minutes of fast (sub-second) data.

The .spd file (Radio-SkyPipe): a header (start and end time as OLE dates, the number of channels, a note holding
the metadata such as the requested sample period), then records of one double (time, OLE date: days since
30 Dec 1899) and one double per channel (volts). At LRO: two channels from a LabJack U3 ADC (CH1, CH2), every 30 s
up to Dec 2024 and every 0.1 s (about 0.11 s in practice, Windows timer) from Aug 2025.

Each file is reduced once and kept in a cache folder (by name, size and date), so runs after the first are quick.
Per minute and channel: mean, standard deviation, minimum, maximum and the number of samples. Per 10 minutes of
fast data: the power spectrum (Welch, 0.006 - 2 Hz in 20 log-spaced bins) of each channel, left empty when the window
holds an off-scale sample or a jump.

The times are put right by mg_clock. The cache keeps the minutes as recorded, with SkyPipe's time setting
at each of them, so the choice of clock (the logging PC on UK clock time, on UTC, or the times left as recorded) can be
changed without reading the files again.
Builds on: mg_clock."""
import glob
import os
import re
import struct
import sys
import numpy as np

_THIS = 'mg_spd'      # this module's block ID


def _sib(name):
    """Another embedded module of this flowgraph, by its block ID. GNU Radio names an embedded module
    <flowgraph id>_<block id>; the Standalone engine names it <block id>. Plain .py files in one folder work too."""
    import importlib.util
    me = __name__
    pre = me[:-len(_THIS)] if me.endswith('_' + _THIS) else os.environ.get('EZG_MODULE_PREFIX', '')
    for full in ([pre + name] if pre else []) + [name]:
        if full in sys.modules:
            return sys.modules[full]
    for full in ([pre + name] if pre else []) + [name]:
        fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), full + '.py')
        if os.path.exists(fn):
            spec = importlib.util.spec_from_file_location(full, fn)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError('embedded module "%s" not found - copy that block into this flowgraph too' % name)


DEFAULT_DATA_DIR = r'D:\Radio_Astro_Data\Magnetometer'
RAIL_LOW, RAIL_HIGH = 0.08, 4.98      # volts: outside these the ADC/amplifier is at its limit (off scale)
SPEC_WIN_MIN = 10                     # minutes per spectrum
SPEC_F = np.geomspace(0.006, 2.0, 21)      # bin edges, Hz (20 bins: 0.5 s - 170 s periods)
REDUCE_VERSION = 4                    # 4: recorded minutes, with SkyPipe's time setting at each of them


def read_header(buf):
    """The header of a .spd file as a dict: start, end (OLE dates), setting (hours that SkyPipe took off the PC's
    clock), nch, data_offset, note, meta, period_ms."""
    start, end = struct.unpack_from('<dd', buf, 10)
    setting = struct.unpack_from('<h', buf, 58)[0]
    nch = struct.unpack_from('<h', buf, 150)[0]
    nlen = struct.unpack_from('<i', buf, 152)[0]
    if not (1 <= nch <= 16) or not (0 <= nlen < 1 << 20):
        raise ValueError('not a Radio-SkyPipe .spd file (channels %d, note %d bytes)' % (nch, nlen))
    note = buf[156:156 + nlen].decode('latin-1', 'replace')
    meta = {}
    for part in note.split('\xff'):
        if '\xc8' in part:
            k, v = part.split('\xc8', 1)
            meta[k.replace('MetaData_', '').strip(' :')] = v.strip()
    m = re.search(r'Requested Sample Period:\s*\xc8?(\d+)', note)
    return dict(start=start, end=end, setting=setting, nch=nch, data_offset=156 + nlen, note=note, meta=meta,
                period_ms=int(m.group(1)) if m else None)


def read_spd(path, clock=None):
    """(time in seconds since 1970 (float64), data (n x channels, volts), header) of one .spd file. clock: the logging
    PC's clock, 'uk' or 'utc' (the times come out in UTC), or 'recorded' (as they are in the file); None = mg_clock's
    CLOCK_RULE."""
    with open(path, 'rb') as fh:
        buf = fh.read()
    h = read_header(buf)
    rec = 8 * (1 + h['nch'])
    n = (len(buf) - h['data_offset']) // rec
    a = np.frombuffer(buf, dtype='<f8', count=n * (1 + h['nch']), offset=h['data_offset']).reshape(n, 1 + h['nch'])
    t = (a[:, 0] - 25569.0) * 86400.0          # OLE date -> Unix seconds
    good = np.isfinite(t) & (t > 1.2e9) & (t < 4.1e9) & np.all(np.isfinite(a[:, 1:]), 1)
    return _sib('mg_clock').skypipe_to_utc(t[good], h['setting'], clock), a[good, 1:].copy(), h


def find_files(data_dir):
    """Every .spd file under data_dir (any depth), sorted by name (names hold the UT start time)."""
    fs = glob.glob(os.path.join(data_dir, '**', '*.spd'), recursive=True)
    return sorted(fs, key=lambda f: os.path.basename(f))


def _welch(x, dt):
    """Mean periodogram of 50 %-overlapping Hann segments of about 500 s; binned into SPEC_F. Returns log10 power."""
    nseg = int(round(500.0 / dt))
    if len(x) < nseg:
        return None
    w = np.hanning(nseg)
    step = nseg // 2
    ps = []
    for k in range(0, len(x) - nseg + 1, step):
        s = x[k:k + nseg]
        s = s - np.polyval(np.polyfit(np.arange(nseg), s, 1), np.arange(nseg))
        ps.append(np.abs(np.fft.rfft(s * w)) ** 2)
    p = np.mean(ps, 0) * 2 * dt / (w ** 2).sum()
    f = np.fft.rfftfreq(nseg, dt)
    idx = np.digitize(f, SPEC_F) - 1
    out = np.full(len(SPEC_F) - 1, np.nan)
    for b in range(len(out)):
        m = idx == b
        if m.any():
            out[b] = np.log10(np.mean(p[m]) + 1e-20)
    return out


def reduce_file(path):
    """One-minute statistics and 10-minute spectra of one file (a dict of arrays). minute and spec_t are the minutes as
    recorded; set_h and spec_set_h hold SkyPipe's time setting (hours) at each of them: see with_clock."""
    t, d, h = read_spd(path, 'recorded')
    nch = d.shape[1]
    out = {'nch': nch, 'period_ms': h['period_ms'] or 0, 'setting': h['setting'], 'changed': False, 'ends': np.zeros(0),
           'ends_set_h': np.zeros(0, np.int8)}
    if len(t) == 0:
        out.update(minute=np.zeros(0, np.int64), n=np.zeros(0), stats=np.zeros((0, nch, 4)),
                   spec_t=np.zeros(0, np.int64), spec=np.zeros((0, nch, len(SPEC_F) - 1)),
                   set_h=np.zeros(0, np.int8), spec_set_h=np.zeros(0, np.int8))
        return out
    s_h, out['changed'] = _sib('mg_clock').settings_in_force(t, h['setting'])
    s_h = s_h.astype(np.int8)
    out['ends'], out['ends_set_h'] = t[[0, -1]], s_h[[0, -1]]          # the first and the last reading
    mins = np.floor(t / 60.0).astype(np.int64)
    u, first, inv = np.unique(mins, return_index=True, return_inverse=True)
    out['set_h'] = s_h[first]
    n = np.bincount(inv).astype(float)
    st = np.zeros((len(u), nch, 4))
    for c in range(nch):
        x = d[:, c]
        s, s2 = np.bincount(inv, x), np.bincount(inv, x * x)
        mn = np.full(len(u), np.inf); np.minimum.at(mn, inv, x)
        mx = np.full(len(u), -np.inf); np.maximum.at(mx, inv, x)
        m = s / n
        st[:, c] = np.column_stack([m, np.sqrt(np.maximum(s2 / n - m * m, 0)), mn, mx])
    out.update(minute=u, n=n, stats=st)
    # spectra of the fast data
    st_t, sp, ssh = [], [], []
    step = np.median(np.diff(t)) if len(t) > 10 else 99
    if step < 2.0:
        w0 = (mins // SPEC_WIN_MIN) * SPEC_WIN_MIN
        uw, iw = np.unique(w0, return_index=True)
        iw = list(iw) + [len(t)]
        for k in range(len(uw)):
            a, b = iw[k], iw[k + 1]
            if b - a < 0.8 * SPEC_WIN_MIN * 60 / step:
                continue
            tt = t[a:b]
            grid = np.arange(tt[0], tt[-1], step)
            row = np.full((nch, len(SPEC_F) - 1), np.nan)
            for c in range(nch):
                x = d[a:b, c]
                if x.min() < RAIL_LOW or x.max() > RAIL_HIGH:
                    continue
                dx = np.abs(np.diff(x))
                if dx.max() > max(0.04, 25 * np.median(dx) + 1e-4):     # a jump inside the window
                    continue
                r = _welch(np.interp(grid, tt, x), step)
                if r is not None:
                    row[c] = r
            if np.isfinite(row).any():
                st_t.append(uw[k]); sp.append(row); ssh.append(s_h[a])
    out['spec_t'] = np.array(st_t, np.int64)
    out['spec_set_h'] = np.array(ssh, np.int8)
    out['spec'] = np.array(sp).reshape(len(st_t), nch, len(SPEC_F) - 1)
    return out


def cached_reduce(path, cache_dir):
    """(the reduced file, True if it had to be read): from the cache if this very file (name, size, date) is there."""
    stt = os.stat(path)
    key = os.path.join(cache_dir, '%s_%d_%d_v%d.npz' % (os.path.basename(path)[:-4], stt.st_size, int(stt.st_mtime), REDUCE_VERSION))
    new = not os.path.exists(key)
    if new:
        r = reduce_file(path)
        tmp = key[:-4] + '.part.npz'
        np.savez_compressed(tmp, **r)
        os.replace(tmp, key)
    else:
        with np.load(key) as z:
            r = dict((k, z[k]) for k in z.files)
    for k in ('nch', 'period_ms', 'setting'):
        r[k] = int(r[k])
    r['changed'] = bool(r['changed'])
    return r, new


def with_clock(r, clock):
    """A reduced file (see reduce_file) with its times in UTC by the logging PC's clock ('uk', 'utc'), or as 'recorded':
    a copy with minute and spec_t moved, shift (the minutes added) and ends_utc."""
    add = _sib('mg_clock').minutes_to_add
    r = dict(r)
    r['shift'] = add(r['minute'] * 60.0, r['set_h'], clock)
    spec_shift = add(r['spec_t'] * 60.0, r['spec_set_h'], clock)
    r['ends_utc'] = r['ends'] + 60.0 * add(r['ends'], r['ends_set_h'], clock)
    r['minute'], r['spec_t'] = r['minute'] + r['shift'], r['spec_t'] + spec_shift
    return r


def reduce_all(data_dir, cache_dir, progress=None, clock=None, utc_from=None):
    """Reduces every file (using the cache), puts the times right and joins the files. clock: the logging PC's clock ('uk',
    'utc') or 'recorded'; utc_from ('YYYY-MM-DD'), with 'uk': the PC ran on UTC from this day on. Returns a dict:
    minute (minutes since 1970, int64, every minute from the first to the last), n (samples, 0 = no data),
    stats (minutes x channels x [mean, sd, min, max], NaN without data), shift (minutes that were added to the recorded
    time), spec_t, spec, files (list of dicts), clock (what was done to the times: see mg_clock.clock_summary) and
    clock_rows (the same, file by file)."""
    K = _sib('mg_clock')
    clock = clock or K.CLOCK_RULE
    if clock not in ('uk', 'utc', 'recorded'):
        raise ValueError("clock must be 'uk', 'utc' or 'recorded', not %r" % clock)
    utc_from = str(np.datetime64(utc_from, 'D')) if utc_from and clock == 'uk' else None
    files = find_files(data_dir)
    if not files:
        raise IOError('no .spd files found under %s' % data_dir)
    os.makedirs(cache_dir, exist_ok=True)
    parts, info, rows = [], [], []
    for i, f in enumerate(files):
        stt = os.stat(f)
        try:
            r, new = cached_reduce(f, cache_dir)
        except Exception as ex:
            if progress:
                progress('  skipped %s: %s' % (os.path.basename(f), ex))
            continue
        if new and progress:
            progress('Reduced %d of %d: %s (%d minutes)' % (i + 1, len(files), os.path.basename(f), len(r['minute'])))
        if len(r['minute']) and r['minute'].min() < 15_000_000:     # before 1998: placeholder clock
            if progress:
                progress('  skipped %s: clock not set (%s)' % (os.path.basename(f), np.datetime64(int(r['minute'][0]), 'm')))
            continue
        row = {'file': os.path.basename(f), 'minutes': int(len(r['minute'])), 'period_ms': r['period_ms'], 'first': '',
               'setting_h': r['setting']}
        if len(r['minute']):
            rule = 'utc' if utc_from and str(np.datetime64(int(round(r['ends'][0])), 's'))[:10] >= utc_from else clock
            r = with_clock(r, rule)
            sh, (e0, e1), last = r['shift'], r['ends_utc'], r['ends'][1]
            row.update(first=str(np.datetime64(int(r['minute'][0]), 'm')), clock=rule, minutes_added=int(sh[np.argmax(np.abs(sh))]),
                       minutes_added_first=int(sh[0]), minutes_added_last=int(sh[-1]),
                       last_reading_to_save_min=round((stt.st_mtime - e1) / 60.0, 2),
                       recorded_last_reading_to_save_min=round((stt.st_mtime - last) / 60.0, 2))
            rows.append(dict(file=row['file'], rule=rule, start_utc=float(e0), end_utc=float(e1), end_recorded=float(last),
                             added_min=row['minutes_added'], setting_h=r['setting'], changed=r['changed'],
                             save_check=K.clock_check(e1, stt.st_mtime), saved=stt.st_mtime))
            parts.append(r)
        info.append(row)
    if not rows:
        raise IOError('no readings found in the %d .spd files under %s' % (len(files), data_dir))
    nch = max(p['nch'] for p in parts)
    m0 = min(int(p['minute'].min()) for p in parts)
    m1 = max(int(p['minute'].max()) for p in parts)
    N = m1 - m0 + 1
    n = np.zeros(N)
    stats = np.full((N, nch, 4), np.nan)
    shift = np.zeros(N, np.int32)
    for p in parts:              # later files overwrite overlaps
        k = p['minute'] - m0
        n[k] = p['n']
        stats[k] = np.nan
        stats[k, :p['nch']] = p['stats']
        shift[k] = p['shift']
    sp_t = np.concatenate([p['spec_t'] for p in parts])
    sp = np.full((len(sp_t), nch, len(SPEC_F) - 1), np.nan)
    a = 0
    for p in parts:
        sp[a:a + len(p['spec_t']), :p['nch']] = p['spec']
        a += len(p['spec_t'])
    if len(sp_t):
        u, iu = np.unique(sp_t[::-1], return_index=True)
        iu = len(sp_t) - 1 - iu
        sp_t, sp = sp_t[iu], sp[iu]
    ck = K.clock_summary(rows, clock, utc_from)
    if progress:
        for line in ck['text']:
            progress(line)
        progress('%d files: %s to %s%s (%d minutes with data of %d), %d ten-minute spectra'
                 % (len(parts), np.datetime64(m0, 'm'), np.datetime64(m1, 'm'), '' if clock == 'recorded' else ' UTC',
                    int((n > 0).sum()), N, len(sp_t)))
    return {'minute': np.arange(m0, m1 + 1, dtype=np.int64), 'n': n, 'stats': stats, 'shift': shift, 'spec_t': sp_t, 'spec': sp,
            'spec_f': np.sqrt(SPEC_F[1:] * SPEC_F[:-1]), 'files': info, 'nch': nch, 'clock': ck, 'clock_rows': rows}


def to_datetime64(minutes):
    return np.asarray(minutes, np.int64).astype('datetime64[m]')


if __name__ == '__main__':
    d = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DATA_DIR
    R = reduce_all(d, os.path.join(os.getcwd(), 'mg_cache'), print)
