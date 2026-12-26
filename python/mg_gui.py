# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_gui - the window: tabs Run, Results, Instrument, Clock, Offline bundle, About.
install(window, core) adds them to the flowgraph's window (GNU Radio Companion or the Standalone engine).
New in V1.2: "Try the invented example" on the Run tab, a banner over everything made from it, a run without a network when
none can be trained, and an offline bundle that leaves your own results out unless you tick them.
Builds on: mg_core (all the calculations), mg_viewer_html (the 3D page), mg_default_model (the network), mg_manual."""
import os
import sys
import json
import time
import threading
import traceback
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

_THIS = 'mg_gui'      # this module's block ID

SETTINGS = ('LRO', 'Magnetometer_Neural_Studio_V1.3')      # earlier versions keep their own settings and output folders
TITLE = 'Magnetometer Neural Studio'
ACC = '#3ee0b0'
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
CH_COLS = ['#3ee0b0', '#7fc4ff']                    # CH1, CH2
RECORDED, USED = '#e76624', '#338ced'               # Clock tab: as recorded, as used
CLOCKS = [('uk', 'UK clock time (GMT / BST): put the times right (normal)'),
          ('utc', 'UTC: put right only SkyPipe\'s own time setting, if it is not 0'),
          ('until', 'UK clock time at first, UTC from the day given here'),
          ('recorded', 'Leave the times as recorded in the files')]
CLOCK_TIP = ("Radio-SkyPipe takes a fixed number of hours off the PC's clock and calls the result UT. On a PC that follows UK\n"
             "clock time that is an hour out whenever the setting does not match the season. The program reads the setting\n"
             "stored in each file and works out UTC. Your files are never changed.\n"
             "Choose the clock that the logging PC followed. On a PC that runs on UTC with SkyPipe's setting at 0 the files\n"
             "already hold UTC, and nothing is changed.\n"
             "The Clock tab checks every file against the moment Windows saved it.")


EXAMPLE_BANNER = 'INVENTED EXAMPLE: these results come from recordings made up by the program. Nothing in them was measured.'
EXAMPLE_NET_BANNER = ('The neural network used here learned the pattern of an INVENTED EXAMPLE, not of your place: what it says about hours '
                      'and days means nothing for your recordings. Train a network on them instead.')


class _Signals(QtCore.QObject):
    log = QtCore.pyqtSignal(str)
    done = QtCore.pyqtSignal(object, object)


def _canvas():
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(8, 4), facecolor='#0d1428')
    return fig, FigureCanvasQTAgg(fig)


def _style_ax(ax):
    ax.set_facecolor('#070b16')
    for s in ax.spines.values():
        s.set_color('#22304f')
    ax.tick_params(colors='#9fb0c8', labelsize=8)
    ax.xaxis.label.set_color('#9fb0c8')
    ax.yaxis.label.set_color('#9fb0c8')
    ax.xaxis.label.set_size(8)
    ax.yaxis.label.set_size(8)
    ax.title.set_color('#eef2f8')


def _legend(ax, **k):
    ax.legend(fontsize=7, facecolor='#0d1428', edgecolor='#22304f', labelcolor='#eef2f8', **k)


def app_folder():
    """A folder of the program's own, for the manuals it opens."""
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~/.local/share')
    d = os.path.join(base, 'Magnetometer_Neural_Studio', 'V1.3')
    os.makedirs(d, exist_ok=True)
    return d


class App(object):
    def __init__(self, win, core, html_mod=None, manual='', docs=None, model=None):
        self.win, self.core, self.html_mod, self.manual = win, core, html_mod, manual
        self.docs, self.model = docs or [], model
        self.res = None
        self.sig = _Signals()
        self.sig.log.connect(self._append)
        self.sig.done.connect(self._finished)
        self.qs = QtCore.QSettings(*SETTINGS)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._tab_run(), 'Run')
        self.tabs.addTab(self._tab_results(), 'Results')
        self.tabs.addTab(self._tab_instrument(), 'Instrument')
        self.tabs.addTab(self._tab_clock(), 'Clock')
        self.tabs.addTab(self._tab_bundle(), 'Offline bundle')
        self.tabs.addTab(self._tab_about(), 'About')
        self.l_mark = QtWidgets.QLabel('')
        self.l_mark.setWordWrap(True)
        self.l_mark.setStyleSheet('QLabel{background:#ffd166;color:#1a1200;font-weight:bold;padding:6px 10px;border-radius:3px}')
        self.l_mark.hide()
        win.top_layout.addWidget(self.l_mark)
        win.top_layout.addWidget(self.tabs, 1)

    # ---------------------------------------------------------------------------------------------------------- Run
    def _row(self, lay, label, widget, button=None):
        h = QtWidgets.QHBoxLayout()
        lab = QtWidgets.QLabel(label)
        lab.setMinimumWidth(210)
        h.addWidget(lab)
        h.addWidget(widget, 1)
        if button:
            h.addWidget(button)
        lay.addLayout(h)

    def _browse(self, edit, folder=True):
        def go():
            if folder:
                d = QtWidgets.QFileDialog.getExistingDirectory(self.win, 'Choose a folder', edit.text())
            else:
                d, _ = QtWidgets.QFileDialog.getOpenFileName(self.win, 'Choose a model', edit.text(),
                                                             'Magnetometer models (*.mgnn)')
            if d:
                edit.setText(d)
        b = QtWidgets.QPushButton('Browse...')
        b.clicked.connect(go)
        return b

    def _tab_run(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        intro = QtWidgets.QLabel(
            'Reads the magnetometer\'s Radio-SkyPipe files (.spd, any folder depth), puts their times right (UTC), works '
            'out the sensor\'s state minute by minute (in range, off scale, steps, spikes), looks for the daily (Sq) '
            'variation, trains a neural network of local magnetic activity on your recordings (or uses a saved one), then writes '
            'the interactive 3D model and opens it in your web browser. The first run reads every file once (a few seconds for a '
            'day of fast data); later runs reuse what it read. Your files are never changed. No recordings yet? Press "Try the '
            'invented example".')
        intro.setWordWrap(True)
        v.addWidget(intro)
        c = self.core
        self.e_data = QtWidgets.QLineEdit(self.qs.value('data', c.DEFAULT_DATA_DIR))
        self._row(v, 'Data folder (.spd files)', self.e_data, self._browse(self.e_data))
        default_out = os.path.join(os.path.dirname(self.e_data.text().rstrip('\\/')), 'Magnetometer_Model', 'output_V1.3')
        self.e_out = QtWidgets.QLineEdit(self.qs.value('out', default_out))
        self._row(v, 'Output folder', self.e_out, self._browse(self.e_out))
        self.c_clock = QtWidgets.QComboBox()
        for key, text in CLOCKS:
            self.c_clock.addItem(text, key)
        self.c_clock.setToolTip(CLOCK_TIP)
        self.d_utc = QtWidgets.QDateEdit()
        self.d_utc.setCalendarPopup(True)
        self.d_utc.setDisplayFormat('d MMM yyyy')
        self.d_utc.setToolTip('The first day on which the PC ran on UTC: files that begin before it are taken as UK clock time.')
        d = QtCore.QDate.fromString(str(self.qs.value('utc_from', '')), 'yyyy-MM-dd')
        self.d_utc.setDate(d if d.isValid() else QtCore.QDate.currentDate())
        self.c_clock.currentIndexChanged.connect(lambda *_: self.d_utc.setEnabled(self.c_clock.currentData() == 'until'))
        self.c_clock.setCurrentIndex(max(0, self.c_clock.findData(str(self.qs.value('clock', 'uk')))))
        self.d_utc.setEnabled(self.c_clock.currentData() == 'until')
        self._row(v, 'Clock of the logging PC', self.c_clock, self.d_utc)
        st = c.SETTINGS
        self.s_lo = QtWidgets.QDoubleSpinBox(); self.s_lo.setDecimals(3); self.s_lo.setRange(-10, 10); self.s_lo.setValue(float(self.qs.value('lo', st['rail_low'])))
        self.s_hi = QtWidgets.QDoubleSpinBox(); self.s_hi.setDecimals(3); self.s_hi.setRange(-10, 10); self.s_hi.setValue(float(self.qs.value('hi', st['rail_high'])))
        self._row(v, 'Off scale below (V)', self.s_lo)
        self._row(v, 'Off scale above (V)', self.s_hi)
        self.s_step = QtWidgets.QDoubleSpinBox(); self.s_step.setDecimals(3); self.s_step.setRange(0.005, 2); self.s_step.setValue(float(self.qs.value('step', st['step_min_v'])))
        self._row(v, 'Smallest jump counted (V)', self.s_step)
        self.c_mode = QtWidgets.QComboBox()
        self.c_mode.addItem('Train a new network on these recordings (normal; needs PyTorch)', 'train')
        self.c_mode.addItem('Use a saved network (.mgnn)', 'saved')
        if self.model:
            self.c_mode.addItem('Use the network of the invented example (only to try the program out)', 'inside')
        self.c_mode.setToolTip('A network is only good for the place it was trained at: train one on your own recordings, then you can use it '
                               'again as a saved network.\nWithout PyTorch, or with too few hours in range, everything but the network is done.\n'
                               'The network inside the program learned an invented example. It says nothing about your place.')
        self.c_mode.setCurrentIndex(max(0, self.c_mode.findData(str(self.qs.value('mode', 'train')))))
        self._row(v, 'Neural network', self.c_mode)
        self.e_model = QtWidgets.QLineEdit(self.qs.value('model', ''))
        b_model = self._browse(self.e_model, folder=False)
        self._row(v, 'Saved network', self.e_model, b_model)
        both = lambda *_: [w_.setEnabled(self.c_mode.currentData() == 'saved') for w_ in (self.e_model, b_model)]
        self.c_mode.currentIndexChanged.connect(both)
        both()
        h = QtWidgets.QHBoxLayout()
        self.b_run = QtWidgets.QPushButton('Run the model')
        self.b_run.setStyleSheet('QPushButton{background:%s;color:#04120d;font-weight:bold;padding:8px 18px}' % ACC)
        self.b_run.clicked.connect(lambda *_: self.run())
        self.b_example = QtWidgets.QPushButton('Try the invented example')
        self.b_example.setToolTip('Makes recordings that were never measured (about 150 MB) and runs the program on them, to show what it does.')
        self.b_example.clicked.connect(lambda *_: self.try_example())
        self.b_open = QtWidgets.QPushButton('Open the 3D model')
        self.b_open.clicked.connect(self.open3d)
        self.b_folder = QtWidgets.QPushButton('Open the output folder')
        self.b_folder.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.e_out.text())))
        for b in (self.b_run, self.b_example, self.b_open, self.b_folder):
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.logbox = QtWidgets.QPlainTextEdit()
        self.logbox.setReadOnly(True)
        self.logbox.setStyleSheet('QPlainTextEdit{background:#070b16;color:#d8e2f0;font-family:Consolas,monospace}')
        v.addWidget(self.logbox, 1)
        return w

    def _append(self, s):
        self.logbox.appendPlainText('%s  %s' % (time.strftime('%H:%M:%S'), s))
        print('Magnetometer Neural Studio:', s, flush=True)

    def clock(self):
        """(clock, utc_from) for the program: 'uk', 'utc' or 'recorded', and None or 'YYYY-MM-DD'"""
        k = self.c_clock.currentData()
        return ('uk', str(self.d_utc.date().toString('yyyy-MM-dd'))) if k == 'until' else (k, None)

    def _settings(self):
        return {'rail_low': self.s_lo.value(), 'rail_high': self.s_hi.value(), 'step_min_v': self.s_step.value()}

    def example_folder(self):
        """Where the invented example goes: beside the output folder, or in Documents if that drive is not there."""
        base = os.path.dirname(self.e_out.text().strip().rstrip('\\/'))
        if os.path.basename(base).startswith('Invented_example_'):            # it is open already
            return base
        if not os.path.isdir(os.path.splitdrive(os.path.abspath(base))[0] + os.sep):
            base = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)
        return os.path.join(base, 'Invented_example_V1.3')

    def try_example(self):
        """Makes the invented recordings, if they are not there yet, and runs the program on them with the network inside it."""
        d = self.example_folder()
        if QtWidgets.QMessageBox.question(
                self.win, TITLE, 'This writes about 150 MB of invented recordings to\n\n%s\n\nand runs the program on them, which takes a few '
                'minutes. Nothing in them was measured. They are only there to show what the program does.\n\nGo on?' % d) != QtWidgets.QMessageBox.Yes:
            return
        self.e_data.setText(os.path.join(d, 'recordings'))
        self.e_out.setText(os.path.join(d, 'results'))
        self.c_clock.setCurrentIndex(self.c_clock.findData('uk'))
        st = self.core.SETTINGS
        for box, key in ((self.s_lo, 'rail_low'), (self.s_hi, 'rail_high'), (self.s_step, 'step_min_v')):
            box.setValue(float(st[key]))
        if self.model:
            self.c_mode.setCurrentIndex(self.c_mode.findData('inside'))
        self.run(example=True)

    def run(self, example=False):
        data, out = self.e_data.text().strip(), self.e_out.text().strip()
        if not example and not os.path.isdir(data):
            QtWidgets.QMessageBox.warning(self.win, TITLE, 'The data folder does not exist:\n%s' % data)
            return
        if not example:                                # the example leaves your own choices as they were saved
            for k, val in (('data', data), ('out', out), ('lo', self.s_lo.value()), ('hi', self.s_hi.value()),
                           ('step', self.s_step.value()), ('model', self.e_model.text()), ('clock', self.c_clock.currentData()),
                           ('utc_from', self.d_utc.date().toString('yyyy-MM-dd')), ('mode', self.c_mode.currentData())):
                self.qs.setValue(k, val)
        mode = self.c_mode.currentData()
        mp = self.e_model.text().strip() if mode == 'saved' else None
        if mode == 'saved' and not os.path.exists(mp or ''):
            QtWidgets.QMessageBox.warning(self.win, TITLE, 'Choose a saved .mgnn network first.')
            return
        st = self._settings()
        clock, utc_from = self.clock()
        inside = dict(self.model) if mode == 'inside' else None
        html = self.html_mod.page() if self.html_mod else None
        libs = self.html_mod.libs() if self.html_mod else None
        self.b_run.setEnabled(False)
        self.b_example.setEnabled(False)
        self._append('Starting: %s -> %s' % (data, out))

        def work():
            try:
                if example:
                    self.core.make_example(data, lambda s: self.sig.log.emit(s))
                r = self.core.run(data, out, model_path=mp, train=mode == 'train', settings=st,
                                  progress=lambda s: self.sig.log.emit(s), html=html, libs=libs, clock=clock,
                                  utc_from=utc_from, model=inside)
                self.sig.done.emit(r, None)
            except Exception as ex:
                traceback.print_exc()
                self.sig.done.emit(None, ex)
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, r, ex):
        self.b_run.setEnabled(True)
        self.b_example.setEnabled(True)
        if ex is not None:
            self._append('FAILED: %s' % ex)
            return
        self.res = r
        self.l_mark.setText(EXAMPLE_BANNER if r.report['invented_example'] else
                            EXAMPLE_NET_BANNER if r.model and r.model.get('invented') else '')
        self.l_mark.setVisible(bool(self.l_mark.text()))
        self._draw_results()
        self._draw_instrument()
        self._draw_clock()
        self.open3d()

    def open3d(self):
        fn = os.path.join(self.e_out.text().strip(), '3D_model', 'index.html')
        if os.path.exists(fn):
            self.core.open_viewer(fn)
        else:
            self._append('No 3D model yet: press Run the model first.')

    # ------------------------------------------------------------------------------------------------------ Results
    def _tab_results(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        self.fig_r, self.can_r = _canvas()
        v.addWidget(self.can_r, 1)
        self.txt_r = QtWidgets.QPlainTextEdit()
        self.txt_r.setReadOnly(True)
        self.txt_r.setMaximumHeight(170)
        self.txt_r.setFont(QtGui.QFont('Consolas', 9))
        v.addWidget(self.txt_r)
        return w

    def _draw_results(self):
        r = self.res
        H, model, N = r.H, r.model, self.core
        P = N.predict(model, H) if model else None
        fig = self.fig_r
        fig.clear()
        prof = [N.activity_profile(H, c) for c in range(r.F.nch)]            # by UK clock time
        ax = fig.add_subplot(2, 2, 1)
        for c in range(r.F.nch):
            if not (H.ch == c).any():
                continue
            ax.bar(np.arange(24) + (c - 0.5) * 0.4, prof[c][0], 0.36, color=CH_COLS[c], alpha=0.75, label='CH%d observed' % (c + 1))
            if P:
                ax.plot(range(24), N.activity_profile(H, c, P['jumps_net'])[0], color=CH_COLS[c], lw=2, label='CH%d network' % (c + 1))
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlabel('hour of day (UK clock time)'); ax.set_ylabel('jumps per in-range hour')
        ax.set_title('Local magnetic disturbance through the day', fontsize=9)
        if ax.get_legend_handles_labels()[0]:
            _legend(ax, ncol=2)
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 2)
        for c in range(r.F.nch):
            if (H.ch == c).any():
                ax.bar(np.arange(7) + (c - 0.5) * 0.4, prof[c][1], 0.36, color=CH_COLS[c], alpha=0.75, label='CH%d' % (c + 1))
        ax.set_xticks(range(7)); ax.set_xticklabels(WEEKDAYS)
        ax.set_ylabel('jumps per in-range hour')
        ax.set_title('... and through the week', fontsize=9)
        if ax.get_legend_handles_labels()[0]:
            _legend(ax)
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 3)
        met = model.get('metrics', {}) if model else {}
        names = ['train', 'stop', 'test']
        x = np.arange(3)
        ax.bar(x - 0.2, [100 * met.get(k, {}).get('jumps_explained_rhythm', 0) for k in names], 0.4, color='#8d99b3', label='rhythm model')
        ax.bar(x + 0.2, [100 * met.get(k, {}).get('jumps_explained_network', 0) for k in names], 0.4, color=ACC, label='neural network')
        ax.axhline(0, color='#9fb0c8', lw=0.6)
        ax.set_xticks(x); ax.set_xticklabels(['training weeks', 'stopping weeks', 'test weeks'])
        ax.set_ylabel('% of hourly jump deviance explained')
        lo, hi = ax.get_ylim(); ax.set_ylim(lo, hi + 0.3 * (hi - lo))          # room for the legend
        ax.set_title('The network: %s' % (model.get('name') or os.path.basename(r.model_path)) if model else 'No neural network in this run (see the Run tab)', fontsize=9)
        _legend(ax)
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 4)
        for c, dc in enumerate(r.daily):
            if 'mean_V' in dc:
                lt = np.asarray(dc['lt_hours'])
                mu, se = 1000 * np.asarray(dc['mean_V']), 1000 * np.asarray(dc['se_V'])
                ax.plot(lt, mu, color=CH_COLS[c], lw=2, label='CH%d, %d days: explains %.0f%% of a day left out'
                        % (c + 1, dc['days'], 100 * dc['explained_left_out_days']))
                ax.fill_between(lt, mu - se, mu + se, color=CH_COLS[c], alpha=0.2)
        ax.set_xticks(range(0, 25, 3))
        ax.set_xlabel('local solar time (h)'); ax.set_ylabel('mV (each day\'s line removed)')
        ax.set_title('Daily curve of the whole days in range (0% = no better than a flat line)', fontsize=9)
        if ax.get_legend_handles_labels()[0]:
            _legend(ax)
        _style_ax(ax)
        fig.tight_layout()
        self.can_r.draw()
        self.txt_r.setPlainText(json.dumps({'clock': r.R['clock'].get('text'), 'instrument': r.F.counts, 'network': model.get('name') if model else r.report['model_note'], 'metrics': met,
                                            'daily_curve': [{k: d.get(k) for k in ('days', 'explained_in_sample', 'explained_left_out_days', 'sq_amplitude_V')} for d in r.daily]},
                                           indent=1, default=str))
        self.tabs.setCurrentIndex(1)

    # --------------------------------------------------------------------------------------------------- Instrument
    def _tab_instrument(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel('The state of the sensor every hour of every day (rows: days, columns: hours UTC). Green: in '
                             'range; orange: stuck at the top limit; blue: stuck at the bottom limit; red: in range '
                             'with jumps; dark: nothing logged.')
        t.setWordWrap(True)
        v.addWidget(t)
        self.fig_i, self.can_i = _canvas()
        v.addWidget(self.can_i, 1)
        return w

    def _draw_instrument(self):
        r = self.res
        V = self.core
        hc = V.health_codes(r.F)
        fig = self.fig_i
        fig.clear()
        from matplotlib.colors import ListedColormap
        cm = ListedColormap(['#1a2238', '#3ee0b0', '#ff9a3c', '#5b6cff', '#ff4d6d'])
        for c in range(r.F.nch):
            a = np.array(hc['ch'][c]).reshape(hc['nd'], 24)
            img = np.zeros_like(a)
            img[a >= 0] = 1
            img[a == 20] = 2
            img[a == 50] = 3
            img[(a >= 30) & (a < 40)] = 4
            ax = fig.add_subplot(1, r.F.nch, c + 1)
            ax.imshow(img, aspect='auto', cmap=cm, vmin=0, vmax=4, interpolation='nearest')
            ticks = [k for k in range(hc['nd']) if np.datetime64(hc['d0'] + k, 'D').astype(object).day == 1]
            ax.set_yticks(ticks)
            ax.set_yticklabels([str(np.datetime64(hc['d0'] + k, 'D'))[:7] for k in ticks], fontsize=7)
            ax.set_xticks([0, 6, 12, 18, 23])
            ax.set_xlabel('hour (UTC)')
            ax.set_title('CH%d: in range %.1f%% of logged minutes' % (c + 1, 100.0 * r.F.counts[c]['good'] / max(r.F.counts[c]['logged'], 1)), fontsize=9)
            _style_ax(ax)
        fig.tight_layout()
        self.can_i.draw()

    # -------------------------------------------------------------------------------------------------------- Clock
    def _tab_clock(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel(
            'What was done to the times of every file, and a check of it: Windows saves a recording within a minute or so of '
            'its last reading, so a file whose clock is right ends at (nearly) 0 minutes. A file an hour slow ends 60 minutes '
            'before it was saved. Copied files may have lost their save time; they cannot be checked and are left out here.')
        t.setWordWrap(True)
        v.addWidget(t)
        self.fig_c, self.can_c = _canvas()
        v.addWidget(self.can_c, 3)
        h = QtWidgets.QHBoxLayout()
        self.txt_c = QtWidgets.QPlainTextEdit('Press Run the model on the Run tab: what was done to the times is shown here.')
        self.txt_c.setReadOnly(True)
        self.txt_c.setFont(QtGui.QFont('Consolas', 9))
        h.addWidget(self.txt_c, 1)
        right = QtWidgets.QVBoxLayout()
        self.k_changed = QtWidgets.QCheckBox('Only the files whose times were changed')
        self.k_changed.toggled.connect(self._fill_clock)
        right.addWidget(self.k_changed)
        self.tab_c = QtWidgets.QTableWidget(0, 5)
        self.tab_c.setHorizontalHeaderLabels(['File', 'SkyPipe setting (h)', 'Minutes added', 'Last reading (UTC)', 'Saved after (min)'])
        self.tab_c.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tab_c.verticalHeader().setVisible(False)
        right.addWidget(self.tab_c, 1)
        h.addLayout(right, 1)
        v.addLayout(h, 2)
        return w

    def _fill_clock(self, *_):
        rows = self.res.R['clock_rows'] if self.res else []
        if self.k_changed.isChecked():
            rows = [q for q in rows if q['added_min']]
        self.tab_c.setRowCount(len(rows))
        for i, q in enumerate(rows):
            gap = (q['saved'] - q['end_utc']) / 60.0
            for j, text in enumerate((q['file'], '%d' % q['setting_h'], '%+d' % q['added_min'] if q['added_min'] else '0',
                                      str(np.datetime64(int(round(q['end_utc'])), 's')).replace('T', ' '),
                                      '%.1f' % gap if abs(gap) < 14 * 60 else 'copied file')):
                self.tab_c.setItem(i, j, QtWidgets.QTableWidgetItem(text))
        self.tab_c.resizeColumnsToContents()

    def _draw_clock(self):
        rows, ck = self.res.R['clock_rows'], self.res.R['clock']
        fig = self.fig_c
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        end = np.array([q['end_utc'] for q in rows]).astype('datetime64[s]')
        now = np.array([(q['saved'] - q['end_utc']) / 60.0 for q in rows])
        was = np.array([(q['saved'] - q['end_recorded']) / 60.0 for q in rows])
        ok = np.abs(now) < 14 * 60
        day = np.timedelta64(1, 'D')
        for p in ck['periods']:
            a, b = np.datetime64(p['first']), np.datetime64(p['last']) + day
            ax.axvspan(a, b, color='#22304f', alpha=0.6, lw=0)
            ax.annotate('%+d min' % p['minutes_added'], (a + (b - a) // 2, 1.0), xycoords=('data', 'axes fraction'), xytext=(0, -4),
                        textcoords='offset points', ha='center', va='top', color='#cfe2ff', fontsize=8)
        if ok.any():
            ax.plot(end[ok], was[ok], 'o', ms=5, mfc='none', mec=RECORDED, mew=1.2, label='with the times as recorded')
            ax.plot(end[ok], now[ok], 'o', ms=3.5, color=USED, label='with the times as used now')
            lo, hi = min(now[ok].min(), was[ok].min(), 0), max(now[ok].max(), was[ok].max(), 0)
            ax.set_ylim(lo - 0.15 * (hi - lo) - 3, hi + 0.3 * (hi - lo) + 3)
            _legend(ax, loc='center left')
        ax.set_yticks([y for y in range(-840, 841, 60) if ax.get_ylim()[0] <= y <= ax.get_ylim()[1]] if ok.any() else [])
        ax.grid(axis='y', color='#22304f', lw=0.8)
        ax.set_axisbelow(True)
        ax.set_ylabel('minutes')
        ax.set_title('Minutes from the last reading of each file to the moment Windows saved it (0 = the clock is right)', fontsize=9)
        _style_ax(ax)
        fig.tight_layout()
        self.can_c.draw()
        self.txt_c.setPlainText('\n'.join(ck['text']))
        self._fill_clock()

    # ----------------------------------------------------------------------------------------------- Offline bundle
    def _tab_bundle(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel(
            'Makes a folder (and a .zip) to give to someone else: the program and everything needed to install and run it on a '
            'Windows computer with no internet - the Miniforge Python installer, the Python packages (wheels) and the 3D library '
            'files. Making it needs an internet connection once. PyTorch (about 200 MB) is only needed for training a new network; '
            'viewing and re-running with a saved model do not need it.\n\nYour own results are left out unless you tick the box. '
            'Think first: a magnetometer near a building also records what happens in it, so its results by hour and day can '
            'show when somebody is at home.')
        t.setWordWrap(True)
        v.addWidget(t)
        self.e_bundle = QtWidgets.QLineEdit(self.qs.value('bundle', os.path.join(self.e_out.text(), 'offline_bundle')))
        self._row(v, 'Bundle folder', self.e_bundle, self._browse(self.e_bundle))
        self.k_results = QtWidgets.QCheckBox('Include my results (the output folder on the Run tab: report, network and 3D model)')
        v.addWidget(self.k_results)
        self.k_torch = QtWidgets.QCheckBox('Include PyTorch (CPU), for training on the other computer')
        v.addWidget(self.k_torch)
        b = QtWidgets.QPushButton('Make the offline bundle')
        b.clicked.connect(self.make_bundle)
        v.addWidget(b)
        self.bundle_log = QtWidgets.QPlainTextEdit()
        self.bundle_log.setReadOnly(True)
        v.addWidget(self.bundle_log, 1)
        return w

    def make_bundle(self):
        dst = self.e_bundle.text().strip()
        self.qs.setValue('bundle', dst)
        out = self.e_out.text().strip() if self.k_results.isChecked() else None
        torch = self.k_torch.isChecked()
        sig = _Signals()
        sig.log.connect(lambda s: self.bundle_log.appendPlainText(s))
        self._bsig = sig

        def work():
            try:
                fn = self.core.make_offline_bundle(dst, out, with_torch=torch, progress=lambda s: sig.log.emit(s))
                sig.log.emit('Bundle ready: %s' % fn)
            except Exception as ex:
                traceback.print_exc()
                sig.log.emit('FAILED: %s' % ex)
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------------------------------------------- About
    def _tab_about(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        h = QtWidgets.QHBoxLayout()
        self.b_docs = []
        for d in self.docs:
            b = QtWidgets.QPushButton('Open: %s' % d['title'])
            b.setToolTip('Opens %s in Word (or whatever opens .docx files on this computer)' % d['name'])
            b.clicked.connect(lambda _=False, d=d: self.open_doc(d))
            h.addWidget(b)
            self.b_docs.append(b)
        h.addStretch(1)
        if self.docs:
            v.addLayout(h)
        t = QtWidgets.QPlainTextEdit(self.manual or 'See README.txt')
        t.setReadOnly(True)
        t.setFont(QtGui.QFont('Consolas', 9))
        v.addWidget(t, 1)
        return w

    def open_doc(self, d):
        """Writes a manual carried inside the program (title, name of the file, data) to a folder of its own and opens it."""
        fn = os.path.join(app_folder(), d['name'])
        try:
            old = b''
            if os.path.exists(fn):
                with open(fn, 'rb') as fh:
                    old = fh.read()
            if old != d['data']:
                with open(fn, 'wb') as fh:
                    fh.write(d['data'])
        except OSError as ex:                          # open in Word already: open that one again
            self._append('The manual could not be written again: %s' % ex)
        if not QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(fn)):
            self._append('Nothing on this computer opens .docx files. The manual is here: %s' % fn)
        return fn


def install(win, core, html=None, manual='', docs=None, model=None):
    return App(win, core, html, manual, docs, model)
