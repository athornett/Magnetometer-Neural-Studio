# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_gui - the window: tabs Run, Results, Instrument, Offline bundle, About.
install(window, core) adds them to the flowgraph's window (GNU Radio Companion or the Standalone engine).
Builds on: mg_core (all the calculations), mg_viewer_html (the 3D page)."""
import os
import sys
import json
import time
import threading
import traceback
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

_THIS = 'mg_gui'      # this module's block ID

SETTINGS = ('LRO', 'Magnetometer_Neural_Studio')
ACC = '#3ee0b0'
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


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
    ax.title.set_color('#eef2f8')


class App(object):
    def __init__(self, win, core, html_mod=None, manual=''):
        self.win, self.core, self.html_mod, self.manual = win, core, html_mod, manual
        self.res = None
        self.sig = _Signals()
        self.sig.log.connect(self._append)
        self.sig.done.connect(self._finished)
        self.qs = QtCore.QSettings(*SETTINGS)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._tab_run(), 'Run')
        self.tabs.addTab(self._tab_results(), 'Results')
        self.tabs.addTab(self._tab_instrument(), 'Instrument')
        self.tabs.addTab(self._tab_bundle(), 'Offline bundle')
        self.tabs.addTab(self._tab_about(), 'About')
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
            'Reads the magnetometer\'s Radio-SkyPipe files (.spd, any folder depth), works out the sensor\'s state '
            'minute by minute (in range, off scale, steps, spikes), looks for the daily (Sq) variation, trains the '
            'neural network of local magnetic activity, then writes the interactive 3D model and opens it in your '
            'web browser. The first run reduces every file once (about a second a day of fast data); later runs reuse it.')
        intro.setWordWrap(True)
        v.addWidget(intro)
        c = self.core
        self.e_data = QtWidgets.QLineEdit(self.qs.value('data', c.DEFAULT_DATA_DIR))
        self._row(v, 'Data folder (.spd files)', self.e_data, self._browse(self.e_data))
        default_out = os.path.join(os.path.dirname(self.e_data.text().rstrip('\\/')), 'Magnetometer_Model', 'output')
        self.e_out = QtWidgets.QLineEdit(self.qs.value('out', default_out))
        self._row(v, 'Output folder', self.e_out, self._browse(self.e_out))
        st = c.SETTINGS
        self.s_lo = QtWidgets.QDoubleSpinBox(); self.s_lo.setDecimals(3); self.s_lo.setRange(-10, 10); self.s_lo.setValue(float(self.qs.value('lo', st['rail_low'])))
        self.s_hi = QtWidgets.QDoubleSpinBox(); self.s_hi.setDecimals(3); self.s_hi.setRange(-10, 10); self.s_hi.setValue(float(self.qs.value('hi', st['rail_high'])))
        self._row(v, 'Off scale below (V)', self.s_lo)
        self._row(v, 'Off scale above (V)', self.s_hi)
        self.s_step = QtWidgets.QDoubleSpinBox(); self.s_step.setDecimals(3); self.s_step.setRange(0.005, 2); self.s_step.setValue(float(self.qs.value('step', st['step_min_v'])))
        self._row(v, 'Smallest jump counted (V)', self.s_step)
        self.c_mode = QtWidgets.QComboBox(); self.c_mode.addItems(['Train the network on this data', 'Use a saved model (.mgnn)'])
        self._row(v, 'Neural network', self.c_mode)
        self.e_model = QtWidgets.QLineEdit(self.qs.value('model', ''))
        self._row(v, 'Saved model', self.e_model, self._browse(self.e_model, folder=False))
        h = QtWidgets.QHBoxLayout()
        self.b_run = QtWidgets.QPushButton('Run the model')
        self.b_run.setStyleSheet('QPushButton{background:%s;color:#04120d;font-weight:bold;padding:8px 18px}' % ACC)
        self.b_run.clicked.connect(self.run)
        self.b_open = QtWidgets.QPushButton('Open the 3D model')
        self.b_open.clicked.connect(self.open3d)
        self.b_folder = QtWidgets.QPushButton('Open the output folder')
        self.b_folder.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.e_out.text())))
        for b in (self.b_run, self.b_open, self.b_folder):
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

    def _settings(self):
        return {'rail_low': self.s_lo.value(), 'rail_high': self.s_hi.value(), 'step_min_v': self.s_step.value()}

    def run(self):
        data, out = self.e_data.text().strip(), self.e_out.text().strip()
        if not os.path.isdir(data):
            QtWidgets.QMessageBox.warning(self.win, 'Magnetometer Neural Studio', 'The data folder does not exist:\n%s' % data)
            return
        for k, val in (('data', data), ('out', out), ('lo', self.s_lo.value()), ('hi', self.s_hi.value()),
                       ('step', self.s_step.value()), ('model', self.e_model.text())):
            self.qs.setValue(k, val)
        use_saved = self.c_mode.currentIndex() == 1
        mp = self.e_model.text().strip() if use_saved else None
        if use_saved and not os.path.exists(mp or ''):
            QtWidgets.QMessageBox.warning(self.win, 'Magnetometer Neural Studio', 'Choose a saved .mgnn model first.')
            return
        st = self._settings()
        html = self.html_mod.page() if self.html_mod else None
        libs = self.html_mod.libs() if self.html_mod else None
        self.b_run.setEnabled(False)
        self._append('Starting: %s -> %s' % (data, out))

        def work():
            try:
                r = self.core.run(data, out, model_path=mp, train=not use_saved, settings=st,
                                  progress=lambda s: self.sig.log.emit(s), html=html, libs=libs)
                self.sig.done.emit(r, None)
            except Exception as ex:
                traceback.print_exc()
                self.sig.done.emit(None, ex)
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, r, ex):
        self.b_run.setEnabled(True)
        if ex is not None:
            self._append('FAILED: %s' % ex)
            if 'torch' in str(ex):
                self._append('Training needs PyTorch: install it (see the manual), or use a saved model.')
            return
        self.res = r
        self._draw_results()
        self._draw_instrument()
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
        P = N.predict(model, H)
        fig = self.fig_r
        fig.clear()
        hod = H.hour % 24
        wd = ((H.hour // 24) + 3) % 7
        cols = ['#3ee0b0', '#7fc4ff']
        ax = fig.add_subplot(2, 2, 1)
        for c in range(r.F.nch):
            m = H.ch == c
            if not m.any():
                continue
            o = [H.jumps[m & (hod == k)].sum() / max(H.minutes[m & (hod == k)].sum(), 1) * 60 for k in range(24)]
            q = [P['jumps_net'][m & (hod == k)].sum() / max(H.minutes[m & (hod == k)].sum(), 1) * 60 for k in range(24)]
            ax.bar(np.arange(24) + (c - 0.5) * 0.4, o, 0.4, color=cols[c], alpha=0.75, label='CH%d observed' % (c + 1))
            ax.plot(range(24), q, color=cols[c], lw=2, label='CH%d network' % (c + 1))
        ax.set_xlabel('hour of day (UT)'); ax.set_ylabel('jumps per in-range hour')
        ax.set_title('Local magnetic disturbance through the day', fontsize=9)
        ax.legend(fontsize=7, facecolor='#0d1428', labelcolor='#eef2f8')
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 2)
        for c in range(r.F.nch):
            m = H.ch == c
            if not m.any():
                continue
            o = [H.jumps[m & (wd == k)].sum() / max(H.minutes[m & (wd == k)].sum(), 1) * 60 for k in range(7)]
            ax.bar(np.arange(7) + (c - 0.5) * 0.4, o, 0.4, color=cols[c], label='CH%d' % (c + 1))
        ax.set_xticks(range(7)); ax.set_xticklabels(WEEKDAYS)
        ax.set_ylabel('jumps per in-range hour')
        ax.set_title('... and through the week', fontsize=9)
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 3)
        met = model.get('metrics', {})
        names = ['train', 'stop', 'test']
        x = np.arange(3)
        ax.bar(x - 0.2, [100 * met.get(k, {}).get('jumps_explained_rhythm', 0) for k in names], 0.4, color='#8d99b3', label='rhythm model')
        ax.bar(x + 0.2, [100 * met.get(k, {}).get('jumps_explained_network', 0) for k in names], 0.4, color=ACC, label='neural network')
        ax.axhline(0, color='#9fb0c8', lw=0.6)
        ax.set_xticks(x); ax.set_xticklabels(['training weeks', 'stopping weeks', 'test weeks'])
        ax.set_ylabel('% of hourly jump deviance explained')
        ax.legend(fontsize=7, facecolor='#0d1428', labelcolor='#eef2f8')
        _style_ax(ax)
        ax = fig.add_subplot(2, 2, 4)
        for c, dc in enumerate(r.daily):
            if 'mean_V' in dc:
                lt = np.asarray(dc['lt_hours'])
                mu, se = 1000 * np.asarray(dc['mean_V']), 1000 * np.asarray(dc['se_V'])
                ax.plot(lt, mu, color=cols[c], label='CH%d, %d days' % (c + 1, dc['days']))
                ax.fill_between(lt, mu - se, mu + se, color=cols[c], alpha=0.2)
        ax.set_xlabel('local time (h)'); ax.set_ylabel('mV (each day\'s line removed)')
        ax.set_title('Daily curve of the whole days in range (not reliable: see About)', fontsize=9)
        ax.legend(fontsize=7, facecolor='#0d1428', labelcolor='#eef2f8')
        _style_ax(ax)
        fig.tight_layout()
        self.can_r.draw()
        self.txt_r.setPlainText(json.dumps({'instrument': r.F.counts, 'metrics': model.get('metrics'),
                                            'daily_curve': [{k: d.get(k) for k in ('days', 'explained_in_sample', 'explained_left_out_days', 'sq_amplitude_V')} for d in r.daily]},
                                           indent=1, default=str))
        self.tabs.setCurrentIndex(1)

    # --------------------------------------------------------------------------------------------------- Instrument
    def _tab_instrument(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel('The state of the sensor every hour of every day (rows: days, columns: hours UT). Green: in '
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
            ax.set_xlabel('hour (UT)')
            ax.set_title('CH%d: in range %.1f%% of logged minutes' % (c + 1, 100.0 * r.F.counts[c]['good'] / max(r.F.counts[c]['logged'], 1)), fontsize=9)
            _style_ax(ax)
        fig.tight_layout()
        self.can_i.draw()

    # ----------------------------------------------------------------------------------------------- Offline bundle
    def _tab_bundle(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel(
            'Makes a folder (and a .zip) to give to someone else: the program, your 3D model and everything needed to '
            'install and run it on a Windows computer with no internet - the Miniforge Python installer, the Python '
            'packages (wheels) and the 3D library files. Making it needs an internet connection once. PyTorch '
            '(about 200 MB) is only needed for training a new network; viewing and re-running with a saved model '
            'do not need it.')
        t.setWordWrap(True)
        v.addWidget(t)
        self.e_bundle = QtWidgets.QLineEdit(self.qs.value('bundle', os.path.join(self.e_out.text(), 'offline_bundle')))
        self._row(v, 'Bundle folder', self.e_bundle, self._browse(self.e_bundle))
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
        out = self.e_out.text().strip()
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
        t = QtWidgets.QTextBrowser()
        t.setOpenExternalLinks(True)
        t.setPlainText(self.manual or 'See README.txt')
        return t


def install(win, core, html=None, manual=''):
    return App(win, core, html, manual)
