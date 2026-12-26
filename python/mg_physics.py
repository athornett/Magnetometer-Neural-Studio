# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_physics - the physics model: the solar-quiet (Sq) daily variation.

On the dayside the Sun heats and ionises the upper atmosphere; tides drive the ionosphere (the E layer, about
110 km up) across the Earth's field, and the currents this dynamo makes - two large vortices, one in each
hemisphere, fixed under the Sun - pull the field at the ground through a smooth daily curve that repeats with
local time. Lichfield (about 53 N) lies north of the northern vortex's centre, so the horizontal field H dips to a
minimum near local noon, and the declination D swings east in the morning and west in the afternoon. The curve is
strongest in summer (more sunlight, more ionisation) and weakest in winter.
Model, for each channel:  Sq(LT) = sum over k = 1..4 of a_k cos(k LT) + b_k sin(k LT), LT = local solar time
(UT + longitude/15). SEASONAL = True adds amplitudes that change with the day of the year (only worth it with
data from most of a year). It is fitted by least squares (with a little ridge) to the clean runs (mg_clean), with
every run's own offset and drift (a straight line) fitted at the same time, so neither the sensor's offset
changes nor its slow drift enter the curve.
Builds on: mg_clean (the days)."""
import math
import os
import sys
import numpy as np

_THIS = 'mg_physics'      # this module's block ID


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


# The site to the nearest whole degree, so that a public copy does not give an exact position. Only the longitude is used
# (local solar time); a whole degree is 4 minutes. For your own site put your own figures here (east is +).
SITE = {'name': 'Lichfield Radio Observatory', 'lat': 53.0, 'lon': -2.0}
HARMONICS = 4
RIDGE = 1e-4
SEASONAL = False


def basis(minute, lon=None):
    """Design matrix of the Sq model for times given in minutes since 1970: columns = harmonics x (1, cos, sin of
    the season)."""
    lon = SITE['lon'] if lon is None else lon
    minute = np.asarray(minute, float)
    lt = ((minute / 1440.0) % 1.0 + lon / 360.0) * 2 * math.pi
    doy = ((minute / 1440.0) - 10957.0) % 365.2422 / 365.2422 * 2 * math.pi     # from 1 Jan 2000
    seas = [np.ones_like(lt), np.cos(doy), np.sin(doy)] if SEASONAL else [np.ones_like(lt)]
    cols = []
    for k in range(1, HARMONICS + 1):
        for trig in (np.cos(k * lt), np.sin(k * lt)):
            for s in seas:
                cols.append(trig * s)
    return np.column_stack(cols)


def run_list(F, c):
    """(minutes since 1970, values) of every clean run of channel c (NaN minutes dropped)."""
    out = []
    for a, b in F.spans[c]:
        x = F.x[a:b, c]
        ok = np.isfinite(x)
        out.append((F.minute[a:b][ok], x[ok]))
    return out


def project_line(v, t):
    """v (n or n x p) with its least-squares straight line in t removed (column by column)."""
    A = np.column_stack([np.ones(len(t)), (t - t.mean()) / max(np.ptp(t), 1.0)])
    Q, _ = np.linalg.qr(A)
    return v - Q @ (Q.T @ v)


def fit(runs, lon=None):
    """Fits the Sq coefficients to [(minutes, values)] of clean runs, each run with its own offset and drift."""
    X, y = [], []
    for t, v in runs:
        X.append(project_line(basis(t, lon), t)); y.append(project_line(v, t))
    X, y = np.vstack(X), np.concatenate(y)
    p = X.shape[1]
    sc = np.sqrt((X ** 2).mean(0)) + 1e-12
    Xs = X / sc
    coef = np.linalg.solve(Xs.T @ Xs + RIDGE * len(y) * np.eye(p), Xs.T @ y) / sc
    return coef.tolist()


def sq(coef, minute, lon=None):
    """The Sq curve (volts) at the given minutes (mean level zero)."""
    return basis(minute, lon) @ np.asarray(coef)


def explained(coef, runs, lon=None, extra=None):
    """Share of the variance inside the runs (after each run's own line) that the model explains. extra: optional
    list of further model values per run (the network's correction) added to the Sq curve."""
    res = tot = 0.0
    for i, (t, v) in enumerate(runs):
        r = project_line(v, t)
        m = sq(coef, t, lon) + (extra[i] if extra is not None else 0)
        e = project_line(v - m, t)
        res += float(e @ e); tot += float(r @ r)
    return 1 - res / max(tot, 1e-18)


def curve(coef, lon=None, step=5):
    """The Sq curve over one day of local time: (LT hours, volts)."""
    lon = SITE['lon'] if lon is None else lon
    lt = np.arange(0, 1440, step)
    ut = (lt - lon * 4.0) % 1440 + 20000 * 1440         # any day: no seasonal terms
    return lt / 60.0, sq(coef, ut, lon)


def amplitude(coef, lon=None):
    """Peak-to-peak of the Sq curve (volts)."""
    return float(np.ptp(curve(coef, lon)[1]))


def daily_curve(days, lon=None, n_boot=200, seed=1):
    """The daily variation from whole days [(minutes, values)] (each day's own straight line removed): the mean
    curve by local time in 30-minute bins with a bootstrap (over days) standard error, the Sq fit and how well the
    Sq fit predicts days left out of it (leave-one-day-out share of variance explained)."""
    lon = SITE['lon'] if lon is None else lon
    out = {'days': len(days)}
    if len(days) < 3:
        out['note'] = 'fewer than 3 whole days in range: no daily curve'
        return out
    nb = 48
    prof = np.full((len(days), nb), np.nan)
    dates = []
    for i, (t, v) in enumerate(days):
        r = project_line(v, t)
        lt = (((t % 1440) + lon * 4.0) % 1440) // 30
        s = np.bincount(lt.astype(int), r, nb)
        n = np.bincount(lt.astype(int), None, nb)
        with np.errstate(invalid='ignore'):
            prof[i] = np.where(n > 5, s / np.maximum(n, 1), np.nan)
        dates.append(str(np.datetime64(int(t[0]), 'm'))[:10])
    rng = np.random.default_rng(seed)
    mean = np.nanmean(prof, 0)
    boots = np.array([np.nanmean(prof[rng.integers(0, len(days), len(days))], 0) for _ in range(n_boot)])
    se = np.nanstd(boots, 0)
    num = den = 0.0
    for k in range(len(days)):
        co = fit([d for j, d in enumerate(days) if j != k], lon)
        t, v = days[k]
        r = project_line(v, t)
        e = project_line(v - sq(co, t, lon), t)
        num += float(e @ e); den += float(r @ r)
    co = fit(days, lon)
    lt, cv = curve(co, lon, 30)
    out.update({'dates': dates, 'lt_hours': ((np.arange(nb) + 0.5) / 2).tolist(), 'mean_V': mean.tolist(),
                'se_V': se.tolist(), 'per_day_V': prof.tolist(), 'sq_coef': list(co), 'sq_V': cv.tolist(),
                'sq_amplitude_V': float(np.ptp(cv)), 'explained_in_sample': float(explained(co, days, lon)),
                'explained_left_out_days': float(1 - num / max(den, 1e-18))})
    return out
