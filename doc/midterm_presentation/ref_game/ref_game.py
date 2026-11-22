# -*- coding: utf-8 -*-
"""
아이소메트릭 3D 캐릭터 키우기 게임 - 원룸 버전
----------------------------------------------
- 실행:   pip install pygame   →   python character_game.py
- 조작:   화면 아래 버튼 클릭 또는 키보드 1~4,  ESC 종료
          1 밥먹기  2 자기  3 씻기  4 화장실
- 욕구:   식욕 / 에너지 / 청결 / 용변  (막대가 가득 차면 만족, 30 아래로 떨어지면 스스로 해결하러 감)
- 캐릭터는 방 안을 무작위로 돌아다니다가 가끔 멈추고, 욕구가 낮아지면 알아서 해결해요.
"""
import heapq
import math
import random
import sys

import pygame

# ----------------------------------------------------------------------------
# 기본 설정
# ----------------------------------------------------------------------------
W, H = 1100, 720
FPS = 60
TW, TH = 96, 48            # 아이소메트릭 타일 가로/세로 픽셀
NX, NY = 6, 6              # 원룸 크기 (정사각형, 6 x 6 칸)
OX, OY = 640, 250          # 화면상의 방 기준점
WALL_H = 160               # 벽 높이(px)
PART_H = 36                # 욕실 칸막이 높이(px, 낮게 잘라 내부가 보이게)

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
    """x,y: 타일 좌표 / z,h: 픽셀 / w,d: 타일 크기. 보이는 3면(윗면, +x면, +y면)을 그림."""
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
    """박스 한 면 위에 작은 사각형(눈, 머리카락 등)을 그림."""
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
    pygame.draw.circle(surf, (255, 255, 255), (cx - r // 3, cy - r // 3), max(2, r // 4))


# ----------------------------------------------------------------------------
# 사람 캐릭터 (박스로 조립한 복셀 스타일 3D)
# ----------------------------------------------------------------------------
FV = {"x+": (1, 0), "x-": (-1, 0), "y+": (0, 1), "y-": (0, -1)}


def draw_head(surf, x, y, z, s, h, facing, mode="stand", eyes="open", mouth="smile"):
    box = (x, y, z, s, s, h)

    if mode == "lying":                       # 누워서 위를 보는 얼굴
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
        if facing == normal:                  # 정면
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
        elif facing == opp:                   # 뒷모습 → 머리카락
            face_quad(surf, kind, box, 0, 1, 0, 1, HAIR)
        else:                                 # 옆모습
            if facing in ("x+", "y+"):
                face_quad(surf, kind, box, 0, 0.45, 0, 1, HAIR)
            else:
                face_quad(surf, kind, box, 0.55, 1, 0, 1, HAIR)
            face_quad(surf, kind, box, 0, 1, 0.78, 1, HAIR)


def draw_person(surf, px, py, z0, facing, pose, t):
    """pose: stand / walk / eat / wash / toilet"""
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
    s = 0.0            # 걷기 흔들림
    k = 0.0            # 운동 동작 위상(0~1)
    ub = 0             # 상체 높이 보정 (앉을 때 낮아짐)
    mouth, eyes = "smile", "open"

    if pose == "walk":
        s = math.sin(t * 9)
        z += abs(math.cos(t * 9)) * 2

    # --- 다리 ---
    if pose == "toilet":
        seat = z + 13
        ub = -3
        for sign in (1, -1):
            lx, ly = px + vx * sign * 0.075, py + vy * sign * 0.075
            add_box(lx + fx * 0.14, ly + fy * 0.14, seat, 0.30, 0.10, 8, PANTS)      # 허벅지
            add_box(lx + fx * 0.28, ly + fy * 0.28, z + 4, 0.10, 0.10, 12, PANTS)    # 정강이
            add_box(lx + fx * 0.30, ly + fy * 0.30, z, 0.14, 0.12, 4, SHOE)
    else:
        lat = 0.075 + 0.07 * k
        for sign in (1, -1):
            off = s * sign * 0.08
            lx = px + vx * sign * lat + fx * off
            ly = py + vy * sign * lat + fy * off
            add_box(lx, ly, z + 4, 0.10, 0.10, 16, PANTS)
            add_box(lx, ly, z, 0.115, 0.115, 4, SHOE)

    # --- 몸통 ---
    add_box(px, py, z + 20 + ub, 0.18, 0.34, 26, SHIRT)

    # --- 팔: (앞으로, 위로, 옆으로) ---
    arms = {1: (0.0, 0.0, 0.0), -1: (0.0, 0.0, 0.0)}
    if pose == "walk":
        arms = {1: (-s * 0.07, 0, 0), -1: (s * 0.07, 0, 0)}
    elif pose == "eat":
        e = (1 + math.sin(t * 5)) / 2
        arms = {1: (0.04 + 0.10 * e, 6 + 10 * e, 0), -1: (0, 0, 0)}
        mouth = "open" if e > 0.65 else "smile"
    elif pose == "wash":
        arms = {1: (0.04, 22 + 4 * math.sin(t * 8), -0.05),
                -1: (0.04, 22 + 4 * math.sin(t * 8 + math.pi), -0.05)}
        eyes = "closed"
    for sign, (fw, up, la) in arms.items():
        ax = px + vx * sign * (0.21 + la) + fx * fw
        ay = py + vy * sign * (0.21 + la) + fy * fw
        add_box(ax, ay, z + 22 + ub + up + 8, 0.09, 0.09, 14, SHIRT)
        add_box(ax, ay, z + 22 + ub + up, 0.09, 0.09, 8, SKIN)

    # --- 머리 ---
    hx, hy, hz = px, py, z + 46 + ub
    hs = 0.30
    parts.append(((px + py, z + 46),
                  lambda: draw_head(surf, hx - hs / 2, hy - hs / 2, hz, hs, 24, facing, "stand", eyes, mouth)))

    # 그림자
    sx, sy = iso(px, py, z0)
    sh = pygame.Surface((46, 20), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 55), sh.get_rect())
    surf.blit(sh, sh.get_rect(center=(sx, sy)))

    for _, fn in sorted(parts, key=lambda p: p[0]):
        fn()


# ----------------------------------------------------------------------------
# 방 레이아웃 (원룸 + 욕실)
#   x: 오른쪽 아래 방향 / y: 왼쪽 아래 방향 (6 x 6)
#   뒤쪽 모서리(0,0)에 욕실, 오른쪽 벽에 침대, 왼쪽 벽에 주방
# ----------------------------------------------------------------------------
OBST = {                         # 이동 불가 영역 (x0, y0, x1, y1)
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
}
BX, BY = 3.45, 0.15              # 침대 기준점
BED_IN = (3.5, 0.2, 4.8, 2.5)
BED_TOP = 18

HUBS = [(1.5, 3.0), (1.5, 1.85), (2.9, 3.0), (2.9, 2.0), (2.9, 1.0), (2.7, 3.9), (2.7, 4.7),
        (1.5, 4.9), (1.5, 5.6), (2.8, 5.3), (4.3, 5.0), (4.2, 3.2), (5.4, 3.0), (5.4, 5.0)]


def draw_bed(surf, pet):
    draw_box(surf, BX, BY - 0.1, 0, 1.4, 0.1, 34, WOOD_D)                       # 헤드보드
    draw_box(surf, BX, BY, 0, 1.4, 2.4, 10, WOOD_D)                             # 프레임
    draw_box(surf, BX + 0.05, BY + 0.05, 10, 1.3, 2.3, 8, (250, 248, 245))      # 매트리스
    draw_box(surf, BX + 0.25, BY + 0.15, 18, 0.9, 0.5, 6, (255, 255, 255))      # 베개
    if pet.sleeping:
        draw_head(surf, BX + 0.55, BY + 0.2, 24, 0.3, 12, "y+", "lying")
        draw_box(surf, BX + 0.1, BY + 0.6, 18, 1.2, 1.72, 13, (120, 170, 225), top=(150, 195, 240))
        draw_box(surf, BX + 0.1, BY + 0.6, 29, 1.2, 0.14, 2, (235, 245, 255))
    else:
        draw_box(surf, BX + 0.1, BY + 1.3, 18, 1.2, 1.0, 6, (120, 170, 225), top=(150, 195, 240))


def draw_kitchen(surf, pet):
    draw_box(surf, 0.08, 3.0, 0, 0.7, 2.0, 32, (236, 236, 240), top=(205, 210, 218))   # 싱크대
    draw_box(surf, 0.18, 3.25, 32, 0.5, 0.55, 0.5, (90, 100, 112), outline=False)       # 개수대
    draw_box(surf, 0.12, 3.5, 32, 0.07, 0.07, 12, (180, 185, 192))                      # 수전
    draw_box(surf, 0.2, 4.35, 32, 0.28, 0.28, 10, (150, 155, 168))                      # 냄비
    draw_box(surf, 0.2, 4.7, 32, 0.28, 0.2, 1, (50, 50, 56))                            # 화구
    draw_box(surf, 0.08, 3.0, 100, 0.45, 2.0, 34, (250, 246, 236), top=(232, 226, 210))  # 상부장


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
    draw_box(surf, x0 + 0.2, y0 + 0.12, 30, 0.42, 0.42, 2, (255, 255, 255))             # 접시
    if remain > 0.05:
        draw_box(surf, x0 + 0.3, y0 + 0.22, 32, 0.22, 0.22, 3 + 7 * remain, (255, 250, 235), top=(255, 255, 255))
        draw_box(surf, x0 + 0.58, y0 + 0.24, 32, 0.14, 0.14, 4 * remain + 1, (220, 70, 70))
    draw_box(surf, x0 + 0.55, y0 + 0.55, 30, 0.14, 0.14, 8, (120, 190, 230))            # 컵


def draw_toilet(surf, pet):
    draw_box(surf, 1.55, 0.08, 0, 0.5, 0.22, 30, (250, 250, 252))                       # 물탱크
    draw_box(surf, 1.55, 0.30, 0, 0.5, 0.45, 13, (250, 250, 252))                       # 변기
    draw_box(surf, 1.58, 0.33, 13, 0.44, 0.39, 2, (225, 235, 245))                      # 변좌


def draw_sink(surf, pet):
    draw_box(surf, 0.08, 1.55, 0, 0.52, 0.6, 28, (240, 240, 245))
    draw_box(surf, 0.16, 1.65, 28, 0.36, 0.4, 0.5, (150, 190, 215), outline=False)
    draw_box(surf, 0.10, 1.8, 28, 0.06, 0.06, 10, (180, 185, 192))


def draw_shower_base(surf, pet):
    draw_box(surf, 0.05, 0.05, 0, 1.2, 1.2, 2, (190, 215, 230))
    draw_box(surf, 0.1, 0.1, 2, 0.06, 0.06, 112, (190, 195, 200))
    draw_box(surf, 0.1, 0.1, 108, 0.3, 0.3, 5, (205, 210, 216))


def draw_wall_seg(surf, x, y, w, d):
    draw_box(surf, x, y, 0, w, d, PART_H, (246, 242, 226), top=(74, 76, 88), outline=False)


def make_glass():
    """샤워부스 유리 (반투명) - 한 번만 만들어 재사용"""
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


# ----------------------------------------------------------------------------
# 배경 (벽·바닥·창문 등) - 한 번만 그려서 재사용
# ----------------------------------------------------------------------------
def build_background():
    rnd = random.Random(7)
    bg = pygame.Surface((W, H))
    bg.fill((70, 78, 96))

    # 바닥 두께
    poly(bg, [iso(NX, 0, 0), iso(NX, NY, 0), iso(NX, NY, -14), iso(NX, 0, -14)], (190, 150, 105), (150, 112, 75))
    poly(bg, [iso(0, NY, 0), iso(NX, NY, 0), iso(NX, NY, -14), iso(0, NY, -14)], (208, 168, 122), (150, 112, 75))

    # 밝은 나무 마루 (판자)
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

    # 욕실 타일 바닥
    for i in range(6):
        for j in range(6):
            col = (226, 234, 238) if (i + j) % 2 == 0 else (240, 245, 247)
            poly(bg, [iso(i * 0.4, j * 0.4), iso(i * 0.4 + 0.4, j * 0.4),
                      iso(i * 0.4 + 0.4, j * 0.4 + 0.4), iso(i * 0.4, j * 0.4 + 0.4)], col)

    # 벽 (아이보리)
    poly(bg, [iso(0, 0, 0), iso(0, NY, 0), iso(0, NY, WALL_H), iso(0, 0, WALL_H)], IVORY_L, (214, 206, 180))
    poly(bg, [iso(0, 0, 0), iso(NX, 0, 0), iso(NX, 0, WALL_H), iso(0, 0, WALL_H)], IVORY_R, (214, 206, 180))
    for i in range(1, NY * 2):
        pygame.draw.line(bg, shade(IVORY_L, 0.975), iso(0, i * 0.5, 10), iso(0, i * 0.5, WALL_H), 1)
    for i in range(1, NX * 2):
        pygame.draw.line(bg, shade(IVORY_R, 0.98), iso(i * 0.5, 0, 10), iso(i * 0.5, 0, WALL_H), 1)
    poly(bg, [iso(0, 0, 0), iso(0, NY, 0), iso(0, NY, 10), iso(0, 0, 10)], (226, 216, 190), (190, 178, 150))
    poly(bg, [iso(0, 0, 0), iso(NX, 0, 0), iso(NX, 0, 10), iso(0, 0, 10)], (236, 227, 202), (190, 178, 150))
    pygame.draw.line(bg, (196, 186, 160), iso(0, 0, 0), iso(0, 0, WALL_H), 2)
    pygame.draw.line(bg, (90, 92, 104), iso(0, NY, WALL_H), iso(0, 0, WALL_H), 3)     # 벽 윗면 마감선
    pygame.draw.line(bg, (90, 92, 104), iso(0, 0, WALL_H), iso(NX, 0, WALL_H), 3)

    # 창문 (침대 위 오른쪽 벽)
    wx0, wx1, wz0, wz1 = 3.55, 4.75, 70, 135
    poly(bg, [iso(wx0, 0, wz0), iso(wx1, 0, wz0), iso(wx1, 0, wz1), iso(wx0, 0, wz1)], (255, 255, 255), (190, 180, 160))
    gx0, gx1 = wx0 + 0.06, wx1 - 0.06
    poly(bg, [iso(gx0, 0, wz0 + 6), iso(gx1, 0, wz0 + 6), iso(gx1, 0, wz1 - 6), iso(gx0, 0, wz1 - 6)], (176, 218, 245))
    mid = (wx0 + wx1) / 2
    pygame.draw.line(bg, (255, 255, 255), iso(mid, 0, wz0 + 6), iso(mid, 0, wz1 - 6), 3)
    pygame.draw.line(bg, (255, 255, 255), iso(gx0, 0, (wz0 + wz1) / 2), iso(gx1, 0, (wz0 + wz1) / 2), 3)

    # 욕실 거울 (왼쪽 벽, 세면대 위)
    poly(bg, [iso(0, 1.6, 78), iso(0, 2.1, 78), iso(0, 2.1, 125), iso(0, 1.6, 125)], (255, 255, 255), (170, 170, 180))
    poly(bg, [iso(0, 1.64, 82), iso(0, 2.06, 82), iso(0, 2.06, 121), iso(0, 1.64, 121)], (200, 228, 240))

    return bg


# ----------------------------------------------------------------------------
# 경로 탐색 (허브 그래프 + 다익스트라)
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
    """s에서 g까지의 경유점 목록. 갈 수 없으면 None."""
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
ACTS = ["eat", "sleep", "wash", "toilet"]
NEED_ACT = {"food": "eat", "energy": "sleep", "hygiene": "wash", "bladder": "toilet"}
STAT_KEYS = ["food", "energy", "hygiene", "bladder"]


class Pet:
    # 활동: (서는 위치, 바라보는 방향, 접근 지점)
    SPOTS = {
        "eat":      ((1.9, 3.05), "y+", None),
        "sleep":    ((4.15, 1.3), "y+", (3.0, 1.3)),
        "wash":     ((0.65, 0.65), "y+", (0.95, 1.75)),
        "toilet":   ((1.8, 0.55), "y+", (1.8, 1.4)),
    }
    DUR = {"eat": 6.0, "sleep": 10.0, "wash": 6.0, "toilet": 4.0}
    SPEED = 1.3

    def __init__(self):
        self.pos = [1.5, 3.0]
        self.z = 0.0
        self.facing = "y+"
        self.stats = {"food": 75.0, "energy": 80.0, "hygiene": 70.0, "bladder": 80.0}
        self.level, self.exp = 1, 0.0
        self.state = "idle"        # idle / walk / act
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

    # --- 행동 선택 ---------------------------------------------------------
    def decide(self):
        low_v, low_k = min((v, k) for k, v in self.stats.items())
        if low_v < 30:
            self.go_activity(NEED_ACT[low_k])
            return
        if random.random() < 0.6:
            self.wander()
        else:
            self.idle(random.uniform(1.5, 4.0))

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
        if path is None:                     # 혹시 끼었다면 가장 가까운 안전 지점으로 이동 후 다시 시도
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
            self.exp += 15
            need = 60 + self.level * 20
            if self.exp >= need:
                self.exp -= need
                self.level += 1
                self.levelup = 2.5
        approach = self.SPOTS[a][2] if a else None
        if approach:                       # 침대/변기/샤워실에서 내려옴
            self.pos = list(approach)
            self.z = 0.0
        self.act = None
        self.idle(random.uniform(1.0, 2.0))

    # --- 매 프레임 갱신 ----------------------------------------------------
    def update(self, dt):
        self.t += dt
        self.levelup = max(0.0, self.levelup - dt)
        decay = {"food": 0.8, "energy": 0.5, "hygiene": 0.45, "bladder": 0.6}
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
            if self.state == "walk" and random.random() < 0.18 * dt:   # 가끔 멈춤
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
# 문자열 (한글 폰트가 없으면 영어로 표시)
# ----------------------------------------------------------------------------
KO = {
    "title": "나의 원룸 캐릭터",
    "food": "식욕", "energy": "에너지", "hygiene": "청결", "bladder": "용변",
    "eat": "밥먹기", "sleep": "자기", "wash": "씻기", "toilet": "화장실",
    "idle": "멈춰 있는 중", "walk": "돌아다니는 중",
    "act_eat": "밥 먹는 중", "act_sleep": "자는 중", "act_wash": "샤워 중",
    "act_toilet": "볼일 보는 중",
    "say_eat": "냠냠!", "say_sleep": "Zzz...", "say_wash": "개운하다~",
    "say_toilet": "후...",
    "need_food": "배고파...", "need_energy": "졸려...", "need_hygiene": "씻고 싶어...",
    "need_bladder": "화장실 급해!",
    "levelup": "레벨 업!", "status": "상태",
}
EN = {
    "title": "My Studio Pet",
    "food": "Hunger", "energy": "Energy", "hygiene": "Clean", "bladder": "Bladder",
    "eat": "Eat", "sleep": "Sleep", "wash": "Wash", "toilet": "Toilet",
    "idle": "Standing still", "walk": "Wandering",
    "act_eat": "Eating", "act_sleep": "Sleeping", "act_wash": "Showering",
    "act_toilet": "In the toilet",
    "say_eat": "Yum!", "say_sleep": "Zzz...", "say_wash": "Fresh~",
    "say_toilet": "Phew...",
    "need_food": "Hungry...", "need_energy": "Sleepy...", "need_hygiene": "Need a shower...",
    "need_bladder": "Gotta go!",
    "levelup": "LEVEL UP!", "status": "Status",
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
# 게임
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
        bw, bh, gap = 150, 48, 14
        x0 = (W - (len(ACTS) * bw + (len(ACTS) - 1) * gap)) // 2
        for i, a in enumerate(ACTS):
            self.buttons.append((a, pygame.Rect(x0 + i * (bw + gap), H - 74, bw, bh)))

        # 정적 오브젝트: (정렬 키, 그리기 함수)
        self.static = [
            (2.45, draw_bed), (3.3, draw_kitchen), (6.4, draw_fridge), (5.8, draw_dining),
            (2.2, draw_toilet), (2.2, draw_sink), (1.0, draw_shower_base),
        ]
        self.walls = []
        for y0 in (0.0, 0.5, 1.0, 1.5, 2.0):
            self.walls.append((2.45 + y0 + 0.25, (2.4, y0, 0.1, 0.5)))
        for x0 in (0.0, 0.5):
            self.walls.append((x0 + 0.25 + 2.45, (x0, 2.4, 0.5, 0.1)))
        self.walls.append((2.25 + 2.45, (2.0, 2.4, 0.5, 0.1)))

    # --- 입력 ---------------------------------------------------------------
    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                return False
            keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]
            if e.key in keys:
                self.pet.go_activity(ACTS[keys.index(e.key)])
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for a, r in self.buttons:
                if r.collidepoint(e.pos):
                    self.pet.go_activity(a)
        return True

    # --- 그리기 -------------------------------------------------------------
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
        ents.append((1.05, lambda: s.blit(self.glass, self.glass_pos)))        # 샤워 유리: 세면대·사람보다 아래층
        ents.append((p.pos[0] + p.pos[1] + 0.02, self.draw_water))              # 물줄기는 사람 앞에

        # 캐릭터 (잘 때는 침대가 직접 그림)
        if not p.sleeping:
            ents.append((p.pos[0] + p.pos[1] + 0.01,
                         lambda: draw_person(s, p.pos[0], p.pos[1], p.z, p.facing, p.pose(), p.t)))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn()

        txt = self.bubble_text()
        if txt:
            head = iso(p.pos[0], p.pos[1], (p.z if not p.sleeping else BED_TOP) + 88)
            self.bubble(txt, head)
        self.draw_ui()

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

    def draw_ui(self):
        s, p, L = self.screen, self.pet, self.L
        panel = pygame.Surface((236, 236), pygame.SRCALPHA)
        pygame.draw.rect(panel, (25, 30, 45, 210), panel.get_rect(), border_radius=14)
        s.blit(panel, (16, 16))
        s.blit(self.f_m.render(L["title"], True, (255, 255, 255)), (30, 26))

        colors = {"food": (255, 170, 80), "energy": (110, 200, 120), "hygiene": (100, 200, 235),
                  "bladder": (240, 215, 90)}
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
        st = L["act_" + p.act] if p.state == "act" else L["walk" if p.state == "walk" else "idle"]
        s.blit(self.f_s.render("%s: %s" % (L["status"], st), True, (200, 205, 220)), (30, y))

        if p.levelup > 0:
            img = self.f_l.render(L["levelup"], True, (255, 236, 120))
            s.blit(img, img.get_rect(center=(W // 2, 70 - int((2.5 - p.levelup) * 6))))

        mouse = pygame.mouse.get_pos()
        for i, (a, r) in enumerate(self.buttons):
            hover = r.collidepoint(mouse)
            active = (p.state == "act" and p.act == a) or (p.pending == a)
            col = (255, 200, 90) if active else ((120, 150, 230) if hover else (86, 110, 190))
            pygame.draw.rect(s, shade(col, 0.6), r.move(0, 3), border_radius=12)
            pygame.draw.rect(s, col, r, border_radius=12)
            img = self.f_m.render("%d.%s" % (i + 1, L[a]), True, (255, 255, 255) if not active else (60, 40, 10))
            s.blit(img, img.get_rect(center=r.center))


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
