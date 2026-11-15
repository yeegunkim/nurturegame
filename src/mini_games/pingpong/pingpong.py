
# -*- coding: utf-8 -*-

import pygame
import random
import sys
from pathlib import Path

# 이미지 파일 경로
BASE_DIR = Path(__file__).resolve().parent
BACKGROUND_FILE = BASE_DIR / "kangnam_campus_bg.png"
PROFESSOR_FILE = BASE_DIR / "professor_pixel.png"

# 화면 설정
WIDTH = 1100
HEIGHT = 720

PADDLE_W = 150
PADDLE_H = 18
BALL_SIZE = 72

pygame.init()

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("강남대학교 교수님 핑퐁")

clock = pygame.time.Clock()

# 폰트
try:
    font = pygame.font.SysFont("malgungothic", 24, bold=True)
    small_font = pygame.font.SysFont("malgungothic", 18)
    title_font = pygame.font.SysFont("malgungothic", 32, bold=True)
    level_font = pygame.font.SysFont("malgungothic", 48, bold=True)
except:
    font = pygame.font.Font(None, 30)
    small_font = pygame.font.Font(None, 24)
    title_font = pygame.font.Font(None, 40)
    level_font = pygame.font.Font(None, 55)

# 이미지 불러오기
try:
    background = pygame.image.load(
        str(BACKGROUND_FILE)
    ).convert()

    background = pygame.transform.scale(
        background, (WIDTH, HEIGHT)
    )

    professor = pygame.image.load(
        str(PROFESSOR_FILE)
    ).convert_alpha()

    professor = pygame.transform.smoothscale(
        professor, (BALL_SIZE, BALL_SIZE)
    )

except pygame.error as e:
    pygame.quit()
    raise SystemExit(f"이미지 파일 오류: {e}")


# 색상
WHITE = (255, 255, 255)
DARK = (20, 37, 54)
YELLOW = (255, 237, 156)
GOLD = (255, 200, 50)
ORANGE = (255, 140, 40)


# 게임 상태
score = 0
coins = 0
difficulty = 1

running = True
game_started = False
game_over = False

# 난이도 상승 안내 시간
level_up_until = 0

# 자동 시작 시간
start_time = pygame.time.get_ticks()

# 공 위치 및 속도
ball_x = WIDTH / 2
ball_y = HEIGHT / 2

ball_dx = random.choice([-4.0, 4.0])
ball_dy = 4.5

# 패들 위치
paddle_x = WIDTH / 2
paddle_y = HEIGHT - 55


def draw_text(text, font_type, color, x, y, center=False):
    image = font_type.render(text, True, color)
    rect = image.get_rect()

    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)

    screen.blit(image, rect)


def draw_message(title, detail):
    overlay = pygame.Surface(
        (WIDTH, HEIGHT), pygame.SRCALPHA
    )
    overlay.fill((0, 0, 0, 90))
    screen.blit(overlay, (0, 0))

    pygame.draw.rect(
        screen, DARK,
        (300, 275, 500, 150),
        border_radius=15
    )

    pygame.draw.rect(
        screen, WHITE,
        (300, 275, 500, 150),
        2, border_radius=15
    )

    draw_text(
        title, title_font, WHITE,
        WIDTH / 2, 325, center=True
    )

    draw_text(
        detail, small_font, YELLOW,
        WIDTH / 2, 375, center=True
    )


def draw_game():
    screen.blit(background, (0, 0))

    # 상단 점수판
    pygame.draw.rect(
        screen, DARK, (0, 0, WIDTH, 65)
    )

    draw_text(
        f"점수: {score}",
        font, WHITE, 22, 17
    )

    draw_text(
        f"코인: {coins}",
        font, GOLD, 180, 17
    )

    draw_text(
        f"난이도: {difficulty}단계",
        font, ORANGE, 340, 17
    )

    draw_text(
        "마우스 또는 ← → 키로 패들 이동",
        small_font, WHITE,
        WIDTH - 330, 22
    )

    # 패들
    paddle_rect = pygame.Rect(
        paddle_x - PADDLE_W / 2,
        paddle_y - PADDLE_H / 2,
        PADDLE_W,
        PADDLE_H
    )

    pygame.draw.rect(
        screen, (23, 61, 92),
        paddle_rect, border_radius=8
    )

    pygame.draw.rect(
        screen, WHITE,
        paddle_rect, 3, border_radius=8
    )

    # 교수님 공
    ball_rect = professor.get_rect(
        center=(int(ball_x), int(ball_y))
    )

    screen.blit(professor, ball_rect)

    # 시작 안내
    if not game_started and not game_over:
        draw_message(
            "강남대 교수님 핑퐁!",
            "잠시 후 게임이 자동으로 시작됩니다."
        )

    # 난이도 상승 안내
    if (
        game_started
        and not game_over
        and pygame.time.get_ticks() < level_up_until
    ):
        draw_text(
            "난이도 UP!",
            level_font,
            GOLD,
            WIDTH / 2,
            HEIGHT / 2 - 100,
            center=True
        )

        draw_text(
            f"{difficulty}단계 진입!",
            font,
            WHITE,
            WIDTH / 2,
            HEIGHT / 2 - 50,
            center=True
        )

    # 게임 오버
    if game_over:
        draw_message(
            f"게임 오버! 최종 점수: {score}",
            f"획득 코인: {coins} | R 키로 재시작"
        )


def move_paddle(x):
    global paddle_x

    paddle_x = max(
        PADDLE_W / 2,
        min(WIDTH - PADDLE_W / 2, x)
    )


def reset_game():
    global score, ball_x, ball_y
    global ball_dx, ball_dy
    global paddle_x, game_over, game_started
    global difficulty, level_up_until

    score = 0
    difficulty = 1

    # 코인은 유지
    ball_x = WIDTH / 2
    ball_y = HEIGHT / 2

    ball_dx = random.choice([-4.0, 4.0])
    ball_dy = 4.5

    paddle_x = WIDTH / 2

    game_over = False
    game_started = True
    level_up_until = 0


def update_game():
    global ball_x, ball_y
    global ball_dx, ball_dy
    global score, coins, game_over
    global difficulty, level_up_until

    if not game_started or game_over:
        return

    # 공 이동
    ball_x += ball_dx
    ball_y += ball_dy

    half = BALL_SIZE / 2

    # 좌우 벽 충돌
    if ball_x - half <= 0:
        ball_x = half
        ball_dx = abs(ball_dx)

    elif ball_x + half >= WIDTH:
        ball_x = WIDTH - half
        ball_dx = -abs(ball_dx)

    # 위쪽 벽 충돌
    if ball_y - half <= 65:
        ball_y = 65 + half
        ball_dy = abs(ball_dy)

    # 패들 충돌 판정
    paddle_left = paddle_x - PADDLE_W / 2
    paddle_right = paddle_x + PADDLE_W / 2

    if (
        ball_dy > 0
        and ball_y + half >= paddle_y - PADDLE_H / 2
        and ball_y - half <= paddle_y + PADDLE_H / 2
        and paddle_left <= ball_x <= paddle_right
    ):
        ball_y = paddle_y - PADDLE_H / 2 - half

        ball_dy = -abs(ball_dy)

        # 패들 위치에 따라 공 방향 변경
        offset = (
            ball_x - paddle_x
        ) / (PADDLE_W / 2)

        ball_dx += offset * 1.5

        # 점수 및 코인 증가
        score += 1
        coins += 1

        # 기본 속도 증가
        ball_dx *= 1.04
        ball_dy *= 1.04

        # 10점마다 난이도 상승
        if score % 10 == 0:

            difficulty += 1

            # 난이도 상승 시 공 속도 추가 증가
            ball_dx *= 1.12
            ball_dy *= 1.12

            # 난이도 UP 문구 표시 시간
            level_up_until = (
                pygame.time.get_ticks() + 1500
            )

        # 최대 속도 제한
        max_speed = 16

        current_speed = (
            ball_dx ** 2 + ball_dy ** 2
        ) ** 0.5

        if current_speed > max_speed:
            ball_dx = (
                ball_dx / current_speed * max_speed
            )

            ball_dy = (
                ball_dy / current_speed * max_speed
            )

    # 공이 아래로 떨어지면 게임 종료
    if ball_y - half > HEIGHT:
        game_over = True


# 게임 메인 루프
while running:

    clock.tick(60)

    # 1.5초 후 자동 시작
    if (
        not game_started
        and not game_over
        and pygame.time.get_ticks() - start_time >= 1500
    ):
        game_started = True

    # 이벤트 처리
    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        # 마우스 이동
        if event.type == pygame.MOUSEMOTION:
            if game_started and not game_over:
                move_paddle(event.pos[0])

        # 키보드
        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_LEFT:
                move_paddle(paddle_x - 40)

            elif event.key == pygame.K_RIGHT:
                move_paddle(paddle_x + 40)

            elif event.key == pygame.K_r:
                if game_over:
                    reset_game()

        # 마우스 클릭
        if event.type == pygame.MOUSEBUTTONDOWN:

            if game_over:
                button_rect = pygame.Rect(
                    WIDTH / 2 - 75,
                    445,
                    150,
                    45
                )

                if button_rect.collidepoint(event.pos):
                    reset_game()

    # 방향키 이동
    keys = pygame.key.get_pressed()

    if game_started and not game_over:

        if keys[pygame.K_LEFT]:
            move_paddle(paddle_x - 7)

        if keys[pygame.K_RIGHT]:
            move_paddle(paddle_x + 7)

    # 게임 업데이트
    update_game()

    # 화면 그리기
    draw_game()

    # 다시 시작 버튼
    if game_over:

        button_rect = pygame.Rect(
            WIDTH / 2 - 75,
            445,
            150,
            45
        )

        pygame.draw.rect(
            screen, (35, 110, 160),
            button_rect, border_radius=8
        )

        draw_text(
            "다시 시작",
            small_font, WHITE,
            WIDTH / 2, 467, center=True
        )

    pygame.display.flip()


pygame.quit()
sys.exit()
