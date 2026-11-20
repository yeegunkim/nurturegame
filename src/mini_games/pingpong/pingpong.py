
# -*- coding: utf-8 -*-

import math
import random
from pathlib import Path
import pygame


# 메인 게임 화면 크기
W = 1100
H = 720

BASE_DIR = Path(__file__).resolve().parent


class Game:

    def __init__(self, screen):
        self.screen = screen
        self.width, self.height = screen.get_size()

        self.font = pygame.font.SysFont("malgungothic", 23)
        self.small_font = pygame.font.SysFont("malgungothic", 17)
        self.title_font = pygame.font.SysFont(
            "malgungothic", 42, bold=True
        )
        self.big_font = pygame.font.SysFont(
            "malgungothic", 58, bold=True
        )

        self.professor = self.load_image("professor_pixel.png")
        self.background = self.load_image(
            "kangnam_campus_bg.png",
            (self.width, self.height)
        )

        self.intro_lines = [
            ("과제 제출 완료!", "드디어 과제를 끝냈다. 이제 쉴 수 있겠지?"),
            ("교수님의 검토 중...", "교수님이 과제를 확인하고 있습니다."),
            ("형식이 틀렸네.", "파일 형식이 잘못되었네. 다시 제출하세요!"),
            ("참고문헌 다시!", "참고문헌 양식을 다시 확인하세요!"),
            ("내용이 부족하네.", "재제출 지옥이 시작되었습니다!")
        ]

        self.intro_time = 0.0
        self.intro_duration = 14.0
        self.state = "intro"

        self.coins = 0

        self.reset_round()

    def load_image(self, filename, size=None):
        path = BASE_DIR / filename

        if not path.is_file():
            return None

        try:
            image = pygame.image.load(str(path)).convert_alpha()

            if size:
                image = pygame.transform.smoothscale(image, size)

            return image

        except (pygame.error, OSError):
            return None

    def reset_round(self):
        self.score = 0
        self.level = 1

        self.paddle = pygame.Rect(
            self.width // 2 - 95,
            self.height - 82,
            190,
            28
        )

        self.ball_x = self.width / 2
        self.ball_y = self.height - 145

        self.ball_vx = random.choice([-1, 1]) * 180.0
        self.ball_vy = -300.0

        self.bounce_multiplier = 1.025
        self.level_multiplier = 1.18
        self.max_speed = 680.0

        self.notice = ""
        self.notice_timer = 0.0

        self.level_flash = 0.0
        self.particles = []

        self.retry_popup_timer = 0.0
        self.retry_popup_text = "과제 제출 다시!"
        self.retry_popup_color = (255, 55, 55)

    def start_game(self):
        self.reset_round()
        self.state = "playing"

        self.notice = "교수님의 과제 검사가 시작되었습니다!"
        self.notice_timer = 2.0

    # ESC를 누르면 False를 반환하여 부모 게임으로 복귀
    def handle(self, event):

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                return False

            if self.state == "intro":

                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.state = "ready"

            elif self.state == "ready":

                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.start_game()

            elif self.state == "playing":

                pass

            elif self.state == "paused":

                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.state = "playing"

            elif self.state == "gameover":

                if event.key in (
                    pygame.K_r,
                    pygame.K_SPACE,
                    pygame.K_RETURN
                ):
                    self.start_game()

        elif event.type == pygame.MOUSEBUTTONDOWN:

            if event.button == 1:

                if self.state == "intro":
                    self.state = "ready"

                elif self.state == "ready":
                    self.start_game()

                elif self.state == "gameover":
                    self.start_game()

                elif self.state == "paused":
                    self.state = "playing"

        elif event.type == pygame.MOUSEMOTION:

            if self.state in ("ready", "playing"):
                self.paddle.centerx = event.pos[0]
                self.paddle.clamp_ip(self.screen.get_rect())

        return True

    def add_particles(self, x, y, color, count=12):

        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(45, 170)

            self.particles.append([
                float(x),
                float(y),
                math.cos(angle) * speed,
                math.sin(angle) * speed,
                random.uniform(0.25, 0.65),
                color
            ])

    def update_particles(self, dt):

        remaining = []

        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 150 * dt
            p[4] -= dt

            if p[4] > 0:
                remaining.append(p)

        self.particles = remaining

    def update(self, dt):

        dt = min(max(dt, 0), 0.04)

        if self.state == "intro":

            self.intro_time += dt

            if self.intro_time >= self.intro_duration:
                self.state = "ready"

            return

        self.update_particles(dt)

        self.notice_timer = max(0, self.notice_timer - dt)
        self.level_flash = max(0, self.level_flash - dt)
        self.retry_popup_timer = max(
            0, self.retry_popup_timer - dt
        )

        if self.state != "playing":
            return

        keys = pygame.key.get_pressed()
        move_speed = 700

        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.paddle.x -= int(move_speed * dt)

        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.paddle.x += int(move_speed * dt)

        self.paddle.clamp_ip(self.screen.get_rect())

        self.ball_x += self.ball_vx * dt
        self.ball_y += self.ball_vy * dt

        radius = 25

        # 좌우 벽 충돌
        if self.ball_x < radius:

            self.ball_x = radius
            self.ball_vx = abs(self.ball_vx)

            self.add_particles(
                self.ball_x,
                self.ball_y,
                (130, 210, 255),
                7
            )

        elif self.ball_x > self.width - radius:

            self.ball_x = self.width - radius
            self.ball_vx = -abs(self.ball_vx)

            self.add_particles(
                self.ball_x,
                self.ball_y,
                (130, 210, 255),
                7
            )

        # 천장 충돌
        if self.ball_y < 70 + radius:

            self.ball_y = 70 + radius
            self.ball_vy = abs(self.ball_vy)

            self.add_particles(
                self.ball_x,
                self.ball_y,
                (255, 220, 120),
                7
            )

        ball_rect = pygame.Rect(
            int(self.ball_x - radius),
            int(self.ball_y - radius),
            radius * 2,
            radius * 2
        )

        # 서류 패들과 충돌
        if self.ball_vy > 0 and ball_rect.colliderect(self.paddle):

            self.ball_y = self.paddle.top - radius - 1

            hit_position = (
                self.ball_x - self.paddle.centerx
            ) / (self.paddle.width / 2)

            hit_position = max(
                -0.85,
                min(0.85, hit_position)
            )

            speed = min(
                self.max_speed,
                math.hypot(
                    self.ball_vx,
                    self.ball_vy
                ) * self.bounce_multiplier
            )

            self.ball_vx = hit_position * speed

            self.ball_vy = -math.sqrt(
                max(1, speed ** 2 - self.ball_vx ** 2)
            )

            self.score += 1
            self.coins += 1

            retry_messages = [
                "과제 제출 다시!",
                "참고문헌이 빠졌습니다!",
                "글자 크기부터 수정하세요!",
                "이게 최선인가요?",
                "표지가 마음에 안 드네요!",
                "내용이 너무 부족합니다!",
                "다시 작성해서 제출하세요!",
                "교수님: 아직 멀었어요!",
                "수정 사항이 너무 많습니다!",
                "이번에도 재제출입니다!",
                "오타가 너무 많습니다!",
                "결론을 다시 작성하세요!",
                "파일 이름부터 확인하세요!",
                "점수는 아직 줄 수 없겠네요!"
            ]

            self.retry_popup_text = random.choice(retry_messages)

            self.retry_popup_color = random.choice([
                (255, 55, 55),
                (255, 125, 35),
                (255, 70, 150),
                (190, 100, 255),
                (255, 205, 45)
            ])

            self.retry_popup_timer = 1.05

            self.add_particles(
                self.ball_x,
                self.paddle.top,
                (255, 220, 80),
                20
            )

            self.notice = random.choice([
                "형식이 틀렸네!",
                "참고문헌 다시!",
                "내용이 부족하네!",
                "수정 후 재제출하세요!",
                "오타를 확인하세요!",
                "표지부터 다시 만드세요!"
            ])

            self.notice_timer = 1.0

            # 10점마다 난이도 상승
            new_level = self.score // 10 + 1

            if new_level > self.level:

                self.level = new_level

                speed = min(
                    self.max_speed,
                    math.hypot(
                        self.ball_vx,
                        self.ball_vy
                    ) * self.level_multiplier
                )

                angle = math.atan2(
                    self.ball_vy,
                    self.ball_vx
                )

                self.ball_vx = math.cos(angle) * speed
                self.ball_vy = math.sin(angle) * speed

                self.level_flash = 1.3

                self.notice = (
                    f"재제출 압박 증가! 난이도 {self.level}"
                )

                self.notice_timer = 2.0

                self.add_particles(
                    self.width / 2,
                    self.height / 2,
                    (255, 65, 65),
                    40
                )

        # 게임오버
        if self.ball_y - radius > self.height:

            self.state = "gameover"

            self.add_particles(
                self.ball_x,
                self.height - 20,
                (255, 65, 65),
                30
            )

    def draw_background(self):

        if self.background:

            self.screen.blit(self.background, (0, 0))

            shade = pygame.Surface(
                (self.width, self.height),
                pygame.SRCALPHA
            )

            shade.fill((8, 15, 30, 105))
            self.screen.blit(shade, (0, 0))

        else:

            self.screen.fill((20, 32, 53))

            pygame.draw.rect(
                self.screen,
                (35, 53, 76),
                (0, self.height - 230, self.width, 230)
            )

            for x in range(30, self.width, 190):

                pygame.draw.rect(
                    self.screen,
                    (43, 65, 91),
                    (x, self.height - 340, 145, 340)
                )

                for wx in range(x + 20, x + 130, 35):

                    for wy in range(
                        self.height - 310,
                        self.height - 40,
                        48
                    ):

                        pygame.draw.rect(
                            self.screen,
                            (105, 140, 165),
                            (wx, wy, 13, 18)
                        )

        pygame.draw.rect(
            self.screen,
            (8, 14, 27),
            (0, 0, self.width, 58)
        )

        pygame.draw.line(
            self.screen,
            (100, 120, 145),
            (0, 58),
            (self.width, 58),
            2
        )

    def draw_paddle(self):

        r = self.paddle

        pygame.draw.rect(
            self.screen,
            (0, 0, 0),
            r.move(0, 4),
            border_radius=6
        )

        pygame.draw.rect(
            self.screen,
            (248, 245, 226),
            r,
            border_radius=6
        )

        pygame.draw.rect(
            self.screen,
            (170, 165, 145),
            r,
            2,
            border_radius=6
        )

        pygame.draw.line(
            self.screen,
            (190, 185, 165),
            (r.x + 10, r.y + 7),
            (r.right - 10, r.y + 7),
            2
        )

        stamp = pygame.Rect(
            r.right - 43,
            r.y + 4,
            34,
            19
        )

        pygame.draw.rect(
            self.screen,
            (190, 45, 48),
            stamp,
            2,
            border_radius=3
        )

        stamp_text = self.small_font.render(
            "A+",
            True,
            (190, 45, 48)
        )

        self.screen.blit(
            stamp_text,
            stamp_text.get_rect(center=stamp.center)
        )

        label = pygame.font.SysFont(
            "malgungothic",
            13,
            bold=True
        ).render(
            "과제 재제출 서류",
            True,
            (65, 65, 65)
        )

        self.screen.blit(
            label,
            (r.x + 10, r.y + 9)
        )

    def draw_ball(self):

        if self.professor:

            character = pygame.transform.scale(
                self.professor,
                (58, 58)
            )

            rect = character.get_rect(
                center=(
                    int(self.ball_x),
                    int(self.ball_y)
                )
            )

            self.screen.blit(character, rect)

        else:

            pygame.draw.circle(
                self.screen,
                (255, 220, 100),
                (int(self.ball_x), int(self.ball_y)),
                25
            )

    def draw_particles(self):

        for x, y, vx, vy, life, color in self.particles:

            pygame.draw.circle(
                self.screen,
                color,
                (int(x), int(y)),
                max(1, int(4 * life))
            )

    def draw_hud(self):

        score = self.title_font.render(
            f"점수 {self.score}",
            True,
            (255, 255, 255)
        )

        level = self.font.render(
            f"난이도 {self.level}",
            True,
            (255, 220, 125)
        )

        coin = self.font.render(
            f"코인: {self.coins}",
            True,
            (255, 220, 65)
        )

        self.screen.blit(score, (22, 7))

        self.screen.blit(
            level,
            (self.width - level.get_width() - 24, 8)
        )

        self.screen.blit(
            coin,
            (self.width - coin.get_width() - 24, 34)
        )

        help_text = self.small_font.render(
            "← → 또는 마우스로 이동   |   ESC 방으로 돌아가기",
            True,
            (200, 210, 225)
        )

        self.screen.blit(
            help_text,
            help_text.get_rect(
                center=(self.width // 2, 30)
            )
        )

    def draw_retry_popup(self):

        if self.retry_popup_timer <= 0:
            return

        duration = 1.05
        progress = self.retry_popup_timer / duration
        scale = 1.0 + (1.0 - progress) * 0.38
        font_size = int(54 * scale)

        popup_font = pygame.font.SysFont(
            "malgungothic",
            font_size,
            bold=True
        )

        text = self.retry_popup_text

        main = popup_font.render(
            text,
            True,
            self.retry_popup_color
        )

        max_width = self.width - 90

        if main.get_width() > max_width:

            fit_size = max(
                28,
                int(font_size * max_width / main.get_width())
            )

            popup_font = pygame.font.SysFont(
                "malgungothic",
                fit_size,
                bold=True
            )

            main = popup_font.render(
                text,
                True,
                self.retry_popup_color
            )

        outline = popup_font.render(
            text,
            True,
            (255, 235, 120)
        )

        shadow = popup_font.render(
            text,
            True,
            (15, 10, 20)
        )

        center = (
            self.width // 2,
            self.height // 2 - 38
        )

        self.screen.blit(
            shadow,
            shadow.get_rect(
                center=(center[0] + 5, center[1] + 7)
            )
        )

        outline_rect = outline.get_rect(center=center)

        for dx, dy in [
            (-3, 0), (3, 0), (0, -3), (0, 3),
            (-2, -2), (2, 2), (-2, 2), (2, -2)
        ]:

            self.screen.blit(
                outline,
                outline_rect.move(dx, dy)
            )

        self.screen.blit(
            main,
            main.get_rect(center=center)
        )

        sparkle_colors = [
            (255, 230, 80),
            (255, 120, 120),
            (255, 255, 255)
        ]

        for i in range(10):

            angle = i * math.tau / 10

            x = center[0] + math.cos(angle) * 285
            y = center[1] + math.sin(angle) * 78

            pygame.draw.circle(
                self.screen,
                sparkle_colors[i % len(sparkle_colors)],
                (int(x), int(y)),
                3 + (i % 2)
            )

    def draw_intro(self):

        self.draw_background()

        scene = min(
            4,
            int(self.intro_time / (self.intro_duration / 5))
        )

        title, message = self.intro_lines[scene]

        desk = pygame.Rect(
            80,
            self.height - 205,
            self.width - 160,
            115
        )

        pygame.draw.rect(
            self.screen,
            (83, 57, 47),
            desk,
            border_radius=10
        )

        # 과제 서류
        for i in range(4):

            paper = pygame.Rect(
                180 + i * 75,
                self.height - 285 - i * 8,
                250,
                115
            )

            pygame.draw.rect(
                self.screen,
                (0, 0, 0),
                paper.move(4, 5),
                border_radius=4
            )

            pygame.draw.rect(
                self.screen,
                (247, 244, 228),
                paper,
                border_radius=4
            )

            for j in range(3):

                pygame.draw.line(
                    self.screen,
                    (170, 175, 180),
                    (paper.x + 18, paper.y + 32 + j * 20),
                    (paper.right - 18, paper.y + 32 + j * 20),
                    2
                )

            # F 도장 애니메이션
            if i == 3 and self.intro_time > 5.6:

                stamp_progress = min(
                    1.0,
                    (self.intro_time - 5.6) / 0.75
                )

                stamp_scale = 0.45 + 0.55 * stamp_progress

                stamp_w = max(1, int(82 * stamp_scale))
                stamp_h = max(1, int(62 * stamp_scale))

                stamp_surface = pygame.Surface(
                    (stamp_w, stamp_h),
                    pygame.SRCALPHA
                )

                stamp_border = pygame.Rect(
                    2,
                    2,
                    stamp_w - 4,
                    stamp_h - 4
                )

                pygame.draw.rect(
                    stamp_surface,
                    (195, 25, 35, 225),
                    stamp_border,
                    4,
                    border_radius=5
                )

                f_font = pygame.font.SysFont(
                    "malgungothic",
                    max(20, int(42 * stamp_scale)),
                    bold=True
                )

                f_text = f_font.render(
                    "F",
                    True,
                    (195, 25, 35)
                )

                stamp_surface.blit(
                    f_text,
                    f_text.get_rect(
                        center=(
                            stamp_w // 2,
                            stamp_h // 2 - 5
                        )
                    )
                )

                rotated_stamp = pygame.transform.rotate(
                    stamp_surface,
                    -12
                )

                rotated_stamp.set_alpha(
                    int(255 * min(1.0, stamp_progress * 1.4))
                )

                self.screen.blit(
                    rotated_stamp,
                    rotated_stamp.get_rect(center=paper.center)
                )

        if self.professor:

            prof = pygame.transform.scale(
                self.professor,
                (110, 110)
            )

            self.screen.blit(
                prof,
                (self.width - 245, self.height - 390)
            )

        panel = pygame.Rect(
            55,
            self.height - 125,
            self.width - 110,
            100
        )

        pygame.draw.rect(
            self.screen,
            (7, 12, 25),
            panel,
            border_radius=10
        )

        pygame.draw.rect(
            self.screen,
            (220, 225, 235),
            panel,
            2,
            border_radius=10
        )

        heading = self.title_font.render(
            title,
            True,
            (255, 105, 105) if scene >= 2 else (255, 220, 130)
        )

        body = self.small_font.render(
            message,
            True,
            (245, 245, 245)
        )

        self.screen.blit(
            heading,
            (panel.x + 22, panel.y + 10)
        )

        self.screen.blit(
            body,
            (panel.x + 24, panel.y + 62)
        )

        hint = self.small_font.render(
            "SPACE 또는 클릭: 스토리 건너뛰기   |   ESC: 방으로 돌아가기",
            True,
            (230, 230, 240)
        )

        self.screen.blit(
            hint,
            (self.width - hint.get_width() - 20, 72)
        )

        progress = min(
            1,
            self.intro_time / self.intro_duration
        )

        pygame.draw.rect(
            self.screen,
            (75, 80, 95),
            (55, self.height - 14, self.width - 110, 6)
        )

        pygame.draw.rect(
            self.screen,
            (245, 80, 80),
            (
                55,
                self.height - 14,
                int((self.width - 110) * progress),
                6
            )
        )

    def draw_center_message(
        self,
        title,
        subtitle,
        color=(255, 255, 255)
    ):

        shade = pygame.Surface(
            (self.width, self.height),
            pygame.SRCALPHA
        )

        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))

        main = self.big_font.render(
            title,
            True,
            color
        )

        sub = self.font.render(
            subtitle,
            True,
            (240, 240, 245)
        )

        self.screen.blit(
            main,
            main.get_rect(
                center=(self.width // 2, self.height // 2 - 42)
            )
        )

        self.screen.blit(
            sub,
            sub.get_rect(
                center=(self.width // 2, self.height // 2 + 28)
            )
        )

    def draw(self):

        if self.state == "intro":
            self.draw_intro()
            return

        self.draw_background()
        self.draw_hud()
        self.draw_paddle()
        self.draw_ball()
        self.draw_particles()

        if self.notice_timer > 0 and self.state == "playing":

            notice = self.font.render(
                self.notice,
                True,
                (255, 205, 115)
            )

            self.screen.blit(
                notice,
                notice.get_rect(
                    center=(self.width // 2, 88)
                )
            )

        if self.state == "playing":
            self.draw_retry_popup()

        if self.level_flash > 0:

            flash = pygame.Surface(
                (self.width, self.height),
                pygame.SRCALPHA
            )

            flash.fill(
                (255, 35, 35, int(75 * self.level_flash / 1.3))
            )

            self.screen.blit(flash, (0, 0))

            warning = self.title_font.render(
                "재제출 압박 증가!",
                True,
                (255, 235, 235)
            )

            self.screen.blit(
                warning,
                warning.get_rect(
                    center=(self.width // 2, 190)
                )
            )

        if self.state == "ready":

            self.draw_center_message(
                "재제출 지옥",
                "SPACE 또는 마우스 클릭으로 시작"
            )

        elif self.state == "paused":

            self.draw_center_message(
                "일시정지",
                "SPACE를 눌러 계속하기"
            )

        elif self.state == "gameover":

            self.draw_center_message(
                "GAME OVER",
                "F 확정, 재수강 신청 완료",
                (255, 85, 85)
            )

            result = self.font.render(
                f"최종 점수: {self.score}점",
                True,
                (255, 230, 160)
            )

            coin_result = self.font.render(
                f"획득 코인: {self.coins}개",
                True,
                (255, 220, 65)
            )

            quote = self.small_font.render(
                '"다음 학기에 다시 봅시다."',
                True,
                (240, 240, 245)
            )

            retry = self.small_font.render(
                "R 또는 SPACE: 다시 도전",
                True,
                (220, 225, 235)
            )

            self.screen.blit(
                result,
                result.get_rect(
                    center=(
                        self.width // 2,
                        self.height // 2 + 75
                    )
                )
            )

            self.screen.blit(
                coin_result,
                coin_result.get_rect(
                    center=(
                        self.width // 2,
                        self.height // 2 + 115
                    )
                )
            )

            self.screen.blit(
                quote,
                quote.get_rect(
                    center=(
                        self.width // 2,
                        self.height // 2 + 155
                    )
                )
            )

            self.screen.blit(
                retry,
                retry.get_rect(
                    center=(
                        self.width // 2,
                        self.height // 2 + 195
                    )
                )
            )
