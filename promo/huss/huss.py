"""THE huss: the owner approved this sound on 2026-12-02 ("That huss sound is
perfect. Let's keep that for everything involving the Huss projects moving
forward"). Use this file and huss_params.json, unchanged, for every Huss ad.

It is an imitation of a reference clip the owner sent (the meme's original
post), generated from scratch: none of the clip's audio is used or stored
here, only numbers measured on it (pitch arcs, timings) and ~75 settings per
breath that a CMA-ES fit tuned until this generator's output landed on the
clip's measurements (log-mel picture, band levels, harmonic strengths).

What the reference is (measured with its music bed separated out):
  three breaths, 0 / 237 / 421 ms apart, ~195 / 150 / 157 ms long, each:
  - a breathy "h" into a squeaky young voice whose pitch ARCS up and back
    (1st 324 -> 454 Hz, 2nd 406 -> 461, 3rd 440 -> 480), on a vowel with
    strong harmonics near 0.9 and 1.8 kHz; late in the voice the 1.8 kHz
    peak slides up to ~2.2-2.5 kHz (the tongue moving into the "sh")
  - then the pitch drops (to ~300, the 1st to ~220) into a faint murmur
  - and a bright hiss, 4-16 kHz, that brightens as it goes and runs past the
    voice to the end
Speech-to-text hears the reference as "Hush! Hush! Hush!" and this the same.

Each breath is three parts, each made new from its own noise (so no two are
alike and nothing is a repeated sample):
  voice   additive harmonics on the pitch arc, through a moving vowel
  h       noise through the same vowel
  hiss    noise through a coarse moving shape (8 bands x 4 moments)

Use:
  import numpy as np, huss
  for at, x in huss.triplet(np.random.default_rng(seed), start=t0):   # 44.1 kHz
      ...place x at time `at`...
In a mix: keep any click or impact under a breath quiet (~0.2 of the breath)
and 20 ms AFTER its start, or the "h" is lost and it reads as "push". Do not
use `fast=True`: the sped-up triplet does not read as reliably.
"""
import warnings
warnings.filterwarnings('ignore', message='NOLA condition failed')
import json, os, numpy as np
from scipy.signal import stft, istft, butter, sosfilt

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))

ARCS = {   # ms after the breath starts : Hz (measured, both copies in the clip agree)
    'A': [(0, 300), (22, 312), (27, 324), (32, 350), (40, 395), (50, 442), (62, 454), (67, 454), (72, 442), (82, 421), (88, 412), (95, 360), (100, 302), (105, 281), (112, 223), (125, 222), (200, 218)],
    'B': [(0, 375), (7, 391), (10, 403), (15, 415), (22, 448), (30, 461), (37, 456), (45, 446), (50, 422), (55, 400), (60, 345), (65, 286), (75, 280), (200, 270)],
    'C': [(0, 340), (10, 365), (18, 425), (22, 445), (30, 463), (37, 478), (42, 478), (50, 466), (58, 410), (65, 345), (70, 309), (75, 299), (85, 292), (200, 285)],
}
BANDS = np.array([1000, 2000, 3500, 5000, 7000, 9500, 12500, 15500.])

# every setting, with the range the fit may move it in
SPACE = dict(
    dur=(.13, .23), f0_scale=(.94, 1.06),
    # voice level (dB) at four moments; rises from silence at v_t0, gone at v_t4
    v_t0=(0, .04), v_t1=(.005, .07), v_t2=(.02, .1), v_t3=(.04, .13), v_t4=(.06, .2),
    v_l1=(-30, 0), v_l3=(-40, 0), v_l4=(-50, -10),
    # the source: tilt (dB per octave of harmonic number) and extra first harmonic, at v_t1 / v_t2 / v_t3 / v_t4
    s_t1=(-24, 0), s_t2=(-24, 0), s_t3=(-24, 0), s_t4=(-40, 0), h1_1=(-10, 20), h1_2=(-10, 20), h1_3=(-10, 20), h1_4=(-10, 30),
    # the vowel; F1/F2 glide from a to b between g_t0 and g_t1
    F1a=(500, 1100), F1b=(450, 1100), F2a=(1400, 2100), F2b=(1800, 2900), F3=(2800, 4200), F4=(4200, 5600),
    B1=(80, 600), B2=(80, 500), B3=(150, 900), B4=(200, 1200), g_t0=(.02, .1), g_t1=(.03, .14),
    # the "h": vowel-shaped noise
    a_l0=(-40, 0), a_t1=(.003, .06), a_l1=(-40, 0), a_l2=(-50, -5), a_tilt=(-8, 8),
    # the hiss: 8-band shape (dB) at four moments, a fade in before f_t0 and out over the last f_fall
    f_rise=(.001, .04), f_t0=(0, .08), f_t1=(.02, .15), f_t2=(.05, .22), f_t3=(.07, .23), f_fall=(.003, .05),
    **{f'f{m}_{b}': (-65, 5) for m in range(4) for b in range(8)},
)
NAMES = list(SPACE)

def _ss(x, a, b):
    u = np.clip((x - a) / max(1e-6, b - a), 0, 1); return u * u * (3 - 2 * u)

def _pw(t, ts, vs):
    """piecewise-linear through (ts, vs), held flat outside"""
    o = np.argsort(ts); return np.interp(t, np.asarray(ts, float)[o], np.asarray(vs, float)[o])

def vowel_db(f, F, B):
    """sum of resonances (dB) at frequencies f; F, B are lists of arrays/scalars broadcastable with f"""
    f = np.maximum(f, 1.0); out = 0
    for Fk, Bk in zip(F, B):
        out = out + 20 * np.log10(Fk * Fk / np.sqrt((Fk * Fk - f * f) ** 2 + (Bk * f) ** 2))
    return out

def formants_at(t, P):
    g = _ss(t, P['g_t0'], max(P['g_t1'], P['g_t0'] + .004))
    F1 = P['F1a'] + (P['F1b'] - P['F1a']) * g; F2 = P['F2a'] + (P['F2b'] - P['F2a']) * g
    return [F1, F2, P['F3'] + 0 * t, P['F4'] + 0 * t], [P['B1'], P['B2'], P['B3'], P['B4']]

def load(path=None):
    path = path or os.path.join(HERE, 'huss_params.json')
    return json.load(open(path)) if os.path.exists(path) else {}

TIMES = [k for k in NAMES if k.startswith(('v_t', 'g_t', 'a_t', 'f_t')) or k in ('dur', 'f_rise', 'f_fall')]

def breath(kind, rng, P, sr=SR, jitter=0.0, speed=1.0):
    """One breath of type 'A', 'B' or 'C' with settings P (a full dict over NAMES).
    jitter: a new performance (pitch, timing, level nudged); speed < 1: said quicker."""
    P = dict(P)
    if jitter:   # a new performance: nudge pitch, timing and level a little
        for k in TIMES:
            lo, hi = SPACE[k]; P[k] = float(np.clip(P[k] * rng.normal(1, .04 * jitter), lo, hi))
        P['f0_scale'] = float(P['f0_scale'] * rng.normal(1, .015 * jitter))
    arcs = ARCS[kind]
    if speed != 1.0:
        for k in TIMES: P[k] = P[k] * speed
        arcs = [(a * speed, f) for a, f in arcs]
    n = int(P['dur'] * sr); t = np.arange(n) / sr
    vt = [P['v_t0'], max(P['v_t1'], P['v_t0'] + .002), 0, 0, 0]
    vt[2] = max(P['v_t2'], vt[1] + .002); vt[3] = max(P['v_t3'], vt[2] + .002); vt[4] = max(P['v_t4'], vt[3] + .002)
    # 1. the voice
    at, af = np.array(arcs, float).T; f0 = np.interp(t * 1000, at, af) * P['f0_scale']
    wob = sosfilt(butter(2, 25, fs=sr, output='sos'), rng.standard_normal(n)); f0 = f0 * (1 + .006 * wob / (np.std(wob) + 1e-9))
    ph = 2 * np.pi * np.cumsum(f0) / sr
    tc = np.arange(0, P['dur'] + .0025, .0025)                                  # settings change on a 2.5 ms grid
    f0c = np.interp(tc * 1000, at, af) * P['f0_scale']
    lv = _pw(tc, vt, [-60, P['v_l1'], 0, P['v_l3'], P['v_l4']]); lv = np.where(tc > vt[4], -60 - (tc - vt[4]) * 2000, lv); lv = np.where(tc < vt[0], -60, lv)
    tilt = _pw(tc, vt[1:], [P['s_t1'], P['s_t2'], P['s_t3'], P['s_t4']]); h1 = _pw(tc, vt[1:], [P['h1_1'], P['h1_2'], P['h1_3'], P['h1_4']])
    F, B = formants_at(tc, P)
    v = np.zeros(n); shim = sosfilt(butter(1, 40, fs=sr, output='sos'), rng.standard_normal(n)); shim = 1 + .08 * shim / (np.std(shim) + 1e-9)
    for h in range(1, 36):
        fh = h * f0c
        if fh.min() > 9000: break
        adb = vowel_db(fh, F, B) + tilt * np.log2(h) + h1 * (h == 1) + lv
        adb = np.where(fh < 9000, adb, -120)
        a = np.interp(t, tc, 10 ** (adb / 20))
        v += a * np.sin(h * ph + rng.uniform(0, 2 * np.pi))
    v *= shim
    # 2 and 3. the "h" and the hiss: one noise, shaped in time and frequency
    NP, HOP = 512, 64
    f, tt, Z = stft(rng.standard_normal(n + NP), sr, nperseg=NP, noverlap=NP - HOP, boundary=None, padded=False)
    T = np.clip(tt - NP / 2 / sr, 0, P['dur']); fv = np.maximum(f, 20)[:, None]
    Fs, Bs = formants_at(T, P); Fs = [x[None, :] for x in Fs]
    la = _pw(T, [0, max(P['a_t1'], .002), vt[3], vt[4]], [P['a_l0'], P['a_l1'], P['a_l2'], -70]); la = np.where(T > vt[4], -70, la)
    la = la + 20 * np.log10(np.minimum(1, T / .0015) + 1e-4)
    Ga = vowel_db(fv, Fs, Bs) + P['a_tilt'] * np.log2(fv / 1000) + la[None, :] - 12
    ft = [P['f_t0']]
    for m in (1, 2, 3): ft.append(max(P[f'f_t{m}'], ft[-1] + .003))
    lf = np.log2(fv[:, 0] / 1000); lb = np.log2(BANDS / 1000)
    shapes = np.stack([np.interp(lf, lb, [P[f'f{m}_{b}'] for b in range(8)]) for m in range(4)])   # (moment, freq)
    w = np.clip(np.interp(T, ft, [0, 1, 2, 3]), 0, 3); i0 = np.minimum(w.astype(int), 2); fr = w - i0
    Gf = shapes[i0].T * (1 - fr) + shapes[i0 + 1].T * fr
    fin = _ss(T, P['f_t0'] - P['f_rise'], P['f_t0']) if P['f_t0'] > 0 else np.ones_like(T)
    fout = _ss(-T, -P['dur'], -P['dur'] + P['f_fall'])
    Gf = Gf + 20 * np.log10(fin * fout + 1e-4)[None, :]
    G = 10 ** (Ga / 20) + 10 ** (Gf / 20)
    G[f > 16000, :] = 0
    _, y = istft(Z * G, sr, nperseg=NP, noverlap=NP - HOP, boundary=False)
    y = np.pad(y, (0, max(0, n + NP // 2 - len(y))))[NP // 2:NP // 2 + n]
    out = v + y * 2.2
    out = sosfilt(butter(8, 15800, fs=sr, output='sos'), out)
    out *= np.minimum(1, (P['dur'] - t) / .003) * np.minimum(1, t / .001)
    return out

# the reference's triplet: where each breath starts and how loud it is (level over its first 120 ms, dB re the first)
TRIP = [('A', 0.0, 0.0), ('B', .2375, -1.25), ('C', .421, -1.05)]

def norm(x, sr=SR):
    """scaled so its first 120 ms has an rms of 1"""
    return x / (np.sqrt(np.mean(x[:int(.12 * sr)] ** 2)) + 1e-12)

def triplet(rng, params=None, starts=None, level=1.0, fast=False, jitter=1.0, start=0.0):
    """[(time, samples)] for one triplet, each breath a new performance.
    start: when the first begins (the others follow at the reference's spacing);
    or starts: all three onsets (s). fast: said 15% quicker (avoid: see top)."""
    params = params or load(); sp = .85 if fast else 1.0; out = []
    starts = starts or [start + at * sp for _, at, _ in TRIP]
    for (kind, _, db), st in zip(TRIP, starts):
        x = breath(kind, rng, params[kind], jitter=jitter, speed=sp)
        x = norm(x) * level * 10 ** ((db + rng.normal(0, .5)) / 20)
        out.append((st, x))
    return out
