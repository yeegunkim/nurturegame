"""
- 실행:   pip install pygame   →   python MyLittleProfessor2_retro.py
- 이미지: 이 파일과 같은 폴더의 img 폴더(하위 폴더별로 분류) 안 PNG 를 pygame.image.load("img/폴더/파일명.png") 로 불러옵니다.
- 조작:   P 키 = 캐릭터 켜기/끄기,  F1 = 이동 가능 범위 표시,  ESC = 종료
- 집 선택: 출근하기 버튼 아래 '집 선택' 버튼을 누르면 왼쪽에 목록(반지하 / 아파트 / 주택)이 펼쳐짐 (숫자키 1 / 2 / 3 도 가능).  선택한 집은 save.json 에 저장되어 다음 실행 때 그대로 열림
- 추가:   상점(음식/가구 구매) · 가구(보유 가구 배치) · 냉장고 클릭 → 열기 · 컴퓨터 구매/업그레이드는 상점, 연구는 주택 컴퓨터 클릭
- 상태:   우측 하단 청결/배고픔/피곤함/직책/게임머니. 돈·에너지·직책은 career/professor_save.json 등 기존 승급 저장 파일에서 공유
- 버튼:   화면 오른쪽 위 '출근하기' 버튼(또는 G 키) = 미니게임 선택 창 열기 (◀ ▶ / 방향키 / 드래그로 넘기기, 카드 클릭 또는 Enter = 시작, ESC = 닫기)
          게임 안에서 ESC(타이틀/결과 화면) = 선택 창으로 복귀. 게임 목록은 아래 MINIGAMES 에서 설정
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
from story_event_gui import CareerStoryUI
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
    FAST_SPEED = 1.8 
    SPEED = 1.1                                     # 타일/초

    def __init__(self):
        self.pos = [3.8, 3.4]
        self.facing = "down"
        self.state, self.timer = "idle", 1.5
        self.path = []
        self.t = 0.0

    def decide(self):
        if random.random() < 0.3:
            self.idle(random.uniform(1.5, 3.5))
        else:
            self.wander()

    def idle(self, sec):
        self.state, self.timer = "idle", sec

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
        step = self.SPEED * dt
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
STATUS_RECT = (W - 254, H - 242, 238, 226)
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
    def fatigue(self):
        energy = self.store.data.get("에너지")
        return 100 - max(0, min(100, energy)) if isinstance(energy, (int, float)) else None

    def spend(self, price):
        return self.store.spend(price)

    def tick(self, dt):
        self.food = max(0, self.food - dt * 0.045)
        self.hygiene = max(0, self.hygiene - dt * 0.025)
        self._decay_timer += dt

    def to_dict(self):
        return {"food": round(self.food, 2),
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
            for i, value in enumerate(("음식", "가구", "컴퓨터")):
                if pygame.Rect(self.panel.x + 25 + i * 145, self.panel.y + 63, 136, 37).collidepoint(pos):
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
            # 음식은 별도 이미지가 없어도 알아볼 수 있게 미니 픽셀 접시를 그림.
            pygame.draw.ellipse(screen, (216, 229, 229), (rect.x + 9, rect.y + 27, 48, 20))
            pygame.draw.ellipse(screen, (220, 167, 87), (rect.x + 19, rect.y + 22, 27, 21))
            pygame.draw.rect(screen, (130, 198, 108), (rect.x + 26, rect.y + 22, 10, 5))
            return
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
        names = {"shop": "상점  |  음식·가구·컴퓨터", "furniture": "내 가구  |  보유한 가구 배치",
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
            for i, key in enumerate(("음식", "가구", "컴퓨터")):
                self._button(screen, pygame.Rect(self.panel.x + 25 + i * 145, self.panel.y + 63, 136, 37), key, self.category == key)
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

class Room:
    def __init__(self):
        self._cache = {}                                                        # 집별 이미지 (한 번 읽은 뒤 재사용)
        self.house_btn = {}                                                     # 집 선택 버튼 이미지
        for h in HOUSES:
            self.house_btn[h["key"]] = {s: pygame.image.load("img/ui/button/" + h["key"] + s + ".png").convert_alpha()
                                        for s in ("", "_hover", "_on", "_lock")}
        self.img_sel = {s: pygame.image.load("img/ui/button/select" + s + ".png").convert_alpha() for s in ("", "_hover")}
        self.house_open = False                                                 # 집 선택 목록이 펼쳐져 있는지
        bw, bh = self.house_btn["banjiha"][""].get_size()
        sw, sh = self.img_sel[""].get_size()
        self.sel_rect = pygame.Rect(WORK_BTN_POS[0], WORK_BTN_POS[1] + 52 + HOUSE_SEL_GAP, sw, sh)   # 출근하기 버튼 바로 아래
        self.furniture_btn = pygame.image.load("img/ui/button/furniture.png").convert_alpha()
        self.furniture_btn_hover = pygame.image.load("img/ui/button/furniture_hover.png").convert_alpha()
        self.furniture_rect = self.furniture_btn.get_rect(
            topleft=(self.sel_rect.left, self.sel_rect.bottom + HOUSE_SEL_GAP)
        )
        self.popup = None  # ItemPopup("shop" / "furniture" / "fridge")
        self.shop_btn = pygame.Rect(self.furniture_rect.left, self.furniture_rect.bottom + 12, 154, 43)
        self.pc_image = self.pc_rect = self.pc_mask = None
        self.toast, self.toast_until = "", 0
        self._autosave_timer = 0.0
        self._wallet_refresh = -10000
        self.house_rects = {h["key"]: pygame.Rect(self.sel_rect.left - HOUSE_BTN_GAP - bw,           # 집 선택 버튼 왼쪽에 세로 목록
                                                  self.sel_rect.top + i * (bh + HOUSE_BTN_GAP), bw, bh)
                            for i, h in enumerate(HOUSES)}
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
        self.btn_img = pygame.image.load("img/ui/button/work.png").convert_alpha()             # 출근하기 버튼
        self.btn_hover = pygame.image.load("img/ui/button/work_hover.png").convert_alpha()
        self.btn_rect = pygame.Rect(WORK_BTN_POS, self.btn_img.get_size())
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
        """src/career 안의 기존 파이썬·JSON·픽셀 이미지를 그대로 사용합니다."""
        self.house_open = False
        self.interactions.menu_rect = None
        if self.research_story is None:
            try:
                self.research_story = CareerStoryUI(
                    CAREER_DIR, (W, H), self.research_attempt,
                    self.research_font, self.research_font, self.research_font)
            except (OSError, ValueError, KeyError, pygame.error) as exc:
                self.research_error = "career 폴더 파일을 확인해 주세요. 자세한 오류는 터미널을 확인하세요."
                self.research_error_until = pygame.time.get_ticks() + 4500
                print("[연구하기] 승급 시나리오 로딩 실패:", exc, file=sys.stderr)
                return
        try:
            self.research_story.open(get_status())
        except (OSError, ValueError, KeyError) as exc:
            self.research_error = "승급 저장 데이터에 문제가 있습니다. 터미널을 확인하세요."
            self.research_error_until = pygame.time.get_ticks() + 4500
            print("[연구하기] 승급 저장 데이터 읽기 실패:", exc, file=sys.stderr)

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
        self.popup = ItemPopup(mode)

    def buy_item(self, item):
        price = item["price"]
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
        self.progress.food_inventory[name] -= 1
        self.progress.food = min(100.0, self.progress.food + FOOD_INFO[name][1])
        self.notify(f"{name} 먹기 완료! 배고픔이 줄었습니다.")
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
        """16-bit LCD 상태창: 청결, 배고픔, 피곤함, 직책, 공유 지갑."""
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
        pygame.draw.rect(screen, (66,75,55), (x+12,y+42,214,115))
        pygame.draw.rect(screen, RETRO_LCD, (x+15,y+45,208,109))
        for i, (label, amount, color) in enumerate((("청결", self.progress.hygiene, (62,113,77)),
                                                    ("배고픔", 100-self.progress.food, (156,83,52)),
                                                    ("피곤함", self.progress.fatigue, (119,76,109)))):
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
        pygame.draw.rect(screen,(210,180,132),(x+12,y+163,214,25))
        text("직책",x+20,y+166)
        rank_img=self.status_font.render(str(rank),True,dark)
        screen.blit(rank_img,rank_img.get_rect(topright=(x+218,y+166)))
        pygame.draw.rect(screen,(91,68,53),(x+12,y+192,214,24))
        text("G",x+20,y+193,(255,218,116),self.status_digits)
        money=self.status_font.render(self.progress.money_text,True,RETRO_GOLD)
        screen.blit(money,money.get_rect(topright=(x+218,y+195)))

    def set_house(self, key, save=True):
        """집 바꾸기: 방 크기/가구/배경을 새로 적용하고 캐릭터를 방 안 시작 위치로 옮김"""
        cfg = next(h for h in HOUSES if h["key"] == key)
        if cfg["locked"]:
            return
        apply_house(cfg)
        if key not in self._cache:
            town = pygame.image.load(cfg["town"]).convert()                    # 집마다 다른 배경화면
            room, room_layers = load_room_layers(key)
            imgs = {n: pygame.image.load("img/" + IMG_DIR[n] + "/" + n + ".png").convert_alpha() for n in IMG_POS}
            for n in cfg.get("flip", ()):                                       # 좌우 반전해서 쓰는 가구
                if n in imgs:
                    imgs[n] = pygame.transform.flip(imgs[n], True, False)
            front = pygame.image.load(cfg["front"]).convert_alpha() if cfg.get("front") else None   # 방 위에 덮어 그리는 앞 레이어(마당 울타리 등)
            self._cache[key] = (town, room, imgs, front)
            self.bg_layers_cache = getattr(self, "bg_layers_cache", {})
            self.bg_layers_cache[key] = room_layers
        self.img_town, self.img_bg, self.base_images, self.img_front = self._cache[key]
        self.bg_layers = self.bg_layers_cache[key]
        self.img = self.base_images.copy()
        self.mirror = None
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

    def house_button_at(self, pos):
        if not self.house_open:
            return None
        for key, r in self.house_rects.items():
            if r.collidepoint(pos):
                return key
        return None

    def draw_house_buttons(self, screen):
        mouse = pygame.mouse.get_pos()
        hot = self.house_open or self.sel_rect.collidepoint(mouse)
        screen.blit(self.img_sel["_hover" if hot else ""], self.sel_rect)         # 집 선택 버튼
        if not self.house_open:
            return
        for h in HOUSES:                                                           # 펼쳐진 하위 버튼 (반지하/아파트/주택)
            k, r = h["key"], self.house_rects[h["key"]]
            if h["locked"]:
                state = "_lock"
            elif k == HOUSE["key"]:
                state = "_on"
            else:
                state = "_hover" if r.collidepoint(mouse) else ""
            screen.blit(self.house_btn[k][state], r)

    def update(self, dt):
        # 팝업이 열린 동안에도 같은 JSON 스냅샷을 갱신합니다.
        now = pygame.time.get_ticks()
        if now - self._wallet_refresh >= 250:
            self._wallet_refresh = now
            self.progress.store.refresh()
        if self.popup:
            return
        self.progress.tick(dt)
        self._autosave_timer += dt
        if self._autosave_timer >= 15.0:
            self._autosave_timer = 0.0
            self.save_game()
        if self.research_story is not None and self.research_story.active:
            return  # 승급 스토리 진행 중에만 기존 캐릭터 이동 일시 정지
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
            step = (0, 1, 0, 2)[int(p.t * 8) % 4]                  # 다리 번갈아
            bob = round(SPR_SCALE) if step else 0
        else:
            step, bob = 0, 0
        spr = self.img_chara[(p.facing, step)]
        screen.blit(spr, (fx - spr.get_width() // 2, fy - spr.get_height() + round(SPR_SCALE) - bob))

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
                if action == "sit":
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
        hover = self.btn_rect.collidepoint(pygame.mouse.get_pos())
        screen.blit(self.btn_hover if hover else self.btn_img, self.btn_rect)      # 출근하기 버튼
        furniture_hover = self.furniture_rect.collidepoint(pygame.mouse.get_pos()) or (self.popup is not None and self.popup.mode == "furniture")
        screen.blit(self.furniture_btn_hover if furniture_hover else self.furniture_btn, self.furniture_rect)
        self.draw_house_buttons(screen)                                            # 집 선택 버튼
        retro_button(screen, self.shop_btn, "상점", self.research_font, self.popup is not None and self.popup.mode == "shop")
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
                path = plan(self.room.person.pos, point)
                if path:
                    return path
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
                    if action == "research":
                        # 앉아 있는 중이면 그대로 연구 화면, 아니면 의자로 이동 후 연구.
                        if self.action == "desk_sit" or not self.room.show_person:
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
            self._open_menu(self.room.pc_rect, (("연구하기", "research"),), (5.85, 5.9), "right")
            return True
        for name in self.INTERACTIVE_OBJECTS:
            if name in self.room.img and self._hit_image(name, pos):
                options, destination, facing = self.FURNITURE_ACTIONS[name]
                action = options[0][1]
                destination = self.HOUSE_DESTINATIONS[HOUSE["key"]].get(action, destination)
                self._clear_marker()
                anchor = "shower_base" if name == "glass" else name
                furniture_rect = self.room.img[anchor].get_rect(topleft=IMG_POS[anchor])
                self._open_menu(furniture_rect, options, destination, facing)
                return True
        if any(self._hit_image(name, pos) for name in IMG_POS):
            self._clear_marker()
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
        if self._move_to(world):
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
        if self.action in ("sleep", "shower", "wash", "open", "toilet"):
            duration = {"sleep": 8.0, "shower": 5.0, "wash": 4.0, "open": 3.0, "toilet": 5.0}[self.action]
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
        return ACT_SPECS.get(HOUSE["key"], {}).get(self.action)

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
        screen.blit(spr, (round(sx - ax * SPR_SCALE), round(sy - ay * SPR_SCALE) + round(SPR_SCALE)))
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
                if action == "research":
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
        frames = [pygame.image.load(os.path.join(intro_dir, filename)).convert()
                  for filename in ("intro_fire.png", "intro_calm.png")]
    except (OSError, pygame.error) as exc:
        # 인트로 파일이 없어도 기존 게임은 정상 실행되도록 처리합니다.
        print("[인트로] 이미지 파일을 불러올 수 없어 인트로를 생략합니다:", exc,
              file=sys.stderr)
        return True

    frames = [image if image.get_size() == (W, H)
              else pygame.transform.scale(image, (W, H)) for image in frames]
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
                    screen, quit_all = play_minigame(screen, act[1])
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
                    room.menu = MiniGameMenu()
                elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    room.set_house(HOUSES[e.key - pygame.K_1]["key"])
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if room.shop_btn.collidepoint(e.pos):
                    room.open_popup("shop")
                elif room.btn_rect.collidepoint(e.pos):
                    room.menu = MiniGameMenu()
                elif room.furniture_rect.collidepoint(e.pos):
                    room.house_open = False
                    room.interactions.menu_rect = None
                    room.open_popup("furniture")
                elif room.sel_rect.collidepoint(e.pos):
                    room.house_open = not room.house_open                   # 집 선택 목록 열기/닫기
                elif room.house_button_at(e.pos):
                    room.set_house(room.house_button_at(e.pos))
                    room.house_open = False
                elif (room.interactions.menu_rect and room.interactions.menu_rect.collidepoint(e.pos)) or not pygame.Rect(STATUS_RECT).inflate(10, 10).collidepoint(e.pos):
                    room.house_open = False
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