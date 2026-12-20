import math
import os
import random
import sys
import time
import copy                                                   
from array import array

import pygame

                                                                
     
                                                                
W, H = 1100, 720
FPS = 60
MOUSE_VISIBLE = False                                                            
STAGE_TIME = 20.0                        
MAX_HEARTS = 3                             
WRONG_CLICK_COSTS_HEART = True                                                
HIT_STUN = 0.42                                   
BANNER_TIME = 2.7                             
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE_DIR, "assets")

                                                                    
HOLES = [
    (311, 217, 195, 0), (550, 217, 195, 0), (785, 217, 195, 0),
    (235, 403, 228, 1), (551, 403, 228, 1), (866, 403, 228, 1),
    (162, 642, 300, 2), (546, 642, 300, 2), (940, 642, 300, 2),
]
CHAR_WIDTH_RATIO = 0.56                        

THEMES = [           
    dict(tint=(0, 0, 0, 0),       hud=(60, 170, 80),  name="워밍업",      vig=0.00),
    dict(tint=(255, 150, 30, 40), hud=(240, 150, 40), name="점점 빨라진다!", vig=0.25),
    dict(tint=(255, 60, 50, 58),  hud=(235, 70, 60),  name="위험 구간!",   vig=0.40),
    dict(tint=(140, 50, 220, 64), hud=(160, 80, 240), name="광속 모드",    vig=0.55),
    dict(tint=(10, 10, 60, 115),  hud=(70, 110, 240), name="지옥의 밤",    vig=0.70),
]


def difficulty(level):
    if level == 0:
        return dict(gap=1.15, stay=1.40, rise=0.30, fall=0.28, active=2)
    level -= 1
    return dict(
        gap=max(0.20, 0.85 * 0.84 ** level),
        stay=max(0.30, 1.05 * 0.86 ** level),
        rise=max(0.11, 0.24 * 0.90 ** level),
        fall=max(0.11, 0.22 * 0.90 ** level),
        active=min(2 + level, 5),
    )


                                                                
                                                        
                                                                  
                                                                
PROFESSOR_SAVE_DIR = r"C:\Users\ijdcn\Desktop\nurturegame\src\career"                                   
PROFESSOR_SAVE_FILE = "professor_save.json"
REWARD_BASE = 10000                         
REWARD_STEP = 5000                                 


def load_reward_multiplier():
    import json
    for folder in (PROFESSOR_SAVE_DIR, BASE_DIR, os.path.dirname(BASE_DIR)):                           
        path = os.path.join(folder, PROFESSOR_SAVE_FILE)
        if not os.path.isfile(path):
            continue

        try:
            with open(path, "r", encoding="utf-8-sig") as f:             
                mult = json.load(f).get("보상배율", 1)
            if isinstance(mult, (int, float)) and not isinstance(mult, bool) and mult >= 1:
                return int(mult)
        except Exception:


            pass
        break


    return 1


def stage_reward(level_no, multiplier=1):
    return (REWARD_BASE + (level_no - 1) * REWARD_STEP) * multiplier


def deposit_coins(amount):



    import json
    if amount <= 0:
        return True
    for folder in (PROFESSOR_SAVE_DIR, BASE_DIR, os.path.dirname(BASE_DIR)):                           
        path = os.path.join(folder, PROFESSOR_SAVE_FILE)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                data = json.load(f)
            money = data.get("돈", 0)
            if not isinstance(money, (int, float)) or isinstance(money, bool):
                money = 0
            data["돈"] = int(money) + int(amount)

            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8", newline="\r\n") as f:                         
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)                                                                        
            return True
        except Exception as e:
            print("[코인 저장 실패]", e)
            return False
        
    print("[코인 저장 실패] %s 를 찾지 못했습니다." % PROFESSOR_SAVE_FILE)
    return False


                                                                
     
                                                                
def clamp(x, a, b):
    return a if x < a else b if x > b else x
def lerp(a, b, t):
    return a + (b - a) * t

def ease_out_cubic(t):
    return 1 - (1 - t) ** 3

def ease_in_quad(t):
    return t * t
def ease_out_back(t, c1=1.1):
    c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

def rotvec(angle_deg, vx, vy):
    a = math.radians(angle_deg)
    return vx * math.cos(a) + vy * math.sin(a), -vx * math.sin(a) + vy * math.cos(a)
def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))
                                                    
                                                               
_FONT_NAMES = ("malgungothic,applegothic,nanumgothic,nanumbarungothic,notosanscjkkr,"
               "notosanskr,notosanscjkkrregular,dotum,gulim,arial")
_font_cache = {}
_font_path = None
_font_checked = False
def get_font(size):
    global _font_path, _font_checked
    if not _font_checked:
        _font_checked = True
        for fn in ("font.ttf", "font.otf", "font.ttc"):
            p = os.path.join(ASSET_DIR, fn)
            if os.path.exists(p):
                _font_path = p
                break
        if _font_path is None:
            _font_path = pygame.font.match_font(_FONT_NAMES)
        if _font_path is None:
            print("[경고] 한글 폰트를 찾지 못했습니다. assets/font.ttf 로 한글 폰트를 넣어주세요.")
    f = _font_cache.get(size)
    if f is None:
        f = pygame.font.Font(_font_path, size)
        f.set_bold(True)
        _font_cache[size] = f
    return f
_text_cache = {}
def text_surf(txt, size, color=(255, 255, 255), outline=(25, 20, 30), ow=3):
    key = (txt, size, color, outline, ow)
    s = _text_cache.get(key)
    if s is None:
        f = get_font(size)
        base = f.render(txt, True, color)
        if ow > 0:
            o = f.render(txt, True, outline)
            w, h = base.get_size()
            s = pygame.Surface((w + 2 * ow, h + 2 * ow), pygame.SRCALPHA)
            for dx in range(-ow, ow + 1):
                for dy in range(-ow, ow + 1):
                    if (dx or dy) and dx * dx + dy * dy <= ow * ow + 1:
                        s.blit(o, (dx + ow, dy + ow))
            s.blit(base, (ow, ow))
        else:
            s = base
        if len(_text_cache) > 700:
            _text_cache.clear()
        _text_cache[key] = s
    return s
def draw_text(dst, txt, size, pos, color=(255, 255, 255), anchor="center",
              outline=(25, 20, 30), ow=3, alpha=255, scale=1.0, angle=0.0):
    s = text_surf(txt, size, color, outline, ow)
    if scale != 1.0 or angle != 0.0:
        s = pygame.transform.rotozoom(s, angle, scale)
    if alpha < 255:
        s = s.copy()
        s.set_alpha(int(alpha))
    r = s.get_rect()
    setattr(r, anchor, (int(pos[0]), int(pos[1])))
    dst.blit(s, r)
    return r                                                    
def star_points(cx, cy, r, rot=0.0, n=5, inner=0.45):
    pts = []
    for i in range(n * 2):
        a = rot + math.pi * i / n - math.pi / 2
        rr = r if i % 2 == 0 else r * inner
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    return pts
def heart_points(cx, cy, size):
    pts = []
    for i in range(40):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * size / 34.0, cy + (y + 2) * size / 34.0))
    return pts


def draw_heart(surf, cx, cy, size, full=True, pulse=1.0):
    size = size * pulse
    pygame.draw.polygon(surf, (40, 12, 22) if full else (20, 20, 28), heart_points(cx, cy, size + 7))
    if full:
        pygame.draw.polygon(surf, (236, 52, 78), heart_points(cx, cy, size))
        pygame.draw.polygon(surf, (255, 120, 140), heart_points(cx - size * 0.05, cy - size * 0.08, size * 0.62))
        pygame.draw.polygon(surf, (236, 52, 78), heart_points(cx + size * 0.04, cy + size * 0.06, size * 0.60))
        pygame.draw.ellipse(surf, (255, 230, 235),
                            (cx - size * 0.38, cy - size * 0.34, size * 0.2, size * 0.13))
    else:
        pygame.draw.polygon(surf, (70, 72, 86), heart_points(cx, cy, size))
        pygame.draw.polygon(surf, (50, 52, 64), heart_points(cx, cy + size * 0.04, size * 0.7))



def draw_coin(surf, cx, cy, r):

    pygame.draw.circle(surf, (110, 70, 10), (cx, cy), r)

    pygame.draw.circle(surf, (255, 200, 40), (cx, cy), r - 2)
    pygame.draw.circle(surf, (255, 236, 140), (cx, cy), r - 5, 2)
    pygame.draw.polygon(surf, (210, 140, 20), star_points(cx, cy + 1, r * 0.55))
    pygame.draw.polygon(surf, (255, 240, 160), star_points(cx, cy, r * 0.42))
def draw_clock(surf, cx, cy, r, t):
    pygame.draw.circle(surf, (20, 20, 28), (cx, cy), r + 3)
    pygame.draw.circle(surf, (245, 245, 250), (cx, cy), r)
    pygame.draw.circle(surf, (60, 60, 80), (cx, cy), r, 2)
    pygame.draw.line(surf, (30, 30, 40), (cx, cy), (cx, cy - r * 0.65), 3)
    a = t * 4.0
    pygame.draw.line(surf, (220, 50, 50), (cx, cy), (cx + math.sin(a) * r * 0.8, cy - math.cos(a) * r * 0.8), 2)
    pygame.draw.circle(surf, (30, 30, 40), (cx, cy), 3)


def make_vignette(color):
    sw, sh = 64, 36
    s = pygame.Surface((sw, sh), pygame.SRCALPHA)
    for y in range(sh):
        for x in range(sw):
            dx = (x + 0.5) / sw * 2 - 1
            dy = (y + 0.5) / sh * 2 - 1
            d = math.sqrt(dx * dx + dy * dy) / 1.414
            a = clamp((d - 0.42) / 0.58, 0, 1) ** 1.5
            s.set_at((x, y), (color[0], color[1], color[2], int(255 * a)))
    return pygame.transform.smoothscale(s, (W, H))
                                                                
SR = 44100
SFX_NAMES = ("hit", "swing", "miss", "heart", "speedup", "coin", "gameover", "start", "go", "pop")
def _gen(dur, fn):
    return [fn(i / SR) for i in range(int(SR * dur))]




def _sweep_phase(f0, f1, k, t):
    return 2 * math.pi * (f1 * t + (f0 - f1) * (1 - math.exp(-k * t)) / k)
def _mix(parts):
    total = max(int(o * SR) + len(s) for o, s in parts)
    out = [0.0] * total
    for o, s in parts:
        st = int(o * SR)
        for i, v in enumerate(s):
            out[st + i] += v
    return out

def _square(ph):
    return 1.0 if math.sin(ph) >= 0 else -1.0
def synth_all():
    snd = {}

    click = _gen(0.07, lambda t: (random.uniform(-1, 1) * math.exp(-t * 140) * 0.8
                                  + math.sin(2 * math.pi * 2400 * t) * math.exp(-t * 110) * 0.5))
    thunk = _gen(0.30, lambda t: (math.sin(_sweep_phase(300, 95, 14, t)) * math.exp(-t * 13) * 0.95
                                  + math.sin(2 * math.pi * 700 * t) * math.exp(-t * 45) * 0.3))
    snd["hit"] = (_mix([(0.0, click), (0.03, thunk)]), 1.0)                
    state = [0.0]
    dur = 0.16
    def whoosh(t):
        a = 0.05 + 0.35 * math.sin(math.pi * t / dur)
        state[0] += a * (random.uniform(-1, 1) - state[0])
        return state[0] * (math.sin(math.pi * t / dur) ** 1.5) * 2.2
    snd["swing"] = (_gen(dur, whoosh), 0.45)  
    snd["miss"] = (_gen(0.28, lambda t: _square(2 * math.pi * (230 * t - 120 * t * t / 0.56)) * 0.3 * math.exp(-t * 6)), 0.5)
    snd["heart"] = (_gen(0.45, lambda t: (2 * ((300 * t - 255 * t * t / 0.9) % 1.0) - 1) * 0.35 * (1 - t / 0.45)), 0.55)

    parts = []
    for i, f in enumerate((523, 659, 784, 1047)):
        parts.append((i * 0.08, _gen(0.12, lambda t, f=f: _square(2 * math.pi * f * t) * 0.28 * math.exp(-t * 14))))

    parts.append((0.34, _gen(0.55, lambda t: math.sin(2 * math.pi * (400 * t + 1100 * t * t / 0.55 / 2 * 1.0))
                             * 0.35 * (1 - t / 0.55))))
    snd["speedup"] = (_mix(parts), 0.55)           
    snd["coin"] = (_mix([(0.0, _gen(0.10, lambda t: math.sin(2 * math.pi * 988 * t) * math.exp(-t * 18))),
                         (0.07, _gen(0.35, lambda t: math.sin(2 * math.pi * 1319 * t) * math.exp(-t * 9)))]), 0.5)
    parts = []
    for i, f in enumerate((392, 349, 311, 233)):
        parts.append((i * 0.2, _gen(0.3, lambda t, f=f: (2 * ((f * t) % 1.0) - 1) * 0.3 * math.exp(-t * 6))))
    snd["gameover"] = (_mix(parts), 0.55)

    snd["start"] = (_gen(0.12, lambda t: math.sin(2 * math.pi * 660 * t) * math.exp(-t * 12)), 0.5)
    snd["go"] = (_gen(0.30, lambda t: math.sin(2 * math.pi * 990 * t) * math.exp(-t * 7)), 0.55)


    snd["pop"] = (_gen(0.07, lambda t: math.sin(2 * math.pi * (280 * t + 280 * t * t / 0.07 / 2)) * 0.5 * (1 - t / 0.07)), 0.25)
    return snd
def build_sounds():
    sounds = {}
    try:
        init = pygame.mixer.get_init()
        if not init:
            return sounds
        _freq, fmt, ch = init
                      
        for name in SFX_NAMES:
            p = os.path.join(ASSET_DIR, "sfx_%s.wav" % name)
            if os.path.exists(p):
                sounds[name] = pygame.mixer.Sound(p)
        if fmt != -16:
            return sounds
        for name, (samples, vol) in synth_all().items():
            if name in sounds:
                continue
            peak = max(1e-6, max(abs(v) for v in samples))
            a = array("h")
            for v in samples:
                iv = int(clamp(v / peak * 0.9, -1, 1) * 32767)
                a.append(iv)
                if ch == 2:
                    a.append(iv)
            s = pygame.mixer.Sound(buffer=a.tobytes())
            s.set_volume(vol)
            sounds[name] = s
    except Exception as e:                        
        print("[사운드 비활성]", e)
    return sounds
                                                                
# ══════════════════════════════════════════════════════════════
#  BGM / 효과음 / 음성 시스템 (whack_a_mole.py 에 직접 통합)
#  - assets/sounds/ 의 기존 WAV 파일만 pygame.mixer 로 불러와 재생합니다.
#  - 파일이 없거나 오디오 장치가 없으면 해당 소리만 생략되고 게임은 그대로 진행됩니다.
#  - 전용 채널(0~6)을 예약해서 기존 효과음(Sound.play)과 채널을 다투지 않습니다.
# ══════════════════════════════════════════════════════════════
ENABLE_SOUND = True
BGM_VOLUME = 0.42
BGM_DUCK = 0.5
VOICE_VOLUME = 1.0
SFX_VOLUME = 0.7
APPEAR_VOLUME = 0.38
COUNTDOWN_FROM = 5
LEVELUP_VOICE_DELAY = 0.5
GAME_BGM_BPM = (108, 124, 140, 158, 178)      # LEVEL 1~5 (bgm_game_1~5.wav 에 이미 반영되어 있음)

SOUND_DIR = os.path.join(BASE_DIR, "assets", "sounds")
SOUND_EXTS = (".wav", ".ogg", ".mp3")
VOICE_PRIORITY = {"catch": 1, "miss": 2, "aim": 2, "levelup": 3}

_director = None


def _warn(msg):
    print("[사운드]", msg)


class SoundDirector:
    CH_BGM = (0, 1, 2)
    CH_VOICE, CH_JINGLE, CH_COUNT, CH_APPEAR = 3, 4, 5, 6
    RESERVED = 7

    def __init__(self):
        self.ok = False
        self.in_click = False
        self.bgm, self.sfx, self.voices = {}, {}, {}
        self.cur_key = None
        self._cur_ch = None
        self._next = 0
        self._want = None
        self._paused = False
        self._last_tick = None
        self._pending = None
        self._voice_pri = 0
        self._bgm_cur = BGM_VOLUME
        self._appear_i = 0
        self._missing = []
        if not pygame.mixer.get_init():
            _warn("오디오 장치를 사용할 수 없어 사운드를 끕니다 (게임은 그대로 진행)")
            return
        pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
        pygame.mixer.set_reserved(self.RESERVED)
        self.bgm_ch = [pygame.mixer.Channel(i) for i in self.CH_BGM]
        self.voice_ch = pygame.mixer.Channel(self.CH_VOICE)
        self.jingle_ch = pygame.mixer.Channel(self.CH_JINGLE)
        self.count_ch = pygame.mixer.Channel(self.CH_COUNT)
        self.appear_ch = pygame.mixer.Channel(self.CH_APPEAR)
        self._load_all()
        self.ok = bool(self.bgm or self.sfx or self.voices)
        if self._missing:
            _warn("없는 파일 %d개는 건너뜁니다 (assets/sounds): %s"
                  % (len(self._missing), ", ".join(self._missing[:6]) + (" ..." if len(self._missing) > 6 else "")))

    # ── 로딩
    def _load(self, name):
        for ext in SOUND_EXTS:
            p = os.path.join(SOUND_DIR, name + ext)
            if os.path.isfile(p):
                try:
                    return pygame.mixer.Sound(p)
                except Exception as e:
                    _warn("%s 를 읽지 못했습니다: %s" % (name + ext, e))
                    return None
        self._missing.append(name)
        return None

    def _put(self, store, key, fname):
        snd = self._load(fname)
        if snd is not None:
            store[key] = snd

    def _load_all(self):
        for i in range(1, 6):
            self._put(self.bgm, ("intro", i - 1), "bgm_intro_%d" % i)
        self._put(self.bgm, ("intro", 5), "bgm_intro_final")
        for lv in range(5):
            self._put(self.bgm, ("game", lv), "bgm_game_%d" % (lv + 1))
        self._put(self.sfx, "start", "sfx_game_start")
        self._put(self.sfx, "levelup", "sfx_level_up")
        self._put(self.sfx, "tick", "sfx_countdown")
        self._put(self.sfx, "tick_last", "sfx_countdown_last")
        for i in range(1, 4):
            self._put(self.sfx, ("appear", i - 1), "sfx_prof_appear_%d" % i)
        for key in VOICE_PRIORITY:
            self._put(self.voices, key, "voice_" + key)

    def has(self, key):
        return self.ok and (key in self.sfx or key in self.voices)

    def has_appear(self):
        return self.ok and any(isinstance(k, tuple) for k in self.sfx)

    # ── BGM
    def play_bgm(self, key, loops=-1, fade_in=250, fade_out=450):
        """같은 곡이 이미 재생 중이면 다시 시작하지 않고, 곡이 바뀌면 페이드아웃/페이드인으로 교체"""
        snd = self.bgm.get(key)
        if snd is None:
            self.stop_bgm(fade_out)
            return
        if self.cur_key == key and self._cur_ch is not None and self._cur_ch.get_busy():
            return
        if self._cur_ch is not None and self._cur_ch.get_busy():
            self._cur_ch.fadeout(fade_out)
        ch = self.bgm_ch[self._next]
        self._next = (self._next + 1) % len(self.bgm_ch)
        ch.play(snd, loops=loops, fade_ms=fade_in)
        ch.set_volume(self._bgm_cur)
        self._cur_ch, self.cur_key = ch, key
        if self._paused:
            ch.pause()

    def stop_bgm(self, fade_ms=400):
        if self._cur_ch is not None and self._cur_ch.get_busy():
            self._cur_ch.fadeout(fade_ms)
        self._cur_ch, self.cur_key = None, None

    # ── 효과음 / 음성 (채널을 분리해서 서로 충돌하지 않음)
    def voice(self, name):
        snd = self.voices.get(name)
        if not self.ok or snd is None or self._paused:
            return
        pri = VOICE_PRIORITY[name]
        if self.voice_ch.get_busy() and pri <= self._voice_pri:
            return
        self.voice_ch.play(snd)
        self.voice_ch.set_volume(VOICE_VOLUME)
        self._voice_pri = pri

    def jingle(self, key):
        snd = self.sfx.get(key)
        if self.ok and snd is not None:
            self.jingle_ch.play(snd)
            self.jingle_ch.set_volume(SFX_VOLUME)

    def tick(self, n):
        snd = self.sfx.get("tick_last" if n <= 1 else "tick")
        if self.ok and snd is not None:
            self.count_ch.play(snd)
            self.count_ch.set_volume(SFX_VOLUME)

    def appear(self):
        keys = [k for k in self.sfx if isinstance(k, tuple) and k[0] == "appear"]
        if not self.ok or not keys:
            return
        self._appear_i = (self._appear_i + 1) % len(keys)
        self.appear_ch.play(self.sfx[("appear", self._appear_i)])
        self.appear_ch.set_volume(APPEAR_VOLUME)

    def pause(self, flag):
        for ch in list(self.bgm_ch) + [self.voice_ch, self.jingle_ch, self.count_ch, self.appear_ch]:
            if flag:
                ch.pause()
            else:
                ch.unpause()

    # ── 이벤트
    def intro_scene(self, idx):
        """인트로 장면 0~4 → 장면별 BGM, 마지막 화면(5)은 반복"""
        self._paused = False
        self.play_bgm(("intro", idx), loops=-1 if idx == 5 else 0, fade_in=700 if idx == 0 else 250, fade_out=450)

    def on_start(self):
        self.stop_bgm(350)
        self._want = None
        self._last_tick = None
        self._pending = None
        self._paused = False
        self.jingle("start")

    def on_levelup(self):
        self.jingle("levelup")
        self._pending = ("levelup", time.monotonic() + LEVELUP_VOICE_DELAY)

    def sync(self, g, dt):
        """Game.update 직후 매 프레임 호출 (가벼운 상태 비교만 수행)"""
        if g.paused != self._paused:
            self._paused = g.paused
            self.pause(g.paused)
        if g.paused:
            return
        st = g.state
        want = ("game", min(g.level, 4)) if st == "play" else None
        if want != self._want:
            self._want = want
            if want is None:
                self.stop_bgm({"banner": 350, "dying": 700}.get(st, 300))
            else:
                self.play_bgm(want, loops=-1, fade_in=120, fade_out=300)
        if st == "play":
            n = math.ceil(max(0.0, g.time_left))
            if 1 <= n <= COUNTDOWN_FROM:
                if n != self._last_tick:
                    self._last_tick = n
                    self.tick(n)
            else:
                self._last_tick = None
        else:
            self._last_tick = None
        if self._pending and time.monotonic() >= self._pending[1]:
            name = self._pending[0]
            self._pending = None
            if st == "banner":
                self.voice(name)
        target = BGM_VOLUME * (BGM_DUCK if self.voice_ch.get_busy() else 1.0)
        if abs(target - self._bgm_cur) > 0.003:
            self._bgm_cur += (target - self._bgm_cur) * min(1.0, dt * 10.0)
            for ch in self.bgm_ch:
                ch.set_volume(self._bgm_cur)


def _safe(fn, *a):
    """사운드 쪽 오류가 게임을 멈추지 않도록 삼킴"""
    d = _director
    if d is None or not d.ok:
        return
    try:
        fn(*a)
    except Exception as e:
        _warn("오류로 사운드를 비활성화합니다: %s" % e)
        d.ok = False


def _snd_has(key):
    d = _director
    return d is not None and d.ok and d.has(key)


def _snd_has_appear():
    d = _director
    return d is not None and d.ok and d.has_appear()


def _snd_in_click(flag):
    if _director is not None:
        _director.in_click = flag


def init_sound():
    global _director
    if not ENABLE_SOUND:
        _director = None
        return
    try:
        _director = SoundDirector()
    except Exception as e:
        _warn("초기화 실패, 사운드 없이 진행합니다: %s" % e)
        _director = None


class Mole:
    def __init__(self, idx, char, rise, stay, fall):
        self.idx = idx
        self.char = char
        self.state = "rising"                                            
        self.t = 0.0
        self.rise, self.stay, self.fall = rise, stay, fall
        self.p = 0.0                           
        self.bob = 0.0
        self.phase = random.random() * 6.28
        self.flash = 0.0
        self.hit_p = 1.0
        self.fall_from = 1.0

    def hittable(self):
        return (self.state == "rising" and self.p > 0.35) or self.state == "up"

    def hit(self):
        self.state = "hit"
        self.t = 0.0
        self.hit_p = min(self.p, 1.0) * 0.95


        self.flash = 0.09
        self.bob = 0.0

    def update(self, dt):
        ev = None
        self.t += dt
        if self.flash > 0:
            self.flash -= dt

        if self.state == "rising":
            k = min(self.t / self.rise, 1.0)
            self.p = ease_out_back(k)

            if k >= 1.0:
                self.state, self.t, self.p = "up", 0.0, 1.0
        elif self.state == "up":
            self.p = 1.0

            self.bob = math.sin(self.t * 9 + self.phase) * 2.5
            if self.t >= self.stay:
                self.state, self.t, self.fall_from, self.bob = "falling", 0.0, 1.0, 0.0
                ev = "escaped"
        elif self.state == "hit":
            self.p = self.hit_p - 0.06 * math.sin(math.pi * min(self.t / 0.18, 1.0))
            if self.t >= HIT_STUN:
                self.state, self.t, self.fall_from = "falling", 0.0, self.p

                self.fall = min(self.fall, 0.2)
        elif self.state == "falling":
            k = min(self.t / self.fall, 1.0)
            self.p = self.fall_from * (1.0 - ease_in_quad(k))
            if k >= 1.0:
                self.state = "hidden"
        return ev

    def retreat(self):
        if self.state in ("rising", "up"):

            self.state, self.t, self.fall_from = "falling", 0.0, min(self.p, 1.0)
            self.fall = 0.18


class Particle:
    __slots__ = ("kind", "x", "y", "vx", "vy", "g", "age", "life", "color", "size", "rot", "vrot", "extra")



    def __init__(self, kind, x, y, vx=0.0, vy=0.0, g=0.0, life=0.5, color=(255, 255, 255),
                 size=8.0, rot=0.0, vrot=0.0, extra=0.0):


        self.kind, self.x, self.y, self.vx, self.vy, self.g = kind, x, y, vx, vy, g
        self.age, self.life, self.color, self.size = 0.0, life, color, size
        self.rot, self.vrot, self.extra = rot, vrot, extra
    def update(self, dt):
        self.age += dt

        self.vy += self.g * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        self.rot += self.vrot * dt
        return self.age < self.life

    def draw(self, surf):
        k = self.age / self.life
        if self.kind == "star":
  
            pygame.draw.polygon(surf, (40, 25, 10), star_points(self.x, self.y, self.size * (1 - k * 0.5) + 2, self.rot))
  
            pygame.draw.polygon(surf, self.color, star_points(self.x, self.y, self.size * (1 - k * 0.5), self.rot))

        elif self.kind == "sq":
  
            s = max(2, int(self.size * (1 - k)))
  
            pygame.draw.rect(surf, self.color, (int(self.x - s / 2), int(self.y - s / 2), s, s))
        elif self.kind == "ring":
            r = int(lerp(self.size * 0.2, self.size, ease_out_cubic(k)))
            w = max(1, int(10 * (1 - k)))
  
            pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), r, w)
        elif self.kind == "line":
            a = self.rot
            r0 = lerp(self.size * 0.5, self.size, ease_out_cubic(k))
            r1 = r0 + 40 * (1 - k)
            pygame.draw.line(surf, self.color,
                             (self.x + math.cos(a) * r0, self.y + math.sin(a) * r0),
                             (self.x + math.cos(a) * r1, self.y + math.sin(a) * r1), max(2, int(5 * (1 - k))))



class FloatText:
    def __init__(self, txt, x, y, color, size, life=0.9, vy=-60.0, angle=0.0, pop=True, outline=(25, 20, 30)):
        self.txt, self.x, self.y, self.color, self.size = txt, x, y, color, size
        self.life, self.vy, self.angle, self.pop, self.outline = life, vy, angle, pop, outline
        self.age = 0.0


    def update(self, dt):
        self.age += dt


        self.y += self.vy * dt
        self.vy *= 0.97
        return self.age < self.life

    def draw(self, surf):
        sc = ease_out_back(min(self.age / 0.16, 1.0), 2.0) if self.pop else 1.0
        fade = 1.0 - clamp((self.age / self.life - 0.65) / 0.35, 0, 1)

        draw_text(surf, self.txt, self.size, (self.x, self.y), self.color, outline=self.outline,
                  alpha=255 * fade, scale=max(0.05, sc), angle=self.angle)
class Hammer:
    A_IDLE, A_WIND, A_HIT = -8.0, -34.0, 8.0
    DUR = 0.22

    def __init__(self, img, width=130):
        flipped = pygame.transform.flip(img, True, False)                 
        h = int(flipped.get_height() * width / flipped.get_width())
        self.img = pygame.transform.smoothscale(flipped, (width, h))

        self.hot = (width * 120 / 395.0, h * 250 / 414.0)                           

        self.grip = (width * 380 / 395.0, h * 400 / 414.0)                      

        self.t = -1.0

    def swing(self):
        self.t = 0.0
    def update(self, dt):
        if self.t >= 0:
            self.t += dt
            if self.t >= self.DUR:
                self.t = -1.0
    def angle(self):
        if self.t < 0:
            return self.A_IDLE
        u = self.t / self.DUR
        if u < 0.15:

            return lerp(self.A_IDLE, self.A_WIND, ease_out_cubic(u / 0.15))
        if u < 0.35:
            return lerp(self.A_WIND, self.A_HIT, ease_in_quad((u - 0.15) / 0.2))
        return lerp(self.A_HIT, self.A_IDLE, ease_out_cubic((u - 0.35) / 0.65))



    def draw(self, surf, mouse):
                                             


        vx, vy = self.hot[0] - self.grip[0], self.hot[1] - self.grip[1]
        rx, ry = rotvec(self.A_HIT, vx, vy)
        gx, gy = mouse[0] - rx, mouse[1] - ry
        ang = self.angle()
        rot = pygame.transform.rotate(self.img, ang)
        w, h = self.img.get_size()
        cx_off, cy_off = self.grip[0] - w / 2.0, self.grip[1] - h / 2.0

        ox, oy = rotvec(ang, cx_off, cy_off)
        rect = rot.get_rect(center=(int(gx - ox), int(gy - oy)))
        surf.blit(rot, rect)
        
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.running = True
        self.world = pygame.Surface((W, H))

        self.fx = pygame.Surface((W, H), pygame.SRCALPHA)

        self.tint = pygame.Surface((W, H), pygame.SRCALPHA)
        self.clock_t = 0.0
        def load(name):
            return pygame.image.load(os.path.join(ASSET_DIR, name)).convert_alpha()
        bg = pygame.image.load(os.path.join(ASSET_DIR, "bg.png")).convert()
        bw, bh = bg.get_size()
        if bh != H:
            bg = pygame.transform.smoothscale(bg, (int(bw * H / bh), H))
            bw = bg.get_width()
        ox = (bw - W) // 2
        self.bg = bg.subsurface((ox, 0, W, H)).copy()
        chars = {i: load("char%d.png" % i) for i in (1, 2, 3)}

        self.sprites, self.flash_sprites = {}, {}

        for i, img in chars.items():
            for row, mw in {r: m for (_, _, m, r) in HOLES}.items():
                w = int(mw * CHAR_WIDTH_RATIO)
                h = int(w * img.get_height() / img.get_width())
                spr = pygame.transform.smoothscale(img, (w, h))

                fl = spr.copy()
                fl.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGB_ADD)
                self.sprites[(i, row)] = spr
                self.flash_sprites[(i, row)] = fl

        self.hammer = Hammer(load("hammer.png"))

        self.vig_black = make_vignette((0, 0, 0))

        self.vig_red = make_vignette((255, 20, 20))
        self.panel_top = pygame.Surface((W, 78), pygame.SRCALPHA)

        self.panel_top.fill((8, 10, 18, 205))
        self.panel_bot = pygame.Surface((W, 40), pygame.SRCALPHA)

        self.panel_bot.fill((8, 10, 18, 190))

        self.sfx = build_sounds()

        self.tint_cur = [0.0, 0.0, 0.0, 0.0]
        self.vig_cur = 0.0

        self.best_level = 0

        self.speed_lines = []
        self.state = "title"
        self.paused = False

        self.reset()
        self.state = "title"
        init_sound()

                 
    def reset(self):
        self.level = 0
        self.reward_mult = load_reward_multiplier()               

        self.hearts = MAX_HEARTS

        self.total_coins = getattr(self, "total_coins", 0) + getattr(self, "coins", 0)                              

        self.coins = 0
        self.deposited = 0                                                                   
        self.coin_disp = 0.0

        self.score = 0
        self.combo = 0
        self.best_combo = 0

        self.hits = 0
        self.misses = 0
        self.time_left = STAGE_TIME

        self.moles = []
        self.particles = []
        self.texts = []

        self.spawn_cd = 0.6
        self.last_hole = -1

        self.shake_t = 0.0
        self.shake_pow = 0.0

        self.hitstop = 0.0
        self.red_flash = 0.0
        self.heart_shake = [0.0] * MAX_HEARTS

        self.heart_pop = 0.0

        self.level_pop = 0.0
        self.score_bump = 0.0
        self.banner_t = 0.0
        self.banner_reward = 0

        self.ready_t = 0.0
        self.ready_go = False
        self.dying_t = 0.0

        self.over_t = 0.0
        self.state = "ready"
    def start(self):
        self.reset()
        self.state = "ready"

        _snd_new_start = _snd_has("start")
        if not _snd_new_start:
            self.play("start")

        self.ready_go = False
        if _snd_new_start:
            _safe(_director.on_start)

    def play(self, name):
        s = self.sfx.get(name)
        if s:
            s.play()
    def theme(self):
        return THEMES[min(self.level, len(THEMES) - 1)]
             
    def handle(self, e):
        if e.type == pygame.QUIT:
            self.running = False
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.running = False
            elif e.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()
            elif e.key == pygame.K_p and self.state in ("play", "banner", "ready"):

                self.paused = not self.paused
            elif e.key in (pygame.K_SPACE, pygame.K_RETURN):

                if self.state == "title":
                    self.start()

                elif self.state == "gameover" and self.over_t > 0.8:
                    self.start()

            elif e.key == pygame.K_r and self.state == "gameover" and self.over_t > 0.8:

                self.start()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:

            if self.paused:

                self.paused = False
                return
            if self.state == "title":

                self.start()
                return
            if self.state == "gameover":

                self.hammer.swing()
                if self.over_t > 0.8:
                    self.start()

                return
            self.hammer.swing()
            self.play("swing")

            if self.state == "play":
                self.click(e.pos)
    def mole_size(self, m):
        spr = self.sprites[(m.char, HOLES[m.idx][3])]
        return spr.get_size()

    def mole_rect(self, m):

        cx, base, _mw, _row = HOLES[m.idx]

        w, h = self.mole_size(m)
        vis = max(0.0, m.p) * h
        return pygame.Rect(int(cx - w / 2 - 10), int(base - vis - 8), int(w + 20), int(vis + 24))
    def click(self, pos):
        _hits0 = self.hits
        _snd_in_click(True)
        target = None
        for m in sorted(self.moles, key=lambda m: -HOLES[m.idx][1]):              


            if m.hittable() and self.mole_rect(m).collidepoint(pos):

                target = m
                break

        if target:
            self.hit_mole(target)

        else:

            self.combo = 0

            if WRONG_CLICK_COSTS_HEART:
                self.lose_heart(pos, "헛스윙!")
            else:

                self.add_text("헛스윙!", pos[0], pos[1] - 20, (200, 200, 210), 38, life=0.6, pop=False)
        _snd_in_click(False)
        if self.hits == _hits0:
            _safe(lambda: _director.voice("aim"))


                 
    def hit_mole(self, m):

        m.hit()

        self.combo += 1

        self.best_combo = max(self.best_combo, self.combo)

        gain = 100 + 25 * min(self.combo - 1, 8)

        self.score += gain

        self.score_bump = 0.25

        self.hits += 1

        cx, base, _mw, _row = HOLES[m.idx]
        _w, h = self.mole_size(m)
        hx, hy = cx, base - h * 0.72

        self.burst(hx, hy)

        self.shake(0.22, 10)

        self.hitstop = 0.055
        self.add_text("딱콩!", hx + random.randint(-20, 20), hy - 62, (255, 240, 70), 74,
                      life=0.8, vy=-40, angle=random.uniform(-12, 12), outline=(150, 30, 20))

        self.add_text("+%d" % gain, hx + 70, hy - 10, (255, 215, 60), 46, life=0.95, vy=-90)
        if self.combo >= 3:

            self.add_text("COMBO x%d" % self.combo, hx, hy + 52, (130, 255, 190), 36, life=0.9, vy=-45)

        self.play("hit")
        _safe(lambda: _director.voice("catch"))
    def lose_heart(self, pos, label="놓쳤다!"):
        _h0 = self.hearts

        if self.hearts <= 0:

            return

        self.hearts -= 1

        self.heart_shake[self.hearts] = 0.5
        self.misses += 1

        self.combo = 0
        self.red_flash = 0.45

        self.shake(0.18, 6)
        self.add_text(label, pos[0], pos[1] - 30, (255, 90, 90), 48, life=0.9, vy=-70, outline=(60, 0, 0))
        self.play("heart" if self.hearts <= 0 else "miss")
        if self.hearts <= 0 and self.state == "play":

            self.state = "dying"
            self.dying_t = 0.0
        if self.hearts < _h0 and _director is not None and not _director.in_click:
            _safe(lambda: _director.voice("miss"))

    def shake(self, dur, power):

        self.shake_t = max(self.shake_t, dur)
        self.shake_pow = max(self.shake_pow, power)
    def add_text(self, txt, x, y, color, size, life=0.9, vy=-60.0, angle=0.0, pop=True, outline=(25, 20, 30)):

        self.texts.append(FloatText(txt, x, y, color, size, life, vy, angle, pop, outline))
    def burst(self, x, y):

        self.particles.append(Particle("ring", x, y, life=0.28, color=(255, 255, 255), size=120))
        self.particles.append(Particle("ring", x, y, life=0.36, color=(255, 220, 80), size=80))
        for i in range(12):

            self.particles.append(Particle("line", x, y, life=0.16, color=(255, 255, 220),                                           size=36, rot=i / 12 * 2 * math.pi + random.uniform(-0.1, 0.1)))
        for _ in range(14):
            a = random.uniform(0, 2 * math.pi)
            sp = random.uniform(220, 560)
            self.particles.append(Particle("star", x, y, math.cos(a) * sp, math.sin(a) * sp - 150, 1000,
                                           random.uniform(0.45, 0.8),
                                           random.choice([(255, 230, 80), (255, 255, 255), (255, 160, 50)]),
                                           random.uniform(8, 15), random.uniform(0, 6), random.uniform(-8, 8)))
        for _ in range(7):
            a = random.uniform(math.pi, 2 * math.pi)
            sp = random.uniform(100, 300)
            self.particles.append(Particle("sq", x, y + 20, math.cos(a) * sp, math.sin(a) * sp, 900,
                                           random.uniform(0.4, 0.7), (110, 70, 40), random.uniform(7, 12)))
    def dirt_puff(self, idx):

        cx, base, mw, _row = HOLES[idx]

        for _ in range(8):
            a = random.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = random.uniform(60, 200)

            self.particles.append(Particle("sq", cx + random.uniform(-mw * 0.2, mw * 0.2), base - 8,
                                           math.cos(a) * sp, math.sin(a) * sp, 700,
                                           random.uniform(0.35, 0.6),
                                           random.choice([(95, 62, 38), (70, 45, 28), (120, 85, 50)]),

                                           random.uniform(5, 9)))

             

    def spawn(self, d):

        occupied = {m.idx for m in self.moles}
        free = [i for i in range(len(HOLES)) if i not in occupied and i != self.last_hole]

        if not free:
            return
        idx = random.choice(free)

        self.last_hole = idx
        jitter = random.uniform(0.85, 1.15)

        m = Mole(idx, random.choice((1, 2)), d["rise"], d["stay"] * jitter, d["fall"])
        self.moles.append(m)

        self.dirt_puff(idx)

        if _snd_has_appear():
            _safe(_director.appear)
        else:
            self.play("pop")
    def stage_clear(self):
        reward = stage_reward(self.level + 1, self.reward_mult)               
        
        self.banner_reward = reward
        
        self.coins += reward
        
        if deposit_coins(self.coins - self.deposited):                                              
        
            self.deposited = self.coins
        
        self.level += 1
        self.best_level = max(self.best_level, self.level)
        self.hearts = MAX_HEARTS
        
        self.heart_pop = 0.6
        self.level_pop = 0.8
        self.banner_t = 0.0
        self.state = "banner"
        
        self.combo = 0
        for m in self.moles:
            m.retreat()
        
        self.shake(0.4, 8)
        if _snd_has("levelup"):
            _safe(_director.on_levelup)
        else:
            self.play("speedup")

    def start_next_stage(self):
        
        self.time_left = STAGE_TIME
        self.spawn_cd = 0.5
        
        self.state = "play"
        self.play("go")        
    def update(self, dt):
        self.clock_t += dt

        self.hammer.update(dt)

        if self.paused:
            return                     
        self.particles = [p for p in self.particles if p.update(dt)]
        self.texts = [t for t in self.texts if t.update(dt)]
        
        for i in range(MAX_HEARTS):
        
            if self.heart_shake[i] > 0:
        
                self.heart_shake[i] -= dt
        
        for attr in ("shake_t", "red_flash", "heart_pop", "level_pop", "score_bump"):
        
            v = getattr(self, attr)
        
            if v > 0:
                setattr(self, attr, max(0.0, v - dt))
        
        if self.shake_t <= 0:
            self.shake_pow = 0.0
                 
        
        if self.coin_disp < self.coins:
            self.coin_disp = min(self.coins, self.coin_disp + max(40 * dt, (self.coins - self.coin_disp) * 6 * dt))
                      

    
        th = self.theme()
        for i in range(4):
    
            self.tint_cur[i] = lerp(self.tint_cur[i], th["tint"][i], min(1.0, dt * 2.5))
        self.vig_cur = lerp(self.vig_cur, th["vig"], min(1.0, dt * 2.5))
        self.update_speed_lines(dt)


        if self.hitstop > 0:                             
            self.hitstop -= dt

            return


        st = self.state

        if st == "ready":

            self.ready_t += dt
            if self.ready_t > 0.9 and not self.ready_go:

                self.ready_go = True

                self.play("go")
            if self.ready_t > 1.7:

                self.state = "play"
                self.time_left = STAGE_TIME

        elif st in ("play", "dying", "banner"):
            if st == "play":
                self.time_left -= dt

                d = difficulty(self.level)
                self.spawn_cd -= dt

                if self.spawn_cd <= 0 and len(self.moles) < d["active"]:
                    self.spawn(d)
                    self.spawn_cd = d["gap"] * random.uniform(0.7, 1.3)

            for m in self.moles:
                ev = m.update(dt)
                if ev == "escaped" and self.state == "play":
                    cx, base, _mw, _row = HOLES[m.idx]

                    self.lose_heart((cx, base - 90))
            self.moles = [m for m in self.moles if m.state != "hidden"]
            if self.state == "play" and self.time_left <= 0:

                self.stage_clear()
            elif st == "banner":
                self.banner_t += dt

                if self.banner_t >= BANNER_TIME:

                    self.start_next_stage()
            elif st == "dying":

                self.dying_t += dt
                if self.dying_t > 1.0:
                    self.state = "gameover"
                    self.over_t = 0.0

                    self.play("gameover")
        elif st == "gameover":
            self.over_t += dt

            for m in self.moles:
                m.update(dt)
            self.moles = [m for m in self.moles if m.state != "hidden"]
    def update_speed_lines(self, dt):
        want = 0 if self.level < 1 else min(8 * self.level, 40)

        while len(self.speed_lines) < want:
            self.speed_lines.append([random.uniform(0, W), random.uniform(80, H - 40),
        
                                     random.uniform(80, 260), random.uniform(1100, 2200)])
        
        del self.speed_lines[want:]
        for l in self.speed_lines:
        
            l[0] -= l[3] * dt
        
            if l[0] + l[2] < 0:
        
                l[0] = W + random.uniform(0, 300)
        
                l[1] = random.uniform(80, H - 40)
                l[2] = random.uniform(80, 260)
                l[3] = random.uniform(1100, 2200)                                           
    def draw(self):
        w = self.world
        w.blit(self.bg, (0, 0))
        if self.speed_lines:
           
            self.fx.fill((0, 0, 0, 0))
           
            for x, y, ln, _sp in self.speed_lines:
           
                pygame.draw.line(self.fx, (255, 255, 255, 60), (x, y), (x + ln, y), 2)
            w.blit(self.fx, (0, 0))

        if self.state == "title":
           
            self.draw_title_moles(w)
        for m in sorted(self.moles, key=lambda m: HOLES[m.idx][1]):
           
            self.draw_mole(w, m)
        for p in self.particles:
            p.draw(w)
        for t in self.texts:
            t.draw(w)          
        
        if self.tint_cur[3] > 1:
        
            self.tint.fill((int(self.tint_cur[0]), int(self.tint_cur[1]), int(self.tint_cur[2]), int(self.tint_cur[3])))
        
            w.blit(self.tint, (0, 0))
        pulse = 1.0
        if self.level >= 3:
            pulse = 0.8 + 0.2 * math.sin(self.clock_t * 5)
        
        self.vig_black.set_alpha(int(255 * self.vig_cur * pulse))
        w.blit(self.vig_black, (0, 0))
        if self.red_flash > 0:
        
            self.vig_red.set_alpha(int(255 * clamp(self.red_flash / 0.45, 0, 1)))
            w.blit(self.vig_red, (0, 0))
        
            w.blit(self.vig_red, (0, 0))

        sx = sy = 0
        if self.shake_t > 0 and not self.paused:
            sx = int(random.uniform(-1, 1) * self.shake_pow)
        
            sy = int(random.uniform(-1, 1) * self.shake_pow)
        self.screen.fill((14, 40, 14))
        self.screen.blit(w, (sx, sy))


        if self.state != "title":

            self.draw_hud(self.screen)
            self.draw_bottom(self.screen)

        if self.state == "title":

            self.draw_title(self.screen)
        elif self.state == "ready":
            self.draw_ready(self.screen)

        elif self.state == "banner":
            self.draw_banner(self.screen)

        elif self.state == "gameover":
            self.draw_gameover(self.screen)

        if self.paused:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 150))

            self.screen.blit(ov, (0, 0))
            draw_text(self.screen, "일시정지", 100, (W // 2, H // 2 - 20), (255, 255, 255))

            draw_text(self.screen, "클릭 또는 P 키로 계속", 36, (W // 2, H // 2 + 60), (220, 220, 230))

        self.hammer.draw(self.screen, pygame.mouse.get_pos())
    def draw_mole(self, surf, m):
        cx, base, _mw, row = HOLES[m.idx]

        key = (3 if m.state == "hit" else m.char, row)

        spr = self.sprites[key]
        w, h = spr.get_size()

        off_x = 0.0
        sq = 1.0
        if m.state == "hit":
            k = min(m.t / HIT_STUN, 1.0)

            sq = 1.0 - 0.12 * math.sin(math.pi * min(m.t / 0.16, 1.0))
            off_x = math.sin(m.t * 60) * 7 * (1 - k)

            if m.flash > 0:
                spr = self.flash_sprites[key]
        if sq != 1.0:

            spr = pygame.transform.scale(spr, (int(w * (1 + (1 - sq) * 0.6)), max(1, int(h * sq))))
        sw, sh = spr.get_size()

        top = base - m.p * h + (h - sh) + m.bob
        surf.set_clip(pygame.Rect(0, 0, W, int(base)))

        surf.blit(spr, (int(cx - sw / 2 + off_x), int(top)))
        surf.set_clip(None)


    def draw_title_moles(self, surf):
        for i, (idx, ch) in enumerate(((3, 1), (5, 2), (7, 1))):
            cx, base, _mw, row = HOLES[idx]

            spr = self.sprites[(ch, row)]

            h = spr.get_height()
            bob = (math.sin(self.clock_t * 3 + i * 2) * 0.5 + 0.5)
            surf.set_clip(pygame.Rect(0, 0, W, int(base)))

            surf.blit(spr, (int(cx - spr.get_width() / 2), int(base - h * (0.55 + 0.4 * bob))))
            surf.set_clip(None)              
    def draw_hud(self, surf):
        th = self.theme()
        surf.blit(self.panel_top, (0, 0))

        pygame.draw.rect(surf, th["hud"], (0, 74, W, 4))            
        for i in range(MAX_HEARTS):
            cx, cy = 48 + i * 52, 38

            if self.heart_shake[i] > 0:
                cx += int(math.sin(self.heart_shake[i] * 70) * 5)

            pulse = 1.0
            if self.heart_pop > 0 and i < self.hearts:
                pulse = 1.0 + 0.3 * math.sin(math.pi * (1 - self.heart_pop / 0.6))
            draw_heart(surf, cx, cy, 36, i < self.hearts, pulse)            
        
        pill = pygame.Rect(196, 16, 150, 46)
        pop = 1.0 + (0.18 * math.sin(math.pi * (1 - self.level_pop / 0.8)) if self.level_pop > 0 else 0.0)
        
        pygame.draw.rect(surf, (15, 15, 25), pill.inflate(6, 6), border_radius=22)
        pygame.draw.rect(surf, th["hud"], pill, border_radius=20)
        pygame.draw.rect(surf, lerp_color(th["hud"], (255, 255, 255), 0.35),
                         (pill.x + 6, pill.y + 4, pill.w - 12, 12), border_radius=8)
        
        draw_text(surf, "LEVEL %d" % (self.level + 1), 30, pill.center, (255, 255, 255), scale=pop, ow=2)                             
        self.draw_timer(surf)
        box = pygame.Rect(W - 290, 16, 266, 46)
 
        pygame.draw.rect(surf, (15, 15, 25), box.inflate(6, 6), border_radius=22)
 
        pygame.draw.rect(surf, (45, 40, 25), box, border_radius=20)
 
        draw_coin(surf, box.x + 26, box.centery, 17)
        draw_text(surf, "{:,}".format(int(self.coin_disp)), 34, (box.right - 18, box.centery),
                  (255, 226, 110), anchor="midright", ow=2)


    def draw_timer(self, surf):

        x, y, w, h = 410, 22, 370, 32
        if self.state in ("ready", "title"):
            frac = 1.0

        elif self.state == "banner":

            frac = clamp((self.banner_t - 1.0) / 1.2, 0, 1)                             
        else:

            frac = clamp(self.time_left / STAGE_TIME, 0, 1)
        pygame.draw.rect(surf, (12, 12, 20), (x - 5, y - 5, w + 10, h + 10), border_radius=17)

        pygame.draw.rect(surf, (48, 50, 64), (x, y, w, h), border_radius=14)

        if frac < 0.5:
            col = lerp_color((250, 70, 60), (250, 215, 50), frac / 0.5)

        else:
            col = lerp_color((250, 215, 50), (80, 220, 90), (frac - 0.5) / 0.5)

        fw = int(w * frac)
        if fw > 6:
            pygame.draw.rect(surf, col, (x, y, fw, h), border_radius=14)

            pygame.draw.rect(surf, lerp_color(col, (255, 255, 255), 0.5),
                             (x + 6, y + 4, max(0, fw - 12), h // 3), border_radius=6)

        for i in range(1, 4):
            pygame.draw.line(surf, (20, 20, 30), (x + w * i // 4, y + 3), (x + w * i // 4, y + h - 3), 2)

        if frac < 0.25 and self.state == "play" and int(self.clock_t * 8) % 2 == 0:
            pygame.draw.rect(surf, (255, 80, 80), (x - 5, y - 5, w + 10, h + 10), 3, border_radius=17)

        draw_clock(surf, x - 34, y + h // 2, 17, self.clock_t)

    def draw_bottom(self, surf):

        y0 = H - 40


        surf.blit(self.panel_bot, (0, y0))

        pygame.draw.rect(surf, self.theme()["hud"], (0, y0, W, 3))

        cy = y0 + 21

        bump = 1.0 + (0.25 * math.sin(math.pi * (1 - self.score_bump / 0.25)) if self.score_bump > 0 else 0.0)

        draw_text(surf, "SCORE", 22, (24, cy), (170, 180, 200), anchor="midleft", ow=2)

        draw_text(surf, "{:,}".format(self.score), 28, (112, cy), (255, 255, 255), anchor="midleft", ow=2, scale=bump)

        total = self.hits + self.misses

        acc = int(100 * self.hits / total) if total else 100

        draw_text(surf, "HIT %d   MISS %d   정확도 %d%%" % (self.hits, self.misses, acc), 22, (300, cy),

                  (200, 210, 225), anchor="midleft", ow=2)
        if self.combo >= 2:
            cs = 1.0 + 0.08 * math.sin(self.clock_t * 14)
            draw_text(surf, "COMBO x%d" % self.combo, 28, (W // 2 + 150, cy), (130, 255, 190), ow=2, scale=cs)

        reward = stage_reward(self.level + 1, self.reward_mult)               
        draw_text(surf, "구간 클리어 보상", 22, (W - 150, cy), (170, 180, 200), anchor="midright", ow=2)
        draw_coin(surf, W - 128, cy, 12)
        draw_text(surf, "+%d" % reward, 26, (W - 24, cy), (255, 226, 110), anchor="midright", ow=2)


                  
    def dim(self, surf, a):

        self.fx.fill((0, 0, 0, a))
        surf.blit(self.fx, (0, 0))

    def draw_title(self, surf):

        self.dim(surf, 110)
        bob = math.sin(self.clock_t * 3) * 8

        draw_text(surf, "최웅 잡기!", 130, (W // 2, 190 + bob), (255, 236, 80), outline=(120, 40, 20), ow=6)
        draw_text(surf, "WHACK  A  MOLE", 40, (W // 2, 285), (255, 255, 255), outline=(30, 80, 30), ow=3)

        lines = ["땅굴에서 튀어나오는 최웅을 망치로 잡아라!"]
        for i, t in enumerate(lines):

            draw_text(surf, t, 30, (W // 2, 360 + i * 42), (240, 245, 250), ow=2)
        if int(self.clock_t * 2) % 2 == 0:

            draw_text(surf, "클릭해서 시작!", 58, (W // 2, 560), (255, 255, 255), outline=(20, 90, 40), ow=4)
        draw_text(surf, "P 일시정지  ·  F11 전체화면  ·  ESC 종료", 22, (W // 2, H - 26), (200, 210, 220), ow=2)



    def draw_ready(self, surf):

        self.dim(surf, 70)

        if self.ready_t < 0.9:

            k = self.ready_t / 0.9
            draw_text(surf, "READY?", 140, (W // 2, H // 2), (255, 255, 255), outline=(40, 80, 160), ow=6,
                      scale=ease_out_back(min(k * 3, 1)))
        else:

            k = (self.ready_t - 0.9) / 0.8
            draw_text(surf, "START!!", 160, (W // 2, H // 2), (255, 230, 60), outline=(180, 40, 20), ow=7,

                      scale=ease_out_back(min(k * 3, 1)) * (1 + 0.15 * k), alpha=255 * (1 - clamp(k - 0.6, 0, 1) / 0.4))

    def draw_banner(self, surf):

        t = self.banner_t
        a = int(150 * min(t / 0.2, 1.0) * (1 - clamp((t - (BANNER_TIME - 0.35)) / 0.35, 0, 1)))
        self.fx.fill((0, 0, 0, a))

        cx, cy = W // 2, 300
                 

        rays = 14
        for i in range(rays):
            a0 = t * 0.9 + i * 2 * math.pi / rays

            a1 = a0 + math.pi / rays * 0.8
            pts = [(cx, cy), (cx + math.cos(a0) * 1100, cy + math.sin(a0) * 1100),

                   (cx + math.cos(a1) * 1100, cy + math.sin(a1) * 1100)]
            pygame.draw.polygon(self.fx, (255, 220, 90, int(55 * min(t / 0.3, 1.0))), pts)

        surf.blit(self.fx, (0, 0))
        sc = ease_out_back(min(t / 0.45, 1.0), 1.8) * (1 + 0.04 * math.sin(t * 14))
        col = (255, 235, 60) if int(t / 0.12) % 2 == 0 else (255, 150, 40)

        draw_text(surf, "스피드 업!!", 170, (cx, cy), col, outline=(150, 20, 20), ow=8,

                  scale=max(0.05, sc), angle=math.sin(t * 10) * 2)

        if t > 0.5:
            k = ease_out_back(min((t - 0.5) / 0.35, 1.0))

            th = self.theme()
            draw_text(surf, "LEVEL %d" % (self.level + 1), 84, (cx, 465), (255, 255, 255),

                      outline=th["hud"], ow=6, scale=max(0.05, k))

            draw_text(surf, th["name"], 38, (cx, 530), lerp_color(th["hud"], (255, 255, 255), 0.5), ow=3,
                      alpha=255 * clamp((t - 0.7) / 0.3, 0, 1))

        if t > 0.9:
            k = ease_out_back(min((t - 0.9) / 0.35, 1.0))

            r = pygame.Rect(0, 0, 440, 62)

            r.center = (cx, 610)
            pygame.draw.rect(surf, (20, 18, 10), r.inflate(8, 8), border_radius=30)
            pygame.draw.rect(surf, (60, 48, 16), r, border_radius=28)

            draw_coin(surf, r.x + 40, r.centery, 21)
            draw_text(surf, "구간 클리어 보너스  +%d" % self.banner_reward, 32, (r.x + 72, r.centery),
                      (255, 226, 110), anchor="midleft", ow=2, scale=max(0.05, k))


    def draw_gameover(self, surf):
        self.dim(surf, min(170, int(self.over_t * 400)))
        k = ease_out_back(min(self.over_t / 0.5, 1.0))

        draw_text(surf, "GAME OVER", 150, (W // 2, 180), (255, 80, 80), outline=(70, 0, 0), ow=7, scale=max(0.05, k))
        if self.over_t > 0.35:
            total = self.hits + self.misses

            acc = int(100 * self.hits / total) if total else 0
            rows = [("도달 레벨", "LEVEL %d" % (self.level + 1)),

                    ("획득 코인", "{:,}".format(self.coins)),
                    ("점수", "{:,}".format(self.score)),
                    ("잡은 두더지", "%d 마리  (정확도 %d%%)" % (self.hits, acc)),

                    ("최고 콤보", "x%d" % self.best_combo)]
            for i, (a, b) in enumerate(rows):

                y = 300 + i * 54
                draw_text(surf, a, 34, (W // 2 - 40, y), (190, 200, 215), anchor="midright", ow=2)
                draw_text(surf, b, 38, (W // 2 + 10, y), (255, 240, 150), anchor="midleft", ow=3)

        if self.over_t > 0.8 and int(self.clock_t * 2) % 2 == 0:
            draw_text(surf, "클릭 / R 키로 다시 도전!", 46, (W // 2, 660), (255, 255, 255), outline=(20, 90, 40), ow=4)


                                                                                                                                
INTRO_ENABLED = True                                                      
INTRO_WHITE = (255, 255, 255)

INTRO_GOLD = (255, 226, 110)



INTRO_YELLOW = (255, 236, 80)
INTRO_OUTLINE = (25, 20, 30)


                                                                    

INTRO_CAMPUS_FILE = "kangpas.png"                                          
INTRO_TIME_LIMIT = 20                                                                  
INTRO_COUNTDOWN_DUR = 6.0                                                                         

INTRO_CD_START = 2.2                                             
INTRO_ENTRANCE = (470, 640, 112, 32)                                              

INTRO_PEEKS = (4.6, 5.3, 6.0)                                           
def find_campus_image():

    for folder in (ASSET_DIR, BASE_DIR):
        p = os.path.join(folder, INTRO_CAMPUS_FILE)

        if os.path.isfile(p):
            return p
    return None




class _IntroFxHost:
    def __init__(self):

        self.particles = []


def sparkle_points(cx, cy, r):
    q = r * 0.26
    return [(cx, cy - r), (cx + q, cy - q), (cx + r, cy), (cx + q, cy + q),

            (cx, cy + r), (cx - q, cy + q), (cx - r, cy), (cx - q, cy - q)]
class IntroCutscene:
                                                                                  

    DUR = [7.6, 9.2, 7.6, INTRO_CD_START + INTRO_COUNTDOWN_DUR + 0.8, 8.6]                 

    FADE_IN = [1.3, 0.5, 0.5, 0.5, 0.5]                      

    FADE_OUT = [0.45, 0.45, 0.45, 0.45, 0.0]                                           

    def __init__(self, screen, game):

        self.screen = screen
        self.game = game

        self.world = pygame.Surface((W, H))
        self.fx = pygame.Surface((W, H), pygame.SRCALPHA)

        self.hud_tmp = pygame.Surface((W, H), pygame.SRCALPHA)
        self.host = _IntroFxHost()

        self.demo_hammer = copy.copy(game.hammer)                                           
        self.skip_rect = pygame.Rect(W - 150, 14, 136, 40)

        self.btn_rect = pygame.Rect(0, 0, 480, 100)
        self.btn_rect.center = (W // 2, 450)

        self.btn_surf = {}
        self.done = False

        self.goto = None
        self.shake_t = 0.0

        self.shake_pow = 0.0
        self.flash = 0.0

        self.load_images()

        self.begin_scene(0)
    def load_images(self):
                                                                
        self.campus = None
    
     
      
        path = find_campus_image()
       
        if path:
       
            try:
       
                img = pygame.image.load(path).convert()
                iw, ih = img.get_size()
       
                sc = max(W / iw, H / ih) * 1.3
                self.campus = pygame.transform.smoothscale(img, (int(iw * sc), int(ih * sc)))
       
            except pygame.error as e:
                print("[인트로] kangpas.png 를 읽지 못했습니다:", e)
       
        if self.campus is None:                                                 
            print("[인트로] assets/%s 를 찾지 못해 임시 배경을 사용합니다." % INTRO_CAMPUS_FILE)
            cw, ch = int(W * 1.3), int(H * 1.3)
            self.campus = pygame.Surface((cw, ch))
            for y in range(ch):
                if y < ch * 0.72:
                    c = lerp_color((150, 200, 240), (235, 240, 225), y / (ch * 0.72))
                else:
                    c = (92, 96, 110)
                pygame.draw.line(self.campus, c, (0, y), (cw, y))
                                                              
        self.prof = {}
        for i in (1, 2, 3):
            img = pygame.image.load(os.path.join(ASSET_DIR, "char%d.png" % i)).convert_alpha()
            
            w = 230
            self.prof[i] = pygame.transform.smoothscale(img, (w, int(w * img.get_height() / img.get_width())))                                                     
        ham = pygame.image.load(os.path.join(ASSET_DIR, "hammer.png")).convert_alpha()
        hw = 92
        hh = int(ham.get_height() * hw / ham.get_width())
        ham = pygame.transform.smoothscale(ham, (hw, hh))
        self.stu_hammer = {1: ham, -1: pygame.transform.flip(ham, True, False)}                       
        self.stu_hammer_grip = {1: (hw * 15 / 395.0, hh * 400 / 414.0), -1: (hw * 380 / 395.0, hh * 400 / 414.0)}
                                         
        rnd = random.Random(7)
        self.ent_lumps = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0.85, 1.05), rnd.uniform(5, 10)) for _ in range(16)]
    def begin_scene(self, idx):
        self.scene = idx

        self.t = 0.0
        
        self.goto = None
        self.fired = set()
        self.host.particles = []
        
        self.texts = []
        self.moles = []
        self.sparkles = []
        self.speed_lines = []
        
        self.freeze = 0.0
        self.s = {}
        s = self.s
        
        if idx == 0:
            s["story"] = self.make_story([
                ("어느 날, 이공관에 이상한 소문이 돌기 시작했다.", 34, INTRO_WHITE, 1.4),
                ("“교수님을 잡으면 소원이 이루어진대.”", 44, INTRO_YELLOW, 3.3, (120, 40, 20)),
                ("처음에는 아무도 믿지 않았지만,", 34, INTRO_WHITE, 5.3),
            ], cy=290)
            s["students"] = [dict(x=190, y=676, s=1.35, face=1, at=2.2, txt="...?"),
                             dict(x=470, y=694, s=1.5, face=-1, at=3.6, txt="!?"),
                             dict(x=880, y=678, s=1.35, face=-1, at=4.8, txt="수군수군")]
        elif idx == 1:
        
            s["story"] = self.make_story([
                ("어느 날 한 학생이 우연히 교수님을 붙잡았고", 32, INTRO_WHITE, 0.8),
                ("정말로 소원이 이루어졌다는 이야기가 퍼지기 시작했다.", 32, INTRO_GOLD, 3.6),
                ("소문을 들은 학생들은 너도나도 교수님을 찾아 나선다.", 32, INTRO_WHITE, 6.0),
        
            ], top=30)
        
            s["sp"] = 0.0
        elif idx == 2:
            s["story"] = self.make_story([
                ("그런데 학생들이 자신을 잡으러 온다는 사실을 알아챈 교수님은", 32, INTRO_WHITE, 0.8),
                ("갑자기 땅굴로 도망치기 시작한다.", 32, INTRO_GOLD, 2.6),
                ("교수님은 모습을 숨기며 계속해서 숨는다.", 32, INTRO_WHITE, 4.9),
        
            ], top=30)
        
        elif idx == 3:
        
            s["story"] = self.make_story([
        
                ("학생들에게 주어진 시간은 단 %d초." % INTRO_TIME_LIMIT, 36, INTRO_WHITE, 0.6),             
        
                ("교수님을 잡을 때마다 소원을 이룰 수 있는 기회가 하나씩 쌓인다.", 30, INTRO_GOLD, 3.0),
            ], top=26)
            s["hits"] = [(3.3, 3, 1), (4.4, 5, 2), (5.5, 8, 1)]                           
            s["hfrom"] = s["hto"] = (W // 2, 560)
        
            s["hstart"] = 0.0
        
            s["stars"] = 0
            s["last_n"] = INTRO_TIME_LIMIT                                          
        
        elif idx == 4:
            s["story"] = self.make_story([
                ("하지만 시간이 지날수록 교수님은 더욱 빠르게 움직이기 시작한다.", 32, INTRO_WHITE, 0.6),
        
                ("과연 학생들은 제한 시간 안에 교수님을 잡고", 32, INTRO_WHITE, 4.6),
                ("자신의 소원을 이룰 수 있을까?", 32, INTRO_GOLD, 5.4),
            ], top=30)
        
            s["spawn_cd"] = 0.4
            s["last"] = -1
        else:
        
            s["outro"] = None
        _safe(lambda: _director.intro_scene(idx))
                                     
    def once(self, key, at):
        if self.goto is None and self.t >= at and key not in self.fired:

            self.fired.add(key)

            return True
        return False


    def shake(self, dur, power):
        self.shake_t = max(self.shake_t, dur)

        self.shake_pow = max(self.shake_pow, power)


    def add_text(self, txt, x, y, color, size, life=0.9, vy=-60.0, angle=0.0, pop=True, outline=INTRO_OUTLINE):

        self.texts.append(FloatText(txt, x, y, color, size, life, vy, angle, pop, outline))


    def sparkle(self, x, y, r=None, life=None):
        self.sparkles.append([x, y, 0.0, life or random.uniform(0.5, 0.9), r or random.uniform(9, 20)])

    def make_story(self, items, top=None, cy=None, maxw=940):

        rows, y = [], 0
        for it in items:
 
 
            txt, size, color, at = it[:4]
            outline = it[4] if len(it) > 4 else INTRO_OUTLINE
            while size > 22 and get_font(size).size(txt)[0] > maxw:
                size -= 2
            h = get_font(size).get_linesize()
 
            rows.append(dict(txt=txt, size=size, color=color, at=at, outline=outline, y=y, h=h))
 
            y += h + 8
        inner_h = y - 8
 
        pw = max(get_font(r["size"]).size(r["txt"])[0] for r in rows) + 90
        ph = inner_h + 48
        if top is None:
            top = cy - ph // 2
 
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 12, 26, 190), panel.get_rect(), border_radius=26)
        pygame.draw.rect(panel, (255, 255, 255, 70), panel.get_rect(), 3, border_radius=26)
 
        return dict(rows=rows, rect=pygame.Rect(W // 2 - pw // 2, top, pw, ph), panel=panel,
                    inner_top=top + 24, first=min(r["at"] for r in rows))

 
    def draw_story(self, surf, st, t):
        a0 = clamp((t - st["first"] + 0.15) / 0.35, 0, 1)
 
        if a0 <= 0:
            return
 
        st["panel"].set_alpha(int(255 * a0))
        surf.blit(st["panel"], st["rect"])
        for r in st["rows"]:
            k = clamp((t - r["at"]) / 0.45, 0, 1)
 
            if k <= 0:
                continue
 
            e = ease_out_cubic(k)
            draw_text(surf, r["txt"], r["size"], (W // 2, st["inner_top"] + r["y"] + r["h"] // 2 + (1 - e) * 18),
 
                      r["color"], outline=r["outline"], ow=3, alpha=255 * k)

 
    def draw_campus(self, surf, z, fx=0.5, fy=0.5):
        cw, ch = self.campus.get_size()
        rw = cw / z
        rh = rw * H / W
  
        if rh > ch:
  
            rh = ch
            rw = rh * W / H
  
        rx, ry = (cw - rw) * fx, (ch - rh) * fy
  
        sub = self.campus.subsurface(pygame.Rect(int(rx), int(ry), int(rw), int(rh)))
        surf.blit(pygame.transform.smoothscale(sub, (W, H)), (0, 0))


  
    def zoom_surface(self, surf, z, fx, fy):
  
        if z <= 1.002:
  
            return
  
        rw, rh = W / z, H / z
  
        rx = clamp(fx * (1 - 1 / z), 0, W - rw)
        ry = clamp(fy * (1 - 1 / z), 0, H - rh)
  
        sub = surf.subsurface(pygame.Rect(int(rx), int(ry), int(rw), int(rh))).copy()
        surf.blit(pygame.transform.smoothscale(sub, (W, H)), (0, 0))

    def dust(self, x, y, n=8, spread=60):
        for _ in range(n):
  
            a = random.uniform(math.pi * 1.05, math.pi * 1.95)
            sp = random.uniform(60, 220)
            self.host.particles.append(Particle(
                "sq", x + random.uniform(-spread, spread), y, math.cos(a) * sp, math.sin(a) * sp, 700,
                random.uniform(0.35, 0.65), random.choice([(150, 130, 100), (120, 100, 78), (190, 175, 150)]),
  
                random.uniform(6, 12)))


    def entrance_back(self, surf, k):
        if k <= 0:
            return
        cx, cy, rx, ry = INTRO_ENTRANCE
        rx, ry = rx * k, ry * k
        ox, oy = rx + 18 * k, ry + 11 * k
        pygame.draw.ellipse(surf, (58, 60, 70), pygame.Rect(int(cx - ox - 10), int(cy - oy + 2), int(2 * ox + 20), int(2 * oy + 14)))

        pygame.draw.ellipse(surf, (40, 26, 18), pygame.Rect(int(cx - ox - 3), int(cy - oy - 3), int(2 * ox + 6), int(2 * oy + 6)))
        pygame.draw.ellipse(surf, (122, 86, 54), pygame.Rect(int(cx - ox), int(cy - oy), int(2 * ox), int(2 * oy)))

        for a, kk, r in self.ent_lumps:
            pygame.draw.circle(surf, (98, 68, 42), (int(cx + math.cos(a) * (ox - 6) * kk), int(cy + math.sin(a) * (oy - 4) * kk)),

                               max(2, int(r * k)))
        pygame.draw.ellipse(surf, (26, 15, 11), pygame.Rect(int(cx - rx), int(cy - ry), int(2 * rx), int(2 * ry)))
        pygame.draw.ellipse(surf, (46, 28, 20), pygame.Rect(int(cx - rx * 0.8), int(cy - ry * 0.95), int(1.6 * rx), int(1.1 * ry)))

    def entrance_front(self, surf, k):
        if k <= 0:
            return
        cx, cy, rx, ry = INTRO_ENTRANCE
        rx, ry = rx * k, ry * k
        ox, oy = rx + 18 * k, ry + 11 * k
        n = 20
        inner = [(cx + rx * math.cos(math.pi * i / n), cy + ry * math.sin(math.pi * i / n)) for i in range(n + 1)]
        outer = [(cx + ox * math.cos(math.pi * i / n), cy + oy * math.sin(math.pi * i / n)) for i in range(n + 1)]
        pygame.draw.polygon(surf, (26, 15, 11), inner)                                                   

        pygame.draw.polygon(surf, (122, 86, 54), outer + inner[::-1])                             

        pygame.draw.lines(surf, (40, 26, 18), False, outer, 3)
        pygame.draw.lines(surf, (160, 120, 78), False, [(x, y - 4) for x, y in outer[2:-2]], 2)


    def ring_arc(self, surf, cx, cy, r, th, frac, col):

        if frac <= 0.001:
            return
        if frac >= 0.999:

            pygame.draw.circle(surf, col, (cx, cy), r, th)

            return
        n = max(4, int(90 * frac))

        a0 = -math.pi / 2

        outer = [(cx + math.cos(a0 + 2 * math.pi * frac * i / n) * r, cy + math.sin(a0 + 2 * math.pi * frac * i / n) * r)
                 for i in range(n + 1)]
        inner = [(cx + math.cos(a0 + 2 * math.pi * frac * i / n) * (r - th), cy + math.sin(a0 + 2 * math.pi * frac * i / n) * (r - th))

                 for i in range(n, -1, -1)]

        pygame.draw.polygon(surf, col, outer + inner)



    def timer_color(self, frac):

        if frac < 0.5:
            return lerp_color((250, 70, 60), (250, 215, 50), frac / 0.5)
        return lerp_color((250, 215, 50), (80, 220, 90), (frac - 0.5) / 0.5)

    def vignette(self, surf, k, red=False):
        v = self.game.vig_red if red else self.game.vig_black
        v.set_alpha(int(255 * clamp(k, 0, 1)))

        surf.blit(v, (0, 0))


    def tint(self, surf, color, a):

        if a > 0:

            self.fx.fill((color[0], color[1], color[2], int(a)))
            surf.blit(self.fx, (0, 0))


    def draw_fx(self, surf):
        for p in self.host.particles:

            p.draw(surf)
        for sp in self.sparkles:
            k = sp[2] / sp[3]

            r = sp[4] * math.sin(math.pi * clamp(k, 0, 1))
            if r > 1:
                pygame.draw.polygon(surf, (255, 250, 200), sparkle_points(sp[0], sp[1] - sp[2] * 25, r))

                pygame.draw.polygon(surf, (255, 215, 80), sparkle_points(sp[0], sp[1] - sp[2] * 25, r * 0.55))

        for x in self.texts:
            x.draw(surf)


    def draw_student(self, surf, x, y, s=1.0, bob=0.0, run=0.0, reach=0.0, face=1, col=(24, 26, 46), hammer=False):
        sh = pygame.Surface((int(80 * s), int(18 * s)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 70), sh.get_rect())
        surf.blit(sh, (int(x - sh.get_width() / 2), int(y - sh.get_height() / 2)))

        sw = math.sin(run) * 12 * s if run else 0.0
        hop = abs(math.sin(run)) * 6 * s if run else 0.0

        yb = y - hop + bob
        for side in (-1, 1):                                        

            pygame.draw.line(surf, col, (int(x + side * 6 * s), int(yb - 26 * s)),
                             (int(x + side * 8 * s + sw * side), int(y)), max(2, int(9 * s)))

        pygame.draw.rect(surf, col, (int(x - face * 21 * s - 6 * s), int(yb - 62 * s), int(13 * s), int(28 * s)),
                         border_radius=int(5 * s))                 

        pygame.draw.rect(surf, col, (int(x - 15 * s), int(yb - 66 * s), int(30 * s), int(42 * s)),
                         border_radius=int(11 * s))                
        ax, ay = x + face * (16 + reach * 30) * s, yb - 58 * s - reach * 16 * s
        pygame.draw.line(surf, col, (int(x), int(yb - 58 * s)), (int(ax), int(ay)), max(2, int(8 * s)))      

        pygame.draw.circle(surf, col, (int(ax), int(ay)), max(2, int(5 * s)))
        if hammer:                                                                               
            ang = face * (-14 - math.sin(run) * 10)
            img, (gx, gy) = self.stu_hammer[face], self.stu_hammer_grip[face]
            k = 0.62 * s

            w, h = img.get_size()

            ox, oy = rotvec(ang, (gx - w / 2.0) * k, (gy - h / 2.0) * k)

            rot = pygame.transform.rotozoom(img, ang, k)
            surf.blit(rot, rot.get_rect(center=(int(ax - ox), int(ay - oy))))
        pygame.draw.circle(surf, col, (int(x + face * 2 * s), int(yb - 82 * s)), int(17 * s))                    

        for dx in (7, 15):                                                         
            pygame.draw.circle(surf, (235, 238, 255), (int(x + face * dx * s), int(yb - 84 * s)), max(1, int(2.4 * s)))
    def draw_bubble(self, surf, x, y, txt, size=34, k=1.0, tail=1):


        if k <= 0:



            return



        ts = text_surf(txt, size, (40, 40, 70), (255, 255, 255), 0)
        tw, th = ts.get_size()

        pw, ph = tw + 36, th + 16

        bub = pygame.Surface((pw + 12, ph + 40), pygame.SRCALPHA)
        r = pygame.Rect(6, 6, pw, ph)
        tx = r.centerx + tail * 12

        tip = (tx + tail * 6, r.bottom + 22)
        pygame.draw.polygon(bub, (30, 30, 50), [(tx - 14, r.bottom - 2), (tx + 14, r.bottom - 2), (tip[0], tip[1] + 4)])
        pygame.draw.rect(bub, (30, 30, 50), r.inflate(6, 6), border_radius=ph // 2)

        pygame.draw.rect(bub, (255, 255, 255), r, border_radius=ph // 2)
        pygame.draw.polygon(bub, (255, 255, 255), [(tx - 10, r.bottom - 3), (tx + 10, r.bottom - 3), (tip[0], tip[1] - 2)])
        bub.blit(ts, ts.get_rect(center=r.center))
        if abs(k - 1.0) > 0.01:

            bub = pygame.transform.rotozoom(bub, 0, max(0.05, k))
        bub.set_alpha(int(255 * clamp(k * 1.5, 0, 1)))
        surf.blit(bub, (int(x - tip[0] * max(0.05, k)), int(y - tip[1] * max(0.05, k))))

    def draw_prof(self, surf, ch, cx, bottom, width, p=1.0, off_x=0.0, angle=0.0):


        img = self.prof[ch]
        iw, ih = img.get_size()
        h = int(ih * width / iw)
        spr = img if int(width) == iw else pygame.transform.smoothscale(img, (int(width), h))
        if angle:

            spr = pygame.transform.rotozoom(spr, angle, 1.0)

            surf.blit(spr, spr.get_rect(center=(int(cx + off_x), int(bottom - p * h / 2))))

        else:
            surf.blit(spr, (int(cx - spr.get_width() / 2 + off_x), int(bottom - p * h)))


    def new_mole(self, idx, ch, rise=0.3, stay=1e9, fall=0.2, puff=True):

        m = Mole(idx, ch, rise, stay, fall)
        self.moles.append(m)

        if puff:
            Game.dirt_puff(self.host, idx)

            self.game.play("pop")
        return m

    def draw_moles(self, surf):
        for m in sorted(self.moles, key=lambda m: HOLES[m.idx][1]):

            Game.draw_mole(self.game, surf, m)


    def update_moles(self, dt):

        for m in self.moles:
            m.update(dt)

        self.moles = [m for m in self.moles if m.state != "hidden"]

    def update_speed_lines(self, dt, want):

        while len(self.speed_lines) < want:
            self.speed_lines.append([random.uniform(0, W), random.uniform(230, H - 40),
                                     random.uniform(80, 260), random.uniform(1100, 2200)])

        del self.speed_lines[want:]
        for l in self.speed_lines:

            l[0] -= l[3] * dt
            if l[0] + l[2] < 0:

                l[0] = W + random.uniform(0, 300)
                l[1] = random.uniform(230, H - 40)

                l[2] = random.uniform(80, 260)
                l[3] = random.uniform(1100, 2200)

    def draw_speed_lines(self, surf):
        if not self.speed_lines:
            return

        self.fx.fill((0, 0, 0, 0))
        for x, y, ln, _sp in self.speed_lines:

            pygame.draw.line(self.fx, (255, 255, 255, 70), (x, y), (x + ln, y), 2)

        surf.blit(self.fx, (0, 0))

                                          
    def handle(self, e):


        if e.type == pygame.QUIT:
            return False

        if e.type == pygame.KEYDOWN:

            if e.key == pygame.K_ESCAPE:
                return False
            if e.key == pygame.K_F11:
                pygame.display.toggle_fullscreen()

            elif e.key in (pygame.K_SPACE, pygame.K_RETURN):
                if self.scene < 5:

                    self.advance(False)
                else:
                    self.press_start()

        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.game.hammer.swing()
            self.game.play("swing")

            if self.scene < 5:
                self.advance(self.skip_rect.collidepoint(e.pos))
            elif self.btn_rect.collidepoint(e.pos):

                self.press_start(e.pos)
        return True


    def advance(self, to_final):

        if self.goto is not None and not to_final:
            return

        if self.t < 0.5 and not to_final:

            return

        self.goto = 5 if to_final else self.scene + 1
        self.t = max(self.t, self.DUR[self.scene] - self.FADE_OUT[self.scene])

    def press_start(self, pos=None):


        if self.scene != 5 or self.s["outro"] is not None or self.t < 1.0:
            return
        self.s["outro"] = 0.0

        self.game.play("hit")
        x, y = pos if pos else self.btn_rect.center

        Game.burst(self.host, x, y)
        self.shake(0.2, 8)

        for m in self.moles:
            m.retreat()

                                            
    def update(self, dt):
        self.t += dt
        g = self.game

        g.hammer.update(dt)

        self.demo_hammer.update(dt)

        if self.shake_t > 0:

            self.shake_t -= dt
            if self.shake_t <= 0:
                self.shake_pow = 0.0
        if self.flash > 0:

            self.flash -= dt
        if self.freeze > 0:                                                      

            self.freeze -= dt
        else:
            self.host.particles = [p for p in self.host.particles if p.update(dt)]

            self.texts = [x for x in self.texts if x.update(dt)]
            for sp in self.sparkles:
                sp[2] += dt
            self.sparkles = [sp for sp in self.sparkles if sp[2] < sp[3]]

            if self.goto is None:

                (self.update_scene_1, self.update_scene_2, self.update_scene_3,

                 self.update_scene_4, self.update_scene_5, self.update_final_scene)[self.scene](dt)
               

        if self.scene < 5 and self.t >= self.DUR[self.scene]:
            nxt = self.goto if self.goto is not None else self.scene + 1

            self.begin_scene(nxt)
            if nxt == 5:
                self.flash = 0.35                                            

        elif self.scene == 5 and self.s["outro"] is not None:
            self.s["outro"] += dt
            if self.s["outro"] >= 0.9:

                self.done = True


    def update_scene_1(self, dt):

        for i, st in enumerate(self.s["students"]):
            if self.once(("bubble", i), st["at"]):
                g = self.game

                g.play("pop")


    def update_scene_2(self, dt):
        s, t = self.s, self.t

        if self.once("bub", 1.5):
            self.game.play("pop")

        if self.once("catch", 2.7):                                       
            Game.burst(self.host, 705, 600)
            self.add_text("얍!", 650, 500, (255, 240, 70), 80, life=0.9, vy=-40, angle=8, outline=(150, 30, 20))
            self.shake(0.3, 9)
            self.game.play("hit")
        if self.once("wish", 3.6):                                              
            self.game.play("coin")

        if 3.6 <= t < 5.8:
            s["sp"] -= dt
            if s["sp"] <= 0:
                s["sp"] = 0.07

                a = random.uniform(0, 2 * math.pi)
                d = random.uniform(40, 120)
                self.sparkle(645 + math.cos(a) * d, 520 + math.sin(a) * d * 0.7)


        if self.once("go", 6.0):
            self.game.play("go")



    def s3_dash(self, t):


        u = clamp((t - 2.7) / 0.75, 0, 1)

        e = 0.6 * u + 0.4 * u * u
        return lerp(950, INTRO_ENTRANCE[0], e), lerp(615, INTRO_ENTRANCE[1], e), u

    def update_scene_3(self, dt):
                                                            

        t = self.t
        ex, ey, _rx, _ry = INTRO_ENTRANCE
        if self.once("shout", 1.5):                               

            self.game.play("pop")
        if self.once("notice", 1.7):                                          
            self.shake(0.2, 5)

            self.game.play("miss")
        if self.once("open", 2.3):                                            
            self.dust(ex, ey, 14, 90)
            self.shake(0.25, 6)
            self.game.play("hit")

            self.add_text("쿵!", ex, ey - 80, (255, 255, 255), 70, life=0.7, vy=-30, angle=-6, outline=(60, 50, 40))
        if self.once("dash", 2.7):                                     
            self.add_text("휙!", 760, 470, (255, 255, 255), 90, life=0.7, vy=-30, angle=-10, outline=(30, 40, 90))
            self.shake(0.2, 5)
            self.game.play("swing")
        if 2.7 <= t < 3.45 and int(t * 14) != int((t - dt) * 14):                



            x, y, _u = self.s3_dash(t)
            self.dust(x + 60, y, 3, 25)
        if self.once("sink", 3.45):                                          

            self.dust(ex, ey, 10, 80)

            for i in range(10):
                self.host.particles.append(Particle("line", ex, ey - 30, life=0.2, color=(255, 255, 255), size=50,
                                                    rot=math.pi * (1.0 + i / 9.0)))
            self.add_text("쏙!", ex, ey - 120, (255, 255, 255), 90, life=0.8, vy=-40, angle=8, outline=(30, 40, 90))

            self.shake(0.3, 8)
            self.game.play("pop")
        if self.once("gone", 4.15):                               

            self.dust(ex, ey, 12, 70)
            for _ in range(6):

                self.sparkle(ex + random.uniform(-90, 90), ey - random.uniform(0, 80))
        for i, at in enumerate(INTRO_PEEKS):                             
            if self.once(("peek", i), at):
                self.dust(ex, ey, 4, 50)

                self.game.play("pop")
    def update_scene_4(self, dt):
        s, t = self.s, self.t
        if self.once("slam", 1.0):                                           

            self.host.particles.append(Particle("ring", W // 2, 330, life=0.45, color=(255, 255, 255), size=260))
            self.host.particles.append(Particle("ring", W // 2, 330, life=0.6, color=(255, 220, 80), size=190))
            self.shake(0.25, 8)
            self.game.play("go")
        if t >= INTRO_CD_START:                                                               
            n = max(1, math.ceil(INTRO_TIME_LIMIT * (1 - clamp((t - INTRO_CD_START) / INTRO_COUNTDOWN_DUR, 0, 1))))
            if n != s["last_n"]:
                s["last_n"] = n
                if self.goto is None and (n % 5 == 0 or n <= 3):
                    self.game.play("pop" if n % 5 == 0 else "heart")
        if self.once("teaser", 6.7):                                                        
            self.new_mole(6, 2, rise=0.10, stay=0.22, fall=0.10)
        for i, (ts, idx, ch) in enumerate(s["hits"]):

            if self.once(("spawn", i), ts):                                 
                s["m%d" % i] = self.new_mole(idx, ch, rise=0.16, stay=0.7, fall=0.2)
                cx, base, _mw, _row = HOLES[idx]
                s["hfrom"] = self.demo_pos()
                s["hto"] = (cx, base - 85)
                s["hstart"] = t + 0.05

            if self.once(("swing", i), ts + 0.42):                
                self.demo_hammer.swing()
                self.game.play("swing")
            if self.once(("hit", i), ts + 0.50):                        
                m = s.get("m%d" % i)
                cx, base, _mw, _row = HOLES[idx]
                if m is not None:
                    m.hit()
                _w, h = self.game.sprites[(ch, HOLES[idx][3])].get_size()
                Game.burst(self.host, cx, base - h * 0.72)
                self.host.particles.append(Particle("ring", cx, base - h * 0.72, life=0.55,                        
                                                    color=(255, 255, 255), size=170))
                self.add_text("딱콩!", cx, base - h * 0.72 - 70, (255, 240, 70), 70, life=0.8, vy=-40,
                              angle=random.uniform(-10, 10), outline=(150, 30, 20))
                s["stars"] += 1

                self.shake(0.15, 8)
                self.game.play("hit")
                if s["stars"] == 3:
                    self.game.play("coin")
                    for _ in range(10):
                        self.sparkle(W // 2 + random.uniform(-130, 130), 668 + random.uniform(-30, 20))
        self.update_moles(dt)

    def demo_pos(self):
        s = self.s
        u = clamp((self.t - s["hstart"]) / 0.33, 0, 1)
        e = ease_out_cubic(u)
        return (lerp(s["hfrom"][0], s["hto"][0], e), lerp(s["hfrom"][1], s["hto"][1], e))


    def update_scene_5(self, dt):
        s, t = self.s, self.t
        q = clamp((t - 0.4) / 4.2, 0, 1)                              
        if self.once("fast", 1.3):
            self.shake(0.3, 6)
            self.game.play("speedup")
        if self.once("fast2", 3.0):
            self.shake(0.2, 7)
        if self.once("freeze", 6.3):                                         

            self.freeze = 0.9
            self.game.play("heart")
            return
        if self.once("title", 7.3):                                                             
            Game.burst(self.host, W // 2, H // 2)
            self.host.particles.append(Particle("ring", W // 2, H // 2, life=0.6, color=(255, 220, 80), size=300))
            self.shake(0.35, 12)
            self.game.play("go")
        self.update_speed_lines(dt, int(34 * clamp((t - 1.2) / 3.0, 0, 1)))
        if t >= 0.4:
            s["spawn_cd"] -= dt
            active = 2 + int(q * 4)
            if s["spawn_cd"] <= 0 and len(self.moles) < active:
                occ = {m.idx for m in self.moles}
                free = [i for i in (3, 4, 5, 6, 7, 8) if i not in occ and i != s["last"]]
                if free:
                    idx = random.choice(free)
                    s["last"] = idx
                    self.new_mole(idx, random.choice((1, 2)), rise=lerp(0.26, 0.10, q), stay=lerp(0.9, 0.3, q) * random.uniform(0.85, 1.15),
                                  fall=lerp(0.24, 0.10, q))
                    s["spawn_cd"] = lerp(0.85, 0.14, q ** 0.8) * random.uniform(0.7, 1.3)
        self.update_moles(dt)

    def update_final_scene(self, dt):
        s, t = self.s, self.t


        for i, (at, idx, ch) in enumerate(((0.15, 3, 1), (0.3, 5, 2), (0.45, 6, 2), (0.6, 8, 1))):
            if self.once(("m", i), at):
                self.new_mole(idx, ch, rise=0.35, puff=True)
        if self.once("slam", 0.7):                               
            Game.burst(self.host, W // 2, 210)

            self.shake(0.35, 12)

            self.game.play("go")
        if self.once("btn", 1.0):

            self.game.play("pop")

        for m in self.moles:
            m.update(dt)

        self.moles = [m for m in self.moles if m.state != "hidden"]




    def draw(self):
        w = self.world
        (self.intro_scene_1, self.intro_scene_2, self.intro_scene_3,

         self.intro_scene_4, self.intro_scene_5, self.intro_final_scene)[self.scene](w)
        i = self.scene



        a = 0.0

        if i < 5:
            fi, fo = self.FADE_IN[i], self.FADE_OUT[i]
            if fi > 0 and self.t < fi:
                a = 255 * (1 - self.t / fi)
            if fo > 0:
                a = max(a, 255 * clamp((self.t - (self.DUR[i] - fo)) / fo, 0, 1))
        if a > 0:
            self.fx.fill((0, 0, 0, int(a)))
            w.blit(self.fx, (0, 0))
        sx = sy = 0
        if self.shake_t > 0:


            sx = int(random.uniform(-1, 1) * self.shake_pow)
            sy = int(random.uniform(-1, 1) * self.shake_pow)
        self.screen.fill((0, 0, 0))
        self.screen.blit(w, (sx, sy))
        if i == 5 and self.s["outro"] is not None:                              
            k = clamp((self.s["outro"] - 0.35) / 0.55, 0, 1)
            if k > 0:
                self.hud_tmp.fill((0, 0, 0, 0))
                self.game.draw_hud(self.hud_tmp)
                self.game.draw_bottom(self.hud_tmp)
                e = ease_out_cubic(k)
                self.screen.blit(self.hud_tmp, (0, -int((1 - e) * 80)), pygame.Rect(0, 0, W, 80))
                self.screen.blit(self.hud_tmp, (0, H - 40 + int((1 - e) * 44)), pygame.Rect(0, H - 40, W, 40))
        if self.flash > 0:
            self.fx.fill((255, 255, 255, int(255 * clamp(self.flash / 0.35, 0, 1))))
            self.screen.blit(self.fx, (0, 0))
        if i < 5:                                                       


            self.fx.fill((0, 0, 0, 0))


            pygame.draw.rect(self.fx, (10, 12, 26, 170), self.skip_rect, border_radius=20)
            pygame.draw.rect(self.fx, (255, 255, 255, 90), self.skip_rect, 2, border_radius=20)

            self.screen.blit(self.fx, (0, 0))

            draw_text(self.screen, "SKIP >>", 24, self.skip_rect.center, (230, 235, 245), ow=2)

            draw_text(self.screen, "클릭 : 다음 장면", 20, (W - 20, H - 16), (235, 240, 250), anchor="midright", ow=2,

                      alpha=170)
        if i != 3:                                                                 
            self.game.hammer.draw(self.screen, pygame.mouse.get_pos())

                    

    def intro_scene_1(self, surf):
        t, s = self.t, self.s
        self.draw_campus(surf, 1.0 + 0.08 * t / 7.6, 0.5, 0.5)

        self.vignette(surf, 0.3)
        for i, st in enumerate(s["students"]):

            self.draw_student(surf, st["x"], st["y"], st["s"], bob=math.sin(t * 3 + i * 2) * 2, face=st["face"])
            k = t - st["at"]
            if k > 0:
                self.draw_bubble(surf, st["x"] + st["face"] * 14, st["y"] - 106 * st["s"] - math.sin(t * 4 + i) * 3,
                                 st["txt"], 34, ease_out_back(min(k / 0.3, 1.0), 2.0), tail=-st["face"])

        self.draw_story(surf, s["story"], t)

                             
    def intro_scene_2(self, surf):

        t, s = self.t, self.s
        u = t / 9.2

        self.draw_campus(surf, 1.08 + 0.16 * u, 0.5 + 0.12 * u, 0.55)
        self.vignette(surf, 0.3)
                 

        if 3.6 <= t < 5.8:
            self.fx.fill((0, 0, 0, 0))

            r = 90 + math.sin(t * 8) * 12
            for rr, aa in ((r * 1.5, 40), (r * 1.1, 60), (r * 0.7, 80)):
                pygame.draw.circle(self.fx, (255, 225, 110, aa), (645, 540), int(rr))
            surf.blit(self.fx, (0, 0))


        rise = ease_out_back(clamp((t - 1.0) / 0.6, 0, 1))
        leave = ease_in_quad(clamp((t - 5.2) / 0.7, 0, 1))

        p = 0.82 * rise * (1 - leave)
        if p > 0.01:

            caught = t >= 2.7

            off = math.sin(t * 55) * 7 * (1 - clamp((t - 2.7) / 0.9, 0, 1)) if caught else 0.0
            bob = math.sin(t * 8) * 3 if not caught else 0.0
            self.draw_prof(surf, 3 if caught else 1, 800, H + 10 + bob, 230, p, off)
                          
        if t < 2.1:

            x = lerp(-60, 210, ease_out_cubic(clamp((t - 0.9) / 0.5, 0, 1)))
            run, reach = (t * 22 if t < 1.4 else 0.0), 0.0
        elif t < 2.7:
            x = lerp(210, 640, ease_in_quad((t - 2.1) / 0.6))
            run, reach = t * 30, 1.0
        elif t < 6.2:

            x, run, reach = 640, 0.0, 1.0
        else:
            x, run, reach = 640 + 420 * (t - 6.2), t * 28, 0.4
        if t >= 0.9 and x < W + 80:
            bob = math.sin(t * 40) * 3 if 2.7 <= t < 3.6 else math.sin(t * 3) * 2
            self.draw_student(surf, x, 690, 1.5, bob=bob, run=run, reach=reach, face=1)
            if 1.5 <= t < 2.4:
                self.draw_bubble(surf, x + 14, 690 - 106 * 1.5, "!", 40, ease_out_back(min((t - 1.5) / 0.25, 1.0), 2.0), tail=-1)
                             
        if t >= 6.0:

            for i, (yy, sc) in enumerate(((662, 1.25), (692, 1.45), (676, 1.3), (702, 1.5))):
                cx = -60 - 150 * i + 420 * (t - 6.0)
                if -80 < cx < W + 80:
                    self.draw_student(surf, cx, yy, sc, run=t * 26 + i, reach=0.2, face=1,
                                  hammer=(i in (0, 1, 3)))                                 
        self.draw_fx(surf)
        self.draw_story(surf, s["story"], t)

                        
    def intro_scene_3(self, surf):
                                                                     

        t, s = self.t, self.s
        ex, ey, erx, ery = INTRO_ENTRANCE
        self.draw_campus(surf, 1.12, 0.5, 0.55)
        open_k = ease_out_back(clamp((t - 2.3) / 0.4, 0, 1), 1.6)
        self.entrance_back(surf, open_k)
        iw, ih = self.prof[3].get_size()

        def draw_stand_or_dash():
            """입구에 닿기 전: 입구 앞쪽 테두리 위에 그려짐"""
            if t < 2.7:
                x = lerp(W + 170, 950, ease_out_cubic(clamp((t - 0.2) / 0.55, 0, 1)))

                if x > W + 160:
                    return
                y = 615

                ch = 1 if t < 1.7 else 3
                off = math.sin(t * 45) * 4 if t >= 1.7 else 0.0               

                bob = math.sin(t * 8) * 3 if t < 1.7 else 0.0

                self.draw_prof(surf, ch, x, y + bob, 200, 1.0, off)

                if 1.7 <= t < 2.7:

                    self.draw_bubble(surf, x, y - ih * 200 / iw - 8, "!", 44, ease_out_back(min((t - 1.7) / 0.25, 1.0), 2.0))

            elif t < 3.45:
                x, y, u = self.s3_dash(t)

                hop = abs(math.sin(u * math.pi * 4)) * 28
                sh = pygame.Surface((200, 22), pygame.SRCALPHA)

                pygame.draw.ellipse(sh, (0, 0, 0, 80), sh.get_rect())
                surf.blit(sh, (int(x - 100), int(y - 10)))

                for _ in range(9):                                                              

                    yy = y - random.uniform(10, 230)

                    x0 = x + 90 + random.uniform(0, 160)

                    ln = random.uniform(70, 150)

                    pygame.draw.line(surf, (255, 255, 255), (int(x0), int(yy)), (int(x0 + ln), int(yy)), 3)

                self.draw_prof(surf, 3, x, y - hop, 200, 1.0, 0.0, angle=8 + math.sin(u * math.pi * 6) * 6)



        if t < 3.45:

            self.entrance_front(surf, open_k)

            draw_stand_or_dash()

        else:

            surf.set_clip(pygame.Rect(0, 0, W, int(ey + ery + 1)))                                 
            v = (t - 3.45) / 0.7
            if v < 1.0:                                                                       
                e = ease_in_quad(clamp(v, 0, 1))
                w = lerp(200, 110, e)
                self.draw_prof(surf, 3, ex, ey + e * ih * w / iw * 1.02, w, 1.0, math.sin(t * 60) * 3 * (1 - e))
            for i, at in enumerate(INTRO_PEEKS):                                     
                k = t - at
                if 0 <= k < 0.58:
                    p = ease_out_cubic(k / 0.14) if k < 0.14 else 1.0 if k < 0.44 else 1 - ease_in_quad((k - 0.44) / 0.14)
                    w = 130
                    self.draw_prof(surf, 2, ex, ey + (1 - p) * ih * w / iw * 1.0, w, 1.0, (-28, 30, 0)[i % 3])
            surf.set_clip(None)

            self.entrance_front(surf, open_k)



        for i, (tx, ty, sc, delay) in enumerate(((300, 698, 1.4, 0.0), (195, 708, 1.5, 0.15), (95, 700, 1.35, 0.3))):
            pr = clamp((t - 1.0 - delay) / 1.3, 0, 1)
            x = lerp(-90 - 70 * i, tx, ease_out_cubic(pr))
            run = t * 24 + i if 0 < pr < 1 else 0.0
            self.draw_student(surf, x, ty, sc, bob=0.0 if run else math.sin(t * 3 + i) * 2, run=run, reach=0.15,
                              face=1, hammer=(i < 2))
            for at, dur, txt in ((1.6, 1.2, "저기 있다!"), (4.4, 1.4, "어디 갔지?"), (5.2, 1.4, "...?")):
                if i == {1.6: 0, 4.4: 1, 5.2: 2}[at] and at <= t < at + dur + 0.3:
                    kk = ease_out_back(min((t - at) / 0.3, 1.0), 2.0) * (1 - clamp((t - at - dur) / 0.3, 0, 1))
                    self.draw_bubble(surf, x + 14, ty - 106 * sc, txt, 32, kk, tail=-1)
        self.draw_fx(surf)
        if t > 6.3:                                                                                

            self.zoom_surface(surf, 1 + 0.45 * ease_in_quad(clamp((t - 6.3) / 1.3, 0, 1)), ex, ey - 30)

        self.tint(surf, (8, 10, 44), 70 * clamp(t / 0.9, 0, 1))
        self.vignette(surf, 0.5)
        self.draw_story(surf, s["story"], t)


    def intro_scene_4(self, surf):
        t, s = self.t, self.s
        surf.blit(self.game.bg, (0, 0))                                                  

        self.zoom_surface(surf, 1 + 0.3 * (1 - ease_out_cubic(clamp(t / 0.9, 0, 1))), W // 2, 560)               
        self.tint(surf, (10, 10, 40), 55)
        self.vignette(surf, 0.35)

        self.draw_moles(surf)
        self.draw_fx(surf)
                                                                        
        if t >= 1.0:
            u = clamp((t - INTRO_CD_START) / INTRO_COUNTDOWN_DUR, 0, 1)
            remain = INTRO_TIME_LIMIT * (1 - u)                                  

            frac = remain / INTRO_TIME_LIMIT
            shown = max(1, math.ceil(remain))                                               
            slam = ease_out_back(clamp((t - 1.0) / 0.4, 0, 1), 2.2)
            shrink = ease_in_quad(clamp((t - (INTRO_CD_START - 0.3)) / 0.3, 0, 1))
            ph = shown - remain                                                              

            pop = 1 + 0.16 * (1 - ease_out_cubic(clamp(ph / 0.35, 0, 1))) if t >= INTRO_CD_START else 1.0
            sc = slam * lerp(1.0, 0.62, shrink) * pop

            col = lerp_color(INTRO_YELLOW, (255, 90, 70), u)
            ol = (120, 40, 20)
            tcol = self.timer_color(frac)
                    

            rr = int(132 * clamp(slam, 0, 1.05))
            if rr > 20:

                pygame.draw.circle(surf, (15, 15, 30), (W // 2, 330), rr + 6, 26)
                pygame.draw.circle(surf, (48, 50, 64), (W // 2, 330), rr, 14)

                self.ring_arc(surf, W // 2, 330, rr, 14, frac, tcol)
                      


            txt = str(shown)
            wn = text_surf(txt, 200, col, ol, 8).get_width()
            wc = text_surf("초", 96, INTRO_WHITE, ol, 6).get_width()

            gw = wn + 24 + wc
            draw_text(surf, txt, 200, (W // 2 + (-gw / 2 + wn / 2) * sc, 330), col, outline=ol, ow=8, scale=max(0.05, sc))

            draw_text(surf, "초", 96, (W // 2 + (-gw / 2 + wn + 24 + wc / 2) * sc, 330 + 40 * sc), INTRO_WHITE, outline=ol,
                      ow=6, scale=max(0.05, sc))



            if t >= 1.2:

                bx, by, bw, bh = W // 2 - 220, 588, 440, 20

                pygame.draw.rect(surf, (12, 12, 20), (bx - 5, by - 5, bw + 10, bh + 10), border_radius=14)

                pygame.draw.rect(surf, (48, 50, 64), (bx, by, bw, bh), border_radius=10)

                fw = int(bw * frac)
                if fw > 6:

                    pygame.draw.rect(surf, tcol, (bx, by, fw, bh), border_radius=10)
                    pygame.draw.rect(surf, lerp_color(tcol, (255, 255, 255), 0.5), (bx + 5, by + 3, max(0, fw - 10), bh // 3),
                                     border_radius=4)

                for i in range(1, 4):

                    pygame.draw.line(surf, (20, 20, 30), (bx + bw * i // 4, by + 2), (bx + bw * i // 4, by + bh - 2), 2)

                draw_clock(surf, bx - 30, by + bh // 2, 15, t)
                draw_text(surf, "%d초" % shown, 24, (bx + bw + 14, by + bh // 2), (255, 255, 255), anchor="midleft", ow=2)
                          
        draw_text(surf, "소원 기회", 22, (W // 2, 628), (255, 255, 255), ow=2, alpha=220)

        for i in range(3):

            cx, cy = W // 2 + (i - 1) * 70, 672

            if i < s["stars"]:

                pygame.draw.polygon(surf, (60, 40, 10), star_points(cx, cy, 27))

                pygame.draw.polygon(surf, (255, 215, 60), star_points(cx, cy, 23))

                pygame.draw.polygon(surf, (255, 245, 170), star_points(cx, cy, 13))



            else:
                pygame.draw.polygon(surf, (20, 20, 30), star_points(cx, cy, 27))

                pygame.draw.polygon(surf, (70, 72, 90), star_points(cx, cy, 22))

        self.draw_story(surf, s["story"], t)


        if t >= 3.0:

            self.demo_hammer.draw(surf, self.demo_pos())
                             
    def intro_scene_5(self, surf):
        t, s = self.t, self.s
        surf.blit(self.game.bg, (0, 0))
        self.draw_speed_lines(surf)
        self.draw_moles(surf)

        self.draw_fx(surf)
        self.tint(surf, (255, 60, 50), 85 * clamp(t / 5.0, 0, 1))
        self.vignette(surf, 0.2 + 0.45 * clamp(t / 5.0, 0, 1) * (0.8 + 0.2 * math.sin(t * 9)))

        if self.freeze > 0:                                                     
            self.tint(surf, (0, 0, 0), 110)
            self.vignette(surf, 0.9)

            self.vignette(surf, 0.8 * abs(math.sin((0.9 - self.freeze) * math.pi * 2.5)), red=True)
        self.draw_story(surf, s["story"], t)
        if t >= 7.2:                                                                 

            self.tint(surf, (0, 0, 0), 110)
        if t >= 7.3:
            u = clamp((t - 7.3) / 0.45, 0, 1)
            draw_text(surf, "교수님을 잡아라!", 118, (W // 2, H // 2 + math.sin(t * 3) * 5), INTRO_YELLOW,

                      outline=(120, 40, 20), ow=7, alpha=255 * min(1.0, u * 3),
                      scale=1 + 1.2 * (1 - ease_out_cubic(u)), angle=math.sin(t * 2) * 1.5)




    def make_button(self, hover):
        bw, bh = self.btn_rect.size
        sf = pygame.Surface((bw + 20, bh + 24), pygame.SRCALPHA)

        r = pygame.Rect(10, 6, bw, bh)
        base = (90, 205, 110) if hover else (60, 170, 80)

        pygame.draw.rect(sf, (10, 30, 14), r.move(0, 8).inflate(8, 8), border_radius=34)

        pygame.draw.rect(sf, (15, 15, 25), r.inflate(8, 8), border_radius=34)
        pygame.draw.rect(sf, base, r, border_radius=30)

        pygame.draw.rect(sf, lerp_color(base, (255, 255, 255), 0.4), (r.x + 12, r.y + 8, r.w - 24, 26), border_radius=16)
        ts = text_surf("[ GAME START ]", 48, (255, 255, 255), (20, 90, 40), 4)
        sf.blit(ts, ts.get_rect(center=r.center))
        return sf

    def intro_final_scene(self, surf):
        t, s = self.t, self.s

        o = s["outro"]
        ok = ease_out_cubic(clamp(o / 0.6, 0, 1)) if o is not None else 0.0
        surf.blit(self.game.bg, (0, 0))
        self.tint(surf, (0, 0, 14), lerp(150, 70, ok))                                       
        self.vignette(surf, 0.75 * (1 - ok))
        self.draw_moles(surf)                                                       

        self.draw_fx(surf)
            
        u = clamp((t - 0.2) / 0.5, 0, 1)
        sc = 1 + 1.0 * (1 - ease_out_cubic(u))
        al = 255 * min(1.0, u * 3)

        if o is not None:
            kk = clamp(o / 0.5, 0, 1)
            sc *= 1 + 0.5 * kk
            al *= 1 - kk
        draw_text(surf, "교수님을 잡아라!", 118, (W // 2, 210 + math.sin(t * 3) * 6), INTRO_YELLOW,
                  outline=(120, 40, 20), ow=7, alpha=al, scale=sc, angle=math.sin(t * 2) * 1.5)
                           
        if t >= 1.0:
            hover = o is None and self.btn_rect.collidepoint(pygame.mouse.get_pos())
            sc = ease_out_back(clamp((t - 1.0) / 0.4, 0, 1), 1.8) * (1 + 0.03 * math.sin(t * 6)) * (1.06 if hover else 1.0)
            al = 255
            if o is not None:
                kk = clamp(o / 0.3, 0, 1)
                sc *= 1 + 0.15 * kk

                al = 255 * (1 - kk)
            if hover not in self.btn_surf:
                self.btn_surf[hover] = self.make_button(hover)
            b = pygame.transform.rotozoom(self.btn_surf[hover], 0, max(0.05, sc))
            b.set_alpha(int(al))
            surf.blit(b, b.get_rect(center=self.btn_rect.center))
            if o is None and int(t * 2) % 2 == 0:
                draw_text(surf, "클릭 또는 Enter 키로 시작", 26, (W // 2, 525), (235, 240, 250), ow=3)



def show_intro(screen, game):
    """인트로 재생. GAME START 를 누르면 True, 창 닫기/ESC 면 False 를 돌려줌"""
    intro = IntroCutscene(screen, game)
    clock = pygame.time.Clock()
    while not intro.done:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if not intro.handle(e):

                return False

        intro.update(dt)
        intro.draw()
        pygame.display.flip()
    return True
                                                    


                                                                
def main():
    pygame.mixer.pre_init(44100, -16, 1, 512)

    pygame.init()
    screen = pygame.display.set_mode((W, H), pygame.SCALED)
    pygame.display.set_caption("두더지 잡기")
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()
    game = Game(screen)
                                                                    
    if INTRO_ENABLED:
        if not show_intro(screen, game):                       

            pygame.quit()
            if __name__ != "__main__":                                                   
                return 0
            sys.exit()
        game.start()                                                                   
                              
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            game.handle(e)

        game.update(dt)
        if _director is not None:
            _safe(lambda: _director.sync(game, dt))
        game.draw()
        pygame.display.flip()
                                                               
    total = int(game.total_coins + game.coins)
    print("[DUDAZI_RESULT] coins=%d" % total)                                    
    pygame.quit()
    if __name__ != "__main__":                                                                                      
        return total
    sys.exit()                                                                             
                                                                     
                                                    


if __name__ == "__main__":
    main()