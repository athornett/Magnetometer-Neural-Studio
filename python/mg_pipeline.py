# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_pipeline - the whole job in one call: read and reduce the .spd files, find the
instrument's state minute by minute, look for the daily (Sq) variation, train the network of local magnetic
activity (or load a saved .mgnn model), write the report and the 3D model folder. If no network can be trained (no
PyTorch, or too few hours in range) the rest is done without one, and the program says so.
Also usable from the command line:  python mg_pipeline.py [data folder] [output folder] [--model file.mgnn]
[--clock uk|utc|recorded] [--utc-from YYYY-MM-DD]
Builds on: mg_spd, mg_clean, mg_physics, mg_network, mg_viewer, mg_example."""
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


PROGRAM = 'Magnetometer Neural Studio V1.3 BETA (261226)'
VER = 'V1.3'          # in the names of the files written, with the day they were made


class Result(object):
    pass


def run(data_dir, out_dir, model_path=None, train=True, settings=None, progress=print, viewer=True, html=None,
        libs=None, cache_dir=None, clock=None, utc_from=None, model=None):
    """clock: the logging PC's clock, 'uk' (UK clock time, normal) or 'utc', or 'recorded' to leave the times alone;
    utc_from: with 'uk', the day from which the PC ran on UTC. model: a model already read (a dict: the network inside
    the program), used instead of model_path or training."""
    S, C, P, N, V, X = (_sib(n) for n in ('mg_spd', 'mg_clean', 'mg_physics', 'mg_network', 'mg_viewer', 'mg_example'))
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    cache = cache_dir or os.path.join(out_dir, 'cache')
    progress('Reading %s (each file is reduced once and kept in %s)' % (data_dir, cache))
    R = S.reduce_all(data_dir, cache, progress, clock=clock, utc_from=utc_from)
    invented = X.is_example(q['file'] for q in R['files'])
    if invented:
        progress('THESE RECORDINGS ARE AN INVENTED EXAMPLE: made up by the program, not measured')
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
    day, no_network = time.strftime('%d%m%y'), ''
    if model is not None or (model_path and not train):
        if model is None:
            model = N.load(model_path)
        else:                                          # the network inside the program: a copy goes with the results
            model = N.accept(dict(model))
            model_path = os.path.join(out_dir, '%s.mgnn' % model.get('name', 'Magnetometer_network'))
            N.save(model, model_path)
        model['metrics'] = N.evaluate(model, H)
        progress('Network: %s, made %s%s' % (model.get('name') or os.path.basename(model_path), model.get('created', '?'),
                                             '. ' + model['note'] if model.get('note') else ''))
        if model['format'] == 'mgnn-1':
            progress('  It was made by V1.0, so it is given the hours as recorded in the files, as it was trained.')
        if model.get('invented') and not invented:
            progress('  NOTE: this network learned the pattern of an invented example, not of your place. Its hours mean nothing for '
                     'your recordings: train one on them.')
    else:
        model_path = None
        try:
            model = N.train(H, F.nch, progress=progress)
        except ImportError:
            no_network = 'PyTorch is not installed, and training needs it'
        except N.TooFewHours as ex:
            no_network = str(ex)
        if no_network:
            progress('NO NEURAL NETWORK IN THIS RUN: %s. Everything else is done.' % no_network)
    if model is not None and model_path is None:
        model.update(name='%s_%s_%s' % ('Invented_example_network' if invented else 'Magnetometer_network', VER, day), program=PROGRAM,
                     file_clock=R['clock']['rule'], invented=invented,
                     trained_on='%d files, %s to %s' % (len(R['files']), str(np.datetime64(int(R['minute'][0]), 'm'))[:10],
                                                        str(np.datetime64(int(R['minute'][-1]), 'm'))[:10]))
        model_path = os.path.join(out_dir, model['name'] + '.mgnn')
        N.save(model, model_path)
        progress('Model saved: %s' % model_path)
    t = model['metrics'].get('test', {}) if model else {}
    if model:
        progress('Test weeks: hourly jumps - rhythm explains %.1f%%, network %.1f%%; noise - rhythm %.1f%%, network %.1f%%'
                 % (100 * t.get('jumps_explained_rhythm', 0), 100 * t.get('jumps_explained_network', 0),
                    100 * t.get('noise_explained_rhythm', 0), 100 * t.get('noise_explained_network', 0)))
    res = Result()
    res.R, res.F, res.H, res.model, res.daily, res.model_path = R, F, H, model, daily, model_path
    prof = {'hours_are': 'UK clock time (GMT in winter, BST in summer)'}
    for c in range(F.nch):
        ph, pw = N.activity_profile(H, c)
        prof['CH%d' % (c + 1)] = {'jumps_per_hour_by_UK_clock_hour': [round(x, 2) for x in ph],
                                  'jumps_per_hour_Mon_to_Sun': [round(x, 2) for x in pw]}
    rep = {'program': PROGRAM, 'invented_example': invented, 'data': data_dir, 'clock': R['clock'], 'files': R['files'], 'first_minute': str(np.datetime64(int(R['minute'][0]), 'm')),
           'last_minute': str(np.datetime64(int(R['minute'][-1]), 'm')), 'instrument': F.counts,
           'adc_step_mV': [round(1000 * V.adc_step(R, c), 2) for c in range(F.nch)],
           'quiet_noise_mV': [round(1000 * V.quiet_noise(R, F, c), 2) for c in range(F.nch)],
           'settings': dict(C.SETTINGS, **(settings or {})),
           'daily_curve': [dict((k, v) for k, v in d.items() if k not in ('per_day_V',)) for d in daily],
           'activity_profile': prof, 'metrics': model['metrics'] if model else {}, 'model': os.path.basename(model_path) if model else None,
           'model_made': model.get('created') if model else None, 'model_rhythm_clock': model.get('rhythm_clock', 'recorded') if model else None,
           'model_note': model.get('note', '') if model else 'no network: ' + no_network,
           'seconds': round(time.time() - t0, 1)}
    res.report, res.report_path = rep, os.path.join(out_dir, '%s_%s_%s.json' % ('Invented_example_report' if invented else 'Magnetometer_report', VER, day))
    with open(res.report_path, 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, default=str)
    if viewer:
        data = V.build_data(R, F, H, model, daily)
        res.viewer, missing = V.write_viewer(os.path.join(out_dir, '3D_model'), data, html=html, progress=progress, libs=libs)
        if missing:
            progress('No internet for %s: the 3D page will load them online when opened.' % ', '.join(missing))
        progress('3D model written: %s' % res.viewer)
    progress('Finished in %.0f s' % (time.time() - t0))
    return res


if __name__ == '__main__':
    a, opt, i = [], {}, 1
    while i < len(sys.argv):
        if sys.argv[i] in ('--model', '--clock', '--utc-from') and i + 1 < len(sys.argv):
            opt[sys.argv[i]] = sys.argv[i + 1]
            i += 1
        else:
            a.append(sys.argv[i])
        i += 1
    mp = opt.get('--model')
    data = a[0] if a else _sib('mg_spd').DEFAULT_DATA_DIR
    out = a[1] if len(a) > 1 else os.path.join(os.getcwd(), 'magnetometer_model_output')
    r = run(data, out, model_path=mp, train=mp is None, clock=opt.get('--clock'), utc_from=opt.get('--utc-from'))
    print(json.dumps(r.report['metrics'], indent=1))
