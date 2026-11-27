"""교수님 키우기 - 컴퓨터 통합 메뉴 및 생활 시스템 개선판.
기존 img/, career/, mini_games/ 폴더와 save.json을 유지하세요.
컴퓨터: 연구/상점, 현관문: 출근, 바닥 더블 클릭: 빠른 이동.
사운드: audio/home_bgm.wav (미니게임 진입 시 중지, 복귀 시 재생).
"""
import heapq
import inspect
import json
import math
import os
import random
import sys
import tempfile
from pathlib import Path

import pygame

# === 연구하기 버튼: 승급 관련 파일은 src/career 폴더에 그대로 둡니다. ===
BASE_DIR = Path(__file__).resolve().parent
CAREER_DIR = str(BASE_DIR / "career")
if CAREER_DIR not in sys.path:
    sys.path.insert(0, CAREER_DIR)
import career_state as career_backend
from career_state import get_status, attempt_promotion

# === 연구하기 버튼 연동 끝 ===

# ----------------------------------------------------------------------------
# 기본 설정
# ----------------------------------------------------------------------------
W, H = 1100, 720
FPS = 60
TW, TH = 96, 48            # 아이소메트릭 타일 가로/세로 픽셀
NX, NY = 6, 6              # 방 크기 (정사각형, 6 x 6 칸)
WALL_H = 160               # 벽 높이(px)
FLOOR_T = 14               # 바닥 두께(px)
OX = W // 2                # 방 기준점(가장 뒤쪽 모서리): 가로는 창 가운데
# 세로: 벽 윗면(OY-WALL_H) ~ 바닥 아래(OY+(NX+NY)*TH/2+FLOOR_T) 의 가운데가 창 세로 가운데에 오도록 계산
OY = H // 2 - ((NX + NY) * TH // 2 + FLOOR_T - WALL_H) // 2
SPR_SCALE = 2.5            # 캐릭터 도트를 몇 배로 키워서 그릴지
SHOW_PERSON = True
MIRROR_Z0, MIRROR_H = 48, 47   # 욕실 거울: 아래쪽 높이 / 키 (세면대 수전 위에 오도록 낮춤)


def iso(x, y, z=0.0):
    """월드 좌표(타일 단위 x,y / 픽셀 단위 z) → 화면 좌표"""
    return (OX + (x - y) * TW / 2, OY + (x + y) * TH / 2 - z)


OBST = {                         # 이동 불가 영역 (x0, y0, x1, y1)
    "bed":      (3.45, 0.15, 4.85, 2.55),
    "toilet":   (1.55, 0.08, 2.05, 0.75),
    "sink":     (0.08, 1.55, 0.60, 2.15),
    "shower":   (0.05, 0.05, 1.25, 1.25),
    "wallA":    (2.35, 0.00, 2.55, 2.55),
    "wallB1":   (0.00, 2.35, 1.00, 2.55),
    "wallB2":   (2.00, 2.35, 2.55, 2.55),
    "counter":  (0.08, 3.00, 0.78, 5.00),
    "fridge":   (0.08, 5.10, 0.80, 5.80),
    "dining":   (1.50, 3.50, 2.30, 4.30),
    "chair":    (2.38, 3.70, 2.78, 4.10),     # 식탁 옆 의자
}
BX, BY = 3.45, 0.15              # 침대 기준점


# ----------------------------------------------------------------------------
# 길찾기: 가구(OBST)를 피해 걷기  (0.5칸 간격 격자 + 다익스트라 + 경로 단순화)
# ----------------------------------------------------------------------------
GRID = 0.5


def blocked(x, y, m=0.22):
    """(x,y) 가 방 밖이거나 가구/칸막이에 너무 가까우면 True (m = 캐릭터 반지름)"""
    if x < 0.3 or x > NX - 0.3 or y < 0.3 or y > NY - 0.3:
        return True
    for x0, y0, x1, y1 in OBST.values():
        if x0 - m <= x <= x1 + m and y0 - m <= y <= y1 + m:
            return True
    return False


def wall_between(a, b):
    """a-b 직선이 벽(칸막이: 이름이 p_ 또는 wall 로 시작)을 가로지르면 True"""
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05))
    for i in range(n + 1):
        x = a[0] + (b[0] - a[0]) * i / n
        y = a[1] + (b[1] - a[1]) * i / n
        for name, (x0, y0, x1, y1) in OBST.items():
            if name.startswith(("p_", "wall")) and x0 <= x <= x1 and y0 <= y <= y1:
                return True
    return False


def seg_clear(a, b):
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.08))
    for i in range(n + 1):
        if blocked(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n):
            return False
    return True


_NODES, _ADJ = None, None


def _graph():
    global _NODES, _ADJ
    if _NODES is None:
        pts = [(i * GRID, j * GRID) for i in range(1, int(NX / GRID)) for j in range(1, int(NY / GRID))]
        _NODES = [p for p in pts if not blocked(*p)]
        _ADJ = {i: [] for i in range(len(_NODES))}
        for i, a in enumerate(_NODES):
            for j in range(i + 1, len(_NODES)):
                b = _NODES[j]
                d = math.hypot(a[0] - b[0], a[1] - b[1])
                if d <= GRID * 1.5 and seg_clear(a, b):          # 바로 옆 칸(대각선 포함)끼리만 연결
                    _ADJ[i].append((j, d))
                    _ADJ[j].append((i, d))
    return _NODES, _ADJ


def plan(s, g):
    """s 에서 g 까지 가구를 피해 가는 경유점 목록 (g 포함). 갈 수 없으면 None."""
    s, g = tuple(s), tuple(g)
    if seg_clear(s, g):
        return [g]
    nodes, adj = _graph()
    dist, prev, heap = {}, {}, []
    for i, h in enumerate(nodes):
        if math.hypot(h[0] - s[0], h[1] - s[1]) <= 1.3 and seg_clear(s, h):
            dist[i] = math.hypot(h[0] - s[0], h[1] - s[1])
            heapq.heappush(heap, (dist[i], i))
    goal = {i: math.hypot(h[0] - g[0], h[1] - g[1]) for i, h in enumerate(nodes)
            if math.hypot(h[0] - g[0], h[1] - g[1]) <= 1.3 and seg_clear(h, g)}
    best, best_i = None, None
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist.get(i, 1e9):
            continue
        if i in goal and (best is None or d + goal[i] < best):
            best, best_i = d + goal[i], i
        for j, w in adj[i]:
            if d + w < dist.get(j, 1e9):
                dist[j], prev[j] = d + w, i
                heapq.heappush(heap, (d + w, j))
    if best_i is None:
        return None
    chain, i = [], best_i
    while True:
        chain.append(nodes[i])
        if i not in prev:
            break
        i = prev[i]
    pts = [s] + chain[::-1] + [g]
    out, i = [], 0                                   # 경로 단순화: 바로 갈 수 있는 가장 먼 점으로 건너뜀
    while i < len(pts) - 1:
        j = len(pts) - 1
        while j > i + 1 and not seg_clear(pts[i], pts[j]):
            j -= 1
        out.append(pts[j])
        i = j
    return out


def screen_facing(dx, dy, prev):
    """월드 이동 방향(dx,dy) → 화면에서 보이는 방향(down/up/left/right). 아이소메트릭이라 화면 방향으로 환산."""
    sx, sy = (dx - dy) * TW / 2, (dx + dy) * TH / 2
    if abs(sx) < 1e-6 and abs(sy) < 1e-6:
        return prev
    if abs(sx) >= abs(sy) * 0.8:
        return "right" if sx > 0 else "left"
    return "down" if sy > 0 else "up"


class Person:
    FAST_SPEED = 3.2 
    SPEED = 1.1                                     # 타일/초

    def __init__(self):
        self.pos = [3.8, 3.4]
        self.facing = "down"
        self.state, self.timer = "idle", 1.5
        self.path = []
        self.t = 0.0
        self.fast = False

    def decide(self):
        if random.random() < 0.3:
            self.idle(random.uniform(1.5, 3.5))
        else:
            self.wander()

    def idle(self, sec):
        self.state, self.timer = "idle", sec
        self.fast = False

    def wander(self):
        for _ in range(80):
            q = (random.uniform(0.5, NX - 0.5), random.uniform(0.5, NY - 0.5))
            if blocked(*q) or math.hypot(q[0] - self.pos[0], q[1] - self.pos[1]) < 1.2:
                continue
            path = plan(self.pos, q)
            if path:
                self.path, self.state = path, "walk"
                return
        self.idle(1.5)

    def update(self, dt, *, allow_pause=True):
        self.t += dt
        if self.state == "idle":
            self.timer -= dt
            if self.timer <= 0:
                self.decide()
            return
        tx, ty = self.path[0]
        dx, dy = tx - self.pos[0], ty - self.pos[1]
        dist = math.hypot(dx, dy)
        step = (self.FAST_SPEED if self.fast else self.SPEED) * dt
        if dist <= step:
            self.pos = [tx, ty]
            self.path.pop(0)
            if not self.path:
                self.idle(random.uniform(1.0, 3.0))
        else:
            self.pos[0] += dx / dist * step
            self.pos[1] += dy / dist * step
            self.facing = screen_facing(dx, dy, self.facing)
        if allow_pause and self.state == "walk" and random.random() < 0.15 * dt:     # 가끔 멈춤
            self.idle(random.uniform(0.8, 2.0))

    def feet(self):
        return iso(self.pos[0], self.pos[1], 0)


def walkable(x, y):
    return not blocked(x, y)


# ----------------------------------------------------------------------------
# 이미지 (이 파일과 같은 폴더의 img 폴더 안 PNG)
#   IMG_POS : 각 PNG 를 화면에 그릴 왼쪽 위 좌표 (x, y)
#   IMG_DIR : 각 PNG 가 들어 있는 하위 폴더
#   IMG_KEY : 그리는 순서 (작을수록 뒤쪽 = 먼저 그림)
# ----------------------------------------------------------------------------
IMG_POS = {
    'bed': (593, 339),
    'kitchen': (313, 228),
    'fridge': (275, 321),
    'dining': (415, 379),
    'chair': (467, 395),
    'toilet': (588, 298),
    'sink': (450, 296),
    'shower_base': (492, 179),
    'wall_bj_0': (639, 305),
    'wall_bj_1': (615, 317),
    'wall_bj_2': (591, 329),
    'wall_bj_3': (567, 341),
    'wall_bj_4': (540, 353),
    'wall_bj_5': (428, 305),
    'wall_bj_6': (452, 317),
    'wall_bj_7': (524, 353),
    'glass': (490, 203),
}

IMG_DIR = {                   # img 폴더 안의 하위 폴더
    'bed': 'furniture/bedroom',
    'kitchen': 'furniture/kitchen',
    'fridge': 'furniture/kitchen',
    'dining': 'furniture/kitchen',
    'chair': 'furniture/kitchen',
    'toilet': 'furniture/bathroom',
    'sink': 'furniture/bathroom',
    'shower_base': 'furniture/bathroom',
    'glass': 'furniture/bathroom',
    'wall_bj_0': 'background/partition',
    'wall_bj_1': 'background/partition',
    'wall_bj_2': 'background/partition',
    'wall_bj_3': 'background/partition',
    'wall_bj_4': 'background/partition',
    'wall_bj_5': 'background/partition',
    'wall_bj_6': 'background/partition',
    'wall_bj_7': 'background/partition',
}

IMG_KEY = {
    'bed': 2.45,
    'kitchen': 3.3,
    'fridge': 6.4,
    'dining': 5.8,
    'chair': 6.5,
    'toilet': 2.2,
    'sink': 2.2,
    'shower_base': 1.0,
    'wall_bj_0': 2.7,
    'wall_bj_1': 3.2,
    'wall_bj_2': 3.7,
    'wall_bj_3': 4.2,
    'wall_bj_4': 4.7,
    'wall_bj_5': 2.7,
    'wall_bj_6': 3.2,
    'wall_bj_7': 4.7,
    'glass': 1.05,
}

# ----------------------------------------------------------------------------
# 집(방) 종류: 반지하(원룸) / 아파트(투룸) / 주택(쓰리룸, 준비 중)
#   집마다 방 크기·배경화면·가구 배치·이동 불가 영역이 다르며, apply_house() 가 위의 전역값(NX, NY, OX, OY, OBST, IMG_*)을 통째로 바꿔 끼움.
#   depth = "key"  : 가구마다 IMG_KEY 숫자로 그리는 순서를 정함 (반지하 방식)
#   depth = "rect" : 가구가 차지한 영역(x0,y0,x1,y1)끼리 앞뒤를 계산해서 정함 (긴 칸막이가 있는 아파트용)
# ----------------------------------------------------------------------------
APT_ITEMS = [          # (이름, 그릴 왼쪽 위 좌표, 바닥 차지 영역 x0,y0,x1,y1, 그리기 방식)
    ('wall_bedroom_1', (416, 296), (4.3, 0, 4.5, 3.6), 'sorted'),
    ('wall_bedroom_2', (348, 404), (4.3, 4.5, 4.5, 5), 'sorted'),
    ('wall_bath_1', (435, 378), (4.5, 3.2, 6.5, 3.4), 'sorted'),
    ('wall_bath_2', (579, 450), (7.5, 3.2, 7.9, 3.4), 'sorted'),
    ('wall_bath_3', (598, 378), (7.7, 0, 7.9, 3.2), 'sorted'),
    ('shower_base', (540, 227), (4.55, 0.05, 5.75, 1.25), 'sorted'),
    ('glass', (538, 251), (4.55, 0.05, 5.75, 1.25), 'sorted'),
    ('toilet', (484, 356), (4.58, 1.95, 5.25, 2.45), 'sorted'),
    ('sink', (512, 337), (4.58, 1.25, 5.1, 1.85), 'sorted'),
    ('fridge', (630, 383), (8.08, 2.2, 8.8, 2.9), 'sorted'),
    ('dining', (727, 463), (9.5, 1.5, 10.3, 2.3), 'sorted'),
    ('chair', (711, 481), (9.7, 2.45, 10.1, 2.85), 'sorted'),
    ('bed', (288, 213), (0.15, 0.7, 2.55, 2.1), 'sorted'),
    ('kitchen_a', (660, 285), (8.0, 0, 8.7, 2.2), 'sorted'),
    ('kitchen_b', (766, 297), (8.7, 0, 10.4, 0.7), 'sorted'),
]

APT_OBST = {
    "bed":      (0.10, 0.65, 2.60, 2.15),
    "wallA1":   (4.30, 0.00, 4.50, 3.60),       # 침실 | 욕실·거실 칸막이 (문 틈 y 3.6~4.5)
    "wallA2":   (4.30, 4.50, 4.50, 5.00),
    "wallB1":   (4.50, 3.20, 6.50, 3.40),       # 욕실 앞벽 (문 틈 x 6.5~7.5)
    "wallB2":   (7.50, 3.20, 7.90, 3.40),
    "wallB3":   (7.70, 0.00, 7.90, 3.20),       # 욕실 오른쪽 벽
    "shower":   (4.55, 0.05, 5.75, 1.25),
    "sink":     (4.58, 1.25, 5.10, 1.85),
    "toilet":   (4.58, 1.95, 5.25, 2.45),
    "kitchenA": (8.00, 0.00, 8.70, 2.20),       # ㄱ자 주방 (세로 다리)
    "kitchenB": (8.70, 0.00, 10.40, 0.70),      # ㄱ자 주방 (가로 다리, 싱크대)
    "fridge":   (8.08, 2.20, 8.80, 2.90),
    "dining":   (9.50, 1.50, 10.30, 2.30),
    "chair":    (9.70, 2.45, 10.10, 2.85),
}

HOUSE_ITEMS = [          # 주택(쓰리룸): (이름, 그릴 왼쪽 위 좌표, 바닥 차지 영역, 그리기 방식)
    ('wall_bath_front', (492, 249), (3.0, 0.0, 3.2, 3.2), 'sorted'),
    ('wall_bath_side_1', (348, 249), (0.0, 3.0, 1.0, 3.2), 'sorted'),
    ('wall_bath_side_2', (444, 297), (2.0, 3.0, 3.0, 3.2), 'sorted'),
    ('wall_room_a', (272, 287), (0.0, 4.6, 3.6, 4.8), 'sorted'),
    ('wall_room_a2', (492, 398), (4.6, 4.6, 5.2, 4.8), 'sorted'),
    ('wall_room_mid', (368, 412), (5.2, 4.6, 5.4, 8.0), 'sorted'),
    ('wall_room_b', (531, 417), (5.4, 4.6, 8.4, 4.8), 'sorted'),
    ('wall_room_b2', (723, 513), (9.4, 4.6, 10.0, 4.8), 'sorted'),
    ('shower_base', (444, 107), (0.05, 0.05, 1.25, 1.25), 'sorted'),
    ('glass', (442, 131), (0.05, 0.05, 1.25, 1.25), 'sorted'),
    ('toilet', (388, 236), (0.08, 1.95, 0.75, 2.45), 'sorted'),
    ('sink', (416, 217), (0.08, 1.25, 0.6, 1.85), 'sorted'),
    ('kitchen_a', (559, 163), (3.4, 0, 4.1, 2.2), 'sorted'),
    ('kitchen_b', (665, 175), (4.1, 0, 5.8, 0.7), 'sorted'),
    ('fridge', (524, 258), (3.38, 2.2, 4.1, 2.9), 'sorted'),
    ('dining', (626, 331), (4.7, 1.3, 5.5, 2.1), 'sorted'),
    ('chair', (610, 349), (4.9, 2.25, 5.3, 2.65), 'sorted'),
    ('bed', (182, 314), (0.15, 5.4, 2.55, 6.8), 'sorted'),
    ('desk', (447, 467), (6.15, 5.5, 7.0, 7.3), 'sorted'),
    ('desk_chair', (456, 460), (5.65, 6.2, 6.05, 6.6), 'sorted'),
]

HOUSE_OBST = {
    'p_bath_f': (3.0, 0.0, 3.2, 3.2),
    'p_bath_s1': (0.0, 3.0, 1.0, 3.2),
    'p_bath_s2': (2.0, 3.0, 3.0, 3.2),
    'p_A': (0.0, 4.6, 3.6, 4.8),
    'p_A2': (4.6, 4.6, 5.2, 4.8),
    'p_mid': (5.2, 4.6, 5.4, 8.0),
    'p_B': (5.4, 4.6, 8.4, 4.8),
    'p_B2': (9.4, 4.6, 10.0, 4.8),
    'shower_base': (0.05, 0.05, 1.25, 1.25),
    'glass': (0.05, 0.05, 1.25, 1.25),
    'toilet': (0.08, 1.95, 0.75, 2.45),
    'sink': (0.08, 1.25, 0.6, 1.85),
    'kitchen_a': (3.4, 0, 4.1, 2.2),
    'kitchen_b': (4.1, 0, 5.8, 0.7),
    'fridge': (3.38, 2.2, 4.1, 2.9),
    'dining': (4.7, 1.3, 5.5, 2.1),
    'chair': (4.9, 2.25, 5.3, 2.65),
    'bed_a': (0.15, 5.4, 2.55, 6.8),
    'desk': (6.15, 5.5, 7.0, 7.3),
    'desk_chair': (5.65, 6.2, 6.05, 6.6),
}

FLIP_ITEMS = ("toilet", "bed", "chair")        # 아파트·주택은 이 가구들을 기본 이미지의 좌우 반전으로 사용


def _space_dir(name):
    """아파트·주택 가구 이미지가 들어 있는 폴더 (욕실 / 침실 / 주방 / 작업실 / 칸막이) — 두 집이 같은 이미지를 같이 씀"""
    if name in ("shower_base", "glass", "toilet", "sink"):
        return "furniture/bathroom"
    if name.startswith("bed"):
        return "furniture/bedroom"
    if name.startswith("desk"):
        return "furniture/utilityroom"
    if name.startswith("wall"):
        return "background/partition"
    return "furniture/kitchen"


# 인테리어 배경은 레이어(벽/바닥/창문/문 ...)별 PNG 로 나눠서 불러옴. (통짜 배경 이미지는 쓰지 않음)
ROOM_LAYERS = {
    "banjiha":   ["wall", "floor_room", "floor_toilet", "floor_entry", "window", "mirror", "door"],
    "apartment": ["wall_room", "wall_corridor", "floor_room", "floor_toilet", "floor_entry", "floor_corridor",
                  "window_room", "elevator", "door"],
    "house":     ["wall", "floor_room", "floor_toilet", "floor_entry", "window", "mirror", "door"],
}


def load_room_layers(key):
    """레이어 PNG 를 불러와 (합친 배경, {레이어이름: Surface}) 로 돌려줌 (그리는 순서: 벽 -> 바닥 -> 창문/거울/문)"""
    layers = {}
    for name in ROOM_LAYERS[key]:
        path = "img/background/%s/%s_interior_%s.png" % (key, key, name)
        layers[name] = pygame.image.load(path).convert_alpha()      # 파일이 없으면 어떤 파일인지 오류로 알려 줌
    room = pygame.Surface(next(iter(layers.values())).get_size(), pygame.SRCALPHA)
    for surf in layers.values():
        room.blit(surf, (0, 0))
    return room, layers


HOUSES = [
    dict(key="banjiha", name="반지하", locked=False, depth="key",           # 허름한 반지하 원룸 (옛 '오피스텔' 원룸)
         town="img/background/banjiha/banjiha_exterior.png",
         NX=NX, NY=NY, OX=OX, OY=OY,
         OBST=dict(OBST, counter=(0.08, 2.50, 0.78, 4.50), fridge=(0.08, 4.50, 0.80, 5.20)),   # 주방을 화장실 칸막이 쪽으로 붙임 (현관문 자리 확보)
         IMG_POS=dict(IMG_POS, kitchen=(337, 216), fridge=(304, 307)),
         IMG_DIR=IMG_DIR, IMG_KEY=IMG_KEY,
         start=(3.8, 3.4)),
    dict(key="apartment", name="아파트", locked=False, depth="rect",
         town="img/background/apartment/apartment_exterior.png",
         NX=12, NY=5, OX=382, OY=229, OBST=APT_OBST,
         IMG_POS={n: p for n, p, r, l in APT_ITEMS},
         IMG_DIR={n: _space_dir(n) for n, p, r, l in APT_ITEMS}, flip=FLIP_ITEMS,
         IMG_KEY={},
         items=APT_ITEMS, start=(3.0, 3.8)),
    dict(key="house", name="주택", locked=False, depth="rect",          # 마당이 있는 쓰리룸 단독주택
         town="img/background/house/house_exterior.png",
         front="img/background/house/house_exterior_front.png",
         NX=10, NY=8, OX=502, OY=217, OBST=HOUSE_OBST,
         IMG_POS={n: p for n, p, r, l in HOUSE_ITEMS},
         IMG_DIR={n: _space_dir(n) for n, p, r, l in HOUSE_ITEMS}, flip=FLIP_ITEMS,
         IMG_KEY={},
         items=HOUSE_ITEMS, start=(8.2, 3.2)),
]
HOUSE = HOUSES[0]
DEPTH_RECT, DEPTH_ORDER, DEPTH_UNDER = {}, [], []
SAVE_FILE = str(BASE_DIR / "save.json")
STATUS_RECT = (W - 254, H - 277, 238, 261)
HOUSE_PRICES = {"banjiha": 0, "apartment": 5000000, "house": 30000000}
SHOP_TABS = ("음식", "의상", "가구", "컴퓨터", "부동산")
OUTFITS = {"기본 의상": (0, None), "빨간 넥타이": (15000, (180, 57, 58)), "파란 넥타이": (20000, (55, 105, 173)), "초록 스카프": (25000, (60, 137, 89))}
ENERGY_DECAY_SECONDS = 15.0
HOUSE_SEL_GAP, HOUSE_BTN_GAP = 10, 8                        # 집 선택 버튼: 출근하기 버튼 아래 간격 / 하위 버튼 사이 간격


def rect_order(rects):
    """영역(x0,y0,x1,y1) 목록의 그리는 순서(뒤 → 앞)를 돌려줌 (x·y 가 더 큰 쪽이 앞)"""
    n, e = len(rects), 1e-6
    before = [set() for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            A, B = rects[i], rects[j]                    # j 가 i 의 앞이면 i 를 먼저 그림
            if B[0] >= A[2] - e and not A[1] >= B[3] - e:
                before[j].add(i)
            elif B[1] >= A[3] - e and not A[0] >= B[2] - e:
                before[j].add(i)
    key = lambda i: rects[i][2] + rects[i][3]
    order, done = [], set()
    while len(order) < n:
        ready = [i for i in range(n) if i not in done and before[i] <= done]
        if not ready:
            ready = [min((i for i in range(n) if i not in done), key=key)]
        i = min(ready, key=key)
        order.append(i)
        done.add(i)
    return order


def apply_house(cfg):
    """선택한 집의 설정으로 전역값을 교체 (방 크기, 기준점, 가구 위치, 이동 불가 영역 ...)"""
    global NX, NY, OX, OY, OBST, IMG_POS, IMG_DIR, IMG_KEY, HOUSE, _NODES, _ADJ
    global DEPTH_RECT, DEPTH_ORDER, DEPTH_UNDER
    NX, NY, OX, OY = cfg["NX"], cfg["NY"], cfg["OX"], cfg["OY"]
    OBST, IMG_POS, IMG_DIR, IMG_KEY = cfg["OBST"], cfg["IMG_POS"], cfg["IMG_DIR"], cfg["IMG_KEY"]
    HOUSE = cfg
    _NODES, _ADJ = None, None                            # 길찾기 격자를 새 방에 맞게 다시 만들도록
    DEPTH_RECT, DEPTH_ORDER, DEPTH_UNDER = {}, [], []
    if cfg["depth"] == "rect":
        sorted_items = [it for it in cfg["items"] if it[3] == "sorted"]
        DEPTH_UNDER = [it[0] for it in cfg["items"] if it[3] == "under"]    # 항상 맨 밑(샤워 바닥 등)
        DEPTH_RECT = {it[0]: it[2] for it in cfg["items"]}
        DEPTH_ORDER = [sorted_items[i][0] for i in rect_order([it[2] for it in sorted_items])]


def load_house_settings():
    try:
        with open(SAVE_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def load_saved_house(settings):
    key = settings.get("house")
    key = {"officetel": "banjiha", "rooftop": "banjiha"}.get(key, key) if isinstance(key, str) else None
    if any(h["key"] == key and not h["locked"] for h in HOUSES):
        return key
    return "banjiha"


def load_furniture_choices(settings, active_house):
    saved = settings.get("furniture")
    if not isinstance(saved, dict):
        return {}

    # Older saves kept a separate selection for each house.
    shared = {}
    house_order = [house["key"] for house in HOUSES if house["key"] != active_house]
    for key in [*house_order, active_house]:
        choices = saved.get(key)
        if isinstance(choices, dict):
            shared.update((name, style) for name, style in choices.items() if isinstance(style, str))
    shared.update((name, style) for name, style in saved.items() if isinstance(style, str))
    return shared


def save_house(key, furniture, progress=None):
    settings = load_house_settings()
    settings.update(house=key, furniture=furniture)
    if progress is not None:
        # 기존의 독립 지갑은 제거하고 나머지 집 저장 데이터는 보존합니다.
        game = settings.get("game", {})
        game = dict(game) if isinstance(game, dict) else {}
        game.pop("money", None)
        game.update(progress.to_dict())
        settings["game"] = game
    temporary = SAVE_FILE + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False)
        os.replace(temporary, SAVE_FILE)
    except OSError:
        pass


# ----------------------------------------------------------------------------
# 미니게임 (출근하기 버튼 → 미니게임 선택 창)
#   MINIGAMES : 선택 창의 칸 목록. 항목 하나 = 게임 하나(dict).
#     card   : img/ui/mini_game_menu/ 안의 카드 이미지 이름   dir : 게임 폴더   module : 실행할 파일 이름(.py 제외)
#   새 게임을 넣으려면 목록에 dict 를 추가하고, img/ui/mini_game_menu/<card>.png 를 만들어 두면 됨.
#   게임 파일은 Game(screen) 클래스와 W, H 를 가져야 하고 handle(e)/update(dt)/draw() 를 제공해야 함.
# ----------------------------------------------------------------------------
MINIGAMES = [
    {"card": "card_match", "dir": os.path.join("mini_games", "card_match"), "module": "card_match",
     "caption": "Lab Card Match"},

    {"card": "professor_run", "dir": os.path.join("mini_games", "professor_run"), "module": "professor_run", 
     "caption": "교수님의 월급 루팡"},

    {"card": "dudazi", "dir": os.path.join("mini_games", "dudazi"), "module": "whack_a_mole",
     "caption": "두더지 잡기"},

    {"card": "pingpong", "dir": os.path.join("mini_games", "pingpong"), "module": "pingpong",
     "caption": "핑퐁"},
    {"card": "professor_escape", "dir": os.path.join("mini_games", "professor_escape"), "module": "professor_escape",
     "caption": "교수님 탈출"},
]
WORK_BTN_POS = (W - 190, 20)                             # 출근하기 버튼 왼쪽 위 좌표


def play_minigame(screen, entry):
    """같은 창 안에서 미니게임 실행. 게임 안에서 ESC(타이틀/결과 화면)를 누르면 선택 창으로 돌아옴.
    반환: (screen, 프로그램 전체 종료 여부)"""
    import importlib
    room_dir = os.getcwd()
    folder = os.path.abspath(entry["dir"])
    if not os.path.exists(os.path.join(folder, entry["module"] + ".py")):
        print("[미니게임] %s 폴더에서 %s.py 를 찾을 수 없습니다" % (entry["dir"], entry["module"]), file=sys.stderr)
        return screen, False
    if folder not in sys.path:
        sys.path.insert(0, folder)
    mod = importlib.import_module(entry["module"])
    os.chdir(folder)                                     # 게임이 img/... 상대경로로 이미지를 읽도록
    quit_all = False
    try:
        pygame.display.set_caption(entry.get("caption", "Mini Game"))
        pygame.mouse.set_visible(getattr(mod, "MOUSE_VISIBLE", True))   # 게임이 MOUSE_VISIBLE = False 로 커서를 숨길 수 있음
        gscreen = pygame.display.set_mode((mod.W, mod.H))    # 게임도 방과 같은 1100x720 이라 창 크기는 그대로
        game = mod.Game(gscreen)
        clock = pygame.time.Clock()
        running = True
        while running:
            dt = min(clock.tick(FPS) / 1000.0, 0.05)
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running, quit_all = False, True
                elif game.handle(e) is False:                # 명확하게 False 를 돌려줄 때만 종료 (None 은 "계속"으로 처리)
                    running = False
            if getattr(game, "running", True) is False:      # 게임이 self.running = False 로 끝내는 방식도 지원
                running = False
            game.update(dt)
            game.draw()
            pygame.display.flip()
    finally:
        pygame.mouse.set_visible(True)                       # 방/선택 창에서는 항상 커서 표시
        os.chdir(room_dir)
    pygame.display.set_caption("Isometric Room")
    return pygame.display.set_mode((W, H)), quit_all


class MiniGameMenu:
    """미니게임 선택 창: 카드가 옆으로 슬라이드됨 (◀ ▶ 버튼 / 방향키 / 마우스 드래그 / 휠)"""
    CW, CH, GAP = 304, 380, 28                 # 카드(썸네일) 크기와 간격
    X0, Y = 90, 185                            # 첫 카드 왼쪽 위 좌표(스크롤 0 일 때)
    DRAG_PX = 8                                # 이만큼 넘게 움직이면 클릭이 아니라 드래그

    def __init__(self):
        L = lambda n: pygame.image.load("img/ui/mini_game_menu/" + n + ".png").convert_alpha()
        self.bg = L("menu_bg")
        self.arrow_l, self.arrow_r = L("arrow_left"), L("arrow_right")
        self.close_img = L("close")
        self.dot_on, self.dot_off = L("dot_on"), L("dot_off")
        self.cards = [L(g["card"]) for g in MINIGAMES]            # 썸네일 PNG 는 CW x CH (304x380) 크기로 만들어 두면 됨
        self.pitch = self.CW + self.GAP
        n = len(MINIGAMES)
        end = max(0.0, self.X0 * 2 + n * self.CW + (n - 1) * self.GAP - W)      # 맨 끝 카드까지 보이는 스크롤 양
        self.max_scroll = (end // self.pitch) * self.pitch                      # 카드 한 칸 단위로 맞춤 (마지막 칸 어중간한 이동 제거)
        self.scroll = self.target = 0.0
        self.selected_card = None
        self.down = None                       # 마우스를 누른 위치 (드래그 판정용)
        self.moved = 0
        self.rect_l = self.arrow_l.get_rect(topleft=(10, 330))
        self.rect_r = self.arrow_r.get_rect(topleft=(W - 74, 330))
        self.rect_close = self.close_img.get_rect(topleft=(W - 76, 22))

    # -- 위치 계산 --
    def card_rect(self, i):
        return pygame.Rect(round(self.X0 + i * self.pitch - self.scroll), self.Y, self.CW, self.CH)

    def snap(self):
        self.target = min(self.max_scroll, max(0.0, round(self.scroll / self.pitch) * self.pitch))

    def shift(self, n):
        k = round(self.target / self.pitch) + n
        self.target = min(self.max_scroll, max(0.0, k * self.pitch))

    def select_card(self, step):
        index = self.selected_card
        if index is None:
            index = round(self.target / self.pitch)
        self.selected_card = min(len(self.cards) - 1, max(0, index + step))
        self.target = min(self.max_scroll, self.selected_card * self.pitch)

    def card_at(self, pos):
        for i in range(len(MINIGAMES)):
            if self.card_rect(i).collidepoint(pos):
                return i
        return None

    # -- 입력: 반환값 None / "close" / "quit" / ("play", 게임 dict) --
    def handle(self, e):
        if e.type == pygame.QUIT:
            return "quit"
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                return "close"
            if e.key == pygame.K_LEFT:
                self.select_card(-1)
            elif e.key == pygame.K_RIGHT:
                self.select_card(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.select_card(0)
                return ("play", MINIGAMES[self.selected_card])
        elif e.type == pygame.MOUSEWHEEL:
            self.selected_card = None
            self.shift(-e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.selected_card = None
            self.down, self.moved = e.pos, 0
        elif e.type == pygame.MOUSEMOTION and self.down is not None and e.buttons[0]:
            self.moved += abs(e.rel[0])
            if self.moved > self.DRAG_PX:                       # 드래그: 카드가 손가락/마우스를 따라 움직임
                self.scroll = min(self.max_scroll + 80, max(-80.0, self.scroll - e.rel[0]))
                self.target = self.scroll
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.down is not None:
            self.down = None
            if self.moved > self.DRAG_PX:
                self.snap()                                      # 놓으면 가장 가까운 칸에 맞춤
            elif self.rect_close.collidepoint(e.pos):
                return "close"
            elif self.rect_l.collidepoint(e.pos) and self.target > 0:
                self.shift(-1)
            elif self.rect_r.collidepoint(e.pos) and self.target < self.max_scroll:
                self.shift(1)
            else:
                i = self.card_at(e.pos)
                if i is not None:
                    return ("play", MINIGAMES[i])
        return None

    def update(self, dt):
        if self.down is None or self.moved <= self.DRAG_PX:
            self.scroll += (self.target - self.scroll) * min(1.0, dt * 12)

    def draw(self, screen):
        screen.blit(self.bg, (0, 0))
        mouse = pygame.mouse.get_pos()
        for i, img in enumerate(self.cards):
            r = self.card_rect(i)
            if r.right < 0 or r.left > W:
                continue
            if i == self.selected_card:
                pygame.draw.rect(screen, (255, 245, 200), r.inflate(8, 8), 2, border_radius=6)
            elif r.collidepoint(mouse) and (self.down is None or self.moved <= self.DRAG_PX):
                img = pygame.transform.smoothscale(img, (round(self.CW * 1.05), round(self.CH * 1.05)))
                r = img.get_rect(center=r.center)
            screen.blit(img, r)
        if self.target > 0:
            screen.blit(self.arrow_l, self.rect_l)
        if self.target < self.max_scroll:
            screen.blit(self.arrow_r, self.rect_r)
        screen.blit(self.close_img, self.rect_close)
        pages = int(math.ceil(self.max_scroll / self.pitch)) + 1
        cur = min(pages - 1, max(0, round(self.scroll / self.pitch)))
        x0 = W // 2 - pages * 11
        for i in range(pages):
            screen.blit(self.dot_on if i == cur else self.dot_off, (x0 + i * 22, 600))


CHARA_SIZE = (18, 34)          # chara_*.png 한 장의 크기
FACINGS = ("down", "left", "right", "up")   # chara_방향_단계.png (단계 0/1/2)


# === 가구 동작 모션 목록 시작 ===
# 모션 이미지: img/character/motion/<모션이름>_<프레임번호>.png
#   MOTIONS : 모션 이름 -> (프레임 수, 프레임 하나 시간(초), 기준점 x, 기준점 y)   기준점 = 그림 안에서 발(또는 엉덩이)이 놓일 점 (캐릭터 도트 기준)
#   MOTION_RES : 도트를 몇 배로 키워 그린 이미지인지 (기본 1).  잠자기는 도트 한 칸을 8칸으로 키운 그림을 비스듬히 돌려서 만듦
MOTION_DIR = "img/character/"
MOTION_RES = {"sleep": 8}
MOTIONS = {
    "shower":    (4, 0.30, 9, 35),
    "sit_left":  (2, 0.90, 9, 28),
    "sit_right": (2, 0.90, 9, 28),
    "sleep":     (4, 0.70, 20, 20),
    "toilet":    (2, 0.90, 9, 28),
    "wash":      (4, 0.25, 8, 33),
    "fridge":    (3, 0.45, 13, 33),
}


def _spec(spot, motion, z=0, key=None, koff=0.05, prect=None, mirror=False, shadow=True, over=(), back=None):
    """집마다 가구 동작 자리.  spot 모션 하는 자리(x,y) · z 띄울 높이(px) · key/koff 반지하식 그리기 순서(가구 key + koff)
    prect 아파트·주택식 그리기에서 쓸 캐릭터 영역 · mirror 좌우 반전 · over 캐릭터보다 위에 그릴 가구
    back=(의자 이름, 등받이 쪽, 높이 비율) 등받이만 캐릭터 위에 다시 그림"""
    return dict(spot=spot, motion=motion, z=z, key=key, koff=koff, prect=prect, mirror=mirror, shadow=shadow, over=over, back=back)


ACT_SPECS = {                       # 집 -> 동작 이름(sit/desk_sit/sleep/shower/toilet/wash/open) -> 자리
    "banjiha": {
        "shower": _spec((0.65, 0.65), "shower", key="glass", koff=-0.01, shadow=False),
        "toilet": _spec((1.80, 0.42), "toilet", z=12, shadow=False),
        "wash": _spec((0.95, 1.85), "wash"),
        "open": _spec((1.10, 4.85), "fridge", key="fridge"),
        "sit": _spec((2.45, 3.90), "sit_left", z=18, key="chair", shadow=False, back=("chair", "right", 0.62)),
        "sleep": _spec((3.70, 0.95), "sleep", z=12, key="bed", mirror=True, shadow=False),
    },
    "apartment": {
        "shower": _spec((5.15, 0.65), "shower", shadow=False, prect=(5.45, 1.0, 5.85, 1.4), over=("glass",)),
        "toilet": _spec((4.92, 2.20), "toilet", z=12, mirror=True, shadow=False, prect=(4.9, 2.35, 5.2, 2.65)),
        "wash": _spec((5.45, 1.55), "wash", prect=(5.3, 1.4, 5.6, 1.7)),
        "open": _spec((9.20, 2.55), "fridge", prect=(9.05, 2.4, 9.35, 2.7)),
        "sit": _spec((10.02, 2.65), "sit_right", z=22, shadow=False, prect=(9.87, 2.6, 10.17, 2.9), back=("chair", "left", 0.62)),
        "sleep": _spec((0.90, 0.95), "sleep", z=12, shadow=False, prect=(2.3, 1.9, 2.6, 2.2)),
    },
    "house": {
        "shower": _spec((0.65, 0.65), "shower", shadow=False, prect=(1.0, 1.0, 1.4, 1.4), over=("glass",)),
        "toilet": _spec((0.42, 2.20), "toilet", z=12, mirror=True, shadow=False, prect=(0.4, 2.35, 0.7, 2.65)),
        "wash": _spec((0.95, 1.55), "wash", prect=(0.8, 1.4, 1.1, 1.7)),
        "open": _spec((4.50, 2.55), "fridge", prect=(4.35, 2.4, 4.65, 2.7)),
        "sit": _spec((5.22, 2.45), "sit_right", z=22, shadow=False, prect=(5.07, 2.4, 5.37, 2.7), back=("chair", "left", 0.62)),
        "desk_sit": _spec((5.97, 6.40), "sit_right", z=14, shadow=False, prect=(5.87, 6.3, 6.17, 6.6)),
        "sleep": _spec((0.90, 5.65), "sleep", z=12, shadow=False, prect=(2.3, 6.5, 2.6, 6.8)),
    },
}
# === 가구 동작 모션 목록 끝 ===

# === 음식/가구 상점, 보유 가구, 냉장고, 컴퓨터 업그레이드 ===
# 가격·효과 수정은 아래 목록만 고치면 됩니다.
FOODS = (
    ("삼각김밥", 3000, 16), ("컵라면", 4500, 23),
    ("샌드위치", 6500, 30), ("도시락", 9000, 42),
    ("치킨", 13000, 58), ("건강식", 16000, 65),
)
FOOD_INFO = {name: (price, hunger) for name, price, hunger in FOODS}
PC_MAX_LEVEL = 6
PC_NAMES = ("레트로 CRT", "개량형 CRT", "LCD 컴퓨터", "연구용 PC", "고성능 PC", "최고급 연구용 PC")
PC_FIRST_PRICE = 30000
PC_ASSET_DIR = os.path.join("img", "furniture", "utilityroom", "computer")
# 책상 상판 위 스프라이트 기준점. 실제 desk.png에 맞춰 여기만 조절 가능.
PC_DESK_ANCHOR = (6.75, 6.4, 43)
PC_SPRITE_OFFSET = (-40, -56)


def pc_path(level):
    return os.path.join(PC_ASSET_DIR, f"computer_lv{level}.png")
PC_BONUS_PER_LEVEL = 0.02  # 업그레이드 1회당 연구 승급 성공 확률 +2%p


class FurnitureShop:
    # 원본 프로젝트의 폴더/파일 이름을 그대로 사용합니다.
    CATEGORIES = {
        "주방": ("kitchen", (("의자", "chair"), ("싱크대", "kitchen"), ("식탁", "dining"), ("냉장고", "fridge"))),
        "침실": ("bedroom", (("침대", "bed"),)),
        "화장실": ("bathroom", (("변기", "toilet"), ("세면대", "sink"), ("샤워실", "shower_base"), ("거울", "mirror"))),
    }
    STYLES = (
        ("", "기본"), ("AntiqurRococo", "로코코"), ("Black", "블랙"), ("Cottage", "코티지"),
        ("MidCentury", "미드센추리"), ("Retro", "레트로"), ("Sage", "세이지"), ("WalnutWood", "월넛"),
    )


def furniture_id(name, style):
    return name + ":" + style


def furniture_price(style):
    if not style:
        return 0
    styles = [s for s, _ in FurnitureShop.STYLES]
    return 9000 + styles.index(style) * 3500


def _career_field(status, names):
    """career_state.get_status()의 여러 JSON 필드명에 대응 (기존 career API 변경 없음)."""
    if not isinstance(status, dict):
        return None
    for name in names:
        value = status.get(name)
        if value is not None and not isinstance(value, (dict, list)):
            return value
    for key in ("player", "state", "career", "profile", "data"):
        sub = status.get(key)
        if isinstance(sub, dict):
            found = _career_field(sub, names)
            if found is not None:
                return found
    return None


def safe_career_status():
    try:
        return get_status()
    except (OSError, ValueError, KeyError, TypeError):
        return {}


# 교수님 상태와 상점은 같은 저장 파일의 "돈"을 사용합니다.
# 백엔드가 경로 상수를 제공하면 우선 사용하고, 없으면 기존 파일을 찾습니다.
def resolve_professor_save():
    backend_dir = Path(career_backend.__file__).resolve().parent
    roots = (BASE_DIR, backend_dir)
    explicit, absolute = [], []
    for name, value in vars(career_backend).items():
        if not isinstance(value, (str, os.PathLike)):
            continue
        if not any(word in name.lower() for word in ("save", "state", "json", "path", "file")):
            continue
        path = Path(value)
        if path.name != "professor_save.json":
            continue
        if path.is_absolute():
            absolute.append(path.resolve())
        explicit.extend([path] if path.is_absolute() else [root / path for root in roots])
    absolute = list(dict.fromkeys(absolute))
    if len(absolute) == 1:
        if not absolute[0].is_file():
            raise FileNotFoundError(f"career 저장 파일이 없습니다: {absolute[0]}")
        return absolute[0]
    explicit = list(dict.fromkeys(p.resolve() for p in explicit))
    defaults = list(dict.fromkeys((root / "professor_save.json").resolve() for root in roots))
    candidates = [p for p in (explicit + defaults) if p.is_file()]
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        # 여러 복사본이 있다면 실제 백엔드가 읽는 데이터와 비교합니다.
        status = safe_career_status()
        match = []
        for p in candidates:
            try:
                with p.open(encoding="utf-8-sig") as f:
                    data = json.load(f)
                fields = ("돈", "직책", "에너지", "승급시도")
                known = [k for k in fields if _career_field(status, (k,)) is not None]
                if known and all(data.get(k) == _career_field(status, (k,)) for k in known):
                    match.append(p)
            except (OSError, ValueError, TypeError, AttributeError):
                continue
        if len(match) == 1:
            return match[0]
        if len(explicit) == 1 and explicit[0] in candidates:
            return explicit[0]
        raise OSError("professor_save.json 복사본이 여러 개입니다. 실제 career 저장 파일만 남겨 주세요.")
    raise FileNotFoundError("professor_save.json을 찾을 수 없습니다. 기존 career 저장 파일을 확인하세요.")


class ProfessorStore:
    """승급·미니게임과 공유하는 지갑. 저장 실패 시 구매를 허용하지 않습니다."""
    def __init__(self):
        self.path = None
        self.data = {}
        self.error = ""
        self.refresh()

    def _read(self):
        if self.path is None:
            self.path = resolve_professor_save()
        with self.path.open(encoding="utf-8-sig") as f:
            data = json.load(f)
        if not isinstance(data, dict) or type(data.get("돈")) is not int or data["돈"] < 0:
            raise ValueError("professor_save.json의 '돈'은 0 이상의 정수여야 합니다.")
        return data

    def refresh(self):
        try:
            self.data = self._read()
            self.error = ""
            return True
        except (OSError, ValueError, TypeError) as exc:
            if str(exc) != self.error:
                print("[교수님 저장 파일]", exc, file=sys.stderr)
            self.error = str(exc)
            self.data = {}
            return False

    def _write(self, data):
        # 전체 JSON의 다른 키(직책·기록·보상배율 등)는 그대로 유지합니다.
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             prefix=".professor_save_", suffix=".tmp", delete=False) as f:
                tmp = Path(f.name)
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
            os.replace(tmp, self.path)
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()
        self.data, self.error = data, ""

    def spend(self, price):
        if not self.refresh() or price < 0 or self.data["돈"] < price:
            return False
        data = dict(self.data)
        data["돈"] -= price
        try:
            self._write(data)
            return True
        except OSError as exc:
            self.error = str(exc)
            print("[상점 저장 실패]", exc, file=sys.stderr)
            return False

    def restore_energy(self, amount):
        if not self.refresh():
            return False
        data = dict(self.data)
        energy = data.get("에너지")
        if not isinstance(energy, (int, float)) or isinstance(energy, bool):
            return False
        data["에너지"] = min(100, max(0, energy + amount))
        try:
            self._write(data)
            return True
        except OSError as exc:
            self.error = str(exc)
            print("[에너지 저장 실패]", exc, file=sys.stderr)
            return False


# 상태창과 상점 공통 16-bit 팔레트 및 각진 프레임.
RETRO_DARK = (46, 38, 44)
RETRO_EDGE = (137, 105, 76)
RETRO_PAPER = (243, 218, 167)
RETRO_HEADER = (99, 69, 61)
RETRO_LCD = (180, 196, 137)
RETRO_LCD_DARK = (39, 58, 40)
RETRO_GOLD = (255, 233, 159)


def retro_frame(screen, rect, fill=RETRO_PAPER):
    pygame.draw.rect(screen, RETRO_DARK, rect.move(5, 5))
    pygame.draw.rect(screen, RETRO_DARK, rect)
    pygame.draw.rect(screen, RETRO_EDGE, rect.inflate(-4, -4))
    pygame.draw.rect(screen, fill, rect.inflate(-10, -10))


def retro_button(screen, rect, label, font, selected=False):
    hot = rect.collidepoint(pygame.mouse.get_pos())
    pygame.draw.rect(screen, RETRO_DARK, rect.move(2, 3))
    pygame.draw.rect(screen, RETRO_DARK, rect)
    pygame.draw.rect(screen, (237, 207, 142) if hot else RETRO_EDGE, rect.inflate(-4, -4))
    pygame.draw.rect(screen, RETRO_LCD if selected else ((250, 229, 182) if hot else (210, 180, 132)), rect.inflate(-8, -8))
    txt = font.render(label, True, RETRO_LCD_DARK if selected else RETRO_DARK)
    screen.blit(txt, txt.get_rect(center=rect.center))


class Progress:
    """집 저장에는 아이템·욕구·컴퓨터만, 돈/에너지는 ProfessorStore에서 관리."""
    def __init__(self, settings):
        data = settings.get("game", {})
        if not isinstance(data, dict):
            data = {}
        self.store = ProfessorStore()
        self.food = max(0, min(100, float(data.get("food", 75))))
        self.bladder = max(0, min(100, float(data.get("bladder", 80))))
        owned_houses = data.get("owned_houses", [])
        self.owned_houses = {"banjiha", load_saved_house(settings)}
        if isinstance(owned_houses, list):
            self.owned_houses.update(k for k in owned_houses if k in HOUSE_PRICES)
        owned_outfits = data.get("owned_outfits", [])
        self.owned_outfits = {"기본 의상"}
        if isinstance(owned_outfits, list):
            self.owned_outfits.update(k for k in owned_outfits if k in OUTFITS)
        self.outfit = data.get("outfit", "기본 의상")
        if self.outfit not in self.owned_outfits:
            self.outfit = "기본 의상"
        self.hygiene = max(0, min(100, float(data.get("hygiene", 75))))
        # 이전 버전의 무료 기본 PC는 미구매로 전환하되 유료 업그레이드는 보존.
        old_level = int(data.get("computer_level", 0))
        if old_level == 1 and not data.get("computer_purchased", False):
            old_level = 0
        self.computer_level = max(0, min(PC_MAX_LEVEL, old_level))
        saved_food = data.get("food_inventory", {})
        self.food_inventory = {name: max(0, int(saved_food.get(name, 0))) for name in FOOD_INFO} if isinstance(saved_food, dict) else {n: 0 for n in FOOD_INFO}
        owned = data.get("owned_furniture", [])
        self.owned_furniture = set(owned) if isinstance(owned, list) else set()
        # 기본 가구는 무료로 모두 제공하며, 이전 저장파일에서 사용 중인 가구도 소유 처리.
        for _, (_, items) in FurnitureShop.CATEGORIES.items():
            for _, name in items:
                self.owned_furniture.add(furniture_id(name, ""))
        previous_choices = settings.get("furniture", {})
        if isinstance(previous_choices, dict):
            self.owned_furniture.update(furniture_id(k, v) for k, v in previous_choices.items()
                                        if isinstance(v, str))
        self._decay_timer = 0.0

    @property
    def bonus(self):
        return max(0, self.computer_level - 1) * PC_BONUS_PER_LEVEL

    @property
    def upgrade_cost(self):
        if self.computer_level >= PC_MAX_LEVEL:
            return 0
        return PC_FIRST_PRICE if self.computer_level == 0 else self.computer_level * 40000

    @property
    def money(self):
        return self.store.data.get("돈")

    @property
    def money_text(self):
        return f"{self.money:,}원" if self.money is not None else "잔액 확인 불가"

    @property
    def energy(self):
        energy = self.store.data.get("에너지")
        return max(0, min(100, energy)) if isinstance(energy, (int, float)) else None

    def spend(self, price):
        return self.store.spend(price)

    def tick(self, dt, sleeping=False):
        self.bladder = max(0, self.bladder - dt * 0.06)
        self.food = max(0, self.food - dt * 0.045)
        self.hygiene = max(0, self.hygiene - dt * 0.025)
        if not sleeping:
            self._decay_timer += dt
            if self._decay_timer >= ENERGY_DECAY_SECONDS:
                self._decay_timer -= ENERGY_DECAY_SECONDS
                self.store.restore_energy(-1)

    def to_dict(self):
        return {"food": round(self.food, 2), "bladder": round(self.bladder, 2),
                "owned_houses": sorted(self.owned_houses), "owned_outfits": sorted(self.owned_outfits), "outfit": self.outfit,
                "hygiene": round(self.hygiene, 2), "computer_level": self.computer_level,
                "computer_purchased": self.computer_level > 0,
                "food_inventory": self.food_inventory,
                "owned_furniture": sorted(self.owned_furniture)}


def attempt_promotion_with_computer(bonus, *args, **kwargs):
    """기존 승급 콜백은 그대로 사용하고 확률 난수만 보정합니다.

    career_state에서 random.random()으로 확률을 판정하는 경우, 기준 확률에
    컴퓨터 레벨 * 2%p를 더하는 효과입니다. 추가 인자를 지원하는 백엔드는
    success_bonus / bonus_rate를 통해 직접 반영합니다.
    """
    if bonus <= 0:
        return attempt_promotion(*args, **kwargs)
    # 승급 함수에 명시적인 bonus 인자가 있으면 그 방식을 우선합니다.
    try:
        signature = inspect.signature(attempt_promotion)
    except (TypeError, ValueError):
        signature = None
    if signature is not None:
        for key in ("success_bonus", "bonus_rate", "computer_bonus"):
            if key in signature.parameters:
                kwargs.setdefault(key, bonus)
                return attempt_promotion(*args, **kwargs)

    # career_state 내부의 random 모듈 참조만 일시적으로 교체. 원본 함수·저장 방식 유지.
    globs = getattr(attempt_promotion, "__globals__", {})
    rng = globs.get("random")
    if rng is None:
        return attempt_promotion(*args, **kwargs)

    if callable(rng):  # from random import random
        globs["random"] = lambda: max(0., rng() - bonus)
    elif hasattr(rng, "random"):
        class BonusRandom:
            def random(self):
                return max(0., rng.random() - bonus)
            def randint(self, a, b):
                return max(a, rng.randint(a, b) - round((b - a + 1) * bonus))
            def randrange(self, *r_args):
                return rng.randrange(*r_args)
            def uniform(self, a, b):
                return a + (b - a) * max(0., rng.random() - bonus)
            def __getattr__(self, name):
                return getattr(rng, name)
        globs["random"] = BonusRandom()
    else:
        return attempt_promotion(*args, **kwargs)
    try:
        return attempt_promotion(*args, **kwargs)
    finally:
        globs["random"] = rng


class ItemPopup:
    """상점에서는 돈을 내고, 가구 버튼에서는 보유 디자인만 적용, 냉장고에서는 음식만 먹기."""
    def __init__(self, mode):
        self.mode = mode  # shop / furniture / fridge
        self.category = "음식"
        self.furniture_category = "주방"
        self.scroll = 0
        self.panel = pygame.Rect(155, 75, 790, 575)
        self.close_rect = pygame.Rect(self.panel.right - 54, self.panel.y + 13, 36, 33)
        self.font = pygame.font.SysFont("malgungothic", 18)
        self.small = pygame.font.SysFont("malgungothic", 15)
        self.heading = pygame.font.SysFont("malgungothic", 26, bold=True)
        self.hits = []
        self.preview_cache = {}

    def items(self, room):
        if self.mode == "shop" and self.category == "음식":
            return [{"kind": "food", "name": n, "price": p, "effect": effect} for n, p, effect in FOODS]
        if self.mode == "fridge":
            return [{"kind": "food", "name": n, "price": p, "effect": effect}
                    for n, p, effect in FOODS if room.progress.food_inventory.get(n, 0) > 0]
        if self.mode == "shop" and self.category == "컴퓨터":
            return [{"kind": "computer", "name": name, "level": level,
                     "price": PC_FIRST_PRICE if level == 1 else (level - 1) * 40000}
                    for level, name in enumerate(PC_NAMES, 1)]
        if self.mode == "shop" and self.category == "의상":
            return [{"kind": "outfit", "name": name, "price": price} for name, (price, _) in OUTFITS.items()]
        if self.mode == "shop" and self.category == "부동산":
            return [{"kind": "house", "name": h["name"], "key": h["key"], "price": HOUSE_PRICES[h["key"]]} for h in HOUSES]
        folder, names = FurnitureShop.CATEGORIES[self.furniture_category]
        result = []
        for label, name in names:
            for style, style_label in FurnitureShop.STYLES:
                fid = furniture_id(name, style)
                if self.mode == "furniture" and fid not in room.progress.owned_furniture:
                    continue
                if style and not os.path.isfile(os.path.join("img", "furniture", folder, style, name + ".png")):
                    continue
                result.append({"kind": "furniture", "name": name, "label": label,
                               "style": style, "style_label": style_label,
                               "folder": folder, "price": furniture_price(style)})
        return result

    def layout(self, room):
        items = self.items(room)
        first_y = self.panel.y + (155 if self.mode in ("shop", "furniture") and (self.mode == "furniture" or self.category == "가구") else 116)
        viewport = pygame.Rect(self.panel.x + 25, first_y, self.panel.width - 50, self.panel.bottom - 83 - first_y)
        cols, gap, row_h = 2, 12, 82
        cw = (viewport.width - gap) // 2
        total_rows = (len(items) + 1) // 2
        max_scroll = max(0, total_rows * (row_h + gap) - gap - viewport.height)
        self.scroll = min(max(0, self.scroll), max_scroll)
        entries = []
        for i, item in enumerate(items):
            col, row = i % 2, i // 2
            rect = pygame.Rect(viewport.x + col * (cw + gap), viewport.y + row * (row_h + gap) - self.scroll, cw, row_h)
            if rect.colliderect(viewport):
                entries.append((item, rect))
        return viewport, entries

    def handle(self, event, room):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return True
        if event.type == pygame.MOUSEWHEEL:
            self.scroll = max(0, self.scroll - event.y * 58)
            return False
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return False
        pos = event.pos
        if self.close_rect.collidepoint(pos) or not self.panel.collidepoint(pos):
            return True
        if self.mode == "shop":
            for i, value in enumerate(SHOP_TABS):
                if pygame.Rect(self.panel.x + 25 + i * 148, self.panel.y + 63, 138, 37).collidepoint(pos):
                    self.category, self.scroll = value, 0
                    return False
        if self.mode == "furniture" or (self.mode == "shop" and self.category == "가구"):
            for i, value in enumerate(FurnitureShop.CATEGORIES):
                if pygame.Rect(self.panel.x + 25 + i * 143, self.panel.y + 107, 135, 34).collidepoint(pos):
                    self.furniture_category, self.scroll = value, 0
                    return False
        viewport, entries = self.layout(room)
        if not viewport.collidepoint(pos):
            return False
        for item, rect in entries:
            if rect.collidepoint(pos):
                if self.mode == "shop":
                    room.buy_item(item)
                elif self.mode == "fridge":
                    room.eat_item(item["name"])
                elif self.mode == "furniture":
                    room.equip_furniture(item)
                return False
        return False

    def _write(self, screen, label, x, y, color=RETRO_DARK, font=None):
        screen.blit((font or self.font).render(str(label), True, color), (x, y))

    def _button(self, screen, rect, label, selected=False):
        retro_button(screen, rect, label, self.font, selected)

    def _preview(self, screen, item, rect):
        if item["kind"] == "food":
            draw_food(screen, item["name"], (rect.x+36, rect.centery), 1.4)
            return
        if item["kind"] == "outfit":
            c = OUTFITS[item["name"]][1] or RETRO_EDGE
            pygame.draw.polygon(screen, c, [(rect.x+31,rect.y+15),(rect.x+42,rect.y+15),(rect.x+39,rect.y+26),(rect.x+45,rect.y+52),(rect.x+36,rect.y+60),(rect.x+27,rect.y+52),(rect.x+33,rect.y+26)])
            return
        if item["kind"] == "house":
            path = next(h["town"] for h in HOUSES if h["key"] == item["key"])
        else:
            path = pc_path(item["level"]) if item["kind"] == "computer" else os.path.join("img", "furniture", item["folder"], item["style"], item["name"] + ".png")
        if path not in self.preview_cache:
            try:
                spr = pygame.image.load(path).convert_alpha()
                scale = min(61 / max(1, spr.get_width()), 56 / max(1, spr.get_height()))
                self.preview_cache[path] = pygame.transform.scale(spr, (max(1, round(spr.get_width() * scale)), max(1, round(spr.get_height() * scale))))
            except (OSError, pygame.error):
                self.preview_cache[path] = None
        spr = self.preview_cache[path]
        if spr:
            screen.blit(spr, spr.get_rect(center=(rect.x + 35, rect.centery)))
        else:
            pygame.draw.rect(screen, (133, 156, 182), (rect.x + 14, rect.y + 13, 39, 42), 2)

    def draw(self, screen, room):
        layer = pygame.Surface((W, H), pygame.SRCALPHA)
        layer.fill((30, 24, 27, 155))
        screen.blit(layer, (0, 0))
        retro_frame(screen, self.panel)
        pygame.draw.rect(screen, RETRO_HEADER, (self.panel.x+7, self.panel.y+7, self.panel.width-14, 48))
        names = {"shop": "컴퓨터 상점", "furniture": "내 가구  |  보유한 가구 배치",
                 "fridge": "냉장고  |  구매한 음식 먹기"}
        self._write(screen, names[self.mode], self.panel.x + 27, self.panel.y + 15, RETRO_GOLD, self.heading)
        wallet = pygame.Rect(self.panel.right-295, self.panel.y+13, 233, 34)
        pygame.draw.rect(screen, RETRO_DARK, wallet)
        pygame.draw.rect(screen, RETRO_LCD, wallet.inflate(-6,-6))
        self._write(screen, "G", wallet.x+9, wallet.y+6, RETRO_LCD_DARK, self.font)
        amount = self.font.render(room.progress.money_text, True, RETRO_LCD_DARK)
        screen.blit(amount, amount.get_rect(midright=(wallet.right-10,wallet.centery)))
        self._button(screen, self.close_rect, "X")
        if self.mode == "shop":
            for i, key in enumerate(SHOP_TABS):
                self._button(screen, pygame.Rect(self.panel.x + 25 + i * 148, self.panel.y + 63, 138, 37), key, self.category == key)
        if self.mode == "furniture" or (self.mode == "shop" and self.category == "가구"):
            for i, key in enumerate(FurnitureShop.CATEGORIES):
                self._button(screen, pygame.Rect(self.panel.x + 25 + i * 143, self.panel.y + 107, 135, 34), key, self.furniture_category == key)
        viewport, entries = self.layout(room)
        pygame.draw.rect(screen, RETRO_DARK, viewport.inflate(12, 12))
        pygame.draw.rect(screen, (226, 202, 153), viewport.inflate(6, 6))
        screen.set_clip(viewport)
        for item, rect in entries:
            owner = room.progress
            ident = furniture_id(item["name"], item["style"]) if item["kind"] == "furniture" else None
            owned = ident in owner.owned_furniture if ident is not None else False
            selected = item["kind"] == "furniture" and room.furniture_choices.get(item["name"], "") == item["style"]
            active = (owned if self.mode == "shop" else selected) or (item["kind"] == "computer" and item["level"] == owner.computer_level)
            if item["kind"] == "outfit": active = item["name"] in owner.owned_outfits
            if item["kind"] == "house": active = item["key"] in owner.owned_houses
            hot = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(screen, RETRO_DARK, rect)
            pygame.draw.rect(screen, RETRO_EDGE, rect.inflate(-4,-4))
            pygame.draw.rect(screen, RETRO_LCD if active else ((255,235,191) if hot else RETRO_PAPER), rect.inflate(-8,-8))
            plate = pygame.Rect(rect.x+7,rect.y+8,60,66)
            pygame.draw.rect(screen, RETRO_EDGE, plate)
            pygame.draw.rect(screen, (222,224,177), plate.inflate(-4,-4))
            self._preview(screen, item, rect)
            if item["kind"] == "food":
                count = owner.food_inventory.get(item["name"], 0)
                self._write(screen, item["name"], rect.x + 76, rect.y + 8, font=self.font)
                self._write(screen, f"포만감 +{item['effect']}  |  보유 {count}개", rect.x + 76, rect.y + 33, RETRO_LCD_DARK, self.small)
                action = f"{item['price']:,}원 · 구매" if self.mode == "shop" else "먹기 (1개 소모)"
            elif item["kind"] == "house":
                self._write(screen, item["name"], rect.x+76, rect.y+8)
                self._write(screen, "보유 중" if active else "새로운 주거 공간", rect.x+76, rect.y+33, RETRO_LCD_DARK, self.small)
                action = ("현재 거주 중" if item["key"] == HOUSE["key"] else "이사하기") if active else f"{item['price']:,}원 · 집 구매"
            elif item["kind"] == "outfit":
                self._write(screen, item["name"], rect.x+76, rect.y+8)
                self._write(screen, "착용 중" if owner.outfit == item["name"] else ("보유 중" if active else "구매 후 바로 착용"), rect.x+76, rect.y+33, RETRO_LCD_DARK, self.small)
                action = "착용하기" if active else f"{item['price']:,}원 · 구매"
            elif item["kind"] == "computer":
                level = item["level"]
                self._write(screen, f"Lv.{level}  {item['name']}", rect.x + 76, rect.y + 8)
                self._write(screen, f"연구 성공률 +{(level - 1)*2}%p", rect.x + 76, rect.y + 33, RETRO_LCD_DARK, self.small)
                if level < owner.computer_level:
                    action = "이전 모델"
                elif level == owner.computer_level:
                    action = "보유 중 (주택 자동 배치)"
                elif level == owner.computer_level + 1:
                    action = f"{item['price']:,}원 · " + ("구매" if level == 1 else "업그레이드")
                else:
                    action = "이전 레벨 구매 필요"
            else:
                self._write(screen, f"{item['label']} / {item['style_label']}", rect.x + 76, rect.y + 10, font=self.font)
                if self.mode == "shop":
                    action = "구매완료" if owned else f"{item['price']:,}원 · 구매"
                else:
                    action = "현재 배치 중" if selected else "배치하기"
            pygame.draw.rect(screen, RETRO_HEADER if not active else (66,75,55), (rect.x+73,rect.y+54,rect.width-80,22))
            self._write(screen, action, rect.x+80, rect.y+55, RETRO_GOLD, self.small)
        screen.set_clip(None)
        if not entries:
            self._write(screen, "보유한 아이템이 없습니다. 상점에서 구매해 주세요.", viewport.x + 42, viewport.y + 50)
        hint = ("컴퓨터는 주택에만 자동 배치됩니다. 다른 집에서는 구매만 가능" if self.mode == "shop" and self.category == "컴퓨터"
                else "마우스 휠로 목록 이동 | 구매 아이템은 save.json에 저장")
        pygame.draw.rect(screen, (210,180,132), (self.panel.x+15,self.panel.bottom-66,self.panel.width-30,54))
        self._write(screen, hint, self.panel.x + 25, self.panel.bottom - 59, RETRO_DARK, self.small)
        if room.toast and pygame.time.get_ticks() < room.toast_until:
            self._write(screen, room.toast, self.panel.x + 25, self.panel.bottom - 33, (126, 57, 38), self.small)


# === 상점/냉장고/컴퓨터 기능 끝 ===

# ---- 추가 이미지, 음향, 식사 및 연구 화면 ----
def preferred_hd(path):
    path = Path(path)
    hd = path.with_name(path.stem + "_hd" + path.suffix)
    return str(hd if hd.is_file() else path)


def start_home_music():
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(BASE_DIR / "audio" / "home_bgm.wav"))
        pygame.mixer.music.set_volume(.30)
        pygame.mixer.music.play(-1)
    except (OSError, pygame.error) as exc:
        print("[홈 BGM]", exc, file=sys.stderr)


def stop_home_music():
    if pygame.mixer.get_init():
        pygame.mixer.music.stop()


FOOD_COLORS = {"삼각김밥": (238,233,206), "컵라면": (205,118,60), "샌드위치": (214,164,83),
               "도시락": (228,200,126), "치킨": (178,102,44), "건강식": (96,155,74)}


def draw_food(screen, name, center, scale=1., remaining=1.):
    """도트 음식 6종: 식탁과 상점에서 공통 사용."""
    surf = pygame.Surface((40, 32), pygame.SRCALPHA)
    pygame.draw.ellipse(surf, (104,91,77), (2,15,36,15))
    pygame.draw.ellipse(surf, (242,235,213), (3,13,34,15))
    c = FOOD_COLORS[name]
    if name == "삼각김밥":
        pygame.draw.polygon(surf, c, [(9,22),(20,4),(31,22)])
        pygame.draw.rect(surf, (48,75,53), (16,15,9,8))
    elif name == "컵라면":
        pygame.draw.polygon(surf, (185,75,53), [(9,9),(31,9),(27,25),(13,25)])
        pygame.draw.ellipse(surf, c, (8,5,24,10))
        pygame.draw.line(surf, (243,211,117), (14,10),(25,10),2)
    elif name == "샌드위치":
        pygame.draw.polygon(surf, c, [(7,20),(20,5),(33,20)])
        pygame.draw.rect(surf, (66,126,63), (9,20,22,3))
        pygame.draw.rect(surf, (225,138,80), (12,23,17,2))
    elif name == "도시락":
        pygame.draw.rect(surf, (107,79,61), (5,7,30,18))
        pygame.draw.rect(surf, (242,229,197), (8,9,13,13))
        pygame.draw.rect(surf, c, (23,9,9,6))
        pygame.draw.rect(surf, (76,139,70), (23,17,9,5))
    elif name == "치킨":
        for x,y in [(9,10),(19,8),(24,16)]:
            pygame.draw.ellipse(surf, c, (x,y,11,10))
            pygame.draw.rect(surf, (242,215,173), (x+8,y+7,4,3))
    else:
        for x,y in [(8,10),(15,6),(22,11),(14,17)]:
            pygame.draw.rect(surf, c, (x,y,9,7))
        pygame.draw.rect(surf, (219,87,61), (21,13,5,5))
    if remaining < 1:
        # 먹은 부분은 접시 색으로 덮어 식사 진행을 보여줌.
        pygame.draw.ellipse(surf, (242,235,213), (max(12,int(34*remaining)),18, max(2,int(25*(1-remaining))),7))
    size = (max(1,round(40*scale)),max(1,round(32*scale)))
    surf = pygame.transform.scale(surf,size)
    screen.blit(surf, surf.get_rect(center=center))


def empty_table(size, style):
    """원본 식탁에 음식 모형이 합쳐졌을 때 사용하는 투명 빈 식탁 대체 이미지."""
    w,h = size
    surf=pygame.Surface(size, pygame.SRCALPHA)
    c={"Black":(65,63,68),"Sage":(137,157,121),"WalnutWood":(123,79,52),"Retro":(188,131,78),"Cottage":(218,196,160),"AntiqurRococo":(224,200,150),"MidCentury":(162,108,66)}.get(style,(191,144,99))
    dark=tuple(int(v*.66) for v in c)
    def pt(x,y): return (round(w*x),round(h*y))
    def poly(points,color): pygame.draw.polygon(surf,color,[pt(*v) for v in points])
    for x,y in ((.12,.35),(.5,.55),(.86,.35)):
        poly([(x,y),(x+.06,y),(x+.06,min(.99,y+.40)),(x,min(.99,y+.40))],dark)
    top=[(.02,.28),(.50,.04),(.98,.28),(.50,.54)]
    poly([(.02,.28),(.50,.54),(.50,.63),(.02,.37)],dark)
    poly([(.98,.28),(.50,.54),(.50,.63),(.98,.37)],tuple(int(v*.82) for v in c))
    poly(top,c)
    pygame.draw.lines(surf,dark,True,[pt(*v) for v in top],max(1,w//65))
    return surf


def draw_outfit(screen, name, spr, origin, facing):
    c=OUTFITS.get(name,(0,None))[1]
    if c is None or facing == "up": return
    w,h=spr.get_size(); x,y=origin
    cx=round(x+w*(.38 if facing=="left" else .62 if facing=="right" else .5))
    cy=round(y+h*.54)
    if name == "초록 스카프":
        pygame.draw.rect(screen,c,(cx-5,cy-2,10,4)); pygame.draw.rect(screen,c,(cx+1,cy+2,4,8))
    else:
        pygame.draw.polygon(screen,c,[(cx-3,cy),(cx+3,cy),(cx+1,cy+4),(cx+3,cy+12),(cx,cy+15),(cx-3,cy+12),(cx-1,cy+4)])


CHAPTERS = {
    "학부생": (1,"석사 과정 진출","첫 연구 프로젝트를 완성하고 대학원에 도전하자.", ("새로운 연구 프로젝트를 맡았다.","실험 결과를 정리하고 연구계획서를 점검하자.","준비가 끝났다. 석사 과정 승급 심사에 도전할까?")),
    "석사": (2,"박사 과정 진출","논문과 실험 결과를 바탕으로 박사 과정에 도전하자.", ("연구실에서 논문 초안을 검토한다.","실험을 재현하고 지도교수의 피드백을 반영했다.","박사 과정 승급 심사에 도전할까?")),
    "박사": (3,"교수 임용 도전","연구 실적과 강의 역량을 갖추고 교수 임용에 도전하자.", ("새로운 논문과 강의 자료를 준비했다.","연구 발표와 면접을 점검한다.","교수 임용 심사에 도전할까?")),
    "교수": (4,"일본 진출 교수","국제 공동연구와 해외 대학 진출에 도전하자.", ("해외 대학의 공동연구 제안을 받았다.","일본 연구진과 발표 및 면접을 준비했다.","일본 진출 승급 심사에 도전할까?")),
}


class ChapterResearch:
    """외부 승급 GUI 대신 메인 코드에서 장면을 제어하고 기존 승급 백엔드만 호출."""
    def __init__(self, room):
        self.room=room
        self.active=False
        self.font=pygame.font.SysFont("malgungothic",24)
        self.small=pygame.font.SysFont("malgungothic",17)
        self.big=pygame.font.SysFont("malgungothic",45,bold=True)
        self.next_rect=pygame.Rect(W-235,H-83,180,43)
        self.challenge=pygame.Rect(W//2-245,H-95,230,52)
        self.prepare=pygame.Rect(W//2+15,H-95,230,52)
        self.art=None

    def open(self,status):
        rank=self.room.progress.store.data.get("직책") or _career_field(status,("직책","rank"))
        self.rank=rank
        self.chapter=CHAPTERS.get(rank)
        self.active=True; self.started=pygame.time.get_ticks(); self.index=0
        self.phase="intro" if self.chapter else "result"
        self.result="최종 직책에 도달했거나 직책 정보를 확인할 수 없습니다."
        if self.chapter:
            path=Path(CAREER_DIR)/"img"/f"chapter_{self.chapter[0]}.png"
            try:
                art=pygame.image.load(preferred_hd(path)).convert()
                self.art=pygame.transform.smoothscale(art,(W,H))
            except (OSError,pygame.error):
                self.art=None

    def advance(self):
        if self.phase=="intro": self.phase="dialogue"
        elif self.phase=="dialogue":
            if self.index<len(self.chapter[3])-1: self.index+=1
            else: self.phase="choice"
        elif self.phase=="result": self.active=False

    def attempt(self):
        try:
            # 기존 콜백에 필수 인자가 있으면 임의로 추측하지 않고 명확히 알림.
            inspect.signature(attempt_promotion).bind()
            result=self.room.research_attempt()
            data=self.room.progress.store.data
            event=data.get("최근이벤트")
            new_rank=data.get("직책",self.rank)
            self.result=str(event or ("승급 성공!" if new_rank!=self.rank else result))
        except (TypeError,ValueError,OSError,KeyError) as exc:
            self.result="승급 모듈 연동 오류: "+str(exc)
            print("[연구하기]",exc,file=sys.stderr)
        self.phase="result"

    def handle(self,e):
        if e.type==pygame.KEYDOWN:
            if e.key==pygame.K_ESCAPE: self.active=False
            elif e.key in (pygame.K_RETURN,pygame.K_SPACE) and self.phase!="choice": self.advance()
        elif e.type==pygame.MOUSEBUTTONDOWN and e.button==1:
            if self.phase=="choice":
                if self.challenge.collidepoint(e.pos): self.attempt()
                elif self.prepare.collidepoint(e.pos): self.active=False
            elif self.phase=="intro" or self.next_rect.collidepoint(e.pos): self.advance()

    def text(self,screen,label,font,color,center=None,xy=None):
        img=font.render(str(label),True,color)
        screen.blit(img,img.get_rect(center=center) if center else xy)

    def wrap(self,screen,label,font,x,y,width):
        line=""
        for ch in str(label):
            if font.size(line+ch)[0]>width and line:
                self.text(screen,line,font,RETRO_DARK,xy=(x,y)); y+=font.get_linesize()+6; line=""
            line+=ch
        if line: self.text(screen,line,font,RETRO_DARK,xy=(x,y))

    def draw(self,screen):
        if self.phase=="intro" and pygame.time.get_ticks()-self.started>=3500: self.advance()
        screen.fill((46,38,44))
        if self.art: screen.blit(self.art,(0,0))
        else:
            # 원본 연구 이미지 미제공 시 선명한 벡터형 연구실 배경.
            pygame.draw.rect(screen,(73,70,72),(0,160,W,H-160))
            for x in range(60,W,140):
                pygame.draw.rect(screen,(115,101,84),(x,190,100,210))
                pygame.draw.rect(screen,(52,65,65),(x+7,200,86,90))
                pygame.draw.rect(screen,(177,190,144),(x+14,207,72,76))
        if self.phase=="intro":
            shade=pygame.Surface((W,H),pygame.SRCALPHA);shade.fill((25,20,24,215));screen.blit(shade,(0,0))
            num,title,desc,_=self.chapter
            self.text(screen,f"CHAPTER {num:02d}",self.font,RETRO_GOLD,center=(W//2,230))
            self.text(screen,title,self.big,RETRO_PAPER,center=(W//2,310))
            self.text(screen,desc,self.font,RETRO_PAPER,center=(W//2,390))
            self.text(screen,"클릭 또는 Enter로 계속",self.small,RETRO_GOLD,center=(W//2,540))
            return
        if self.chapter:
            num,title,desc,_=self.chapter
            top=pygame.Rect(16,16,520,66);retro_frame(screen,top)
            self.text(screen,f"CH.{num:02d}  {title}",self.font,RETRO_DARK,xy=(28,22))
            self.text(screen,desc,self.small,RETRO_DARK,xy=(28,51))
        panel=pygame.Rect(65,H-220,W-130,196);retro_frame(screen,panel)
        pygame.draw.rect(screen,RETRO_HEADER,(panel.x+9,panel.y+9,panel.width-18,32))
        self.text(screen,"연구 기록" if self.phase!="result" else "심사 결과",self.font,RETRO_GOLD,xy=(panel.x+20,panel.y+9))
        line=self.result if self.phase=="result" else self.chapter[3][self.index]
        self.wrap(screen,line,self.font,panel.x+25,panel.y+51,panel.width-50)
        if self.phase=="choice":
            retro_button(screen,self.challenge,"승급 심사 도전",self.font,True)
            retro_button(screen,self.prepare,"좀 더 준비하기",self.font)
        else:
            retro_button(screen,self.next_rect,"닫기" if self.phase=="result" else "다음",self.font)


class Room:
    def __init__(self):
        self._cache = {}                                                        # 집별 이미지 (한 번 읽은 뒤 재사용)
        self.house_open = False
        self.furniture_btn = pygame.image.load("img/ui/button/furniture.png").convert_alpha()
        self.furniture_btn_hover = pygame.image.load("img/ui/button/furniture_hover.png").convert_alpha()
        self.furniture_rect = self.furniture_btn.get_rect(topleft=(W-190, 76))
        self.popup = None  # ItemPopup("shop" / "furniture" / "fridge")
        self.computer_btn = pygame.Rect(W-190, 20, 154, 43)
        self.meal = None
        self.pc_image = self.pc_rect = self.pc_mask = None
        self.toast, self.toast_until = "", 0
        self._autosave_timer = 0.0
        self._wallet_refresh = -10000
        self.person = Person()
        self.img_chara = {}                                                     # 캐릭터 이미지 로딩 (방향, 걷기 단계)
        for facing in FACINGS:
            for step in range(3):
                spr = pygame.image.load("img/character/chara_" + facing + "_" + str(step) + ".png").convert_alpha()
                self.img_chara[(facing, step)] = pygame.transform.scale(
                    spr, (round(CHARA_SIZE[0] * SPR_SCALE), round(CHARA_SIZE[1] * SPR_SCALE)))
        self.img_motion = {}                                                    # 가구 동작 모션 이미지 (이름, 프레임, 좌우반전 여부)
        for name, (n, sec, ax, ay) in MOTIONS.items():
            for i in range(n):
                spr = pygame.image.load(MOTION_DIR + name + "_" + str(i) + ".png").convert_alpha()
                k = SPR_SCALE / MOTION_RES.get(name, 1)
                spr = pygame.transform.scale(spr, (round(spr.get_width() * k), round(spr.get_height() * k)))
                self.img_motion[(name, i, False)] = spr
                self.img_motion[(name, i, True)] = pygame.transform.flip(spr, True, False)
        self.img_shadow = pygame.image.load("img/character/shadow.png").convert_alpha()
        self.menu = None                                                        # 미니게임 선택 창 (열려 있을 때만)
        self.show_person = SHOW_PERSON
        self.debug = False
        settings = load_house_settings()
        house = load_saved_house(settings)
        self.furniture_choices = load_furniture_choices(settings, house)
        # 구 버전의 집별 furniture 데이터도 소유 목록으로 이어받습니다.
        merged_settings = dict(settings, furniture=self.furniture_choices)
        self.progress = Progress(merged_settings)
        self.set_house(house, save=False)

        # 주택의 책상에만 PNG 컴퓨터를 배치합니다.
        self.status_title = pygame.font.SysFont("malgungothic", 19, bold=True)
        self.status_font = pygame.font.SysFont("malgungothic", 15, bold=True)
        self.status_digits = pygame.font.SysFont("consolas", 18, bold=True)
        self.research_font = pygame.font.SysFont("malgungothic", 22, bold=True)
        self.research_story = None  # 실제 클릭할 때 승급 GUI와 이미지를 로딩
        self.research_error = ""
        self.research_error_until = 0

    def open_research(self):
        self.house_open = False
        self.interactions.menu_rect = None
        self.progress.store.refresh()
        self.research_story = ChapterResearch(self)
        self.research_story.open(safe_career_status())

    def research_attempt(self, *args, **kwargs):
        """원래 승급 결과와 비용은 career 모듈에 맡기고 컴퓨터 보너스만 적용."""
        result = attempt_promotion_with_computer(self.progress.bonus, *args, **kwargs)
        self.progress.store.refresh()
        self.save_game()
        return result

    def save_game(self):
        save_house(HOUSE["key"], self.furniture_choices, self.progress)

    def notify(self, message):
        self.toast = message
        self.toast_until = pygame.time.get_ticks() + 2500

    def open_popup(self, mode):
        self.house_open = False
        self.interactions.menu_rect = None
        self.progress.store.refresh()
        self.interactions.last_floor_click = None
        self.popup = ItemPopup(mode)

    def buy_item(self, item):
        price = item["price"]
        if item["kind"] == "house":
            key = item["key"]
            if key in self.progress.owned_houses:
                if key == HOUSE["key"]:
                    self.notify("이미 거주 중입니다.")
                else:
                    self.set_house(key)
                    self.popup = None
                return
            # 이미지가 누락된 집은 결제 전에 검사합니다.
            try:
                self.cache_house(key)
            except (OSError, pygame.error) as exc:
                self.notify("집 이미지가 누락되었습니다.")
                print(exc, file=sys.stderr)
                return
            if not self.progress.spend(price):
                self.notify("게임머니 부족 또는 저장 오류")
                return
            self.progress.owned_houses.add(key)
            self.save_game()
            self.notify("집 구매 완료! 이사하기를 눌러 주세요.")
            return
        if item["kind"] == "outfit":
            name = item["name"]
            if name not in self.progress.owned_outfits:
                if not self.progress.spend(price):
                    self.notify("게임머니 부족 또는 저장 오류")
                    return
                self.progress.owned_outfits.add(name)
            self.progress.outfit = name
            self.save_game()
            self.notify(f"{name} 착용 완료!")
            return
        if item["kind"] == "computer":
            self.upgrade_computer(item["level"])
            return
        if item["kind"] == "food":
            if not self.progress.spend(price):
                self.notify("저장 파일을 확인해 주세요." if self.progress.store.error else "게임머니가 부족합니다.")
                return
            self.progress.food_inventory[item["name"]] += 1
            self.notify(f"{item['name']} 구매! 냉장고에 보관했습니다.")
        else:
            ident = furniture_id(item["name"], item["style"])
            if ident in self.progress.owned_furniture:
                self.notify("이미 구매한 가구입니다. 가구 버튼에서 배치하세요.")
                return
            if not self.progress.spend(price):
                self.notify("저장 파일을 확인해 주세요." if self.progress.store.error else "게임머니가 부족합니다.")
                return
            self.progress.owned_furniture.add(ident)
            self.notify(f"{item['label']}({item['style_label']}) 구매 완료!")
        self.save_game()

    def eat_item(self, name):
        if self.progress.food_inventory.get(name, 0) <= 0:
            self.notify("냉장고에 해당 음식이 없습니다.")
            return
        ic = self.interactions
        dest = ic.HOUSE_DESTINATIONS[HOUSE["key"]].get("sit", ic.SEAT_POS)
        if not ic._move_to(dest, "eat", "left" if HOUSE["key"] == "banjiha" else "right"):
            self.notify("식탁까지 이동할 수 없습니다.")
            return
        self.meal = name
        self.popup = None
        self.show_person = True

    def finish_meal(self):
        name, self.meal = self.meal, None
        if name and self.progress.food_inventory.get(name, 0) > 0:
            self.progress.food_inventory[name] -= 1
            self.progress.food = min(100.0, self.progress.food + FOOD_INFO[name][1])
            self.progress.bladder = max(0, self.progress.bladder - 5)
            self.notify(f"{name} 식사 완료!")
            self.save_game()

    def equip_furniture(self, item):
        ident = furniture_id(item["name"], item["style"])
        if ident not in self.progress.owned_furniture:
            self.notify("상점에서 먼저 구매해야 합니다.")
            return
        if self.change_furniture(item["folder"], item["name"], item["style"]):
            self.notify(f"{item['label']}({item['style_label']}) 배치 완료!")
        else:
            self.notify("현재 집에는 설치할 수 없거나 이미지가 없습니다.")

    def upgrade_computer(self, level):
        if level <= self.progress.computer_level:
            self.notify("이미 구매한 컴퓨터 또는 이전 모델입니다.")
            return
        if level != self.progress.computer_level + 1 or level > PC_MAX_LEVEL:
            self.notify("이전 레벨부터 순서대로 구매해 주세요.")
            return
        try:
            image = pygame.image.load(pc_path(level)).convert_alpha()
        except (OSError, pygame.error):
            self.notify("컴퓨터 PNG가 없습니다. img 폴더를 확인하세요.")
            return
        if not self.progress.spend(self.progress.upgrade_cost):
            self.notify("저장 파일을 확인해 주세요." if self.progress.store.error else "게임머니가 부족합니다.")
            return
        self.progress.computer_level = level
        self.refresh_computer(image)
        self.save_game()
        self.notify(f"Lv.{level} 구매 완료! 연구 성공률 +{self.progress.bonus * 100:.0f}%p")

    def refresh_computer(self, image=None):
        self.pc_image = self.pc_rect = self.pc_mask = None
        if HOUSE["key"] != "house" or not self.progress.computer_level:
            return
        try:
            self.pc_image = image if image is not None else pygame.image.load(pc_path(self.progress.computer_level)).convert_alpha()
        except (OSError, pygame.error):
            self.notify("컴퓨터 PNG를 불러올 수 없습니다.")
            return
        x, y = iso(*PC_DESK_ANCHOR)
        dx, dy = PC_SPRITE_OFFSET
        self.pc_rect = self.pc_image.get_rect(topleft=(round(x + dx), round(y + dy)))
        self.pc_mask = pygame.mask.from_surface(self.pc_image)

    def hit_computer(self, pos):
        return (self.pc_rect is not None and self.pc_rect.collidepoint(pos)
                and bool(self.pc_mask.get_at((pos[0] - self.pc_rect.x, pos[1] - self.pc_rect.y))))

    def current_status(self):
        return self.progress.store.data

    def draw_status(self, screen):
        """16-bit LCD 상태창: 청결, 포만감, 에너지, 용변, 직책, 공유 지갑."""
        r = pygame.Rect(STATUS_RECT)
        x, y = r.topleft
        dark = RETRO_DARK
        retro_frame(screen, r)
        pygame.draw.rect(screen, RETRO_HEADER, (x+7, y+7, 224, 29))
        def text(label, px, py, color=dark, font=None):
            screen.blit((font or self.status_font).render(str(label), True, color), (px, py))
        text("교수님 상태", x+15, y+10, (255,237,190), self.status_title)
        for k in range(3):
            pygame.draw.rect(screen, (224,180,104), (x+199+k*8,y+17,5,5))
        pygame.draw.rect(screen, (66,75,55), (x+12,y+42,214,150))
        pygame.draw.rect(screen, RETRO_LCD, (x+15,y+45,208,144))
        for i, (label, amount, color) in enumerate((("청결", self.progress.hygiene, (62,113,77)),
                                                    ("포만감", self.progress.food, (156,83,52)),
                                                    ("에너지", self.progress.energy, (119,76,109)),
                                                    ("용변", self.progress.bladder, (66,108,145)))):
            yy = y+48+i*35
            text(label,x+22,yy,RETRO_LCD_DARK)
            val = self.status_digits.render(f"{amount:03.0f}" if amount is not None else "---", True, RETRO_LCD_DARK)
            screen.blit(val,val.get_rect(topright=(x+216,yy-1)))
            for j in range(10):
                cell=pygame.Rect(x+23+j*19,yy+19,16,10)
                pygame.draw.rect(screen,(125,145,103),cell)
                fill=max(0,min(1,(amount or 0)/10-j))
                if fill:
                    pygame.draw.rect(screen,color,(cell.x,cell.y,round(cell.width*fill),cell.height))
        rank = self.current_status().get("직책", "확인 불가")
        pygame.draw.rect(screen,(210,180,132),(x+12,y+198,214,25))
        text("직책",x+20,y+201)
        rank_img=self.status_font.render(str(rank),True,dark)
        screen.blit(rank_img,rank_img.get_rect(topright=(x+218,y+201)))
        pygame.draw.rect(screen,(91,68,53),(x+12,y+227,214,24))
        text("G",x+20,y+228,(255,218,116),self.status_digits)
        money=self.status_font.render(self.progress.money_text,True,RETRO_GOLD)
        screen.blit(money,money.get_rect(topright=(x+218,y+230)))

    def cache_house(self, key):
        cfg = next(h for h in HOUSES if h["key"] == key)
        if key not in self._cache:
            town = pygame.image.load(cfg["town"]).convert()
            room, room_layers = load_room_layers(key)
            imgs = {n: pygame.image.load("img/" + cfg["IMG_DIR"][n] + "/" + n + ".png").convert_alpha() for n in cfg["IMG_POS"]}
            for n in cfg.get("flip", ()):
                if n in imgs:
                    imgs[n] = pygame.transform.flip(imgs[n], True, False)
            front = pygame.image.load(cfg["front"]).convert_alpha() if cfg.get("front") else None
            self._cache[key] = (town, room, imgs, front)
            self.bg_layers_cache = getattr(self, "bg_layers_cache", {})
            self.bg_layers_cache[key] = room_layers

    def set_house(self, key, save=True):
        if key not in self.progress.owned_houses:
            self.notify("부동산에서 먼저 집을 구매하세요.")
            return False
        cfg = next(h for h in HOUSES if h["key"] == key)
        self.cache_house(key)
        apply_house(cfg)
        self.meal = None
        self.img_town, self.img_bg, self.base_images, self.img_front = self._cache[key]
        self.bg_layers = self.bg_layers_cache[key]
        self.img = self.base_images.copy()
        self.mirror = None
        self.prepare_dining()
        for folder, items in FurnitureShop.CATEGORIES.values():
            for _, name in items:
                style = self.furniture_choices.get(name)
                if style is not None:
                    self._apply_furniture(folder, name, style)
        self.refresh_computer()
        self.interactions = InteractionController(self)
        p = self.person
        p.pos, p.path = list(cfg["start"]), []
        p.idle(1.0)
        if save:
            self.save_game()
        return True

    # === 가구 디자인 적용과 저장 시작 ===
    def _apply_furniture(self, folder, name, style):
        if name == "mirror" and not style:
            self.mirror = None
            return True
        if style not in {directory for directory, _ in FurnitureShop.STYLES}:
            return False
        slot = "kitchen_b" if name == "kitchen" and "kitchen_b" in self.base_images else name
        if name != "mirror" and slot not in self.base_images:
            return False

        replacements = {}
        assets = [(name, slot)]
        if name == "shower_base" and "glass" in self.base_images:
            assets.append(("glass", "glass"))
        try:
            for filename, target in assets:
                if not style and target in self.base_images:
                    replacements[target] = self.base_images[target]
                    continue
                path = os.path.join("img", "furniture", folder, style, filename + ".png")
                image = pygame.image.load(path).convert_alpha()
                if target in HOUSE.get("flip", ()) or target == "kitchen_b":
                    image = pygame.transform.flip(image, True, False)
                if target in self.base_images:
                    size = self.base_images[target].get_size()
                    if image.get_size() != size:
                        image = pygame.transform.scale(image, size)
                replacements[target] = image
        except (OSError, pygame.error):
            return False

        if name == "mirror":
            self.mirror = replacements["mirror"]
        else:
            self.img.update(replacements)
            if name == "dining":
                self.prepare_dining(style)
        return True

    def change_furniture(self, folder, name, style):
        previous_images = self.img.copy()
        if not self._apply_furniture(folder, name, style):
            return False
        key = HOUSE["key"]
        self.furniture_choices[name] = style
        for target, image in self.img.items():
            if image is not previous_images[target]:
                self.interactions.image_masks[target] = pygame.mask.from_surface(image)
        self.save_game()
        return True

    # === 가구 디자인 적용과 저장 끝 ===

    def prepare_dining(self, style=""):
        # 가구 PNG에 음식이 합쳐진 경우를 위해 빈 식탁 PNG 우선, 없으면 빈 도트 식탁 생성.
        path = os.path.join("img", "furniture", "kitchen", style, "dining_empty.png")
        original = self.img["dining"]
        try:
            image = pygame.image.load(path).convert_alpha()
            self.img["dining"] = pygame.transform.scale(image, original.get_size())
        except (OSError, pygame.error):
            self.img["dining"] = empty_table(original.get_size(), style)

    def open_computer_menu(self, rect):
        self.interactions.last_floor_click = None
        self.interactions._open_menu(rect, (("연구하기", "research"), ("상점", "shop")), (5.85, 5.9), "right")

    def open_work(self):
        self.interactions.last_floor_click = None
        self.interactions.menu_rect = None
        self.menu = MiniGameMenu()

    def hit_door(self, pos):
        layer = self.bg_layers.get("door")
        if layer is None or not layer.get_rect().collidepoint(pos):
            return False
        return layer.get_at(pos).a > 32

    def door_rect(self):
        return self.bg_layers["door"].get_bounding_rect(min_alpha=32)

    def update(self, dt):
        # 팝업이 열린 동안에도 같은 JSON 스냅샷을 갱신합니다.
        now = pygame.time.get_ticks()
        if now - self._wallet_refresh >= 250:
            self._wallet_refresh = now
            self.progress.store.refresh()
        if self.popup or self.menu or (self.research_story is not None and self.research_story.active):
            return
        self.progress.tick(dt, sleeping=self.interactions.action == "sleep")
        self._autosave_timer += dt
        if self._autosave_timer >= 15.0:
            self._autosave_timer = 0.0
            self.save_game()
        if self.show_person:
            if not self.interactions.update(dt):
                self.person.update(dt)
            p = self.person                                   # 방 밖으로 못 나가게 한 번 더 고정
            p.pos[0] = min(max(p.pos[0], 0.3), NX - 0.3)
            p.pos[1] = min(max(p.pos[1], 0.3), NY - 0.3)

# === 가구 그리기와 캐릭터 앞뒤 순서 시작 ===
    def draw_img(self, screen, name):
        screen.blit(self.img[name], IMG_POS[name])
        # 컴퓨터는 책상과 같은 깊이 레이어에서 그려 캐릭터/칸막이와 앞뒤 정렬.
        if name == "desk" and self.pc_image is not None:
            screen.blit(self.pc_image, self.pc_rect)
        if name == "dining" and self.meal and self.interactions.action == "eat":
            rect = self.img[name].get_rect(topleft=IMG_POS[name])
            draw_food(screen, self.meal, (rect.centerx, rect.y+max(8, round(rect.height*.25))), 0.85, remaining=max(.15, 1-self.interactions.action_time/5))

    def person_over(self):
        """걸어다닐 때 캐릭터를 그 가구보다 위(앞)에 그려야 하는 가구 이름들: 냉장고 근처, 샤워·볼일 직후"""
        ic = self.interactions
        if ic.action is not None or ic.pending_action:
            return ()
        px, py = self.person.pos
        names = []
        fr = OBST.get("fridge")
        if fr and fr[0] - 0.9 <= px <= fr[2] + 0.9 and fr[1] - 0.9 <= py <= fr[3] + 0.9:
            names.append("fridge")
        gl = DEPTH_RECT.get("glass")
        if gl and "shower_base" in self.img and gl[0] - 0.8 <= px <= gl[2] + 0.8 and gl[1] - 0.8 <= py <= gl[3] + 0.8:
            names.append("shower_base")                          # 샤워부스 근처를 걸을 때 바닥판은 캐릭터 아래
        if gl and "glass" in self.img and gl[0] - 0.3 <= px <= gl[2] + 0.3 and gl[1] - 0.3 <= py <= gl[3] + 0.3:
            names.append("glass")                                # 부스 안을 걸을 때는 반지하처럼 유리보다 위
        if ic.boost:
            (bx, by), radius, boost_names = ic.boost
            if math.hypot(px - bx, py - by) <= radius:
                names.extend(boost_names)
            else:
                ic.boost = None
        return tuple(n for n in names if n in self.img)

    def _cover(self, screen, name):
        """가구 그림 중 캐릭터와 겹치는 부분만 캐릭터 위에 다시 그림"""
        fx, fy = self.person.feet()
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        rect = self.img[name].get_rect(topleft=IMG_POS[name])
        part = area.clip(rect)
        if part.width > 0 and part.height > 0:
            screen.blit(self.img[name], part.topleft, (part.x - rect.x, part.y - rect.y, part.width, part.height))

    def person_under(self):
        """걸어다닐 때 캐릭터를 그 가구보다 아래(뒤)에 그려야 하는 가구: 샤워부스 안에 있을 때 유리"""
        ic = self.interactions
        if ic.action is not None or "glass" not in self.img or "glass" not in DEPTH_RECT:
            return ()
        x0, y0, x1, y1 = DEPTH_RECT["glass"]
        px, py = self.person.pos
        if x0 - 0.3 <= px <= x1 + 0.3 and y0 - 0.3 <= py <= y1 + 0.3:
            return ("glass",)
        return ()

    def _partition_cover(self, screen):
        """반지하식 그리기: 화장실 칸막이 안쪽에 있는 캐릭터는 칸막이(wall_bj_*)에 가려지게 칸막이를 겹쳐 그림"""
        if HOUSE["key"] != "banjiha":
            return
        spec = self.interactions.spec()
        px, py = spec["spot"] if spec else self.person.pos
        if not (px < 2.45 and py < 2.45):
            return
        fx, fy = iso(px, py, 0)
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        for name in IMG_KEY:
            if not name.startswith("wall_bj") or name not in self.img:
                continue
            rect = self.img[name].get_rect(topleft=IMG_POS[name])
            part = area.clip(rect)
            if part.width > 0 and part.height > 0:
                screen.blit(self.img[name], part.topleft, (part.x - rect.x, part.y - rect.y, part.width, part.height))

    def _bed_cover(self, screen):
        """반지하식 그리기: 침대 바깥쪽(뒤쪽, 화면 왼쪽)을 걷는 캐릭터는 침대에 가려지게 침대를 겹쳐 그림"""
        if self.interactions.action is not None or "bed" not in self.img or "bed" not in OBST:
            return
        bx0, by0, bx1, by1 = OBST["bed"]
        px, py = self.person.pos
        if not (px < bx0 + 0.1 and by0 - 0.4 <= py <= by1):
            return
        fx, fy = self.person.feet()
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        bed = self.img["bed"].get_rect(topleft=IMG_POS["bed"])
        part = area.clip(bed)
        if part.width > 0 and part.height > 0:
            screen.blit(self.img["bed"], part.topleft, (part.x - bed.x, part.y - bed.y, part.width, part.height))

    # === 가구 그리기와 캐릭터 앞뒤 순서 끝 ===

    def draw_person(self, screen):
        p = self.person
        fx, fy = p.feet()
        if self.interactions.action is None:
            screen.blit(self.img_shadow, (fx - self.img_shadow.get_width() // 2, fy - self.img_shadow.get_height() // 2))
        if self.interactions.draw_pose(screen):
            return
        if p.state == "walk":
            step = (0, 1, 0, 2)[int(p.t * (14 if p.fast else 8)) % 4]                  # 다리 번갈아
            bob = round(SPR_SCALE) if step else 0
        else:
            step, bob = 0, 0
        spr = self.img_chara[(p.facing, step)]
        origin = (fx - spr.get_width() // 2, fy - spr.get_height() + round(SPR_SCALE) - bob)
        screen.blit(spr, origin)
        draw_outfit(screen, self.progress.outfit, spr, origin, p.facing)

    def draw_debug(self, screen):
        for i in range(int(NX / 0.25) + 1):
            for j in range(int(NY / 0.25) + 1):
                x, y = i * 0.25, j * 0.25
                pygame.draw.circle(screen, (80, 220, 120) if walkable(x, y) else (230, 80, 80), iso(x, y), 2)
        for x0, y0, x1, y1 in OBST.values():
            pygame.draw.polygon(screen, (255, 90, 90), [iso(x0, y0), iso(x1, y0), iso(x1, y1), iso(x0, y1)], 2)

    def draw_rect_mode(self, screen):
        """아파트: 바닥 물건 → 가구·칸막이·캐릭터를 영역(x,y) 앞뒤 관계로 정렬해서 뒤에서 앞으로 그림"""
        for name in DEPTH_UNDER:
            self.draw_img(screen, name)
        if not self.show_person:
            for name in DEPTH_ORDER:
                self.draw_img(screen, name)
            return
        names = DEPTH_ORDER + [None]                                    # None = 캐릭터
        px, py = self.person.pos
        me = (px - 0.15, py - 0.15, px + 0.15, py + 0.15)
        over = self.person_over()
        spec = self.interactions.spec()
        if spec:
            if spec["prect"]:
                me = spec["prect"]                                      # 모션 중에는 정해 둔 영역으로 앞뒤 정렬
            over = ("shower_base",) if spec["motion"] == "shower" and "shower_base" in DEPTH_ORDER else ()
        rects = [DEPTH_RECT[n] for n in DEPTH_ORDER] + [me]
        order = [i for i in rect_order(rects)]
        k = order.index(len(rects) - 1)
        last = max([order.index(DEPTH_ORDER.index(n)) for n in over if n in DEPTH_ORDER] + [-1])
        if last > k:                                                    # 캐릭터를 그 가구들 바로 뒤로 옮김 (=가구보다 위)
            order.insert(last, order.pop(k))
        for i in order:
            if names[i] is None:
                self.draw_person(screen)
            else:
                self.draw_img(screen, names[i])
        if spec:
            for name in spec["over"]:                                    # 동작 중 유리 등: 캐릭터 위에 겹쳐 그림 (유리보다 아래)
                if name in self.img:
                    self._cover(screen, name)

    def draw(self, screen):
        screen.blit(self.img_town, (0, 0))                       # 주택가 배경
        screen.blit(self.img_bg, (0, 0))
        if self.mirror is not None:
            x, y = IMG_POS["sink"]
            height = {"banjiha": 65, "apartment": 74, "house": 77}[HOUSE["key"]]
            screen.blit(self.mirror, (x, y - height))
        if HOUSE["depth"] == "rect":
            self.draw_rect_mode(screen)
        else:
            ents = [(IMG_KEY[name], lambda name=name: self.draw_img(screen, name)) for name in IMG_KEY]
            if self.show_person:                      # 캐릭터는 위치(x+y)로 가구와 같은 깊이 순서에 끼워 넣음
                p = self.person
                depth = p.pos[0] + p.pos[1] + 0.01
                action = self.interactions.action
                if action in ("sit", "eat"):
                    depth = IMG_KEY["chair"] - 0.01
                elif action == "sleep":
                    depth = IMG_KEY["bed"] + 0.01
                ents.append((depth, lambda: self.draw_person(screen)))
            for _, fn in sorted(ents, key=lambda e: e[0]):
                fn()
        if self.img_front is not None:
            screen.blit(self.img_front, (0, 0))                  # 마당 울타리 등: 방·가구·캐릭터보다 위
        if self.debug:
            self.draw_debug(screen)
        furniture_hover = self.furniture_rect.collidepoint(pygame.mouse.get_pos()) or (self.popup is not None and self.popup.mode == "furniture")
        screen.blit(self.furniture_btn_hover if furniture_hover else self.furniture_btn, self.furniture_rect)
        # 책상/PC가 없는 집에서는 동일한 컴퓨터 메뉴에 접속하는 임시 UI를 제공합니다.
        if self.pc_rect is None:
            retro_button(screen, self.computer_btn, "컴퓨터 접속", self.research_font)
        self.draw_status(screen)
        self.interactions.draw(screen)
        if self.research_error and pygame.time.get_ticks() < self.research_error_until:
            notice = pygame.font.SysFont("malgungothic", 15).render(self.research_error, True, (255, 210, 180))
            screen.blit(notice, (16, 24))
        if self.toast and pygame.time.get_ticks() < self.toast_until and not self.popup:
            text = self.status_font.render(self.toast, False, (255,235,183))
            screen.blit(text, (16, 90))
        if self.popup:
            self.popup.draw(screen, self)
        if self.menu:
            self.menu.draw(screen)                                                 # 미니게임 선택 창 (맨 위)
        if self.research_story is not None and self.research_story.active:
            self.research_story.draw(screen)                                       # career 폴더의 기존 승급 GUI


# === 가구 상호작용과 바닥 클릭 이동 시작 ===
class InteractionController:
    """가구 상호작용 메뉴와 바닥 클릭 이동을 한곳에서 처리한다."""
    SEAT_POS = (3.12, 3.90)
    SHOWER_POS = (0.85, 0.85)
    HOUSE_DESTINATIONS = {
        "banjiha": {"open": (1.15, 4.85)},
        "apartment": {
            "sit": (10.35, 2.7), "sleep": (2.9, 1.7), "toilet": (5.55, 2.3),
            "wash": (5.6, 1.6), "open": (9.15, 2.55), "shower": (5.35, 0.85),
        },
        "house": {
            "sit": (5.55, 2.6), "sleep": (2.9, 6.2), "toilet": (1.05, 2.25),
            "wash": (1.0, 1.55), "open": (4.35, 2.6),
        },
    }
    MENU_W, MENU_H = 150, 38
    FURNITURE_ACTIONS = {
        "chair": ((("앉기", "sit"),), SEAT_POS, "left"),
        "desk_chair": ((("앉기", "desk_sit"),), (5.85, 5.9), "right"),
        "bed": ((("자기", "sleep"),), (3.0, 1.5), "right"),
        "shower_base": ((("샤워", "shower"),), SHOWER_POS, "left"),
        "glass": ((("샤워", "shower"),), SHOWER_POS, "left"),
        "toilet": ((("볼일 보기", "toilet"),), (1.5, 1.0), "right"),
        "sink": ((("손 씻기", "wash"),), (0.95, 1.85), "up"),
        "fridge": ((("열기", "open"),), (1.15, 5.35), "left"),
    }
    INTERACTIVE_OBJECTS = ("fridge", "sink", "toilet", "bed", "shower_base", "glass", "chair", "desk_chair")

    def __init__(self, room):
        self.room = room
        self.shower_entry = (5.6, 1.55) if HOUSE["key"] == "apartment" else (1.0, 1.5)
        self.menu_rect = None
        self.option_rects = []
        self.menu_options = ()
        self.menu_destination = None
        self.menu_facing = None
        self.pending_action = None
        self.pending_facing = None
        self.walking_to_click = False
        self.leaving_shower = False
        self.action = None
        self.action_time = 0.0
        self.boost = None                      # 가구 동작 직후 캐릭터 그리기 순서 보정
        self.marker_pos = None
        self.marker_target = None
        self.marker_time = 0.0
        self.last_floor_click = None
        self.menu_font = pygame.font.SysFont("malgungothic", 18)
        self.image_masks = {
            name: pygame.mask.from_surface(image)
            for name, image in room.img.items()
        }
        self.button_images = {}
        for action in ("sit", "sleep", "shower", "toilet", "wash", "open", "research"):
            path = os.path.join("img", "ui", "button", f"btn_{action}.png")
            try:
                image = pygame.image.load(path).convert_alpha()
            except (OSError, pygame.error):
                continue
            width, height = image.get_size()
            scale = min(self.MENU_W / width, self.MENU_H / height)
            size = (max(1, round(width * scale)), max(1, round(height * scale)))
            self.button_images[action] = pygame.transform.smoothscale(image, size)
        if "sit" in self.button_images:
            self.button_images["desk_sit"] = self.button_images["sit"]

    def _clear_marker(self):
        self.marker_pos = None
        self.marker_target = None

    def _open_menu(self, furniture_rect, options, destination, facing):
        self.menu_options = options
        self.menu_destination = destination
        self.menu_facing = facing
        self.menu_rect = pygame.Rect(0, 0, self.MENU_W, len(options) * self.MENU_H)
        self.menu_rect.center = furniture_rect.center
        self.menu_rect.clamp_ip(pygame.Rect(0, 0, W, H))
        x, y = self.menu_rect.topleft
        self.option_rects = []
        for i, (_, action) in enumerate(options):
            row = pygame.Rect(x, y + i * self.MENU_H, self.MENU_W, self.MENU_H)
            image = self.button_images.get(action)
            rect = image.get_rect(center=row.center) if image is not None else row
            self.option_rects.append(rect)

    def _nearest_path(self, destination):
        x, y = destination
        start = tuple(self.room.person.pos)
        prefix = []
        if blocked(*start) and (self.action == "shower" or self.leaving_shower):
            start = self.shower_entry
            prefix = [start]
        candidates = [
            (x + dx * 0.25, y + dy * 0.25)
            for radius in range(0, 9)
            for dx in range(-radius, radius + 1)
            for dy in range(-radius, radius + 1)
            if max(abs(dx), abs(dy)) == radius
        ]
        candidates = [
            (min(NX - 0.3, max(0.3, px)), min(NY - 0.3, max(0.3, py)))
            for px, py in candidates
        ]
        candidates = sorted(set(candidates), key=lambda point: math.hypot(point[0] - x, point[1] - y))
        for point in candidates:
            if walkable(*point):
                path = plan(start, point)
                if path:
                    return prefix + path
        return None

    def _move_to(self, destination, action=None, facing=None):
        if action == "shower":
            path = self._nearest_path(self.shower_entry)
            if path:
                # The enclosure is normally blocked; enter it only for the shower action.
                path.append(destination)
        else:
            path = self._nearest_path(destination)
        if not path:
            return False
        person = self.room.person
        self.room.meal = None
        person.fast = False
        person.path = path
        person.state = "walk"
        self.pending_action = action
        self.pending_facing = facing
        self.walking_to_click = action is None
        self.leaving_shower = False
        self.action = None
        self.action_time = 0.0
        self.boost = None                      # 가구 동작 직후 캐릭터 그리기 순서 보정
        return True

    def _hit_image(self, name, pos):
        image = self.room.img[name]
        rect = image.get_rect(topleft=IMG_POS[name])
        if not rect.collidepoint(pos):
            return False
        mask = self.image_masks[name]
        return bool(mask.get_at((pos[0] - rect.x, pos[1] - rect.y)))

    def handle_click(self, pos):
        if self.menu_rect:
            for rect, (_, action) in zip(self.option_rects, self.menu_options):
                if rect.collidepoint(pos):
                    self.menu_rect = None
                    self.last_floor_click = None
                    if action == "shop":
                        self.room.open_popup("shop")
                    elif action == "work":
                        self.room.open_work()
                    elif action == "research":
                        # 앉아 있는 중이면 그대로 연구 화면, 아니면 의자로 이동 후 연구.
                        if self.action == "desk_sit" or not self.room.show_person or self.room.pc_rect is None:
                            self.room.open_research()
                        elif not self._move_to(self.menu_destination, "research", "right"):
                            self.room.open_research()
                    elif action == "open":
                        # 원래 냉장고 열기 메뉴에서만 음식 목록 접근.
                        # 캐릭터가 숨겨졌거나 길찾기가 실패해도 보유 음식 선택 가능.
                        if not self.room.show_person or not self._move_to(self.menu_destination, action, self.menu_facing):
                            self.room.open_popup("fridge")
                    else:
                        self._move_to(self.menu_destination, action, self.menu_facing)
                    return True
            if self.menu_rect.collidepoint(pos):
                self.menu_rect = None
                return True
            self.menu_rect = None

        if self.room.hit_computer(pos):
            self._clear_marker()
            self.last_floor_click = None
            self.room.open_computer_menu(self.room.pc_rect)
            return True
        for name in self.INTERACTIVE_OBJECTS:
            if name in self.room.img and self._hit_image(name, pos):
                self.last_floor_click = None
                options, destination, facing = self.FURNITURE_ACTIONS[name]
                action = options[0][1]
                destination = self.HOUSE_DESTINATIONS[HOUSE["key"]].get(action, destination)
                self._clear_marker()
                anchor = "shower_base" if name == "glass" else name
                furniture_rect = self.room.img[anchor].get_rect(topleft=IMG_POS[anchor])
                self._open_menu(furniture_rect, options, destination, facing)
                return True
        if any(self._hit_image(name, pos) for name in IMG_POS):
            self.last_floor_click = None
            self._clear_marker()
            return True
        if self.room.hit_door(pos):
            self.last_floor_click = None
            self._clear_marker()
            self._open_menu(self.room.door_rect(), (("출근하기", "work"),), None, None)
            return True

        sx, sy = pos
        sum_xy = 2 * (sy - OY) / TH
        diff_xy = 2 * (sx - OX) / TW
        world = ((sum_xy + diff_xy) / 2, (sum_xy - diff_xy) / 2)
        if not (0 <= world[0] <= NX and 0 <= world[1] <= NY):
            return False
        self._clear_marker()
        self.marker_pos = pos
        self.marker_time = 0.0
        now = pygame.time.get_ticks()
        prev = self.last_floor_click
        fast = bool(prev and now-prev[0] <= 350 and math.dist(pos, prev[1]) <= 18)
        self.last_floor_click = None if fast else (now, pos)
        if self._move_to(world):
            self.room.person.fast = fast
            self.marker_target = tuple(self.room.person.path[-1])
        else:
            self._clear_marker()
        return True

    def update(self, dt):
        self.marker_time += dt
        if self.marker_target is not None:
            person = self.room.person
            arrived = math.hypot(person.pos[0] - self.marker_target[0],
                                 person.pos[1] - self.marker_target[1]) <= 0.05
            path_changed = person.path and tuple(person.path[-1]) != self.marker_target
            if arrived or path_changed or not person.path:
                self._clear_marker()
        if self.walking_to_click or self.leaving_shower:
            person = self.room.person
            person.update(dt, allow_pause=False)
            if not person.path:
                self.walking_to_click = False
                self.leaving_shower = False
            return True
        if not self.pending_action and not self.action:
            return False

        person = self.room.person
        if self.pending_action:
            if person.path:
                person.state = "walk"
                person.update(dt, allow_pause=False)
            if not person.path:
                self.action = self.pending_action
                self.pending_action = None
                if self.pending_facing is not None:
                    person.facing = self.pending_facing
                self.pending_facing = None
                self.action_time = 0.0
                person.state, person.timer = "idle", 1e9
                if self.action == "open":
                    self.room.open_popup("fridge")
                elif self.action == "research":
                    self.action = "desk_sit"
                    self.room.open_research()
            return True

        self.action_time += dt
        person.state, person.timer = "idle", 1e9
        if self.action in ("sleep", "shower", "wash", "open", "toilet", "eat"):
            duration = {"sleep": 8.0, "shower": 5.0, "wash": 4.0, "open": 3.0, "toilet": 5.0, "eat": 5.0}[self.action]
            if self.action_time < duration:
                return True
            if self.action == "shower":
                self.room.progress.hygiene = min(100.0, self.room.progress.hygiene + 40)
                self.room.save_game()
                self.action = None
                person.path = [self.shower_entry]
                person.state = "walk"
                self.leaving_shower = True
                return True
            if self.action == "sleep":
                if self.room.progress.store.restore_energy(40):
                    self.room.notify("충분히 잤어요! 피곤함이 줄었습니다.")
                else:
                    self.room.notify("에너지 저장 파일을 확인해 주세요.")
                self.room.save_game()
            if self.action == "eat":
                self.room.finish_meal()
                self.action = "sit"
                self.action_time = 0
                return True
            if self.action == "toilet":
                self.room.progress.bladder = min(100, self.room.progress.bladder + 65)
                self.room.save_game()
            if self.action == "wash":
                self.room.progress.hygiene = min(100.0, self.room.progress.hygiene + 16)
                self.room.save_game()
            self.action = None
            person.idle(1.0)
        return True

    def spec(self):
        """지금 하는 가구 동작의 자리 정보 (ACT_SPECS). 동작 중이 아니면 None"""
        if not self.action:
            return None
        return ACT_SPECS.get(HOUSE["key"], {}).get("sit" if self.action == "eat" else self.action)

    def draw_pose(self, screen):
        spec = self.spec()
        if spec is None:
            return False
        room = self.room
        n, sec, ax, ay = MOTIONS[spec["motion"]]
        spr = room.img_motion[(spec["motion"], int(self.action_time / sec) % n, spec["mirror"])]
        if spec["mirror"]:
            ax = spr.get_width() / SPR_SCALE - ax
        if spec["shadow"]:
            fx, fy = iso(spec["spot"][0], spec["spot"][1], 0)
            screen.blit(room.img_shadow, (fx - room.img_shadow.get_width() // 2, fy - room.img_shadow.get_height() // 2))
        sx, sy = iso(spec["spot"][0], spec["spot"][1], spec["z"])
        origin = (round(sx - ax * SPR_SCALE), round(sy - ay * SPR_SCALE) + round(SPR_SCALE))
        screen.blit(spr, origin)
        if self.action in ("sit", "eat", "desk_sit"):
            facing = "left" if spec["motion"] == "sit_left" else "right"
            draw_outfit(screen, room.progress.outfit, spr, origin, facing)
        if self.action == "eat" and room.meal:
            # 앉은 캐릭터의 손과 음식 한 입이 입 쪽으로 움직이는 도트 애니메이션.
            direction = -1 if spec["motion"] == "sit_left" else 1
            phase = (1-math.cos(self.action_time*math.tau/0.9))/2
            hx = round(sx+direction*(13-5*phase)); hy = round(sy-29-20*phase)
            pygame.draw.line(screen, (218,175,136), (round(sx+direction*5),round(sy-32)), (hx,hy), 4)
            pygame.draw.rect(screen, (245,206,167), (hx-3,hy-3,6,6))
            pygame.draw.rect(screen, FOOD_COLORS[room.meal], (hx-2,hy-6,5,4))
        if spec["back"]:                                      # 등받이만 캐릭터 위에 다시 그림 (등받이 앞 / 나머지 의자 뒤)
            name, side, ratio = spec["back"]
            im = room.img[name]
            w, h = im.get_size()
            cx = round(w * 0.42) if side == "right" else 0
            cw = w - cx if side == "right" else round(w * 0.58)
            screen.blit(im, (IMG_POS[name][0] + cx, IMG_POS[name][1]), (cx, 0, cw, round(h * ratio)))
        return True


    def draw(self, screen):
        if self.marker_pos:
            x, y = self.marker_pos
            pulse = round(abs(math.sin(self.marker_time * 5)) * 2)
            pygame.draw.ellipse(screen, (255, 245, 125), (x - 11 - pulse, y - 5 - pulse, 22 + pulse * 2, 10 + pulse * 2), 2)
            pygame.draw.circle(screen, (255, 255, 220), (x, y), 3)
        if self.menu_rect:
            mouse = pygame.mouse.get_pos()
            for rect, (label, action) in zip(self.option_rects, self.menu_options):
                image = self.button_images.get(action)
                if image is not None:
                    screen.blit(image, rect.topleft)
                    continue
                hover = rect.collidepoint(mouse)
                if action in ("research", "shop", "work"):
                    pygame.draw.rect(screen, (42, 34, 38), rect.move(3, 3))
                    pygame.draw.rect(screen, (104, 75, 53), rect)
                    pygame.draw.rect(screen, (247, 217, 155) if hover else (218, 183, 120), rect.inflate(-6, -6))
                    text = self.menu_font.render(label, False, (42, 34, 38))
                    screen.blit(text, text.get_rect(center=rect.center))
                    continue
                pygame.draw.rect(screen, (70, 65, 58) if hover else (45, 43, 40), rect, border_radius=5)
                pygame.draw.rect(screen, (230, 220, 200), rect, 1, border_radius=5)
                text = self.menu_font.render(label, True, (255, 255, 245))
                screen.blit(text, text.get_rect(center=rect.center))


# === 가구 상호작용과 바닥 클릭 이동 끝 ===

# ----------------------------------------------------------------------------
# 인트로 화면 전용 영역 (기존 게임 로직과 완전히 분리)
# ----------------------------------------------------------------------------
def show_intro(screen, clock):
    """게임 시작 전 픽셀 아트 화면 2장을 2.6초 간격으로 반복 표시."""
    intro_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img", "ntro")
    try:
        frames = [pygame.image.load(preferred_hd(Path(intro_dir)/filename)).convert()
                  for filename in ("intro_fire.png", "intro_calm.png")]
    except (OSError, pygame.error) as exc:
        # 인트로 파일이 없어도 기존 게임은 정상 실행되도록 처리합니다.
        print("[인트로] 이미지 파일을 불러올 수 없어 인트로를 생략합니다:", exc,
              file=sys.stderr)
        return True

    frames = [image if image.get_size() == (W, H)
              else pygame.transform.smoothscale(image, (W, H)) for image in frames]
    start_button = pygame.Rect(250, 567, 600, 147)
    switch_ms = 2600  # 기존 약 6초 → 2.6초: 더 빠르게 장면 전환
    started_at = pygame.time.get_ticks()

    while True:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return False
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    return True
            if (event.type == pygame.MOUSEBUTTONUP and event.button == 1
                    and start_button.collidepoint(event.pos)):
                return True

        frame_index = ((pygame.time.get_ticks() - started_at) // switch_ms) % 2
        screen.blit(frames[frame_index], (0, 0))

        # 이미지 자체의 '게임 시작' 버튼을 클릭할 수 있게 하고, 마우스 오버만 강조합니다.
        if start_button.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(screen, (255, 243, 149), start_button, 4, border_radius=18)
        pygame.display.flip()


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))     # 어디서 실행해도 img 폴더를 찾도록
    pygame.init()
    start_home_music()
    pygame.display.set_caption("Isometric Room")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    if not show_intro(screen, clock):
        pygame.quit()
        return
    room = Room()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if room.research_story is not None and room.research_story.active:
                if e.type == pygame.QUIT:
                    running = False
                else:
                    room.research_story.handle(e)  # ESC는 승급 화면만 닫음
                continue
            if room.menu:                                         # 미니게임 선택 창이 열려 있으면 입력은 그쪽으로
                act = room.menu.handle(e)
                if act == "quit":
                    running = False
                elif act == "close":
                    room.menu = None
                elif act:                                         # ("play", 게임)
                    stop_home_music()
                    try:
                        screen, quit_all = play_minigame(screen, act[1])
                    finally:
                        start_home_music()
                    room.progress.store.refresh()
                    room.save_game()
                    room.menu.down = None
                    if quit_all:
                        running = False
                    break                                         # 게임 중에 쌓인 이벤트는 버림
                continue
            if e.type == pygame.QUIT:
                running = False
            elif room.popup is not None:
                if room.popup.handle(e, room):
                    room.popup = None
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_F1:
                    room.debug = not room.debug
                elif e.key == pygame.K_p:
                    room.show_person = not room.show_person
                elif e.key == pygame.K_g:
                    room.open_work()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if room.interactions.menu_rect and room.interactions.menu_rect.collidepoint(e.pos):
                    room.interactions.handle_click(e.pos)
                elif room.pc_rect is None and room.computer_btn.collidepoint(e.pos):
                    room.open_computer_menu(room.computer_btn)
                elif room.furniture_rect.collidepoint(e.pos):
                    room.open_popup("furniture")
                elif not pygame.Rect(STATUS_RECT).inflate(10, 10).collidepoint(e.pos):
                    room.interactions.handle_click(e.pos)
        room.update(dt)
        if room.menu:
            room.menu.update(dt)
        room.draw(screen)
        pygame.display.flip()
    room.save_game()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()