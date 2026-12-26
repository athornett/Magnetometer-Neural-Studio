# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_viewer - writes the interactive 3D model (a folder with index.html, data.js and
lib/ - three.js r128 and OrbitControls) and opens it in the web browser. The folder works with no internet when
lib/ holds the two library files (the program carries them, or fetches them once); otherwise the page loads them
from the internet. Views: Instrument health, Field landscape, Local activity (the network), Pulsation
spectrogram, Daily curve.
Builds on: mg_clock, mg_clean, mg_physics (the station's name), mg_network, mg_example (its label)."""
import json
import os
import shutil
import sys
import webbrowser
import numpy as np

_THIS = 'mg_viewer'      # this module's block ID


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


LIBS = {
    'three.min.js': ('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js',),
    'OrbitControls.js': ('https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js',),
}
INSTRUMENT = 'UKRAA magnetometer, LabJack U3 logger (Radio-SkyPipe)'
CREDIT = ('Magnetometer Neural Studio V1.3 BETA (261226) - Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI '
          '(Anthropic). Free software, GNU AGPL-3.0. Volts as logged: no calibration to nT is applied.')


def _q(a, scale=1.0, nd=0):
    """List with NaN as null, scaled and rounded."""
    out = []
    for x in np.asarray(a, float).ravel():
        out.append(None if not np.isfinite(x) else (round(float(x) * scale, nd) if nd else int(round(float(x) * scale))))
    return out


def adc_step(R, c):
    """The ADC's smallest step (volts), from the minute minima."""
    u = np.unique(np.round(R['stats'][:, c, 2][np.isfinite(R['stats'][:, c, 2])], 6))
    d = np.diff(u)
    d = d[(d > 1e-4) & (d < 0.05)]
    if not len(d):
        return float('nan')
    v, cnt = np.unique(np.round(d, 4), return_counts=True)
    return float(v[np.argmax(cnt)])


def quiet_noise(R, F, c):
    """The noise with little disturbance about: the median within-minute standard deviation (volts) of good minutes of fast
    data in the quietest four hours of the day, whichever they are (UK clock time, at least 200 minutes)."""
    hr = ((F.minute + _sib('mg_clock').uk_offset_utc(F.minute * 60.0) / 60.0) // 60) % 24
    use = (F.state[:, c] == 0) & (R['n'] > 100) & np.isfinite(R['stats'][:, c, 1])
    sd = R['stats'][:, c, 1]
    four = [use & ((hr - h) % 24 < 4) for h in range(24)]
    return float(min([np.median(sd[m]) for m in four if m.sum() >= 200], default=np.nan))


def health_codes(F):
    """Per channel, nd x 24 codes: -1 nothing logged; 10 x state + round(9 x good share); states 0 in range,
    2 off scale high, 5 off scale low, 3 in range with steps/spikes."""
    C = _sib('mg_clean')
    d0, hs = C.hour_states(F)
    nd = hs.shape[0]
    m0 = int(F.minute[0])
    pad = m0 - d0 * 1440
    out = []
    for c in range(F.nch):
        raw = np.full(nd * 1440, np.nan)
        raw[pad:pad + len(F.minute)] = F.raw[:, c]
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            lvl = np.nanmean(raw.reshape(nd, 24, 60), 2)
        codes = np.full((nd, 24), -1, int)
        s = hs[:, :, c, :]
        logged = s[:, :, 1] < 0.999
        g = np.round(9 * s[:, :, 0] / np.maximum(1 - s[:, :, 1], 1e-9)).astype(int)
        off = logged & (s[:, :, 2] >= 0.5)
        codes[off & (lvl > 2.5)] = 20
        codes[off & ~(lvl > 2.5)] = 50
        jumpy = logged & ~off & ((s[:, :, 3] + s[:, :, 4]) * 60 >= 2)
        codes[jumpy] = 30 + g[jumpy]
        ok = logged & ~off & ~jumpy
        codes[ok] = g[ok]
        out.append(codes.ravel().tolist())
    return {'d0': int(d0), 'nd': int(nd), 'ch': out}


def field_grid(F, nb=48):
    m0 = int(F.minute[0])
    d0 = m0 // 1440
    pad = m0 - d0 * 1440
    nd = (pad + len(F.minute) + 1439) // 1440
    k = 1440 // nb
    out = []
    for c in range(F.nch):
        raw = np.full(nd * 1440, np.nan)
        raw[pad:pad + len(F.minute)] = F.raw[:, c]
        r = raw.reshape(nd * nb, k)
        n = np.isfinite(r).sum(1)
        with np.errstate(invalid='ignore'):
            v = np.where(n >= k // 3, np.nanmean(np.where(np.isfinite(r), r, 0), 1) * k / np.maximum(n, 1), np.nan)
        out.append(_q(v, 1000))
    return {'d0': int(d0), 'nd': int(nd), 'nb': nb, 'ch': out}


def spec_grid(R, nch):
    t, P = R['spec_t'], R['spec']
    f = R['spec_f']
    if not len(t):
        return {'f': [float(x) for x in f], 'lo': 0, 'hi': 1, 'ch': [None] * nch}
    hrs = t // 60
    lo, hi = np.nanpercentile(P, 2), np.nanpercentile(P, 99.5)
    out = []
    for c in range(nch):
        ok = np.isfinite(P[:, c, 0])
        u = np.unique(hrs[ok])
        rows = []
        for h in u:
            m = ok & (hrs == h)
            rows.append(np.nanmean(P[m, c], 0))
        if not rows:
            out.append(None)
            continue
        out.append({'n': len(u), 't': [int(x) for x in u], 'p': _q(np.array(rows), 100)})
    return {'f': [round(float(x), 5) for x in f], 'lo': round(float(lo), 3), 'hi': round(float(hi), 3), 'ch': out}


def daily_json(dc):
    if 'mean_V' not in dc:
        return {'days': dc.get('days', 0)}
    mv = lambda a: _q(np.asarray(a, float), 1000, 1)
    return {'days': dc['days'], 'dates': dc['dates'], 'lt': dc['lt_hours'], 'per_day_mV': [mv(r) for r in dc['per_day_V']],
            'mean_mV': mv(dc['mean_V']), 'se_mV': mv(dc['se_V']), 'sq_mV': mv(dc['sq_V']),
            'explained_left_out': round(dc['explained_left_out_days'], 4), 'explained_in_sample': round(dc['explained_in_sample'], 4),
            'sq_amplitude_mV': round(1000 * dc['sq_amplitude_V'], 1)}


def build_data(R, F, H, model, daily):
    """Everything the page needs, as one dict."""
    C, N = _sib('mg_clean'), _sib('mg_network')
    act = []
    for c in range(F.nch):
        if (H.ch == c).any():
            net, obs, noise = N.activity_grid(model, H, c)
            act.append({'net': [[round(float(x), 2) for x in r] for r in net] if model else None,
                        'obs': [[None if not np.isfinite(x) else round(float(x), 2) for x in r] for r in obs],
                        'noise_mV': [[round(float(x) * 1000, 2) for x in r] for r in noise] if model else None})
        else:
            act.append(None)
    prof = []                                       # by UK clock time
    P = N.predict(model, H) if model else None
    r2 = lambda v: [round(x, 2) for x in v]
    for c in range(F.nch):
        ph, pw = N.activity_profile(H, c)
        prof.append({'hour': r2(ph), 'weekday': r2(pw), 'net_hour': r2(N.activity_profile(H, c, P['jumps_net'])[0]) if P else None,
                     'hours': int((H.ch == c).sum())})
    mon, cnt = np.unique(H.hour.astype('datetime64[h]').astype('datetime64[M]'), return_counts=True)
    months = [str(m) for m, k in zip(mon, cnt) if k >= 20]      # months with 20 in-range hours or more (both channels)
    logged = int((R['n'] > 0).sum())
    first = np.datetime64(int(F.minute[np.argmax(R['n'] > 0)]), 'm')
    last = np.datetime64(int(F.minute[len(R['n']) - 1 - np.argmax(R['n'][::-1] > 0)]), 'm')
    met = model.get('metrics', {}) if model else {}
    t = met.get('test', {})
    note = 'Weeks are dealt out in turn: every 5th week is the test (%d in-range hours), never seen in fitting.' % t.get('hours', 0)
    if t.get('jumps_explained_rhythm', 0) < 0:
        note += (' The rhythm model alone does worse on the test weeks than a constant rate: how disturbed a week is changes a '
                 'lot; the network uses the last 1-24 hours to follow it.')
    ck = R.get('clock') or {}
    X = _sib('mg_example')
    invented = X.is_example(q['file'] for q in R.get('files', []))
    return {
        'health': health_codes(F), 'field': field_grid(F), 'spec': spec_grid(R, F.nch),
        'activity': {'ch': act}, 'daily': [daily_json(d) for d in daily],
        'meta': {'station': 'INVENTED EXAMPLE' if invented else _sib('mg_physics').SITE['name'], 'invented': invented,
                 'instrument': 'recordings made up by the program, not measured' if invented else INSTRUMENT, 'credit': CREDIT,
                 'network_invented': bool(model and model.get('invented')),
                 'channels': ['CH%d' % (c + 1) for c in range(F.nch)], 'counts': F.counts,
                 'summary': {'first': str(first)[:10], 'last': str(last)[:10], 'logged_minutes': logged,
                             'files': len(R.get('files', []))},
                 'settings': dict(C.SETTINGS), 'adc_lsb_mV': round(1000 * adc_step(R, 0), 2),
                 'quiet_noise_mV': round(1000 * quiet_noise(R, F, 0), 2), 'metrics': met, 'metric_note': note,
                 'profile': prof, 'spectra': int(len(R['spec_t'])), 'in_range_months': months,
                 'network': ((model or {}).get('name') or 'a saved network') if model else None, 'network_made': (model or {}).get('created'),
                 'clock': dict((k, ck.get(k)) for k in ('rule', 'utc_from', 'files', 'files_put_right', 'periods',
                                                        'save_time_agrees', 'save_time_hours_out', 'no_save_time'))}}


def viewer_template_dir():
    """Folder holding index.html of the viewer (beside the program, or one or two levels up)."""
    here = os.path.dirname(os.path.abspath(globals().get('__file__') or os.path.join(os.getcwd(), '_')))
    for d in (os.path.join(here, 'viewer'), os.path.join(os.path.dirname(here), 'viewer'),
              os.path.join(os.path.dirname(os.path.dirname(here)), 'viewer'), os.path.join(os.getcwd(), 'viewer')):
        if os.path.exists(os.path.join(d, 'index.html')):
            return d
    return None


def fetch_libs(lib_dir, progress=None):
    """Downloads three.js and OrbitControls into lib_dir (only those not there yet). Returns the files missing."""
    import urllib.request
    os.makedirs(lib_dir, exist_ok=True)
    missing = []
    for fn, urls in LIBS.items():
        dst = os.path.join(lib_dir, fn)
        if os.path.exists(dst) and os.path.getsize(dst) > 1000:
            continue
        ok = False
        for u in urls:
            try:
                if progress:
                    progress('Downloading %s' % u)
                with urllib.request.urlopen(u, timeout=60) as r:
                    data = r.read()
                if len(data) > 1000:
                    with open(dst, 'wb') as fh:
                        fh.write(data)
                    ok = True
                    break
            except Exception:
                continue
        if not ok:
            missing.append(fn)
    return missing


def write_viewer(out_dir, data, html=None, lib_src=None, progress=None, download=True, libs=None):
    """Writes index.html, data.js and lib/ into out_dir. html: the page's text (else the template folder's)."""
    os.makedirs(out_dir, exist_ok=True)
    if html is None:
        src = viewer_template_dir()
        if src is None:
            raise IOError('viewer/index.html not found')
        with open(os.path.join(src, 'index.html'), 'r', encoding='utf-8') as fh:
            html = fh.read()
        if lib_src is None and os.path.isdir(os.path.join(src, 'lib')):
            lib_src = os.path.join(src, 'lib')
    with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(html)
    with open(os.path.join(out_dir, 'data.js'), 'w', encoding='utf-8') as fh:
        fh.write('window.MG_DATA=')
        json.dump(data, fh, separators=(',', ':'))
        fh.write(';\n')
    lib = os.path.join(out_dir, 'lib')
    os.makedirs(lib, exist_ok=True)
    if lib_src and os.path.isdir(lib_src) and os.path.abspath(lib_src) != os.path.abspath(lib):
        for fn in LIBS:
            if os.path.exists(os.path.join(lib_src, fn)):
                shutil.copy2(os.path.join(lib_src, fn), os.path.join(lib, fn))
    for fn, blob in (libs or {}).items():          # library files carried inside the flowgraph
        if not os.path.exists(os.path.join(lib, fn)):
            with open(os.path.join(lib, fn), 'wb') as fh:
                fh.write(blob)
    missing = fetch_libs(lib, progress) if download else [f for f in LIBS if not os.path.exists(os.path.join(lib, f))]
    return os.path.join(out_dir, 'index.html'), missing


def open_viewer(path):
    webbrowser.open('file:///' + os.path.abspath(path).replace('\\', '/'))
