"""
MyLittleProfessor 데모 (중간발표용) - 기존 게임에서 일부 기능만 넣은 제한 버전
- 실행:   pip install pygame   →   python MyLittleProfessor_demo.py
- 이미지: 이 파일과 같은 폴더의 img 폴더(하위 폴더별로 분류) 안 PNG(파일명 끝에 _demo 가 붙어 있음)를 pygame.image.load("img/폴더/파일명_demo.png") 로 불러옵니다.
- 포함:   기본 방(남색 배경) + 기본 가구 / 캐릭터 자유 이동 + 바닥 터치(클릭) 이동 / 가구 터치 상호작용 / 미니게임 선택 창(전부 '준비 중')
- 조작:   바닥 터치 = 이동,  가구 터치 = 메뉴(샤워·볼일·손씻기·열기·앉기·자기),  '출근하기' 버튼(또는 G 키) = 미니게임 선택 창 (◀ ▶ / 방향키 / 드래그),  ESC = 닫기·종료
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




def iso(x, y, z=0.0):
    """월드 좌표(타일 단위 x,y / 픽셀 단위 z) → 화면 좌표"""
    return (OX + (x - y) * TW / 2, OY + (x + y) * TH / 2 - z)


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
    "chair":    (2.38, 3.70, 2.78, 4.10),     # 식탁 옆 의자
}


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
    """a-b 직선이 벽(칸막이: 이름이 wall 로 시작)을 가로지르면 True"""
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05))
    for i in range(n + 1):
        x = a[0] + (b[0] - a[0]) * i / n
        y = a[1] + (b[1] - a[1]) * i / n
        for name, (x0, y0, x1, y1) in OBST.items():
            if name.startswith("wall") and x0 <= x <= x1 and y0 <= y <= y1:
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
    """월드 이동 방향(dx,dy) → 화면에서 보이는 방향.  아이소메트릭 축(↘ +x, ↙ +y)을 화면 방향으로 환산:
    ↘ 오른쪽, ↙ 왼쪽(= 아래쪽 모습), ↖ 왼쪽, ↗ 오른쪽, 화면 세로 이동(dx==dy)은 아래/위"""
    e = 1e-6
    if abs(dx) < e and abs(dy) < e:
        return prev
    if abs(dx) > abs(dy) + e:
        return "right" if dx > 0 else "left"
    if abs(dy) > abs(dx) + e:
        return "down" if dy > 0 else "up"
    if abs(dx - dy) < e:
        return "down" if dx > 0 else "up"
    return "right" if dx > 0 else "left"


class Person:
    SPEED = 1.1                                     # 타일/초 (자유 이동)
    FAST_SPEED = 1.8                                # 터치해서 이동하거나 동작하러 갈 때 속도
    AUTO_WANDER = True                              # 혼자 자유롭게 돌아다님 (False 로 바꾸면 가만히 서 있음)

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

    def update(self, dt, allow_pause=True, fast=False):
        self.t += dt
        if self.state == "idle":
            if self.AUTO_WANDER:
                self.timer -= dt
                if self.timer <= 0:
                    self.decide()
            return
        tx, ty = self.path[0]
        dx, dy = tx - self.pos[0], ty - self.pos[1]
        dist = math.hypot(dx, dy)
        step = (self.FAST_SPEED if fast else self.SPEED) * dt
        if dist <= step:
            self.pos = [tx, ty]
            self.path.pop(0)
            if not self.path:
                self.idle(1.0)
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
    'wall_0': (641, 310),
    'wall_1': (617, 322),
    'wall_2': (593, 334),
    'wall_3': (569, 346),
    'wall_4': (545, 358),
    'wall_5': (430, 310),
    'wall_6': (454, 322),
    'wall_7': (526, 358),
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
    'wall_0': 'background/partition',
    'wall_1': 'background/partition',
    'wall_2': 'background/partition',
    'wall_3': 'background/partition',
    'wall_4': 'background/partition',
    'wall_5': 'background/partition',
    'wall_6': 'background/partition',
    'wall_7': 'background/partition',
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
    'wall_0': 2.7,
    'wall_1': 3.2,
    'wall_2': 3.7,
    'wall_3': 4.2,
    'wall_4': 4.7,
    'wall_5': 2.7,
    'wall_6': 3.2,
    'wall_7': 4.7,
    'glass': 1.05,
}

# ----------------------------------------------------------------------------
# 미니게임 (출근하기 버튼 → 미니게임 선택 창)
#   데모: 미니게임 5칸 모두 '추가 예정(준비 중)' 카드 이미지(card_empty.png)로 표시하고, 눌러도 실행되지 않음.
# ----------------------------------------------------------------------------
MINIGAMES = [{"card": "card_empty"} for _ in range(5)]
WORK_BTN_POS = (W - 190, 20)                             # 출근하기 버튼 왼쪽 위 좌표


class MiniGameMenu:
    """미니게임 선택 창: 카드가 옆으로 슬라이드됨 (◀ ▶ 버튼 / 방향키 / 마우스 드래그 / 휠)"""
    CW, CH, GAP = 304, 380, 28                 # 카드(썸네일) 크기와 간격
    X0, Y = 90, 185                            # 첫 카드 왼쪽 위 좌표(스크롤 0 일 때)
    DRAG_PX = 8                                # 이만큼 넘게 움직이면 클릭이 아니라 드래그

    def __init__(self):
        L = lambda n: pygame.image.load("img/ui/mini_game_menu/" + n + "_demo.png").convert_alpha()
        self.bg = L("menu_bg")
        self.arrow_l, self.arrow_r = L("arrow_left"), L("arrow_right")
        self.close_img = L("close")
        self.dot_on, self.dot_off = L("dot_on"), L("dot_off")
        self.cards = [L(g["card"]) for g in MINIGAMES]            # 썸네일 PNG (준비 중 카드)
        self.CW, self.CH = self.cards[0].get_size()                # 카드 크기는 이미지 크기에 맞춤
        self.pitch = self.CW + self.GAP
        n = len(MINIGAMES)
        end = max(0.0, self.X0 * 2 + n * self.CW + (n - 1) * self.GAP - W)      # 맨 끝 카드까지 보이는 스크롤 양
        self.max_scroll = (end // self.pitch + 1) * self.pitch      # 데모: 옆으로 넘기기 한 칸 더 (카드 한 칸 단위)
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

    # -- 입력: 반환값 None / "close" / "quit"  (데모: 카드를 눌러도 게임은 실행되지 않음) --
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


# ----------------------------------------------------------------------------
# 가구 동작 모션: img/character/<모션이름>_<프레임번호>_demo.png
#   MOTIONS : 모션 이름 -> (프레임 수, 프레임 하나 시간(초), 기준점 x, 기준점 y)   기준점 = 그림 안에서 발(또는 엉덩이)이 놓일 점
#   MOTION_RES : 도트를 몇 배로 키워 그린 이미지인지 (기본 1).  잠자기는 도트 한 칸을 8칸으로 키운 그림을 비스듬히 돌려서 만듦
# ----------------------------------------------------------------------------
MOTION_DIR = "img/character/"
MOTION_RES = {"sleep": 8}
MOTIONS = {
    "shower":    (4, 0.30, 9, 35),
    "sit_left":  (2, 0.90, 9, 28),
    "sleep":     (4, 0.70, 20, 20),
    "toilet":    (2, 0.90, 9, 28),
    "wash":      (4, 0.25, 8, 33),
    "fridge":    (3, 0.45, 13, 33),
}


def _spec(spot, motion, z=0, key=None, koff=0.05, mirror=False, shadow=True, back=None):
    """동작 자리.  spot 모션 하는 자리(x,y) · z 띄울 높이(px) · key/koff 그리기 순서(가구 key + koff)
    mirror 좌우 반전 · back=(의자 이름, 등받이 쪽, 높이 비율) 등받이만 캐릭터 위에 다시 그림"""
    return dict(spot=spot, motion=motion, z=z, key=key, koff=koff, mirror=mirror, shadow=shadow, back=back)


ACT_SPECS = {                       # 동작 이름(sit/sleep/shower/toilet/wash/open) -> 자리
    "shower": _spec((0.65, 0.65), "shower", key="glass", koff=-0.01, shadow=False),
    "toilet": _spec((1.80, 0.42), "toilet", z=12, shadow=False),
    "wash": _spec((0.95, 1.85), "wash"),
    "open": _spec((1.10, 5.45), "fridge", key="fridge"),
    "sit": _spec((2.45, 3.90), "sit_left", z=18, key="chair", shadow=False, back=("chair", "right", 0.62)),
    "sleep": _spec((3.70, 0.95), "sleep", z=12, key="bed", mirror=True, shadow=False),
}


# ----------------------------------------------------------------------------
# 가구 상호작용과 바닥 터치 이동
# ----------------------------------------------------------------------------
class InteractionController:
    """가구 상호작용 메뉴와 바닥 클릭 이동을 한곳에서 처리한다."""
    SEAT_POS = (3.12, 3.90)
    SHOWER_POS = (0.85, 0.85)
    DESTINATIONS = {                                          # 동작 -> 가구 앞에 서는 자리 (데모 방 기준)
        "open": (1.15, 5.45), "sit": (3.03, 3.90), "sleep": (3.23, 1.14),
        "toilet": (1.96, 1.00), "wash": (0.95, 1.85),
    }
    MENU_W, MENU_H = 150, 38
    FURNITURE_ACTIONS = {
        "chair": ((("앉기", "sit"),), SEAT_POS, "left"),
        "bed": ((("자기", "sleep"),), (3.0, 1.5), "right"),
        "shower_base": ((("샤워", "shower"),), SHOWER_POS, "left"),
        "glass": ((("샤워", "shower"),), SHOWER_POS, "left"),
        "toilet": ((("볼일 보기", "toilet"),), (1.5, 1.0), "right"),
        "sink": ((("손 씻기", "wash"),), (0.95, 1.85), "up"),
        "fridge": ((("열기", "open"),), (1.15, 5.45), "left"),
    }
    INTERACTIVE_OBJECTS = ("fridge", "sink", "toilet", "bed", "shower_base", "glass", "chair")

    def __init__(self, room):
        self.room = room
        self.shower_entry = (1.0, 1.5)
        self.menu_rect = None
        self.option_rects = []
        self.menu_options = ()
        self.menu_destination = None
        self.menu_facing = None
        self.pending_action = None
        self.pending_facing = None
        self.walking_to_click = False
        self.leaving_shower = False
        self.boost = None                      # (기준점, 반지름, 가구 이름들): 샤워·볼일 직후 캐릭터를 그 가구보다 위에 그림
        self.action = None
        self.action_time = 0.0
        self.marker_pos = None
        self.marker_target = None
        self.marker_time = 0.0
        self.menu_font = pygame.font.SysFont("malgungothic,applegothic,notosanscjkkr,nanumgothic", 18)
        self.image_masks = {
            name: pygame.mask.from_surface(image)
            for name, image in room.img.items()
        }
        self.button_images = {}
        for action in ("sit", "sleep", "shower", "toilet", "wash", "open"):
            path = os.path.join("img", "ui", "button", f"btn_{action}_demo.png")
            try:
                image = pygame.image.load(path).convert_alpha()
            except (OSError, pygame.error):
                continue
            width, height = image.get_size()
            scale = min(self.MENU_W / width, self.MENU_H / height)
            size = (max(1, round(width * scale)), max(1, round(height * scale)))
            self.button_images[action] = pygame.transform.smoothscale(image, size)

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

    def _nearest_path(self, destination, start=None):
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
            if walkable(*point) and not wall_between(point, destination):      # 벽 반대편 칸은 제외 (벽 뚫고 이동 방지)
                path = plan(start or self.room.person.pos, point)
                if path:
                    return path
        return None

    def _move_to(self, destination, action=None, facing=None):
        if action == "shower":
            path = self._nearest_path(self.shower_entry)
            if path:
                # The enclosure is normally blocked; enter it only for the shower action.
                path.append(destination)
        elif self.action == "shower":
            # 샤워 중에 다른 곳을 클릭: 샤워를 멈추고 부스 입구까지 나온 뒤 목적지로 이동
            path = self._nearest_path(destination, tuple(self.shower_entry))
            if path:
                path = [tuple(self.shower_entry)] + path
        else:
            path = self._nearest_path(destination)
        if not path:
            return False
        left_shower = self.action == "shower"
        person = self.room.person
        person.path = path
        person.state = "walk"
        self.pending_action = action
        self.pending_facing = facing
        self.walking_to_click = action is None
        self.leaving_shower = False
        self.boost = (tuple(self.shower_entry), 2.2, ("shower_base", "glass")) if left_shower else None
        self.action = None
        self.action_time = 0.0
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
                    self._move_to(self.menu_destination, action, self.menu_facing)
                    return True
            if self.menu_rect.collidepoint(pos):
                self.menu_rect = None
                return True
            self.menu_rect = None

        for name in self.INTERACTIVE_OBJECTS:
            if name in self.room.img and self._hit_image(name, pos):
                options, destination, facing = self.FURNITURE_ACTIONS[name]
                action = options[0][1]
                destination = self.DESTINATIONS.get(action, destination)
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
            person.update(dt, allow_pause=False, fast=True)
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
                person.update(dt, allow_pause=False, fast=True)
            if not person.path:
                self.action = self.pending_action
                self.pending_action = None
                if self.pending_facing is not None:
                    person.facing = self.pending_facing
                self.pending_facing = None
                self.action_time = 0.0
                person.state, person.timer = "idle", 1e9
            return True

        self.action_time += dt
        person.state, person.timer = "idle", 1e9
        if self.action in ("sleep", "shower", "wash", "open", "toilet"):
            duration = {"sleep": 8.0, "shower": 5.0, "wash": 4.0, "open": 3.0, "toilet": 5.0}[self.action]
            if self.action_time < duration:
                return True
            if self.action == "toilet":
                self.boost = (tuple(person.pos), 1.8, ("toilet",))
            if self.action == "shower":
                self.boost = (tuple(self.shower_entry), 2.2, ("shower_base", "glass"))
                self.action = None
                person.path = [self.shower_entry]
                person.state = "walk"
                self.leaving_shower = True
                return True
            self.action = None
            person.idle(1.0)
        return True

    def spec(self):
        """지금 하는 가구 동작의 자리 정보 (ACT_SPECS). 동작 중이 아니면 None"""
        if not self.action:
            return None
        return ACT_SPECS.get(self.action)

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
                pygame.draw.rect(screen, (70, 65, 58) if hover else (45, 43, 40), rect, border_radius=5)
                pygame.draw.rect(screen, (230, 220, 200), rect, 1, border_radius=5)
                text = self.menu_font.render(label, True, (255, 255, 245))
                screen.blit(text, text.get_rect(center=rect.center))




CHARA_SIZE = (18, 34)          # chara_*.png 한 장의 크기
FACINGS = ("down", "left", "right", "up")   # chara_방향_단계.png (단계 0/1/2)


class Room:
    def __init__(self):
        self.img_bg = pygame.image.load("img/background/bg_demo.png").convert_alpha()           # 배경 이미지 로딩 (남색 배경 + 기본 방)
        self.img = {}                                                           # 가구/유리/칸막이 이미지 로딩
        for name in IMG_POS:
            self.img[name] = pygame.image.load("img/" + IMG_DIR[name] + "/" + name + "_demo.png").convert_alpha()
        self.img_chara = {}                                                     # 캐릭터 이미지 로딩 (방향, 걷기 단계)
        for facing in FACINGS:
            for step in range(3):
                spr = pygame.image.load("img/character/chara_" + facing + "_" + str(step) + "_demo.png").convert_alpha()
                self.img_chara[(facing, step)] = pygame.transform.scale(
                    spr, (round(CHARA_SIZE[0] * SPR_SCALE), round(CHARA_SIZE[1] * SPR_SCALE)))
        self.img_motion = {}                                                    # 가구 동작 모션 이미지 (이름, 프레임, 좌우반전 여부)
        for name, (n, sec, ax, ay) in MOTIONS.items():
            for i in range(n):
                spr = pygame.image.load(MOTION_DIR + name + "_" + str(i) + "_demo.png").convert_alpha()
                k = SPR_SCALE / MOTION_RES.get(name, 1)
                spr = pygame.transform.scale(spr, (round(spr.get_width() * k), round(spr.get_height() * k)))
                self.img_motion[(name, i, False)] = spr
                self.img_motion[(name, i, True)] = pygame.transform.flip(spr, True, False)
        self.img_shadow = pygame.image.load("img/character/shadow_demo.png").convert_alpha()
        self.btn_img = pygame.image.load("img/ui/button/work_demo.png").convert_alpha()             # 출근하기 버튼
        self.btn_hover = pygame.image.load("img/ui/button/work_hover_demo.png").convert_alpha()
        self.btn_rect = pygame.Rect(WORK_BTN_POS, self.btn_img.get_size())
        self.menu = None                                                        # 미니게임 선택 창 (열려 있을 때만)
        self.person = Person()
        self.interactions = InteractionController(self)

    def update(self, dt):
        if not self.interactions.update(dt):                  # 동작·터치 이동 중이 아니면 혼자 돌아다님
            self.person.update(dt)
        p = self.person                                   # 방 밖으로 못 나가게 한 번 더 고정
        p.pos[0] = min(max(p.pos[0], 0.3), NX - 0.3)
        p.pos[1] = min(max(p.pos[1], 0.3), NY - 0.3)

    def draw_img(self, screen, name):
        screen.blit(self.img[name], IMG_POS[name])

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
        if ic.boost:
            (bx, by), radius, boost_names = ic.boost
            if math.hypot(px - bx, py - by) <= radius:
                names.extend(boost_names)
            else:
                ic.boost = None
        return tuple(n for n in names if n in self.img)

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

    def _cover(self, screen, name):
        """가구 그림 중 캐릭터와 겹치는 부분만 캐릭터 위에 다시 그림"""
        fx, fy = self.person.feet()
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        rect = self.img[name].get_rect(topleft=IMG_POS[name])
        part = area.clip(rect)
        if part.width > 0 and part.height > 0:
            screen.blit(self.img[name], part.topleft, (part.x - rect.x, part.y - rect.y, part.width, part.height))


    def _cover(self, screen, name):
        """가구 그림 중 캐릭터와 겹치는 부분만 캐릭터 위에 다시 그림"""
        fx, fy = self.person.feet()
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        rect = self.img[name].get_rect(topleft=IMG_POS[name])
        part = area.clip(rect)
        if part.width > 0 and part.height > 0:
            screen.blit(self.img[name], part.topleft, (part.x - rect.x, part.y - rect.y, part.width, part.height))

    def _partition_cover(self, screen):
        """반지하식 그리기: 화장실 칸막이 안쪽에 있는 캐릭터는 칸막이(wall_bj_*)에 가려지게 칸막이를 겹쳐 그림"""
        spec = self.interactions.spec()
        px, py = spec["spot"] if spec else self.person.pos
        if not (px < 2.45 and py < 2.45):
            return
        fx, fy = iso(px, py, 0)
        sw, sh = self.img_chara[(self.person.facing, 0)].get_size()
        area = pygame.Rect(int(fx - sw // 2), int(fy - sh), sw, sh + 4)
        for name in IMG_KEY:
            if not name.startswith("wall_") or name not in self.img:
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

    def draw(self, screen):
        screen.blit(self.img_bg, (0, 0))
        ents = [(IMG_KEY[name], lambda name=name: self.draw_img(screen, name)) for name in IMG_KEY]
        p = self.person                                           # 캐릭터는 위치(x+y)로 가구와 같은 깊이 순서에 끼워 넣음
        depth = p.pos[0] + p.pos[1] + 0.01
        spec = self.interactions.spec()
        if spec and spec["key"]:
            depth = IMG_KEY[spec["key"]] + spec["koff"]           # 의자·침대·샤워 중에는 그 가구 바로 앞/뒤
        for name in self.person_over():                           # 냉장고 근처, 샤워·볼일 직후: 그 가구보다 위
            if name in IMG_KEY:
                depth = max(depth, IMG_KEY[name] + 0.01)
        ents.append((depth, lambda: self.draw_person(screen)))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn()
        self._bed_cover(screen)
        self._partition_cover(screen)
        self.interactions.draw(screen)
        hover = self.btn_rect.collidepoint(pygame.mouse.get_pos())
        screen.blit(self.btn_hover if hover else self.btn_img, self.btn_rect)      # 출근하기 버튼
        if self.menu:
            self.menu.draw(screen)                                                 # 미니게임 선택 창 (맨 위)


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))     # 어디서 실행해도 img 폴더를 찾도록
    pygame.init()
    pygame.display.set_caption("MyLittleProfessor Demo")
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
                continue
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_g:
                    room.menu = MiniGameMenu()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                if room.btn_rect.collidepoint(e.pos):
                    room.menu = MiniGameMenu()
                else:
                    room.interactions.handle_click(e.pos)             # 가구 터치 = 메뉴, 바닥 터치 = 이동
        room.update(dt)
        if room.menu:
            room.menu.update(dt)
        room.draw(screen)
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
