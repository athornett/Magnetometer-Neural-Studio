# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Builds the Magnetometer Neural Studio V1.2 release (251226): both flowgraphs, the Standalone folder, the manuals, the
invented example, the SHA-256 manifest and the .zip.
  python build_release.py draft <folder>            the flowgraphs and the Standalone folder without the Word manuals
                                                    (to take the pictures for the manuals)
  python build_release.py build <folder>            the whole release folder (make_manuals.py must have been run)
  python build_release.py finish <release folder> <test report file>     test report, manifest and .zip
The figures in the texts come from the report of the invented example (make_example_V1.0_251226.py) and, for Lichfield, from
build_parts/lichfield_figures_V1.2_251226.json, which holds nothing by hour or by day of the week."""
import base64, datetime, glob, hashlib, json, os, re, shutil, sys, textwrap, zipfile, zlib
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REF = r'D:\Claude Code Projects\143MHz Meteor Scatter Studio\build\ref_other_projects\1420MHz_Neural_Studio_V1.1_Complete_141226'
NS_SA = os.path.join(REF, '1420MHz_Neural_Studio_Standalone_V1.1')      # the Standalone engine and the licence text
VER, DATE = 'V1.2', '251226'
NAME = 'Magnetometer_Neural_Studio'
TITLE = 'Magnetometer Neural Studio'
STEM = '%s_%s_%s' % (NAME, VER, DATE)
FULLVER = '%s BETA (%s)' % (VER, DATE)
REL = '%s_%s_Complete_%s' % (NAME, VER, DATE)
GRC, GRC_S = STEM + '.grc', STEM + '_small_blocks.grc'
FOLDERS = {'GRC': STEM + '_GRC', 'small_blocks': STEM + '_small_blocks_GRC', 'Standalone': STEM + '_Standalone'}
MANUALS = {k: '%s_%s_Manual_%s_%s.docx' % (NAME, VER, k, DATE) for k in FOLDERS}
MANUAL_TITLES = {'GRC': 'Manual: GNU Radio version', 'small_blocks': 'Manual: small-blocks version', 'Standalone': 'Manual: Standalone version'}
FG_ID = 'Magnetometer_Neural_Studio_V1_2_251226'
SMALL = ['mg_clock', 'mg_spd', 'mg_example', 'mg_clean', 'mg_physics', 'mg_network', 'mg_viewer', 'mg_pipeline', 'mg_bundle']
RESULTS_NAME = 'Invented_example_results_%s_%s' % (VER, DATE)
EXAMPLE = os.path.join(HERE, 'out', 'example')                                 # made by tests/make_example_V1.0_251226.py
MODEL = os.path.join(EXAMPLE, 'Invented_example_network_%s_%s.mgnn' % (VER, DATE))        # the network inside the program
RESULTS = os.path.join(EXAMPLE, RESULTS_NAME)
LICHFIELD = os.path.join(HERE, 'build_parts', 'lichfield_figures_%s_%s.json' % (VER, DATE))
B = lambda n: open(os.path.join(HERE, 'blocks', n + '.py'), encoding='utf-8').read()


def _report():
    """The report of the invented example."""
    return json.load(open(os.path.join(RESULTS, 'Invented_example_report_%s_%s.json' % (VER, DATE)), encoding='utf-8'))


def lichfield():
    """The figures of the real recordings that the texts may quote."""
    return json.load(open(LICHFIELD, encoding='utf-8'))


def nice(day):
    return '%d %s %s' % (int(day[8:10]), 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(day[5:7]) - 1], day[:4])


def lichfield_text():
    r, out = lichfield(), []
    out.append('  Clock: %d of the %d files were an hour slow and are put right\n         (%s).' % (r['files_put_right'], r['files'], '; '.join(
        '%s to %s: %d files' % (nice(p['first']), nice(p['last']), p['files']) for p in r['periods'])))
    out.append('         All %d files now end within %d minutes of the moment Windows saved them.' % (r['save_time_agrees'], 3))
    for c, q in enumerate(r['channels']):
        out.append('  CH%d: of %d logged minutes, %.1f%% in range and %.1f%% off scale.' % (c + 1, q['logged_minutes'], 100 * q['in_range'], 100 * q['off_scale']))
    t = r['network_test_weeks']
    out.append('  A network trained on them, test weeks (%d in-range hours, never seen): hourly jumps %.1f%%' % (t['hours'], 100 * t['jumps_explained_network']))
    out.append('        of the deviance explained (rhythm model alone %.1f%%), noise level %.1f%% of the variance (%.1f%%).' % (
        100 * t['jumps_explained_rhythm'], 100 * t['noise_explained_network'], 100 * t['noise_explained_rhythm']))
    for c, d in enumerate(r['daily_curve']):
        out.append('  CH%d daily curve: %d whole days in range; the Sq model explains %.1f%% of a day left out - not a reliable detection.' % (
            c + 1, d['whole_days'], 100 * d['explained_left_out']))
    return '\n'.join(out)


def example_text():
    """What was hidden in the invented recordings, and what the program finds."""
    r = _report()
    k, t, i, d = r['clock'], r['metrics']['test'], r['instrument'], r['daily_curve']
    off = lambda c: '%.1f%%' % (100.0 * i[c]['off scale'] / i[c]['logged'])
    p = [r['activity_profile'][c]['jumps_per_hour_Mon_to_Sun'] for c in ('CH1', 'CH2')]
    part = lambda v, days: sum(v[j] for j in days) / len(days)
    o, c = (1, 2, 3), (0, 4, 5, 6)
    pairs = [
        ('the PC\'s clock is an hour out in winter', '%d of %d files put right by 60 minutes; all agree with their save time' % (k['files_put_right'], k['files'])),
        ('CH1 is stuck at the top limit for 14 days, CH2 at the bottom limit for 11', 'off scale: CH1 %s, CH2 %s of the logged minutes' % (off(0), off(1))),
        ('sudden jumps while the workshop is open', 'CH1 %.1f an hour on open days and %.1f on the others; CH2 %.1f and %.1f' % (part(p[0], o), part(p[0], c), part(p[1], o), part(p[1], c))),
        ('a daily curve, 0.10 V high on CH1 and 0.13 V on CH2', '%.2f V and %.2f V; it explains %.0f%% and %.0f%% of a day left out' % (
            d[0]['sq_amplitude_V'], d[1]['sq_amplitude_V'], 100 * d[0]['explained_left_out_days'], 100 * d[1]['explained_left_out_days']))]
    return '\n'.join([
        '  An imaginary workshop, open on Tuesday, Wednesday and Thursday, with a machine that runs in the morning and in the',
        '  afternoon.'] + ['  Hidden: %s.\n  Found:  %s.' % q for q in pairs] + [
        '  Its network on the test weeks (%d hours): hourly jumps %.1f%% explained (rhythm model alone %.1f%%), noise level %.1f%%' % (
            t['hours'], 100 * t['jumps_explained_network'], 100 * t['jumps_explained_rhythm'], 100 * t['noise_explained_network']),
        '  (%.1f%%).' % (100 * t['noise_explained_rhythm'])])


README_TEXT = open(os.path.join(HERE, 'build_parts', 'readme_text.txt'), encoding='utf-8').read()


def manual():
    """README.txt, and the text of the About tab."""
    r = lichfield()
    return README_TEXT % {
        'v': FULLVER, 'res': lichfield_text(), 'example': example_text(), 'ex_files': _report()['clock']['files'], 'files': r['files'],
        'first': nice(r['first_day']), 'last': nice(r['last_day']), 'grc': GRC, 'fg': FOLDERS['GRC'], 'fs': FOLDERS['small_blocks'],
        'fa': FOLDERS['Standalone'], 'model': os.path.basename(MODEL), 'resdir': RESULTS_NAME}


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
if '__file__' in globals():        # GNU Radio Companion also looks through this code before it is a file: nothing to gather then
    for _n in %r:                  # every name of the blocks this one builds on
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


def model_module():
    m = open(MODEL, encoding='utf-8').read()
    name = json.loads(m)['name']
    blob = '\n'.join(textwrap.wrap(base64.b64encode(zlib.compress(m.encode('utf-8'), 9)).decode(), 110))
    return ('# SPDX-License-Identifier: AGPL-3.0-only\n'
            '# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.\n'
            '"""Magnetometer Neural Studio - mg_default_model - the neural network inside the program, %s.\n'
            'It learned the pattern of an INVENTED example (see mg_example): use it to try the program out, not for your own recordings.\n'
            'This is the text of its .mgnn file (JSON), zlib-compressed and base64-encoded."""\n'
            'import base64\nimport json\nimport zlib\n\n_THIS = \'mg_default_model\'\n\n_MODEL = """\n%s"""\n\n\n'
            'def model():\n    """The network as a dict (see mg_network)."""\n'
            '    return json.loads(zlib.decompress(base64.b64decode(_MODEL.replace("\\n", ""))).decode("utf-8"))\n' % (name, blob))


def manual_module(manuals=None):
    """The text of the About tab and the Word manuals. manuals: {edition: file} or None (a draft without them). The parts
    of the three .docx files (they are ZIP archives) are kept once each, because the pictures are the same."""
    docs, parts = [], {}
    for ed in MANUALS if manuals else ():
        with zipfile.ZipFile(manuals[ed]) as z:
            members = []
            for i in z.infolist():
                blob = z.read(i)
                key = hashlib.sha256(blob).hexdigest()[:16]
                parts[key] = blob
                members.append((i.filename, key))
        docs.append((MANUAL_TITLES[ed], MANUALS[ed], members))
    out = ['# SPDX-License-Identifier: AGPL-3.0-only',
           '# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.',
           '"""Magnetometer Neural Studio - mg_manual - the text of the About tab and the three Word manuals, which open from',
           'there. A .docx file is a ZIP archive: each part is kept once here (compressed, base64), and manuals() puts the',
           'files together again."""', 'import base64', 'import io', 'import zipfile', 'import zlib', '', "_THIS = 'mg_manual'", '',
           'TEXT = %r' % manual(), '', '_PARTS = {']
    for k, b in parts.items():
        z9 = zlib.compress(b, 9)
        out.append("    '%s': \"\"\"\n%s\"\"\"," % (k, '\n'.join(textwrap.wrap(base64.b64encode(z9).decode(), 110))))
    out += ['}', '_DOCS = [']
    for t, n, m in docs:
        out.append('    (%r, %r, [' % (t, n))
        out += ['        (%r, %r),' % q for q in m]
        out.append('    ]),')
    out += [']', '', '', 'def manuals():', '    """[{title, name (of the file), data (the bytes of the .docx)}]"""', '    out = []',
            '    for title, name, members in _DOCS:', '        f = io.BytesIO()',
            "        with zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED) as z:", '            for member, key in members:',
            '                i = zipfile.ZipInfo(member, (2026, 12, 25, 12, 0, 0))', '                i.compress_type = zipfile.ZIP_DEFLATED',
            "                z.writestr(i, zlib.decompress(base64.b64decode(_PARTS[key].replace('\\n', ''))))",
            "        out.append({'title': title, 'name': name, 'data': f.getvalue()})", '    return out', '']
    return '\n'.join(out)


FINISH = '''# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio: the window (header and tabs from mg_gui)
print('Magnetometer Neural Studio: all blocks created - building the window', flush=True)
from PyQt5 import QtWidgets as _QW, QtCore as _QC
self.setWindowTitle('Magnetometer Neural Studio %s' % self.mg_version)
_hdr = _QW.QLabel('<span style="font-size:15pt; color:#fff">Magnetometer <b>Neural Studio</b></span> '
                  '<span style="color:#3ee0b0">%s</span> &nbsp; <span style="color:#cfe2ff">the record of a UKRAA '
                  'magnetometer, checked, modelled and shown in 3D &nbsp;|&nbsp; Andrew Thornett, Lichfield Radio Observatory</span>' % self.mg_version)
_hdr.setStyleSheet('QLabel { background: #070b16; padding: 6px 10px; border-radius: 3px; }')
self.top_layout.insertWidget(0, _hdr)
self._mg_app = mg_gui.install(self, mg_core, html=mg_viewer_html, manual=mg_manual.TEXT, docs=mg_manual.manuals(),
                              model=mg_default_model.model())
_QC.QTimer.singleShot(0, lambda: print('Magnetometer Neural Studio: flowgraph started and running', flush=True))
'''


def note_text(small):
    blocks = (', '.join(SMALL) + ' (the calculations), mg_core (all of them in one namespace)') if small else \
        'mg_core (the calculations)'
    return ('=====  MAGNETOMETER NEURAL STUDIO  %s%s  =====\n'
            'A UKRAA magnetometer\'s Radio-SkyPipe (.spd) record read, its clock put right and checked minute by minute, a\n'
            'neural network of local magnetic activity, the daily (Sq) variation, and an interactive 3D model in the web browser.\n'
            'Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic).\n\n'
            'THE FLOWGRAPH: no receiver - the program works on the logged files. The window (tabs Run, Results,\n'
            'Instrument, Clock, Offline bundle, About) is built by the snippet mg_finish from the modules\n%s,\n'
            'mg_gui (the window), mg_viewer_html (the 3D page and its libraries), mg_default_model (the network of the\n'
            'invented example) and mg_manual (the About text and the Word manuals, which open from the About tab).\n'
            'A tiny stream (mg_idle_src -> mg_idle_sink) gives the scheduler something to run; it does nothing.\n\n'
            'PERMANENT BETA. Amateur-produced software, given free in the hope that it is useful, with NO GUARANTEE of\n'
            'any kind. No liability is accepted for any damage, and its security is not guaranteed. Use it at your own risk.\n'
            'Please report problems and ideas to contact@astronomy.me.uk.\n\n'
            'VERSION HISTORY\n%s\n' % (FULLVER, ' small blocks' if small else '', '\n'.join(textwrap.wrap(blocks, 112)), HISTORY))


HISTORY = '''  V1.2  25 Dec 2026  V1.2 leaves out the results that showed the daily and weekly pattern of local disturbance. The example and
                     the network inside the program now come from invented recordings, which the Run tab can make. The normal
                     choice is to train a network on your own recordings; the program also runs without one. The offline bundle
                     leaves your own results out unless you tick them. The surface of Local activity on the 3D page is drawn
                     from hours like those recorded; in recordings with few gaps it used to come out much too high.
  V1.1  24 Dec 2026  The clock of the recordings is put right: UTC from Radio-SkyPipe's time setting and the UK clock
                     changes (V1.0 took winter recordings an hour slow). Choice of clock on the Run tab, new Clock tab. A neural
                     network inside the program. Weekdays of the 3D activity view mended. The Word manuals open from the
                     About tab.
  V1.0  16 Dec 2026  First version.'''


def blk(name, bid, params, x, y, comment=''):
    p = {'alias': ''}
    p.update(params)
    p['comment'] = comment
    return {'name': name, 'id': bid, 'parameters': p,
            'states': {'bus_sink': False, 'bus_source': False, 'bus_structure': None, 'coordinate': [x, y],
                       'rotation': 0, 'state': 'enabled'}}


def flowgraph(small, manuals=None):
    blocks = [blk('mg_readme', 'note', {'note': note_text(small)}, 8, 8),
              blk('mg_version', 'variable', {'value': repr(FULLVER), 'comment': ''}, 8, 120)]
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
                          'The calculations: .spd files and their clock, instrument state, daily curve, neural network, 3D page, bundle.'))
    blocks += [blk('mg_gui', 'epy_module', {'source_code': B('mg_gui')}, 200, 260, 'The window: its tabs.'),
               blk('mg_viewer_html', 'epy_module', {'source_code': html_module()}, 400, 260,
                   'The 3D page and its libraries, for working with no internet.'),
               blk('mg_default_model', 'epy_module', {'source_code': model_module()}, 600, 260, 'The network of the invented example, to try the program out.'),
               blk('mg_manual', 'epy_module', {'source_code': manual_module(manuals)}, 800, 260, 'The About text and the Word manuals.'),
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
        'description': 'UKRAA magnetometer record: clock put right, instrument state, neural network of local activity, 3D model.',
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


def write_grc(fn, small, manuals=None):
    txt = yaml.dump(flowgraph(small, manuals), Dumper=_Dumper, sort_keys=False, width=1000, allow_unicode=True)
    open(fn, 'w', encoding='utf-8', newline='\n').write(txt)
    back = yaml.load(open(fn, encoding='utf-8'), Loader=getattr(yaml, 'CSafeLoader', yaml.SafeLoader))
    for b in back['blocks']:
        if b['id'] == 'epy_module':
            compile(b['parameters']['source_code'], b['name'], 'exec')
    return fn


def sha(fn):
    h = hashlib.sha256()
    h.update(open(fn, 'rb').read())
    return h.hexdigest()


EXPERIMENTAL = "IMPORTANT: THIS IS AN EXPERIMENT\n\nMagnetometer Neural Studio is an experimental machine-learning project. Its neural network teaches itself\nfrom a limited record (amateur recordings from one magnetometer) and tries to find the\npatterns in it. The example that comes with it is invented: nothing in it was measured. What it reports is what the network learned, not a definitive or authoritative account of\nthe Earth's magnetic field or of geomagnetism.\n\n- The results are approximations. They can be imprecise, incomplete or simply wrong, and they depend on\n  the data chosen, the network design and random chance in training.\n- The values are the logged volts, not calibrated field strengths. The network models local magnetic\n  disturbance, not the Sun.\n- Where a result agrees with established geomagnetism (for example a daily solar-quiet curve), that is a\n  check on the method, not new confirmation of the physics. Where it disagrees, the most likely\n  explanation is a limitation of the instrument, the method or the data, not a discovery.\n\nFor anything important, use calibrated observatory data (for example BGS or INTERMAGNET) and the\npeer-reviewed literature.\n\n"


def text_files(dst):
    w = lambda fn, s: open(os.path.join(dst, fn), 'w', encoding='utf-8').write(s)
    w('LICENSE.txt', open(os.path.join(REF, 'LICENSE.txt'), encoding='utf-8').read())
    head = '%s %s - ' % (TITLE, FULLVER)
    w('DISCLAIMER.txt', head + 'DISCLAIMER\n\n' + EXPERIMENTAL +
      'PERMANENT BETA. This is amateur-produced software, given free in the hope that it is useful, with NO GUARANTEE of\n'
      'any kind. No liability is accepted for any damage or loss from its use (to your data, computer or anything else), and its\n'
      'security is not guaranteed. Use it at your own risk.\n\n'
      'The corrected times, the instrument states, the neural network, the daily curve and the 3D model are estimates from\n'
      'simplified assumptions (see the manuals). The values are the logged volts, not calibrated field strengths. Check them\n'
      'against your own judgement before relying on them.\n\n'
      'Please report problems and ideas: contact@astronomy.me.uk (astronomy.me.uk).\n')
    w('LICENSING.txt', head + 'LICENSING\n\n' + LICENSING)
    w('README.txt', manual())


LICENSING = '''Copyright (C) 2026 Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic).

Magnetometer Neural Studio is free software: you can redistribute it and/or modify it under the terms of the GNU Affero
General Public License version 3 as published by the Free Software Foundation (AGPL-3.0-only). The full text is in
LICENSE.txt. It comes WITHOUT ANY WARRANTY; see DISCLAIMER.txt.

What is covered: the flowgraphs (.grc) and everything embedded in them, the Python modules, the Standalone launcher
and engine, the installer scripts and the manuals. Parts from Andrew Thornett's other programs, under the same
licence: the Standalone engine grlite (RadioScope / 1420MHz Galaxy Studio / 1420MHz Neural Studio), the layout
of 143MHz Meteor Scatter Studio and the clock rule of VLF SID Neural Studio.

Third-party files carried with it keep their own licences: three.js r128 and OrbitControls (MIT licence,
Copyright 2010-2021 three.js authors), inside mg_viewer_html and in lib/ of the 3D model; the licence text is below. The
Python packages (numpy, scipy, PyQt5, matplotlib, PyYAML, PyTorch) are not part of it and keep their own licences.

UKRAA is the UK Radio Astronomy Association; this program is not made or endorsed by it - it reads the
record of a magnetometer of UKRAA design. Radio-SkyPipe is a program of Radio-Sky Publishing, which has nothing to do with
this one either.

If you change the program and let other people use it over a network, the AGPL asks you to offer them its source.

---------------------------------------------------------------------------------------------------------------------
three.js and OrbitControls - The MIT License

Copyright (c) 2010-2021 three.js authors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the
Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
'''


EXAMPLE_READ_ME = '''%s %s - INVENTED EXAMPLE

Nothing in this folder was measured. The program made up the recordings (an imaginary workshop, open on three days of the week), and
these are its results from them. The place, its pattern, the levels and the dates are invented and say nothing about any real place.

  3D_model\\index.html            the 3D page: open it in a web browser, no internet needed
  Invented_example_report_...     all the figures
  Invented_example_network_...    the neural network trained on the invented recordings; the program carries it too

To make the recordings themselves (about 150 MB): press "Try the invented example" on the Run tab, or type
  python python\\mg_example.py "<empty folder>"
''' % (TITLE, FULLVER)


def new_folder(d):
    """An empty folder, made by this script: one that is there already is emptied only if this script made it."""
    if os.path.exists(d):
        if not os.path.exists(os.path.join(d, 'MAGNETOMETER_STUDIO_PACKAGE.txt')) or VER not in open(os.path.join(d, 'MAGNETOMETER_STUDIO_PACKAGE.txt')).read():
            raise SystemExit('%s is there and was not made by this script: move it first' % d)
        shutil.rmtree(d)
    os.makedirs(d)
    open(os.path.join(d, 'MAGNETOMETER_STUDIO_PACKAGE.txt'), 'w').write('%s %s\n' % (TITLE, FULLVER))
    return d


def main(dest, draft=False):
    root = new_folder(os.path.join(dest, REL + ('_draft' if draft else '')))
    text_files(root)
    mans = None if draft else {k: os.path.join(HERE, 'manuals', fn) for k, fn in MANUALS.items()}
    texts = ('LICENSE.txt', 'LICENSING.txt', 'DISCLAIMER.txt', 'README.txt')
    built = {}
    for small, ed in ((False, 'GRC'), (True, 'small_blocks')):
        d = os.path.join(root, FOLDERS[ed])
        os.makedirs(d)
        built[small] = write_grc(os.path.join(d, GRC_S if small else GRC), small, mans)
        for t in texts:
            shutil.copy2(os.path.join(root, t), d)
        if mans:
            shutil.copy2(mans[ed], d)
    sa = os.path.join(root, FOLDERS['Standalone'])
    os.makedirs(sa)
    shutil.copy2(built[False], sa)
    shutil.copy2(built[True], sa)
    shutil.copytree(os.path.join(NS_SA, 'neural_gui', 'grlite'), os.path.join(sa, 'magnetometer_gui', 'grlite'),
                    ignore=shutil.ignore_patterns('__pycache__'))
    launcher = open(os.path.join(HERE, 'standalone', 'magnetometer_studio.py'), encoding='utf-8').read()
    assert launcher.count('BUNDLED_GRC_SHA256 = {}') == 1
    launcher = launcher.replace('BUNDLED_GRC_SHA256 = {}', 'BUNDLED_GRC_SHA256 = %r' % {GRC: sha(built[False]), GRC_S: sha(built[True])})
    open(os.path.join(sa, 'magnetometer_gui', 'magnetometer_studio.py'), 'w', encoding='utf-8', newline='\n').write(launcher)
    for f in os.listdir(os.path.join(HERE, 'standalone')):
        if f != 'magnetometer_studio.py':      # .bat and .txt files with Windows line ends: cmd.exe can miss a label without them
            t = open(os.path.join(HERE, 'standalone', f), encoding='utf-8').read()
            open(os.path.join(sa, f), 'w', encoding='utf-8', newline='\r\n').write(t)
    for t in texts:
        shutil.copy2(os.path.join(root, t), sa)
    if draft:
        print('built (draft, no manuals)', root)
        return root, built
    shutil.copy2(mans['Standalone'], sa)
    man = os.path.join(root, 'Manuals')
    os.makedirs(man)
    for fn in mans.values():
        shutil.copy2(fn, man)
    py = os.path.join(root, 'python')
    os.makedirs(os.path.join(py, 'viewer', 'lib'))
    for n in SMALL + ['mg_gui']:
        shutil.copy2(os.path.join(HERE, 'blocks', n + '.py'), py)
    shutil.copy2(os.path.join(HERE, 'spd_reader.py'), py)
    shutil.copy2(MODEL, py)
    shutil.copy2(os.path.join(HERE, 'viewer', 'index.html'), os.path.join(py, 'viewer'))
    for f in ('three.min.js', 'OrbitControls.js'):
        shutil.copy2(os.path.join(HERE, 'viewer', 'lib', f), os.path.join(py, 'viewer', 'lib'))
    shutil.copytree(RESULTS, os.path.join(root, RESULTS_NAME), ignore=shutil.ignore_patterns('cache', '*.log'))
    open(os.path.join(root, RESULTS_NAME, 'INVENTED_EXAMPLE_READ_ME.txt'), 'w', encoding='utf-8').write(EXAMPLE_READ_ME)
    bs = os.path.join(root, 'build_scripts')
    os.makedirs(os.path.join(bs, 'build_parts'))
    for f in ('build_release.py', 'manuals/make_manuals.py', 'build_parts/readme_text.txt', 'build_parts/' + os.path.basename(LICHFIELD)):
        shutil.copy2(os.path.join(HERE, f), os.path.join(bs, f if f.startswith('build_parts') else os.path.basename(f)))
    for f in glob.glob(os.path.join(HERE, 'tests', '*.py')):
        shutil.copy2(f, bs)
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
    elif sys.argv[1:2] in (['draft'], ['build']):
        main(sys.argv[2], draft=sys.argv[1] == 'draft')
    else:
        print(__doc__)
