# -*- coding: utf-8 -*-
"""
두더지 잡기 (Whack-a-Mole)  -  Pygame 2.x

실행:  pip install pygame  →  python whack_a_mole.py
필요 파일(같은 폴더의 assets/):  bg.png, char1.png, char2.png, char3.png, hammer.png
(선택) assets/font.ttf  : 한글이 네모로 보이면 한글 폰트를 이 이름으로 넣어주세요.
(선택) assets/sfx_hit.wav 등 : 효과음을 직접 교체하고 싶을 때 (아래 SFX_NAMES 참고)

조작:  마우스 클릭 = 망치질 / P = 일시정지 / F11 = 전체화면 / ESC = 종료
"""
import math
import os
import random
import sys
from array import array

import pygame

# ──────────────────────────────────────────────────────────────
#  설정
# ──────────────────────────────────────────────────────────────
W, H = 1280, 720
FPS = 60
STAGE_TIME = 20.0            # 한 구간 시간(초)
MAX_HEARTS = 3               # 구간마다 지급되는 하트
WRONG_CLICK_COSTS_HEART = True   # 빈 땅을 잘못 쳤을 때 하트 감소 (False 로 바꾸면 놓친 두더지만 감소)
HIT_STUN = 0.42              # 맞은 뒤 3번 표정으로 버티는 시간
BANNER_TIME = 2.7            # '스피드 업!!' 연출 시간
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(BASE_DIR, "assets")

# 땅굴 위치 (cx, 두더지가 잘려 보일 기준선 y, 흙더미 너비, 줄)  — 배경 이미지를 1280 폭으로 가운데 크롭한 좌표
HOLES = [
    (401, 217, 195, 0), (640, 217, 195, 0), (875, 217, 195, 0),
    (325, 403, 228, 1), (641, 403, 228, 1), (956, 403, 228, 1),
    (252, 642, 300, 2), (636, 642, 300, 2), (1030, 642, 300, 2),
]
CHAR_WIDTH_RATIO = 0.56      # 흙더미 너비 대비 캐릭터 너비

THEMES = [  # 레벨별 분위기
    dict(tint=(0, 0, 0, 0),       hud=(60, 170, 80),  name="워밍업",      vig=0.00),
    dict(tint=(255, 150, 30, 40), hud=(240, 150, 40), name="점점 빨라진다!", vig=0.25),
    dict(tint=(255, 60, 50, 58),  hud=(235, 70, 60),  name="위험 구간!",   vig=0.40),
    dict(tint=(140, 50, 220, 64), hud=(160, 80, 240), name="광속 모드",    vig=0.55),
    dict(tint=(10, 10, 60, 115),  hud=(70, 110, 240), name="지옥의 밤",    vig=0.70),
]


def difficulty(level):
    """레벨이 오를수록 등장 간격↓, 머무는 시간↓, 올라오는 속도↑, 동시 등장 수↑"""
    return dict(
        gap=max(0.20, 0.85 * 0.84 ** level),
        stay=max(0.30, 1.05 * 0.86 ** level),
        rise=max(0.11, 0.24 * 0.90 ** level),
        fall=max(0.11, 0.22 * 0.90 ** level),
        active=min(2 + level, 5),
    )


# ──────────────────────────────────────────────────────────────
#  유틸
# ──────────────────────────────────────────────────────────────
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
    """화면 좌표계(y 아래)에서 시각적 반시계 방향으로 angle 만큼 벡터 회전"""
    a = math.radians(angle_deg)
    return vx * math.cos(a) + vy * math.sin(a), -vx * math.sin(a) + vy * math.cos(a)


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


# ──────────────────────────────────────────────────────────────
#  폰트 / 텍스트
# ──────────────────────────────────────────────────────────────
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


# ──────────────────────────────────────────────────────────────
#  도형 아이콘
# ──────────────────────────────────────────────────────────────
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


# ──────────────────────────────────────────────────────────────
#  효과음 (코드로 합성 — 파일이 필요 없음)
# ──────────────────────────────────────────────────────────────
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

    # 딱콩! : 딱(짧은 나무 타격) + 콩(낮게 떨어지는 울림)
    click = _gen(0.07, lambda t: (random.uniform(-1, 1) * math.exp(-t * 140) * 0.8
                                  + math.sin(2 * math.pi * 2400 * t) * math.exp(-t * 110) * 0.5))
    thunk = _gen(0.30, lambda t: (math.sin(_sweep_phase(300, 95, 14, t)) * math.exp(-t * 13) * 0.95
                                  + math.sin(2 * math.pi * 700 * t) * math.exp(-t * 45) * 0.3))
    snd["hit"] = (_mix([(0.0, click), (0.03, thunk)]), 1.0)

    # 휙 : 필터 노이즈
    state = [0.0]
    dur = 0.16

    def whoosh(t):
        a = 0.05 + 0.35 * math.sin(math.pi * t / dur)
        state[0] += a * (random.uniform(-1, 1) - state[0])
        return state[0] * (math.sin(math.pi * t / dur) ** 1.5) * 2.2
    snd["swing"] = (_gen(dur, whoosh), 0.45)

    # 놓침 / 하트 감소
    snd["miss"] = (_gen(0.28, lambda t: _square(2 * math.pi * (230 * t - 120 * t * t / 0.56)) * 0.3 * math.exp(-t * 6)), 0.5)
    snd["heart"] = (_gen(0.45, lambda t: (2 * ((300 * t - 255 * t * t / 0.9) % 1.0) - 1) * 0.35 * (1 - t / 0.45)), 0.55)

    # 스피드 업 : 상승 아르페지오 + 상승 스윕
    parts = []
    for i, f in enumerate((523, 659, 784, 1047)):
        parts.append((i * 0.08, _gen(0.12, lambda t, f=f: _square(2 * math.pi * f * t) * 0.28 * math.exp(-t * 14))))
    parts.append((0.34, _gen(0.55, lambda t: math.sin(2 * math.pi * (400 * t + 1100 * t * t / 0.55 / 2 * 1.0))
                             * 0.35 * (1 - t / 0.55))))
    snd["speedup"] = (_mix(parts), 0.55)

    # 코인 딩-동
    snd["coin"] = (_mix([(0.0, _gen(0.10, lambda t: math.sin(2 * math.pi * 988 * t) * math.exp(-t * 18))),
                         (0.07, _gen(0.35, lambda t: math.sin(2 * math.pi * 1319 * t) * math.exp(-t * 9)))]), 0.5)

    # 게임 오버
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
        # 사용자 지정 파일 우선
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
    except Exception as e:  # 사운드 장치가 없어도 게임은 돌아가게
        print("[사운드 비활성]", e)
    return sounds


# ──────────────────────────────────────────────────────────────
#  게임 오브젝트
# ──────────────────────────────────────────────────────────────
class Mole:
    def __init__(self, idx, char, rise, stay, fall):
        self.idx = idx
        self.char = char
        self.state = "rising"      # rising / up / hit / falling / hidden
        self.t = 0.0
        self.rise, self.stay, self.fall = rise, stay, fall
        self.p = 0.0               # 올라온 정도 0~1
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
        """시간 초과로 놓치면 'escaped' 반환"""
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
        """구간 종료 시 조용히 들어가기"""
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
        flipped = pygame.transform.flip(img, True, False)          # 좌우 반전
        h = int(flipped.get_height() * width / flipped.get_width())
        self.img = pygame.transform.smoothscale(flipped, (width, h))
        self.hot = (width * 120 / 395.0, h * 250 / 414.0)           # 타격 지점(머리 아랫부분)
        self.grip = (width * 380 / 395.0, h * 400 / 414.0)          # 손잡이 끝(회전축)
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
        # 타격 각도에서 타격 지점이 마우스와 일치하도록 손잡이 위치 계산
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


# ──────────────────────────────────────────────────────────────
#  게임 본체
# ──────────────────────────────────────────────────────────────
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

    # ---- 상태 초기화
    def reset(self):
        self.level = 0
        self.hearts = MAX_HEARTS
        self.coins = 0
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
        self.play("start")
        self.ready_go = False

    def play(self, name):
        s = self.sfx.get(name)
        if s:
            s.play()

    def theme(self):
        return THEMES[min(self.level, len(THEMES) - 1)]

    # ---- 입력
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
        target = None
        for m in sorted(self.moles, key=lambda m: -HOLES[m.idx][1]):   # 앞줄(아래) 먼저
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

    # ---- 이벤트 처리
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

    def lose_heart(self, pos, label="놓쳤다!"):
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

    def shake(self, dur, power):
        self.shake_t = max(self.shake_t, dur)
        self.shake_pow = max(self.shake_pow, power)

    def add_text(self, txt, x, y, color, size, life=0.9, vy=-60.0, angle=0.0, pop=True, outline=(25, 20, 30)):
        self.texts.append(FloatText(txt, x, y, color, size, life, vy, angle, pop, outline))

    def burst(self, x, y):
        self.particles.append(Particle("ring", x, y, life=0.28, color=(255, 255, 255), size=120))
        self.particles.append(Particle("ring", x, y, life=0.36, color=(255, 220, 80), size=80))
        for i in range(12):
            self.particles.append(Particle("line", x, y, life=0.16, color=(255, 255, 220),
                                           size=36, rot=i / 12 * 2 * math.pi + random.uniform(-0.1, 0.1)))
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

    # ---- 진행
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
        self.play("pop")

    def stage_clear(self):
        reward = 20 * (self.level + 1)
        self.banner_reward = reward
        self.coins += reward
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
        self.play("speedup")

    def start_next_stage(self):
        self.time_left = STAGE_TIME
        self.spawn_cd = 0.5
        self.state = "play"
        self.play("go")

    # ---- 업데이트
    def update(self, dt):
        self.clock_t += dt
        self.hammer.update(dt)
        if self.paused:
            return
        # 이펙트는 항상 흐른다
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
        # 코인 카운트업
        if self.coin_disp < self.coins:
            self.coin_disp = min(self.coins, self.coin_disp + max(40 * dt, (self.coins - self.coin_disp) * 6 * dt))
        # 테마 전환 (부드럽게)
        th = self.theme()
        for i in range(4):
            self.tint_cur[i] = lerp(self.tint_cur[i], th["tint"][i], min(1.0, dt * 2.5))
        self.vig_cur = lerp(self.vig_cur, th["vig"], min(1.0, dt * 2.5))
        self.update_speed_lines(dt)

        if self.hitstop > 0:              # 타격감: 아주 짧은 정지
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

    # ──────────────── 그리기 ────────────────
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

        # 분위기 오버레이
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

    # ---- HUD
    def draw_hud(self, surf):
        th = self.theme()
        surf.blit(self.panel_top, (0, 0))
        pygame.draw.rect(surf, th["hud"], (0, 74, W, 4))

        # 하트
        for i in range(MAX_HEARTS):
            cx, cy = 48 + i * 52, 38
            if self.heart_shake[i] > 0:
                cx += int(math.sin(self.heart_shake[i] * 70) * 5)
            pulse = 1.0
            if self.heart_pop > 0 and i < self.hearts:
                pulse = 1.0 + 0.3 * math.sin(math.pi * (1 - self.heart_pop / 0.6))
            draw_heart(surf, cx, cy, 36, i < self.hearts, pulse)

        # 레벨
        pill = pygame.Rect(196, 16, 150, 46)
        pop = 1.0 + (0.18 * math.sin(math.pi * (1 - self.level_pop / 0.8)) if self.level_pop > 0 else 0.0)
        pygame.draw.rect(surf, (15, 15, 25), pill.inflate(6, 6), border_radius=22)
        pygame.draw.rect(surf, th["hud"], pill, border_radius=20)
        pygame.draw.rect(surf, lerp_color(th["hud"], (255, 255, 255), 0.35),
                         (pill.x + 6, pill.y + 4, pill.w - 12, 12), border_radius=8)
        draw_text(surf, "LEVEL %d" % (self.level + 1), 30, pill.center, (255, 255, 255), scale=pop, ow=2)

        # 타이머 바 (숫자 없이 시각적으로)
        self.draw_timer(surf)

        # 코인
        box = pygame.Rect(W - 290, 16, 266, 46)
        pygame.draw.rect(surf, (15, 15, 25), box.inflate(6, 6), border_radius=22)
        pygame.draw.rect(surf, (45, 40, 25), box, border_radius=20)
        draw_coin(surf, box.x + 26, box.centery, 17)
        draw_text(surf, "{:,}".format(int(self.coin_disp)), 34, (box.right - 18, box.centery),
                  (255, 226, 110), anchor="midright", ow=2)

    def draw_timer(self, surf):
        x, y, w, h = 400, 22, 560, 32
        if self.state in ("ready", "title"):
            frac = 1.0
        elif self.state == "banner":
            frac = clamp((self.banner_t - 1.0) / 1.2, 0, 1)      # 다음 구간을 위해 게이지가 다시 차오름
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
        draw_text(surf, "HIT %d   MISS %d   정확도 %d%%" % (self.hits, self.misses, acc), 22, (330, cy),
                  (200, 210, 225), anchor="midleft", ow=2)
        if self.combo >= 2:
            cs = 1.0 + 0.08 * math.sin(self.clock_t * 14)
            draw_text(surf, "COMBO x%d" % self.combo, 28, (W // 2 + 120, cy), (130, 255, 190), ow=2, scale=cs)
        reward = 20 * (self.level + 1)
        draw_text(surf, "구간 클리어 보상", 22, (W - 150, cy), (170, 180, 200), anchor="midright", ow=2)
        draw_coin(surf, W - 128, cy, 12)
        draw_text(surf, "+%d" % reward, 26, (W - 24, cy), (255, 226, 110), anchor="midright", ow=2)

    # ---- 오버레이 화면
    def dim(self, surf, a):
        self.fx.fill((0, 0, 0, a))
        surf.blit(self.fx, (0, 0))

    def draw_title(self, surf):
        self.dim(surf, 110)
        bob = math.sin(self.clock_t * 3) * 8
        draw_text(surf, "두더지 잡기!", 130, (W // 2, 190 + bob), (255, 236, 80), outline=(120, 40, 20), ow=6)
        draw_text(surf, "WHACK  A  MOLE", 40, (W // 2, 285), (255, 255, 255), outline=(30, 80, 30), ow=3)
        lines = ["땅굴에서 튀어나오는 두더지를 망치로 잡아라!",
                 "20초마다 스피드 업 — 구간 클리어마다 코인 20 · 40 · 60 …",
                 "구간마다 하트 3개 · 놓치거나 헛스윙하면 하트가 깎여요"]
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
        # 회전하는 광선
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


# ──────────────────────────────────────────────────────────────
def main():
    pygame.mixer.pre_init(44100, -16, 1, 512)
    pygame.init()
    screen = pygame.display.set_mode((W, H), pygame.SCALED)
    pygame.display.set_caption("두더지 잡기")
    pygame.mouse.set_visible(False)
    clock = pygame.time.Clock()
    game = Game(screen)
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            game.handle(e)
        game.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
