# -*- coding: utf-8 -*-
"""
아이소메트릭 3D 캐릭터 키우기 게임 - 원룸 버전 (옷장 + 3D 장식)
----------------------------------------------
- 실행:   pip install pygame   →   python character_game.py
- 폴더:   이 파이썬 파일과 장식_리본.png 등 장식 PNG 6개를 같은 폴더에 두세요.
- 조작:   화면 아래 1~7번 버튼 클릭 또는 키보드 1~7, 8번/옷장 클릭, ESC 종료/옷장 닫기
- 장식:   머리 장식(리본/모자/비니/토끼머리띠) 1개 + 얼굴 장식(안경/선글라스) 1개를 함께 착용 가능
"""
import heapq
import math
import os
import random
import sys

import pygame

# ----------------------------------------------------------------------------
# 기본 설정
# ----------------------------------------------------------------------------
W, H = 1100, 720
FPS = 60
TW, TH = 96, 48            # 아이소메트릭 타일 가로/세로 픽셀
NX, NY = 5, 8              # 원룸 크기 (x: 폭 5칸, y: 길이 8칸)
OX, OY = 680, 270          # 화면상의 방 기준점
WALL_H = 160               # 벽 높이(px)
PART_H = 36                # 욕실 칸막이 높이(px)

# 실행 위치에 관계없이 현재 파이썬 파일이 저장된 폴더에서 이미지를 불러옵니다.
IMAGE_DIR = os.path.dirname(os.path.abspath(__file__))

IVORY_L = (243, 238, 220)  # 왼쪽 벽 (그늘)
IVORY_R = (252, 249, 235)  # 오른쪽 벽 (밝음)
WOOD = (232, 196, 150)     # 밝은 나무 마루
WOOD_D = (160, 112, 74)
WOOD_L = (200, 150, 100)

SKIN = (255, 224, 196)
HAIR = (84, 54, 42)
SHIRT = (92, 170, 230)
PANTS = (70, 85, 140)
SHOE = (60, 50, 50)
EYE = (40, 30, 30)


def iso(x, y, z=0.0):
    """월드 좌표(타일 단위 x,y / 픽셀 단위 z) → 화면 좌표"""
    return (OX + (x - y) * TW / 2, OY + (x + y) * TH / 2 - z)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


# ----------------------------------------------------------------------------
# 3D 박스 / 도형 그리기
# ----------------------------------------------------------------------------
def poly(surf, pts, color, outline=None):
    pygame.draw.polygon(surf, color, pts)
    if outline:
        pygame.draw.polygon(surf, outline, pts, 1)


def draw_box(surf, x, y, z, w, d, h, color, top=None, xp=None, yp=None, outline=True):
    top = top or color
    xp = xp or shade(color, 0.68)
    yp = yp or shade(color, 0.84)
    ol = shade(color, 0.5) if outline else None

    def P(a, b, c):
        return iso(x + a * w, y + b * d, z + c * h)

    poly(surf, [P(0, 1, 0), P(1, 1, 0), P(1, 1, 1), P(0, 1, 1)], yp, ol)
    poly(surf, [P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), P(1, 0, 1)], xp, ol)
    poly(surf, [P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1)], top, ol)


FACE_SHADE = {"xp": 0.68, "yp": 0.84, "top": 1.0}


def face_quad(surf, kind, box, u0, u1, v0, v1, color):
    x, y, z, w, d, h = box
    if kind == "xp":
        def P(u, v): return iso(x + w, y + u * d, z + v * h)
    elif kind == "yp":
        def P(u, v): return iso(x + u * w, y + d, z + v * h)
    else:
        def P(u, v): return iso(x + u * w, y + v * d, z + h)
    c = shade(color, FACE_SHADE[kind])
    pygame.draw.polygon(surf, c, [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)])


def draw_ball(surf, x, y, z, r, color):
    sx, sy = iso(x, y, 0)
    k = max(0.4, 1 - z / 120)
    sh = pygame.Surface((int(34 * k) + 2, int(16 * k) + 2), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 60), sh.get_rect())
    surf.blit(sh, sh.get_rect(center=(sx, sy)))
    cx, cy = iso(x, y, z + r)
    pygame.draw.circle(surf, shade(color, 0.7), (cx, cy), r)
    pygame.draw.circle(surf, color, (cx - 1, cy - 1), r - 2)
    pygame.draw.circle(surf, (255, 255, 255), (cx - r // 3, cy - r // 4), max(2, r // 4))


# ----------------------------------------------------------------------------
# 사람 캐릭터
# ----------------------------------------------------------------------------
FV = {"x+": (1, 0), "x-": (-1, 0), "y+": (0, 1), "y-": (0, -1)}

HEAD_PX = 24   # 머리 높이(px)
HEAD_S = 0.30  # 머리 가로/세로(타일)


def draw_head(surf, x, y, z, s, h, facing, mode="stand", eyes="open", mouth="smile"):
    box = (x, y, z, s, s, h)

    if mode == "lying":
        draw_box(surf, *box, SKIN, top=SKIN)
        face_quad(surf, "xp", box, 0, 0.4, 0, 1, HAIR)
        face_quad(surf, "top", box, 0, 1, 0, 0.4, HAIR)
        face_quad(surf, "top", box, 0.18, 0.36, 0.52, 0.57, EYE)
        face_quad(surf, "top", box, 0.64, 0.82, 0.52, 0.57, EYE)
        face_quad(surf, "top", box, 0.08, 0.2, 0.62, 0.72, (255, 160, 160))
        face_quad(surf, "top", box, 0.8, 0.92, 0.62, 0.72, (255, 160, 160))
        face_quad(surf, "top", box, 0.42, 0.58, 0.76, 0.8, (200, 100, 100))
        return

    draw_box(surf, *box, SKIN, top=HAIR)
    for kind, normal in (("xp", "x+"), ("yp", "y+")):
        opp = "x-" if kind == "xp" else "y-"
        if facing == normal:
            face_quad(surf, kind, box, 0, 1, 0.78, 1, HAIR)
            if eyes == "open":
                face_quad(surf, kind, box, 0.2, 0.34, 0.4, 0.62, EYE)
                face_quad(surf, kind, box, 0.66, 0.8, 0.4, 0.62, EYE)
                face_quad(surf, kind, box, 0.22, 0.27, 0.54, 0.6, (255, 255, 255))
                face_quad(surf, kind, box, 0.68, 0.73, 0.54, 0.6, (255, 255, 255))
            else:
                face_quad(surf, kind, box, 0.2, 0.34, 0.48, 0.53, EYE)
                face_quad(surf, kind, box, 0.66, 0.8, 0.48, 0.53, EYE)
            face_quad(surf, kind, box, 0.08, 0.2, 0.26, 0.36, (255, 160, 160))
            face_quad(surf, kind, box, 0.8, 0.92, 0.26, 0.36, (255, 160, 160))
            if mouth == "open":
                face_quad(surf, kind, box, 0.4, 0.6, 0.1, 0.27, (190, 70, 70))
            else:
                face_quad(surf, kind, box, 0.4, 0.6, 0.2, 0.25, (200, 100, 100))
        elif facing == opp:
            face_quad(surf, kind, box, 0, 1, 0, 1, HAIR)
        else:
            if facing in ("x+", "y+"):
                face_quad(surf, kind, box, 0, 0.45, 0, 1, HAIR)
            else:
                face_quad(surf, kind, box, 0.55, 1, 0, 1, HAIR)
            face_quad(surf, kind, box, 0, 1, 0.78, 1, HAIR)


# ----------------------------------------------------------------------------
# 3D 장식 (머리 장식 / 얼굴 장식) - 캐릭터가 향하는 방향에 맞춰 같이 회전
# ----------------------------------------------------------------------------
HEAD_ACCS = ("리본", "모자", "비니", "토끼머리띠")
FACE_ACCS = ("안경", "선글라스")


def draw_head_acc(surf, cx, cy, hz, facing, head, face):
    """머리 중심 (cx, cy), 머리 바닥 높이 hz 기준으로 3D 박스를 쌓아 장식을 그린다.

    B(f, s, z, F, S, h, color) :
        f = 얼굴이 향한 방향(앞+/뒤-)으로의 중심 위치 (타일)
        s = 옆 방향 중심 위치 (타일)
        z = 머리 바닥 기준 높이 (px)
        F, S = 앞뒤 / 좌우 크기 (타일),  h = 높이 (px)
    """
    if head == "없음" and face == "없음":
        return
    fx, fy = FV[facing]
    vx, vy = -fy, fx
    horiz = facing in ("x+", "x-")
    toward = (fx + fy) > 0          # 얼굴 앞면이 카메라 쪽을 보고 있는가
    items = []

    def B(f, s, z, F, S, h, color, top=None):
        w, d = (F, S) if horiz else (S, F)
        ccx = cx + fx * f + vx * s
        ccy = cy + fy * f + vy * s
        items.append((ccx + ccy, z, (ccx - w / 2, ccy - d / 2, hz + z, w, d, h, color,
                                     top or shade(color, 1.12))))

    # ---------------- 머리 장식 ----------------
    if head == "리본":
        pink, pink_d, pink_l = (244, 160, 182), (226, 124, 152), (252, 190, 206)
        sc = 0.06                                  # 머리 옆쪽에 단 리본
        B(0.03, sc, 24, 0.07, 0.07, 8, pink_d)     # 매듭
        for sg in (1, -1):
            B(0.03, sc + sg * 0.085, 24, 0.09, 0.10, 6, pink)
            B(0.03, sc + sg * 0.095, 30, 0.075, 0.085, 3, pink_l)
    elif head == "모자":
        blue, blue_d, white = (112, 156, 232), (96, 138, 214), (250, 250, 253)
        B(0, 0, 22, 0.33, 0.33, 3, blue)                 # 모자 아랫단
        B(0.01, 0, 25, 0.29, 0.31, 4, white)             # 모자 몸통(하양)
        B(0.01, 0, 29, 0.21, 0.23, 2, white)             # 윗부분
        B(-0.13, 0, 25, 0.07, 0.31, 4, blue_d)           # 뒤쪽 파랑
        B(0.26, 0, 22, 0.20, 0.27, 2, blue)              # 챙
        if toward:
            B(0.158, 0, 26, 0.012, 0.05, 3, blue_d)      # 하트 표시(앞)
    elif head == "비니":
        dk, dk2, lt = (38, 34, 36), (30, 27, 29), (56, 51, 54)
        B(0, 0, 18, 0.34, 0.34, 6, dk2)                  # 접힌 단
        B(0, 0, 24, 0.32, 0.32, 4, dk, lt)
        B(0, 0, 28, 0.25, 0.25, 3, dk, lt)
        B(0, 0, 31, 0.16, 0.16, 2, dk, lt)
        if toward:
            B(0.172, 0.10, 19.5, 0.012, 0.055, 4, (232, 226, 234))   # 라벨
            B(0.176, 0.10, 20.5, 0.012, 0.03, 2, (150, 142, 152))
    elif head == "토끼머리띠":
        white, pink = (248, 243, 250), (246, 168, 188)
        B(-0.02, 0, 24, 0.05, 0.30, 2.5, (236, 228, 244))                 # 머리띠
        for sg in (1, -1):
            B(-0.02, sg * 0.085, 26.5, 0.055, 0.09, 14, white)            # 귀 아래
            B(-0.02, sg * 0.098, 40.5, 0.055, 0.08, 7, white)             # 귀 위(살짝 바깥으로)
            if toward:
                B(0.012, sg * 0.085, 28.5, 0.02, 0.045, 12, pink)         # 귀 안쪽 분홍

    # ---------------- 얼굴 장식 ----------------
    if face in FACE_ACCS:
        dark = (38, 33, 36)
        ff = 0.162                                       # 얼굴 앞면 바로 앞
        for sg in (1, -1):                               # 옆다리 (카메라 쪽에 보이는 쪽만)
            if sg * (vx + vy) > 0:
                B(0.03, sg * 0.16, 13, 0.27, 0.02, 1.6, dark)
        if toward:
            B(ff, 0, 13.5, 0.02, 0.035, 1.4, dark)       # 코다리
            for sg in (1, -1):
                B(ff, sg * 0.147, 13, 0.02, 0.03, 1.6, dark)   # 경첩
                sc = sg * 0.075
                if face == "안경":
                    B(ff, sc, 8.5, 0.02, 0.115, 1.4, dark)     # 아래
                    B(ff, sc, 15.1, 0.02, 0.115, 1.4, dark)    # 위
                    for s2 in (1, -1):
                        B(ff, sc + s2 * 0.0475, 8.5, 0.02, 0.02, 8, dark)
                else:
                    B(ff, sc, 9, 0.022, 0.115, 7.5, dark)      # 선글라스 렌즈
                    B(ff + 0.001, sc - sg * 0.02, 12, 0.024, 0.03, 2, (96, 90, 98))

    items.sort(key=lambda i: (i[0], i[1]))
    for _, _, (x, y, z, w, d, h, color, top) in items:
        draw_box(surf, x, y, z, w, d, h, color, top=top)


def draw_person(surf, px, py, z0, facing, pose, t, clothes="기본옷", head_acc="없음", face_acc="없음"):
    fx, fy = FV[facing]
    vx, vy = -fy, fx
    horiz = facing in ("x+", "x-")
    parts = []

    def dims(thin, wide):
        return (thin, wide) if horiz else (wide, thin)

    def add_box(cx, cy, z, thin, wide, h, color):
        w, d = dims(thin, wide)
        x, y = cx - w / 2, cy - d / 2
        parts.append(((x + w / 2 + y + d / 2, z),
                      lambda: draw_box(surf, x, y, z, w, d, h, color)))

    z = z0
    s = 0.0
    k = 0.0
    ub = 0
    mouth, eyes = "smile", "open"

    if pose == "walk":
        s = math.sin(t * 9)
        z += abs(math.cos(t * 9)) * 2
    if pose == "exercise":
        k = (1 + math.sin(t * 7)) / 2
        z += abs(math.sin(t * 7)) * 5

    # --- 다리 ---
    if pose == "toilet":
        seat = z + 13
        ub = -3
        for sign in (1, -1):
            lx, ly = px + vx * sign * 0.075, py + vy * sign * 0.075
            add_box(lx + fx * 0.14, ly + fy * 0.14, seat, 0.30, 0.10, 8, PANTS)
            add_box(lx + fx * 0.28, ly + fy * 0.28, z + 4, 0.10, 0.10, 12, PANTS)
            add_box(lx + fx * 0.30, ly + fy * 0.30, z, 0.14, 0.12, 4, SHOE)
    else:
        lat = 0.075 + 0.07 * k
        for sign in (1, -1):
            off = s * sign * 0.08
            lx = px + vx * sign * lat + fx * off
            ly = py + vy * sign * lat + fy * off
            add_box(lx, ly, z + 4, 0.10, 0.10, 16, PANTS)
            add_box(lx, ly, z, 0.115, 0.115, 4, SHOE)

    # --- 몸통 (옷) ---
    shirt_color = SHIRT
    if clothes == "빨간옷":
        shirt_color = (220, 80, 80)
    elif clothes == "초록옷":
        shirt_color = (90, 180, 110)
    elif clothes == "노란옷":
        shirt_color = (240, 190, 70)

    add_box(px, py, z + 20 + ub, 0.18, 0.34, 26, shirt_color)

    # --- 팔 ---
    arms = {1: (0.0, 0.0, 0.0), -1: (0.0, 0.0, 0.0)}
    if pose == "walk":
        arms = {1: (-s * 0.07, 0, 0), -1: (s * 0.07, 0, 0)}
    elif pose == "eat":
        e = (1 + math.sin(t * 5)) / 2
        arms = {1: (0.04 + 0.10 * e, 6 + 10 * e, 0), -1: (0, 0, 0)}
        mouth = "open" if e > 0.65 else "smile"
    elif pose == "play":
        arms = {1: (0.08, 14 + 6 * math.sin(t * 6), 0),
                -1: (0.08, 14 + 6 * math.sin(t * 6 + math.pi), 0)}
        mouth = "open"
    elif pose == "work":
        arms = {1: (0.14 + 0.02 * math.sin(t * 14), 4, -0.05),
                -1: (0.14 + 0.02 * math.sin(t * 14 + 1.6), 4, -0.05)}
    elif pose == "exercise":
        arms = {1: (0, 4 + 22 * k, 0.02 + 0.12 * k), -1: (0, 4 + 22 * k, 0.02 + 0.12 * k)}
        mouth = "open"
    elif pose == "wash":
        arms = {1: (0.04, 22 + 4 * math.sin(t * 8), -0.05),
                -1: (0.04, 22 + 4 * math.sin(t * 8 + math.pi), -0.05)}
        eyes = "closed"
    for sign, (fw, up, la) in arms.items():
        ax = px + vx * sign * (0.21 + la) + fx * fw
        ay = py + vy * sign * (0.21 + la) + fy * fw
        add_box(ax, ay, z + 22 + ub + up + 8, 0.09, 0.09, 14, shirt_color)
        add_box(ax, ay, z + 22 + ub + up, 0.09, 0.09, 8, SKIN)

    # --- 머리 ---
    hx, hy, hz = px, py, z + 46 + ub
    if pose == "work":
        hx += fx * 0.04
        hy += fy * 0.04
        hz -= 2
    hs = HEAD_S
    parts.append(((px + py, z + 46),
                  lambda: draw_head(surf, hx - hs / 2, hy - hs / 2, hz, hs, HEAD_PX, facing, "stand", eyes, mouth)))

    # --- 장식: 머리 바로 다음에 그려서 머리 위에 자연스럽게 얹힘 ---
    if head_acc != "없음" or face_acc != "없음":
        parts.append(((px + py + 0.001, z + 47),
                      lambda: draw_head_acc(surf, hx, hy, hz, facing, head_acc, face_acc)))

    # 그림자
    sx, sy = iso(px, py, z0)
    sh = pygame.Surface((46, 20), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 55), sh.get_rect())
    surf.blit(sh, sh.get_rect(center=(sx, sy)))

    for _, fn in sorted(parts, key=lambda p: p[0]):
        fn()


# ----------------------------------------------------------------------------
# 방 레이아웃 및 오브젝트 함수들
# ----------------------------------------------------------------------------
OBST = {
    "bed":      (3.45, 0.15, 4.85, 2.55),
    "toilet":   (1.55, 0.08, 2.05, 0.75),
    "sink":     (0.08, 1.55, 0.60, 2.15),
    "shower":   (0.05, 0.05, 1.25, 1.25),
    "wallA":    (2.40, 0.00, 2.50, 2.50),
    "wallB1":   (0.00, 2.40, 1.00, 2.50),
    "wallB2":   (2.00, 2.40, 2.50, 2.50),
    "counter":  (0.08, 3.00, 0.78, 5.00),
    "fridge":   (0.08, 5.10, 0.80, 5.80),
    "dining":   (1.50, 3.50, 2.30, 4.30),
    "desk":     (3.10, 3.80, 4.70, 4.50),
    "toybox":   (0.08, 6.70, 0.90, 7.50),
}
BX, BY = 3.45, 0.15
BED_IN = (3.5, 0.2, 4.8, 2.5)
BED_TOP = 18

HUBS = [(1.5, 3.0), (1.5, 1.85), (2.9, 3.0), (2.9, 2.0), (2.9, 1.0), (2.7, 3.9), (2.7, 4.7),
        (1.5, 4.9), (1.5, 5.6), (2.8, 5.3), (2.8, 7.3), (1.5, 7.3), (4.3, 5.0), (3.2, 6.4), (4.2, 3.2)]


def draw_bed(surf, pet):
    draw_box(surf, BX, BY - 0.1, 0, 1.4, 0.1, 34, WOOD_D)
    draw_box(surf, BX, BY, 0, 1.4, 2.4, 10, WOOD_D)
    draw_box(surf, BX + 0.05, BY + 0.05, 10, 1.3, 2.3, 8, (250, 248, 245))
    draw_box(surf, BX + 0.25, BY + 0.15, 18, 0.9, 0.5, 6, (255, 255, 255))
    if pet.sleeping:
        draw_head(surf, BX + 0.55, BY + 0.2, 24, 0.3, 12, "y+", "lying")
        draw_box(surf, BX + 0.1, BY + 0.6, 18, 1.2, 1.72, 13, (120, 170, 225), top=(150, 195, 240))
        draw_box(surf, BX + 0.1, BY + 0.6, 29, 1.2, 0.14, 2, (235, 245, 255))
    else:
        draw_box(surf, BX + 0.1, BY + 1.3, 18, 1.2, 1.0, 6, (120, 170, 225), top=(150, 195, 240))


def draw_kitchen(surf, pet):
    draw_box(surf, 0.08, 3.0, 0, 0.7, 2.0, 32, (236, 236, 240), top=(205, 210, 218))
    draw_box(surf, 0.18, 3.25, 32, 0.5, 0.55, 0.5, (90, 100, 112), outline=False)
    draw_box(surf, 0.12, 3.5, 32, 0.07, 0.07, 12, (180, 185, 192))
    draw_box(surf, 0.2, 4.35, 32, 0.28, 0.28, 10, (150, 155, 168))
    draw_box(surf, 0.2, 4.7, 32, 0.28, 0.2, 1, (50, 50, 56))
    draw_box(surf, 0.08, 3.0, 100, 0.45, 2.0, 34, (250, 246, 236), top=(232, 226, 210))


def draw_fridge(surf, pet):
    draw_box(surf, 0.08, 5.1, 0, 0.72, 0.7, 92, (232, 238, 244))
    draw_box(surf, 0.8, 5.2, 50, 0.04, 0.05, 20, (150, 155, 162))


def draw_dining(surf, pet):
    x0, y0, x1, y1 = OBST["dining"]
    for lx, ly in ((x0 + 0.05, y0 + 0.05), (x1 - 0.15, y0 + 0.05), (x0 + 0.05, y1 - 0.15), (x1 - 0.15, y1 - 0.15)):
        draw_box(surf, lx, ly, 0, 0.1, 0.1, 26, WOOD_D)
    draw_box(surf, x0, y0, 26, x1 - x0, y1 - y0, 4, WOOD_L)
    remain = 1.0
    if pet.state == "act" and pet.act == "eat":
        remain = max(0.0, 1 - pet.act_t / pet.DUR["eat"])
    draw_box(surf, x0 + 0.2, y0 + 0.12, 30, 0.42, 0.42, 2, (255, 255, 255))
    if remain > 0.05:
        draw_box(surf, x0 + 0.3, y0 + 0.22, 32, 0.22, 0.22, 3 + 7 * remain, (255, 250, 235), top=(255, 255, 255))
        draw_box(surf, x0 + 0.58, y0 + 0.24, 32, 0.14, 0.14, 4 * remain + 1, (220, 70, 70))
    draw_box(surf, x0 + 0.55, y0 + 0.55, 30, 0.14, 0.14, 8, (120, 190, 230))


def draw_desk(surf, pet):
    x0, y0, x1, y1 = OBST["desk"]
    for lx, ly in ((x0 + 0.05, y0 + 0.05), (x1 - 0.15, y0 + 0.05), (x0 + 0.05, y1 - 0.15), (x1 - 0.15, y1 - 0.15)):
        draw_box(surf, lx, ly, 0, 0.1, 0.1, 28, WOOD_D)
    draw_box(surf, x0, y0, 28, x1 - x0, y1 - y0, 4, WOOD_L)
    draw_box(surf, 3.65, 3.95, 32, 0.5, 0.33, 2, (190, 195, 205))
    draw_box(surf, 3.65, 4.28, 34, 0.5, 0.04, 20, (60, 65, 80))
    draw_box(surf, 4.4, 3.95, 32, 0.12, 0.12, 8, (235, 235, 240))
    draw_box(surf, 3.2, 4.0, 32, 0.3, 0.4, 2, (255, 255, 255))


def draw_toilet(surf, pet):
    draw_box(surf, 1.55, 0.08, 0, 0.5, 0.22, 30, (250, 250, 252))
    draw_box(surf, 1.55, 0.30, 0, 0.5, 0.45, 13, (250, 250, 252))
    draw_box(surf, 1.58, 0.33, 13, 0.44, 0.39, 2, (225, 235, 245))


def draw_sink(surf, pet):
    draw_box(surf, 0.08, 1.55, 0, 0.52, 0.6, 28, (240, 240, 245))
    draw_box(surf, 0.16, 1.65, 28, 0.36, 0.4, 0.5, (150, 190, 215), outline=False)
    draw_box(surf, 0.10, 1.8, 28, 0.06, 0.06, 10, (180, 185, 192))


def draw_shower_base(surf, pet):
    draw_box(surf, 0.05, 0.05, 0, 1.2, 1.2, 2, (190, 215, 230))
    draw_box(surf, 0.1, 0.1, 2, 0.06, 0.06, 112, (190, 195, 200))
    draw_box(surf, 0.1, 0.1, 108, 0.3, 0.3, 5, (205, 210, 216))


def draw_toybox(surf, pet):
    draw_box(surf, 0.08, 6.7, 0, 0.82, 0.8, 16, (240, 170, 60))
    draw_box(surf, 0.05, 6.67, 16, 0.88, 0.86, 3, (220, 140, 40))
    draw_box(surf, 0.2, 6.8, 19, 0.2, 0.2, 10, (235, 80, 80))
    draw_box(surf, 0.5, 7.05, 19, 0.2, 0.2, 10, (90, 140, 235))


def draw_dumbbell(surf, pet):
    draw_box(surf, 4.7, 6.85, 0, 0.12, 0.1, 10, (60, 60, 70))
    draw_box(surf, 4.7, 7.12, 0, 0.12, 0.1, 10, (60, 60, 70))
    draw_box(surf, 4.74, 6.95, 4, 0.04, 0.17, 3, (150, 150, 160))


def draw_wall_seg(surf, x, y, w, d):
    draw_box(surf, x, y, 0, w, d, PART_H, (246, 242, 226), top=(74, 76, 88), outline=False)


def make_glass():
    planes = [
        [iso(1.25, 0.05, 0), iso(1.25, 1.25, 0), iso(1.25, 1.25, 115), iso(1.25, 0.05, 115)],
        [iso(0.05, 1.25, 0), iso(0.5, 1.25, 0), iso(0.5, 1.25, 115), iso(0.05, 1.25, 115)],
    ]
    xs = [p[0] for pl in planes for p in pl]
    ys = [p[1] for pl in planes for p in pl]
    x0, y0 = int(min(xs)) - 2, int(min(ys)) - 2
    surf = pygame.Surface((int(max(xs)) - x0 + 4, int(max(ys)) - y0 + 4), pygame.SRCALPHA)
    for pl in planes:
        pts = [(p[0] - x0, p[1] - y0) for p in pl]
        pygame.draw.polygon(surf, (190, 225, 245, 85), pts)
        pygame.draw.polygon(surf, (140, 185, 215, 200), pts, 2)
    return surf, (x0, y0)


def build_background():
    rnd = random.Random(7)
    bg = pygame.Surface((W, H))
    bg.fill((70, 78, 96))

    poly(bg, [iso(NX, 0, 0), iso(NX, NY, 0), iso(NX, NY, -14), iso(NX, 0, -14)], (190, 150, 105), (150, 112, 75))
    poly(bg, [iso(0, NY, 0), iso(NX, NY, 0), iso(NX, NY, -14), iso(0, NY, -14)], (208, 168, 122), (150, 112, 75))

    for j in range(int(NY / 0.5)):
        y0 = j * 0.5
        c = tuple(v + rnd.randint(-7, 7) for v in WOOD)
        poly(bg, [iso(0, y0), iso(NX, y0), iso(NX, y0 + 0.5), iso(0, y0 + 0.5)], c)
        pygame.draw.line(bg, (196, 158, 112), iso(0, y0), iso(NX, y0), 1)
        xs = rnd.uniform(0.6, 1.8)
        while xs < NX:
            pygame.draw.line(bg, (196, 158, 112), iso(xs, y0), iso(xs, y0 + 0.5), 1)
            xs += rnd.uniform(1.6, 2.6)
        gx = rnd.uniform(0.2, NX - 2)
        pygame.draw.line(bg, shade(c, 1.06), iso(gx, y0 + 0.2), iso(gx + 1.2, y0 + 0.2), 1)

    for i in range(6):
        for j in range(6):
            col = (226, 234, 238) if (i + j) % 2 == 0 else (240, 245, 247)
            poly(bg, [iso(i * 0.4, j * 0.4), iso(i * 0.4 + 0.4, j * 0.4),
                      iso(i * 0.4 + 0.4, j * 0.4 + 0.4), iso(i * 0.4, j * 0.4 + 0.4)], col)

    rx0, ry0, rx1, ry1 = 1.3, 5.8, 3.1, 7.6
    poly(bg, [iso(rx0, ry0), iso(rx1, ry0), iso(rx1, ry1), iso(rx0, ry1)], (214, 120, 120), (160, 80, 80))
    m = 0.15
    poly(bg, [iso(rx0 + m, ry0 + m), iso(rx1 - m, ry0 + m), iso(rx1 - m, ry1 - m), iso(rx0 + m, ry1 - m)], (244, 214, 190))
    m = 0.4
    poly(bg, [iso(rx0 + m, ry0 + m), iso(rx1 - m, ry0 + m), iso(rx1 - m, ry1 - m), iso(rx0 + m, ry1 - m)], (230, 150, 140))

    mx0, my0, mx1, my1 = 3.45, 5.5, 4.65, 7.4
    poly(bg, [iso(mx0, my0), iso(mx1, my0), iso(mx1, my1), iso(mx0, my1)], (96, 138, 190), (70, 105, 150))
    poly(bg, [iso(mx0 + 0.1, my0 + 0.1), iso(mx1 - 0.1, my0 + 0.1), iso(mx1 - 0.1, my1 - 0.1), iso(mx0 + 0.1, my1 - 0.1)],
         (132, 175, 222))

    poly(bg, [iso(0, 0, 0), iso(0, NY, 0), iso(0, NY, WALL_H), iso(0, 0, WALL_H)], IVORY_L, (214, 206, 180))
    poly(bg, [iso(0, 0, 0), iso(NX, 0, 0), iso(NX, 0, WALL_H), iso(0, 0, WALL_H)], IVORY_R, (214, 206, 180))
    for i in range(1, NY * 2):
        pygame.draw.line(bg, shade(IVORY_L, 0.975), iso(0, i * 0.5, 10), iso(0, i * 0.5, WALL_H), 1)
    for i in range(1, NX * 2):
        pygame.draw.line(bg, shade(IVORY_R, 0.98), iso(i * 0.5, 0, 10), iso(i * 0.5, 0, WALL_H), 1)
    poly(bg, [iso(0, 0, 0), iso(0, NY, 0), iso(0, NY, 10), iso(0, 0, 10)], (226, 216, 190), (190, 178, 150))
    poly(bg, [iso(0, 0, 0), iso(NX, 0, 0), iso(NX, 0, 10), iso(0, 0, 10)], (236, 227, 202), (190, 178, 150))
    pygame.draw.line(bg, (196, 186, 160), iso(0, 0, 0), iso(0, 0, WALL_H), 2)
    pygame.draw.line(bg, (90, 92, 104), iso(0, NY, WALL_H), iso(0, 0, WALL_H), 3)
    pygame.draw.line(bg, (90, 92, 104), iso(0, 0, WALL_H), iso(NX, 0, WALL_H), 3)

    wx0, wx1, wz0, wz1 = 3.55, 4.75, 70, 135
    poly(bg, [iso(wx0, 0, wz0), iso(wx1, 0, wz0), iso(wx1, 0, wz1), iso(wx0, 0, wz1)], (255, 255, 255), (190, 180, 160))
    gx0, gx1 = wx0 + 0.06, wx1 - 0.06
    poly(bg, [iso(gx0, 0, wz0 + 6), iso(gx1, 0, wz0 + 6), iso(gx1, 0, wz1 - 6), iso(gx0, 0, wz1 - 6)], (176, 218, 245))
    mid = (wx0 + wx1) / 2
    pygame.draw.line(bg, (255, 255, 255), iso(mid, 0, wz0 + 6), iso(mid, 0, wz1 - 6), 3)
    pygame.draw.line(bg, (255, 255, 255), iso(gx0, 0, (wz0 + wz1) / 2), iso(gx1, 0, (wz0 + wz1) / 2), 3)

    poly(bg, [iso(0, 1.6, 78), iso(0, 2.1, 78), iso(0, 2.1, 125), iso(0, 1.6, 125)], (255, 255, 255), (170, 170, 180))
    poly(bg, [iso(0, 1.64, 82), iso(0, 2.06, 82), iso(0, 2.06, 121), iso(0, 1.64, 121)], (200, 228, 240))

    poly(bg, [iso(0, 6.0, 78), iso(0, 7.1, 78), iso(0, 7.1, 128), iso(0, 6.0, 128)], (150, 110, 80), (110, 78, 55))
    poly(bg, [iso(0, 6.1, 84), iso(0, 7.0, 84), iso(0, 7.0, 122), iso(0, 6.1, 122)], (255, 236, 180))
    poly(bg, [iso(0, 6.1, 84), iso(0, 7.0, 84), iso(0, 6.55, 106)], (120, 190, 130))
    pygame.draw.circle(bg, (255, 170, 90), iso(0, 6.8, 113), 6)
    return bg


# ----------------------------------------------------------------------------
# 경로 탐색
# ----------------------------------------------------------------------------
def blocked(px, py, m=0.22):
    for x0, y0, x1, y1 in OBST.values():
        if x0 - m <= px <= x1 + m and y0 - m <= py <= y1 + m:
            return True
    return False


def seg_clear(a, b):
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.1))
    for i in range(n + 1):
        if blocked(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n):
            return False
    return True


_ADJ = None


def _adj():
    global _ADJ
    if _ADJ is None:
        _ADJ = {i: [] for i in range(len(HUBS))}
        for i, a in enumerate(HUBS):
            for j in range(i + 1, len(HUBS)):
                b = HUBS[j]
                if seg_clear(a, b):
                    d = math.hypot(a[0] - b[0], a[1] - b[1])
                    _ADJ[i].append((j, d))
                    _ADJ[j].append((i, d))
    return _ADJ


def plan(s, g):
    s, g = tuple(s), tuple(g)
    if seg_clear(s, g):
        return [g]
    adj = _adj()
    dist, prev, heap = {}, {}, []
    for i, h in enumerate(HUBS):
        if seg_clear(s, h):
            d = math.hypot(h[0] - s[0], h[1] - s[1])
            dist[i] = d
            heapq.heappush(heap, (d, i))
    goal_links = {i: math.hypot(h[0] - g[0], h[1] - g[1]) for i, h in enumerate(HUBS) if seg_clear(h, g)}
    best, best_i = None, None
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist.get(i, 1e9):
            continue
        if i in goal_links and (best is None or d + goal_links[i] < best):
            best, best_i = d + goal_links[i], i
        for j, w in adj[i]:
            if d + w < dist.get(j, 1e9):
                dist[j] = d + w
                prev[j] = i
                heapq.heappush(heap, (d + w, j))
    if best_i is None:
        return None
    path, i = [g], best_i
    while True:
        path.append(HUBS[i])
        if i not in prev:
            break
        i = prev[i]
    path.reverse()
    return path


# ----------------------------------------------------------------------------
# 캐릭터 로직
# ----------------------------------------------------------------------------
ACTS = ["eat", "sleep", "wash", "play", "toilet", "work", "exercise"]
NEED_ACT = {"food": "eat", "energy": "sleep", "hygiene": "wash", "fun": "play", "bladder": "toilet"}
STAT_KEYS = ["food", "energy", "hygiene", "fun", "bladder"]


class Pet:
    SPOTS = {
        "eat":      ((1.9, 3.05), "y+", None),
        "sleep":    ((4.15, 1.3), "y+", (3.0, 1.3)),
        "wash":     ((0.65, 0.65), "y+", (0.95, 1.75)),
        "play":     ((2.2, 6.5), "y+", None),
        "toilet":   ((1.8, 0.55), "y+", (1.8, 1.4)),
        "work":     ((3.9, 3.3), "y+", None),
        "exercise": ((4.05, 6.2), "y+", None),
    }
    DUR = {"eat": 6.0, "sleep": 10.0, "wash": 6.0, "play": 8.0, "toilet": 4.0, "work": 10.0, "exercise": 8.0}
    SPEED = 1.3

    def __init__(self):
        self.pos = [1.5, 3.0]
        self.z = 0.0
        self.facing = "y+"
        self.stats = {"food": 75.0, "energy": 80.0, "hygiene": 70.0, "fun": 70.0, "bladder": 80.0}
        self.level, self.exp, self.coins = 1, 0.0, 0
        self.clothes = "기본옷"
        self.owned = {"기본옷"}   # 보유 중인 옷/장식 (상점에서 구매하면 추가)
        self.head_acc = "없음"   # 리본 / 모자 / 비니 / 토끼머리띠
        self.face_acc = "없음"   # 안경 / 선글라스
        self.state = "idle"
        self.act = None
        self.act_t = 0.0
        self.pending = None
        self.path = []
        self.timer = 1.5
        self.t = 0.0
        self.levelup = 0.0

    @property
    def sleeping(self):
        return self.state == "act" and self.act == "sleep"

    def decide(self):
        low_v, low_k = min((v, k) for k, v in self.stats.items())
        if low_v < 30:
            self.go_activity(NEED_ACT[low_k])
            return
        r = random.random()
        if r < 0.55:
            self.wander()
        elif r < 0.80:
            self.idle(random.uniform(1.5, 4.0))
        else:
            self.go_activity(random.choice(["play", "work", "work", "exercise"]))

    def idle(self, sec):
        self.state, self.timer = "idle", sec

    def wander(self):
        for _ in range(80):
            q = (random.uniform(0.6, NX - 0.6), random.uniform(0.6, NY - 0.6))
            if blocked(*q) or math.hypot(q[0] - self.pos[0], q[1] - self.pos[1]) < 1.2:
                continue
            path = plan(self.pos, q)
            if path is None and blocked(*self.pos):
                self.unstick()
                path = plan(self.pos, q)
            if path:
                self.path, self.pending, self.state = path, None, "walk"
                return
        self.idle(1.5)

    def go_activity(self, act):
        if self.state == "act":
            self.finish_act(done=False)
        spot, _, approach = self.SPOTS[act]
        path = plan(self.pos, approach or spot)
        if path is None:
            self.unstick()
            path = plan(self.pos, approach or spot)
            if path is None:
                self.idle(1.0)
                return
        self.path = path + ([spot] if approach else [])
        self.pending = act
        self.state = "walk"

    def unstick(self):
        h = min(HUBS, key=lambda q: math.hypot(q[0] - self.pos[0], q[1] - self.pos[1]))
        self.pos = list(h)
        self.path = []

    def start_act(self, act):
        spot, face, _ = self.SPOTS[act]
        self.pos = list(spot)
        self.facing = face
        self.state, self.act, self.act_t, self.pending = "act", act, 0.0, None
        self.path = []

    def finish_act(self, done=True):
        a = self.act
        if done:
            self.exp += {"work": 25, "exercise": 20}.get(a, 15)
            if a == "work":
                self.coins += 20 + self.level * 5
            need = 60 + self.level * 20
            if self.exp >= need:
                self.exp -= need
                self.level += 1
                self.levelup = 2.5
        approach = self.SPOTS[a][2] if a else None
        if approach:
            self.pos = list(approach)
            self.z = 0.0
        self.act = None
        self.idle(random.uniform(1.0, 2.0))

    def update(self, dt):
        self.t += dt
        self.levelup = max(0.0, self.levelup - dt)
        decay = {"food": 0.8, "energy": 0.5, "hygiene": 0.45, "fun": 0.7, "bladder": 0.6}
        mult = 0.4 if self.state == "act" else 1.0
        for k, v in decay.items():
            self.stats[k] -= v * mult * dt

        if self.state == "idle":
            self.timer -= dt
            if self.timer <= 0:
                if self.path:
                    self.state = "walk"
                else:
                    self.decide()
        elif self.state == "walk":
            self.move(dt)
            if self.state == "walk" and random.random() < 0.18 * dt:
                self.idle(random.uniform(0.8, 2.2))
        elif self.state == "act":
            self.act_t += dt
            st, a = self.stats, self.act
            if a == "eat":
                st["food"] += 14 * dt
                st["bladder"] -= 1.5 * dt
            elif a == "sleep":
                st["energy"] += 11 * dt
            elif a == "wash":
                st["hygiene"] += 18 * dt
            elif a == "toilet":
                st["bladder"] += 25 * dt
            elif a == "play":
                st["fun"] += 11 * dt
                st["energy"] -= 1.2 * dt
                st["food"] -= 0.8 * dt
            elif a == "work":
                st["energy"] -= 2.2 * dt
                st["fun"] -= 2.0 * dt
                st["food"] -= 0.6 * dt
            elif a == "exercise":
                st["energy"] -= 3.0 * dt
                st["food"] -= 2.2 * dt
                st["hygiene"] -= 2.5 * dt
                st["fun"] += 3.0 * dt
            if self.act_t >= self.DUR[a]:
                self.finish_act()

        for k in self.stats:
            self.stats[k] = max(0.0, min(100.0, self.stats[k]))

        in_bed = (BED_IN[0] <= self.pos[0] <= BED_IN[2] and BED_IN[1] <= self.pos[1] <= BED_IN[3])
        tz = BED_TOP if in_bed else 0.0
        self.z += (tz - self.z) * min(1.0, dt * 10)

    def move(self, dt):
        tx, ty = self.path[0]
        dx, dy = tx - self.pos[0], ty - self.pos[1]
        dist = math.hypot(dx, dy)
        step = self.SPEED * dt
        if dist <= step:
            self.pos = [tx, ty]
            self.path.pop(0)
            if not self.path:
                if self.pending:
                    self.start_act(self.pending)
                else:
                    self.idle(random.uniform(1.0, 3.0))
            return
        self.pos[0] += dx / dist * step
        self.pos[1] += dy / dist * step
        ax, ay = abs(dx), abs(dy)
        if self.facing[0] == "x" and ay > ax * 1.25:
            self.facing = "y+" if dy > 0 else "y-"
        elif self.facing[0] == "y" and ax > ay * 1.25:
            self.facing = "x+" if dx > 0 else "x-"
        elif self.facing[0] == "x":
            self.facing = "x+" if dx > 0 else "x-"
        else:
            self.facing = "y+" if dy > 0 else "y-"

    def pose(self):
        if self.state == "walk":
            return "walk"
        if self.state == "act":
            return self.act
        return "stand"


# ----------------------------------------------------------------------------
# 폰트 및 다국어 지원
# ----------------------------------------------------------------------------
KO = {
    "title": "나의 원룸 캐릭터",
    "food": "식욕", "energy": "에너지", "hygiene": "청결", "fun": "재미", "bladder": "용변",
    "eat": "밥먹기", "sleep": "자기", "wash": "씻기", "play": "놀기",
    "toilet": "화장실", "work": "일하기", "exercise": "운동하기",
    "idle": "멈춰 있는 중", "walk": "돌아다니는 중",
    "act_eat": "밥 먹는 중", "act_sleep": "자는 중", "act_wash": "샤워 중", "act_play": "노는 중",
    "act_toilet": "볼일 보는 중", "act_work": "일하는 중", "act_exercise": "운동하는 중",
    "say_eat": "냠냠!", "say_sleep": "Zzz...", "say_wash": "개운하다~", "say_play": "와~ 신난다!",
    "say_toilet": "후...", "say_work": "일하는 중...", "say_exercise": "하나, 둘!",
    "need_food": "배고파...", "need_energy": "졸려...", "need_hygiene": "씻고 싶어...",
    "need_fun": "심심해...", "need_bladder": "화장실 급해!",
    "levelup": "레벨 업!", "status": "상태", "coins": "코인",
}
EN = {
    "title": "My Studio Pet",
    "food": "Hunger", "energy": "Energy", "hygiene": "Clean", "fun": "Fun", "bladder": "Bladder",
    "eat": "Eat", "sleep": "Sleep", "wash": "Wash", "play": "Play",
    "toilet": "Toilet", "work": "Work", "exercise": "Workout",
    "idle": "Standing still", "walk": "Wandering",
    "act_eat": "Eating", "act_sleep": "Sleeping", "act_wash": "Showering", "act_play": "Playing",
    "act_toilet": "In the toilet", "act_work": "Working", "act_exercise": "Exercising",
    "say_eat": "Yum!", "say_sleep": "Zzz...", "say_wash": "Fresh~", "say_play": "Wheee!",
    "say_toilet": "Phew...", "say_work": "Typing...", "say_exercise": "One, two!",
    "need_food": "Hungry...", "need_energy": "Sleepy...", "need_hygiene": "Need a shower...",
    "need_fun": "Bored...", "need_bladder": "Gotta go!",
    "levelup": "LEVEL UP!", "status": "Status", "coins": "Coins",
}
KOREAN_FONTS = ["malgungothic", "applegothic", "applesdgothicneo", "nanumgothic", "nanumbarungothic",
                "notosanscjkkr", "notosanskr", "notosanscjk", "notosanscjkkrregular",
                "notosanscjksc", "droidsansfallback", "gulim", "dotum", "unifont"]


def load_font(size, bold=False):
    for name in KOREAN_FONTS:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            try:
                return pygame.font.Font(path, size), True
            except Exception:
                pass
    return pygame.font.Font(None, size + 6), False


# ----------------------------------------------------------------------------
# 옷장 데이터
# ----------------------------------------------------------------------------
# (이름, 슬롯, 아이콘 파일)  - 슬롯: head(머리) / face(얼굴), 슬롯마다 1개씩 동시 착용 가능
ACC_ITEMS = [
    ("리본",       "head", "장식_리본.png"),
    ("모자",       "head", "장식_모자.png"),
    ("비니",       "head", "장식_비니.png"),
    ("토끼머리띠", "head", "장식_토끼머리띠.png"),
    ("안경",       "face", "장식_안경.png"),
    ("선글라스",   "face", "장식_선글라스.png"),
]


CLOTHES_COLORS = {"기본옷": (92, 170, 230), "빨간옷": (220, 80, 80),
                  "초록옷": (90, 180, 110), "노란옷": (240, 190, 70)}


def load_icon(filename, box=(74, 58)):
    """이 파이썬 파일과 같은 폴더의 PNG 이미지를 읽어 옷장 아이콘으로 표시합니다."""
    image_path = os.path.join(IMAGE_DIR, filename)
    try:
        img = pygame.image.load(image_path).convert_alpha()
    except (FileNotFoundError, pygame.error) as exc:
        print(f"[옷장 이미지] {filename} 파일을 불러올 수 없습니다: {exc}", file=sys.stderr)
        return None
    iw, ih = img.get_size()
    k = min(box[0] / iw, box[1] / ih)
    return pygame.transform.smoothscale(img, (max(1, int(iw * k)), max(1, int(ih * k))))


def draw_cloth_preview(surf, rect, color):
    """옷 카드용 작은 미리보기 (머리 + 옷 입은 몸통 + 바지)"""
    cx = rect.centerx
    pygame.draw.rect(surf, PANTS, (cx - 7, rect.bottom - 9, 14, 9))
    pygame.draw.rect(surf, color, (cx - 9, rect.y + 13, 18, 17), border_radius=3)
    pygame.draw.rect(surf, color, (cx - 14, rect.y + 14, 5, 13), border_radius=2)
    pygame.draw.rect(surf, color, (cx + 9, rect.y + 14, 5, 13), border_radius=2)
    pygame.draw.rect(surf, SKIN, (cx - 7, rect.y + 1, 14, 12), border_radius=3)
    pygame.draw.rect(surf, HAIR, (cx - 7, rect.y + 1, 14, 4), border_radius=2)


# ----------------------------------------------------------------------------
# 게임 클래스
# ----------------------------------------------------------------------------
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.bg = build_background()
        self.glass, self.glass_pos = make_glass()
        self.pet = Pet()
        self.f_s, ok = load_font(16)
        self.f_m, _ = load_font(19, True)
        self.f_l, _ = load_font(28, True)
        self.L = KO if ok else EN

        self.buttons = []
        bw, bh, gap = 120, 46, 8
        # 기존 1~7번 버튼과 옷장 버튼까지 총 8개가 한 줄에 들어가도록 정렬
        total_width = 8 * bw + 7 * gap
        x0 = (W - total_width) // 2
        for i, a in enumerate(ACTS):
            self.buttons.append((a, pygame.Rect(x0 + i * (bw + gap), H - 74, bw, bh)))

        # 옷장 버튼은 8번째 버튼으로 기존 버튼과 같은 줄에 배치
        self.closet_btn_rect = pygame.Rect(x0 + 7 * (bw + gap), H - 74, bw, bh)

        # 옷장 팝업 상태 관리
        self.closet_open = False
        self.closet_tab = "clothes"  # "clothes" 또는 "accessory"

        self.available_clothes = ["기본옷", "빨간옷", "초록옷", "노란옷"]
        self.icons = {name: load_icon(fn) for name, _, fn in ACC_ITEMS}

        # 상점: 옷 10코인, 머리/얼굴 장식 50코인
        self.f_xs, _ = load_font(12)
        self.shop_msg, self.shop_msg_until = "", 0
        self.shop_open = False
        self.shop_category = "clothes"  # clothes / head / face
        self.shop_items = ([(n, "cloth", 10) for n in self.available_clothes if n != "기본옷"] +
                           [(n, slot, 50) for n, slot, _ in ACC_ITEMS])
        self.shop_panel = pygame.Rect(W // 2 - 260, H // 2 - 245, 520, 490)
        self.shop_button_rect = pygame.Rect(16, 318, 236, 44)
        self.shop_close_rect = pygame.Rect(self.shop_panel.right - 42, self.shop_panel.y + 8, 30, 30)
        self.shop_category_rects = {
            "clothes": pygame.Rect(self.shop_panel.x + 12, self.shop_panel.y + 48, 150, 34),
            "head": pygame.Rect(self.shop_panel.x + 170, self.shop_panel.y + 48, 150, 34),
            "face": pygame.Rect(self.shop_panel.x + 328, self.shop_panel.y + 48, 180, 34),
        }
        self.shop_item_rects = []
        self.shop_buy_rects = []

        self.static = [
            (2.45, draw_bed), (3.3, draw_kitchen), (6.4, draw_fridge), (5.8, draw_dining),
            (8.05, draw_desk), (2.2, draw_toilet), (2.2, draw_sink), (1.0, draw_shower_base),
            (7.4, draw_toybox), (11.9, draw_dumbbell),
        ]
        self.walls = []
        for y0 in (0.0, 0.5, 1.0, 1.5, 2.0):
            self.walls.append((2.45 + y0 + 0.25, (2.4, y0, 0.1, 0.5)))
        for x0 in (0.0, 0.5):
            self.walls.append((x0 + 0.25 + 2.45, (x0, 2.4, 0.5, 0.1)))
        self.walls.append((2.25 + 2.45, (2.0, 2.4, 0.5, 0.1)))

    def current_shop_items(self):
        if self.shop_category == "clothes":
            return [it for it in self.shop_items if it[1] == "cloth"]
        return [it for it in self.shop_items if it[1] == self.shop_category]

    def shop_layout(self):
        items = self.current_shop_items()
        cards, buys = [], []
        for i in range(len(items)):
            col, row = i % 2, i // 2
            x = self.shop_panel.x + 92 + col * 170
            y = self.shop_panel.y + 96 + row * 146
            cards.append(pygame.Rect(x, y, 150, 136))
            buys.append(pygame.Rect(x + 12, y + 108, 126, 22))
        return items, cards, buys

    def owned_clothes(self):
        return [c for c in self.available_clothes if c in self.pet.owned]

    def owned_accs(self):
        return [it for it in ACC_ITEMS if it[0] in self.pet.owned]

    def buy(self, name, price):
        p = self.pet
        if name in p.owned:
            msg = "이미 가지고 있어요"
        elif p.coins < price:
            msg = "코인이 부족해요 (%d 필요)" % price
        else:
            p.coins -= price
            p.owned.add(name)
            msg = "%s 구매 완료!" % name
        self.shop_msg, self.shop_msg_until = msg, pygame.time.get_ticks() + 2200

    # ---- 옷장 레이아웃 (그리기/클릭 공용) ----
    def closet_layout(self):
        popup = pygame.Rect(W // 2 - 230, H // 2 - 220, 460, 440)
        return {
            "popup": popup,
            "tab_clothes": pygame.Rect(popup.x + 30, popup.y + 64, 190, 36),
            "tab_acc": pygame.Rect(popup.x + 240, popup.y + 64, 190, 36),
            "clothes": [pygame.Rect(popup.x + 30 + (i % 2) * 210, popup.y + 122 + (i // 2) * 60, 190, 48)
                        for i in range(len(self.owned_clothes()))],
            "acc": [pygame.Rect(popup.x + 28 + (i % 3) * 138, popup.y + 116 + (i // 3) * 120, 128, 110)
                    for i in range(len(self.owned_accs()))],
            "reset": pygame.Rect(popup.x + 90, popup.bottom - 58, 120, 36),
            "close": pygame.Rect(popup.x + 250, popup.bottom - 58, 120, 36),
        }

    def equip(self, name, slot):
        """같은 아이템을 다시 누르면 벗고, 다른 걸 누르면 같은 슬롯끼리 교체"""
        attr = "head_acc" if slot == "head" else "face_acc"
        setattr(self.pet, attr, "없음" if getattr(self.pet, attr) == name else name)

    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.closet_open:
                    self.closet_open = False
                    return True
                if self.shop_open:
                    self.shop_open = False
                    return True
                return False
            if not self.closet_open and not self.shop_open:
                keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6, pygame.K_7]
                if e.key in keys:
                    self.pet.go_activity(ACTS[keys.index(e.key)])
                elif e.key == pygame.K_8:
                    self.closet_open = True

        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            pos = e.pos

            # --- 상점 팝업이 열려 있을 때의 클릭 처리 ---
            if self.shop_open:
                if self.shop_close_rect.collidepoint(pos):
                    self.shop_open = False
                    return True
                if not self.shop_panel.collidepoint(pos):
                    self.shop_open = False
                    return True
                for category, rect in self.shop_category_rects.items():
                    if rect.collidepoint(pos):
                        self.shop_category = category
                        return True
                items, _, buy_rects = self.shop_layout()
                for (name, kind, price), buy_rect in zip(items, buy_rects):
                    if buy_rect.collidepoint(pos):
                        if name not in self.pet.owned:
                            self.buy(name, price)
                        return True
                return True

            # --- 1. 옷장이 이미 열려 있을 때의 클릭 처리 ---
            if self.closet_open:
                lay = self.closet_layout()

                if lay["tab_clothes"].collidepoint(pos):
                    self.closet_tab = "clothes"
                    return True
                if lay["tab_acc"].collidepoint(pos):
                    self.closet_tab = "accessory"
                    return True
                if lay["close"].collidepoint(pos):
                    self.closet_open = False
                    return True
                if lay["reset"].collidepoint(pos):
                    if self.closet_tab == "clothes":
                        self.pet.clothes = "기본옷"
                    else:
                        self.pet.head_acc = "없음"
                        self.pet.face_acc = "없음"
                    return True

                if self.closet_tab == "clothes":
                    for c_name, r in zip(self.owned_clothes(), lay["clothes"]):
                        if r.collidepoint(pos):
                            self.pet.clothes = c_name
                            return True
                else:
                    for (name, slot, _), r in zip(self.owned_accs(), lay["acc"]):
                        if r.collidepoint(pos):
                            self.equip(name, slot)
                            return True

                # 팝업 외부 바깥 영역 클릭 시 닫기
                if not lay["popup"].collidepoint(pos):
                    self.closet_open = False
                return True

            # --- 2. 옷장이 닫혀 있을 때의 클릭 처리 ---
            else:
                if self.closet_btn_rect.collidepoint(pos):
                    self.closet_open = True
                    return True

                if self.shop_button_rect.collidepoint(pos):
                    self.shop_open = True
                    return True

                for a, r in self.buttons:
                    if r.collidepoint(pos):
                        self.pet.go_activity(a)
                        return True
        return True

    def bubble_text(self):
        p = self.pet
        if p.state == "act":
            return self.L["say_" + p.act]
        low_v, low_k = min((v, k) for k, v in p.stats.items())
        if low_v < 25:
            return self.L["need_" + low_k]
        return None

    def draw_water(self):
        p = self.pet
        if not (p.state == "act" and p.act == "wash"):
            return
        for i in range(14):
            ox = ((i * 37) % 10 - 5) / 22.0
            oy = ((i * 53) % 10 - 5) / 22.0
            zz = 108 - ((p.t * 90 + i * 23) % 106)
            a = iso(0.25 + ox + 0.3, 0.25 + oy + 0.3, zz)
            b = iso(0.25 + ox + 0.3, 0.25 + oy + 0.3, zz - 6)
            pygame.draw.line(self.screen, (150, 205, 245), a, b, 2)

    def draw(self):
        s, p = self.screen, self.pet
        s.blit(self.bg, (0, 0))

        ents = [(k, (lambda f=f: f(s, p))) for k, f in self.static]
        for k, (x, y, w, d) in self.walls:
            ents.append((k, (lambda x=x, y=y, w=w, d=d: draw_wall_seg(s, x, y, w, d))))
        ents.append((2.6, lambda: (self.draw_water(), s.blit(self.glass, self.glass_pos))))

        if p.state == "act" and p.act == "play":
            bx, by = p.pos[0], p.pos[1] + 0.5
            bz = 6 + abs(math.sin(p.t * 5)) * 40
            ents.append((p.pos[0] + p.pos[1] + 0.5, lambda: draw_ball(s, bx, by, bz, 9, (255, 110, 90))))
        else:
            ents.append((8.9, lambda: draw_ball(s, 2.7, 6.2, 0, 9, (255, 110, 90))))

        if not p.sleeping:
            ents.append((p.pos[0] + p.pos[1] + 0.01,
                         lambda: draw_person(s, p.pos[0], p.pos[1], p.z, p.facing, p.pose(), p.t,
                                             p.clothes, p.head_acc, p.face_acc)))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn()

        txt = self.bubble_text()
        if txt:
            # 토끼 귀처럼 키가 큰 장식을 쓰면 말풍선을 조금 더 위로
            extra = 14 if p.head_acc == "토끼머리띠" else (6 if p.head_acc else 0)
            head = iso(p.pos[0], p.pos[1], (p.z if not p.sleeping else BED_TOP) + 88 + extra)
            self.bubble(txt, head)

        self.draw_ui()

        if self.closet_open:
            self.draw_closet_popup()

    def bubble(self, text, pos):
        s = self.screen
        img = self.f_s.render(text, True, (50, 50, 60))
        box = pygame.Rect(0, 0, img.get_width() + 20, img.get_height() + 14)
        box.midbottom = (pos[0], pos[1] - 8)
        pygame.draw.rect(s, (255, 255, 255), box, border_radius=10)
        pygame.draw.rect(s, (120, 120, 140), box, 2, border_radius=10)
        pygame.draw.polygon(s, (255, 255, 255), [(pos[0] - 6, box.bottom - 1), (pos[0] + 6, box.bottom - 1),
                                                 (pos[0], box.bottom + 8)])
        s.blit(img, img.get_rect(center=box.center))

    def draw_closet_popup(self):
        s, p = self.screen, self.pet
        lay = self.closet_layout()
        popup = lay["popup"]

        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        s.blit(overlay, (0, 0))

        pygame.draw.rect(s, (35, 40, 55), popup, border_radius=16)
        pygame.draw.rect(s, (120, 140, 190), popup, 3, border_radius=16)

        title_img = self.f_m.render("옷장", True, (255, 255, 255))
        s.blit(title_img, title_img.get_rect(center=(popup.centerx, popup.y + 30)))

        is_c = (self.closet_tab == "clothes")
        for rect, label, on in ((lay["tab_clothes"], "옷", is_c), (lay["tab_acc"], "장식", not is_c)):
            pygame.draw.rect(s, (90, 130, 200) if on else (60, 70, 95), rect, border_radius=8)
            pygame.draw.rect(s, (200, 220, 255) if on else (100, 110, 135), rect, 2, border_radius=8)
            img = self.f_s.render(label, True, (255, 255, 255))
            s.blit(img, img.get_rect(center=rect.center))

        if is_c:
            for c_name, r in zip(self.owned_clothes(), lay["clothes"]):
                selected = (p.clothes == c_name)
                pygame.draw.rect(s, (110, 170, 110) if selected else (70, 78, 100), r, border_radius=10)
                pygame.draw.rect(s, (255, 255, 255) if selected else (110, 120, 150), r, 2, border_radius=10)
                plate = pygame.Rect(r.x + 8, r.y + 4, 40, 40)
                pygame.draw.rect(s, (238, 240, 248), plate, border_radius=8)
                draw_cloth_preview(s, plate, CLOTHES_COLORS[c_name])
                img = self.f_s.render(c_name, True, (255, 255, 255))
                s.blit(img, img.get_rect(midleft=(r.x + 60, r.centery)))
        else:
            for (name, slot, _), r in zip(self.owned_accs(), lay["acc"]):
                selected = (p.head_acc == name) or (p.face_acc == name)
                pygame.draw.rect(s, (110, 170, 110) if selected else (70, 78, 100), r, border_radius=12)
                pygame.draw.rect(s, (255, 255, 255) if selected else (110, 120, 150), r, 2, border_radius=12)
                # 아이콘 (흰 바탕 카드 위에 올려 어두운 비니/선글라스도 잘 보이게)
                plate = pygame.Rect(0, 0, r.width - 16, 72)
                plate.midtop = (r.centerx, r.y + 8)
                pygame.draw.rect(s, (238, 240, 248), plate, border_radius=8)
                icon = self.icons.get(name)
                if icon:
                    s.blit(icon, icon.get_rect(center=plate.center))
                label = self.f_s.render(name, True, (255, 255, 255))
                s.blit(label, label.get_rect(center=(r.centerx, r.bottom - 15)))

            if not self.owned_accs():
                em = self.f_s.render("보유한 장식이 없어요. 상점에서 구매해 보세요!", True, (200, 205, 225))
                s.blit(em, em.get_rect(center=(popup.centerx, popup.y + 200)))
            tip = self.f_s.render("머리 1개 + 얼굴 1개 같이 착용 / 다시 누르면 벗기", True, (170, 180, 205))
            s.blit(tip, tip.get_rect(center=(popup.centerx, popup.bottom - 76)))

        for rect, label, col in ((lay["reset"], "초기화", (90, 100, 130)), (lay["close"], "닫기", (180, 70, 70))):
            pygame.draw.rect(s, col, rect, border_radius=8)
            img = self.f_s.render(label, True, (255, 255, 255))
            s.blit(img, img.get_rect(center=rect.center))

    def draw_shop(self):
        s, p = self.screen, self.pet
        sp = self.shop_panel
        if not self.shop_open:
            return
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 145))
        s.blit(dim, (0, 0))
        panel = pygame.Surface(sp.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (25, 30, 45, 220), panel.get_rect(), border_radius=14)
        s.blit(panel, sp.topleft)
        s.blit(self.f_m.render("코인 상점", True, (255, 255, 255)), (sp.x + 16, sp.y + 12))
        pygame.draw.rect(s, (145, 65, 75), self.shop_close_rect, border_radius=7)
        close_img = self.f_m.render("X", True, (255, 255, 255))
        s.blit(close_img, close_img.get_rect(center=self.shop_close_rect.center))
        cimg = self.f_s.render("%d 코인" % p.coins, True, (255, 220, 120))
        s.blit(cimg, cimg.get_rect(topright=(sp.right - 12, sp.y + 12)))

        category_labels = {"clothes": "옷", "head": "머리 장식", "face": "얼굴 장식"}
        for category, rect in self.shop_category_rects.items():
            active = self.shop_category == category
            pygame.draw.rect(s, (105, 135, 205) if active else (58, 68, 92), rect, border_radius=7)
            pygame.draw.rect(s, (205, 220, 255) if active else (105, 115, 140), rect, 1, border_radius=7)
            label = self.f_xs.render(category_labels[category], True, (255, 255, 255))
            s.blit(label, label.get_rect(center=rect.center))

        items, card_rects, buy_rects = self.shop_layout()
        mouse = pygame.mouse.get_pos()
        for (name, kind, price), card, buy_rect in zip(items, card_rects, buy_rects):
            owned = name in p.owned
            hover = card.collidepoint(mouse) and not self.closet_open
            pygame.draw.rect(s, (53, 78, 65) if owned else ((83, 96, 125) if hover else (55, 64, 88)),
                             card, border_radius=9)
            pygame.draw.rect(s, (115, 175, 125) if owned else (105, 118, 150), card, 1, border_radius=9)
            plate = pygame.Rect(card.x + 34, card.y + 6, 44, 44)
            pygame.draw.rect(s, (238, 240, 248), plate, border_radius=7)
            if kind == "cloth":
                draw_cloth_preview(s, plate, CLOTHES_COLORS[name])
            else:
                icon = self.icons.get(name)
                if icon:
                    k = min((plate.width - 6) / icon.get_width(), (plate.height - 4) / icon.get_height())
                    ic = pygame.transform.smoothscale(icon, (max(1, int(icon.get_width() * k)),
                                                               max(1, int(icon.get_height() * k))))
                    s.blit(ic, ic.get_rect(center=plate.center))
            nm = self.f_xs.render(name, True, (255, 255, 255))
            s.blit(nm, nm.get_rect(center=(card.centerx, card.y + 61)))
            price_img = self.f_xs.render("%d 코인" % price, True,
                                         (150, 215, 155) if owned else (255, 220, 120))
            s.blit(price_img, price_img.get_rect(center=(card.centerx, card.y + 82)))

            if owned:
                btn_color, btn_text = (75, 105, 80), "구매 완료"
            elif p.coins >= price:
                btn_color, btn_text = (65, 145, 95), "구매하기"
            else:
                btn_color, btn_text = (105, 75, 78), "코인 부족"
            pygame.draw.rect(s, btn_color, buy_rect, border_radius=6)
            btn_img = self.f_xs.render(btn_text, True, (255, 255, 255))
            s.blit(btn_img, btn_img.get_rect(center=buy_rect.center))

        if pygame.time.get_ticks() < self.shop_msg_until:
            m = self.f_xs.render(self.shop_msg, True, (255, 236, 160))
            s.blit(m, m.get_rect(center=(sp.centerx, sp.bottom - 10)))

    def draw_ui(self):
        s, p, L = self.screen, self.pet, self.L
        panel = pygame.Surface((236, 292), pygame.SRCALPHA)
        pygame.draw.rect(panel, (25, 30, 45, 210), panel.get_rect(), border_radius=14)
        s.blit(panel, (16, 16))
        s.blit(self.f_m.render(L["title"], True, (255, 255, 255)), (30, 26))

        colors = {"food": (255, 170, 80), "energy": (110, 200, 120), "hygiene": (100, 200, 235),
                  "fun": (255, 120, 160), "bladder": (240, 215, 90)}
        y = 64
        for k in STAT_KEYS:
            s.blit(self.f_s.render(L[k], True, (220, 225, 235)), (30, y))
            bar = pygame.Rect(100, y + 3, 128, 14)
            pygame.draw.rect(s, (60, 66, 84), bar, border_radius=7)
            fill = bar.copy()
            fill.width = int(bar.width * p.stats[k] / 100)
            if fill.width > 0:
                pygame.draw.rect(s, colors[k] if p.stats[k] >= 30 else (235, 90, 90), fill, border_radius=7)
            y += 29

        need = 60 + p.level * 20
        s.blit(self.f_s.render("Lv.%d" % p.level, True, (255, 230, 140)), (30, y + 2))
        bar = pygame.Rect(100, y + 5, 128, 10)
        pygame.draw.rect(s, (60, 66, 84), bar, border_radius=5)
        fill = bar.copy()
        fill.width = int(bar.width * p.exp / need)
        if fill.width > 0:
            pygame.draw.rect(s, (255, 214, 90), fill, border_radius=5)
        y += 28
        s.blit(self.f_s.render("%s: %d" % (L["coins"], p.coins), True, (255, 220, 120)), (30, y))
        y += 26
        st = L["act_" + p.act] if p.state == "act" else L["walk" if p.state == "walk" else "idle"]
        s.blit(self.f_s.render("%s: %s" % (L["status"], st), True, (200, 205, 220)), (30, y))

        if p.levelup > 0:
            img = self.f_l.render(L["levelup"], True, (255, 236, 120))
            s.blit(img, img.get_rect(center=(W // 2, 70 - int((2.5 - p.levelup) * 6))))

        shop_hover = self.shop_button_rect.collidepoint(pygame.mouse.get_pos())
        shop_color = (190, 135, 55) if shop_hover else (155, 105, 40)
        pygame.draw.rect(s, shade(shop_color, 0.6), self.shop_button_rect.move(0, 3), border_radius=10)
        pygame.draw.rect(s, shop_color, self.shop_button_rect, border_radius=10)
        shop_label = self.f_m.render("코인 상점", True, (255, 255, 255))
        s.blit(shop_label, shop_label.get_rect(center=self.shop_button_rect.center))

        mouse = pygame.mouse.get_pos()
        for i, (a, r) in enumerate(self.buttons):
            hover = r.collidepoint(mouse)
            active = (p.state == "act" and p.act == a) or (p.pending == a)
            col = (255, 200, 90) if active else ((120, 150, 230) if hover else (86, 110, 190))
            pygame.draw.rect(s, shade(col, 0.6), r.move(0, 3), border_radius=12)
            pygame.draw.rect(s, col, r, border_radius=12)
            img = self.f_m.render("%d.%s" % (i + 1, L[a]), True, (255, 255, 255) if not active else (60, 40, 10))
            s.blit(img, img.get_rect(center=r.center))

        hover_c = self.closet_btn_rect.collidepoint(mouse)
        c_col = (140, 100, 220) if hover_c else (110, 80, 190)
        pygame.draw.rect(s, shade(c_col, 0.6), self.closet_btn_rect.move(0, 3), border_radius=10)
        pygame.draw.rect(s, c_col, self.closet_btn_rect, border_radius=10)
        c_img = self.f_m.render("8. 옷장", True, (255, 255, 255))
        s.blit(c_img, c_img.get_rect(center=self.closet_btn_rect.center))

        self.draw_shop()


def main():
    pygame.init()
    pygame.display.set_caption("Isometric Studio Pet")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    game = Game(screen)
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                running = False
            elif not game.handle(e):
                running = False
        game.pet.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
