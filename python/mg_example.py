# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_example - the invented example: recordings made up by the program, to try it out.

None of it was measured. The "place" is an imaginary workshop, open on three days of the week, with a machine that runs in
the morning and in the afternoon. The pattern, the levels and the dates were made up; they say nothing about any real
place. The files are written in the format of Radio-SkyPipe and marked INVENTED EXAMPLE in their names and headers, and
the program labels everything it makes from them.

What is hidden in them, so that you can see whether the program finds it:
  the clock      the PC follows UK clock time and SkyPipe's time setting stays at 1 hour, so the winter files are an hour slow
  the sensor     channel 1 is stuck at the top limit for two weeks, channel 2 at the bottom limit for eleven days, and three
                 days are missing
  the workshop   sudden jumps and noise while it is open: see work()
  the field      a smooth daily curve on both channels (CURVE), slow drifts, and pulsations with periods of 20 s and 75 s on
                 some mornings
The numbers come from a fixed seed, so everybody gets the same recordings.
Also usable from the command line:  python mg_example.py <empty folder>
Builds on: mg_clock."""
import calendar
import datetime as dt
import os
import struct
import sys
import numpy as np

_THIS = 'mg_example'      # this module's block ID


def _sib(name):
    """Another embedded module of this flowgraph, by its block ID (see mg_spd)."""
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


EXAMPLE_MARK = 'INVENTED EXAMPLE'
EXAMPLE_NOTE = 'INVENTED_EXAMPLE_READ_ME.txt'
EXAMPLE_VERSION = 'invented example 1 (251226)'
EXAMPLE_START = (2018, 1, 1)          # a Monday
EXAMPLE_DAYS = 105
FAST_FROM = 66                        # from this day on a reading every 0.55 s, before it every 30 s
MISSING = (24, 25, 26)                # days without a file
STUCK = ((33, 47), (52, 63))          # channel 1 at the top limit, channel 2 at the bottom: first day, day after the last
OPEN_DAYS = (1, 2, 3)                 # Tuesday, Wednesday, Thursday
WORK_HOURS = {9: 0.3, 10: 1.0, 11: 0.8, 12: 0.1, 13: 0.2, 14: 0.8, 15: 0.9, 16: 0.3}      # share of the machine's full use
EVENTS = (0.15, 5.0)                  # disturbances an hour: with the workshop closed, and more at full use
CURVE = (0.10, 0.13)                  # volts from the lowest to the highest point of the daily curve of channels 1 and 2
LEVEL = (2.6, 1.7)                    # volts
ADC = 5.0 / 2048


def work(hour):
    """How hard the imaginary workshop works (0-1) in each hour (whole hours since 1970, UK clock time)."""
    hour = np.asarray(hour, np.int64)
    table = np.array([WORK_HOURS.get(h, 0.0) for h in range(24)])
    return table[hour % 24] * np.isin((hour // 24 + 3) % 7, OPEN_DAYS)


def _normal(rng, n):
    """n normal numbers from plain uniform ones, so that every version of numpy gives the same."""
    return np.sqrt(-2 * np.log(1 - rng.random(n))) * np.cos(2 * np.pi * rng.random(n))


def _events(rng, t0, t1, busy):
    """Disturbances between t0 and t1 (Unix seconds): (start, end, volts on channel 1, volts on channel 2). Half of them come
    straight back (45 s), half last 5 to 40 minutes."""
    m = np.arange(t0, t1, 60.0)
    uk = ((m + _sib('mg_clock').uk_offset_utc(m)) // 3600).astype(np.int64)
    rate = EVENTS[0] + EVENTS[1] * work(uk) * busy[((m - t0) // 86400).astype(int)]
    hit = m[rng.random(len(m)) < rate / 60.0]
    u = rng.random((len(hit), 6))
    start = hit + 60 * u[:, 0]
    long = u[:, 1] < 0.5
    size = (0.07 + 0.30 * u[:, 3] ** 2) * np.where(u[:, 4] < 0.5, -1, 1)
    return start, start + np.where(long, 300 + 2100 * u[:, 2], 45.0), size, size * (0.5 + 0.9 * u[:, 5])


def _sun(t, day_size):
    """The invented daily curve of both channels: channel 1 dips near local noon, channel 2 swings one way and then the other."""
    h = (t / 3600.0) % 24 - 12
    return -CURVE[0] * day_size * np.exp(-(h / 2.7) ** 2), CURVE[1] * day_size * 0.5 * (h / 2.4) * np.exp(0.5 - (h / 2.4) ** 2 / 2)


def _write(fn, t, x, saved, step):
    """One Radio-SkyPipe .spd file: t as SkyPipe writes the times (Unix seconds), x (readings, channels) in volts."""
    note = ('%s: made up by Magnetometer Neural Studio, not measured\r\n*[[*MetaData_Requested Sample Period: \xc8%d*]]*' % (EXAMPLE_MARK, round(1000 * step))).encode('latin-1')
    head = bytearray(156)
    head[0:10] = b'0207340000'
    ole = t / 86400.0 + 25569.0
    struct.pack_into('<dd', head, 10, ole[0], ole[-1])
    struct.pack_into('<h', head, 58, 1)
    for at, size, text in ((60, 10, b'INVENTED'), (70, 20, b'made by the program'), (90, 20, b'INVENTED EXAMPLE'), (110, 40, b'not a real place')):
        head[at:at + size] = text.ljust(size)
    struct.pack_into('<h', head, 150, x.shape[1])
    struct.pack_into('<i', head, 152, len(note))
    with open(fn, 'wb') as fh:
        fh.write(bytes(head) + note + np.column_stack([ole, x]).astype('<f8').tobytes())
    os.utime(fn, (saved, saved))


def is_example(names):
    """True if any of these recordings (names of files) is one of the invented example."""
    return any(EXAMPLE_MARK.replace(' ', '_') in os.path.basename(n) for n in names)


def make_example(folder, progress=None):
    """Writes the invented recordings (about 150 MB) into folder, unless they are there already. The folder must be new or
    empty, or hold them already. Returns the folder."""
    note = os.path.join(folder, EXAMPLE_NOTE)
    if os.path.exists(note):
        with open(note, encoding='utf-8') as fh:
            if EXAMPLE_VERSION in fh.read():
                return folder
        raise IOError('%s holds another version of the invented example: choose another folder, or delete that one' % folder)
    if os.path.isdir(folder):
        mine = [f for f in os.listdir(folder) if EXAMPLE_MARK.replace(' ', '_') in f and f.endswith('.spd')]      # left from a run that was stopped
        if len(mine) < len(os.listdir(folder)):
            raise IOError('%s holds other files: the invented example needs a folder of its own' % folder)
    os.makedirs(folder, exist_ok=True)
    if progress:
        progress('Making the invented example (recordings that were never measured) in %s' % folder)
    K = _sib('mg_clock')
    rng = np.random.Generator(np.random.PCG64(20180101))
    t0 = float(calendar.timegm(EXAMPLE_START + (0, 0, 0)))
    nd = EXAMPLE_DAYS + 2
    week = 0.5 + rng.random(nd // 7 + 2)
    busy = week[np.arange(nd) // 7] * (0.6 + 0.8 * rng.random(nd))
    a, b, v1, v2 = _events(rng, t0, t0 + nd * 86400, busy)
    size = 0.7 + 0.6 * rng.random(nd)
    ph = 2 * np.pi * rng.random((2, 6))
    periods = 3600 * np.array([5.1, 7.3, 11.7, 31.0, 77.0, 190.0])
    amps = np.array([0.006, 0.007, 0.010, 0.03, 0.05, 0.08])
    puls = rng.random((nd, 4))
    for d in range(EXAMPLE_DAYS):
        if d in MISSING:
            continue
        step = 0.55 if d >= FAST_FROM else 30.0
        u = t0 + 86400.0 * d + 0.2 + np.arange(int(26 * 3600 / step)) * step          # true time (UTC)
        f = u + K.uk_offset_utc(u) - 3600.0                                            # the PC's clock less SkyPipe's 1 hour
        u, f = (q[(f >= t0 + 86400.0 * d) & (f < t0 + 86400.0 * (d + 1))] for q in (u, f))
        day = ((u - t0) // 86400).astype(int)
        hour = (u - t0) % 86400 / 3600.0
        uk = ((u + K.uk_offset_utc(u)) // 3600).astype(np.int64)
        curve = _sun(u, size[day])
        sd = 0.003 * (1 + 1.6 * work(uk) * busy[day])
        p = puls[day]
        on = (p[:, 0] < 0.6) * np.exp(-((hour - 5 - 4 * p[:, 1]) / 1.2) ** 2)          # a morning with pulsations
        wave = on * (0.010 * np.sin(2 * np.pi * u / 75.0 + 6 * p[:, 2]) + 0.006 * np.sin(2 * np.pi * u / 20.0 + 6 * p[:, 3]))
        x = np.zeros((len(u), 2))
        for c in range(2):
            y = LEVEL[c] + curve[c] + wave * (1.0 if c == 0 else 0.6) + sd * _normal(rng, len(u))
            for k in range(6):
                y += amps[k] * np.sin(2 * np.pi * u / periods[k] + ph[c, k])
            for i in np.nonzero((b > u[0]) & (a < u[-1]))[0]:
                y[np.searchsorted(u, a[i]):np.searchsorted(u, b[i])] += (v1, v2)[c][i]
            if STUCK[c][0] <= d < STUCK[c][1]:
                y += 4.0 if c == 0 else -4.0
            x[:, c] = np.round(np.clip(y, 0.012, 5.0) / ADC) * ADC
        stamp = (dt.date(*EXAMPLE_START) + dt.timedelta(days=d)).strftime('%y%m%d')
        t = int(f[0]) % 86400
        _write(os.path.join(folder, 'UT%s%02d%02d%02d_%s.spd' % (stamp, t // 3600, t // 60 % 60, t % 60, EXAMPLE_MARK.replace(' ', '_'))), f, x, u[-1] + 12, step)
        if progress and (d + 1) % 15 == 0:
            progress('  %d of %d days written' % (d + 1, EXAMPLE_DAYS))
    with open(note, 'w', encoding='utf-8') as fh:
        fh.write('INVENTED EXAMPLE - %s\n\nThese recordings were made up by Magnetometer Neural Studio so that you can try the program. Nothing in them was\n'
                 'measured: the place (an imaginary workshop), its pattern, the levels and the dates are invented and say nothing\n'
                 'about any real place. You may delete this folder at any time; the program makes it again when it is needed.\n' % EXAMPLE_VERSION)
    return folder


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    print(make_example(sys.argv[1], print))
