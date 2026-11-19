"""
- 실행:   pip install pygame   →   python MyLittleProfessor.py
- 이미지: 이 파일과 같은 폴더의 img 폴더(하위 폴더별로 분류) 안 PNG 를 pygame.image.load("img/폴더/파일명.png") 로 불러옵니다.
- 조작:   P 키 = 캐릭터 켜기/끄기,  F1 = 이동 가능 범위 표시,  ESC = 종료
- 집 선택: 출근하기 버튼 아래 '집 선택' 버튼을 누르면 왼쪽에 목록(반지하 / 아파트 / 주택)이 펼쳐짐 (숫자키 1 / 2 / 3 도 가능).  선택한 집은 save.json 에 저장되어 다음 실행 때 그대로 열림
- 버튼:   화면 오른쪽 위 '출근하기' 버튼(또는 G 키) = 미니게임 선택 창 열기 (◀ ▶ / 방향키 / 드래그로 넘기기, 카드 클릭 또는 Enter = 시작, ESC = 닫기)
          게임 안에서 ESC(타이틀/결과 화면) = 선택 창으로 복귀. 게임 목록은 아래 MINIGAMES 에서 설정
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

    def update(self, dt):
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
        if self.state == "walk" and random.random() < 0.15 * dt:     # 가끔 멈춤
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


HOUSES = [
    dict(key="banjiha", name="반지하", locked=False, depth="key",           # 허름한 반지하 원룸 (옛 '오피스텔' 원룸)
         town="img/background/banjiha/banjiha_exterior.png", room="img/background/banjiha/banjiha_interior.png",
         NX=NX, NY=NY, OX=OX, OY=OY,
         OBST=dict(OBST, counter=(0.08, 2.50, 0.78, 4.50), fridge=(0.08, 4.50, 0.80, 5.20)),   # 주방을 화장실 칸막이 쪽으로 붙임 (현관문 자리 확보)
         IMG_POS=dict(IMG_POS, kitchen=(337, 216), fridge=(304, 307)),
         IMG_DIR=IMG_DIR, IMG_KEY=IMG_KEY,
         start=(3.8, 3.4)),
    dict(key="apartment", name="아파트", locked=False, depth="rect",
         town="img/background/apartment/apartment_exterior.png", room="img/background/apartment/apartment_interior.png",
         NX=12, NY=5, OX=382, OY=229, OBST=APT_OBST,
         IMG_POS={n: p for n, p, r, l in APT_ITEMS},
         IMG_DIR={n: _space_dir(n) for n, p, r, l in APT_ITEMS}, flip=FLIP_ITEMS,
         IMG_KEY={},
         items=APT_ITEMS, start=(3.0, 3.8)),
    dict(key="house", name="주택", locked=False, depth="rect",          # 마당이 있는 쓰리룸 단독주택
         town="img/background/house/house_exterior.png", room="img/background/house/house_interior.png",
         front="img/background/house/house_exterior_front.png",
         NX=10, NY=8, OX=502, OY=217, OBST=HOUSE_OBST,
         IMG_POS={n: p for n, p, r, l in HOUSE_ITEMS},
         IMG_DIR={n: _space_dir(n) for n, p, r, l in HOUSE_ITEMS}, flip=FLIP_ITEMS,
         IMG_KEY={},
         items=HOUSE_ITEMS, start=(8.2, 3.2)),
]
HOUSE = HOUSES[0]
DEPTH_RECT, DEPTH_ORDER, DEPTH_UNDER = {}, [], []
SAVE_FILE = "save.json"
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


def load_saved_house():
    try:
        import json
        with open(SAVE_FILE, encoding="utf-8") as f:
            key = json.load(f).get("house")
        key = {"officetel": "banjiha", "rooftop": "banjiha"}.get(key, key)   # 예전 저장값(오피스텔/옥탑방) → 반지하
        if any(h["key"] == key and not h["locked"] for h in HOUSES):
            return key
    except Exception:
        pass
    return "banjiha"


def save_house(key):
    try:
        import json
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump({"house": key}, f, ensure_ascii=False)
    except Exception:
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

    def current(self):
        return round(self.target / self.pitch)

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
                self.shift(-1)
            elif e.key == pygame.K_RIGHT:
                self.shift(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                return ("play", MINIGAMES[min(self.current(), len(MINIGAMES) - 1)])
        elif e.type == pygame.MOUSEWHEEL:
            self.shift(-e.y)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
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
            if r.collidepoint(mouse) and self.moved <= self.DRAG_PX:     # 게임 카드는 올리면 살짝 커짐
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
        self.img_shadow = pygame.image.load("img/character/shadow.png").convert_alpha()
        self.btn_img = pygame.image.load("img/ui/button/work.png").convert_alpha()             # 출근하기 버튼
        self.btn_hover = pygame.image.load("img/ui/button/work_hover.png").convert_alpha()
        self.btn_rect = pygame.Rect(WORK_BTN_POS, self.btn_img.get_size())
        self.menu = None                                                        # 미니게임 선택 창 (열려 있을 때만)
        self.show_person = SHOW_PERSON
        self.debug = False
        self.set_house(load_saved_house(), save=False)

    def set_house(self, key, save=True):
        """집 바꾸기: 방 크기/가구/배경을 새로 적용하고 캐릭터를 방 안 시작 위치로 옮김"""
        cfg = next(h for h in HOUSES if h["key"] == key)
        if cfg["locked"]:
            return
        apply_house(cfg)
        if key not in self._cache:
            town = pygame.image.load(cfg["town"]).convert()                    # 집마다 다른 배경화면
            room = pygame.image.load(cfg["room"]).convert_alpha()
            imgs = {n: pygame.image.load("img/" + IMG_DIR[n] + "/" + n + ".png").convert_alpha() for n in IMG_POS}
            for n in cfg.get("flip", ()):                                       # 좌우 반전해서 쓰는 가구
                if n in imgs:
                    imgs[n] = pygame.transform.flip(imgs[n], True, False)
            front = pygame.image.load(cfg["front"]).convert_alpha() if cfg.get("front") else None   # 방 위에 덮어 그리는 앞 레이어(마당 울타리 등)
            self._cache[key] = (town, room, imgs, front)
        self.img_town, self.img_bg, self.img, self.img_front = self._cache[key]
        p = self.person
        p.pos, p.path = list(cfg["start"]), []
        p.idle(1.0)
        if save:
            save_house(key)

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
        if self.show_person:
            self.person.update(dt)
            p = self.person                                   # 방 밖으로 못 나가게 한 번 더 고정
            p.pos[0] = min(max(p.pos[0], 0.3), NX - 0.3)
            p.pos[1] = min(max(p.pos[1], 0.3), NY - 0.3)

    def draw_img(self, screen, name):
        screen.blit(self.img[name], IMG_POS[name])

    def draw_person(self, screen):
        p = self.person
        fx, fy = p.feet()
        screen.blit(self.img_shadow, (fx - self.img_shadow.get_width() // 2, fy - self.img_shadow.get_height() // 2))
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
        px, py = self.person.pos
        names = DEPTH_ORDER + [None]                                    # None = 캐릭터
        rects = [DEPTH_RECT[n] for n in DEPTH_ORDER] + [(px - 0.15, py - 0.15, px + 0.15, py + 0.15)]
        for i in rect_order(rects):
            if names[i] is None:
                self.draw_person(screen)
            else:
                self.draw_img(screen, names[i])

    def draw(self, screen):
        screen.blit(self.img_town, (0, 0))                       # 주택가 배경
        screen.blit(self.img_bg, (0, 0))
        if HOUSE["depth"] == "rect":
            self.draw_rect_mode(screen)
        else:
            ents = [(IMG_KEY[name], lambda name=name: self.draw_img(screen, name)) for name in IMG_KEY]
            if self.show_person:                      # 캐릭터는 위치(x+y)로 가구와 같은 깊이 순서에 끼워 넣음
                p = self.person
                ents.append((p.pos[0] + p.pos[1] + 0.01, lambda: self.draw_person(screen)))
            for _, fn in sorted(ents, key=lambda e: e[0]):
                fn()
        if self.img_front is not None:
            screen.blit(self.img_front, (0, 0))                  # 마당 울타리 등: 방·가구·캐릭터보다 위
        if self.debug:
            self.draw_debug(screen)
        hover = self.btn_rect.collidepoint(pygame.mouse.get_pos())
        screen.blit(self.btn_hover if hover else self.btn_img, self.btn_rect)      # 출근하기 버튼
        self.draw_house_buttons(screen)                                            # 집 선택 버튼
        if self.menu:
            self.menu.draw(screen)                                                 # 미니게임 선택 창 (맨 위)


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))     # 어디서 실행해도 img 폴더를 찾도록
    pygame.init()
    pygame.display.set_caption("Isometric Room")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    room = Room()
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if room.menu:                                         # 미니게임 선택 창이 열려 있으면 입력은 그쪽으로
                act = room.menu.handle(e)
                if act == "quit":
                    running = False
                elif act == "close":
                    room.menu = None
                elif act:                                         # ("play", 게임)
                    screen, quit_all = play_minigame(screen, act[1])
                    room.menu.down = None
                    if quit_all:
                        running = False
                    break                                         # 게임 중에 쌓인 이벤트는 버림
                continue
            if e.type == pygame.QUIT:
                running = False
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
                if room.btn_rect.collidepoint(e.pos):
                    room.menu = MiniGameMenu()
                elif room.sel_rect.collidepoint(e.pos):
                    room.house_open = not room.house_open                   # 집 선택 목록 열기/닫기
                elif room.house_button_at(e.pos):
                    room.set_house(room.house_button_at(e.pos))
                    room.house_open = False
                else:
                    room.house_open = False
        room.update(dt)
        if room.menu:
            room.menu.update(dt)
        room.draw(screen)
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()