#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_sounds.py ― 두더지 잡기 사운드 생성기  [SOUND 추가]

numpy 만 있으면 동작합니다.   사용법:   python make_sounds.py [bgm] [sfx] [voice]
(인자 없이 실행하면 전부 생성)   결과물은 assets/sounds/*.wav  (44.1kHz / 16bit / 모노)

  bgm_intro_1~5.wav   인트로 장면 1~5 BGM (장면 길이에 맞춰 작곡)
  bgm_intro_final.wav 인트로 마지막 화면 (GAME START 버튼 대기, 반복)
  bgm_game_1~5.wav    게임 BGM LEVEL 1~5  (BPM 108 → 124 → 140 → 158 → 178, 8마디 반복)
  sfx_*.wav           게임 시작 / 레벨업 / 카운트다운 / 교수님 등장
  voice_*.wav         음성 대사 4종 (※ 포먼트 합성 '임시 목소리' — make_voice_tts.py 로 진짜 TTS 로 교체 가능)

같은 이름의 파일을 직접 만들어서 넣어두면 게임은 그 파일을 우선 사용합니다.
"""
import math
import os
import sys
import wave

import numpy as np

SR = 44100
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds")
RNG = np.random.default_rng(20261130)


# ══════════════════════════════════════════════════════════════
#  기본 도구
# ══════════════════════════════════════════════════════════════
def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(name):
    n = _BASE[name[0]]
    i = 1
    while i < len(name) and name[i] in "#b":
        n += 1 if name[i] == "#" else -1
        i += 1
    return 12 * (int(name[i:]) + 1) + n


def wave_of(kind, ph, duty=0.5):
    p = ph % 1.0
    if kind == "sq":
        return np.where(p < duty, 1.0, -1.0)
    if kind == "tri":
        return 4 * np.abs(p - 0.5) - 1
    if kind == "saw":
        return 2 * p - 1
    return np.sin(2 * np.pi * ph)


def adsr(n, a=0.004, d=0.12, s=0.5, r=0.02):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4)) * (s + (1 - s) * np.exp(-t / max(d, 1e-4)))
    rn = int(r * SR)
    if 0 < rn < n:
        e[-rn:] *= np.linspace(1, 0, rn)
    return e


def tone(freq, dur, kind="sq", duty=0.5, a=0.004, d=0.12, s=0.5, r=0.02, vib=0.0, vibf=6.0, slide=0.0):
    n = max(8, int(dur * SR))
    t = np.arange(n) / SR
    f = np.full(n, float(freq))
    if slide:
        f = f * 2 ** (np.linspace(0, slide / 12.0, n))
    if vib:
        f = f * (1 + vib * np.sin(2 * np.pi * vibf * t))
    return wave_of(kind, np.cumsum(f) / SR, duty) * adsr(n, a, d, s, r)


def tremolo(x, rate=12.0, depth=0.5):
    t = np.arange(len(x)) / SR
    return x * (1 - depth + depth * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * rate * t))))


def noise(n):
    return RNG.uniform(-1, 1, n)


def sweep(f0, f1, dur, kind="sin", vol_curve="up"):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / dur)
    x = wave_of(kind, np.cumsum(f) / SR, 0.5)
    env = np.linspace(0, 1, n) ** 1.5 if vol_curve == "up" else np.linspace(1, 0, n)
    return x * env


def bell(freq, dur=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 7) + 0.35 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 11)
         + 0.15 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t * 16))
    k = int(0.002 * SR)
    s[:k] *= np.linspace(0, 1, k)
    return s


def marimba(freq, dur=0.3):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * np.pi * freq * t) * np.exp(-t * 14) + 0.5 * np.sin(2 * np.pi * freq * 4 * t) * np.exp(-t * 32)
    k = int(0.002 * SR)
    s[:k] *= np.linspace(0, 1, k)
    return s


def boing(base=330.0, dur=0.17, up=9.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = base * 2 ** ((up * np.sin(np.pi * t / dur) ** 0.7) / 12.0) * (1 + 0.03 * np.sin(2 * np.pi * 26 * t) * (1 - t / dur))
    x = wave_of("sq", np.cumsum(f) / SR, 0.5) * 0.6 + wave_of("tri", np.cumsum(f * 2) / SR) * 0.4
    return x * np.minimum(1, t / 0.004) * np.exp(-t * 7) * np.minimum(1, (dur - t) / 0.02)


# ── 드럼
def _kick(dur=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 42 + 130 * np.exp(-t * 30)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 15)
    x += noise(n) * np.exp(-t * 400) * 0.3
    return x


def _snare(dur=0.15):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return noise(n) * np.exp(-t * 26) * 0.75 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 32) * 0.5


def _hat(dur=0.035, decay=90):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.diff(noise(n + 1)) * 0.6 * np.exp(-t * decay)


def _tom(f=140, dur=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    ff = f * (1 + 0.6 * np.exp(-t * 22))
    return np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-t * 13)


def _crash(dur=0.9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return np.diff(noise(n + 1)) * 0.5 * np.exp(-t * 4.0)


DRUM = {"kick": _kick(), "snare": _snare(), "hat": _hat(), "ohat": _hat(0.12, 22), "tom": _tom(),
        "tom2": _tom(105), "crash": _crash()}
DRUM_VOL = {"kick": 0.95, "snare": 0.5, "hat": 0.2, "ohat": 0.22, "tom": 0.5, "tom2": 0.5, "crash": 0.35}


class Track:
    def __init__(self, seconds, loop=False):
        self.n = int(round(seconds * SR))
        self.buf = np.zeros(self.n)
        self.loop = loop

    def add(self, sig, t, vol=1.0):
        pos = int(round(t * SR))
        L = len(sig)
        if self.loop:
            pos %= self.n
            i = 0
            while i < L:
                seg = min(L - i, self.n - pos)
                self.buf[pos:pos + seg] += sig[i:i + seg] * vol
                i += seg
                pos = (pos + seg) % self.n
        else:
            if pos >= self.n or pos < 0:
                return
            e = min(self.n, pos + L)
            self.buf[pos:e] += sig[:e - pos] * vol

    def drum(self, name, t, vol=1.0):
        self.add(DRUM[name], t, DRUM_VOL[name] * vol)


def parse(notation):
    out = []
    for tok in notation.split():
        name, beats = tok.split(":")
        out.append((None if name == "r" else midi(name), float(beats)))
    return out


def seq(tr, start, bpm, notation, inst, vol=1.0, gate=0.9, transpose=0):
    t, spb = start, 60.0 / bpm
    for m, b in parse(notation):
        if m is not None:
            inst(tr, t, mtof(m + transpose), b * spb * gate, vol)
        t += b * spb
    return t


def pulse(duty=0.25, **kw):
    def f(tr, t, fr, d, v):
        tr.add(tone(fr, d, "sq", duty, **kw), t, v)
    return f


def tri(**kw):
    def f(tr, t, fr, d, v):
        tr.add(tone(fr, d, "tri", **kw), t, v)
    return f


def bell_i():
    def f(tr, t, fr, d, v):
        tr.add(bell(fr, max(d, 0.35)), t, v)
    return f


def marimba_i():
    def f(tr, t, fr, d, v):
        tr.add(marimba(fr, max(d, 0.25)), t, v)
    return f


def finish(tr, peak=0.88, fade_in=0.004, fade_out=0.01):
    x = tr.buf.copy()
    ref = np.percentile(np.abs(x), 99.0) + 1e-9
    x = np.tanh(x / ref * 1.1)
    x = x / (np.max(np.abs(x)) + 1e-9) * peak
    if not tr.loop:
        fi, fo = int(fade_in * SR), int(fade_out * SR)
        x[:fi] *= np.linspace(0, 1, fi)
        x[-fo:] *= np.linspace(1, 0, fo)
    return x


def save(name, x):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name + ".wav")
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
    print("  %-22s %6.2fs  %5.0f KB" % (name + ".wav", len(x) / SR, os.path.getsize(path) / 1024))


# ══════════════════════════════════════════════════════════════
#  게임 BGM  (8마디 = 32박 반복, 레벨마다 BPM 과 편성이 달라짐)
# ══════════════════════════════════════════════════════════════
def _bars(lines):
    for i, ln in enumerate(lines):
        tot = sum(b for _m, b in parse(ln))
        assert abs(tot - 4.0) < 1e-6, "마디 %d 박자 오류(%s)" % (i + 1, tot)
    return lines


_HOOK_C = _bars([
    "E5:.5 G5:.5 C6:.5 G5:.5 E5:.5 G5:.5 C6:1",
    "E5:.5 A5:.5 C6:.5 A5:.5 E5:.5 A5:.5 C6:1",
    "F5:.5 A5:.5 C6:.5 A5:.5 F5:.5 A5:.5 C6:.5 A5:.5",
    "G5:.5 B5:.5 D6:.5 B5:.5 G5:1 r:1",
    "C6:.5 B5:.5 C6:.5 E6:.5 G6:1 E6:1",
    "A5:.5 C6:.5 E6:.5 C6:.5 A5:1 r:1",
    "A5:.5 C6:.5 F6:.5 E6:.5 D6:.5 C6:.5 A5:1",
    "D6:.5 B5:.5 G5:.5 B5:.5 D6:1 G6:1",
])
_HOOK_C2 = _HOOK_C[:6] + _bars(["D6:.5 A5:.5 F5:.5 A5:.5 D6:.5 F6:.5 A5:1"]) + _HOOK_C[7:]
_HOOK_AM = _bars([
    "A5:.5 C6:.5 E6:.5 C6:.5 A5:.5 C6:.5 E6:1",
    "F5:.5 A5:.5 C6:.5 A5:.5 F6:1 E6:.5 D6:.5",
    "E5:.5 G5:.5 C6:.5 G5:.5 E6:1 D6:.5 C6:.5",
    "G#5:.5 B5:.5 E6:.5 B5:.5 G#5:1 r:1",
    "C6:.25 B5:.25 A5:.25 B5:.25 C6:.5 E6:.5 A6:1 r:1",
    "A5:.25 G5:.25 F5:.25 G5:.25 A5:.5 C6:.5 F6:1 r:1",
    "D6:.5 A5:.5 F5:.5 A5:.5 D6:.5 F6:.5 A6:1",
    "E6:.5 D6:.5 C6:.5 B5:.5 G#5:1 B5:.5 E6:.5",
])
_HOOK_DM = _bars([
    "D6:.5 D6:.5 A5:.5 D6:.5 F6:.5 E6:.5 D6:1",
    "Bb5:.5 Bb5:.5 F5:.5 Bb5:.5 D6:.5 C6:.5 Bb5:1",
    "C6:.5 C6:.5 A5:.5 C6:.5 F6:.5 E6:.5 C6:1",
    "E6:.5 D6:.5 C6:.5 D6:.5 E6:1 G6:.5 E6:.5",
    "D6:.5 F6:.5 A6:.5 F6:.5 D6:.5 F6:.5 A6:1",
    "Bb5:.5 D6:.5 F6:.5 D6:.5 Bb5:.5 D6:.5 F6:1",
    "A5:.5 C#6:.5 E6:.5 C#6:.5 A5:.5 C#6:.5 E6:1",
    "A5:.5 C#6:.5 E6:.5 G6:.5 A6:2",
])
_HOOK_EM = _bars([
    "E6:.5 E6:.5 G6:.5 E6:.5 B6:1 G6:1",
    "E6:.5 E6:.5 G6:.5 E6:.5 C7:1 G6:1",
    "F#6:.5 F#6:.5 A6:.5 F#6:.5 D7:1 A6:1",
    "D#6:.5 F#6:.5 B6:.5 F#6:.5 B6:1 r:1",
    "E6:.5 E6:.5 G6:.5 E6:.5 B6:1 G6:1",
    "E6:.5 E6:.5 G6:.5 E6:.5 C7:1 G6:1",
    "A6:.5 A6:.5 C7:.5 A6:.5 E7:1 C7:1",
    "D#7:.5 B6:.5 F#6:.5 B6:.5 F#6:2",
])

N_ = None
GAME = [
    # ── LEVEL 1 : 여유롭고 경쾌한 기본 템포 (드럼 없음)
    dict(bpm=108, mel=_HOOK_C, lead_vol=0.55, blen=2.8, lead_duty=0.25,
         chords=[(48, "maj"), (45, "min"), (41, "maj"), (43, "maj")] * 2,
         bass=[0, N_, N_, N_, 12, N_, N_, N_, 7, N_, N_, N_, 12, N_, N_, N_],
         stab=[6, 14], stab_vol=0.16, arp=None, drums=0),
    # ── LEVEL 2 : 드럼·타악기 추가, 속도감 증가
    dict(bpm=124, mel=_HOOK_C2, lead_vol=0.55, blen=1.7, lead_duty=0.25,
         chords=[(48, "maj"), (45, "min"), (41, "maj"), (43, "maj"), (48, "maj"), (45, "min"), (50, "min"), (43, "maj")],
         bass=[0, N_, 12, N_, 0, N_, 12, N_, 7, N_, 12, N_, 0, N_, 12, N_],
         stab=[2, 6, 10, 14], stab_vol=0.15, arp=dict(step=2, pat=[0, 1, 2, 1], vol=0.1), drums=1),
    # ── LEVEL 3 : BPM↑, 단조로 바뀌며 긴장감 있는 멜로디(대선율) 추가
    dict(bpm=140, mel=_HOOK_AM, lead_vol=0.52, blen=0.95, lead_duty=0.25,
         chords=[(45, "min"), (41, "maj"), (48, "maj"), (52, "dom"), (45, "min"), (41, "maj"), (50, "min"), (52, "dom")],
         bass=[0, 12, 0, 12, 0, 12, 0, 12, 0, 12, 0, 12, 7, 12, 7, 12],
         stab=[6, 14], stab_vol=0.14, arp=dict(step=1, pat=[0, 1, 2, 1], vol=0.085), drums=2, counter=True),
    # ── LEVEL 4 : 빠른 비트, 긴박한 추격전
    dict(bpm=158, mel=_HOOK_DM, lead_vol=0.5, blen=0.9, lead_duty=0.25,
         chords=[(50, "min"), (46, "maj"), (41, "maj"), (48, "maj"), (50, "min"), (46, "maj"), (45, "dom"), (45, "dom")],
         bass=[0, 0, 12, 0, 0, 12, 0, 12, 0, 0, 12, 0, 7, 12, 7, 12],
         stab=[2, 6, 10, 14], stab_vol=0.13, arp=dict(step=1, pat=[0, 1, 2, 1], vol=0.09), drums=3, siren=[3, 7]),
    # ── LEVEL 5 : 최고 속도, 정신없는 아케이드
    dict(bpm=178, mel=_HOOK_EM, lead_vol=0.46, blen=0.9, lead_duty=0.25,
         chords=[(52, "min"), (48, "maj"), (50, "maj"), (47, "dom"), (52, "min"), (48, "maj"), (45, "min"), (47, "dom")],
         bass=[0, 0, 12, 0, 0, 12, 0, 12, 0, 0, 12, 0, 7, 12, 7, 12],
         stab=[2, 6, 10, 14], stab_vol=0.12, arp=dict(step=1, pat=[0, 1, 2, 3, 2, 1, 0, 1], vol=0.12), drums=4,
         siren=[1, 3, 5, 7]),
]
TRIAD = {"maj": [0, 4, 7], "min": [0, 3, 7], "dom": [0, 4, 7, 10]}


def drum_events(kind, bar):
    """(이름, 16분음표 위치, 세기) 목록"""
    ev = []
    H = list(range(0, 16, 2))
    if kind == 1:
        ev += [("kick", 0, 1), ("kick", 8, 1), ("snare", 4, 1), ("snare", 12, 1)] + [("hat", s, 1) for s in H]
        if bar == 3:
            ev += [("tom", 12, 1), ("tom2", 13, 1), ("snare", 14, .8), ("snare", 15, .9)]
        if bar == 7:
            ev += [("snare", s, .5 + .1 * (s - 12)) for s in (12, 13, 14, 15)]
    elif kind == 2:
        ev += [("kick", s, 1) for s in (0, 6, 8, 14)] + [("snare", 4, 1), ("snare", 12, 1)] + [("hat", s, 1 if s % 4 == 0 else .6) for s in range(16)]
        if bar in (3, 7):
            ev += [("snare", s, .45 + .09 * (s - 8)) for s in range(8, 16)]
        if bar == 0:
            ev += [("crash", 0, 1)]
    elif kind == 3:
        ev += [("kick", s, 1) for s in (0, 4, 8, 12, 10)] + [("snare", 4, 1), ("snare", 12, 1), ("snare", 15, .35)]
        ev += [("hat", s, 1 if s % 4 == 0 else .55) for s in range(16) if s % 4 != 2] + [("ohat", s, 1) for s in (2, 6, 10, 14)]
        if bar in (3, 7):
            ev += [("snare", s, .4 + .08 * (s - 8)) for s in range(8, 16)] + [("tom", 8, 1), ("tom2", 10, 1)]
        if bar in (0, 4):
            ev += [("crash", 0, 1)]
    elif kind == 4:
        ev += [("kick", s, 1) for s in (0, 4, 8, 12, 14)] + [("snare", 4, 1), ("snare", 12, 1), ("snare", 10, .6)]
        ev += [("hat", s, 1 if s % 2 == 0 else .55) for s in range(16)]
        if bar % 2 == 1:
            ev += [("snare", s, .4 + .08 * (s - 8)) for s in range(8, 16)]
        if bar in (0, 4):
            ev += [("crash", 0, 1)]
    return ev


def build_game(lv):
    c = GAME[lv]
    bpm = c["bpm"]
    spb = 60.0 / bpm
    step = spb / 4
    tr = Track(32 * spb, loop=True)
    lead = pulse(c["lead_duty"], a=0.003, d=0.16, s=0.55, r=0.03, vib=0.004)
    for bar in range(8):
        t0 = bar * 4 * spb
        root, q = c["chords"][bar]
        seq(tr, t0, bpm, c["mel"][bar], lead, vol=c["lead_vol"], gate=0.88)
        # 베이스 (삼각파)
        for s, off in enumerate(c["bass"]):
            if off is not None:
                tr.add(tone(mtof(root + off), step * c["blen"], "tri", a=0.003, d=0.2, s=0.8, r=0.01), t0 + s * step, 0.8)
        # 화음 스탭(오프비트)
        tones = TRIAD[q]
        for s in c["stab"]:
            for k in tones:
                tr.add(tone(mtof(root + 12 + k), step * 1.3, "sq", 0.125, a=0.002, d=0.05, s=0.0, r=0.01), t0 + s * step, c["stab_vol"])
        # 아르페지오
        if c["arp"]:
            a = c["arp"]
            ext = tones + [tones[0] + 12]
            for i in range(16 // a["step"]):
                k = ext[a["pat"][i % len(a["pat"])] % len(ext)]
                tr.add(tone(mtof(root + 24 + k), step * a["step"] * 0.8, "sq", 0.125, a=0.002, d=0.06, s=0.2, r=0.01),
                       t0 + i * a["step"] * step, a["vol"])
        # 긴장감 있는 대선율(LEVEL 3): 트레몰로 장음
        if c.get("counter"):
            for k in (tones[1], tones[2] + 12):
                x = tone(mtof(root + 24 + k), 4 * spb * 0.98, "sq", 0.5, a=0.06, d=50, s=1.0, r=0.1)
                tr.add(tremolo(x, 13.0, 0.55), t0, 0.07)
        # 사이렌 스윕(LEVEL 4~5): 마디 끝 한 박자 동안 상승
        if bar in c.get("siren", []):
            tr.add(tone(mtof(root + 36), spb, "sq", 0.5, a=0.01, d=50, s=1.0, r=0.05, slide=12), t0 + 3 * spb, 0.07)
        # 드럼
        if c["drums"]:
            for name, s, v in drum_events(c["drums"], bar):
                tr.drum(name, t0 + s * step, v)
    return finish(tr, 0.86)


# ══════════════════════════════════════════════════════════════
#  인트로 BGM  (각 장면의 길이/이벤트 시각에 맞춰 작곡, 끝에 0.6초 꼬리)
# ══════════════════════════════════════════════════════════════
def _riser(tr, t0, dur, vol):
    n = int(dur * SR)
    tr.add(np.diff(noise(n + 1)) * np.linspace(0, 1, n) ** 2, t0, vol)


def build_intro1():
    """장면 1 (7.6s) 이상한 소문 ― 미스터리 + 호기심 (느린 템포, 통통 튀는 피치카토)"""
    tr = Track(8.2)
    for f, v in ((mtof(45), .24), (mtof(52), .13)):
        tr.add(tone(f, 8.0, "tri", a=1.3, d=500, s=1.0, r=.6, vib=.003, vibf=.4), 0, v)
    pl = pulse(0.125, a=.002, d=.09, s=0, r=.02)
    seq(tr, 1.4, 88, "A3:.5 C4:.5 E4:.5 r:.5 Eb4:.5 E4:.5 r:1", pl, .5, transpose=12)     # 수상한 반음 접근
    seq(tr, 4.15, 88, "B4:.5 D5:.5 F#5:.5 A5:.5 G#5:1 r:.5", pl, .45)                  # 풀리지 않는 물음표
    for k in range(4):                                                                   # 코믹한 바순 '와카와카'
        seq(tr, 4.8 + k * 1.364, 88, "A2:.25 r:.25 E3:.25 r:.25 A2:.25 r:.25 Eb3:.5", pulse(0.3, a=.003, d=.08, s=.3, r=.02), .3)
    for t in (2.2, 3.6, 3.75, 4.8):                                                      # 말풍선 핑
        tr.add(bell(mtof(88 + (0 if t < 3.7 else 4)), .4), t, .22)
    t = 4.8
    while t < 6.5:                                                                       # 수군수군
        if RNG.random() < .7:
            tr.add(np.diff(noise(1100)) * np.exp(-np.arange(1099) / SR * 130), t, .10)
        t += 60 / 88 / 4
    tr.add(sweep(300, 1200, 1.5), 6.6, .16)
    return finish(tr, .85, fade_in=.8)


def build_intro2():
    """장면 2 (9.2s) 소문이 퍼짐 ― 신비 + 약간 코믹 (100 BPM, 첼레스타/마림바 캐논)"""
    tr = Track(9.8)
    bpm, spb = 100, .6
    for k in range(4):
        t0 = k * 4 * spb
        a_root, c_root = (45, 52), (48, 55)
        lo, hi = (a_root if t0 < 3.6 else c_root)
        seq(tr, t0, bpm, "x:.5 r:.5 y:.5 r:.5 x:.5 r:.5 y:.5 r:.5".replace("x", "A2" if lo == 45 else "C3").replace("y", "E3" if lo == 45 else "G3"),
            tri(a=.003, d=.12, s=.2, r=.02), .55, gate=.7)
    t = 0.0
    while t < 9.0:                                                                         # 우드 클락
        tr.add(np.sin(2 * np.pi * 1500 * np.arange(1100) / SR) * np.exp(-np.arange(1100) / SR * 110), t, .10 if t < 3.6 else .16)
        t += spb / 2
    seq(tr, 0.3, bpm, "E5:.5 G5:.5 A5:1 G5:.5 E5:.5 r:1", bell_i(), .45)                   # 호기심 모티프
    tr.drum("kick", 2.7, 1.2)                                                              # '얍!' 붙잡는 순간
    tr.add(np.diff(noise(8000)) * np.exp(-np.arange(7999) / SR * 14), 2.7, .6)
    tr.add(tone(300, .3, "sq", .5, a=.005, d=.2, s=.1, r=.05, slide=-12), 2.7, .3)
    for i, m in enumerate((72, 74, 76, 79, 81, 84, 86, 88, 91, 93, 96)):                    # 소원 성취 반짝임
        tr.add(bell(mtof(m), .5), 3.6 + i * .07, .32)
    for m in (72, 76, 79, 86):
        tr.add(tone(mtof(m), 2.4, "tri", a=.12, d=50, s=1.0, r=.5, vib=.004, vibf=5), 3.7, .11)
    t = 4.4
    while t < 6.0:
        tr.add(bell(mtof(int(RNG.choice([96, 98, 100, 103]))), .3), t, .1)
        t += RNG.uniform(.12, .3)
    m_ = "C5:.5 E5:.5 G5:.5 E5:.5 D5:.5 F5:.5 A5:1"                                        # 소문이 퍼지는 캐논
    seq(tr, 4.2, bpm, m_, marimba_i(), .5)
    seq(tr, 4.8, bpm, m_, pulse(0.125, a=.002, d=.08, s=0, r=.02), .3, transpose=12)
    seq(tr, 5.4, bpm, m_, bell_i(), .35, transpose=19)
    t = 6.0
    while t < 9.0:                                                                         # 점점 빨라지는 스네어 롤
        p = (t - 6.0) / 3.0
        tr.add(DRUM["snare"], t, .08 + .3 * p)
        t += .30 + (.07 - .30) * p
    tr.add(sweep(400, 1600, 3.0), 6.0, .13)
    return finish(tr, .85)


def build_intro3():
    """장면 3 (7.6s) 도망 ― 2.7초 '휙!' 에서 BPM 156 코믹 추격전으로 전환"""
    tr = Track(8.2)
    tr.add(tremolo(tone(mtof(40), 2.6, "sq", .5, a=.3, d=50, s=1, r=.1), 9, .6), 0, .12)
    for i in range(10):                                                                    # 똑딱똑딱
        f = 1100 if i % 2 == 0 else 800
        tr.add(np.sin(2 * np.pi * f * np.arange(1500) / SR) * np.exp(-np.arange(1500) / SR * 90), .2 + i * .22, .25)
    for m in (59, 65):                                                                     # 1.7s 눈치채는 불협화음
        tr.add(tone(mtof(m), .22, "sq", .5, a=.002, d=.1, s=.2, r=.03), 1.7, .22)
    _riser(tr, 2.0, .7, .3)
    tr.drum("kick", 2.3, 1.3)                                                              # 2.3s 쿵!
    bpm, spb = 156, 60.0 / 156
    t0 = 2.7
    melody = ["D5:.5 D5:.25 D5:.25 F5:.5 D5:.5 A5:1 G5:.5 F5:.5",
              "E5:.5 E5:.25 E5:.25 G5:.5 E5:.5 Bb5:1 A5:.5 G5:.5",
              "D6:.5 C6:.5 Bb5:.5 A5:.5 G5:.5 F5:.5 E5:.5 A5:.5",
              "D5:.5 F5:.5 A5:.5 D6:1 r:1.5"]
    _bars(melody[:3])
    lead = pulse(0.5, a=.003, d=.1, s=.45, r=.02)
    for i, ln in enumerate(melody):
        seq(tr, t0 + i * 4 * spb, bpm, ln, lead, .5, gate=.8)
    roots = [50, 45, 43, 45]
    for i, r in enumerate(roots):                                                          # 움파움파 베이스
        for b, off in enumerate((0, 7, 0, 7)):
            tr.add(tone(mtof(r + off), spb * .5, "tri", a=.003, d=.1, s=.4, r=.02), t0 + (i * 4 + b) * spb, .75)
    step = spb / 4
    for bar in range(4):
        for s in range(0, 16, 2):
            tr.drum("hat", t0 + (bar * 16 + s) * step, .9)
        for s in (0, 8):
            tr.drum("kick", t0 + (bar * 16 + s) * step, .9)
        for s in (4, 12):
            tr.drum("snare", t0 + (bar * 16 + s) * step, .9)
        if bar % 2 == 1:
            tr.drum("snare", t0 + (bar * 16 + 14) * step, .6)
            tr.drum("snare", t0 + (bar * 16 + 15) * step, .7)
    tr.add(tone(900, .4, "sin", a=.01, d=.3, s=.2, r=.05, slide=-14), 3.45, .28)             # 쏙! 슬라이드 휘슬
    for t, b in ((4.6, 330), (5.3, 392), (6.0, 440)):                                      # 빼꼼 보잉
        tr.add(boing(b), t, .42)
    t = 6.9
    while t < 7.6:
        tr.add(DRUM["snare"], t, .15 + .4 * (t - 6.9) / .7)
        t += .045
    tr.drum("crash", 7.5, .8)
    return finish(tr, .85)


def _tempo_bars(tr, bpms, root0, lift, kick_from, snare_mode, vol_ramp, stop_at=None, hi=False):
    t = 0.0
    nb = len(bpms)
    for i, bpm in enumerate(bpms):
        spb = 60.0 / bpm
        t0, step = t, spb / 4
        t += 4 * spb
        if stop_at is not None and t0 >= stop_at:
            break
        root = root0 + i * lift
        g = 0.75 + 0.25 * i / max(1, nb - 1)
        for k in range(8):
            tr.add(tone(mtof(root - 12 + (12 if k % 2 else 0)), spb * .42, "tri", a=.003, d=.1, s=.6, r=.01), t0 + k * spb / 2, .8 * g)
        notes = [0, 3, 7, 12]
        for s in range(16):
            n_ = notes[s % 4] + (12 if (hi and s % 8 >= 4) else 0)
            tr.add(tone(mtof(root + 12 + n_), step * .8, "sq", .125, a=.002, d=.06, s=.2, r=.01), t0 + s * step, (.10 + .05 * i / nb) * (1 if s % 4 else 1.3))
        if i >= kick_from:
            for b in range(4):
                tr.drum("kick", t0 + b * spb, .9)
        for s in range(0, 16, 2 if i < 2 else 1):
            tr.drum("hat", t0 + s * step, .7)
        if snare_mode(i) == 1:
            for b in (1, 3):
                tr.drum("snare", t0 + b * spb, .8)
        elif snare_mode(i) == 2:
            for s in range(0, 16, 2):
                tr.drum("snare", t0 + s * step, .55 + .3 * (s % 4 == 0))
        elif snare_mode(i) == 3:
            for s in range(16):
                tr.drum("snare", t0 + s * step, .4 + .5 * s / 16 + vol_ramp * i)
    return t


def build_intro4():
    """장면 4 (9.0s) 20초 카운트다운 ― 120→150 BPM 으로 빨라지며 반음씩 키가 올라가는 긴장감"""
    tr = Track(9.6)
    _tempo_bars(tr, [120, 126, 132, 138, 144, 150], 52, 1, 1, lambda i: 0 if i == 0 else (1 if i == 1 else (2 if i == 2 else 3)), .03)
    _riser(tr, 0.2, 8.0, .35)
    tr.drum("crash", 8.2, .8)
    return finish(tr, .85)


def build_intro5():
    """장면 5 (8.6s) 점점 더 빨라지는 교수님 ― 6.25s 정지(화면 멈춤) → 7.3s '교수님을 잡아라!' 쾅 → 팡파르"""
    tr = Track(9.2)
    _tempo_bars(tr, [150, 156, 162, 168, 174, 180], 52, 2, 0, lambda i: 2 if i < 3 else 3, .04, stop_at=6.25, hi=True)
    cut = int(6.25 * SR)
    fo = int(.02 * SR)
    tr.buf[cut - fo:cut] *= np.linspace(1, 0, fo)
    tr.buf[cut:] = 0
    tr.drum("kick", 6.25, 1.1)
    tr.drum("crash", 6.25, .5)
    tr.drum("tom2", 6.62, .8)
    tr.drum("tom2", 6.92, .8)
    tr.add(sweep(180, 700, .85), 6.4, .1)
    for m in (40, 52, 59, 64, 68, 71):                                                     # 7.3s 오케스트라 히트
        tr.add(tone(mtof(m), .9, "sq", .5, a=.002, d=.35, s=.15, r=.1), 7.3, .2)
        tr.add(tone(mtof(m), .9, "saw", a=.002, d=.4, s=.2, r=.1), 7.3, .1)
    tr.drum("kick", 7.3, 1.3)
    tr.drum("crash", 7.3, 1.0)
    tr.add(np.diff(noise(12000)) * np.exp(-np.arange(11999) / SR * 10), 7.3, .5)
    arp = "E5:.5 G#5:.5 B5:.5 E6:.5 B5:.5 G#5:.5 E5:.5 B5:.5"
    for k in range(2):
        seq(tr, 7.45 + k * 4 * 60 / 140 * .5, 140, arp, pulse(.25, a=.002, d=.12, s=.5, r=.02), .35, gate=.85)
    for m in (64, 68, 71):
        tr.add(tone(mtof(m), 1.7, "tri", a=.05, d=50, s=1, r=.4, vib=.004, vibf=5), 7.4, .16)
    return finish(tr, .85)


def build_intro_final():
    """마지막 화면 (GAME START 버튼 대기) ― 4마디 반복, 밝고 설레는 E장조 (140 BPM)"""
    bpm, spb = 140, 60 / 140
    tr = Track(16 * spb, loop=True)
    chords = [(52, "maj"), (49, "min"), (45, "maj"), (47, "maj")]
    mel = _bars(["G#5:.5 B5:.5 E6:.5 B5:.5 G#5:.5 B5:.5 E6:1",
                 "E5:.5 G#5:.5 C#6:.5 G#5:.5 E6:1 C#6:1",
                 "A5:.5 C#6:.5 E6:.5 C#6:.5 A5:.5 C#6:.5 E6:1",
                 "B5:.5 D#6:.5 F#6:.5 D#6:.5 B5:1 r:1"])
    lead = pulse(.25, a=.003, d=.16, s=.55, r=.03, vib=.004)
    step = spb / 4
    for bar in range(4):
        t0 = bar * 4 * spb
        root, q = chords[bar]
        seq(tr, t0, bpm, mel[bar], lead, .5, gate=.88)
        for s, off in enumerate([0, N_, 12, N_, 0, N_, 12, N_, 7, N_, 12, N_, 0, N_, 12, N_]):
            if off is not None:
                tr.add(tone(mtof(root + off), step * 1.7, "tri", a=.003, d=.2, s=.8, r=.01), t0 + s * step, .8)
        for i in range(8):
            k = (TRIAD[q] + [TRIAD[q][0] + 12])[[0, 1, 2, 1][i % 4]]
            tr.add(tone(mtof(root + 24 + k), step * 1.6, "sq", .125, a=.002, d=.06, s=.2, r=.01), t0 + i * 2 * step, .1)
        for s in (0, 8, 10):
            tr.drum("kick", t0 + s * step, 1)
        for s in (4, 12):
            tr.drum("snare", t0 + s * step, 1)
        for s in range(0, 16, 2):
            tr.drum("hat", t0 + s * step, 1)
    return finish(tr, .85)


# ══════════════════════════════════════════════════════════════
#  효과음
# ══════════════════════════════════════════════════════════════
def build_sfx():
    out = {}
    # 게임 시작: 짧고 신나는 레트로 시작음 (상승 아르페지오 → 트릴 → 화음 + 킥/스네어)
    tr = Track(1.3)
    for i, m in enumerate((72, 76, 79, 84)):
        tr.add(tone(mtof(m), .07, "sq", .5, a=.002, d=.05, s=.5, r=.01), i * .065, .45)
    for i in range(6):
        tr.add(tone(mtof(88 if i % 2 == 0 else 84), .05, "sq", .25, a=.002, d=.04, s=.5, r=.01), .28 + i * .05, .4)
    for m in (72, 76, 79, 84):
        tr.add(tone(mtof(m), .55, "sq", .5, a=.002, d=.25, s=.2, r=.15), .62, .22)
    tr.drum("kick", .62, 1.0)
    tr.drum("snare", .62, .8)
    tr.drum("crash", .64, .4)
    out["sfx_game_start"] = finish(tr, .9, fade_out=.05)
    # 레벨업: 경쾌한 상승형
    tr = Track(1.15)
    for i, m in enumerate((72, 74, 76, 79, 81, 84, 86, 88, 91)):
        tr.add(tone(mtof(m), .08, "sq", .5, a=.002, d=.06, s=.5, r=.01), i * .055, .4)
    for m in (84, 88, 91):
        tr.add(tone(mtof(m), .6, "tri", a=.004, d=.3, s=.35, r=.2, vib=.008, vibf=8), .52, .3)
    for i, m in enumerate((96, 100, 103, 108)):
        tr.add(bell(mtof(m), .3), .55 + i * .06, .2)
    out["sfx_level_up"] = finish(tr, .9, fade_out=.1)
    # 남은 시간 5초 카운트다운: 짧은 틱 / 마지막 1초는 높고 길게
    n = int(.13 * SR)
    t = np.arange(n) / SR
    tick = (wave_of("sq", 1000 * t, .5) * .5 + np.sin(2 * np.pi * 500 * t) * .5) * np.exp(-t * 30) * np.minimum(1, t / .002)
    out["sfx_countdown"] = tick / np.max(np.abs(tick)) * .9
    n = int(.4 * SR)
    t = np.arange(n) / SR
    last = (wave_of("sq", 1500 * t, .5) * .5 + np.sin(2 * np.pi * 750 * t) * .5) * np.exp(-t * 7) * np.minimum(1, t / .002)
    last *= (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 14 * t)))
    out["sfx_countdown_last"] = last / np.max(np.abs(last)) * .9
    # 교수님 등장: 가볍고 코믹한 보잉 (3가지 음높이)
    for i, b in enumerate((330, 392, 466)):
        x = boing(b)
        out["sfx_prof_appear_%d" % (i + 1)] = x / np.max(np.abs(x)) * .9
    return out


# ══════════════════════════════════════════════════════════════
#  음성 (포먼트 합성 ― 50대 남성 느낌의 '임시 목소리')
# ══════════════════════════════════════════════════════════════
VOW = dict(a=(780, 1250, 2500), o=(450, 850, 2500), u=(320, 800, 2300), eu=(350, 1300, 2300),
           eo=(600, 1000, 2400), i=(290, 2250, 3000), e=(480, 1900, 2600))
SHIFT = 0.93      # 포먼트를 살짝 낮춰 덩치 있는 아저씨 느낌


class VoiceSynth:
    def __init__(self):
        self.f0, self.av, self.an, self.vb, self.bw = [], [], [], [], []
        self.F = [[], [], []]
        self.last = np.array((500., 1500., 2500.))

    def seg(self, dur, F=None, f0=(120, 120), av=0.0, an=0.0, trans=.35, atk=.1, rel=.2, vib=0.0, bw=1.0):
        n = max(2, int(dur * SR))
        t = np.linspace(0, 1, n, endpoint=False)
        env = np.clip(np.minimum(np.minimum(1, t / max(atk, 1e-3)), (1 - t) / max(rel, 1e-3)), 0, 1)
        tgt = self.last if F is None else np.array(F, float) * SHIFT
        ramp = np.clip(t / max(trans, 1e-3), 0, 1)
        for k in range(3):
            self.F[k].append(self.last[k] + (tgt[k] - self.last[k]) * ramp)
        self.last = tgt
        self.f0.append(np.linspace(f0[0], f0[1], n))
        self.av.append(env * av)
        self.an.append(env * an)
        self.vb.append(np.full(n, vib))
        self.bw.append(np.full(n, bw))

    def render(self):
        cat = np.concatenate
        f0, av, an, vb, bw = cat(self.f0), cat(self.av), cat(self.an), cat(self.vb), cat(self.bw)
        F = [cat(self.F[k]) for k in range(3)]
        n = len(f0)
        t = np.arange(n) / SR
        jit = np.convolve(RNG.normal(0, 1, n), np.ones(900) / 900, "same") * 6
        f0 = f0 * (1 + 0.012 * jit) * (1 + vb * np.sin(2 * np.pi * 5.5 * t))
        p = (np.cumsum(f0) / SR) % 1.0
        g = np.where(p < .6, np.sin(np.pi * p / .6) ** 2, 0.0)
        src = np.diff(g, prepend=0.0)
        src /= np.max(np.abs(src)) + 1e-9
        shimmer = 1 + .08 * np.convolve(RNG.normal(0, 1, n), np.ones(400) / 400, "same") * 8
        x = src * av * shimmer + noise(n) * an * .8
        y = np.zeros(n)
        BW = (90., 120., 170.)
        z = [[0., 0.], [0., 0.], [0., 0.]]
        xl = x.tolist()
        out = [0.0] * n
        BLK = 32
        for i0 in range(0, n, BLK):
            co = []
            for k in range(3):
                r = math.exp(-math.pi * BW[k] * bw[i0] / SR)
                a1 = -2 * r * math.cos(2 * math.pi * min(F[k][i0], SR / 2.2) / SR)
                a2 = r * r
                co.append((1 + a1 + a2, a1, a2))
            for i in range(i0, min(n, i0 + BLK)):
                s = xl[i]
                for k in range(3):
                    b0, a1, a2 = co[k]
                    y1, y2 = z[k]
                    v = b0 * s - a1 * y1 - a2 * y2
                    z[k][0], z[k][1] = v, y1
                    s = v
                out[i] = s
        y = np.array(out)
        y -= np.convolve(y, np.ones(400) / 400, "same") * 0.0
        y = np.tanh(y / (np.max(np.abs(y)) + 1e-9) * 2.4)             # 살짝 걸걸하게
        y = np.convolve(y, np.ones(3) / 3, "same")
        y = y / np.max(np.abs(y)) * .92
        k = int(.006 * SR)
        y[:k] *= np.linspace(0, 1, k)
        y[-k:] *= np.linspace(1, 0, k)
        return y


def _V(S, vow, dur, f0, av=1.0, **kw):
    S.seg(dur, VOW[vow], f0, av=av, an=.05 * av, **kw)


def _N(S, kind, dur, f0=(115, 115)):
    S.seg(dur, {"n": (250, 1500, 2500), "m": (250, 1000, 2200)}[kind], f0, av=.5, atk=.25, rel=.25)


def _gap(S, dur):
    S.seg(dur, None, (100, 100), av=0, an=0)


def _burst(S, place, dur=.014, amp=1.1):
    F = {"k": (1800, 2800, 4000), "t": (3300, 4800, 6500), "p": (700, 1400, 2400)}[place]
    S.seg(dur, F, (100, 100), an=amp, trans=.05, atk=.05, rel=.7, bw=6)


def _fric(S, dur, amp=.7):
    S.seg(dur, (4500, 6000, 7500), (100, 100), an=amp, trans=.05, atk=.2, rel=.3, bw=6)


def _aff(S, dur=.07):          # ㅈ/ㅊ : 터짐 + 마찰
    _gap(S, .02)
    _burst(S, "t", .012, 1.1)
    _fric(S, dur, .6)


def build_voices():
    out = {}
    # 으악!! ― 갑자기 놀라 당황
    S = VoiceSynth()
    _V(S, "eu", .12, (112, 150), .7)
    _V(S, "a", .15, (205, 250), 1.0, atk=.05, rel=.1)
    _V(S, "a", .30, (250, 175), 1.0, rel=.25)
    _gap(S, .03)
    _burst(S, "k", .03, .9)
    S.seg(.05, VOW["a"], (150, 140), an=.25, rel=.5, bw=3)
    _gap(S, .03)
    _V(S, "a", .15, (215, 185), .9, atk=.05)
    _gap(S, .02)
    _burst(S, "k", .02, .8)
    out["voice_catch"] = S.render()
    # 놓쳤네~ ― 능청스럽고 아쉬운
    S = VoiceSynth()
    _N(S, "n", .04, (118, 118))
    _V(S, "o", .15, (125, 105), .9)
    _aff(S, .07)
    _V(S, "eo", .10, (115, 110), .9)
    _gap(S, .04)
    _N(S, "n", .04, (112, 112))
    _V(S, "e", .30, (118, 152), .95, vib=.02, rel=.1)
    _V(S, "e", .25, (152, 90), .85, vib=.03, atk=.02, rel=.5)
    out["voice_miss"] = S.render()
    # 조준 미스!! ― 크고 장난스럽게
    S = VoiceSynth()
    _aff(S, .06)
    _V(S, "o", .13, (190, 215), 1.0, atk=.05)
    _aff(S, .05)
    _V(S, "u", .12, (215, 200), 1.0, atk=.05)
    _N(S, "n", .05, (190, 190))
    _N(S, "m", .04, (200, 200))
    _V(S, "i", .13, (230, 252), 1.0, atk=.05)
    _fric(S, .10, .9)
    _V(S, "eu", .24, (232, 170), 1.0, atk=.05, rel=.3)
    _gap(S, .03)
    _V(S, "eu", .12, (200, 165), .75, atk=.05)
    out["voice_aim"] = S.render()
    # 어이쿠, 빨라졌네! ― 점점 빨라지는 상황에 당황
    S = VoiceSynth()
    _V(S, "eo", .12, (120, 175), .95, atk=.05)
    _V(S, "i", .09, (175, 185), .95, atk=.05)
    _burst(S, "k", .03, .9)
    _V(S, "u", .17, (190, 130), .95, rel=.3)
    _gap(S, .10)
    _burst(S, "p", .02, .9)
    _V(S, "a", .11, (165, 175), 1.0, atk=.05)
    S.seg(.05, (380, 1250, 2400), (170, 165), av=.6, an=.03, atk=.3)
    _V(S, "a", .10, (180, 170), 1.0, atk=.05)
    _aff(S, .05)
    _V(S, "eo", .11, (170, 160), .95, atk=.05)
    _gap(S, .03)
    _N(S, "n", .04, (160, 160))
    _V(S, "e", .32, (150, 215), .95, vib=.015, rel=.3)
    out["voice_levelup"] = S.render()
    return out


# ══════════════════════════════════════════════════════════════
def main(groups):
    want = set(groups) if groups else {"bgm", "sfx", "voice"}
    print("출력 폴더:", OUT_DIR)
    if "bgm" in want:
        print("[BGM]")
        for i, fn in enumerate((build_intro1, build_intro2, build_intro3, build_intro4, build_intro5), 1):
            save("bgm_intro_%d" % i, fn())
        save("bgm_intro_final", build_intro_final())
        for lv in range(5):
            save("bgm_game_%d" % (lv + 1), build_game(lv))
    if "sfx" in want:
        print("[효과음]")
        for k, v in build_sfx().items():
            save(k, v)
    if "voice" in want:
        print("[음성 - 임시 합성 목소리]")
        for k, v in build_voices().items():
            save(k, v)


if __name__ == "__main__":
    main(sys.argv[1:])
