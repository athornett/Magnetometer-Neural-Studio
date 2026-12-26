# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_clean - the instrument: what state the magnetometer was in each minute, and the
continuous magnetic field rebuilt from the good minutes.

State of each minute and channel:
  0 good          in range, no jump
  1 no data       nothing was logged
  2 off scale     the output was at the limit of the amplifier or ADC (below about 0.08 V or above 4.98 V); the
                  field is unknown - it is beyond the range the sensor is set to
  3 step          the output jumped to a new level within a minute or two and stayed there (an offset change,
                  re-zeroing or disturbance of the sensor), far faster than the noise allows for a natural change
  4 spike         a jump that came straight back (interference)
Clean runs: stretches of good minutes with no step, spike or off-scale minute and no gap longer than
GAP_BRIDGE minutes, at least MIN_RUN minutes long. Within a run the minute means are the field plus a constant
offset and a slow drift of the sensor; between runs the offset is unknown (it changed at the step, or while the
output was off scale). The models therefore treat every run's offset and drift as free (unknown) numbers and use
only the shape of the field inside each run. Nothing is stitched across a step: a real change faster than about
STEP_MIN_V per minute would end a run rather than be removed.
Builds on: mg_spd."""
import os
import sys
import numpy as np

_THIS = 'mg_clean'      # this module's block ID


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


STATES = ['good', 'no data', 'off scale', 'step', 'spike']
STEP_MIN_V = 0.04        # a jump must be at least this (volts) to count as a step or spike
STEP_SIGMA = 12.0        # ... and this many times the local minute-to-minute noise
GAP_BRIDGE = 10          # minutes: a gap without data up to this does not end a run
MIN_RUN = 120            # minutes: shorter clean runs are not used
SETTINGS = {'rail_low': 0.08, 'rail_high': 4.98, 'step_min_v': STEP_MIN_V, 'step_sigma': STEP_SIGMA,
            'gap_bridge': GAP_BRIDGE}


def _block_noise(d, block=60, floor=5e-4):
    """Robust minute-to-minute noise (1.4826 x median |change|) in blocks of an hour, spread to every minute."""
    n = len(d)
    out = np.full(n, np.nan)
    for k in range(0, n, block):
        s = d[k:k + block]
        s = s[np.isfinite(s)]
        if len(s) >= 10:
            out[k:k + block] = 1.4826 * np.median(np.abs(s - np.median(s)))
    ok = np.isfinite(out)
    if ok.any():
        out = np.interp(np.arange(n), np.nonzero(ok)[0], out[ok])
    else:
        out[:] = floor
    return np.maximum(out, floor)


def channel_state(n, st, settings=None):
    """State (0-4) of every minute of one channel. n: samples per minute; st: minutes x [mean, sd, min, max]."""
    s = dict(SETTINGS, **(settings or {}))
    x, mn, mx = st[:, 0], st[:, 2], st[:, 3]
    state = np.zeros(len(x), np.int8)
    state[(n <= 0) | ~np.isfinite(x)] = 1
    off = (state == 0) & ((mn < s['rail_low']) | (mx > s['rail_high']))
    state[off] = 2
    valid = state == 0
    xv = np.where(valid, x, np.nan)
    d = np.full(len(x), np.nan)
    d[1:] = xv[1:] - xv[:-1]
    sig = _block_noise(d)
    thr = np.maximum(s['step_min_v'], s['step_sigma'] * sig)
    # a jump inside one minute shows as a large range within the minute
    inside = valid & ((mx - mn) > thr) & (n > 5)
    state[inside] = 3
    big = np.nonzero(np.abs(d) > thr)[0]
    for i in big:
        if state[i] != 0 and state[i] != 3:
            continue
        a = xv[max(0, i - 6):i - 1] if i > 1 else xv[:0]
        b = xv[i + 1:i + 6]
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        if len(a) and len(b) and abs(np.median(b) - np.median(a)) > 0.5 * abs(d[i]):
            state[i] = 3                                  # the new level stays: a step
        elif len(a) and len(b):
            state[i] = 4                                  # it came back: a spike
        else:
            state[i] = 3
    return state


def runs(state, settings=None, min_run=None):
    """Run number of every minute (-1 = not in a run) and the list of (first, last+1) of each run."""
    s = dict(SETTINGS, **(settings or {}))
    min_run = MIN_RUN if min_run is None else min_run
    n = len(state)
    run = np.full(n, -1, np.int32)
    spans = []
    i = 0
    while i < n:
        if state[i] != 0:
            i += 1
            continue
        j, last = i, i
        while j < n:
            if state[j] == 0:
                last = j
            elif state[j] != 1 or j - last > s['gap_bridge']:
                break
            j += 1
        if last + 1 - i >= min_run:
            spans.append((i, last + 1))
        i = max(j, last + 1)
    for k, (a, b) in enumerate(spans):
        seg = state[a:b] == 0
        run[a:b][seg] = k
    return run, spans


class Field(object):
    """The cleaned data: minute (minutes since 1970), x (minutes x channels, volts: minute means, NaN unless in a
    clean run), run (minutes x channels, run number or -1), spans (per channel: list of (first, last+1)),
    state (minutes x channels), raw (minute means), counts (per channel)."""
    pass


def clean(R, settings=None, progress=None):
    """States and clean runs of every channel of the reduced data R (from mg_spd.reduce_all)."""
    F = Field()
    F.minute = R['minute']
    nch = R['nch']
    N = len(F.minute)
    F.state = np.zeros((N, nch), np.int8)
    F.x = np.full((N, nch), np.nan)
    F.run = np.full((N, nch), -1, np.int32)
    F.spans = []
    F.raw = R['stats'][:, :, 0]
    F.nch = nch
    F.counts = []
    for c in range(nch):
        st = channel_state(R['n'], R['stats'][:, c], settings)
        run, spans = runs(st, settings)
        F.state[:, c], F.run[:, c] = st, run
        F.x[:, c] = np.where(run >= 0, R['stats'][:, c, 0], np.nan)
        F.spans.append(spans)
        cnt = dict((STATES[k], int((st == k).sum())) for k in range(len(STATES)))
        cnt['in_runs'] = int((run >= 0).sum())
        cnt['runs'] = len(spans)
        cnt['logged'] = int((st != 1).sum())
        F.counts.append(cnt)
        if progress:
            progress('CH%d: of %d logged minutes %d good (%.1f%%), %d off scale (%.1f%%), %d steps, %d spikes; '
                     '%d clean runs of %d+ minutes hold %d minutes (%.1f h)'
                     % (c + 1, cnt['logged'], cnt['good'], 100.0 * cnt['good'] / max(cnt['logged'], 1), cnt['off scale'],
                        100.0 * cnt['off scale'] / max(cnt['logged'], 1), cnt['step'], cnt['spike'], len(spans),
                        MIN_RUN, cnt['in_runs'], cnt['in_runs'] / 60.0))
    return F


def hour_states(F):
    """For the 3D health map: per day and hour, the share of minutes in each state and in clean runs, per channel.
    Returns day0 (days since 1970), array days x 24 x channels x 6 (good, no data, off scale, step, spike, run)."""
    m0 = int(F.minute[0])
    d0 = m0 // 1440
    pad = m0 - d0 * 1440
    N = len(F.minute)
    nd = (pad + N + 1439) // 1440
    out = np.zeros((nd, 24, F.nch, 6), np.float32)
    for c in range(F.nch):
        st = np.full(nd * 1440, 1, np.int8)
        st[pad:pad + N] = F.state[:, c]
        rn = np.full(nd * 1440, -1)
        rn[pad:pad + N] = F.run[:, c]
        st = st.reshape(nd, 24, 60)
        rn = rn.reshape(nd, 24, 60)
        for k in range(5):
            out[:, :, c, k] = (st == k).mean(2)
        out[:, :, c, 5] = (rn >= 0).mean(2)
    return d0, out


def stitched(x, state, settings=None):
    """For display and the daily curve: the field (volts, relative) of one channel with every step's jump taken
    out (the change across a step minute set to zero) and short gaps bridged; an off-scale stretch or a gap
    longer than GAP_BRIDGE starts a new segment (level 0). Returns (field, segment number, -1 = none)."""
    s = dict(SETTINGS, **(settings or {}))
    n = len(x)
    f = np.full(n, np.nan)
    seg = np.full(n, -1, np.int32)
    idx = np.nonzero((state == 0) | (state == 3))[0]
    level, cur, nseg, prev = 0.0, -1, 0, None
    for i in idx:
        if prev is None or i - prev > s['gap_bridge'] + 1 or (state[prev + 1:i] == 2).any():
            cur, level = nseg, 0.0
            nseg += 1
        elif not (state[i] == 3 or state[prev] == 3 or (state[prev + 1:i] == 3).any()):
            level += x[i] - x[prev]
        if state[i] == 0:
            f[i] = level
            seg[i] = cur
        prev = i
    return f, seg


def day_runs(F, c, min_cover=0.8):
    """Full days of the stitched field of channel c: [(minutes since 1970, values)] for every UT day on which one
    stitched segment covers at least min_cover of the day."""
    x = F.raw[:, c]
    f, seg = stitched(x, F.state[:, c])
    m0 = int(F.minute[0])
    pad = m0 % 1440
    N = len(f)
    nd = (pad + N + 1439) // 1440
    ff = np.full(nd * 1440, np.nan); ff[pad:pad + N] = f
    ss = np.full(nd * 1440, -1); ss[pad:pad + N] = seg
    out = []
    for d in range(nd):
        y, s = ff[d * 1440:(d + 1) * 1440], ss[d * 1440:(d + 1) * 1440]
        ok = np.isfinite(y)
        if ok.mean() < min_cover:
            continue
        u, cn = np.unique(s[ok], return_counts=True)
        if cn.max() < min_cover * 1440:
            continue
        m = ok & (s == u[np.argmax(cn)])
        out.append(((m0 - pad) + d * 1440 + np.nonzero(m)[0], y[m]))
    return out
