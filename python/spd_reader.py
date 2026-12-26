"""Reader for Radio-SkyPipe .spd files (as written by the UKRAA magnetometer logger at LRO). V1.2_251226

The times are put right. SkyPipe takes the PC's clock, subtracts the time setting stored in the file and
calls the result UT, which is an hour slow in winter when the setting is left at 1. read_spd() returns UTC = file time +
setting - UK clock offset; clock='utc' is for a PC that runs on UTC (UTC = file time + setting) and clock='recorded'
leaves the times as they are. The rule lives in one place, blocks/mg_clock.py (skypipe_to_utc).

Layout (little-endian):
  0   char[10]  version/id string
  10  double    start time (OLE automation date, days since 1899-12-30)
  18  double    end time
  26  double    latitude, longitude, MaxY, MinY (4 doubles)
  58  int16     time setting: hours that SkyPipe took off the PC's clock
  60  char[10]  source, char[20] author, char[20] local name, char[40] location
  150 int16     number of channels
  152 int32     note length N
  156 char[N]   note (contains metadata, e.g. sample period)
  then records: double time (OLE date) + n_channels * double
"""
import os
import re
import struct
import sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blocks'))
from mg_clock import skypipe_to_utc

OLE_EPOCH = np.datetime64('1899-12-30T00:00:00')


def read_header(buf):
    start, end = struct.unpack_from('<dd', buf, 10)
    setting = struct.unpack_from('<h', buf, 58)[0]
    nch = struct.unpack_from('<h', buf, 150)[0]
    nlen = struct.unpack_from('<i', buf, 152)[0]
    note = buf[156:156 + nlen].decode('latin-1', 'replace')
    meta = {}
    for part in re.split('\xff', note):
        if '\xc8' in part:
            k, v = part.split('\xc8', 1)
            meta[k.replace('MetaData_', '').strip(' :')] = v.strip()
    m = re.search(r'Requested Sample Period:\s*\xc8?(\d+)', note)
    return dict(start=start, end=end, setting=setting, nch=nch, data_offset=156 + nlen, note=note, meta=meta,
                period_ms=int(m.group(1)) if m else None)


def read_spd(path, clock='uk'):
    """Return (times as numpy datetime64[ms], data array (n, nch), header dict). clock: the logging PC's clock, 'uk' or 'utc'
    (the times come out in UTC), or 'recorded' (as in the file)."""
    with open(path, 'rb') as f:
        buf = f.read()
    h = read_header(buf)
    rec = 8 * (1 + h['nch'])
    n = (len(buf) - h['data_offset']) // rec
    a = np.frombuffer(buf, dtype='<f8', count=n * (1 + h['nch']), offset=h['data_offset']).reshape(n, 1 + h['nch'])
    ms = (a[:, 0] * 86400e3).astype('int64')
    if n:
        sec = ms / 1e3 - 25569 * 86400.0
        ms = ms + np.rint((skypipe_to_utc(sec, h['setting'], clock) - sec) / 60).astype('int64') * 60000
    return OLE_EPOCH + ms.astype('timedelta64[ms]'), a[:, 1:].copy(), h


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('python spd_reader.py <file.spd> [more files]      shows what is in them, with the times as recorded and in UTC')
    for fn in sys.argv[1:]:
        t, x, h = read_spd(fn)
        r = read_spd(fn, 'recorded')[0]
        print('%s: %d readings of %d channel(s), SkyPipe time setting %d h, sample period %s ms' % (os.path.basename(fn), len(t), h['nch'], h['setting'], h['period_ms']))
        for name, i in (('first', 0), ('last', -1)) if len(t) else ():
            print('  %-5s reading: %s as recorded, %s UTC (PC on UK clock time)   %s V' % (name, str(r[i])[:19], str(t[i])[:19], ' '.join('%.3f' % v for v in x[i])))
