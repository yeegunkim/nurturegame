# -*- coding: utf-8 -*-

import json
import math
import os
import random
from pathlib import Path
import pygame


# 메인 게임 화면 크기
W = 1100
H = 720

BASE_DIR = Path(__file__).resolve().parent

# src/mini_games/pingpong/pingpong.py -> src/career/professor_save.json
SAVE_PATH = BASE_DIR.parents[1] / "career" / "professor_save.json"

# 기본 게임머니 범위 (게임오버 때 지급, 직책 배율 적용)
BASE_MONEY_MIN = 10000
BASE_MONEY_MAX = 20000

# 점수(패들 히트) 1점당 보상, 레벨 상승 때 추가 보상 (둘 다 직책 배율 적용)
REWARD_PER_HIT = 500
LEVEL_UP_BONUS = 1000

# 위에서부터 먼저 일치하는 항목을 사용 (일본진출을 교수보다 먼저 검사)
RANK_MULTIPLIERS = [
    ("일본", 10000),
    ("교수", 1000),
    ("박사", 100),
    ("석사", 10),
]


def load_save():
    """저장 파일을 읽는다. 실패하면 None."""
    try:
        with open(SAVE_PATH, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def add_money(amount):
    """저장 파일의 돈과 누적상금을 올린다. 성공하면 True."""
    data = load_save()

    # 파일을 못 읽었으면 덮어쓰지 않는다
    if data is None:
        return False

    temp_path = SAVE_PATH.with_name(SAVE_PATH.name + ".tmp")

    try:
        data["돈"] = int(data.get("돈", 0)) + amount
        data["누적상금"] = int(data.get("누적상금", 0)) + amount

        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        os.replace(temp_path, SAVE_PATH)
        return True

    except (OSError, ValueError, TypeError):
        return False


def multiplier_for(rank):
    for keyword, multiplier in RANK_MULTIPLIERS:
        if keyword in rank:
            return multiplier
    return 1


# ----- 사운드 -----

SOUND_DIR = BASE_DIR / "sounds"

# 볼륨 (0.0 ~ 1.0)
BGM_VOL_STORY = 0.45
BGM_VOL_READY = 0.22   # 시작 대기 화면에서는 작게
BGM_VOL_PLAY = 0.50
SFX_VOLUMES = {
    "sfx_start": 0.70,
    "sfx_paddle": 0.90,
    "sfx_wall": 0.50,
    "sfx_coin": 0.45,
    "sfx_levelup": 0.70,
    "sfx_warning": 0.55,
    "sfx_miss": 0.80,
    "sfx_stamp": 0.90,
    "sfx_blip": 0.40,
}

MAX_BGM_TIER = 3  # 0~9점, 10~19점, 20~29점, 30점 이상


def tier_for_score(score):
    return min(MAX_BGM_TIER, score // 10)


class SoundManager:
    """BGM / 효과음 담당.

    - sounds/ 폴더의 sfx_*.wav, bgm_*.wav 를 읽는다. (make_sounds.py 로 생성)
    - 믹서가 없거나 파일이 없어도 게임은 소리 없이 정상 동작한다.
    - pygame.mixer.music 은 쓰지 않고 Sound 채널만 쓴다.
      (부모 게임의 음악을 건드리지 않기 위해, 들어올 때 잠깐 멈췄다가 나갈 때 재개)
    """

    def __init__(self):
        self.enabled = False
        self.muted = False
        self.sfx = {}
        self.bgm = {}
        self.bgm_name = None
        self.bgm_channel = None
        self.bgm_volume = BGM_VOL_PLAY
        self.timers = []  # [남은시간, 함수]

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            pygame.mixer.set_num_channels(
                max(16, pygame.mixer.get_num_channels())
            )
        except pygame.error:
            return

        if not SOUND_DIR.is_dir():
            print("[사운드] sounds 폴더가 없어 소리 없이 실행합니다. "
                  "make_sounds.py 를 먼저 실행하세요.")
            return

        for path in sorted(SOUND_DIR.glob("*.wav")):
            try:
                sound = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError):
                continue

            if path.stem.startswith("sfx_"):
                sound.set_volume(SFX_VOLUMES.get(path.stem, 0.7))
                self.sfx[path.stem] = sound
            elif path.stem.startswith("bgm_"):
                self.bgm[path.stem] = sound

        self.enabled = True

        try:
            pygame.mixer.music.pause()
        except pygame.error:
            pass

    # ----- 효과음 -----

    def play_sfx(self, name):
        if not self.enabled or self.muted:
            return

        sound = self.sfx.get(name)
        if sound:
            sound.play()

    def later(self, delay, func):
        """delay 초 뒤에 func() 실행. (update 에서 시간 계산)"""
        if self.enabled:
            self.timers.append([delay, func])

    def update(self, dt):
        if not self.timers:
            return

        due = []
        waiting = []

        for item in self.timers:
            item[0] -= dt
            (due if item[0] <= 0 else waiting).append(item)

        self.timers = waiting

        for _, func in due:
            func()

    # ----- BGM -----

    def _apply_bgm_volume(self):
        sound = self.bgm.get(self.bgm_name)
        if sound:
            sound.set_volume(0.0 if self.muted else self.bgm_volume)

    def play_bgm(self, name, volume=BGM_VOL_PLAY, fade_ms=400, loops=-1):
        """같은 곡이 이미 재생 중이면 볼륨만 바꾼다. 다른 곡이면 크로스페이드."""
        if not self.enabled:
            return

        sound = self.bgm.get(name)
        if sound is None:
            return

        playing = (
            self.bgm_channel is not None
            and self.bgm_channel.get_busy()
        )

        if name == self.bgm_name and playing:
            self.bgm_volume = volume
            self._apply_bgm_volume()
            return

        if playing:
            self.bgm_channel.fadeout(fade_ms)

        self.bgm_name = name
        self.bgm_volume = volume
        self._apply_bgm_volume()
        self.bgm_channel = sound.play(loops=loops, fade_ms=fade_ms)

    def stop_bgm(self, fade_ms=300):
        if not self.enabled:
            return

        if self.bgm_channel is not None and self.bgm_channel.get_busy():
            self.bgm_channel.fadeout(fade_ms)

        self.bgm_name = None

    def set_tier(self, tier, fade_ms=700):
        self.play_bgm(f"bgm_play_{tier}", BGM_VOL_PLAY, fade_ms)

    # ----- 기타 -----

    def toggle_mute(self):
        if not self.enabled:
            return

        self.muted = not self.muted
        self._apply_bgm_volume()

    def close(self):
        """미니게임을 나갈 때: 내 소리를 모두 끄고 부모 음악 재개."""
        if not self.enabled:
            return

        self.timers = []

        for sound in list(self.sfx.values()) + list(self.bgm.values()):
            sound.fadeout(200)

        self.bgm_name = None

        try:
            pygame.mixer.music.unpause()
        except pygame.error:
            pass

        self.enabled = False


class Game:

    def __init__(self, screen):
        self.screen = screen
        self.width, self.height = screen.get_size()

        self.font = pygame.font.SysFont("malgungothic", 23)
        self.small_font = pygame.font.SysFont("malgungothic", 17)
        self.title_font = pygame.font.SysFont("malgungothic", 42, bold=True)
        self.big_font = pygame.font.SysFont("malgungothic", 58, bold=True)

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
        self.intro_scene = -1
        self.intro_stamp_played = False

        # 스토리 BGM 시작
        self.audio = SoundManager()
        self.audio.play_bgm("bgm_story", BGM_VOL_STORY, fade_ms=300)

        self.coins = 0         # 이 미니게임에서 번 총금액(원)
        self.unsaved_money = 0  # 아직 저장하지 못한 금액
        self.save_failed = False

        self.load_rank()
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

    # ----- 직책 / 보상 -----

    def load_rank(self):
        data = load_save()
        self.save_failed = data is None
        self.rank = str((data or {}).get("직책", "학부생"))
        self.multiplier = multiplier_for(self.rank)

    def reward_per_hit(self):
        return REWARD_PER_HIT * self.multiplier

    def give_money(self, amount):
        self.coins += amount
        self.round_money += amount
        self.unsaved_money += amount
        self.save_money()

    def save_money(self):
        if self.unsaved_money <= 0:
            return

        if add_money(self.unsaved_money):
            self.unsaved_money = 0
            self.save_failed = False
        else:
            # 다음 보상 때 다시 시도
            self.save_failed = True

    def reset_round(self):
        self.score = 0
        self.level = 1
        self.round_money = 0
        self.base_bonus = 0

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
        self.save_money()
        self.load_rank()
        self.reset_round()
        self.state = "playing"

        # 이전 판에서 예약된 소리(실패 음악 등)가 새 판에 끼어들지 않게 비운다
        self.audio.timers = []
        self.audio.play_sfx("sfx_start")
        self.audio.set_tier(0, fade_ms=300)

        self.notice = "교수님의 과제 검사가 시작되었습니다!"
        self.notice_timer = 2.0

    def enter_ready(self):
        """스토리 -> 시작 대기. 스토리 BGM이 플레이 BGM으로 자연스럽게 넘어간다."""
        self.state = "ready"
        self.audio.play_bgm("bgm_play_0", BGM_VOL_READY, fade_ms=900)

    # ESC를 누르면 False를 반환하여 부모 게임으로 복귀
    def handle(self, event):

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                self.save_money()
                self.audio.close()
                return False

            if event.key == pygame.K_m:
                self.audio.toggle_mute()

            if self.state == "intro":
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.enter_ready()

            elif self.state == "ready":
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.start_game()

            elif self.state == "paused":
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.state = "playing"

            elif self.state == "gameover":
                if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                    self.start_game()

        elif event.type == pygame.MOUSEBUTTONDOWN:

            if event.button == 1:

                if self.state == "intro":
                    self.enter_ready()

                elif self.state in ("ready", "gameover"):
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

        self.audio.update(dt)

        if self.state == "intro":

            self.intro_time += dt

            # 대사가 바뀔 때 작은 소리 (2번째 대사는 F 도장과 같이 나오므로 제외)
            scene = min(4, int(self.intro_time / (self.intro_duration / 5)))

            if scene != self.intro_scene:
                self.intro_scene = scene

                if scene in (1, 3, 4):
                    self.audio.play_sfx("sfx_blip")

            # F 도장 애니메이션(5.6초)과 도장 소리 맞추기
            if not self.intro_stamp_played and self.intro_time > 5.6:
                self.intro_stamp_played = True
                self.audio.play_sfx("sfx_stamp")

            if self.intro_time >= self.intro_duration:
                self.enter_ready()

            return

        self.update_particles(dt)

        self.notice_timer = max(0, self.notice_timer - dt)
        self.level_flash = max(0, self.level_flash - dt)
        self.retry_popup_timer = max(0, self.retry_popup_timer - dt)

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
            self.add_particles(self.ball_x, self.ball_y, (130, 210, 255), 7)
            self.audio.play_sfx("sfx_wall")

        elif self.ball_x > self.width - radius:
            self.ball_x = self.width - radius
            self.ball_vx = -abs(self.ball_vx)
            self.add_particles(self.ball_x, self.ball_y, (130, 210, 255), 7)
            self.audio.play_sfx("sfx_wall")

        # 천장 충돌
        if self.ball_y < 70 + radius:
            self.ball_y = 70 + radius
            self.ball_vy = abs(self.ball_vy)
            self.add_particles(self.ball_x, self.ball_y, (255, 220, 120), 7)
            self.audio.play_sfx("sfx_wall")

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

            hit_position = max(-0.85, min(0.85, hit_position))

            speed = min(
                self.max_speed,
                math.hypot(self.ball_vx, self.ball_vy) * self.bounce_multiplier
            )

            self.ball_vx = hit_position * speed
            self.ball_vy = -math.sqrt(max(1, speed ** 2 - self.ball_vx ** 2))

            self.score += 1
            self.give_money(self.reward_per_hit())

            # 서류 패들: 종이 툭 + 동전
            self.audio.play_sfx("sfx_paddle")
            self.audio.play_sfx("sfx_coin")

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

            self.add_particles(self.ball_x, self.paddle.top, (255, 220, 80), 20)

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
                    math.hypot(self.ball_vx, self.ball_vy)
                    * self.level_multiplier
                )

                angle = math.atan2(self.ball_vy, self.ball_vx)

                self.ball_vx = math.cos(angle) * speed
                self.ball_vy = math.sin(angle) * speed

                self.level_flash = 1.3

                # 10점마다: 경고음 -> 레벨업음, BGM은 다음 단계로 크로스페이드
                self.audio.play_sfx("sfx_warning")
                self.audio.later(0.45, lambda: self.audio.play_sfx("sfx_levelup"))
                self.audio.set_tier(tier_for_score(self.score))

                # 레벨업 보너스
                level_bonus = LEVEL_UP_BONUS * self.multiplier
                self.give_money(level_bonus)

                self.notice = (
                    f"재제출 압박 증가! 난이도 {self.level} "
                    f"(보너스 +{level_bonus:,}원)"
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

            # 놓침 -> F 도장 쾅 -> 코믹한 실패 음악
            self.audio.stop_bgm(250)
            self.audio.play_sfx("sfx_miss")
            self.audio.later(0.55, lambda: self.audio.play_sfx("sfx_stamp"))
            self.audio.later(
                1.1,
                lambda: self.audio.play_bgm(
                    "bgm_gameover", BGM_VOL_PLAY, fade_ms=0, loops=0
                )
            )

            # 기본 게임머니 (한 판에 한 번)
            self.base_bonus = random.randint(
                BASE_MONEY_MIN, BASE_MONEY_MAX
            ) * self.multiplier
            self.give_money(self.base_bonus)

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
                    for wy in range(self.height - 310, self.height - 40, 48):
                        pygame.draw.rect(
                            self.screen,
                            (105, 140, 165),
                            (wx, wy, 13, 18)
                        )

        pygame.draw.rect(self.screen, (8, 14, 27), (0, 0, self.width, 58))

        pygame.draw.line(
            self.screen,
            (100, 120, 145),
            (0, 58),
            (self.width, 58),
            2
        )

    def draw_paddle(self):

        r = self.paddle

        pygame.draw.rect(self.screen, (0, 0, 0), r.move(0, 4), border_radius=6)
        pygame.draw.rect(self.screen, (248, 245, 226), r, border_radius=6)
        pygame.draw.rect(self.screen, (170, 165, 145), r, 2, border_radius=6)

        pygame.draw.line(
            self.screen,
            (190, 185, 165),
            (r.x + 10, r.y + 7),
            (r.right - 10, r.y + 7),
            2
        )

        stamp = pygame.Rect(r.right - 43, r.y + 4, 34, 19)

        pygame.draw.rect(
            self.screen,
            (190, 45, 48),
            stamp,
            2,
            border_radius=3
        )

        stamp_text = self.small_font.render("A+", True, (190, 45, 48))

        self.screen.blit(
            stamp_text,
            stamp_text.get_rect(center=stamp.center)
        )

        label = pygame.font.SysFont(
            "malgungothic",
            13,
            bold=True
        ).render("과제 재제출 서류", True, (65, 65, 65))

        self.screen.blit(label, (r.x + 10, r.y + 9))

    def draw_ball(self):

        if self.professor:

            character = pygame.transform.scale(self.professor, (58, 58))

            rect = character.get_rect(
                center=(int(self.ball_x), int(self.ball_y))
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
            f"점수 {self.score}", True, (255, 255, 255)
        )

        level = self.font.render(
            f"난이도 {self.level}", True, (255, 220, 125)
        )

        coin = self.font.render(
            f"획득: {self.coins:,}원", True, (255, 220, 65)
        )

        self.screen.blit(score, (22, 7))

        self.screen.blit(level, (self.width - level.get_width() - 24, 8))
        self.screen.blit(coin, (self.width - coin.get_width() - 24, 34))

        help_text = self.small_font.render(
            "← → 또는 마우스로 이동   |   M 소리 끄기   |   ESC 방으로 돌아가기",
            True,
            (200, 210, 225)
        )

        self.screen.blit(
            help_text,
            help_text.get_rect(center=(self.width // 2, 30))
        )

        rank_text = self.small_font.render(
            f"직책: {self.rank} (보상 x{self.multiplier:,})",
            True,
            (220, 230, 245)
        )

        self.screen.blit(rank_text, (22, 66))

        if self.audio.muted:

            mute = self.small_font.render(
                "소리 꺼짐 (M)", True, (255, 170, 120)
            )

            self.screen.blit(mute, (self.width - mute.get_width() - 24, 62))

        if self.save_failed:

            error = self.small_font.render(
                "저장 파일 연동 실패", True, (255, 100, 100)
            )

            self.screen.blit(error, (22, 90))

    def draw_retry_popup(self):

        if self.retry_popup_timer <= 0:
            return

        duration = 1.05
        progress = self.retry_popup_timer / duration
        scale = 1.0 + (1.0 - progress) * 0.38
        font_size = int(54 * scale)

        popup_font = pygame.font.SysFont(
            "malgungothic", font_size, bold=True
        )

        text = self.retry_popup_text

        main = popup_font.render(text, True, self.retry_popup_color)

        max_width = self.width - 90

        if main.get_width() > max_width:

            fit_size = max(
                28,
                int(font_size * max_width / main.get_width())
            )

            popup_font = pygame.font.SysFont(
                "malgungothic", fit_size, bold=True
            )

            main = popup_font.render(text, True, self.retry_popup_color)

        outline = popup_font.render(text, True, (255, 235, 120))
        shadow = popup_font.render(text, True, (15, 10, 20))

        center = (self.width // 2, self.height // 2 - 38)

        self.screen.blit(
            shadow,
            shadow.get_rect(center=(center[0] + 5, center[1] + 7))
        )

        outline_rect = outline.get_rect(center=center)

        for dx, dy in [
            (-3, 0), (3, 0), (0, -3), (0, 3),
            (-2, -2), (2, 2), (-2, 2), (2, -2)
        ]:
            self.screen.blit(outline, outline_rect.move(dx, dy))

        self.screen.blit(main, main.get_rect(center=center))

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

        scene = min(4, int(self.intro_time / (self.intro_duration / 5)))

        title, message = self.intro_lines[scene]

        desk = pygame.Rect(80, self.height - 205, self.width - 160, 115)

        pygame.draw.rect(self.screen, (83, 57, 47), desk, border_radius=10)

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

                stamp_progress = min(1.0, (self.intro_time - 5.6) / 0.75)

                stamp_scale = 0.45 + 0.55 * stamp_progress

                stamp_w = max(1, int(82 * stamp_scale))
                stamp_h = max(1, int(62 * stamp_scale))

                stamp_surface = pygame.Surface(
                    (stamp_w, stamp_h),
                    pygame.SRCALPHA
                )

                stamp_border = pygame.Rect(2, 2, stamp_w - 4, stamp_h - 4)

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

                f_text = f_font.render("F", True, (195, 25, 35))

                stamp_surface.blit(
                    f_text,
                    f_text.get_rect(
                        center=(stamp_w // 2, stamp_h // 2 - 5)
                    )
                )

                rotated_stamp = pygame.transform.rotate(stamp_surface, -12)

                rotated_stamp.set_alpha(
                    int(255 * min(1.0, stamp_progress * 1.4))
                )

                self.screen.blit(
                    rotated_stamp,
                    rotated_stamp.get_rect(center=paper.center)
                )

        if self.professor:

            prof = pygame.transform.scale(self.professor, (110, 110))

            self.screen.blit(prof, (self.width - 245, self.height - 390))

        panel = pygame.Rect(55, self.height - 125, self.width - 110, 100)

        pygame.draw.rect(self.screen, (7, 12, 25), panel, border_radius=10)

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

        body = self.small_font.render(message, True, (245, 245, 245))

        self.screen.blit(heading, (panel.x + 22, panel.y + 10))
        self.screen.blit(body, (panel.x + 24, panel.y + 62))

        hint = self.small_font.render(
            "SPACE 또는 클릭: 스토리 건너뛰기   |   ESC: 방으로 돌아가기",
            True,
            (230, 230, 240)
        )

        self.screen.blit(hint, (self.width - hint.get_width() - 20, 72))

        progress = min(1, self.intro_time / self.intro_duration)

        pygame.draw.rect(
            self.screen,
            (75, 80, 95),
            (55, self.height - 14, self.width - 110, 6)
        )

        pygame.draw.rect(
            self.screen,
            (245, 80, 80),
            (55, self.height - 14, int((self.width - 110) * progress), 6)
        )

    def draw_center_message(self, title, subtitle, color=(255, 255, 255)):

        shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))

        main = self.big_font.render(title, True, color)
        sub = self.font.render(subtitle, True, (240, 240, 245))

        self.screen.blit(
            main,
            main.get_rect(center=(self.width // 2, self.height // 2 - 42))
        )

        self.screen.blit(
            sub,
            sub.get_rect(center=(self.width // 2, self.height // 2 + 28))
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

            notice = self.font.render(self.notice, True, (255, 205, 115))

            self.screen.blit(
                notice,
                notice.get_rect(center=(self.width // 2, 88))
            )

        if self.state == "playing":
            self.draw_retry_popup()

        if self.level_flash > 0:

            flash = pygame.Surface(
                (self.width, self.height),
                pygame.SRCALPHA
            )

            flash.fill((255, 35, 35, int(75 * self.level_flash / 1.3)))

            self.screen.blit(flash, (0, 0))

            warning = self.title_font.render(
                "재제출 압박 증가!", True, (255, 235, 235)
            )

            self.screen.blit(
                warning,
                warning.get_rect(center=(self.width // 2, 190))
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
                f"최종 점수: {self.score}점", True, (255, 230, 160)
            )

            coin_result = self.font.render(
                f"이번 판: {self.round_money:,}원 "
                f"(기본 {self.base_bonus:,}원 포함)",
                True,
                (255, 220, 65)
            )

            quote = self.small_font.render(
                '"다음 학기에 다시 봅시다."', True, (240, 240, 245)
            )

            retry = self.small_font.render(
                "R 또는 SPACE: 다시 도전", True, (220, 225, 235)
            )

            for surface, offset in (
                (result, 75),
                (coin_result, 115),
                (quote, 155),
                (retry, 195)
            ):
                self.screen.blit(
                    surface,
                    surface.get_rect(
                        center=(self.width // 2, self.height // 2 + offset)
                    )
                )
