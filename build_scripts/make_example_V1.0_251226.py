# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - makes the invented example from nothing: the recordings (fixed seed), a network trained on them, the report and the 3D page. V1.0_251226
"""python make_example_V1.0_251226.py <folder>      needs PyTorch; about 5 minutes
Makes in <folder>: Invented_example_recordings, Invented_example_network_V1.2_251226.mgnn and Invented_example_results_V1.2_251226.
Nothing in them was measured. No real recording is read."""
import json
import os
import shutil
import sys
import time
here = os.path.dirname(os.path.abspath(__file__))
for d in ('blocks', 'python'):                      # the working folder, or the package
    sys.path.insert(0, os.path.join(os.path.dirname(here), d))
sys.dont_write_bytecode = True
import torch
torch.set_num_threads(2)
import mg_example as X
import mg_network as N
import mg_pipeline as L
DAY = '251226'
NAME = 'Invented_example_network_%s_%s' % (L.VER, DAY)
L.time = type('Day', (), {'time': staticmethod(time.time), 'strftime': staticmethod(lambda f: DAY)})      # the release date in the names, whatever the day
folder = os.path.abspath(sys.argv[1])
os.makedirs(folder, exist_ok=True)
os.chdir(folder)                                    # so that the report holds no path of this computer
rec, out = 'Invented_example_recordings', 'Invented_example_results_%s_%s' % (L.VER, DAY)
X.make_example(rec, print)
r = L.run(rec, 'training', viewer=False, cache_dir='cache', progress=lambda s: None if s.startswith(('Reduced', 'Training network')) else print(s))
m = dict(r.model, name=NAME, created='2026-12-25', train_seconds=None, trained_on='invented recordings (%s), nothing measured' % X.EXAMPLE_VERSION, site={'name': 'an imaginary workshop: INVENTED EXAMPLE'},
         note='It learned the pattern of an invented example. Use it to try the program out, not for your own recordings.')
N.save(m, NAME + '.mgnn')
if os.path.isdir(out):
    shutil.rmtree(out)
r = L.run(rec, out, cache_dir='cache', model=json.load(open(NAME + '.mgnn', encoding='utf-8')), progress=print)
print(json.dumps(r.report['metrics']['test']))
