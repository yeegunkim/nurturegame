"""
- 실행:   pip install pygame
- 조작:   P 키 = 캐릭터 켜기/끄기,  ESC = 종료
- 구성:   아이보리 벽 / 밝은 나무 마루 / 주방 / 침대 / 식탁+의자 / 욕실(변기·샤워부스·세면대)
          + 방 안을 돌아다니다 가끔 멈추는 도트 캐릭터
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
    "chair":    (2.38, 3.70, 2.78, 4.10),     # 식탁 옆 의자
}
BX, BY = 3.45, 0.15              # 침대 기준점


def draw_bed(surf):
    draw_box(surf, BX, BY - 0.1, 0, 1.4, 0.1, 34, WOOD_D)                       # 헤드보드
    draw_box(surf, BX, BY, 0, 1.4, 2.4, 10, WOOD_D)                             # 프레임
    draw_box(surf, BX + 0.05, BY + 0.05, 10, 1.3, 2.3, 8, (250, 248, 245))      # 매트리스
    draw_box(surf, BX + 0.25, BY + 0.15, 18, 0.9, 0.5, 6, (255, 255, 255))      # 베개
    draw_box(surf, BX + 0.1, BY + 1.3, 18, 1.2, 1.0, 6, (120, 170, 225), top=(150, 195, 240))   # 이불


def draw_kitchen(surf):
    draw_box(surf, 0.08, 3.0, 0, 0.7, 2.0, 32, CAB, top=CAB_TOP)                       # 싱크대(하부장)
    draw_box(surf, 0.18, 3.25, 32, 0.5, 0.55, 0.5, (90, 100, 112), outline=False)       # 개수대
    draw_box(surf, 0.12, 3.5, 32, 0.07, 0.07, 12, (180, 185, 192))                      # 수전
    draw_box(surf, 0.08, 3.0, 100, 0.45, 2.0, 34, CAB, top=CAB_TOP)                    # 상부장 (하부장과 같은 색)


def draw_fridge(surf):
    draw_box(surf, 0.08, 5.1, 0, 0.72, 0.7, 92, (232, 238, 244))
    draw_box(surf, 0.8, 5.2, 50, 0.04, 0.05, 20, (150, 155, 162))


def draw_dining(surf):
    x0, y0, x1, y1 = OBST["dining"]
    for lx, ly in ((x0 + 0.05, y0 + 0.05), (x1 - 0.15, y0 + 0.05), (x0 + 0.05, y1 - 0.15), (x1 - 0.15, y1 - 0.15)):
        draw_box(surf, lx, ly, 0, 0.1, 0.1, 26, WOOD_D)
    draw_box(surf, x0, y0, 26, x1 - x0, y1 - y0, 4, WOOD_L)
    remain = 1.0
    draw_box(surf, x0 + 0.2, y0 + 0.12, 30, 0.42, 0.42, 2, (255, 255, 255))             # 접시
    if remain > 0.05:
        draw_box(surf, x0 + 0.3, y0 + 0.22, 32, 0.22, 0.22, 3 + 7 * remain, (255, 250, 235), top=(255, 255, 255))


def draw_chair(surf):
    """식탁 오른쪽에서 식탁을 바라보는 의자 (등받이가 식탁 반대쪽 = 방 안쪽)"""
    x0, y0, x1, y1 = OBST["chair"]
    for lx, ly in ((x0, y0), (x1 - 0.05, y0), (x0, y1 - 0.05), (x1 - 0.05, y1 - 0.05)):
        draw_box(surf, lx, ly, 0, 0.05, 0.05, 18, WOOD_D)                                # 다리
    draw_box(surf, x0, y0, 18, x1 - x0, y1 - y0, 4, WOOD_L, top=(214, 170, 120))         # 앉는 판
    draw_box(surf, x1 - 0.05, y0, 22, 0.05, y1 - y0, 26, WOOD_D)                         # 등받이


def draw_toilet(surf):
    draw_box(surf, 1.55, 0.08, 0, 0.5, 0.22, 30, (250, 250, 252))                       # 물탱크
    draw_box(surf, 1.55, 0.30, 0, 0.5, 0.45, 13, (250, 250, 252))                       # 변기
    draw_box(surf, 1.58, 0.33, 13, 0.44, 0.39, 2, (225, 235, 245))                      # 변좌


def draw_sink(surf):
    draw_box(surf, 0.08, 1.55, 0, 0.52, 0.6, 28, (240, 240, 245))
    draw_box(surf, 0.16, 1.65, 28, 0.36, 0.4, 0.5, (150, 190, 215), outline=False)
    draw_box(surf, 0.10, 1.8, 28, 0.06, 0.06, 10, (180, 185, 192))


def draw_shower_base(surf):
    draw_box(surf, 0.05, 0.05, 0, 1.2, 1.2, 2, (190, 215, 230))
    draw_box(surf, 0.1, 0.1, 2, 0.06, 0.06, 112, (190, 195, 200))
    draw_box(surf, 0.1, 0.1, 108, 0.3, 0.3, 5, (205, 210, 216))


def draw_wall_seg(surf, x, y, w, d):
    draw_box(surf, x, y, 0, w, d, PART_H, (246, 242, 226), top=(74, 76, 88), outline=False)


def make_glass():
    """샤워부스 유리 (반투명)"""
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
# 배경 (벽·바닥·창문 등)
# ----------------------------------------------------------------------------
def build_background():
    rnd = random.Random(7)
    bg = pygame.Surface((W, H))
    bg.fill((70, 78, 96))

    # 바닥 두께
    poly(bg, [iso(NX, 0, 0), iso(NX, NY, 0), iso(NX, NY, -FLOOR_T), iso(NX, 0, -FLOOR_T)], (190, 150, 105), (150, 112, 75))
    poly(bg, [iso(0, NY, 0), iso(NX, NY, 0), iso(NX, NY, -FLOOR_T), iso(0, NY, -FLOOR_T)], (208, 168, 122), (150, 112, 75))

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

    # 욕실 거울 (왼쪽 벽, 세면대 바로 위) - MIRROR_Z0: 거울 아래쪽 높이(px), MIRROR_H: 거울 키(px)
    mz0, mz1 = MIRROR_Z0, MIRROR_Z0 + MIRROR_H
    poly(bg, [iso(0, 1.6, mz0), iso(0, 2.1, mz0), iso(0, 2.1, mz1), iso(0, 1.6, mz1)], (255, 255, 255), (170, 170, 180))
    poly(bg, [iso(0, 1.64, mz0 + 4), iso(0, 2.06, mz0 + 4), iso(0, 2.06, mz1 - 4), iso(0, 1.64, mz1 - 4)], (200, 228, 240))

    return bg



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


# ----------------------------------------------------------------------------
# 도트 캐릭터 스프라이트
#   16 x 32 도트 + 1px 외곽선 = 18 x 34 px.   방향: down/up/left/right,  걷기: step 0/1/2
#   아래 글자 팔레트의 '문자 격자'로 만들어서 색·모양을 쉽게 고칠 수 있어요.
# ----------------------------------------------------------------------------
SW, SH = 16, 32               # 스프라이트 그리는 영역 (방 창 크기 W,H 와 구분)
CW, CH = SW + 2, SH + 2       # 외곽선 포함 최종 크기 (18 x 34)

# ----------------------------------------------------------------------------
# 팔레트 (참고 일러스트에서 뽑은 색)
# ----------------------------------------------------------------------------
PAL = {
    "K": (28, 24, 32),        # 머리카락
    "k": (66, 62, 76),        # 머리카락 하이라이트
    "S": (255, 221, 192),     # 피부
    "s": (240, 178, 148),     # 피부 그늘
    "B": (84, 70, 68),        # 눈썹
    "E": (54, 36, 32),        # 눈
    "G": (22, 22, 28),        # 안경테 (위쪽, 진하게)
    "g": (96, 96, 112),       # 안경테 (옆·아래, 얇게)
    "P": (226, 142, 146),     # 입술
    "m": (196, 112, 112),     # 입 선
    "J": (60, 62, 80),        # 재킷
    "j": (98, 102, 128),      # 재킷 하이라이트/라펠
    "W": (194, 204, 230),     # 셔츠
    "w": (150, 162, 196),     # 셔츠 그늘
    "T": (64, 66, 84),        # 바지
    "O": (30, 30, 36),        # 신발
    "o": (26, 22, 28),        # 외곽선
}


class _Grid:
    def __init__(self):
        self.c = [["."] * SW for _ in range(SH)]

    def p(self, x, y, k):
        if 0 <= x < SW and 0 <= y < SH:
            self.c[y][x] = k

    def r(self, x, y, w, h, k):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.p(xx, yy, k)

    def hline(self, x0, x1, y, k):
        for xx in range(x0, x1 + 1):
            self.p(xx, y, k)


# ----------------------------------------------------------------------------
# 앞모습 / 뒷모습
# ----------------------------------------------------------------------------
def _legs_front(g, step):
    """다리 2개 (step 1: 왼발 들기, step 2: 오른발 들기)"""
    for i, x in enumerate((3, 8)):
        lift = 2 if step == i + 1 else 0
        g.r(x, 26, 5, 4 - lift, "T")                 # 바지
        g.r(x, 30 - lift, 5, 2, "O")                 # 신발
        g.p(x + (0 if i == 0 else 4), 30 - lift, "O")


def _arms_front(g, step, back=False):
    """팔 (재킷 소매 + 손). 걸을 때 위아래로 번갈아 흔들림"""
    sw = (0, 1, -1)[step]
    for x, d in ((0, sw), (14, -sw)):
        g.r(x, 17 + d, 2, 7, "J")
        g.r(x, 24 + d, 2, 2, "S" if not back else "s")
        g.p(x, 17 + d, "j")


def _body_front(g):
    g.r(2, 16, 12, 10, "J")                           # 재킷
    g.hline(3, 12, 16, "J")
    g.p(2, 16, "."); g.p(13, 16, ".")
    # 셔츠 V 와 라펠
    g.r(6, 16, 4, 2, "W"); g.r(7, 18, 2, 2, "W"); g.p(7, 20, "w"); g.p(8, 20, "w")
    for (x, y) in ((5, 16), (5, 17), (6, 18), (6, 19), (7, 20)):
        g.p(x, y, "j")
    for (x, y) in ((10, 16), (10, 17), (9, 18), (9, 19), (8, 20)):
        g.p(x, y, "j")
    g.p(7, 22, "j"); g.p(8, 22, "j")                  # 단추
    g.r(2, 25, 12, 1, "j")                            # 아랫단
    # 목 + 셔츠 깃
    g.r(6, 14, 4, 2, "s")
    g.p(5, 15, "W"); g.p(6, 15, "W"); g.p(9, 15, "W"); g.p(10, 15, "W")
    g.p(7, 15, "s"); g.p(8, 15, "s")


def _head_front(g):
    # 머리카락 (왼쪽에서 오른쪽으로 쓸어 넘긴 앞머리)
    g.hline(4, 11, 2, "K")
    g.hline(3, 12, 3, "K")
    g.hline(2, 13, 4, "K")
    g.hline(2, 8, 5, "K"); g.hline(9, 11, 5, "S"); g.hline(12, 13, 5, "K")
    for x in (6, 7, 9):
        g.p(x, 3, "k")
    g.p(5, 4, "k"); g.p(10, 4, "k"); g.p(4, 5, "k")
    # 얼굴
    g.r(3, 6, 10, 7, "S")
    g.hline(5, 10, 13, "S")
    g.p(2, 6, "K"); g.p(2, 7, "K"); g.p(13, 6, "K"); g.p(13, 7, "K")   # 구레나룻
    g.r(2, 8, 1, 3, "s"); g.r(13, 8, 1, 3, "s")      # 귀
    # 눈썹
    g.hline(4, 6, 6, "B"); g.hline(9, 11, 6, "B")
    # 안경: 위쪽 테는 진하게, 옆·아래는 얇게. 렌즈 안쪽(2줄)은 피부색이 보이게 → 눈이 또렷
    g.hline(3, 6, 7, "G"); g.hline(9, 12, 7, "G"); g.hline(7, 8, 7, "g")
    for x in (3, 6, 9, 12):
        g.p(x, 8, "g"); g.p(x, 9, "g")
    g.hline(3, 6, 10, "g"); g.hline(9, 12, 10, "g")
    g.p(5, 8, "E"); g.p(5, 9, "E"); g.p(10, 8, "E"); g.p(10, 9, "E")      # 눈
    g.p(2, 7, "G"); g.p(13, 7, "G")                   # 안경다리
    # 코 / 입
    g.p(8, 10, "s"); g.p(8, 11, "s")
    g.hline(7, 8, 12, "P"); g.p(6, 12, "m"); g.p(9, 12, "m")
    g.hline(5, 10, 13, "s")


def _body_back(g):
    g.r(2, 16, 12, 10, "J")
    g.p(2, 16, "."); g.p(13, 16, ".")
    g.r(7, 17, 2, 8, "j")                             # 등 솔기
    g.r(2, 25, 12, 1, "j")
    g.r(6, 14, 4, 2, "s")
    g.hline(5, 10, 15, "W")                           # 셔츠 깃 (뒤)


def _head_back(g):
    g.hline(4, 11, 2, "K")
    g.hline(3, 12, 3, "K")
    g.r(2, 4, 12, 8, "K")
    g.hline(3, 12, 12, "K")
    g.hline(5, 10, 13, "K")
    for (x, y) in ((6, 3), (8, 3), (5, 5), (10, 5), (7, 7), (9, 9)):
        g.p(x, y, "k")
    g.r(2, 8, 1, 3, "s"); g.r(13, 8, 1, 3, "s")      # 귀


def _frame_front(step, back=False):
    g = _Grid()
    _legs_front(g, step)
    if back:
        _body_back(g)
        _arms_front(g, step, back=True)
        _head_back(g)
    else:
        _body_front(g)
        _arms_front(g, step)
        _head_front(g)
    return g


# ----------------------------------------------------------------------------
# 옆모습 (오른쪽을 봄 → 왼쪽은 좌우 반전)
# ----------------------------------------------------------------------------
def _frame_right(step):
    g = _Grid()
    back_x, front_x = ((5, 7), (4, 8), (7, 5))[step]      # 걸을 때 두 다리가 앞뒤로 벌어졌다 엇갈림
    for x in (back_x, front_x):
        g.r(x, 26, 4, 4, "T")
        g.r(x, 30, 5, 2, "O")                         # 신발 (앞쪽으로 1px 튀어나옴)
    # 몸통
    g.r(4, 16, 8, 10, "J")
    g.p(4, 16, "."); g.p(11, 16, ".")
    g.r(10, 16, 2, 3, "W"); g.p(10, 19, "w")          # 앞쪽 셔츠 깃
    g.p(10, 16, "j"); g.p(10, 17, "j"); g.p(9, 18, "j")
    g.r(4, 25, 8, 1, "j")
    # 목
    g.r(7, 14, 3, 2, "s"); g.hline(6, 9, 15, "W")
    # 팔 (몸 앞쪽에서 흔들림)
    ax = (6, 8, 4)[step]                              # 팔은 다리와 반대로 흔들림
    g.r(ax, 17, 3, 7, "J"); g.r(ax, 24, 3, 2, "S"); g.p(ax, 17, "j")
    # 머리 (짧은 머리: 뒤통수는 6번째 줄까지만 머리카락, 아래는 목)
    g.hline(4, 11, 2, "K"); g.hline(3, 12, 3, "K"); g.hline(2, 13, 4, "K")
    g.hline(2, 9, 5, "K"); g.hline(10, 12, 5, "S")
    g.r(7, 6, 6, 7, "S")                              # 얼굴
    g.r(2, 6, 5, 4, "K")                              # 뒤통수 머리카락
    g.hline(3, 5, 10, "K")
    g.r(5, 11, 3, 2, "s")                             # 뒷목/턱선
    g.hline(8, 11, 13, "s")                           # 턱
    g.p(13, 10, "S"); g.p(13, 11, "S")                # 코
    g.p(7, 6, "K"); g.p(8, 6, "K"); g.p(7, 7, "K")    # 구레나룻
    g.r(6, 8, 2, 2, "s")                              # 귀
    g.hline(9, 11, 6, "B")                            # 눈썹
    g.hline(9, 12, 7, "G"); g.hline(9, 12, 10, "g")   # 안경 (위 진하게 / 아래 얇게)
    for y in (8, 9):
        g.p(9, y, "g"); g.p(12, y, "g")
    g.p(11, 8, "E"); g.p(11, 9, "E")
    g.hline(6, 8, 7, "g")                             # 안경다리
    g.hline(10, 11, 12, "P"); g.p(9, 12, "m")
    for (x, y) in ((6, 3), (9, 3), (4, 5), (3, 7)):
        g.p(x, y, "k")
    return g


# ----------------------------------------------------------------------------
# 외곽선 + 문자 격자 → 최종 프레임
# ----------------------------------------------------------------------------
def _finish(g, flip=False):
    c = [["."] * CW for _ in range(CH)]
    for y in range(SH):
        for x in range(SW):
            c[y + 1][x + 1] = g.c[y][x]
    out = [row[:] for row in c]
    for y in range(CH):
        for x in range(CW):
            if c[y][x] == ".":
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < CW and 0 <= ny < CH and c[ny][nx] != ".":
                        out[y][x] = "o"
                        break
    rows = ["".join(r) for r in out]
    if flip:
        rows = [r[::-1] for r in rows]
    return rows


def frame_rows(facing, step):
    """(facing, step) 의 18 x 34 문자 격자 (행 문자열 목록)"""
    if facing == "down":
        return _finish(_frame_front(step))
    if facing == "up":
        return _finish(_frame_front(step, back=True))
    if facing == "right":
        return _finish(_frame_right(step))
    return _finish(_frame_right(step), flip=True)


FACINGS = ("down", "left", "right", "up")
STEPS = (0, 1, 0, 2)              # 걷기 순서: 서기 → 왼발 → 서기 → 오른발


# ----------------------------------------------------------------------------
# pygame 용
# ----------------------------------------------------------------------------
_cache = {}


def sprite_surface(facing, step):
    key = (facing, step)
    if key not in _cache:
        surf = pygame.Surface((CW, CH), pygame.SRCALPHA)
        for y, row in enumerate(frame_rows(facing, step)):
            for x, ch in enumerate(row):
                if ch != ".":
                    pygame.draw.rect(surf, PAL[ch], (x, y, 1, 1))
        _cache[key] = surf
    return _cache[key]


# ----------------------------------------------------------------------------
# 사람 캐릭터
# ----------------------------------------------------------------------------
_spr_cache = {}


def sprite_scaled(facing, step):
    key = (facing, step)
    if key not in _spr_cache:
        _spr_cache[key] = pygame.transform.scale(sprite_surface(facing, step),
                                                 (round(CW * SPR_SCALE), round(CH * SPR_SCALE)))
    return _spr_cache[key]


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

    def draw(self, surf):
        fx, fy = self.feet()
        sw, sh_h = round(15 * SPR_SCALE), round(6 * SPR_SCALE)        # 그림자 (캐릭터 크기에 비례)
        sh = pygame.Surface((sw, sh_h), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 70), sh.get_rect())
        surf.blit(sh, (fx - sw // 2, fy - sh_h // 2))
        if self.state == "walk":
            step = (0, 1, 0, 2)[int(self.t * 8) % 4]                  # 다리 번갈아
            bob = round(SPR_SCALE) if step else 0
        else:
            step, bob = 0, 0
        spr = sprite_scaled(self.facing, step)
        surf.blit(spr, (fx - spr.get_width() // 2, fy - spr.get_height() + round(SPR_SCALE) - bob))


# ----------------------------------------------------------------------------
# 방 그리기
# ----------------------------------------------------------------------------
class Room:
    def __init__(self):
        self.bg = build_background()
        self.glass, self.glass_pos = make_glass()
        # (정렬 키, 그리기 함수) - 키가 작을수록 뒤쪽(먼저 그림)
        self.items = [
            (2.45, draw_bed), (3.3, draw_kitchen), (6.4, draw_fridge), (5.8, draw_dining), (6.5, draw_chair),
            (2.2, draw_toilet), (2.2, draw_sink), (1.0, draw_shower_base),
            (GLASS_KEY, lambda s: s.blit(self.glass, self.glass_pos)),   # 샤워부스 유리: 세면대·사람보다 아래층
        ]
        walls = []                                    # 욕실 칸막이 (낮은 벽, 조각별 정렬)
        for y0 in (0.0, 0.5, 1.0, 1.5, 2.0):
            walls.append((2.45 + y0 + 0.25, (2.4, y0, 0.1, 0.5)))
        for x0 in (0.0, 0.5):
            walls.append((x0 + 0.25 + 2.45, (x0, 2.4, 0.5, 0.1)))
        walls.append((2.25 + 2.45, (2.0, 2.4, 0.5, 0.1)))
        self.walls = walls
        self.person = Person()
        self.show_person = SHOW_PERSON

    def update(self, dt):
        if self.show_person:
            self.person.update(dt)

    def draw(self, screen):
        screen.blit(self.bg, (0, 0))
        ents = list(self.items)
        for k, (x, y, w, d) in self.walls:
            ents.append((k, lambda s, x=x, y=y, w=w, d=d: draw_wall_seg(s, x, y, w, d)))
        if self.show_person:                          # 캐릭터는 위치(x+y)로 가구와 같은 깊이 순서에 끼워 넣음
            p = self.person
            ents.append((p.pos[0] + p.pos[1] + 0.01, p.draw))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn(screen)


def main():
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
                elif e.key == pygame.K_p:
                    room.show_person = not room.show_person
        room.update(dt)
        room.draw(screen)
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()