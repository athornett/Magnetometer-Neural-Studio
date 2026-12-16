# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_pipeline - the whole job in one call: read and reduce the .spd files, find the
instrument's state minute by minute, look for the daily (Sq) variation, train the network of local magnetic
activity (or load a saved .mgnn model), write the report and the 3D model folder.
Also usable from the command line:  python mg_pipeline.py [data folder] [output folder] [--model file.mgnn]
Builds on: mg_spd, mg_clean, mg_physics, mg_network, mg_viewer."""
import json
import os
import sys
import time
import numpy as np

_THIS = 'mg_pipeline'      # this module's block ID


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


class Result(object):
    pass


def run(data_dir, out_dir, model_path=None, train=True, settings=None, progress=print, viewer=True, html=None,
        libs=None, cache_dir=None):
    S, C, P, N, V = (_sib(n) for n in ('mg_spd', 'mg_clean', 'mg_physics', 'mg_network', 'mg_viewer'))
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    cache = cache_dir or os.path.join(out_dir, 'cache')
    progress('Reading %s (each file is reduced once and kept in %s)' % (data_dir, cache))
    R = S.reduce_all(data_dir, cache, progress)
    F = C.clean(R, settings, progress)
    daily = []
    for c in range(F.nch):
        dc = P.daily_curve(C.day_runs(F, c))
        daily.append(dc)
        if 'mean_V' in dc:
            progress('CH%d daily curve: %d whole days in range; Sq model explains %.1f%% in sample, %.1f%% of days '
                     'left out' % (c + 1, dc['days'], 100 * dc['explained_in_sample'], 100 * dc['explained_left_out_days']))
        else:
            progress('CH%d daily curve: %s' % (c + 1, dc.get('note')))
    H = N.hour_table(R, F)
    progress('%d in-range hours for the activity model (%s)' % (len(H.hour), ', '.join(
        'CH%d %d' % (c + 1, (H.ch == c).sum()) for c in range(F.nch))))
    if model_path and not train:
        model = N.load(model_path)
        model['metrics'] = N.evaluate(model, H)
        progress('Model loaded: %s' % model_path)
    else:
        model = N.train(H, F.nch, progress=progress)
        model_path = os.path.join(out_dir, 'magnetometer_activity_model.mgnn')
        N.save(model, model_path)
        progress('Model saved: %s' % model_path)
    t = model['metrics'].get('test', {})
    progress('Test weeks: hourly jumps - rhythm explains %.1f%%, network %.1f%%; noise - rhythm %.1f%%, network %.1f%%'
             % (100 * t.get('jumps_explained_rhythm', 0), 100 * t.get('jumps_explained_network', 0),
                100 * t.get('noise_explained_rhythm', 0), 100 * t.get('noise_explained_network', 0)))
    res = Result()
    res.R, res.F, res.H, res.model, res.daily, res.model_path = R, F, H, model, daily, model_path
    hod = H.hour % 24
    wd = ((H.hour // 24) + 3) % 7
    prof = dict(('CH%d' % (c + 1), {
        'jumps_per_hour_by_UT_hour': [round(float(H.jumps[(H.ch == c) & (hod == k)].sum() /
                                             max(H.minutes[(H.ch == c) & (hod == k)].sum(), 1) * 60), 2) for k in range(24)],
        'jumps_per_hour_by_weekday': [round(float(H.jumps[(H.ch == c) & (wd == k)].sum() /
                                             max(H.minutes[(H.ch == c) & (wd == k)].sum(), 1) * 60), 2) for k in range(7)]})
        for c in range(F.nch))
    rep = {'data': data_dir, 'files': R['files'], 'first_minute': str(np.datetime64(int(R['minute'][0]), 'm')),
           'last_minute': str(np.datetime64(int(R['minute'][-1]), 'm')), 'instrument': F.counts,
           'adc_step_mV': [round(1000 * V.adc_step(R, c), 2) for c in range(F.nch)],
           'quiet_noise_mV': [round(1000 * V.quiet_noise(R, F, c), 2) for c in range(F.nch)],
           'settings': dict(C.SETTINGS, **(settings or {})),
           'daily_curve': [dict((k, v) for k, v in d.items() if k not in ('per_day_V',)) for d in daily],
           'activity_profile': prof, 'metrics': model['metrics'], 'model': os.path.basename(model_path),
           'seconds': round(time.time() - t0, 1)}
    with open(os.path.join(out_dir, 'magnetometer_report.json'), 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, default=str)
    res.report = rep
    if viewer:
        data = V.build_data(R, F, H, model, daily)
        res.viewer, missing = V.write_viewer(os.path.join(out_dir, '3D_model'), data, html=html, progress=progress, libs=libs)
        if missing:
            progress('No internet for %s: the 3D page will load them online when opened.' % ', '.join(missing))
        progress('3D model written: %s' % res.viewer)
    progress('Finished in %.0f s' % (time.time() - t0))
    return res


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    mp = sys.argv[sys.argv.index('--model') + 1] if '--model' in sys.argv else None
    if mp in a:
        a.remove(mp)
    data = a[0] if a else _sib('mg_spd').DEFAULT_DATA_DIR
    out = a[1] if len(a) > 1 else os.path.join(os.getcwd(), 'magnetometer_model_output')
    r = run(data, out, model_path=mp, train=mp is None)
    print(json.dumps(r.report['metrics'], indent=1))
