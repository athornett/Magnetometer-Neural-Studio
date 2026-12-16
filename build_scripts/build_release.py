# SPDX-License-Identifier: AGPL-3.0-only
"""Builds the Magnetometer Neural Studio release: both flowgraphs, the Standalone folder, manuals, your model, the
SHA-256 manifest and the .zip.  python build_release.py <destination folder>
                                 python build_release.py finish <release folder> <test report file>"""
import base64, datetime, hashlib, json, os, re, shutil, sys, textwrap, zipfile, zlib
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REF = r'D:\Claude Code Projects\143MHz Meteor Scatter Studio\build\ref_other_projects\1420MHz_Neural_Studio_V1.1_Complete_141226'
NS_SA = os.path.join(REF, '1420MHz_Neural_Studio_Standalone_V1.1')
VER, DATE = 'V1.0', '161226'
NAME = 'Magnetometer_Neural_Studio'
TITLE = 'Magnetometer Neural Studio'
FULLVER = '%s BETA (%s)' % (VER, DATE)
REL = '%s_%s_Complete_%s' % (NAME, VER, DATE)
GRC = '%s_%s.grc' % (NAME, VER)
GRC_S = '%s_%s_small_blocks.grc' % (NAME, VER)
FG_ID = 'Magnetometer_Neural_Studio_V1_0'
SMALL = ['mg_spd', 'mg_clean', 'mg_physics', 'mg_network', 'mg_viewer', 'mg_pipeline', 'mg_bundle']
B = lambda n: open(os.path.join(HERE, 'blocks', n + '.py'), encoding='utf-8').read()
OUT = os.path.join(HERE, 'out')


def _report():
    fn = os.path.join(OUT, 'magnetometer_report.json')
    return json.load(open(fn, encoding='utf-8')) if os.path.exists(fn) else None


def results_text():
    r = _report()
    if not r:
        return '  (run the model to see the results)\n'
    out = []
    for c, cnt in enumerate(r['instrument']):
        out.append('  CH%d: of %d logged minutes, %.1f%% in range and %.1f%% off scale; %d step and %d spike minutes;'
                   % (c + 1, cnt['logged'], 100.0 * cnt['good'] / cnt['logged'], 100.0 * cnt['off scale'] / cnt['logged'],
                      cnt['step'], cnt['spike']))
        out.append('        %d clean runs of 2 h or more (%.0f h).' % (cnt['runs'], cnt['in_runs'] / 60.0))
    out.append('  ADC step about %.1f mV; quiet noise within a minute about %.1f mV.' % (r['adc_step_mV'][0], r['quiet_noise_mV'][0]))
    t = r['metrics']['test']
    out.append('  Network of local activity, test weeks (%d in-range hours, never seen): hourly jumps - rhythm model %.1f%%,'
               % (t['hours'], 100 * t['jumps_explained_rhythm']))
    out.append('        network %.1f%% of the deviance explained; noise level - rhythm %.1f%%, network %.1f%% of the variance.'
               % (100 * t['jumps_explained_network'], 100 * t['noise_explained_rhythm'], 100 * t['noise_explained_network']))
    p = r['activity_profile']['CH1']
    hrs = p['jumps_per_hour_by_UT_hour']
    out.append('  CH1 jumps per in-range hour: fewest %.1f at %02d UT, most %.1f at %02d UT; Mon-Sun %s.'
               % (min(hrs), hrs.index(min(hrs)), max(hrs), hrs.index(max(hrs)), ' '.join('%.1f' % x for x in p['jumps_per_hour_by_weekday'])))
    for c, d in enumerate(r['daily_curve']):
        if 'explained_left_out_days' in d:
            out.append('  CH%d daily curve: %d whole days in range; the Sq model explains %.1f%% of them in sample but %.1f%%'
                       % (c + 1, d['days'], 100 * d['explained_in_sample'], 100 * d['explained_left_out_days']))
            out.append('        of a day left out - not a reliable detection.')
    return '\n'.join(out) + '\n'


MANUAL = """=====  MAGNETOMETER NEURAL STUDIO  %(v)s  =====
A UKRAA magnetometer's record from Lichfield Radio Observatory, read, checked minute by minute and modelled with a
neural network, with an interactive 3D model. Made for the Radio-SkyPipe (.spd) files the magnetometer's LabJack U3
logger writes.
Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0.

WHAT IT DOES
  * Reads every .spd file in a folder (any depth): the Radio-SkyPipe header and the records (time, then one value
    per channel, in volts). Reduces each file once to one-minute statistics (mean, spread, lowest, highest) and,
    for fast logging (every 0.1 s), the spectrum of every 10 minutes from 0.5 s to 170 s periods; kept in a cache.
  * The instrument, minute by minute and channel by channel: in range; off scale (at the limit of the amplifier
    or ADC: the field is beyond the range the sensor is set to); a step (the output jumps by STEP_MIN or more
    within a minute or two and stays); a spike (it jumps and comes back); no data. Clean runs: stretches with no
    step, spike or off-scale minute, 2 hours or more.
  * Local magnetic activity, the neural network: in range, the record holds sudden jumps (steps and spikes) and a
    background noise. Both follow the human day - fewest in the small hours, most in the evening, more at weekends -
    so they are local magnetic disturbance (people, vehicles, doors, appliances, metal moved near the sensor), not
    the Earth's field, which does not jump in seconds. A rhythm model (daily harmonics, weekend, fast logging) is
    the baseline; an ensemble of five small networks (PyTorch, as in 1420MHz Neural Studio and 143MHz Meteor
    Scatter Studio) learns a correction on top, from the hour, the weekday, the season, the sensor's level, the
    channel and how disturbed the last 1, 3 and 24 hours were. Every 5th week is held out as the test.
  * The daily (solar-quiet, Sq) variation: the whole days in range, with the jumps of the steps taken out and each
    day's straight line removed, are averaged by local time (with a bootstrap error), and an Sq model (four
    harmonics of local time) is fitted and tested on days left out of the fit.
  * Writes an interactive 3D model (a folder: index.html, data.js, lib/) and opens it in your web browser:
      Instrument health      every hour of every day as a column: in range, off scale (top or bottom), jumps.
      Field landscape        the output itself, every half-hour of every day, as a landscape: the plateaus
                             are the sensor stuck at its limits.
      Local activity         the network's jumps per hour over weekday x hour of day, with the observed averages.
      Pulsation spectrogram  the power of the fast data from 0.5 s to 170 s periods, hour by hour.
      Daily curve            the whole days in range as ribbons, their mean and the Sq model.

RESULTS AT LICHFIELD RADIO OBSERVATORY (19 Oct 2024 - 18 May 2026, 348 files)
%(res)s
  What this means: the sensor was set so that the field was outside its range most of the time (CH1 at the top
  limit, CH2 at the bottom, for most of Oct 2025 - May 2026). In range, local disturbance dominates: it follows the
  household's day and week, and the network can follow its spells. A geomagnetic daily variation (tens of nT) is
  not reliably seen. To measure the Earth's field: re-centre the sensor's output (offset) so it sits near the middle
  of the range, move it away from house, cars and wiring (tens of metres) and bury it to steady its temperature.

THE WINDOW
  Run             choose the data folder and the output folder, the off-scale limits and the smallest jump,
                  train the network or use a saved .mgnn model; Run.
                  Output: magnetometer_activity_model.mgnn, magnetometer_report.json, 3D_model/ (the page).
  Results         jumps through the day and the week (observed and network), the network against the rhythm
                  model on training, stopping and test weeks, the daily curve.
  Instrument      the state of each channel every hour of every day.
  Offline bundle  makes a folder and .zip to give to someone else: the program, your 3D model, the Miniforge
                  Python installer, the Python packages for Windows (and PyTorch if ticked) and the 3D library
                  files, so the other computer needs no internet.
  About           this manual.

THREE VERSIONS (the same program)
  %(n)s_%(v0)s_GRC/               open %(grc)s in GNU Radio Companion (3.10+)
  %(n)s_%(v0)s_small_blocks_GRC/  the same, its code split into small blocks (one per job)
  %(n)s_Standalone_%(v0)s/        no GNU Radio needed: run _1_INSTALL_... once, then _2_RUN_...
  GNU Radio versions: training needs PyTorch in GNU Radio's Python (python -m pip install torch --index-url
  https://download.pytorch.org/whl/cpu). With a saved .mgnn model, nothing extra is needed.

THE COMMAND LINE
  python python/mg_pipeline.py "<data folder>" "<output folder>" [--model saved.mgnn]
  python python/mg_bundle.py "<bundle folder>" "<output folder>" [--torch]

ASSUMPTIONS (change them in the Run tab, or SETTINGS in mg_clean)
  Off scale below 0.08 V or above 4.98 V (the logger's 0-5 V range); a jump is at least 0.04 V and 12 times the
  local minute-to-minute noise; gaps up to 10 minutes do not end a run; Lichfield 52.68 N, 1.83 W. Values are the
  logged volts: no calibration to nT is applied (enter none: the sensor's scale was not known for this record).

PERMANENT BETA - see DISCLAIMER.txt. Licence: LICENSE.txt and LICENSING.txt.
Feedback: contact@astronomy.me.uk
"""


def manual():
    return MANUAL % {'v': FULLVER, 'n': NAME, 'v0': VER, 'grc': GRC, 'res': results_text().rstrip('\n')}


def strip_sib(src):
    """The module body without its _THIS line and _sib function (for the one-namespace mg_core)."""
    src = re.sub(r"^_THIS = .*\n", '', src, flags=re.M)
    src = re.sub(r"^def _sib\(name\):\n(?:(?:    .*|)\n)+?(?=\S)", '', src, flags=re.M)
    src = re.sub(r"^if __name__ == '__main__':\n(?:(?:    .*|)\n)*", '', src, flags=re.M)
    return src


CORE_HEAD = '''# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - the calculations (block mg_core): the .spd files, the instrument's state, the daily
curve, the neural network of local magnetic activity, the 3D model page and the offline bundle. In the small blocks
flowgraph these are the blocks %s."""
import os as _os
import sys as _sys


class _NS(object):
    pass


_ns = _NS()
_ns.__dict__ = globals()


def _sib(name):
    """In this one-module version every part lives in this namespace."""
    return _ns

''' % ', '.join(SMALL)

AGG = '''# SPDX-License-Identifier: AGPL-3.0-only
"""Magnetometer Neural Studio - all the calculations in one namespace (as the module mg_core of the GNU Radio
version), for the window."""

_THIS = 'mg_core'      # this module's block ID
%s

_KEEP = ('_THIS', '_sib', '_KEEP')
for _n in %r:                      # every name of the blocks this one builds on
    globals().update(dict((k, v) for k, v in vars(_sib(_n)).items() if not k.startswith('__') and k not in _KEEP))
'''


def sib_src():
    s = B('mg_spd')
    m = re.search(r"^def _sib\(name\):\n(?:(?:    .*|)\n)+?(?=\S)", s, flags=re.M)
    return 'import os\nimport sys\n\n\n' + m.group(0)


def html_module():
    html = open(os.path.join(HERE, 'viewer', 'index.html'), encoding='utf-8').read()
    blobs = {}
    for fn in ('three.min.js', 'OrbitControls.js'):
        blobs[fn] = base64.b64encode(zlib.compress(open(os.path.join(HERE, 'viewer', 'lib', fn), 'rb').read(), 9)).decode()
    hb = base64.b64encode(zlib.compress(html.encode('utf-8'), 9)).decode()
    wrap = lambda b: '\n'.join(textwrap.wrap(b, 110))
    out = ['# SPDX-License-Identifier: AGPL-3.0-only',
           '# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.',
           '"""Magnetometer Neural Studio - mg_viewer_html - the 3D page (index.html) and the two library files it',
           'uses (three.js r128 and OrbitControls, MIT licence, (C) three.js authors), carried inside the flowgraph so',
           'the 3D model works with no internet. Stored zlib-compressed and base64-encoded."""',
           'import base64', 'import zlib', '', '_THIS = \'mg_viewer_html\'', '',
           '_PAGE = """\n%s"""' % wrap(hb), '', '_LIBS = {']
    for fn, b in blobs.items():
        out.append('    %r: """\n%s""",' % (fn, wrap(b)))
    out += ['}', '', '',
            'def page():', '    """The text of index.html."""',
            '    return zlib.decompress(base64.b64decode(_PAGE.replace("\\n", ""))).decode("utf-8")', '', '',
            'def libs():', '    """{file name: bytes} of the library files."""',
            '    return dict((k, zlib.decompress(base64.b64decode(v.replace("\\n", "")))) for k, v in _LIBS.items())', '']
    return '\n'.join(out)


def manual_module():
    return ('# SPDX-License-Identifier: AGPL-3.0-only\n"""Magnetometer Neural Studio - mg_manual - the manual (About '
            'tab)."""\n_THIS = \'mg_manual\'\nTEXT = %r\n' % manual())


FINISH = '''# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio: the window (header and tabs from mg_gui)
print('Magnetometer Neural Studio: all blocks created - building the window', flush=True)
from PyQt5 import QtWidgets as _QW, QtCore as _QC
self.setWindowTitle('Magnetometer Neural Studio %s' % self.mg_version)
_hdr = _QW.QLabel('<span style="font-size:15pt; color:#fff">Magnetometer <b>Neural Studio</b></span> '
                  '<span style="color:#3ee0b0">%s</span> &nbsp; <span style="color:#cfe2ff">the UKRAA magnetometer at '
                  'Lichfield Radio Observatory, checked, modelled and shown in 3D &nbsp;|&nbsp; Andrew Thornett</span>' % self.mg_version)
_hdr.setStyleSheet('QLabel { background: #070b16; padding: 6px 10px; border-radius: 3px; }')
self.top_layout.insertWidget(0, _hdr)
self._mg_app = mg_gui.install(self, mg_core, html=mg_viewer_html, manual=mg_manual.TEXT)
_QC.QTimer.singleShot(0, lambda: print('Magnetometer Neural Studio: flowgraph started and running', flush=True))
'''


def note_text(small):
    blocks = (', '.join(SMALL) + ' (the calculations), mg_core (all of them in one namespace)') if small else \
        'mg_core (the calculations)'
    return ('=====  MAGNETOMETER NEURAL STUDIO  %s%s  =====\n'
            'The UKRAA magnetometer\'s Radio-SkyPipe (.spd) record read and checked minute by minute, a neural network of\n'
            'local magnetic activity, the daily (Sq) variation, and an interactive 3D model in the web browser.\n'
            'Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic).\n\n'
            'THE FLOWGRAPH: no receiver - the program works on the logged files. The window (tabs Run, Results,\n'
            'Instrument, Offline bundle, About) is built by the snippet mg_finish from the modules %s,\n'
            'mg_gui (the window), mg_viewer_html (the 3D page and its libraries) and mg_manual.\n'
            'A tiny stream (mg_idle_src -> mg_idle_sink) gives the scheduler something to run; it does nothing.\n\n'
            'PERMANENT BETA. Amateur-produced software, given free in the hope that it is useful, with NO GUARANTEE of\n'
            'any kind. Use it at your own risk. Please report problems and ideas to contact@astronomy.me.uk.\n\n'
            'VERSION HISTORY\n  V1.0  16 Dec 2026  First version.\n' % (FULLVER, ' small blocks' if small else '', blocks))


def blk(name, bid, params, x, y, comment=''):
    p = {'alias': ''}
    p.update(params)
    p['comment'] = comment
    return {'name': name, 'id': bid, 'parameters': p,
            'states': {'bus_sink': False, 'bus_source': False, 'bus_structure': None, 'coordinate': [x, y],
                       'rotation': 0, 'state': 'enabled'}}


def flowgraph(small):
    blocks = [blk('mg_readme', 'note', {'note': note_text(small)}, 8, 8),
              blk('mg_version', 'variable', {'value': repr(VER + ' BETA'), 'comment': ''}, 8, 120)]
    x = 200
    if small:
        for n in SMALL:
            doc = re.search(r'"""(.*?)\n', B(n), flags=re.S).group(1)
            blocks.append(blk(n, 'epy_module', {'source_code': B(n)}, x, 120, doc[:120]))
            x += 150
        blocks.append(blk('mg_core', 'epy_module', {'source_code': AGG % (sib_src().replace("'mg_spd'", "'mg_core'"), SMALL)},
                          x, 120, 'All the calculations in one namespace, for the window.'))
    else:
        core = CORE_HEAD + '\n\n'.join('# ' + '=' * 30 + ' %s ' % n + '=' * 30 + '\n' + strip_sib(B(n)) for n in SMALL)
        blocks.append(blk('mg_core', 'epy_module', {'source_code': core}, x, 120,
                          'The calculations: .spd files, instrument state, daily curve, neural network, 3D page, bundle.'))
    blocks += [blk('mg_gui', 'epy_module', {'source_code': B('mg_gui')}, 200, 260, 'The window: its tabs.'),
               blk('mg_viewer_html', 'epy_module', {'source_code': html_module()}, 400, 260,
                   'The 3D page and its libraries, for working with no internet.'),
               blk('mg_manual', 'epy_module', {'source_code': manual_module()}, 600, 260, 'The manual.'),
               blk('mg_idle_src', 'blocks_vector_source_x', {'affinity': '', 'maxoutbuf': '0', 'minoutbuf': '0',
                   'repeat': 'False', 'tags': '[]', 'type': 'float', 'vector': '(0.0,)', 'vlen': '1'}, 8, 400,
                   'A tiny stream (one zero) so the scheduler has something to run; the program works on files.'),
               blk('mg_idle_sink', 'blocks_null_sink', {'affinity': '', 'bus_structure_sink': '[[0,],]',
                   'num_inputs': '1', 'type': 'float', 'vlen': '1'}, 248, 400),
               blk('mg_finish', 'snippet', {'code': FINISH, 'priority': '0', 'section': 'main_after_init'}, 8, 520,
                   'Builds the window: header and tabs.')]
    opts = {'parameters': {
        'author': 'Andrew Thornett (with the assistance of Claude AI, Anthropic).', 'catch_exceptions': 'True',
        'category': '[GRC Hier Blocks]', 'cmake_opt': '', 'comment': '',
        'copyright': 'Copyright (C) 2026 Andrew Thornett, GNU AGPL-3.0 (AGPL-3.0-only). See LICENSE.txt.',
        'description': 'UKRAA magnetometer record: instrument state, neural network of local activity, 3D model.',
        'gen_cmake': 'On', 'gen_linking': 'dynamic', 'generate_options': 'qt_gui', 'hier_block_src_path': '.:',
        'id': FG_ID + ('_small' if small else ''), 'max_nouts': '0', 'output_language': 'python', 'placement': '(0,0)',
        'qt_qss_theme': '', 'realtime_scheduling': '', 'run': 'True', 'run_command': '{python} -u {filename}',
        'run_options': 'prompt', 'sizing_mode': 'fixed', 'thread_safe_setters': '',
        'title': '%s %s%s' % (TITLE, FULLVER, ' small blocks' if small else ''), 'window_size': '(1400,900)'},
        'states': {'bus_sink': False, 'bus_source': False, 'bus_structure': None, 'coordinate': [20, 20],
                   'rotation': 0, 'state': 'enabled'}}
    return {'options': opts, 'blocks': blocks, 'connections': [['mg_idle_src', '0', 'mg_idle_sink', '0']],
            'metadata': {'file_format': 1, 'grc_version': '3.10.12.0'}}


class _Dumper(yaml.SafeDumper):
    pass


def _str(d, s):
    if '\n' in s:
        s = '\n'.join(l.rstrip() for l in s.split('\n'))
        return d.represent_scalar('tag:yaml.org,2002:str', s, style='|')
    return d.represent_scalar('tag:yaml.org,2002:str', s)


_Dumper.add_representer(str, _str)


def write_grc(fn, small):
    txt = yaml.dump(flowgraph(small), Dumper=_Dumper, sort_keys=False, width=1000, allow_unicode=True)
    open(fn, 'w', encoding='utf-8', newline='\n').write(txt)
    back = yaml.safe_load(open(fn, encoding='utf-8'))
    for b in back['blocks']:
        if b['id'] == 'epy_module':
            compile(b['parameters']['source_code'], b['name'], 'exec')
    return fn


def sha(fn):
    h = hashlib.sha256()
    h.update(open(fn, 'rb').read())
    return h.hexdigest()


def text_files(dst):
    lic = open(os.path.join(REF, 'LICENSE.txt'), encoding='utf-8').read()
    open(os.path.join(dst, 'LICENSE.txt'), 'w', encoding='utf-8').write(lic)
    open(os.path.join(dst, 'DISCLAIMER.txt'), 'w', encoding='utf-8').write(
        '%s %s - DISCLAIMER\n\nPERMANENT BETA. This is amateur-produced software, given free in the hope that it is useful, '
        'with NO GUARANTEE of\nany kind. No liability is accepted for any damage or loss from its use (to your data, '
        'computer or anything else), and its\nsecurity is not guaranteed. Use it at your own risk.\n\nThe instrument '
        'states, the neural network, the daily curve and the 3D model are estimates from simplified\nassumptions (see '
        'the manual). The values are the logged volts, not calibrated field strengths. Check them against\nyour own '
        'judgement before relying on them.\n\nPlease report problems and ideas: contact@astronomy.me.uk (astronomy.me.uk).\n'
        % (TITLE, FULLVER))
    open(os.path.join(dst, 'LICENSING.txt'), 'w', encoding='utf-8').write(
        '%s %s - LICENSING\n\nCopyright (C) 2026 Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI '
        '(Anthropic).\n\n%s is free software: you can redistribute it and/or modify it under the terms of the GNU '
        'Affero\nGeneral Public License version 3 as published by the Free Software Foundation (AGPL-3.0-only). The '
        'full text is in\nLICENSE.txt. It comes WITHOUT ANY WARRANTY; see DISCLAIMER.txt.\n\nWhat is covered: the '
        'flowgraphs (.grc) and everything embedded in them, the Python modules, the Standalone launcher\nand engine, the '
        'installer scripts and the manuals. Parts from Andrew Thornett\'s other programs, under the same\nlicence: the '
        'Standalone engine grlite (RadioScope / 1420MHz Galaxy Studio / 1420MHz Neural Studio) and the layout\nof '
        '143MHz Meteor Scatter Studio.\n\nThird-party files carried with it keep their own licences: three.js r128 and '
        'OrbitControls (MIT licence,\nCopyright 2010-2021 three.js authors), inside mg_viewer_html and in lib/ of the '
        '3D model. The Python packages\n(numpy, scipy, PyQt5, matplotlib, PyYAML, PyTorch) are not part of it and keep '
        'their own licences.\n\nUKRAA is the UK Radio Astronomy Association; this program is not made or endorsed by '
        'it - it reads the\nrecord of a magnetometer of UKRAA design.\n\nIf you change the program and let other people '
        'use it over a network, the AGPL asks you to offer them its source.\n' % (TITLE, FULLVER, TITLE))
    open(os.path.join(dst, 'README.txt'), 'w', encoding='utf-8').write(manual())


def manual_docx(fn, small_guide=False):
    import docx
    d = docx.Document()
    d.add_heading('%s %s%s' % (TITLE, FULLVER, ' - small blocks Block Guide' if small_guide else ' - Manual'), 0)
    if small_guide:
        d.add_paragraph('The small blocks flowgraph splits the calculations into one embedded Python module per job. '
                        'Each finds the others by block ID (so the IDs must not change); mg_core gathers them into '
                        'one namespace for the window.')
        for n in SMALL + ['mg_gui']:
            doc = re.search(r'"""(.*?)"""', B(n), flags=re.S).group(1)
            d.add_heading(n, 1)
            for para in doc.split('\n\n'):
                d.add_paragraph(' '.join(l.strip() for l in para.split('\n')))
        for n, t in (('mg_core', 'All the calculations in one namespace, for the window.'),
                     ('mg_viewer_html', 'The 3D page and the three.js library files, compressed, so it works offline.'),
                     ('mg_manual', 'The manual, for the About tab.'), ('mg_finish', 'Snippet: builds the window.'),
                     ('mg_idle_src / mg_idle_sink', 'A tiny stream so the scheduler has something to run.')):
            d.add_heading(n, 1)
            d.add_paragraph(t)
    else:
        for line in manual().split('\n'):
            if line and line == line.upper() and not line.startswith(' ') and len(line) < 90:
                d.add_heading(line.strip('= ').title(), 1)
            elif line.strip():
                d.add_paragraph(line.rstrip(), style='Normal')
    d.save(fn)


def main(dest):
    root = os.path.join(dest, REL)
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(root)
    text_files(root)
    open(os.path.join(root, 'MAGNETOMETER_STUDIO_PACKAGE.txt'), 'w').write('%s %s\n' % (TITLE, FULLVER))
    man = os.path.join(root, 'Manuals')
    os.makedirs(man)
    mfn = '%s_%s_Manual_%s.docx' % (NAME, VER, DATE)
    gfn = '%s_%s_small_blocks_Block_Guide_%s.docx' % (NAME, VER, DATE)
    manual_docx(os.path.join(man, mfn))
    manual_docx(os.path.join(man, gfn), True)
    built = {}
    for small, folder in ((False, '%s_%s_GRC' % (NAME, VER)), (True, '%s_%s_small_blocks_GRC' % (NAME, VER))):
        d = os.path.join(root, folder)
        os.makedirs(d)
        fn = write_grc(os.path.join(d, GRC_S if small else GRC), small)
        built[small] = fn
        for t in ('LICENSE.txt', 'LICENSING.txt', 'DISCLAIMER.txt', 'README.txt'):
            shutil.copy2(os.path.join(root, t), d)
        shutil.copy2(os.path.join(man, gfn if small else mfn), d)
    sa = os.path.join(root, '%s_Standalone_%s' % (NAME, VER))
    os.makedirs(sa)
    shutil.copy2(built[False], sa)
    shutil.copy2(built[True], sa)
    shutil.copytree(os.path.join(NS_SA, 'neural_gui', 'grlite'), os.path.join(sa, 'magnetometer_gui', 'grlite'),
                    ignore=shutil.ignore_patterns('__pycache__'))
    launcher = open(os.path.join(HERE, 'standalone', 'magnetometer_studio.py'), encoding='utf-8').read()
    launcher = launcher.replace('BUNDLED_GRC_SHA256 = {}', 'BUNDLED_GRC_SHA256 = %r' % {GRC: sha(built[False]), GRC_S: sha(built[True])})
    open(os.path.join(sa, 'magnetometer_gui', 'magnetometer_studio.py'), 'w', encoding='utf-8').write(launcher)
    for f in os.listdir(os.path.join(HERE, 'standalone')):
        if f != 'magnetometer_studio.py':
            shutil.copy2(os.path.join(HERE, 'standalone', f), sa)
    for t in ('LICENSE.txt', 'LICENSING.txt', 'DISCLAIMER.txt', 'README.txt'):
        shutil.copy2(os.path.join(root, t), sa)
    shutil.copy2(os.path.join(man, mfn), sa)
    py = os.path.join(root, 'python')
    os.makedirs(os.path.join(py, 'viewer', 'lib'))
    for n in SMALL + ['mg_gui']:
        shutil.copy2(os.path.join(HERE, 'blocks', n + '.py'), py)
    shutil.copy2(os.path.join(HERE, 'viewer', 'index.html'), os.path.join(py, 'viewer'))
    for f in ('three.min.js', 'OrbitControls.js'):
        shutil.copy2(os.path.join(HERE, 'viewer', 'lib', f), os.path.join(py, 'viewer', 'lib'))
    if os.path.isdir(OUT):
        shutil.copytree(OUT, os.path.join(root, 'your_magnetometer_model'),
                        ignore=shutil.ignore_patterns('cache', 'offline_bundle*', '*.zip'))
    bs = os.path.join(root, 'build_scripts')
    os.makedirs(bs)
    shutil.copy2(os.path.abspath(__file__), bs)
    vs = os.path.join(root, 'video_scripts')
    os.makedirs(vs)
    for f in ('script.json', 'tts2.ps1', 'timeline.py', 'mkpage.py', 'capture.mjs', 'director.js', 'video.css', 'README.md', 'captions.srt'):
        shutil.copy2(os.path.join(HERE, 'video', f), vs)
    print('built', root)
    return root, built


def finish(root, report_text):
    open(os.path.join(root, 'RELEASE_TEST_REPORT.txt'), 'w', encoding='utf-8').write(report_text)
    files = {}
    for d, _, fs in os.walk(root):
        for f in sorted(fs):
            p = os.path.join(d, f)
            if f != 'RELEASE_MANIFEST_SHA256.json':
                files[os.path.relpath(p, root).replace('\\', '/')] = sha(p)
    json.dump({'release': REL, 'made': datetime.datetime.now().isoformat(timespec='seconds'), 'files': files},
              open(os.path.join(root, 'RELEASE_MANIFEST_SHA256.json'), 'w'), indent=1)
    zfn = root + '.zip'
    with zipfile.ZipFile(zfn, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, _, fs in os.walk(root):
            for f in fs:
                p = os.path.join(d, f)
                z.write(p, os.path.join(REL, os.path.relpath(p, root)))
    return zfn


if __name__ == '__main__':
    if sys.argv[1:2] == ['finish']:
        print(finish(sys.argv[2], open(sys.argv[3], encoding='utf-8').read()))
    else:
        main(sys.argv[1])
