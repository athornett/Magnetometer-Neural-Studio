# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_clock - the clock of the recordings: puts the times of Radio-SkyPipe files right and
checks them.

Radio-SkyPipe takes the PC's clock, subtracts the time setting stored in the file (a whole number of hours, bytes 58-59)
and calls the result UT. On a PC that follows UK clock time that is right only while the setting matches the season: with
the setting left at 1 hour, every winter recording is an hour slow. So
    PC on UK clock time ('uk'):   UTC = file time + setting - UK clock offset (0 in winter, 1 hour in summer)
    PC on UTC ('utc'):            UTC = file time + setting (nothing changes when the setting is 0)
    'recorded':                   the times are left as they are in the file
The rule and its code come from VLF SID Neural Studio (Andrew Thornett). All 348 files of Lichfield Radio Observatory
(October 2024 to May 2026) then end within a minute of the moment Windows saved them. The clock changes are worked out from
the calendar (the last Sundays of March and October), so future years are handled too.
clock_check compares a file's last reading with the moment Windows saved it; clock_summary says in words what was done.
Builds on: nothing (numpy only)."""
import datetime as dt
import os
import sys
import numpy as np

_THIS = 'mg_clock'      # this module's block ID


HOUR = 3600.0
CLOCK_RULE = 'uk'                     # the logging PC's clock: 'uk', 'utc', or 'recorded' to leave the times alone
SAVE_TOL_MIN = 3.0                    # a file whose last reading is this close to its save time confirms the clock


def uk_clock_change(year, month):
    """Unix time of the UK clock change of March or October: 01:00 UTC on the last Sunday."""
    d = dt.date(year, month, 31)
    d -= dt.timedelta(days=(d.weekday() + 1) % 7)
    return (d - dt.date(1970, 1, 1)).days * 86400.0 + HOUR


def _summer(x, late):
    x = np.atleast_1d(np.asarray(x, float))
    o = np.zeros(len(x))
    ok = np.isfinite(x)
    if not ok.any():
        return o
    y0, y1 = (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=float(v)) for v in (x[ok].min(), x[ok].max()))
    for y in range(y0.year, y1.year + 1):
        o[(x >= uk_clock_change(y, 3)) & (x < uk_clock_change(y, 10) + late)] = HOUR
    return o


def uk_offset(wall):
    """UK clock time (seconds, as if it were UTC) -> seconds the clock is ahead of UTC: 0 (GMT) or 3600 (BST).
    01:00-02:00 comes twice on the October morning; it is taken as the first time round, because SkyPipe records
    nothing until its clock has passed the last time it wrote."""
    return _summer(wall, HOUR)


def uk_offset_utc(utc):
    """UTC (seconds) -> seconds UK clock time is ahead of it: 0 (GMT) or 3600 (BST)."""
    return _summer(utc, 0.0)


def settings_in_force(t, setting):
    """The time setting (hours) at every reading of one SkyPipe recording, and True if it was changed while recording.
    t: the times in the file (seconds); setting: the one in its header, which is the setting at the end of the file.
    A jump of a whole hour that the UK clock change does not explain is a change of the setting, so the part before it is
    worked back from the part after it. (A setting raised while recording leaves no jump - SkyPipe writes nothing until its
    clock has passed the last time written - so it cannot be seen here: change it between recordings.)
    A number that cannot be a time setting (beyond 14 hours) counts as 0."""
    t = np.asarray(t, float)
    n = len(t)
    if not -14 <= setting <= 14:
        return np.zeros(n), False
    s = np.full(n, float(setting))

    def utc(x, h):
        return x + h * HOUR - uk_offset(x + h * HOUR)
    changed = False
    if n > 2:
        d = np.diff(t)
        step = float(np.median(d))
        for i in np.nonzero(np.abs(np.abs(d - step) - HOUR) < max(30.0, 3 * step))[0][::-1]:
            if abs(utc(t[i + 1:i + 2], s[i + 1])[0] - utc(t[i:i + 1], s[i + 1])[0] - step) < 600:
                continue                                   # the clocks changed
            s[:i + 1] = s[i + 1] + round((d[i] - step) / HOUR)
            changed = True
    return s, changed


def minutes_to_add(t, s, clock=None):
    """Minutes to add to the times t in a file (seconds) to get UTC; s: the time setting in force (hours); clock: the
    logging PC's clock ('uk', 'utc') or 'recorded'. Always whole hours."""
    clock = clock or CLOCK_RULE
    t, s = np.atleast_1d(np.asarray(t, float)), np.asarray(s, float)
    if clock == 'recorded':
        return np.zeros(len(t), np.int64)
    if clock not in ('uk', 'utc'):
        raise ValueError("the clock must be 'uk', 'utc' or 'recorded', not %r" % (clock,))
    add = s * HOUR - (uk_offset(t + s * HOUR) if clock == 'uk' else 0.0)
    return np.rint(np.broadcast_to(add, t.shape) / 60.0).astype(np.int64)


def skypipe_to_utc(t, setting, clock=None):
    """File times of one SkyPipe recording (seconds) and the time setting in its header (hours) -> UTC (seconds)."""
    t = np.asarray(t, float)
    return t + 60.0 * minutes_to_add(t, settings_in_force(t, setting)[0], clock) if len(t) else t.copy()


def clock_check(end, saved):
    """Minutes from the last reading of a file to the moment Windows saved it -> 0: they agree, so the clock is right;
    +-1, +-2 ...: the file ends that many whole hours from its save time (+: the times are slow); None: no original save
    time to go by (a copied file)."""
    m = (saved - end) / 60.0
    k = int(round(m / 60.0)) if np.isfinite(m) else 99
    return k if abs(k) <= 14 and abs(m - 60 * k) <= SAVE_TOL_MIN else None


def _periods(rows, key):
    """Runs of consecutive files with the same key, as (key, first row, last row, number of files)."""
    out = []
    for r in rows:
        k = key(r)
        if out and out[-1][0] == k:
            out[-1][2], out[-1][3] = r, out[-1][3] + 1
        else:
            out.append([k, r, r, 1])
    return out


def clock_summary(rows, clock, utc_from=None):
    """What was done to the clock: a dict with the rule, the number of files put right, the periods, the check against
    the save times, and text (list of lines) that says it in words. rows: one dict a file (file, rule, start_utc, end_utc,
    added_min, setting_h, changed, save_check)."""
    rows = sorted(rows, key=lambda r: r['start_utc'])

    def iso(t):
        return str(np.datetime64(int(round(t)), 's'))[:10]

    def nice(day):
        return '%d %s %s' % (int(day[8:]), 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(day[5:7]) - 1], day[:4])

    def files(n):
        return '%d file%s' % (n, '' if n == 1 else 's')
    put = [r for r in rows if r['added_min'] != 0]
    ok = [r for r in rows if r['save_check'] == 0]
    off = [r for r in rows if r['save_check']]
    out = {'rule': clock, 'utc_from': utc_from, 'files': len(rows), 'files_put_right': len(put),
           'periods': [{'first': iso(a['start_utc']), 'last': iso(b['start_utc']), 'files': n, 'minutes_added': int(k)}
                       for k, a, b, n in _periods(rows, lambda r: r['added_min']) if k],
           'settings_h': sorted(set(int(r['setting_h']) for r in rows)),
           'changed_while_recording': sum(bool(r['changed']) for r in rows),
           'save_time_agrees': len(ok), 'save_time_hours_out': len(off), 'no_save_time': len(rows) - len(ok) - len(off)}
    L = [{'uk': 'The logging PC followed UK clock time%s. Times in UTC.' % (
              ' until %s and UTC from then on' % nice(utc_from) if utc_from else ''),
          'utc': 'The logging PC ran on UTC. Times in UTC.', 'recorded': 'Times left as recorded in the files.'}[clock]]
    if put:
        L.append('%d of %s put right:' % (len(put), files(len(rows))))
        for p in out['periods']:
            m = p['minutes_added']
            L.append('  %s to %s: %s, %d minutes %s (they were %s)' % (
                nice(p['first']), nice(p['last']), files(p['files']), abs(m), 'added' if m > 0 else 'taken off', 'slow' if m > 0 else 'fast'))
    else:
        L.append('No times were changed.')
    if out['changed_while_recording']:
        L.append('  (SkyPipe\'s time setting was changed during %s; both parts were put right.)' % files(out['changed_while_recording']))
    L.append('Check: %d of %s end within %d minutes of the moment Windows saved them, so their clock is right.'
             % (len(ok), files(len(rows)), SAVE_TOL_MIN))
    for k, a, b, n in _periods(rows, lambda r: r['save_check']):
        if k:
            L.append('  WARNING: %s, %s to %s, end %d minutes %s the moment they were saved: these times look %s.'
                     % (files(n), nice(iso(a['start_utc'])), nice(iso(b['start_utc'])), abs(k) * 60, 'before' if k > 0 else 'after',
                        'slow' if k > 0 else 'fast'))
    for rule, line in (('uk', 'were taken as UK clock time. If the PC ran on UTC then, say so on the Run tab.'),
                       ('utc', 'were taken as UTC. If the PC followed UK clock time then, say so on the Run tab.'),
                       ('recorded', 'were left as recorded. Say on the Run tab which clock the PC followed, to put them right.')):
        n = sum(r['rule'] == rule for r in off)
        if n:
            L.append('  %s of these %s' % (files(n), line))
    if out['no_save_time']:
        L.append('  %s no original save time to check against (copied files).' % (files(out['no_save_time']) + (' has' if out['no_save_time'] == 1 else ' have')))
    out['text'] = L
    return out
