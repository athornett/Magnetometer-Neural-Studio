# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio V1.2 (251226) - writes the three Word manuals: GNU Radio, small blocks and Standalone.
  python make_manuals.py
The figures come from the report of the invented example and from build_parts/lichfield_figures...json; none is typed here. The
pictures come from manuals/img (make_pictures.py). Needs python-docx."""
import datetime, glob, json, os, re, sys
sys.dont_write_bytecode = True
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
import build_release as BR

IMG = os.path.join(HERE, 'img')
INK, HEAD, LINK, GREY, ORANGE = RGBColor(0x1c, 0x24, 0x30), RGBColor(0x1b, 0x1f, 0x3b), RGBColor(0x1f, 0x4e, 0x79), RGBColor(0x55, 0x55, 0x55), RGBColor(0xb8, 0x50, 0x10)
FULL = {'GRC': 'GNU Radio version', 'small_blocks': 'small-blocks version', 'Standalone': 'Standalone version'}
WIDTH = 16.6                                   # cm between the margins

# ----------------------------------------------------------------------------------------------------- the figures
NEW, LRO = BR._report(), BR.lichfield()       # the invented example; the few figures of the real recordings
CLK = NEW['clock']
P1 = lambda x: '%.1f%%' % (100 * x)
P0 = lambda x: '%.0f%%' % (100 * x)
NET = os.path.basename(BR.MODEL)


class Manual(object):
    """A Word document with the helpers used below. heads: the headings found in a first pass, for the contents."""

    def __init__(self, ed, heads=None):
        self.ed, self.heads, self.found, self.nb = ed, heads, [], 0
        d = self.d = docx.Document()
        s = d.sections[0]
        s.page_width, s.page_height = Cm(21), Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.2)
        s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.0)
        lang = OxmlElement('w:lang')
        for k in ('w:val', 'w:eastAsia'):
            lang.set(qn(k), 'en-GB')
        rpr = d.styles.element.find(qn('w:docDefaults')).find(qn('w:rPrDefault')).find(qn('w:rPr'))
        for old in rpr.findall(qn('w:lang')):
            rpr.remove(old)
        rpr.append(lang)
        for name, size, before, after, colour in (('Normal', 11, 0, 6, INK), ('Heading 1', 18, 20, 8, HEAD), ('Heading 2', 13.5, 14, 5, HEAD),
                                                  ('List Bullet', 11, 0, 3, INK), ('List Number', 11, 0, 3, INK), ('Caption', 9.5, 3, 12, GREY)):
            st = d.styles[name]
            st.font.name, st.font.size, st.font.color.rgb = 'Calibri', Pt(size), colour
            f = st.element.get_or_add_rPr().get_or_add_rFonts()
            for k in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
                f.set(qn(k), 'Calibri')
            for k in ('w:asciiTheme', 'w:hAnsiTheme', 'w:cstheme', 'w:eastAsiaTheme'):
                if f.get(qn(k)) is not None:
                    del f.attrib[qn(k)]
            st.font.bold, st.font.italic = name.startswith('Heading'), name == 'Caption'
            st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(before), Pt(after)
            st.paragraph_format.line_spacing = 1.08
            if name.startswith('Heading'):
                st.paragraph_format.keep_with_next = True
        c = d.styles['Caption'].paragraph_format
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        zoom = d.settings.element.find(qn('w:zoom'))
        if zoom is not None and zoom.get(qn('w:percent')) is None:
            zoom.set(qn('w:percent'), '100')
        comp = d.settings.element.find(qn('w:compat'))
        if comp is None:
            comp = OxmlElement('w:compat')
            d.settings.element.append(comp)
        cs = OxmlElement('w:compatSetting')
        for k, v in (('w:name', 'compatibilityMode'), ('w:uri', 'http://schemas.microsoft.com/office/word'), ('w:val', '15')):
            cs.set(qn(k), v)
        comp.append(cs)
        self.footer(s)

    # -- pieces of text: **bold**, `file names and commands`
    def runs(self, p, text, size=None, bold=None):
        for part in re.split(r'(\*\*.+?\*\*|`[^`]+`)', text):
            if not part:
                continue
            if part.startswith('**'):
                r = p.add_run(part[2:-2]); r.bold = True
            elif part.startswith('`'):
                r = p.add_run(part[1:-1]); r.font.name = 'Consolas'
                r._element.rPr.rFonts.set(qn('w:cs'), 'Consolas')
                r.font.size = Pt((size or 11) - 1.5)
                r._element.rPr.append(self._noproof())
                continue
            else:
                r = p.add_run(part)
            if size:
                r.font.size = Pt(size)
            if bold:
                r.bold = True
        return p

    def _noproof(self):
        return OxmlElement('w:noProof')

    def P(self, text, **k):
        p = self.runs(self.d.add_paragraph(), text)
        if k.get('keep'):
            p.paragraph_format.keep_with_next = True
        return p

    def B(self, *items):
        for t in items:
            self.runs(self.d.add_paragraph(style='List Bullet'), t)
        self._gap()

    def N(self, *items):
        num = self.d.part.numbering_part.numbering_definitions._numbering
        base = self.d.styles['List Number'].element.pPr.numPr.numId.val
        n = num.add_num(num.num_having_numId(base).abstractNumId.val)
        n.add_lvlOverride(ilvl=0).add_startOverride(1)
        for t in items:
            p = self.runs(self.d.add_paragraph(style='List Number'), t)
            pr = p._p.get_or_add_pPr().get_or_add_numPr()
            pr.get_or_add_ilvl().val = 0
            pr.get_or_add_numId().val = n.numId
        self._gap()

    def _gap(self):
        self.d.paragraphs[-1].paragraph_format.space_after = Pt(8)

    def H(self, level, text):
        self.nb += 1
        bid = '_mg_%d' % self.nb
        p = self.d.add_heading(level=level)
        for tag in ('w:bookmarkStart', 'w:bookmarkEnd'):
            e = OxmlElement(tag); e.set(qn('w:id'), str(self.nb))
            if tag.endswith('Start'):
                e.set(qn('w:name'), bid)
            p._p.append(e)
            if tag.endswith('Start'):
                p.add_run(text)
        self.found.append((level, text, bid))
        return p

    def H1(self, t, new_page=False):
        p = self.H(1, t)
        p.paragraph_format.page_break_before = new_page

    def H2(self, t):
        self.H(2, t)

    def CODE(self, *lines):
        for i, t in enumerate(lines):
            p = self.d.add_paragraph()
            r = p.add_run(t); r.font.name, r.font.size = 'Consolas', Pt(9.5)
            r._element.rPr.append(self._noproof())
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.space_after = Pt(1 if i < len(lines) - 1 else 8)
            p.paragraph_format.keep_with_next = i < len(lines) - 1

    def IMG(self, name, caption, width=WIDTH):
        fn = os.path.join(IMG, name)
        p = self.d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next, p.paragraph_format.space_before, p.paragraph_format.space_after = True, Pt(6), Pt(0)
        s = p.add_run().add_picture(fn, width=Cm(width))
        s._inline.docPr.set('descr', caption); s._inline.docPr.set('title', caption)
        self.runs(self.d.add_paragraph(style='Caption'), caption, size=9.5)

    def _shade(self, cell, fill):
        e = OxmlElement('w:shd')
        for k, v in (('w:val', 'clear'), ('w:color', 'auto'), ('w:fill', fill)):
            e.set(qn(k), v)
        cell._tc.get_or_add_tcPr().append(e)

    def _table(self, nr, widths):
        t = self.d.add_table(nr, len(widths), style='Table Grid')
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        pr = t._tbl.tblPr
        tw = pr.find(qn('w:tblW'))
        if tw is None:
            tw = OxmlElement('w:tblW'); pr.append(tw)
        tw.set(qn('w:type'), 'dxa'); tw.set(qn('w:w'), str(int(sum(widths) * 567)))
        b = OxmlElement('w:tblBorders')
        for k in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
            e = OxmlElement('w:' + k)
            for a, v in (('w:val', 'single'), ('w:sz', '4'), ('w:space', '0'), ('w:color', 'B4BCC8')):
                e.set(qn(a), v)
            b.append(e)
        lay = pr.find(qn('w:tblLayout'))           # the schema has an order: borders, layout, cell margins, look
        lay.addprevious(b)
        m = OxmlElement('w:tblCellMar')
        for k, v in (('top', 50), ('left', 100), ('bottom', 50), ('right', 100)):
            e = OxmlElement('w:' + k); e.set(qn('w:w'), str(v)); e.set(qn('w:type'), 'dxa'); m.append(e)
        lay.addnext(m)
        for i, g in enumerate(t._tbl.tblGrid.findall(qn('w:gridCol'))):
            g.set(qn('w:w'), str(int(widths[i] * 567)))
        for r in t.rows:
            for i, c in enumerate(r.cells):
                c.width = Cm(widths[i])
        return t

    def T(self, rows, widths, right=(), size=10):
        """A table with a heading row. right: the columns set to the right (numbers)."""
        t = self._table(len(rows), widths)
        for i, row in enumerate(rows):
            tr = t.rows[i]._tr.get_or_add_trPr()
            tr.append(OxmlElement('w:cantSplit'))
            if i == 0:
                tr.append(OxmlElement('w:tblHeader'))
            for j, text in enumerate(row):
                c = t.cell(i, j)
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                if j in right:
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                p.paragraph_format.keep_with_next = i == 0          # the heading row stays with the first row
                self.runs(p, str(text), size=size, bold=i == 0 or None)
                if i == 0:
                    self._shade(c, 'DCE6F2')
        self._after()

    def BOX(self, *lines, fill='FFF4D6'):
        t = self._table(1, [WIDTH])
        c = t.cell(0, 0)
        self._shade(c, fill)
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for i, l in enumerate(lines):
            p = c.paragraphs[0] if i == 0 else c.add_paragraph()
            p.paragraph_format.space_after = Pt(4 if i < len(lines) - 1 else 0)
            self.runs(p, l, size=10.5)
        self._after()

    def _after(self):
        p = self.d.add_paragraph()
        p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(4), Pt(6)

    def _field(self, p, code):
        for kind, text in (('begin', None), (None, code), ('separate', None), ('t', '1'), ('end', None)):
            r = p.add_run(); r.font.size = Pt(9); r.font.color.rgb = GREY
            if kind == 't':
                r.text = text
            elif kind is None:
                e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = ' %s ' % text; r._r.append(e)
            else:
                e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), kind); r._r.append(e)

    def footer(self, s):
        p = s.footer.paragraphs[0]
        p.paragraph_format.tab_stops.clear_all()
        p.paragraph_format.tab_stops.add_tab_stop(Cm(WIDTH), alignment=docx.enum.text.WD_TAB_ALIGNMENT.RIGHT)
        r = p.add_run('%s %s, %s\tPage ' % (BR.TITLE, BR.FULLVER, FULL[self.ed])); r.font.size = Pt(9); r.font.color.rgb = GREY
        self._field(p, 'PAGE')
        r = p.add_run(' of '); r.font.size = Pt(9); r.font.color.rgb = GREY
        self._field(p, 'NUMPAGES')
        s.different_first_page_header_footer = True

    def title(self):
        def line(text, size, colour, before=0, after=4, bold=False, italic=False):
            p = self.d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(before), Pt(after)
            r = p.add_run(text); r.font.size, r.font.color.rgb, r.bold, r.italic = Pt(size), colour, bold, italic
        line(BR.TITLE, 30, HEAD, 130, 8, bold=True)
        line('V1.2 BETA', 19, ORANGE)
        line('User manual - ' + FULL[self.ed], 16, INK, 10)
        line('25 December 2026 (251226)', 12.5, INK)
        line('The record of a UKRAA magnetometer: its clock put right, the instrument checked minute by minute, a neural network of '
             'local disturbance, and everything shown in 3D', 12.5, INK, 30, italic=True)
        line('Andrew Thornett - Lichfield Radio Observatory - astronomy.me.uk', 11.5, INK, 34)
        line('with the assistance of Claude AI (Anthropic)', 11.5, INK)
        line('Problems and ideas: contact@astronomy.me.uk', 11.5, LINK, 20)
        line('Free software: GNU Affero General Public License version 3 (AGPL-3.0-only)', 10.5, GREY, 20)

    def contents(self):
        p = self.d.add_paragraph(); p.paragraph_format.page_break_before = True
        r = p.add_run('Contents'); r.bold, r.font.size, r.font.color.rgb = True, Pt(16), HEAD
        p = self.d.add_paragraph(); r = p.add_run('In Word, Ctrl+click a line to go there; Alt+Left arrow comes back.')
        r.italic, r.font.size, r.font.color.rgb = True, Pt(9.5), GREY
        for level, text, bid in self.heads or []:
            p = self.d.add_paragraph()
            p.paragraph_format.left_indent = Cm(0 if level == 1 else 0.7)
            p.paragraph_format.space_before, p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(3 if level == 1 else 0), Pt(0.5), 1.0
            h = OxmlElement('w:hyperlink'); h.set(qn('w:anchor'), bid); h.set(qn('w:history'), '1')
            r = p.add_run(text); r.bold, r.font.size, r.font.color.rgb = level == 1, Pt(10.5 if level == 1 else 10), LINK
            p._p.remove(r._r); h.append(r._r); p._p.append(h)

    def save(self, fn):
        c = self.d.core_properties
        c.title = '%s %s - Manual: %s' % (BR.TITLE, BR.FULLVER, FULL[self.ed])
        c.author = c.last_modified_by = 'Andrew Thornett'
        c.subject, c.keywords = 'User manual', 'magnetometer, UKRAA, Radio-SkyPipe, neural network, GNU Radio'
        c.comments = 'Permanent BETA. GNU AGPL-3.0-only. Written with the assistance of Claude AI (Anthropic).'
        c.language = 'en-GB'
        c.created = c.modified = datetime.datetime(2026, 12, 25, 12, 0)
        self.d.save(fn)


# --------------------------------------------------------------------------------------------------- the chapters
def ch_what(m):
    m.H1('1. What the program does', new_page=True)
    m.P('Magnetometer Neural Studio works on the record of a magnetometer of UKRAA design, logged with Radio-SkyPipe (`.spd` files). '
        'It was written for the instrument at Lichfield Radio Observatory (LRO), which logs two channels through a LabJack U3. '
        'The program:')
    m.B('**puts the clock right**: it works out UTC for every recording, shows what was changed and checks it against the moment '
        'Windows saved the file;',
        '**checks the instrument** minute by minute: in range, off scale, a step, a spike, or nothing logged;',
        '**learns the local disturbance** of your place: a neural network, trained on your recordings, learns how sudden jumps and noise '
        'come and go;',
        '**looks for the daily curve** of the Earth\'s field (the quiet-day or Sq variation) and tests whether it can be trusted;',
        '**shows everything in 3D** in your web browser. The page works without internet;',
        '**makes an invented example** to try all this out before you have recordings of your own.')
    m.P('Your recordings are only read, never changed. The values are the volts that were logged. They are not converted to nanotesla '
        '(nT), because the sensor\'s scale was not known for this record.')
    m.H2('The three versions')
    m.T([['Version', 'For whom', 'Folder in the download'],
         ['GNU Radio', 'You have GNU Radio 3.10 or later.', '`%s`' % BR.FOLDERS['GRC']],
         ['Small blocks', 'The same program with its code split into one block for each job, to read, learn from or reuse.', '`%s`' % BR.FOLDERS['small_blocks']],
         ['Standalone', 'No GNU Radio needed. It installs its own Python.', '`%s`' % BR.FOLDERS['Standalone']]], [2.2, 4.7, 9.7])
    m.P('All three give the same results. **This manual is for the %s.** The other two manuals are in the folder `Manuals`, and all '
        'three open from the About tab.' % FULL[m.ed])
    m.BOX('**Permanent BETA: use at your own risk.** This is amateur-produced software, given free in the hope that it is useful. There '
          'is no guarantee of any kind, no liability is accepted for any damage or loss, and its security is not guaranteed. Please '
          'report problems and ideas to contact@astronomy.me.uk.',
          '**This is an experiment.** A neural network learns from a limited record, and only for the place where it was '
          'made. What the program reports can be imprecise, incomplete or wrong. For anything important use calibrated observatory '
          'data (for example from BGS or INTERMAGNET) and the peer-reviewed literature.')


def ch_new(m):
    m.H1('2. What is new in V1.2')
    m.P('V1.2 leaves out the results that showed the daily and weekly pattern of local disturbance.')
    m.B('**The example is now an invented one.** The button "Try the invented example" on the Run tab makes recordings that were never '
        'measured and runs the program on them. Its results are in the folder `%s` of the download, and all the pictures in this manual '
        'come from it.' % BR.RESULTS_NAME,
        '**The network inside the program learned that invented example.** It is there to try the program out. A network is only good for '
        'the place it was trained at, so the normal choice on the Run tab is now to train one on your own recordings.',
        '**The program also runs without a network.** If PyTorch is not installed, or there are too few hours in range, it does everything '
        'else and says so.',
        '**The offline bundle leaves your own results out** unless you tick them.',
        '**Local activity on the 3D page is truer.** Its surface is now drawn from hours like those recorded. In recordings with few gaps '
        'it used to come out much too high. The surface of a network saved by V1.0 or V1.1 is drawn as before.',
        'A yellow banner over the tabs and on the 3D page marks everything that comes from the invented example.',
        'Earlier versions can stay installed: V1.2 has its own settings, output folder and log. Networks saved by V1.0 and V1.1 can still be used.')
    m.H2('Before you share your own results')
    m.BOX('**Your results can show when somebody is at home.** A magnetometer near a building also records what happens in it. The results '
          'by hour and by day, the pictures of them, the 3D page and a network trained on your recordings all hold that pattern. Think of it '
          'before you publish them or give them to others.')
    m.H2('What came with V1.1: the clock')
    m.P('Radio-SkyPipe takes the PC\'s clock, takes a fixed number of hours off it and calls the result UT. That number, its time '
        'setting, is stored in every file. If the PC follows UK clock time and the setting stays at 1 hour, the times are right in '
        'summer (BST) and an hour slow in winter (GMT). The program puts them right: **UTC = time in the file + time setting - UK clock '
        'offset** (1 hour in summer, 0 in winter). Chapter 6 explains the choices.')


GRC_NEEDS = ('**What you need:** GNU Radio 3.10 or later with GNU Radio Companion, for example from radioconda on Windows 10 or 11. '
             'Everything else the program uses (numpy, matplotlib, PyQt5) comes with it. It was tested with GNU Radio 3.10.12.')


def ch_start(m):
    m.H1('3. Installing and starting')
    if m.ed == 'Standalone':
        m.P('**What you need:** Windows 10 or 11 (64-bit), about 3 GB of disk space and, once, an internet connection or an offline '
            'bundle (chapter 10). GNU Radio is not needed.')
        m.N('Unzip the whole download to a folder of your own, if possible one whose path has no spaces.',
            'Open the folder `%s`.' % BR.FOLDERS['Standalone'],
            'Right-click `_1_INSTALL_MAGNETOMETER_STUDIO_RUN_AS_ADMINISTRATOR.bat` and choose Run as administrator. It takes 5 to 15 '
            'minutes, and you do it once. Wait for "Installation finished".',
            'Double-click `_2_RUN_MAGNETOMETER_STUDIO.bat`. The window opens after a few seconds.')
        m.P('The installer makes a private copy of Python with the packages the program uses, and PyTorch for training. If the Python of '
            'another LRO program is there already (RadioScope, 1420MHz Neural Studio and others share one), it uses that and adds what is '
            'missing. Nothing is added to your PATH.')
        m.P('Windows may warn you about files from the internet. If you downloaded them from Lichfield Radio Observatory\'s own pages, '
            'choose More info and then Run anyway.')
        m.H2('The files in the folder')
        m.T([['File', 'What it does'],
             ['`_1_INSTALL_...bat`', 'Installs the private Python and its packages, then runs the self-test.'],
             ['`_2_RUN_MAGNETOMETER_STUDIO.bat`', 'Starts the program.'],
             ['`_2_RUN_MAGNETOMETER_STUDIO_SMALL_BLOCKS.bat`', 'Starts it from the small-blocks flowgraph. It looks and works the same.'],
             ['`Check_Magnetometer_Neural_Studio.bat`', 'Checks the packages and runs the self-test: a made-up recording with known faults, the '
              'clock in winter, summer and on both change days, the daily-curve fit and the network of the invented example.'],
             ['`Magnetometer_Neural_Studio_with_console.bat`', 'Starts the program with a text window that shows its messages, to find a fault.'],
             ['`_0_MAKE_OFFLINE_BUNDLE.bat`', 'Makes an offline bundle (chapter 10).']], [8.0, 8.6])
    else:
        fn = BR.GRC_S if m.ed == 'small_blocks' else BR.GRC
        m.P(GRC_NEEDS)
        m.N('Unzip the whole download to a folder of your own that you may write to: GNU Radio puts the Python files it makes beside the flowgraph.',
            'Start GNU Radio Companion. Choose File, Open and pick `%s` in the folder `%s`.' % (fn, BR.FOLDERS[m.ed]),
            'Press the Execute button (the triangle) or F6. The window opens after some seconds.')
        m.P('GNU Radio Companion may say "This flow graph may not have flow control ... Add a Misc->Throttle block". You can ignore it. The program '
            'works on files, not on a stream of samples, so there is nothing to throttle.')
        m.P('Only training a network needs PyTorch. To add it, open the radioconda prompt (or the prompt of the Python that GNU Radio uses) and type:', keep=True)
        m.CODE('python -m pip install torch --index-url https://download.pytorch.org/whl/cpu')


def ch_first(m):
    m.H1('4. A first run')
    m.H2('With the invented example')
    m.N('On the Run tab press **Try the invented example** and answer Yes. The program makes %d recordings (about 150 MB) beside the output '
        'folder and runs on them. This takes a few minutes.' % CLK['files'],
        'The 3D model opens in your web browser, and the other tabs fill in. Chapter 9 says what was hidden in the recordings, so you can '
        'see what the program finds.',
        'When you have finished, you may delete the folder `Invented_example_V1.2`.')
    m.H2('With your own recordings')
    m.N('On the Run tab choose the **data folder**: the folder that holds your `.spd` files. Folders inside it are searched too.',
        'Choose the **output folder**, or keep the one suggested beside the data.',
        '**Clock of the logging PC:** keep "UK clock time" unless that PC runs on UTC (chapter 6).',
        'Leave the limits as they are.',
        '**Neural network:** keep "Train a new network on these recordings". It needs PyTorch and at least 100 hours in range for training '
        'and 20 to stop it. Without them the rest is done and the program says why there is no network.',
        'Press **Run the model**. The first run reads every file once: %d recordings (5 GB) took %d minutes. Later runs reuse what was '
        'read and are much quicker.' % (LRO['files'], LRO['first_run_minutes']),
        'Look at the **Clock tab** and see that it gives no warning.')
    m.H2('What is written in the output folder')
    m.T([['File or folder', 'What it holds'],
         ['`Magnetometer_report_V1.2_DDMMYY.json`', 'All the figures, with what was done to the clock of every file. DDMMYY is the day of the run.'],
         ['`Magnetometer_network_V1.2_DDMMYY.mgnn`', 'The neural network trained in that run. Next time choose "Use a saved network" to use it again. '
          'With a saved network nothing is trained, and it stays where it is.'],
         ['`3D_model\\`', 'The 3D page: open `index.html` in it. To show it on another computer, copy the whole folder.'],
         ['`cache\\`', 'What was read from each recording, with the times as recorded. You may delete it; the next run then reads all the files again.']], [7.2, 9.4])
    m.P('For the invented example the names begin with `Invented_example_`.')


def ch_window(m):
    m.H1('5. The window, tab by tab')
    m.H2('Run')
    m.T([['Field', 'What it is for'],
         ['Data folder', 'The folder of `.spd` files.'], ['Output folder', 'Where the report, the network and the 3D model go.'],
         ['Clock of the logging PC', 'Which clock that PC followed. The day beside it is used only with the choice "UTC from the day given here" (chapter 6).'],
         ['Off scale below / above', 'Below %.2f V or above %.2f V the output counts as stuck at the limit of the amplifier or the ADC.' % (NEW['settings']['rail_low'], NEW['settings']['rail_high'])],
         ['Smallest jump counted', 'A change of at least this many volts, and of at least %d times the noise at the time, is a step or a spike.' % NEW['settings']['step_sigma']],
         ['Neural network', 'Train a new one on these recordings (normal, needs PyTorch), use a saved `.mgnn` file, or use the one of the invented example, only to try the program out.'],
         ['Run the model', 'Starts the work. The dark box shows what it is doing; the window stays usable.'],
         ['Try the invented example', 'Makes invented recordings and runs the program on them, after asking (chapter 4).'],
         ['Open the 3D model, Open the output folder', 'Open the results of the last run.']], [4.8, 11.8])
    m.IMG('run.png', 'The Run tab after a run on the invented example')
    m.H2('Results')
    m.IMG('results.png', 'The Results tab, with the invented example')
    m.P('**Top left:** the jumps in each hour of the day (UK clock time), as observed (bars) and as the network gives them (lines). **Top right:** '
        'the jumps on each day of the week. **Bottom left:** how much of the hourly jumps the rhythm model and the network explain on the weeks '
        'used for training, for stopping the training and for the test. Only the test weeks count: the network has never seen them. Without a network, only the bars are drawn. **Bottom right:** the '
        'mean daily curve of the whole days in range, with its uncertainty. The full report is below the charts.')
    m.H2('Instrument')
    m.IMG('instrument.png', 'The Instrument tab: the state of each channel of the invented example, every hour of every day (UTC)', 14.5)
    m.P('Green is in range, red is in range with jumps, orange is stuck at the top limit, blue is stuck at the bottom limit, and dark means that '
        'nothing was logged.')
    m.H2('Clock')
    m.IMG('clock.png', 'The Clock tab: what was done to the times of every file of the invented example, and the check', 14.5)
    m.P('The chart shows how long after its last reading each file was saved. Orange rings are the times as recorded, blue dots the times as used '
        'now. A blue dot at 0 means that the clock of that file is right. The table lists every file with SkyPipe\'s time setting, the minutes added, '
        'the last reading in UTC and the minutes from there to the save time. Tick the box to see only the files that were changed.')
    m.H2('Offline bundle')
    m.P('Makes a folder and a `.zip` with everything another person needs to run the program without internet: the program, the '
        'Python installer, the packages and the 3D library files. Making it needs an internet connection. Your own results go in only if '
        'you tick them (read "Before you share your own results" in chapter 2 first). Tick PyTorch '
        'only if the other person wants to train networks.%s' % ('' if m.ed == 'Standalone' else
        ' Run the flowgraph from its folder inside the unzipped download. Otherwise the program itself is not found, and only the downloads go in, '
        'with your results if ticked; the box on the tab says so.'))
    m.H2('About')
    m.IMG('about.png', 'The About tab, with the buttons that open the three manuals')
    m.P('The version, what is new, the invented example, the results at Lichfield, the licence notes and the disclaimer. The three buttons open the Word manuals, which are '
        'carried inside the program.')


def ch_clock(m):
    m.H1('6. The clock of the logging PC')
    m.P('The program must know which clock the logging PC followed, because the files do not say. Choose it on the Run tab:', keep=True)
    m.T([['Choice', 'When to use it', 'What is done'],
         ['UK clock time (GMT / BST)', 'The PC changes its clock in March and October, as Windows does by itself in the UK. This is right for all '
          'of LRO\'s recordings to May 2026.', 'UTC = file time + setting - UK clock offset'],
         ['UTC', 'The PC runs on UTC all year.', 'UTC = file time + setting. Nothing changes if the setting is 0.'],
         ['UK clock time at first, UTC from the day given here', 'The PC was changed to UTC at some time. Give the first day on UTC.', 'Files that begin before that '
          'day as in the first row, the others as in the second.'],
         ['Leave the times as recorded', 'You want the times exactly as they are in the files.', 'Nothing is changed.']], [4.4, 6.9, 5.3])
    m.P('The clock changes are worked out from the calendar (01:00 UTC on the last Sundays of March and October), so future years are handled too.')
    m.H2('If the Clock tab gives a warning')
    m.P('A warning means that some files end whole hours away from the moment they were saved, so the choice of clock is not right for them. The text '
        'says which files, whether their times look slow or fast, and what to choose instead. Some ways of copying a file replace its save time; such files cannot be '
        'checked, and the tab counts them separately.')
    m.H2('Changing the logging PC to UTC')
    m.P('With the PC on UTC the question goes away for good. Do both changes together, between two recordings:', keep=True)
    m.N('Stop the recording in Radio-SkyPipe.', 'In Windows, set the time zone to (UTC) Coordinated Universal Time.', 'In Radio-SkyPipe, set the number of '
        'hours it takes off the clock to 0.', 'Start recording again.', 'From then on choose "UK clock time at first, UTC from the day given here" on the '
        'Run tab, and give that day.')
    m.P('If SkyPipe\'s number stays at 1 while the PC runs on UTC, the files are an hour slow all year. The program puts that right too, if you tell it the PC ran on UTC.')
    m.H2('What cannot be put right')
    m.B('On the October night when the clocks go back, SkyPipe writes nothing until its clock has passed the last time it wrote. That recording has a real gap '
        'of an hour, from 01:00 to 02:00 UTC.',
        'If SkyPipe\'s time setting is raised **while** a recording runs, the file does not show it, and the part before the change stays an hour out. Change it '
        'between recordings.')


def ch_3d(m):
    m.H1('7. The 3D model')
    m.P('The page opens in any modern web browser and needs no internet. Drag to turn the model, right-drag to move it and use the wheel to zoom. The buttons at '
        'the top choose the view and the channel. The panel on the right explains the view and gives the figures.')
    m.T([['View', 'What it shows'],
         ['Instrument health', 'Every hour of every day as a column: in range, off scale at the top or the bottom, or with jumps (UTC).'],
         ['Field landscape', 'The output itself, every half-hour of every day. Flat plateaus are the sensor stuck at its limits.'],
         ['Local activity', 'The jumps per hour that the network gives for each weekday and hour (UK clock time), with the observed averages. It shows when a place is busy. For each hour of the week the network is asked about recorded hours near it, and the mean is drawn.'],
         ['Pulsation spectrogram', 'The strength of the fast changes, by period from 0.5 s to 170 s, every hour the channel was in range.'],
         ['Daily curve', 'The whole days in range as lines, their mean and the Sq model.']], [4.4, 12.2])
    m.IMG('activity.jpg', 'Local activity in the invented example: the network\'s jumps per hour over the week (surface) and the observed averages (white balls)')
    m.IMG('health.jpg', 'Instrument health, CH1 of the invented example', 12.5)
    m.IMG('daily.jpg', 'Daily curve, CH1 of the invented example: every day as a line, their mean (white) and the Sq model (yellow)', 12.5)


def ch_how(m):
    m.H1('8. How it works')
    m.H2('Reading the files')
    m.P('An `.spd` file has a header (start, end, time setting, number of channels, a note) and then one record for each reading: the time and one value in volts per '
        'channel. LRO logged every 30 seconds until December 2024 and about nine times a second from August 2025. The program keeps, for each minute, the mean, the spread, the lowest and the '
        'highest value. For fast logging it also keeps a spectrum of every 10 minutes.')
    m.H2('The state of each minute')
    s = NEW['settings']
    m.T([['State', 'Rule'],
         ['No data', 'Nothing was logged.'],
         ['Off scale', 'A reading below %.2f V or above %.2f V: the field was beyond the range the sensor was set to.' % (s['rail_low'], s['rail_high'])],
         ['Step', 'The output jumped by at least %.2f V, and at least %d times the noise from minute to minute, and stayed at the new level. A jump inside one minute counts too.' % (s['step_min_v'], s['step_sigma'])],
         ['Spike', 'It jumped as far and came back.'],
         ['Good', 'In range, with no jump.']], [2.6, 14.0])
    m.P('A **clean run** is a stretch of at least 2 hours of good minutes, in which gaps of up to %d minutes without data are allowed.' % s['gap_bridge'])
    m.H2('The rhythm model and the neural network')
    m.P('The Earth\'s field hardly ever jumps within seconds. Steps and spikes come from things nearby: vehicles, doors, appliances, metal that is moved. The '
        'program models two numbers for every hour in range, the count of jumps and the noise. A simple **rhythm model** (the hour of the day and the weekend) is the '
        'baseline. An ensemble of five small networks learns a correction to it from the hour, the weekday, the season, the sensor\'s level, the channel and how '
        'disturbed the last 1, 3 and 24 hours were.')
    m.P('The hour and the weekday are taken from UK clock time, because machines and habits follow the clock on the wall. A network saved by V1.0 learned the hours as '
        'recorded in the files, so the program gives it those.')
    m.P('A network is only good for the place it was trained at. The one inside the program learned the invented example and knows nothing about your place: if you use it '
        'on your own recordings, the program warns you.')
    m.H2('How the network is tested')
    m.P('Weeks are dealt out in turn: every fifth week is the test and is never used in training, another fifth stops the training in time, the rest train it. The scores '
        'say how much of the ups and downs in the test weeks is explained. 0% is no better than a constant rate, 100% would be perfect, and a score below 0% is worse than a '
        'constant rate.')
    m.H2('The daily curve')
    m.P('Whole days in range are taken, with the jumps of the steps and each day\'s straight line removed. They are averaged by local solar time, and a smooth curve (four '
        'harmonics) is fitted. The test is to fit the curve to all days but one and to see how much of the day left out it explains.')


def ch_results(m):
    i, t, d = NEW['instrument'], NEW['metrics']['test'], NEW['daily_curve']
    m.H1('9. The invented example, and the results at Lichfield')
    m.H2('The invented example')
    m.P('Nothing in it was measured. The program made up %d recordings, %s to %s: an imaginary workshop, open on Tuesday, Wednesday and Thursday, with a machine that runs in the '
        'morning and in the afternoon. The pattern, the levels and the dates say nothing about any real place. The numbers come from a fixed seed, so everybody gets the same '
        'recordings.' % (CLK['files'], BR.nice(NEW['first_minute'][:10]), BR.nice(NEW['last_minute'][:10])), keep=True)
    wk = [NEW['activity_profile'][c]['jumps_per_hour_Mon_to_Sun'] for c in ('CH1', 'CH2')]
    mean = lambda v, days: sum(v[k] for k in days) / len(days)
    m.T([['What was hidden in the recordings', 'What the program finds'],
         ['The PC\'s clock is an hour out in winter.', '%d of %d files put right by %d minutes. All %d agree with their save time.' % (CLK['files_put_right'], CLK['files'], CLK['periods'][0]['minutes_added'], CLK['save_time_agrees'])],
         ['CH1 is stuck at the top limit for 14 days, CH2 at the bottom limit for 11.', 'Off scale: CH1 %s, CH2 %s of the logged minutes.' % tuple(P1(q['off scale'] / q['logged']) for q in i)],
         ['Three days are missing.', 'Dark lines on the Instrument tab and gaps on the 3D page.'],
         ['Sudden jumps while the workshop is open: up to 5 an hour more than when it is closed.', 'CH1: %.1f jumps an hour on the open days and %.1f on the others. CH2: %.1f and %.1f.' % (
             mean(wk[0], (1, 2, 3)), mean(wk[0], (0, 4, 5, 6)), mean(wk[1], (1, 2, 3)), mean(wk[1], (0, 4, 5, 6)))],
         ['A smooth daily curve, 0.10 V high on CH1 and 0.13 V on CH2.', '%.2f V and %.2f V. The curve explains %s and %s of a day left out, because the invented disturbance and drifts cover much of it.' % (
             d[0]['sq_amplitude_V'], d[1]['sq_amplitude_V'], P0(d[0]['explained_left_out_days']), P0(d[1]['explained_left_out_days']))],
         ['Pulsations with periods of 20 and 75 seconds on some mornings.', 'Two ridges in the pulsation spectrogram.']], [7.6, 9.0])
    m.P('The network inside the program (`%s`) was trained on these recordings. On its test weeks (%d in-range hours) it explains %s of the ups and downs of the hourly jumps and %s of '
        'those of the noise level. The rhythm model alone explains %s and %s.' % (NET, t['hours'], P1(t['jumps_explained_network']), P1(t['noise_explained_network']), P1(t['jumps_explained_rhythm']), P1(t['noise_explained_rhythm'])))
    m.P('A real record is less tidy than this one. Expect lower scores from your own.')
    m.H2('The results at Lichfield')
    a, b, n = LRO['channels'][0], LRO['channels'][1], LRO['network_test_weeks']
    m.P('The program was written for %d recordings made at Lichfield Radio Observatory from %s to %s. The recordings, the network trained on them and the results by hour and day are not in this '
        'package. In short:' % (LRO['files'], BR.nice(LRO['first_day']), BR.nice(LRO['last_day'])), keep=True)
    m.B('**The clock:** %d of the %d recordings were an hour slow and are put right (%s). All %d now end within %.1f minutes of the moment they were saved.' % (
            LRO['files_put_right'], LRO['files'], ' and '.join('%s to %s' % (BR.nice(q['first']), BR.nice(q['last'])) for q in LRO['periods']), LRO['save_time_agrees'], LRO['worst_minutes_from_save_time']),
        '**The sensor was off scale most of the time:** for %s of the logged minutes on CH1 and %s on CH2. It was in range for %s and %s.' % (P1(a['off_scale']), P1(b['off_scale']), P1(a['in_range']), P1(b['in_range'])),
        '**What is left in range is mostly local, man-made disturbance.** On weeks it had never seen, the network explained %s of the ups and downs of the hourly jumps and %s of those of the noise level.' % (
            P1(n['jumps_explained_network']), P1(n['noise_explained_network'])),
        '**No reliable daily curve was found.** Only %d whole days on CH1 and %d on CH2 were in range, and the curve explained next to nothing of a day left out.' % (LRO['daily_curve'][0]['whole_days'], LRO['daily_curve'][1]['whole_days']))
    m.H2('What this means for an instrument like it')
    m.P('To measure the Earth\'s field, re-centre the sensor\'s output so that it sits near the middle of the range, move the sensor tens of metres away from house, cars and wiring, and bury '
        'it to steady its temperature.')


GUIDE = [
    ('mg_clock', 'The clock: UTC from the file time, SkyPipe\'s time setting and the UK clock changes; the check against the save time; the summary in words.',
     '`skypipe_to_utc(t, setting, clock)`, `uk_offset(wall)`, `clock_check(end, saved)`', 'numpy only'),
    ('mg_spd', 'Reads `.spd` files and reduces each to one-minute statistics and 10-minute spectra, kept in a cache with the times as recorded.',
     '`read_spd(path)`, `reduce_all(folder, cache)`', 'mg_clock'),
    ('mg_example', 'Makes the invented example: recordings that were never measured, with a fixed seed.', '`make_example(folder)`', 'mg_clock'),
    ('mg_clean', 'The state of every minute (good, no data, off scale, step, spike), the clean runs and the whole days in range.',
     '`clean(R, settings)`, `channel_state(n, st)`, `day_runs(F, c)`', 'mg_spd'),
    ('mg_physics', 'The daily (Sq) curve: the fit by local solar time and its test on days left out.', '`daily_curve(days)`, `fit(runs)`', 'mg_clean'),
    ('mg_network', 'The hourly table, the rhythm model and the neural network: training (PyTorch), use (numpy), scores and the `.mgnn` file.',
     '`hour_table(R, F)`, `train(H)`, `predict(model, H)`, `load(file)`', 'mg_clock, mg_clean'),
    ('mg_viewer', 'Turns the results into the data of the 3D page and writes its folder.', '`build_data(...)`, `write_viewer(...)`', 'mg_clock, mg_clean, mg_physics, mg_network, mg_example'),
    ('mg_pipeline', 'The whole job in one call: read, clean, daily curve, network, report, 3D page.', '`run(data, out, clock=...)`', 'all of the above'),
    ('mg_bundle', 'Makes the offline bundle.', '`make_offline_bundle(folder)`', 'mg_viewer'),
    ('mg_core', 'Puts the nine blocks above into one namespace for the window. In the GNU Radio version this one block holds all their code.', '-', 'the nine blocks'),
    ('mg_gui', 'The window: its tabs and buttons.', '`install(win, core, ...)`', 'mg_core'),
    ('mg_viewer_html', 'The 3D page and its two library files (three.js, OrbitControls), compressed.', '`page()`, `libs()`', '-'),
    ('mg_default_model', 'The network of the invented example, compressed.', '`model()`', '-'),
    ('mg_manual', 'The About text and the three Word manuals, compressed.', '`TEXT`, `manuals()`', '-')]


def ch_edition(m):
    if m.ed == 'Standalone':
        m.H1('10. The offline bundle and other flowgraphs')
        m.H2('Making an offline bundle')
        m.P('On a computer with internet, use the Offline bundle tab or `_0_MAKE_OFFLINE_BUNDLE.bat`. The bundle holds this whole download, the Miniforge Python installer '
            '(checked against its published SHA-256), the Python packages and the 3D library files. Your own results go in only if you tick them. It takes about 200 MB, or about 350 MB with PyTorch.')
        m.H2('Installing from it')
        m.N('Unzip the bundle on the other computer.', 'Run `_1_INSTALL_...bat` in the Standalone folder as in chapter 3. It finds the `offline` folder and installs from it, without internet.',
            'To look at the 3D model alone, nothing needs installing: open `3D_model\\index.html` in the folder of the results.')
        m.H2('Running another flowgraph')
        m.P('Drag a `.grc` file onto `_2_RUN_MAGNETOMETER_STUDIO.bat` to run that one instead. The program warns you before it opens a flowgraph that is not one of its own or that was changed, because a flowgraph '
            'contains Python code that runs with your permissions. Open only flowgraphs from people you trust.')
        m.H2('Where things are kept')
        m.T([['What', 'Where'],
             ['The private Python', '`C:\\EzRA_GUI_runtime\\miniforge3`, which other LRO programs share. `ra_runtime.txt` in the Standalone folder names the one in use.'],
             ['The log', '`%LOCALAPPDATA%\\Magnetometer_Neural_Studio\\magnetometer_studio_V1.2.log`'],
             ['Manuals opened from the About tab', '`%LOCALAPPDATA%\\Magnetometer_Neural_Studio\\V1.2`']], [4.2, 12.4])
        m.P('To remove the program, delete its folder. Delete the private Python only if no other LRO program uses it.')
        return
    m.H1('10. The flowgraph' if m.ed == 'GRC' else '10. Guide to the blocks')
    if m.ed == 'GRC':
        m.P('The flowgraph has no receiver, because the program works on logged files. Everything is inside the one `.grc` file:', keep=True)
        m.T([['Block', 'What it holds']] + [['`%s`' % n, t] for n, t in (
            ('mg_core', 'All the calculations: clock, files, invented example, instrument state, daily curve, neural network, 3D data, offline bundle.'),
            ('mg_gui', 'The window: its tabs and buttons.'), ('mg_viewer_html', 'The 3D page and its two library files (three.js, OrbitControls), so that it works without internet.'),
            ('mg_default_model', 'The network of the invented example, to try the program out.'), ('mg_manual', 'The About text and the three Word manuals.'),
            ('mg_finish', 'A snippet that builds the window when the flowgraph starts.'),
            ('mg_idle_src, mg_idle_sink', 'A tiny stream of one zero, so that GNU Radio\'s scheduler has something to run.'),
            ('mg_version, mg_readme', 'The version shown in the titles, and a note with the version history.'))], [4.8, 11.8])
        m.P('Double-click a block and choose Open in Editor to read or change its Python code. To see the calculations split into one block for each job, open the small-blocks version.')
        return
    m.P('This version is the same program with its calculations split into nine Python modules, one for each job. Each is an embedded Python module block: double-click it and choose Open in '
        'Editor to read or change the code. The blocks call each other by name, not through streams, because the program works on files.')
    m.T([['Block', 'Its job', 'Main functions', 'Builds on']] + [['`%s`' % a, b, c, d] for a, b, c, d in GUIDE], [2.9, 6.0, 4.9, 2.8], size=9.5)
    m.P('Four more blocks make it run: the snippet `mg_finish` builds the window, `mg_idle_src` and `mg_idle_sink` give the scheduler a tiny stream, and `mg_version` holds the version shown in the titles. The note '
        '`mg_readme` holds the version history.')
    m.H2('Using a block in your own flowgraph')
    m.N('Copy the block, and the blocks it builds on, into your flowgraph. Keep their IDs: the blocks find each other by ID.', 'Add an Import block with nothing but its name if you want to call it from a parameter, or '
        'call it from your own embedded Python code.', 'Keep the copyright and licence lines at the top of the code (GNU AGPL-3.0).')
    m.P('For example, to read one recording with its times in UTC from `mg_spd` and `mg_clock`:', keep=True)
    m.CODE("t, x, header = mg_spd.read_spd(r'D:\\data\\UT251201000000_LRO.spd', clock='uk')")
    m.H2('Changing the program')
    m.B('To add a step to the analysis, write it as a block of its own and call it from `run` in `mg_pipeline`.', 'To add a tab, add a `_tab_...` function to `mg_gui` and one line where the tabs are made.',
        'After a change, run the program once on a few recordings and look at the Clock tab and the Results tab.')


def ch_cmd(m):
    m.H1('11. Without the window')
    m.P('The folder `python` in the download holds the same code as plain files. ' + (
        'Open a command prompt in the download\'s folder and type `C:\\EzRA_GUI_runtime\\miniforge3\\Scripts\\activate.bat` first, so that the private Python is used. Then type:' if m.ed == 'Standalone' else
        'In the radioconda prompt (or the prompt of the Python that GNU Radio uses), go to the download\'s folder and type:'), keep=True)
    m.CODE('python python\\mg_pipeline.py "<data folder>" "<output folder>" --clock uk')
    m.B('`--clock uk`, `--clock utc` or `--clock recorded` is the choice of the Run tab. `--utc-from 2027-01-10` with `uk` gives the first day on UTC.',
        'A network is trained on the recordings, which needs PyTorch. `--model "<file.mgnn>"` uses a saved one instead.')
    m.P('To make the invented recordings and run the program on them with their own network:', keep=True)
    m.CODE('python python\\mg_example.py "<empty folder>"', 'python python\\mg_pipeline.py "<that folder>" "<output folder>" --model python\\%s' % NET)
    m.P('To look at one recording: `python python\\spd_reader.py "<file.spd>"`. It shows the time setting and the first and last reading, as recorded and in UTC.')


def ch_problems(m):
    m.H1('12. Problems and answers')
    rows = [['What you see', 'What to do'],
            ['"The data folder does not exist"', 'Choose the folder that holds the `.spd` files with Browse.'],
            ['"No .spd files", or fewer files than you expect', 'Check the data folder. Folders inside it are searched too. The box on the Run tab names every file that could not be read.'],
            ['The Clock tab gives a warning', 'The choice of clock is not right for some files. Read the text on that tab, change the choice on the Run tab and run again (chapter 6).'],
            ['The Clock tab says files "have no original save time"', 'They were copied in a way that replaced their save time. Their clock is put right by the same rule, but it cannot be checked.'],
            ['The first run takes long', 'It reads every reading of every file once. Later runs are quick. You can use the computer meanwhile.'],
            ['"NO NEURAL NETWORK IN THIS RUN"', 'The line says why. PyTorch missing: ' + ('install it as in chapter 3.' if m.ed != 'Standalone' else 'run `_1_INSTALL_...bat` again with internet.') + ' Too few hours in range: record for longer, and look at the Instrument tab to see how often the sensor is off scale. Everything else in the run is complete.'],
            ['A yellow banner over the tabs', 'The results, or the network, come from the invented example. For your own recordings choose your data folder and train a network.'],
            ['The 3D page is empty or slow', 'It needs WebGL. Use an up-to-date Edge, Chrome or Firefox and switch on hardware acceleration in its settings.'],
            ['A manual does not open', 'The program writes the manual to a folder of its own and shows the path in the box on the Run tab. Open it with Word or another program that reads `.docx` files.']]
    if m.ed == 'Standalone':
        rows += [['The window does not open', 'Run `Check_Magnetometer_Neural_Studio.bat`. If it says MISSING or FAILED, run `_1_INSTALL_...bat` again. Otherwise start '
                  '`Magnetometer_Neural_Studio_with_console.bat` and read the last lines.']]
    else:
        rows += [['A message about a missing Python module', 'Your GNU Radio has no matplotlib or PyQt5. radioconda has both. The Standalone version needs no GNU Radio at all.'],
                 ['The flowgraph does not start from a folder of the download', 'GNU Radio must be able to write beside the `.grc` file. Copy the folder to a place of your own.']]
    m.T(rows, [5.6, 11.0])
    m.P('Please report problems to contact@astronomy.me.uk, with the text of the box on the Run tab%s.' % (' and the log (chapter 10)' if m.ed == 'Standalone' else ''))


def ch_licence(m):
    m.H1('13. Licence, thanks and history')
    m.P('Copyright (C) 2026 Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic). Magnetometer Neural Studio is free software: you can redistribute it and change it '
        'under the terms of the GNU Affero General Public License, version 3 (AGPL-3.0-only). The full text is in `LICENSE.txt`. It comes without any warranty: see `DISCLAIMER.txt`. If you change '
        'the program and let others use it over a network, the licence asks you to offer them its source.')
    m.H2('Parts by others')
    m.B('three.js r128 and OrbitControls, for the 3D page: MIT licence, Copyright 2010-2021 three.js authors. The licence text is in `LICENSING.txt`.',
        'The Python packages numpy, scipy, PyQt5, matplotlib, PyYAML and PyTorch keep their own licences. They are not part of the download, but an offline bundle carries them.',
        'The Standalone engine (grlite), the installer and the program pattern come from Andrew Thornett\'s RadioScope, 1420MHz Galaxy Studio, 1420MHz Neural Studio and 143MHz Meteor Scatter Studio, and the clock '
        'rule from VLF SID Neural Studio, all under the same licence.')
    m.P('UKRAA is the UK Radio Astronomy Association. Radio-SkyPipe is a program of Radio-Sky Publishing. Neither has made or endorsed this program.')
    m.H2('Version history')
    m.T([['Version', 'Date', 'What changed'],
         ['V1.2 BETA', '25 December 2026', 'V1.2 leaves out the results that showed the daily and weekly pattern of local disturbance. The example and the network inside the program now come from invented recordings, which '
          'the Run tab can make. The normal choice is to train a network on your own recordings, and the program also runs without one. The offline bundle leaves your own results out unless you tick them.'],
         ['V1.1 BETA', '24 December 2026', 'The clock of the recordings is put right (V1.0 took winter recordings an hour slow). Choice of clock on the Run tab and a new Clock tab. A neural network inside the program. '
          'Weekdays of the 3D activity view mended. The manuals open from the About tab.'],
         ['V1.0 BETA', '16 December 2026', 'First version.']], [2.5, 3.6, 10.5])
    m.H2('Disclaimer')
    m.P('**Permanent BETA.** This is amateur-produced software, given free in the hope that it is useful, with no guarantee of any kind. No liability is accepted for any damage or loss from its use (to your data, computer '
        'or anything else), and its security is not guaranteed. Use it at your own risk. The corrected times, the instrument states, the neural network, the daily curve and the 3D model are estimates from simplified '
        'assumptions, and the values are logged volts, not calibrated field strengths. Check them against your own judgement before you rely on them. Please report problems to contact@astronomy.me.uk.')


CHAPTERS = [ch_what, ch_new, ch_start, ch_first, ch_window, ch_clock, ch_3d, ch_how, ch_results, ch_edition, ch_cmd, ch_problems, ch_licence]


def make(ed):
    first = Manual(ed)
    for c in CHAPTERS:
        c(first)
    m = Manual(ed, first.found)
    m.title(); m.contents()
    for c in CHAPTERS:
        c(m)
    fn = os.path.join(HERE, BR.MANUALS[ed])
    m.save(fn)
    print('%s: %d KB, %d headings, %d pictures' % (os.path.basename(fn), os.path.getsize(fn) // 1024, len(first.found), len(m.d.inline_shapes)))


if __name__ == '__main__':
    for e in BR.MANUALS:
        make(e)
