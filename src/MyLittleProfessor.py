"""
- 실행:   pip install pygame   →   python room_only_img.py
- 이미지: 이 파일과 같은 폴더의 img 폴더(하위 폴더별로 분류) 안 PNG 를 pygame.image.load("img/폴더/파일명.png") 로 불러옵니다.
- 조작:   P 키 = 캐릭터 켜기/끄기,  F1 = 이동 가능 범위 표시,  ESC = 종료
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
PART_H = 36                # 욕실 칸막이 높이(px, 낮게 잘라 내부가 보이게)
MIRROR_Z0, MIRROR_H = 48, 47   # 욕실 거울: 아래쪽 높이 / 키 (세면대 수전 위에 오도록 낮춤)
GLASS_KEY = 1.05           # 샤워부스 유리 그리기 순서: 샤워 바닥판(1.0) 바로 위. 세면대·변기(2.2)와 사람(x+y)이 유리 위에 그려짐

IVORY_L = (243, 238, 220)  # 왼쪽 벽
IVORY_R = (252, 249, 235)  # 오른쪽 벽
WOOD = (232, 196, 150)     # 나무 마루
WOOD_D = (160, 112, 74)
WOOD_L = (200, 150, 100)
CAB = (236, 236, 240)
CAB_TOP = (205, 210, 218)



def iso(x, y, z=0.0):
    """월드 좌표(타일 단위 x,y / 픽셀 단위 z) → 화면 좌표"""
    return (OX + (x - y) * TW / 2, OY + (x + y) * TH / 2 - z)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)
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

CHARA_SIZE = (18, 34)          # chara_*.png 한 장의 크기
FACINGS = ("down", "left", "right", "up")   # chara_방향_단계.png (단계 0/1/2)


class Room:
    def __init__(self):
        self.img_bg = pygame.image.load("img/background/bg.png").convert_alpha()           # 배경 이미지 로딩
        self.img = {}                                                           # 가구/유리/칸막이 이미지 로딩
        for name in IMG_POS:
            self.img[name] = pygame.image.load("img/" + IMG_DIR[name] + "/" + name + ".png").convert_alpha()
        self.img_chara = {}                                                     # 캐릭터 이미지 로딩 (방향, 걷기 단계)
        for facing in FACINGS:
            for step in range(3):
                spr = pygame.image.load("img/character/chara_" + facing + "_" + str(step) + ".png").convert_alpha()
                self.img_chara[(facing, step)] = pygame.transform.scale(
                    spr, (round(CHARA_SIZE[0] * SPR_SCALE), round(CHARA_SIZE[1] * SPR_SCALE)))
        self.img_shadow = pygame.image.load("img/character/shadow.png").convert_alpha()
        self.person = Person()
        self.show_person = SHOW_PERSON
        self.debug = False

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

    def draw(self, screen):
        screen.blit(self.img_bg, (0, 0))
        ents = [(IMG_KEY[name], lambda name=name: self.draw_img(screen, name)) for name in IMG_KEY]
        if self.show_person:                          # 캐릭터는 위치(x+y)로 가구와 같은 깊이 순서에 끼워 넣음
            p = self.person
            ents.append((p.pos[0] + p.pos[1] + 0.01, lambda: self.draw_person(screen)))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn()
        if self.debug:
            self.draw_debug(screen)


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
            if e.type == pygame.QUIT:
                running = False
            elif e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    running = False
                elif e.key == pygame.K_F1:
                    room.debug = not room.debug
                elif e.key == pygame.K_p:
                    room.show_person = not room.show_person
        room.update(dt)
        room.draw(screen)
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()