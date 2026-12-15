import pygame
import random
import sys
import os
import math

# 이 파일이 import될 때(메인에서 pygame.init() 하기 전이어도) 폰트를 쓸 수 있게 합니다.
pygame.font.init()

# ==========================================
# 기본 설정
# ==========================================

W, H = 1100, 720
screen = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 이미지는 디스플레이가 만들어진 뒤(Game.__init__)에 불러옵니다.
PLAYER_IMAGE = None
_sprite_cache = {}


def load_assets():
    """convert_alpha()는 display가 초기화된 뒤에만 쓸 수 있어서 여기서 불러옵니다."""
    global PLAYER_IMAGE
    path = os.path.join(BASE_DIR, "wong.png")

    try:
        PLAYER_IMAGE = pygame.image.load(path).convert_alpha()
    except (pygame.error, FileNotFoundError):
        print("wong.png 를 찾지 못해 임시 이미지를 사용합니다:", path)
        PLAYER_IMAGE = pygame.Surface((18, 34), pygame.SRCALPHA)
        PLAYER_IMAGE.fill((220, 73, 139))

    _sprite_cache.clear()


def korean_font(size, bold=False):
    candidates = [
        "malgungothic",
        "맑은 고딕",
        "AppleGothic",
        "NanumGothic",
        "Noto Sans CJK KR",
        "arial"
    ]

    for name in candidates:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return pygame.font.Font(path, size)

    return pygame.font.Font(None, size)


FONT = korean_font(25)
SMALL = korean_font(19)
TITLE = korean_font(65, True)
BIG = korean_font(52, True)

WHITE = (255, 255, 255)
INK = (67, 42, 69)
PINK = (255, 143, 189)
DARK_PINK = (220, 73, 139)
LIGHT = (255, 231, 241)
PALE = (255, 245, 249)
PURPLE = (156, 112, 166)
RED = (232, 75, 111)

HORIZON = 175
ROAD_BOTTOM = 740
ROAD_CENTER = W // 2

PLAYER_Y = 570
PLAYER_MIN = 330
PLAYER_MAX = 770

INTRO_DURATION = 15.0
ENDING_DURATION = 7.2
FADE_IN_TIME = 0.6

# 탈출에 성공했을 때 받는 코인
COIN_REWARD_WIN = 500

intro_elapsed = 0.0
ending_elapsed = 0.0
fade_in = 0.0


# ==========================================
# 공통 유틸
# ==========================================

def clamp01(v):
    return max(0.0, min(1.0, v))


def smoothstep(v):
    v = clamp01(v)
    return v * v * (3 - 2 * v)


def draw_with_alpha(fn, alpha):
    """fn()이 그리는 내용을 alpha(0~1)만큼 투명하게 화면에 합성합니다."""
    global screen

    layer = pygame.Surface((W, H), pygame.SRCALPHA)
    previous = screen
    screen = layer
    fn()
    screen = previous

    layer.set_alpha(int(255 * clamp01(alpha)))
    screen.blit(layer, (0, 0))


# ==========================================
# 공통 UI
# ==========================================

def text(msg, font, color, x, y, center=False):
    surf = font.render(str(msg), True, color)
    rect = surf.get_rect()

    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)

    screen.blit(surf, rect)


def panel(rect, fill=WHITE, border=(255, 190, 215), radius=22, width=3):
    pygame.draw.rect(screen, fill, rect, border_radius=radius)
    pygame.draw.rect(screen, border, rect, width, border_radius=radius)


def button(rect, label):
    pygame.draw.rect(
        screen,
        (235, 177, 202),
        (rect.x, rect.y + 5, rect.w, rect.h),
        border_radius=17
    )

    pygame.draw.rect(screen, DARK_PINK, rect, border_radius=17)
    pygame.draw.rect(screen, (255, 190, 215), rect, 3, border_radius=17)

    text(label, FONT, WHITE, rect.centerx, rect.centery, True)


def heart(x, y, size, color):
    pts = [
        (x, y + size * .35),
        (x - size * .5, y - size * .05),
        (x - size * .48, y - size * .35),
        (x - size * .25, y - size * .48),
        (x, y - size * .25),
        (x + size * .25, y - size * .48),
        (x + size * .48, y - size * .35),
        (x + size * .5, y - size * .05)
    ]

    pygame.draw.polygon(screen, color, pts)


def draw_pixel_person(x, y, scale=1.0):
    target_w = max(1, int(18 * 3 * scale))
    target_h = max(1, int(34 * 3 * scale))

    key = (target_w, target_h)
    sprite = _sprite_cache.get(key)

    if sprite is None:
        if len(_sprite_cache) > 64:
            _sprite_cache.clear()

        sprite = pygame.transform.scale(PLAYER_IMAGE, key)
        _sprite_cache[key] = sprite

    screen.blit(
        sprite,
        (int(x - target_w / 2), int(y - target_h + 8 * scale))
    )


def cinematic_text(message, x, y, alpha=255, size=30):
    font = korean_font(size, True)

    outline = font.render(message, True, (30, 23, 35))
    outline.set_alpha(alpha)

    surf = font.render(message, True, WHITE)
    surf.set_alpha(alpha)

    rect = surf.get_rect(center=(x, y))

    for dx, dy in [
        (-2, 0), (2, 0), (0, -2), (0, 2),
        (-2, -2), (2, 2), (-2, 2), (2, -2)
    ]:
        screen.blit(outline, rect.move(dx, dy))

    screen.blit(surf, rect)


def timed_text(t, start, end, message, x, y, size=30,
               fade=0.35, fade_out=True):
    """start~end 구간에만 보이고, 부드럽게 나타났다가(필요하면) 사라지는 자막."""
    if t < start or t > end:
        return

    a = smoothstep((t - start) / fade)

    if fade_out:
        a = min(a, smoothstep((end - t) / fade))

    alpha = int(255 * a)

    if alpha > 0:
        cinematic_text(message, x, y, alpha, size)


# ==========================================
# 오프닝 1 - 교수실
# ==========================================

def cinematic_office(t):
    screen.fill((29, 25, 37))

    pygame.draw.rect(screen, (35, 45, 68), (0, 0, W, 400))
    pygame.draw.rect(screen, (64, 75, 104), (65, 45, 410, 300))
    pygame.draw.rect(screen, (30, 39, 65), (80, 60, 380, 270))

    for i in range(10):
        x = 95 + i * 36
        height = 50 + (i * 23) % 130

        pygame.draw.rect(
            screen,
            (24, 29, 49),
            (x, 320 - height, 25, height)
        )

        pygame.draw.rect(
            screen,
            (255, 194, 120),
            (x + 5, 295 - height, 7, 9)
        )

    pygame.draw.rect(screen, (105, 88, 105), (65, 45, 410, 300), 7)

    pygame.draw.rect(screen, (75, 57, 76), (0, 350, W, 370))

    pygame.draw.rect(screen, (65, 43, 59), (790, 100, 230, 350))
    pygame.draw.rect(screen, (110, 76, 94), (790, 100, 230, 12))

    for i in range(4):
        y = 150 + i * 65
        pygame.draw.rect(screen, (112, 72, 95), (805, y, 200, 7))

        for j in range(6):
            x = 815 + j * 32
            colors = [
                (170, 103, 128),
                (93, 110, 145),
                (191, 148, 110),
                (110, 130, 115)
            ]

            pygame.draw.rect(
                screen,
                colors[(i + j) % len(colors)],
                (x, y - 35, 22, 34)
            )

    pygame.draw.rect(screen, (100, 64, 73), (220, 490, 660, 35))
    pygame.draw.rect(screen, (65, 43, 53), (250, 525, 30, 195))
    pygame.draw.rect(screen, (65, 43, 53), (820, 525, 30, 195))

    pygame.draw.rect(screen, (238, 225, 212), (350, 455, 160, 30))
    pygame.draw.rect(screen, (230, 217, 205), (375, 430, 120, 25))

    pygame.draw.rect(screen, (35, 35, 44), (550, 370, 150, 115))
    pygame.draw.rect(screen, (115, 143, 166), (558, 378, 134, 95))
    pygame.draw.rect(screen, (50, 45, 58), (610, 485, 18, 25))

    pygame.draw.circle(screen, (235, 225, 208), (620, 150), 52)
    pygame.draw.circle(screen, (80, 63, 75), (620, 150), 52, 5)

    pygame.draw.line(screen, (50, 45, 50), (620, 150), (620, 112), 4)
    pygame.draw.line(screen, (50, 45, 50), (620, 150), (645, 150), 3)

    text("18:58", korean_font(20, True), (60, 48, 60), 620, 190, True)

    draw_pixel_person(450, 505, 2.3)

    pygame.draw.polygon(
        screen,
        (220, 180, 120),
        [(110, 380), (230, 380), (190, 270), (145, 270)]
    )

    pygame.draw.circle(screen, (255, 204, 125), (170, 310), 75, 2)

    glow = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.circle(glow, (255, 194, 120, 25), (170, 320), 160)
    screen.blit(glow, (0, 0))

    timed_text(t, 0.3, 2.5, "오늘 업무도 드디어 끝나가네...", 550, 390, size=32)
    timed_text(t, 2.7, 99, "슬슬 퇴근 준비를 해볼까?", 550, 390,
               size=33, fade_out=False)


# ==========================================
# 오프닝 2 - 시계
# ==========================================

def cinematic_clock(t):
    screen.fill((20, 19, 29))

    glow = pygame.Surface((W, H), pygame.SRCALPHA)
    pygame.draw.circle(glow, (255, 180, 110, 35), (550, 320), 300)
    screen.blit(glow, (0, 0))

    # 시계 본체
    pygame.draw.circle(screen, (232, 220, 202), (550, 320), 185)
    pygame.draw.circle(screen, (80, 65, 72), (550, 320), 185, 12)

    # 시계 눈금
    for i in range(60):
        angle = math.radians(i * 6)

        outer_x = 550 + math.sin(angle) * 170
        outer_y = 320 - math.cos(angle) * 170

        if i % 5 == 0:
            inner_length = 150
            line_width = 5
        else:
            inner_length = 160
            line_width = 2

        inner_x = 550 + math.sin(angle) * inner_length
        inner_y = 320 - math.cos(angle) * inner_length

        pygame.draw.line(
            screen,
            (70, 55, 65),
            (inner_x, inner_y),
            (outer_x, outer_y),
            line_width
        )

    # 18:58에서 18:59로 넘어가는 진행도 (부드럽게 가속/감속)
    progress = smoothstep(t / 1.8)

    # 분침: 58분에서 59분까지 이동
    minute = 58 + progress

    minute_angle = math.radians((minute % 60) * 6)

    minute_x = 550 + math.sin(minute_angle) * 140
    minute_y = 320 - math.cos(minute_angle) * 140

    pygame.draw.line(
        screen,
        (70, 55, 65),
        (550, 320),
        (minute_x, minute_y),
        7
    )

    # 시침도 분침에 맞춰 조금씩 이동
    hour_position = 6 + minute / 60
    hour_angle = math.radians((hour_position % 12) * 30)

    hour_x = 550 + math.sin(hour_angle) * 95
    hour_y = 320 - math.cos(hour_angle) * 95

    pygame.draw.line(
        screen,
        (70, 55, 65),
        (550, 320),
        (hour_x, hour_y),
        10
    )

    pygame.draw.circle(screen, (70, 55, 65), (550, 320), 12)

    # 디지털 시계
    clock_text = "18:58" if t < 1.8 else "18:59"

    pygame.draw.rect(
        screen,
        (28, 27, 35),
        (410, 540, 280, 80),
        border_radius=12
    )

    text(
        clock_text,
        korean_font(55, True),
        (255, 220, 160),
        550, 580, True
    )

    # 대사
    timed_text(t, 0.1, 1.8, "어...? 잠깐만...", 550, 85, size=34)
    timed_text(t, 1.8, 3.0, "어? 벌써 퇴근 시간이잖아!", 550, 85, size=33)
    timed_text(t, 3.0, 99, "빨리 가야겠다!!", 550, 85,
               size=38, fade_out=False)

    if t >= 3.0:
        grow = smoothstep((t - 3.0) / 0.4)
        pulse = 5 + 2 * math.sin(t * 8)

        for i in range(8):
            angle = math.radians(i * 45)
            x = 550 + math.cos(angle) * 230
            y = 320 + math.sin(angle) * 230

            pygame.draw.circle(
                screen,
                (255, 210, 130),
                (int(x), int(y)),
                max(1, int(pulse * grow))
            )


# ==========================================
# 학교 정문 배경 (오프닝 3 / 엔딩 공용)
# ==========================================

def draw_gate_background():
    screen.fill((35, 34, 60))

    pygame.draw.rect(screen, (49, 52, 88), (0, 0, W, 440))
    pygame.draw.circle(screen, (211, 125, 135), (550, 375), 160)

    pygame.draw.rect(screen, (45, 43, 56), (0, 440, W, 280))

    pygame.draw.rect(screen, (90, 82, 105), (55, 180, 260, 300))
    pygame.draw.rect(screen, (90, 82, 105), (785, 180, 260, 300))

    for x in (90, 160, 230, 820, 890, 960):
        pygame.draw.rect(screen, (255, 218, 163), (x, 240, 35, 45))
        pygame.draw.rect(screen, (255, 218, 163), (x, 330, 35, 45))

    pygame.draw.rect(screen, (185, 166, 165), (310, 250, 55, 270))
    pygame.draw.rect(screen, (185, 166, 165), (735, 250, 55, 270))

    pygame.draw.rect(screen, (180, 155, 166), (365, 260, 370, 30))

    pygame.draw.rect(screen, (245, 229, 215), (395, 200, 310, 65))
    pygame.draw.rect(screen, (110, 75, 95), (395, 200, 310, 65), 4)

    text(
        "KANGNAM UNIVERSITY",
        korean_font(20, True),
        (85, 65, 85),
        550, 233, True
    )

    pygame.draw.polygon(
        screen,
        (85, 78, 94),
        [(430, 520), (670, 520), (900, 720), (200, 720)]
    )

    pygame.draw.line(
        screen,
        (255, 218, 160),
        (550, 530),
        (550, 720),
        6
    )


# ==========================================
# 오프닝 3 - 학교 정문
# ==========================================

def cinematic_gate(t):
    draw_gate_background()

    draw_pixel_person(550, 615, 2.0)

    timed_text(t, 0.4, 2.9, "드디어 퇴근이다!", 550, 115, size=40)
    timed_text(t, 2.9, 99, "자, 이제 탈출해 볼까?", 550, 115,
               size=37, fade_out=False)


# ==========================================
# 오프닝 전체 재생
# ==========================================

INTRO_SCENES = [cinematic_office, cinematic_clock, cinematic_gate]

# 각 장면이 시작되는 시간. 다음 장면은 INTRO_XFADE 동안 이전 장면 위로 서서히 겹쳐집니다.
INTRO_STARTS = [0.0, 4.4, 8.9]
INTRO_XFADE = 0.7


def render_scene(index, local_t):
    """장면 하나를 그려서 (천천히 확대되는) Surface로 돌려줍니다."""
    global screen

    surf = pygame.Surface((W, H))

    previous = screen
    screen = surf
    INTRO_SCENES[index](local_t)
    screen = previous

    # 장면 시작부터 끝까지 끊김 없이 이어지는 느린 줌인
    zoom = 1.0 + 0.012 * local_t

    new_w = int(W * zoom)
    new_h = int(H * zoom)

    if new_w <= W and new_h <= H:
        return surf

    scaled = pygame.transform.smoothscale(surf, (new_w, new_h))

    out = pygame.Surface((W, H))
    out.blit(scaled, ((W - new_w) // 2, (H - new_h) // 2))
    return out


def draw_intro(elapsed):
    index = 0

    for i, start in enumerate(INTRO_STARTS):
        if elapsed >= start:
            index = i

    frame = render_scene(index, elapsed - INTRO_STARTS[index])

    # 장면 전환: 이전 장면과 크로스페이드
    if index > 0:
        since = elapsed - INTRO_STARTS[index]

        if since < INTRO_XFADE:
            previous_frame = render_scene(
                index - 1,
                elapsed - INTRO_STARTS[index - 1]
            )

            frame.set_alpha(int(255 * smoothstep(since / INTRO_XFADE)))
            previous_frame.blit(frame, (0, 0))
            frame = previous_frame

    screen.blit(frame, (0, 0))

    pygame.draw.rect(screen, (0, 0, 0), (0, 0, W, 55))
    pygame.draw.rect(screen, (0, 0, 0), (0, H - 55, W, 55))

    fade_alpha = 0

    if elapsed < 1:
        fade_alpha = int(255 * (1 - smoothstep(elapsed)))

    elif elapsed > INTRO_DURATION - 0.8:
        fade_alpha = int(
            255 * smoothstep((elapsed - (INTRO_DURATION - 0.8)) / 0.8)
        )

    fade_alpha = max(0, min(255, fade_alpha))

    if fade_alpha > 0:
        fade = pygame.Surface((W, H))
        fade.fill((0, 0, 0))
        fade.set_alpha(fade_alpha)
        screen.blit(fade, (0, 0))

    skip = SMALL.render(
        "SPACE : 오프닝 건너뛰기",
        True,
        (220, 220, 220)
    )

    screen.blit(skip, (W - skip.get_width() - 30, H - 43))


# ==========================================
# 자동차 엔딩
# ==========================================

def draw_departure_car(x, y, scale):
    w = max(2, int(190 * scale))
    h = max(2, int(115 * scale))

    pygame.draw.rect(
        screen,
        (190, 55, 100),
        (int(x - w / 2), int(y - h / 2), w, h),
        border_radius=max(2, int(25 * scale))
    )

    pygame.draw.rect(
        screen,
        (45, 48, 68),
        (
            int(x - w * .32),
            int(y - h * .40),
            max(1, int(w * .64)),
            max(1, int(h * .38))
        ),
        border_radius=max(2, int(12 * scale))
    )

    pygame.draw.circle(
        screen,
        (35, 30, 38),
        (int(x), int(y - h * .20)),
        max(1, int(15 * scale))
    )

    pygame.draw.rect(
        screen,
        (35, 30, 38),
        (
            int(x - 17 * scale),
            int(y - h * .20),
            max(1, int(34 * scale)),
            max(1, int(30 * scale))
        ),
        border_radius=max(1, int(8 * scale))
    )

    pygame.draw.rect(
        screen,
        (255, 45, 65),
        (
            int(x - w * .46),
            int(y - h * .05),
            max(2, int(18 * scale)),
            max(2, int(25 * scale))
        ),
        border_radius=max(1, int(4 * scale))
    )

    pygame.draw.rect(
        screen,
        (255, 45, 65),
        (
            int(x + w * .36),
            int(y - h * .05),
            max(2, int(18 * scale)),
            max(2, int(25 * scale))
        ),
        border_radius=max(1, int(4 * scale))
    )

    pygame.draw.rect(
        screen,
        (245, 235, 210),
        (
            int(x - w * .16),
            int(y + h * .25),
            max(2, int(w * .32)),
            max(2, int(12 * scale))
        )
    )

    pygame.draw.ellipse(
        screen,
        (25, 25, 30),
        (
            int(x - w * .42),
            int(y + h * .35),
            max(2, int(35 * scale)),
            max(2, int(25 * scale))
        )
    )

    pygame.draw.ellipse(
        screen,
        (25, 25, 30),
        (
            int(x + w * .25),
            int(y + h * .35),
            max(2, int(35 * scale)),
            max(2, int(25 * scale))
        )
    )


def draw_ending(elapsed):
    draw_gate_background()

    CAR_START = 1.4      # 사람 -> 자동차로 바뀌기 시작
    SWAP_TIME = 0.6      # 바뀌는 데 걸리는 시간
    DRIVE_START = 1.8    # 출발
    DRIVE_TIME = 4.2     # 달려서 멀어지는 시간

    # 사람이 서서히 사라짐
    if elapsed < CAR_START + SWAP_TIME:
        person_alpha = 1 - smoothstep((elapsed - CAR_START) / SWAP_TIME)

        if person_alpha >= 0.99:
            draw_pixel_person(550, 615, 2.0)
        else:
            draw_with_alpha(
                lambda: draw_pixel_person(550, 615, 2.0),
                person_alpha
            )

    # 자동차가 서서히 나타나며 출발
    if elapsed >= CAR_START:
        car_alpha = smoothstep((elapsed - CAR_START) / SWAP_TIME)

        drive = clamp01((elapsed - DRIVE_START) / DRIVE_TIME)
        e = smoothstep(drive)

        car_y = 600 - e * 240
        car_scale = 1.0 - e * 0.72

        # 먼지: 자동차가 지나온 자리에 남았다가 작아짐
        if 0 < drive < 0.95:
            for i in range(6):
                pe = max(0.0, e - 0.035 * (i + 1))
                ps = 1.0 - pe * 0.72

                dust_x = 550 + (i - 2.5) * 14 * ps
                dust_y = 600 - pe * 240 + 45 * ps
                radius = max(2, int((1 - e) * (7 + i)))
                shade = 190 - i * 6

                pygame.draw.circle(
                    screen,
                    (shade, shade - 8, shade),
                    (int(dust_x), int(dust_y)),
                    radius
                )

        if car_alpha >= 0.99:
            draw_departure_car(550, car_y, car_scale)
        else:
            draw_with_alpha(
                lambda: draw_departure_car(550, car_y, car_scale),
                car_alpha
            )

    # 자막
    timed_text(elapsed, 0.2, 1.5, "드디어 탈출 성공이다!", 550, 115, size=40)
    timed_text(elapsed, 1.9, 3.5, "아리가또고자이마스!!", 550, 115, size=42)
    timed_text(elapsed, 3.7, 5.2, "최웅 교수님의 퇴근...", 550, 115, size=38)
    timed_text(elapsed, 5.4, 99, "THE END", 550, 115,
               size=55, fade_out=False)

    # 마지막 페이드 아웃
    if elapsed > ENDING_DURATION - 0.8:
        alpha = int(
            255 * smoothstep(
                (elapsed - (ENDING_DURATION - 0.8)) / 0.8
            )
        )

        fade = pygame.Surface((W, H))
        fade.fill((0, 0, 0))
        fade.set_alpha(max(0, min(255, alpha)))
        screen.blit(fade, (0, 0))


# ==========================================
# 게임 배경
# ==========================================

def road_width(p):
    return 85 + 340 * p


def road_edges(y):
    p = max(
        0,
        min(1, (y - HORIZON) / (ROAD_BOTTOM - HORIZON))
    )

    w = road_width(p)

    return ROAD_CENTER - w, ROAD_CENTER + w


def lane_x(lane, depth):
    return ROAD_CENTER + (lane - 1) * 205 * depth


def draw_tree(x, y, size):
    s = max(4, int(size))

    # 줄기
    pygame.draw.rect(
        screen,
        (135, 91, 91),
        (
            int(x - s * .12),
            int(y - s * .2),
            max(3, int(s * .24)),
            max(3, int(s * .85))
        )
    )

    # 잎 (아래층 / 위층)
    pygame.draw.rect(
        screen,
        (255, 157, 194),
        (
            int(x - s * .5),
            int(y - s * 1.1),
            s,
            max(3, int(s * .65))
        ),
        border_radius=max(1, int(s * .12))
    )

    pygame.draw.rect(
        screen,
        (255, 197, 218),
        (
            int(x - s * .32),
            int(y - s * 1.35),
            max(3, int(s * .65)),
            max(3, int(s * .4))
        ),
        border_radius=max(1, int(s * .1))
    )


def draw_bench(x, y, size):
    s = max(5, int(size))

    pygame.draw.rect(
        screen,
        (126, 87, 105),
        (
            int(x - s * .42),
            int(y - s * .48),
            int(s * .84),
            max(3, int(s * .18))
        )
    )

    pygame.draw.rect(
        screen,
        (185, 111, 146),
        (
            int(x - s * .48),
            int(y - s * .25),
            int(s * .96),
            max(3, int(s * .2))
        )
    )

    pygame.draw.rect(
        screen,
        (126, 87, 105),
        (
            int(x - s * .32),
            int(y),
            max(2, int(s * .1)),
            max(3, int(s * .35))
        )
    )

    pygame.draw.rect(
        screen,
        (126, 87, 105),
        (
            int(x + s * .22),
            int(y),
            max(2, int(s * .1)),
            max(3, int(s * .35))
        )
    )


def draw_lamp(x, y, size):
    s = max(6, int(size))

    pole_w = max(3, int(s * .12))
    pole_h = int(s * 1.9)

    # 받침
    pygame.draw.rect(
        screen,
        (105, 91, 111),
        (
            int(x - s * .14),
            int(y - s * .1),
            max(5, int(s * .28)),
            max(3, int(s * .12))
        )
    )

    # 기둥
    pygame.draw.rect(
        screen,
        (105, 91, 111),
        (int(x - pole_w / 2), int(y - pole_h), pole_w, pole_h)
    )

    # 불빛 번짐
    glow_r = max(6, int(s * .6))
    glow = pygame.Surface((glow_r * 2, glow_r * 2), pygame.SRCALPHA)
    pygame.draw.circle(glow, (255, 226, 153, 70), (glow_r, glow_r), glow_r)
    screen.blit(
        glow,
        (int(x - glow_r), int(y - pole_h - s * .02 - glow_r))
    )

    # 램프
    pygame.draw.rect(
        screen,
        (255, 226, 153),
        (
            int(x - s * .28),
            int(y - pole_h - s * .14),
            max(6, int(s * .56)),
            max(4, int(s * .26))
        ),
        border_radius=max(1, int(s * .06))
    )

    pygame.draw.rect(
        screen,
        (105, 91, 111),
        (
            int(x - s * .34),
            int(y - pole_h - s * .2),
            max(7, int(s * .68)),
            max(2, int(s * .08))
        )
    )


def draw_buildings():
    pygame.draw.rect(screen, (238, 181, 207), (80, 85, 235, 100))
    pygame.draw.rect(screen, (255, 216, 231), (785, 65, 235, 120))

    pygame.draw.polygon(
        screen,
        (205, 123, 159),
        [(65, 85), (197, 40), (330, 85)]
    )

    pygame.draw.polygon(
        screen,
        (205, 123, 159),
        [(770, 65), (900, 20), (1035, 65)]
    )

    for bx in range(105, 300, 40):
        pygame.draw.rect(screen, (255, 244, 249), (bx, 110, 22, 35))

    for bx in range(815, 1000, 40):
        pygame.draw.rect(screen, (255, 244, 249), (bx, 95, 22, 35))

    pygame.draw.rect(screen, (255, 246, 250), (410, 120, 280, 45))
    pygame.draw.rect(screen, (220, 123, 163), (410, 120, 280, 45), 2)

    text(
        "KANGNAM UNIVERSITY",
        korean_font(16),
        (180, 91, 126),
        550, 143, True
    )


ROAD_DEPTH_PX = ROAD_BOTTOM - HORIZON

# 길가 장식(나무/벤치/가로등) 설정
DECOR_COUNT = 6
DECOR_CYCLE = 600


def draw_background(dt):
    global road_scroll, decor_scroll

    screen.fill((255, 235, 244))

    pygame.draw.rect(
        screen,
        (255, 225, 239),
        (0, 0, W, HORIZON)
    )

    for x, y in [(100, 65), (350, 50), (650, 40), (900, 100)]:
        pygame.draw.rect(screen, WHITE, (x, y, 70, 16))
        pygame.draw.rect(screen, WHITE, (x + 15, y - 11, 40, 18))

    draw_buildings()

    pygame.draw.rect(
        screen,
        (207, 232, 190),
        (0, HORIZON, W, H - HORIZON)
    )

    for i in range(25):
        x = (i * 83 + 30) % W
        y = 210 + (i * 47) % 500

        pygame.draw.rect(screen, (190, 218, 176), (x, y, 5, 5))

    lt = ROAD_CENTER - road_width(0)
    rt = ROAD_CENTER + road_width(0)
    lb = ROAD_CENTER - road_width(1)
    rb = ROAD_CENTER + road_width(1)

    pygame.draw.polygon(
        screen,
        (145, 125, 142),
        [(lt, HORIZON), (rt, HORIZON), (rb, H), (lb, H)]
    )

    pygame.draw.polygon(
        screen,
        (255, 183, 211),
        [(lt - 5, HORIZON), (lt, HORIZON), (lb, H), (lb - 15, H)]
    )

    pygame.draw.polygon(
        screen,
        (255, 183, 211),
        [(rt, HORIZON), (rt + 5, HORIZON), (rb + 15, H), (rb, H)]
    )

    # 장애물이 다가오는 속도와 같은 속도로 도로/장식을 스크롤
    scroll_step = game_speed * ROAD_DEPTH_PX * dt
    road_scroll += scroll_step
    decor_scroll += scroll_step

    for i in range(10):
        y = HORIZON + ((i * 75 + road_scroll) % 545)

        p = max(
            0,
            min(1, (y - HORIZON) / (ROAD_BOTTOM - HORIZON))
        )

        pygame.draw.rect(
            screen,
            (255, 235, 243),
            (
                ROAD_CENTER - 5 - int(p * 4),
                int(y),
                10 + int(p * 10),
                max(3, int(5 + p * 18))
            )
        )

    # 길가 장식: 멀리 있는 것부터 가까운 것 순서로 그립니다.
    spacing = DECOR_CYCLE / DECOR_COUNT
    items = []

    for i in range(DECOR_COUNT):
        y = HORIZON + ((i * spacing + decor_scroll) % DECOR_CYCLE)
        items.append((y, i))

    items.sort()

    for y, i in items:
        p = max(
            0,
            min(1, (y - HORIZON) / (ROAD_BOTTOM - HORIZON))
        )

        # 예전보다 훨씬 크게 (가까울수록 최대 약 80px)
        size = 14 + p * 66

        le, re = road_edges(y)
        kind = i % 3

        for side, edge in ((-1, le), (1, re)):
            if kind == 0:
                draw_tree(edge + side * size * 1.15, y, size)

            elif kind == 1:
                draw_bench(edge + side * size * 1.05, y, size)

            else:
                draw_lamp(edge + side * size * 0.7, y, size * 0.9)


# ==========================================
# 장애물
# ==========================================

OB_SIZES = {
    "book": (48, 38),
    "desk": (62, 48),
    "cone": (38, 48)
}

OB_COLORS = {
    "book": (95, 116, 174),
    "desk": (145, 105, 135),
    "cone": (242, 139, 112)
}


def obstacle_geometry(ob):
    """장애물의 화면상 중심(x, y)과 크기(w, h). 그리기/충돌 판정이 똑같이 사용합니다."""
    depth = ob["depth"]

    y = HORIZON + depth * (ROAD_BOTTOM - HORIZON)
    x = lane_x(ob["lane"], depth)

    scale = .18 + depth * 1.05
    ww, hh = OB_SIZES[ob["type"]]

    w = max(8, int(ww * scale))
    h = max(8, int(hh * scale))

    return x, y, w, h


def obstacle_hitbox(ob):
    x, y, w, h = obstacle_geometry(ob)

    rect = pygame.Rect(int(x - w / 2), int(y - h / 2), w, h)

    # 살짝 관대하게 (눈에 보이는 크기보다 20% 작게)
    return rect.inflate(-int(w * .2), -int(h * .2))


def player_hitbox():
    # 캐릭터 발 근처(스프라이트 아래쪽)가 실제로 부딪히는 영역
    return pygame.Rect(int(player_x - 23), PLAYER_Y - 40, 46, 50)


def draw_obstacle(ob):
    x, y, w, h = obstacle_geometry(ob)
    scale = .18 + ob["depth"] * 1.05

    pygame.draw.ellipse(
        screen,
        (90, 70, 90),
        (
            int(x - w * .45),
            int(y - h * .1),
            max(3, int(w * .9)),
            max(3, int(h * .2))
        )
    )

    pygame.draw.rect(
        screen,
        OB_COLORS[ob["type"]],
        (int(x - w / 2), int(y - h / 2), w, h),
        border_radius=max(2, int(4 * scale))
    )

    pygame.draw.rect(
        screen,
        (255, 235, 245),
        (
            int(x - w / 2 + 3),
            int(y - h / 2 + 3),
            max(2, w - 6),
            max(2, h // 5)
        )
    )


def draw_actors():
    """캐릭터보다 뒤(위)에 있는 장애물 -> 캐릭터 -> 앞(아래)에 있는 장애물 순서로 그립니다."""
    behind = []
    front = []

    for ob in obstacles:
        y = HORIZON + ob["depth"] * (ROAD_BOTTOM - HORIZON)

        if y > PLAYER_Y:
            front.append(ob)
        else:
            behind.append(ob)

    for ob in behind:
        draw_obstacle(ob)

    draw_pixel_person(int(player_x), PLAYER_Y, 1.45)

    for ob in front:
        draw_obstacle(ob)


def decorations():
    for x, y, r in [
        (70, 100, 10),
        (1030, 130, 13),
        (110, 630, 12),
        (990, 620, 9),
        (950, 75, 7),
        (150, 150, 6)
    ]:
        pygame.draw.circle(screen, (255, 202, 222), (x, y), r)


# ==========================================
# 시작 화면
# ==========================================

def draw_coin_badge(cx, cy, label):
    """코인 아이콘 + 문구가 들어간 둥근 안내 배지"""
    label_w = SMALL.size(label)[0]
    box = pygame.Rect(0, 0, label_w + 64, 32)
    box.center = (cx, cy)

    pygame.draw.rect(screen, (255, 244, 205), box, border_radius=16)
    pygame.draw.rect(screen, (240, 190, 70), box, 2, border_radius=16)

    coin_x = box.x + 22
    pygame.draw.circle(screen, (255, 205, 70), (coin_x, cy), 10)
    pygame.draw.circle(screen, (214, 160, 30), (coin_x, cy), 10, 2)

    text(label, SMALL, (170, 110, 10), box.x + 40, cy - SMALL.get_height() // 2)


def draw_start():
    screen.fill(PALE)
    decorations()

    panel(
        pygame.Rect(90, 55, 920, 610),
        WHITE,
        (255, 194, 216),
        30,
        4
    )

    text("강남대 탈출", TITLE, DARK_PINK, 550, 145, True)

    text(
        "최웅 교수님과 함께하는 대탈출!",
        FONT,
        INK,
        550, 215, True
    )

    draw_coin_badge(550, 243, f"탈출 성공 시 {COIN_REWARD_WIN} 코인 획득!")

    panel(
        pygame.Rect(365, 260, 370, 210),
        (255, 239, 246),
        (255, 211, 227),
        24,
        3
    )

    draw_pixel_person(550, 440, 1.35)

    text(
        "강남대학교에서 무사히 탈출하세요!",
        SMALL,
        PURPLE,
        550, 500, True
    )

    button(pygame.Rect(405, 545, 290, 70), "▶ 게임 시작")

    text(
        "← → 방향키 또는 A / D 로 장애물을 피하세요",
        SMALL,
        INK,
        550, 635, True
    )


# ==========================================
# 로딩 화면
# ==========================================

def draw_loading(progress):
    screen.fill(PALE)
    decorations()

    panel(pygame.Rect(150, 75, 800, 570))

    text("강남대 탈출", TITLE, DARK_PINK, 550, 160, True)

    draw_pixel_person(550, 430, 1.5)

    text(
        "최웅 교수님이 탈출을 준비하고 있습니다...",
        SMALL,
        INK,
        550, 490, True
    )

    pygame.draw.rect(
        screen,
        (255, 225, 237),
        (280, 540, 540, 28),
        border_radius=12
    )

    pygame.draw.rect(
        screen,
        DARK_PINK,
        (280, 540, int(540 * progress), 28),
        border_radius=12
    )

    text(
        f"LOADING... {int(progress * 100)}%",
        SMALL,
        PURPLE,
        550, 600, True
    )


# ==========================================
# 게임 종료 화면
# ==========================================

def draw_end(won, distance, reward=0):
    screen.fill(PALE)
    decorations()

    panel(pygame.Rect(155, 75, 790, 570))

    text(
        "탈출 성공!" if won else "탈출 실패!",
        TITLE,
        DARK_PINK,
        550, 190, True
    )

    text(
        "최웅 교수님이 무사히 탈출했습니다!"
        if won else "아쉽지만 다시 도전해 보세요.",
        SMALL,
        INK,
        550, 275, True
    )

    panel(
        pygame.Rect(370, 330, 360, 100),
        (255, 239, 246),
        (255, 211, 227),
        18,
        2
    )

    if reward > 0:
        label = f"+{reward} 코인 획득!"
        label_w = SMALL.size(label)[0]
        coin_x = 550 - label_w // 2 - 16

        pygame.draw.circle(screen, (255, 205, 70), (coin_x, 304), 10)
        pygame.draw.circle(screen, (214, 160, 30), (coin_x, 304), 10, 2)
        text(label, SMALL, (214, 150, 20), 550 + 12, 304, True)

    text("최종 기록", SMALL, PURPLE, 550, 355, True)
    text(f"{int(distance)}m", BIG, DARK_PINK, 550, 400, True)

    button(pygame.Rect(405, 465, 290, 65), "R 다시 도전하기")
    button(pygame.Rect(405, 550, 290, 65), "메인 화면으로")


# ==========================================
# 게임 초기화
# ==========================================

def reset():
    global player_x, health, distance, obstacles
    global spawn_timer, game_speed
    global game_state, speech, speech_timer
    global road_scroll, decor_scroll, fade_in

    player_x = 550.0
    health = 5
    distance = 0.0
    obstacles = []

    spawn_timer = 0.0
    game_speed = .42

    speech = ""
    speech_timer = 0.0

    road_scroll = 0.0
    decor_scroll = 0.0

    fade_in = FADE_IN_TIME

    game_state = "playing"


player_x = 550.0
health = 5
distance = 0.0
obstacles = []

spawn_timer = 0.0
game_speed = .42

road_scroll = 0.0
decor_scroll = 0.0

speech = ""
speech_timer = 0.0

game_state = "loading"

loading_progress = 0.0
loading_time = 0.0

won = False


# ==========================================
# 메인 프로그램 연동
# ==========================================

class Game:
    def __init__(self, game_screen, on_reward=None):
        global screen, intro_elapsed, ending_elapsed, fade_in
        global player_x, health, distance, obstacles, spawn_timer, game_speed
        global road_scroll, decor_scroll, speech, speech_timer
        global game_state, loading_progress, loading_time, won

        screen = game_screen
        load_assets()

        self.running = True
        self.return_to_room = False

        # 코인: 메인 프로그램에서 읽어 가거나(on_reward 콜백) 직접 확인할 수 있습니다.
        self.on_reward = on_reward
        self.coins_earned = 0   # 이번에 Game이 켜져 있는 동안 얻은 총 코인
        self.last_reward = 0    # 가장 최근 판에서 받은 코인

        intro_elapsed = 0.0
        ending_elapsed = 0.0
        fade_in = 0.0
        player_x = 550.0
        health = 5
        distance = 0.0
        obstacles = []
        spawn_timer = 0.0
        game_speed = .42
        road_scroll = 0.0
        decor_scroll = 0.0
        speech = ""
        speech_timer = 0.0
        game_state = "loading"
        loading_progress = 0.0
        loading_time = 0.0
        won = False

    def handle(self, event):
        global intro_elapsed, game_state

        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if game_state == "start":
                    intro_elapsed = 0.0
                    game_state = "intro"
                elif game_state == "intro":
                    reset()

            elif event.key == pygame.K_r and game_state == "gameover":
                reset()

            elif event.key == pygame.K_ESCAPE:
                if game_state == "playing":
                    game_state = "paused"
                elif game_state == "paused":
                    game_state = "playing"

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if game_state == "start":
                if pygame.Rect(405, 545, 290, 70).collidepoint(event.pos):
                    intro_elapsed = 0.0
                    game_state = "intro"

            elif game_state == "gameover":
                if pygame.Rect(405, 465, 290, 65).collidepoint(event.pos):
                    reset()
                elif pygame.Rect(405, 550, 290, 65).collidepoint(event.pos):
                    self.return_to_room = True
                    self.running = False
                    return False

        return True

    def give_reward(self, amount):
        """탈출 성공 보상을 한 번 지급합니다."""
        self.last_reward = amount
        self.coins_earned += amount

        if self.on_reward is not None:
            self.on_reward(amount)

    def update(self, dt):
        global intro_elapsed, ending_elapsed, game_state, fade_in
        global loading_progress, loading_time, player_x, health, distance
        global obstacles, spawn_timer, game_speed, speech, speech_timer
        global won

        if game_state == "loading":
            loading_progress = min(1, loading_progress + dt * .65)
            draw_loading(loading_progress)
            if loading_progress >= 1:
                loading_time += dt
                if loading_time > .25:
                    game_state = "start"

        elif game_state == "start":
            draw_start()

        elif game_state == "intro":
            intro_elapsed += dt
            draw_intro(intro_elapsed)
            if intro_elapsed >= INTRO_DURATION:
                reset()

        elif game_state == "playing":
            draw_background(dt)
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                player_x -= 360 * dt
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                player_x += 360 * dt
            player_x = max(PLAYER_MIN, min(PLAYER_MAX, player_x))

            distance += 10 * dt
            spawn_timer += dt
            spawn_interval = max(.65, 1.25 - distance / 1800)
            if spawn_timer >= spawn_interval:
                obstacles.append({
                    "lane": random.randint(0, 2),
                    "depth": 0.0,
                    "type": random.choice(["book", "desk", "cone"]),
                    "hit": False
                })
                spawn_timer = 0

            game_speed = .42 + distance / 1800

            # 이동 + 충돌 판정 (화면에 그려지는 위치와 똑같은 좌표로 판정)
            hitbox = player_hitbox()

            for ob in obstacles[:]:
                ob["depth"] += game_speed * dt

                if ob["depth"] > 1.15:
                    obstacles.remove(ob)
                    continue

                if not ob["hit"] and hitbox.colliderect(obstacle_hitbox(ob)):
                    health -= 1
                    ob["hit"] = True
                    speech = "곤니찌와"
                    speech_timer = 1.0

            draw_actors()

            if 500 <= distance < 510 and speech_timer <= 0:
                speech = "아리가또!"
                speech_timer = 1.2
            if speech_timer > 0:
                bubble = pygame.Rect(int(player_x + 25), 390, 210, 48)
                pygame.draw.ellipse(screen, WHITE, bubble)
                pygame.draw.ellipse(screen, (255, 190, 215), bubble, 2)
                text(speech, SMALL, INK, bubble.centerx, bubble.centery, True)
                speech_timer -= dt

            panel(pygame.Rect(20, 12, 1060, 90), WHITE, (255, 194, 216), 18, 2)
            text(f"DISTANCE  {int(distance)}m", SMALL, PURPLE, 45, 25)
            pygame.draw.rect(screen, (255, 225, 237), (45, 65, 400, 15), border_radius=7)
            pygame.draw.rect(screen, DARK_PINK, (45, 65, int(400 * min(distance / 1000, 1)), 15), border_radius=7)
            text("HEALTH", SMALL, PURPLE, 850, 25)
            for i in range(5):
                heart(950 + i * 23, 67, 18, RED if i < health else (235, 220, 226))

            if health <= 0:
                won = False
                game_state = "gameover"
            elif distance >= 1000:
                won = True
                self.give_reward(COIN_REWARD_WIN)
                ending_elapsed = 0.0
                game_state = "ending"

        elif game_state == "ending":
            ending_elapsed += dt
            draw_ending(ending_elapsed)
            if ending_elapsed >= ENDING_DURATION:
                fade_in = FADE_IN_TIME
                game_state = "gameover"

        elif game_state == "paused":
            draw_background(0)
            draw_actors()
            panel(pygame.Rect(300, 250, 500, 220))
            text("일시정지", TITLE, DARK_PINK, 550, 330, True)
            text("ESC 키를 누르면 계속합니다", SMALL, INK, 550, 405, True)

        elif game_state == "gameover":
            draw_end(won, distance, self.last_reward if won else 0)

        # 게임 시작 / 결과 화면이 검은 화면에서 부드럽게 밝아지도록
        if fade_in > 0:
            fade_in = max(0.0, fade_in - dt)

            overlay = pygame.Surface((W, H))
            overlay.fill((0, 0, 0))
            overlay.set_alpha(int(255 * smoothstep(fade_in / FADE_IN_TIME)))
            screen.blit(overlay, (0, 0))

    def draw(self):
        # 기존 게임 함수들이 update() 안에서 화면을 그리므로 별도 렌더링은 필요하지 않습니다.
        pass
