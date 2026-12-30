"""Generated from the pinned Round 6 CPU calculations. No historical trial input."""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import runpy

import numpy as np
import mujoco as mj

from flows import sha as h, digest as H
from sustain import summarize as sustain

SOURCES = Path(__file__).resolve().parent / "sources"
spec = spec_from_file_location("public_eval", SOURCES / "eval.py")
ev = module_from_spec(spec)
spec.loader.exec_module(ev)
play = runpy.run_path(str(SOURCES / "start.py"))["play"]
mask = mj.mjtState.mjSTATE_INTEGRATION


def rule(methods, name, packet):
    return methods.rule(name, packet)


def chain(methods, packet):
    return methods.relay(packet)


def saved_key(p, target, raw):
    # These four original source identifiers preserve the historical provenance field.
    return H(dict(scene=p.scene, raw=h(raw), target=h(target.tobytes()), **{'physics': 'c5872729f701a810a70a6d1a088529747f113f3e09cbb97e1bf14111f780afe1', 'relay': 'ed3dfb5ce8878f98c2fa7bf7e2f12a9dc912430f79530b5689d05d34c5604e1e', 'legacy': '209c5018a4666b1a81a7f02fc13bbaea25eebfffad295747d7959dcad5bf4770', 'env': '0176a4c2d51b1b403d9cd1e896f2229e4d0b2a8dec28c37a5a3b135771634801'}))



# plant.py
def turns(pen):
    x, y, _ = ev.axis(pen[:, 3:]).T
    line = x + 1j * y
    return float(abs((line[:-1].conj() * line[1:]).imag.sum()) / (2 * np.pi))


# plant.py
def goals(eye):
    initial, target = play(eye)
    t = np.array(target)
    assert not initial and t.shape == (48, 22) and np.isfinite(t).all()
    return t


# plant.py
class Plant:

    def __init__(self, scene):
        assert scene in ['standard', 'thick']
        self.scene = scene
        with np.load(SOURCES / 'scene.npz', allow_pickle=False) as src:
            m = mj.MjModel.from_binary_path('hand.mjb', {'hand.mjb': src['mjb' if scene == 'standard' else 'mjb_thick'].tobytes()})
            self.static, self.dynamic, self.speed = (src['static'], src['dynamic'], src['speed'].item())
            self.diff = self.static - self.dynamic
        assert m.opt.timestep == 0.005 and m.nq == 29
        self.m = m
        self.size = mj.mj_stateSize(m, mask)
        self.pen, = np.flatnonzero(m.geom_bodyid == m.nbody - 1)
        self.r, self.half = m.geom_size[self.pen, :2]
        self.data = mj.MjData(m)
        self.scratch = mj.MjData(m)

    def start(self, seed):
        self.m.dof_frictionloss[:22] = self.static
        eye = ev.drop(self.m, self.data, seed)
        return (eye, goals(eye))

    def snapshot(self, d):
        s = np.empty(self.size, dtype='<f8')
        mj.mj_getState(self.m, d, s, mask)
        return s.tobytes()

    def restore(self, d, raw):
        mj.mj_resetData(self.m, d)
        mj.mj_setState(self.m, d, np.frombuffer(raw, dtype='<f8').copy(), mask)
        assert self.snapshot(d) == raw

    def floor(self, v):
        z = ev.axis(v[:, 3:])[:, 2]
        return np.flatnonzero(v[:, 2] - self.r * np.sqrt(np.maximum(0, 1 - z * z)) - self.half * abs(z) <= 0)

    def score(self, q, touch, invalid=False):
        pen = q[:, 22:]
        ids = self.floor(pen)
        j = int(ids[0]) if ids.size else -1
        spin = turns(pen[:j] if j >= 0 else pen)
        safe = bool(not invalid and touch is not None and (j == -1))
        return dict(touch=touch, floor=j, turns=spin, safe=safe, passed=safe and spin >= 10, steps=len(q) - 1, history=h(q.tobytes()), invalid=invalid)

    def advance(self, d, targets, start, n, phase, delay, pulse, touch, q):
        m = self.m
        step = mj.mj_step
        dyn, diff, speed = (self.dynamic, self.diff, self.speed)
        pen = self.pen
        warn = d.warning.number
        q[0] = d.qpos
        for i in range(n):
            d.ctrl[::2] = targets[(start + i + phase) % 48]
            if pulse and delay <= i < delay + 6:
                d.ctrl[34] += pulse * 0.014
            for j in range(4):
                m.dof_frictionloss[:22] = dyn + diff * np.exp(-(d.qvel[:22] / speed) ** 2)
                step(m, d)
                k = 4 * i + j + 1
                if warn.any():
                    return (touch, k - 1, True)
                if touch is None:
                    c = d.contact
                    if ((m.geom_bodyid[c.geom] != 0).all(axis=1) & (c.geom == pen).any(axis=1) & (c.dist <= 0)).any():
                        touch = 4 * start + k
                q[k] = d.qpos
        return (touch, n * 4, False)


# paired.py
class Guard(Plant):

    def advance(self, d, targets, start, n, phase, delay, pulse, touch, q):
        a, k, bad = super().advance(d, targets, start, n, phase, delay, pulse, touch, q)
        if d is self.scratch:
            if bad or not np.isfinite(q[:k + 1]).all():
                raise RuntimeError('invalid projection; hold')
        elif not np.isfinite(q[:k + 1]).all():
            raise RuntimeError('non-finite world; hold')
        return (a, k, bad)

    def score(self, q, touch, invalid=False):
        r = super().score(q, touch, invalid)
        if invalid:
            r.update(safe=False, passed=False, turns=0.0)
        return r


# feedback.py
def project(p, raw, target, phase, t, horizon, touch, delay=0, pulse=0, cache=()):
    d = p.scratch
    packets = []
    initial = raw
    work = 0
    for i, dt in enumerate(range(0, horizon, 48)):
        n = min(48, horizon - dt)
        if i < len(cache):
            old = cache[i]
            assert not pulse and old['raw'] == initial and (old['t'] == t + dt) and (old['touch'] == touch) and (old['n'] == n) and (old['phase'] == phase)
            record = old
        else:
            p.restore(d, initial)
            q = np.empty((4 * n + 1, 29))
            contacted, k, bad = p.advance(d, target, t + dt, n, phase, delay, pulse if dt == 0 else 0, touch, q)
            work += k
            record = dict(raw=initial, t=t + dt, touch=touch, n=n, phase=phase, q=q[:k + 1], end=p.snapshot(d), contacted=contacted, bad=bad)
        packets.append(record)
        if record['bad']:
            break
        initial, touch = (record['end'], record['contacted'])
    points = np.concatenate([b['q'][:-1, 22:] for b in packets] + [packets[-1]['q'][-1:, 22:]], axis=0)
    hit = p.floor(points)
    floor = int(hit[0]) if len(hit) else -1
    if packets[-1]['bad']:
        floor = 1
    assert floor == -1 or 1 <= floor <= 4 * horizon
    turn = turns(points)
    return (packets, dict(horizon=horizon, floor=floor, touch=touch is not None, turns=round(turn * 1000), height=round(points[-1, 2] * 1000), tilt=round(abs(float(ev.axis(points[-1, 3:])[2])) * 1000)), work)


# starts.py
def history(a, q):
    assert a['steps'] == 12000 and a['history'] == h(q.tobytes()) and (not a['invalid'])
    a['actions'] = [c['t'] for c in a['checks'] if c['action'] >= 0]
    a['sustain'] = sustain(q, a['touch'], a['floor'], a['actions'])
    return a


# previous.py
def senseargs(t, m, changes):
    return dict(tick=t, floor=m['floor'], turns=m['turns'], changes=changes)


# previous.py
def classify(fs, t, m, changes):
    return rule(fs, 'sense', senseargs(t, m, changes))


# previous.py
def tuning(mode, original, options):
    return dict(mode=mode, original=dict(grade=original['grade'], turns=original['forecast']['turns'], tail=original['forecast']['tail']), options=options)


# previous.py
def probe(p, raw, target, t, touch, phase, a, k, duration, trail):
    """Return path and physical summaries. Stop computing rejected proposals at the first bad 0.48s chunk."""
    offset, delay, pulse = a
    r = p.scratch
    shift = (phase + offset) % 48
    p.restore(r, raw)
    block = np.empty((4 * duration + 1, 29))
    k0 = 0
    hit = -1
    right = None
    commit = None
    while k0 < duration:
        n = min(24, duration - k0)
        touch, steps, bad = p.advance(r, target, t + k0, n, shift, delay, pulse if k0 == 0 else 0, touch, block[4 * k0:])
        assert not bad
        trail['forecast'] += steps
        local = p.floor(block[k0 * 4:(k0 + n) * 4 + 1, 22:])
        if len(local):
            hit = int(k0 * 4 + local[0])
            k0 += n
            break
        k0 += n
        if k0 == min(48, duration):
            commit = (p.snapshot(r), touch, block[:4 * k0 + 1].copy())
        if k0 == 144:
            right = (p.snapshot(r), touch)
    assert hit == -1 or hit > 0
    if hit >= 0:
        return (dict(horizon=duration, floor=hit, touch=touch != None, turns=0, tail=0, height=0, reserve=-1), None, [], k0)

    def net(q):
        return round(turns(q[:, 22:]) * 1000)
    score = net(block)
    tail = net(block[-601:])
    result = dict(horizon=duration, floor=-1, touch=touch != None, turns=score, tail=tail, height=round(block[-1, 24] * 1000), reserve=-1)
    checks = []
    if k and duration >= 288 and (touch is not None):
        result['reserve'] = 0
        for a2 in ((0, 0, 2), (0, 0, -2), (3, 0, 0), (-3, 0, 0)):
            z, _, _, used = probe(p, right[0], target, t + 144, right[1], shift, a2, False, duration - 144, trail)
            ok = z['floor'] == -1 and z['touch'] and (z['turns'] * 156 >= 1000 * (duration - 144))
            checks.append(dict(action=a2, ok=ok, forecast=z, steps=used * 4))
            if ok:
                result['reserve'] = 1
                break
    return (result, commit, checks, k0)


# previous.py
def choose(p, raw, fs, target, t, touch, phase, details, trail):
    menu = rule(fs, 'act', {'mode': details['mode']})['menu']
    duration = min(300, 3000 - t)
    mode = details['mode']
    m, _, tests, n = probe(p, raw, target, t, touch, phase, [0, 0, 0], True, duration, trail)
    original = dict(forecast=m, reserve_tests=tests, steps=n * 4, grade=rule(fs, 'recover', dict(m, mode=mode))['grade'])
    cap = rule(fs, 'tune', tuning(mode, original, []))['limit']
    rows = []
    possible = []
    commits = {}
    n_strong = 0
    for i, a in enumerate(menu[:details['depth']]):
        assert a[2] == 0 or a[1] + 6 <= duration
        m, fact, tests, n = probe(p, raw, target, t, touch, phase, a, True, duration, trail)
        grade = rule(fs, 'recover', dict(m, mode=mode))['grade']
        rows.append(dict(index=i, action=a, forecast=m, grade=grade, reserve_tests=tests, steps=4 * n))
        if grade:
            assert fact and m['floor'] == -1 and m['touch']
            possible.append(dict(index=i, grade=grade, reserve=m['reserve'], turns=m['turns'], tail=m['tail'], height=m['height'], effort=10 * abs(a[0]) + abs(a[2])))
            commits[i] = fact
            n_strong += int(grade == 2)
            if n_strong >= cap:
                break
    answer = rule(fs, 'tune', tuning(mode, original, possible))
    j = answer['index']
    assert answer['limit'] == cap and (j == -1 and (mode == 'slow' or not possible) or j in commits)
    return (dict(original=original, alternatives=rows, options=possible, action=j), commits.get(j))


# previous.py
def control(p, fs, eye):
    target = goals(eye)
    q = np.empty((12001, 29))
    cache = []
    spent = {'forecast': 0}
    bad = fallen = False
    t = phase = changes = 0
    touch = None
    checks = []
    start = t
    while t < 3000:
        n = min(48, 3000 - t)
        delay = pulse = 0
        if not fallen:
            raw = p.snapshot(p.data)
            normal, m, k = project(p, raw, target, phase, t, min(144, 3000 - t), touch, cache=cache)
            spent['forecast'] += k
            details = classify(fs, t, m, changes)
            ck = dict(t=t, state=h(raw), changes=changes, phase=phase, touch=touch, passive=m, action=-1, **details)
            commit = None
            if details['mode'] != 'keep':
                assert (m['floor'] > 0 or details['mode'] == 'slow') and changes < 12
                tested, commit = choose(p, raw, fs, target, t, touch, phase, details, spent)
                strike = tested['original']['forecast']['floor']
                assert m['floor'] == (strike if strike <= 4 * m['horizon'] else -1)
                ck.update(tested)
                if commit:
                    sel = ck['alternatives'][ck['action']]
                    off, delay, pulse = sel['action']
                    phase = (phase + off) % 48
                    changes += 1
            if commit is None:
                commit = (normal[0]['end'], normal[0]['contacted'], normal[0]['q'])
                cache = normal[1:]
            else:
                cache = []
            checks.append(ck)
        touch, steps, bad = p.advance(p.data, target, t, n, phase, delay, pulse, touch, q[4 * t:4 * (t + n) + 1])
        if bad:
            raise ValueError('invalid main trajectory; stop')
        if not fallen:
            assert p.snapshot(p.data) == commit[0] and touch == commit[1] and np.array_equal(q[4 * t:4 * (t + n) + 1], commit[2])
            fallen = len(p.floor(q[t * 4:4 * (t + n) + 1, 22:])) > 0
        t += n
    result = p.score(q, touch, False)
    result.update(checks=checks, forecast_steps=spent['forecast'], from_tick=start, shared=False)
    return (history(result, q), q)


# relay.py
def request(c):
    if c['mode'] != 'catch' or c['t'] != 0 or c['action'] != -1 or (not 1 <= c['passive']['floor'] <= 192):
        return None
    assert not c['options'] and len(c['alternatives']) == 195
    assert all((x['forecast']['floor'] > 0 and x['grade'] == 0 for x in c['alternatives']))
    rows = sorted([[a['index'], a['forecast']['floor'], *a['action']] for a in c['alternatives']], key=lambda r: (-r[1], r[0]))[:8]
    return dict(tick=0, mode='catch', applied=c['action'], valid=len(c['options']), floor=c['passive']['floor'], attempts=len(c['alternatives']), rows=rows, tests=[])


# relay.py
def foresee(p, raw, target, u, move, prefix, spent):
    idx, cut, shift, pulse = move
    ph, delay, thumb = u
    d = p.scratch
    points = np.empty((1201, 29))
    key = (*u, cut)
    if key not in prefix:
        p.restore(d, raw)
        touch, num, bad = p.advance(d, target, 0, cut, ph % 48, delay, thumb, None, points)
        assert not bad and num == cut * 4 and (not len(p.floor(points[:num + 1, 22:])))
        spent['forecast'] += num
        prefix[key] = (p.snapshot(d), touch, points[:num + 1].copy())
    now0, touch, q = prefix[key]
    p.restore(d, now0)
    points[:cut * 4 + 1] = q
    pos = cut
    phase = (ph + shift) % 48
    for end in [48, 96, 144, 192, 240, 288, 300]:
        touch, k, bad = p.advance(d, target, pos, end - pos, phase, 0, pulse if pos == cut else 0, touch, points[4 * pos:])
        assert not bad
        spent['forecast'] += k
        hit = p.floor(points[4 * pos:4 * end + 1, 22:])
        if len(hit):
            return ([int(4 * pos + hit[0]), int(touch != None), 0, 0, -1], dict(at_cut=h(now0)))
        pos = end
        if end == 144:
            later = (p.snapshot(d), touch)
        if end == 48:
            commit = h(p.snapshot(d))
    reserve = 0
    probes = []
    for a in ((0, 0, 2), (0, 0, -2), (3, 0, 0), (-3, 0, 0)):
        z, _, _, n = probe(p, later[0], target, 144, later[1], phase, a, False, 156, spent)
        probes.append([list(a), z])
        if z['floor'] == -1 and z['touch'] and (z['turns'] >= 1000):
            reserve = 1
            break
    fact = [-1, int(touch != None), round(turns(points[:, 22:]) * 1000), round(turns(points[-601:, 22:]) * 1000), reserve]
    return (fact, dict(at_cut=h(now0), at_48=commit, qhash=h(points.tobytes()), probes=probes))


# relay.py
def search(fs, p, raw, target, c):
    pkt = request(c)
    if pkt is None:
        return None
    assert c['state'] == h(raw) and c['changes'] == c['phase'] == 0 and (c['touch'] == None)
    original = chain(fs, pkt)[-1]
    plan = original['plan']
    prefix = {}
    facts = []
    spent = {'forecast': 0}
    provenance = saved_key(p, target, raw)
    hits = 0
    good = 0
    for j, m in enumerate(plan):
        fact, z = foresee(p, raw, target, c['alternatives'][m[0]]['action'], m, prefix, spent)
        test = [j, *fact]
        pkt['tests'].append(test)
        facts.append(z)
        trial = rule(fs, 'bridge', dict(plan=plan, tests=[test]))
        if trial['eligible']:
            good += 1
        if good == original['limit']:
            break
    out = chain(fs, pkt)
    a = out[-1]
    assert a['plan'] == plan and a['limit'] == original['limit'] and (len(out[-2]['eligible']) == good)
    return dict(key=provenance, packet=pkt, answer=a, forecasts=facts, eligible=good, spent=spent['forecast'], hits=hits)


# relay.py
def actout(p, fs, target, raw, c, res):
    answer = res['answer']
    j = answer['index']
    assert j >= 0
    idx, cut, shift, pulse = answer['plan'][j]
    first = c['alternatives'][idx]['action']
    ph, delay, thumb = first
    q = np.empty((12001, 29))
    p.restore(p.data, raw)
    touch, k, bad = p.advance(p.data, target, 0, cut, ph % 48, delay, thumb, None, q)
    mid = p.snapshot(p.data)
    assert not bad and h(mid) == res['forecasts'][j]['at_cut']
    phase = (ph + shift) % 48
    touch, k, bad = p.advance(p.data, target, cut, 48 - cut, phase, 0, pulse, touch, q[4 * cut:])
    assert not bad and h(p.snapshot(p.data)) == res['forecasts'][j]['at_48']
    assert not len(p.floor(q[:193, 22:]))
    t = 48
    changes = 2
    cache = []
    fallen = False
    checks = []
    spent = {'forecast': 0}
    diag = {}
    start = 0
    prior = None
    diag[48] = p.snapshot(p.data)
    while t < 3000:
        n = min(48, 3000 - t)
        delay = pulse = 0
        if not fallen:
            raw = p.snapshot(p.data)
            normal, m, k = project(p, raw, target, phase, t, min(144, 3000 - t), touch, cache=cache)
            spent['forecast'] += k
            details = classify(fs, t, m, changes)
            ck = dict(t=t, state=h(raw), changes=changes, phase=phase, touch=touch, passive=m, action=-1, **details)
            commit = None
            if details['mode'] != 'keep':
                assert (m['floor'] > 0 or details['mode'] == 'slow') and changes < 12
                if diag is not None:
                    diag[t] = raw
                tested, commit = choose(p, raw, fs, target, t, touch, phase, details, spent)
                strike = tested['original']['forecast']['floor']
                assert m['floor'] == (strike if strike <= 4 * m['horizon'] else -1)
                ck.update(tested)
                if commit:
                    sel = ck['alternatives'][ck['action']]
                    off, delay, pulse = sel['action']
                    phase = (phase + off) % 48
                    changes += 1
            if commit is None:
                commit = (normal[0]['end'], normal[0]['contacted'], normal[0]['q'])
                cache = normal[1:]
            else:
                cache = []
            checks.append(ck)
        touch, steps, bad = p.advance(p.data, target, t, n, phase, delay, pulse, touch, q[4 * t:4 * (t + n) + 1])
        if bad:
            raise ValueError('invalid main trajectory; stop')
        if not fallen:
            assert p.snapshot(p.data) == commit[0] and touch == commit[1] and np.array_equal(q[4 * t:4 * (t + n) + 1], commit[2])
            fallen = len(p.floor(q[t * 4:4 * (t + n) + 1, 22:])) > 0
        t += n
    result = p.score(q, touch, False)
    result.update(checks=checks, forecast_steps=spent['forecast'], from_tick=start, shared=False)
    history(result, q)
    result['actions'] = [0, cut] + result['actions']
    result['sustain'] = sustain(q, touch, result['floor'], result['actions'])
    assert len(result['actions']) <= 12
    return (result, q, mid, diag)


# relay.py
def improve(p, fs, target, raw, base, q):
    c = base['checks'][0]
    relay = search(fs, p, raw, target, c)
    if relay is None or relay['answer']['index'] == -1:
        return (base, q, relay, None, {})
    final, z, mid, extra = actout(p, fs, target, raw, c, relay)
    assert np.array_equal(q[0], z[0])
    return (final, z, relay, mid, extra)
