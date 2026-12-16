# SPDX-License-Identifier: AGPL-3.0-only
# Magnetometer Neural Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""Magnetometer Neural Studio - mg_network - the neural network of local magnetic activity.

What it models: when the magnetometer is in range, its record holds sudden jumps (steps and spikes: the output
moves by 40 mV or more within a few seconds) and a background noise (the spread of the samples within each
minute). At LRO both follow the human day - fewest at 03-04 UT, most in the evening, more at weekends - so they
are local magnetic disturbance (people, vehicles, doors, appliances, metal moved near the sensor) rather than the
Earth's field, which does not jump in seconds. Knowing when the site is quiet says when the sensor can measure
the Earth's field, and how to place or shield it.
Method (as in 1420MHz Neural Studio and 143MHz Meteor Scatter Studio: trained with PyTorch, run with numpy, kept
in one portable model file - here .mgnn, JSON):
  1. Rhythm model (the baseline): for every in-range hour of each channel,
       log(jumps per hour) = a + daily harmonics (24 h, 12 h) + weekend term + fast-logging term,
       log(noise)          = the same form,
     fitted by Poisson maximum likelihood (jumps) and least squares (noise).
  2. Network: an ensemble of five small networks (tanh) learns what the rhythm leaves out - the hour-by-weekday
     pattern, the season, the sensor's output level, the channel and how disturbed the last 1, 3 and 24 hours
     were (disturbance comes in spells) - as a correction on top:
       log rate = log(rhythm rate) + network[0],   log noise = rhythm + network[1].
     Its last layer starts at zero, so an untrained network is the rhythm model.
  Weeks are dealt out in turn: every 5th week (from week 2) is the test, never seen in fitting; every 5th week (from
  week 0) stops the training in time; the rest train it. Scores: share of the Poisson deviance of the hourly jump
  counts explained (against a constant rate), share of the variance of log noise explained, on the test weeks.
Needs torch for training only.
Builds on: mg_clean (the minute states)."""
import json
import math
import os
import sys
import time
import numpy as np

_THIS = 'mg_network'      # this module's block ID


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


MODEL_VERSION = 'mgnn-1'
HIDDEN = (16,)
MEMBERS = 5
WEIGHT_DECAY = 1e-2
MIN_MINUTES = 45            # an hour is used when the channel was in range for at least this many minutes
NOISE_WEIGHT = 1.0          # weight of the noise loss against the jump loss
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


class Hours(object):
    """The hourly table: hour (hours since 1970), ch (channel 0..), jumps, minutes (in range), noise (median
    within-minute sd of good minutes, volts; NaN for slow logging), level (mean output, volts), fast (0/1),
    hist (the recent past of the same channel: log(1 + jumps per hour) over the last 1, 3 and 24 hours and log
    noise of the last hour, each with a 0/1 'known' flag)."""
    pass


def hour_table(R, F):
    """One row per channel and hour in which the channel was in range for MIN_MINUTES or more."""
    M = F.minute
    pad = int(M[0] % 60)
    N = len(M)
    nh = (pad + N + 59) // 60
    rows = {k: [] for k in ('hour', 'ch', 'jumps', 'minutes', 'noise', 'level', 'fast', 'hist')}
    h0 = int(M[0] // 60)
    for c in range(F.nch):
        st = np.full(nh * 60, 1, np.int8); st[pad:pad + N] = F.state[:, c]
        sd = np.full(nh * 60, np.nan); sd[pad:pad + N] = R['stats'][:, c, 1]
        lv = np.full(nh * 60, np.nan); lv[pad:pad + N] = R['stats'][:, c, 0]
        nn = np.zeros(nh * 60); nn[pad:pad + N] = R['n']
        st, sd, lv, nn = st.reshape(nh, 60), sd.reshape(nh, 60), lv.reshape(nh, 60), nn.reshape(nh, 60)
        inr = (st == 0) | (st == 3) | (st == 4)
        mins = inr.sum(1)
        jmp = ((st == 3) | (st == 4)).sum(1).astype(float)
        good = st == 0
        hn = np.array([np.median(sd[k][good[k]]) if good[k].sum() >= 20 else np.nan for k in range(nh)])
        cj, cm = np.concatenate([[0], np.cumsum(jmp)]), np.concatenate([[0], np.cumsum(mins)])

        def past(h, k):
            a = max(0, h - k)
            m = cm[h] - cm[a]
            return (np.log1p(60.0 * (cj[h] - cj[a]) / m), 1.0) if m >= 20 else (0.0, 0.0)
        use = np.nonzero(mins >= MIN_MINUTES)[0]
        for h in use:
            hist = list(past(h, 1)) + list(past(h, 3)) + list(past(h, 24))
            pn = hn[h - 1] if h > 0 else np.nan
            hist += [float(np.log(pn)), 1.0] if np.isfinite(pn) and pn > 0 else [0.0, 0.0]
            rows['hist'].append(hist)
            g = st[h] == 0
            fast = float(np.median(nn[h][inr[h]]) > 100)
            rows['hour'].append(h0 + h); rows['ch'].append(c)
            rows['jumps'].append(int(((st[h] == 3) | (st[h] == 4)).sum())); rows['minutes'].append(int(mins[h]))
            rows['noise'].append(float(np.median(sd[h][g])) if fast and g.sum() >= 20 else np.nan)
            rows['level'].append(float(np.nanmean(lv[h][inr[h]])))
            rows['fast'].append(fast)
    H = Hours()
    for k, v in rows.items():
        setattr(H, k, np.array(v))
    H.hour = H.hour.astype(np.int64)
    H.ch = H.ch.astype(int)
    H.hist = H.hist.reshape(len(H.hour), 8)
    return H


def _time_cols(hour):
    hod = (hour % 24 + 0.5) * 2 * math.pi / 24
    wd = ((hour // 24) + 3) % 7                          # 1 Jan 1970 was a Thursday; 0 = Monday
    doy = ((hour / 24.0) - 10957.0) % 365.2422 / 365.2422 * 2 * math.pi
    return hod, wd, doy


def rhythm_X(H):
    """Columns of the rhythm (baseline) model."""
    hod, wd, doy = _time_cols(H.hour)
    return np.column_stack([np.ones(len(H.hour)), np.cos(hod), np.sin(hod), np.cos(2 * hod), np.sin(2 * hod),
                            (wd >= 5).astype(float), H.fast])


def net_X(H, nch=2):
    """Inputs of the network."""
    hod, wd, doy = _time_cols(H.hour)
    onehot = np.eye(7)[wd]
    chs = np.eye(nch)[H.ch]
    return np.column_stack([np.cos(hod), np.sin(hod), np.cos(2 * hod), np.sin(2 * hod), onehot, np.cos(doy),
                            np.sin(doy), H.level, np.minimum(H.level - 0.08, 4.98 - H.level), H.fast, chs, H.hist])


def split(H):
    """Masks: train, stop, test (weeks dealt out in turn)."""
    wk = H.hour // (24 * 7)
    test = wk % 5 == 2
    stop = wk % 5 == 0
    return ~test & ~stop, stop, test


def _fit_rhythm(X, H, tr):
    """Poisson GLM for the jump rate (per in-range minute x 60), least squares for log noise. Per channel."""
    out = {}
    for c in np.unique(H.ch):
        m = tr & (H.ch == c)
        A, y, e = X[m], H.jumps[m].astype(float), H.minutes[m] / 60.0
        b = np.zeros(A.shape[1]); b[0] = math.log(max(y.sum() / e.sum(), 1e-3))
        for _ in range(50):                              # Newton (IRLS)
            mu = e * np.exp(A @ b)
            g = A.T @ (y - mu)
            Hs = (A * mu[:, None]).T @ A + 1e-3 * np.eye(A.shape[1])
            b += np.linalg.solve(Hs, g)
        mn = m & np.isfinite(H.noise)
        cols = [k for k in range(A.shape[1]) if k != A.shape[1] - 1]       # noise only exists for fast logging
        bn = np.zeros(A.shape[1])
        if mn.sum() > 20:
            An = X[mn][:, cols]
            bn[cols] = np.linalg.lstsq(An, np.log(H.noise[mn]), rcond=None)[0]
        out[int(c)] = {'jumps': b.tolist(), 'noise': bn.tolist()}
    return out


def rhythm_predict(rh, H):
    """(jumps expected in each row's in-range minutes, log noise) from the rhythm model."""
    X = rhythm_X(H)
    lr, ln = np.zeros(len(H.hour)), np.zeros(len(H.hour))
    for c, p in rh.items():
        m = H.ch == int(c)
        lr[m] = X[m] @ np.asarray(p['jumps'])
        ln[m] = X[m] @ np.asarray(p['noise'])
    return np.exp(lr) * H.minutes / 60.0, ln


def mlp_forward(x, sizes, params):
    """Forward pass of a tanh network (numpy). params: all weights and biases, layer by layer (W row-major, b)."""
    h = np.asarray(x, float)
    k = 0
    for i in range(len(sizes) - 1):
        a, b = sizes[i], sizes[i + 1]
        W = params[k:k + a * b].reshape(b, a); k += a * b
        bb = params[k:k + b]; k += b
        h = h @ W.T + bb
        if i < len(sizes) - 2:
            h = np.tanh(h)
    return h


def predict(model, H):
    """Rhythm and network predictions for every row: dict of arrays jumps_rhythm, jumps_net (expected jumps in the
    row's in-range minutes), noise_rhythm, noise_net (volts)."""
    rh = model['rhythm']
    mu0, ln0 = rhythm_predict(rh, H)
    Z = (net_X(H, model['nch']) - np.asarray(model['x_mean'])) / np.asarray(model['x_sd'])
    c = np.mean([mlp_forward(Z, model['sizes'], np.asarray(p, float)) for p in model['members']], 0)
    return {'jumps_rhythm': mu0, 'jumps_net': mu0 * np.exp(c[:, 0]),
            'noise_rhythm': np.exp(ln0), 'noise_net': np.exp(ln0 + c[:, 1])}


def _poisson_dev(y, mu):
    mu = np.maximum(mu, 1e-9)
    t = np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / mu), 0.0)
    return float(2 * np.sum(t - (y - mu)))


def scores(model, H, mask):
    """Scores on the rows in mask."""
    P = predict(model, H)
    y = H.jumps.astype(float)
    out = {'hours': int(mask.sum())}
    if not mask.any():
        return out
    tr = split(H)[0]
    rate = y[tr].sum() / H.minutes[tr].sum() * 60
    null = rate * H.minutes[mask] / 60.0
    dn = _poisson_dev(y[mask], null)
    out['jumps_explained_rhythm'] = round(1 - _poisson_dev(y[mask], P['jumps_rhythm'][mask]) / dn, 4)
    out['jumps_explained_network'] = round(1 - _poisson_dev(y[mask], P['jumps_net'][mask]) / dn, 4)
    m = mask & np.isfinite(H.noise)
    if m.sum() > 5:
        ln = np.log(H.noise[m])
        v = np.var(ln)
        out['noise_hours'] = int(m.sum())
        out['noise_explained_rhythm'] = round(1 - np.mean((ln - np.log(P['noise_rhythm'][m])) ** 2) / v, 4)
        out['noise_explained_network'] = round(1 - np.mean((ln - np.log(P['noise_net'][m])) ** 2) / v, 4)
    # the hour-of-day profile (all channels): correlation of observed and predicted mean jumps per hour
    hod = H.hour[mask] % 24
    o = np.array([y[mask][hod == k].sum() / max(H.minutes[mask][hod == k].sum(), 1) * 60 for k in range(24)])
    q = np.array([P['jumps_net'][mask][hod == k].sum() / max(H.minutes[mask][hod == k].sum(), 1) * 60 for k in range(24)])
    out['r_hour_profile_network'] = round(float(np.corrcoef(o, q)[0, 1]), 4)
    return out


def train(H, nch=2, seed=1, progress=None, members=MEMBERS, epochs=2000):
    """Fits the rhythm model and trains the network ensemble. Returns the model (dict, saveable as .mgnn)."""
    import torch
    tr, va, te = split(H)
    if tr.sum() < 100 or va.sum() < 20:
        raise ValueError('too little in-range data to train (%d hours)' % tr.sum())
    rh = _fit_rhythm(rhythm_X(H), H, tr)
    mu0, ln0 = rhythm_predict(rh, H)
    if progress:
        progress('Rhythm model fitted on %d in-range hours (both channels)' % tr.sum())
    X = net_X(H, nch)
    xmu, xsd = X[tr].mean(0), X[tr].std(0) + 1e-9
    Xt = torch.tensor((X - xmu) / xsd, dtype=torch.float64)
    yt = torch.tensor(H.jumps.astype(float))
    lm = torch.tensor(np.log(np.maximum(mu0, 1e-9)))
    hasn = np.isfinite(H.noise)
    nt = torch.tensor(np.where(hasn, np.log(np.where(hasn, H.noise, 1.0)) - ln0, 0.0))
    nm = torch.tensor(hasn.astype(float))
    itr, iva = torch.tensor(np.nonzero(tr)[0]), torch.tensor(np.nonzero(va)[0])
    sizes = [X.shape[1]] + list(HIDDEN) + [2]
    nvar = float(np.var(np.log(H.noise[tr & hasn]))) if (tr & hasn).any() else 1.0

    def loss_fn(net, idx):
        o = net(Xt[idx])
        eta = lm[idx] + o[:, 0]
        lj = (torch.exp(eta) - yt[idx] * eta).mean()
        ln = (((o[:, 1] - nt[idx]) ** 2) * nm[idx]).sum() / (nm[idx].sum() + 1e-9) / nvar
        return lj + NOISE_WEIGHT * ln
    params, best_eps = [], []
    t0 = time.time()
    for mem in range(members):
        torch.manual_seed(seed + 1000 * mem)
        layers = []
        for i in range(len(sizes) - 1):
            layers.append(torch.nn.Linear(sizes[i], sizes[i + 1]).double())
            if i < len(sizes) - 2:
                layers.append(torch.nn.Tanh())
        net = torch.nn.Sequential(*layers)
        with torch.no_grad():
            net[-1].weight.zero_(); net[-1].bias.zero_()
        opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=WEIGHT_DECAY)
        best, best_state, best_ep, bad = 1e99, None, 0, 0
        for ep in range(epochs):
            perm = itr[torch.randperm(len(itr))]
            for chunk in torch.split(perm, 512):
                loss = loss_fn(net, chunk)
                opt.zero_grad(); loss.backward(); opt.step()
            with torch.no_grad():
                vl = float(loss_fn(net, iva))
            if vl < best - 1e-6:
                best, best_ep, bad = vl, ep, 0
                best_state = [p.detach().clone() for p in net.parameters()]
            else:
                bad += 1
            if progress and ep % 50 == 0:
                progress('Training network %d of %d: epoch %d, stopping-set loss %.4f (best %.4f at %d)'
                         % (mem + 1, members, ep, vl, best, best_ep))
            if bad > 150:
                break
        with torch.no_grad():
            for p, s in zip(net.parameters(), best_state):
                p.copy_(s)
        params.append(np.concatenate([np.concatenate([l.weight.detach().numpy().ravel(), l.bias.detach().numpy().ravel()])
                                      for l in net if isinstance(l, torch.nn.Linear)]).tolist())
        best_eps.append(best_ep)
    model = {'format': MODEL_VERSION, 'created': time.strftime('%Y-%m-%d %H:%M'), 'nch': nch,
             'rhythm': dict((str(k), v) for k, v in rh.items()), 'sizes': sizes, 'members': params,
             'x_mean': xmu.tolist(), 'x_sd': xsd.tolist(), 'best_epoch': best_eps,
             'train_seconds': round(time.time() - t0, 1), 'site': dict(_sib('mg_physics').SITE)}
    model['metrics'] = dict((k, scores(model, H, m)) for k, m in (('train', tr), ('stop', va), ('test', te)))
    return model


def evaluate(model, H):
    tr, va, te = split(H)
    return dict((k, scores(model, H, m)) for k, m in (('train', tr), ('stop', va), ('test', te)))


def activity_grid(model, H, c):
    """Network jumps per in-range hour for channel c on a weekday x hour-of-day grid (7 x 24), at the channel's
    median level, fast logging, mid-September - and the observed grid (NaN where no data)."""
    G = Hours()
    hrs = []
    base = 20343 * 24          # Monday 12 Sep 2025, 00 UT
    for d in range(7):
        for h in range(24):
            hrs.append(base + d * 24 + h)
    G.hour = np.array(hrs, np.int64)
    G.ch = np.full(len(hrs), c)
    m = H.ch == c
    G.level = np.full(len(hrs), float(np.median(H.level[m])) if m.any() else 2.5)
    G.fast = np.ones(len(hrs))
    G.minutes = np.full(len(hrs), 60)
    G.jumps = np.zeros(len(hrs))
    G.noise = np.full(len(hrs), np.nan)
    G.hist = np.zeros((len(hrs), 8))          # recent past unknown: the typical hour
    P = predict(model, G)
    net = P['jumps_net'].reshape(7, 24)
    obs = np.full((7, 24), np.nan)
    hod, wd, _ = _time_cols(H.hour)
    for d in range(7):
        for h in range(24):
            k = m & (wd == d) & ((H.hour % 24) == h)
            if H.minutes[k].sum() >= 120:
                obs[d, h] = H.jumps[k].sum() / H.minutes[k].sum() * 60
    return net, obs, P['noise_net'].reshape(7, 24)


def save(model, fn):
    with open(fn, 'w', encoding='utf-8') as fh:
        json.dump(model, fh)


def load(fn):
    with open(fn, 'r', encoding='utf-8') as fh:
        m = json.load(fh)
    if m.get('format') != MODEL_VERSION:
        raise ValueError('%s is not a Magnetometer Neural Studio model (.mgnn)' % fn)
    return m
