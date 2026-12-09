import json
import math
import os
import random
from pathlib import Path
import pygame
W = 1100
H = 720
BASE_DIR = Path(__file__).resolve().parent
SAVE_PATH = BASE_DIR.parents[1] / 'career' / 'professor_save.json'
BASE_MONEY_MIN = 10000
BASE_MONEY_MAX = 20000
REWARD_PER_HIT = 500
LEVEL_UP_BONUS = 1000
RANK_MULTIPLIERS = [('일본', 10000), ('교수', 1000), ('박사', 100), ('석사', 10)]
def load_save():
    try:
        with open(SAVE_PATH, 'r', encoding='utf-8-sig') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None
def add_money(amount):
    data = load_save()
    if data is None:
        return False
    temp_path = SAVE_PATH.with_name(SAVE_PATH.name + '.tmp')
    try:
        data['돈'] = int(data.get('돈', 0)) + amount
        data['누적상금'] = int(data.get('누적상금', 0)) + amount
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp_path, SAVE_PATH)
        return True
    except (OSError, ValueError, TypeError):
        return False
def multiplier_for(job):
    for keyword, rank_rate in RANK_MULTIPLIERS:
        if keyword in job:
            return rank_rate
    return 1
SOUND_DIR = BASE_DIR / 'sounds'
BGM_VOL_STORY = 0.45
BGM_VOL_READY = 0.22
BGM_VOL_PLAY = 0.5
SFX_VOLUMES = {'sfx_start': 0.7, 'sfx_paddle': 0.9, 'sfx_wall': 0.5, 'sfx_coin': 0.45, 'sfx_levelup': 0.7, 'sfx_warning': 0.55, 'sfx_miss': 0.8, 'sfx_stamp': 0.9, 'sfx_blip': 0.4}
MAX_BGM_TIER = 3
def tier_for_score(score):
    return min(MAX_BGM_TIER, score // 10)
class SoundManager:
    def __init__(self):
        self.enabled = False
        self.muted = False
        self.sfx = {}
        self.bgm = {}
        self.bgm_name = None
        self.bgm_channel = None
        self.bgm_volume = BGM_VOL_PLAY
        self.timers = []
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 1, 512)
            pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
        except pygame.error:
            return
        if not SOUND_DIR.is_dir():
            print('[사운드] sounds 폴더가 없어 소리 없이 실행합니다. make_sounds.py 를 먼저 실행하세요.')
            return
        for path in sorted(SOUND_DIR.glob('*.wav')):
            try:
                sound = pygame.mixer.Sound(str(path))
            except (pygame.error, OSError):
                continue
            if path.stem.startswith('sfx_'):
                sound.set_volume(SFX_VOLUMES.get(path.stem, 0.7))
                self.sfx[path.stem] = sound
            elif path.stem.startswith('bgm_'):
                self.bgm[path.stem] = sound
        self.enabled = True
        try:
            pygame.mixer.music.pause()
        except pygame.error:
            pass
    def play_sfx(self, name):
        if not self.enabled or self.muted:
            return
        sound = self.sfx.get(name)
        if sound:
            sound.play()
    def later(self, delay, func):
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
    def _apply_bgm_volume(self):
        sound = self.bgm.get(self.bgm_name)
        if sound:
            sound.set_volume(0.0 if self.muted else self.bgm_volume)
    def play_bgm(self, name, volume=BGM_VOL_PLAY, fade_ms=400, loops=-1):
        if not self.enabled:
            return
        sound = self.bgm.get(name)
        if sound is None:
            return
        playing = self.bgm_channel is not None and self.bgm_channel.get_busy()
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
        self.play_bgm(f'bgm_play_{tier}', BGM_VOL_PLAY, fade_ms)
    def toggle_mute(self):
        if not self.enabled:
            return
        self.muted = not self.muted
        self._apply_bgm_volume()
    def close(self):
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
        self.font = pygame.font.SysFont('malgungothic', 23)
        self.small_font = pygame.font.SysFont('malgungothic', 17)
        self.title_font = pygame.font.SysFont('malgungothic', 42, bold=True)
        self.big_font = pygame.font.SysFont('malgungothic', 58, bold=True)
        self.prof_img = self.load_image('professor_pixel.png')
        self.bg_img = self.load_image('kangnam_campus_bg.png', (self.width, self.height))
        self.intro_lines = [('과제 제출 완료!', '드디어 과제를 끝냈다. 이제 쉴 수 있겠지?'), ('교수님의 검토 중...', '교수님이 과제를 확인하고 있습니다.'), ('형식이 틀렸네.', '파일 형식이 잘못되었네. 다시 제출하세요!'), ('참고문헌 다시!', '참고문헌 양식을 다시 확인하세요!'), ('내용이 부족하네.', '재제출 지옥이 시작되었습니다!')]
        self.story_time = 0.0
        self.story_length = 14.0
        self.state = 'intro'
        self.story_scene = -1
        self.stamp_done = False
        self.audio = SoundManager()
        self.audio.play_bgm('bgm_story', BGM_VOL_STORY, fade_ms=300)
        self.money = 0
        self.pending_money = 0
        self.save_error = False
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
    def load_rank(self):
        data = load_save()
        self.save_error = data is None
        self.job = str((data or {}).get('직책', '학부생'))
        self.rank_rate = multiplier_for(self.job)
    def reward_per_hit(self):
        return REWARD_PER_HIT * self.rank_rate
    def give_money(self, amount):
        self.money += amount
        self.round_money += amount
        self.pending_money += amount
        self.save_money()
    def save_money(self):
        if self.pending_money <= 0:
            return
        if add_money(self.pending_money):
            self.pending_money = 0
            self.save_error = False
        else:
            self.save_error = True
    def reset_round(self):
        self.score = 0
        self.level = 1
        self.round_money = 0
        self.base_bonus = 0
        self.bar = pygame.Rect(self.width // 2 - 95, self.height - 82, 190, 28)
        self.ball_x = self.width / 2
        self.ball_y = self.height - 145
        self.speed_x = random.choice([-1, 1]) * 180.0
        self.speed_y = -300.0
        self.bounce_rate = 1.025
        self.level_rate = 1.18
        self.speed_limit = 680.0
        self.notice = ''
        self.notice_timer = 0.0
        self.level_flash = 0.0
        self.effects = []
        self.popup_time = 0.0
        self.popup_text = '과제 제출 다시!'
        self.popup_color = (255, 55, 55)
    def start_game(self):
        self.save_money()
        self.load_rank()
        self.reset_round()
        self.state = 'playing'
        self.audio.timers = []
        self.audio.play_sfx('sfx_start')
        self.audio.set_tier(0, fade_ms=300)
        self.notice = '교수님의 과제 검사가 시작되었습니다!'
        self.notice_timer = 2.0
    def enter_ready(self):
        self.state = 'ready'
        self.audio.play_bgm('bgm_play_0', BGM_VOL_READY, fade_ms=900)
    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.save_money()
                self.audio.close()
                return False
            if event.key == pygame.K_m:
                self.audio.toggle_mute()
            if self.state == 'intro':
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.enter_ready()
            elif self.state == 'ready':
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.start_game()
            elif self.state == 'paused':
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self.state = 'playing'
            elif self.state == 'gameover':
                if event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN):
                    self.start_game()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.state == 'intro':
                    self.enter_ready()
                elif self.state in ('ready', 'gameover'):
                    self.start_game()
                elif self.state == 'paused':
                    self.state = 'playing'
        elif event.type == pygame.MOUSEMOTION:
            if self.state in ('ready', 'playing'):
                self.bar.centerx = event.pos[0]
                self.bar.clamp_ip(self.screen.get_rect())
        return True
    def add_particles(self, x, y, color, count=12):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(45, 170)
            self.effects.append([float(x), float(y), math.cos(angle) * speed, math.sin(angle) * speed, random.uniform(0.25, 0.65), color])
    def update_particles(self, dt):
        remaining = []
        for p in self.effects:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += 150 * dt
            p[4] -= dt
            if p[4] > 0:
                remaining.append(p)
        self.effects = remaining
    def update(self, dt):
        dt = min(max(dt, 0), 0.04)
        self.audio.update(dt)
        if self.state == 'intro':
            self.story_time += dt
            scene = min(4, int(self.story_time / (self.story_length / 5)))
            if scene != self.story_scene:
                self.story_scene = scene
                if scene in (1, 3, 4):
                    self.audio.play_sfx('sfx_blip')
            if not self.stamp_done and self.story_time > 5.6:
                self.stamp_done = True
                self.audio.play_sfx('sfx_stamp')
            if self.story_time >= self.story_length:
                self.enter_ready()
            return
        self.update_particles(dt)
        self.notice_timer = max(0, self.notice_timer - dt)
        self.level_flash = max(0, self.level_flash - dt)
        self.popup_time = max(0, self.popup_time - dt)
        if self.state != 'playing':
            return
        keys = pygame.key.get_pressed()
        move_speed = 700
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.bar.x -= int(move_speed * dt)
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.bar.x += int(move_speed * dt)
        self.bar.clamp_ip(self.screen.get_rect())
        self.ball_x += self.speed_x * dt
        self.ball_y += self.speed_y * dt
        radius = 25
        if self.ball_x < radius:
            self.ball_x = radius
            self.speed_x = abs(self.speed_x)
            self.add_particles(self.ball_x, self.ball_y, (130, 210, 255), 7)
            self.audio.play_sfx('sfx_wall')
        elif self.ball_x > self.width - radius:
            self.ball_x = self.width - radius
            self.speed_x = -abs(self.speed_x)
            self.add_particles(self.ball_x, self.ball_y, (130, 210, 255), 7)
            self.audio.play_sfx('sfx_wall')
        if self.ball_y < 70 + radius:
            self.ball_y = 70 + radius
            self.speed_y = abs(self.speed_y)
            self.add_particles(self.ball_x, self.ball_y, (255, 220, 120), 7)
            self.audio.play_sfx('sfx_wall')
        ball_rect = pygame.Rect(int(self.ball_x - radius), int(self.ball_y - radius), radius * 2, radius * 2)
        if self.speed_y > 0 and ball_rect.colliderect(self.bar):
            self.ball_y = self.bar.top - radius - 1
            hit_pos = (self.ball_x - self.bar.centerx) / (self.bar.width / 2)
            hit_pos = max(-0.85, min(0.85, hit_pos))
            speed = min(self.speed_limit, math.hypot(self.speed_x, self.speed_y) * self.bounce_rate)
            self.speed_x = hit_pos * speed
            self.speed_y = -math.sqrt(max(1, speed ** 2 - self.speed_x ** 2))
            self.score += 1
            self.give_money(self.reward_per_hit())
            self.audio.play_sfx('sfx_paddle')
            self.audio.play_sfx('sfx_coin')
            retry_messages = ['과제 제출 다시!', '참고문헌이 빠졌습니다!', '글자 크기부터 수정하세요!', '이게 최선인가요?', '표지가 마음에 안 드네요!', '내용이 너무 부족합니다!', '다시 작성해서 제출하세요!', '교수님: 아직 멀었어요!', '수정 사항이 너무 많습니다!', '이번에도 재제출입니다!', '오타가 너무 많습니다!', '결론을 다시 작성하세요!', '파일 이름부터 확인하세요!', '점수는 아직 줄 수 없겠네요!']
            self.popup_text = random.choice(retry_messages)
            self.popup_color = random.choice([(255, 55, 55), (255, 125, 35), (255, 70, 150), (190, 100, 255), (255, 205, 45)])
            self.popup_time = 1.05
            self.add_particles(self.ball_x, self.bar.top, (255, 220, 80), 20)
            self.notice = random.choice(['형식이 틀렸네!', '참고문헌 다시!', '내용이 부족하네!', '수정 후 재제출하세요!', '오타를 확인하세요!', '표지부터 다시 만드세요!'])
            self.notice_timer = 1.0
            new_level = self.score // 10 + 1
            if new_level > self.level:
                self.level = new_level
                speed = min(self.speed_limit, math.hypot(self.speed_x, self.speed_y) * self.level_rate)
                angle = math.atan2(self.speed_y, self.speed_x)
                self.speed_x = math.cos(angle) * speed
                self.speed_y = math.sin(angle) * speed
                self.level_flash = 1.3
                self.audio.play_sfx('sfx_warning')
                self.audio.later(0.45, lambda: self.audio.play_sfx('sfx_levelup'))
                self.audio.set_tier(tier_for_score(self.score))
                level_bonus = LEVEL_UP_BONUS * self.rank_rate
                self.give_money(level_bonus)
                self.notice = f'재제출 압박 증가! 난이도 {self.level} (보너스 +{level_bonus:,}원)'
                self.notice_timer = 2.0
                self.add_particles(self.width / 2, self.height / 2, (255, 65, 65), 40)
        if self.ball_y - radius > self.height:
            self.state = 'gameover'
            self.audio.stop_bgm(250)
            self.audio.play_sfx('sfx_miss')
            self.audio.later(0.55, lambda: self.audio.play_sfx('sfx_stamp'))
            self.audio.later(1.1, lambda: self.audio.play_bgm('bgm_gameover', BGM_VOL_PLAY, fade_ms=0, loops=0))
            self.base_bonus = random.randint(BASE_MONEY_MIN, BASE_MONEY_MAX) * self.rank_rate
            self.give_money(self.base_bonus)
            self.add_particles(self.ball_x, self.height - 20, (255, 65, 65), 30)
    def draw_background(self):
        if self.bg_img:
            self.screen.blit(self.bg_img, (0, 0))
            shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            shade.fill((8, 15, 30, 105))
            self.screen.blit(shade, (0, 0))
        else:
            self.screen.fill((20, 32, 53))
            pygame.draw.rect(self.screen, (35, 53, 76), (0, self.height - 230, self.width, 230))
            for x in range(30, self.width, 190):
                pygame.draw.rect(self.screen, (43, 65, 91), (x, self.height - 340, 145, 340))
                for wx in range(x + 20, x + 130, 35):
                    for wy in range(self.height - 310, self.height - 40, 48):
                        pygame.draw.rect(self.screen, (105, 140, 165), (wx, wy, 13, 18))
        pygame.draw.rect(self.screen, (8, 14, 27), (0, 0, self.width, 58))
        pygame.draw.line(self.screen, (100, 120, 145), (0, 58), (self.width, 58), 2)
    def draw_paddle(self):
        r = self.bar
        pygame.draw.rect(self.screen, (0, 0, 0), r.move(0, 4), border_radius=6)
        pygame.draw.rect(self.screen, (248, 245, 226), r, border_radius=6)
        pygame.draw.rect(self.screen, (170, 165, 145), r, 2, border_radius=6)
        pygame.draw.line(self.screen, (190, 185, 165), (r.x + 10, r.y + 7), (r.right - 10, r.y + 7), 2)
        stamp = pygame.Rect(r.right - 43, r.y + 4, 34, 19)
        pygame.draw.rect(self.screen, (190, 45, 48), stamp, 2, border_radius=3)
        stamp_text = self.small_font.render('A+', True, (190, 45, 48))
        self.screen.blit(stamp_text, stamp_text.get_rect(center=stamp.center))
        label = pygame.font.SysFont('malgungothic', 13, bold=True).render('과제 재제출 서류', True, (65, 65, 65))
        self.screen.blit(label, (r.x + 10, r.y + 9))
    def draw_ball(self):
        if self.prof_img:
            character = pygame.transform.scale(self.prof_img, (58, 58))
            rect = character.get_rect(center=(int(self.ball_x), int(self.ball_y)))
            self.screen.blit(character, rect)
        else:
            pygame.draw.circle(self.screen, (255, 220, 100), (int(self.ball_x), int(self.ball_y)), 25)
    def draw_particles(self):
        for x, y, vx, vy, life, color in self.effects:
            pygame.draw.circle(self.screen, color, (int(x), int(y)), max(1, int(4 * life)))
    def draw_hud(self):
        score = self.title_font.render(f'점수 {self.score}', True, (255, 255, 255))
        level = self.font.render(f'난이도 {self.level}', True, (255, 220, 125))
        coin = self.font.render(f'획득: {self.money:,}원', True, (255, 220, 65))
        self.screen.blit(score, (22, 7))
        self.screen.blit(level, (self.width - level.get_width() - 24, 8))
        self.screen.blit(coin, (self.width - coin.get_width() - 24, 34))
        help_text = self.small_font.render('← → 또는 마우스로 이동   |   M 소리 끄기   |   ESC 방으로 돌아가기', True, (200, 210, 225))
        self.screen.blit(help_text, help_text.get_rect(center=(self.width // 2, 30)))
        rank_text = self.small_font.render(f'직책: {self.job} (보상 x{self.rank_rate:,})', True, (220, 230, 245))
        self.screen.blit(rank_text, (22, 66))
        if self.audio.muted:
            mute = self.small_font.render('소리 꺼짐 (M)', True, (255, 170, 120))
            self.screen.blit(mute, (self.width - mute.get_width() - 24, 62))
        if self.save_error:
            error = self.small_font.render('저장 파일 연동 실패', True, (255, 100, 100))
            self.screen.blit(error, (22, 90))
    def draw_retry_popup(self):
        if self.popup_time <= 0:
            return
        duration = 1.05
        progress = self.popup_time / duration
        scale = 1.0 + (1.0 - progress) * 0.38
        font_size = int(54 * scale)
        popup_font = pygame.font.SysFont('malgungothic', font_size, bold=True)
        text = self.popup_text
        main = popup_font.render(text, True, self.popup_color)
        max_width = self.width - 90
        if main.get_width() > max_width:
            fit_size = max(28, int(font_size * max_width / main.get_width()))
            popup_font = pygame.font.SysFont('malgungothic', fit_size, bold=True)
            main = popup_font.render(text, True, self.popup_color)
        outline = popup_font.render(text, True, (255, 235, 120))
        shadow = popup_font.render(text, True, (15, 10, 20))
        center = (self.width // 2, self.height // 2 - 38)
        self.screen.blit(shadow, shadow.get_rect(center=(center[0] + 5, center[1] + 7)))
        outline_rect = outline.get_rect(center=center)
        for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3), (-2, -2), (2, 2), (-2, 2), (2, -2)]:
            self.screen.blit(outline, outline_rect.move(dx, dy))
        self.screen.blit(main, main.get_rect(center=center))
        sparkle_colors = [(255, 230, 80), (255, 120, 120), (255, 255, 255)]
        for i in range(10):
            angle = i * math.tau / 10
            x = center[0] + math.cos(angle) * 285
            y = center[1] + math.sin(angle) * 78
            pygame.draw.circle(self.screen, sparkle_colors[i % len(sparkle_colors)], (int(x), int(y)), 3 + i % 2)
    def draw_intro(self):
        self.draw_background()
        scene = min(4, int(self.story_time / (self.story_length / 5)))
        title, message = self.intro_lines[scene]
        desk = pygame.Rect(80, self.height - 205, self.width - 160, 115)
        pygame.draw.rect(self.screen, (83, 57, 47), desk, border_radius=10)
        for i in range(4):
            paper = pygame.Rect(180 + i * 75, self.height - 285 - i * 8, 250, 115)
            pygame.draw.rect(self.screen, (0, 0, 0), paper.move(4, 5), border_radius=4)
            pygame.draw.rect(self.screen, (247, 244, 228), paper, border_radius=4)
            for j in range(3):
                pygame.draw.line(self.screen, (170, 175, 180), (paper.x + 18, paper.y + 32 + j * 20), (paper.right - 18, paper.y + 32 + j * 20), 2)
            if i == 3 and self.story_time > 5.6:
                stamp_progress = min(1.0, (self.story_time - 5.6) / 0.75)
                stamp_scale = 0.45 + 0.55 * stamp_progress
                stamp_w = max(1, int(82 * stamp_scale))
                stamp_h = max(1, int(62 * stamp_scale))
                stamp_surface = pygame.Surface((stamp_w, stamp_h), pygame.SRCALPHA)
                stamp_border = pygame.Rect(2, 2, stamp_w - 4, stamp_h - 4)
                pygame.draw.rect(stamp_surface, (195, 25, 35, 225), stamp_border, 4, border_radius=5)
                f_font = pygame.font.SysFont('malgungothic', max(20, int(42 * stamp_scale)), bold=True)
                f_text = f_font.render('F', True, (195, 25, 35))
                stamp_surface.blit(f_text, f_text.get_rect(center=(stamp_w // 2, stamp_h // 2 - 5)))
                rotated_stamp = pygame.transform.rotate(stamp_surface, -12)
                rotated_stamp.set_alpha(int(255 * min(1.0, stamp_progress * 1.4)))
                self.screen.blit(rotated_stamp, rotated_stamp.get_rect(center=paper.center))
        if self.prof_img:
            prof = pygame.transform.scale(self.prof_img, (110, 110))
            self.screen.blit(prof, (self.width - 245, self.height - 390))
        panel = pygame.Rect(55, self.height - 125, self.width - 110, 100)
        pygame.draw.rect(self.screen, (7, 12, 25), panel, border_radius=10)
        pygame.draw.rect(self.screen, (220, 225, 235), panel, 2, border_radius=10)
        heading = self.title_font.render(title, True, (255, 105, 105) if scene >= 2 else (255, 220, 130))
        body = self.small_font.render(message, True, (245, 245, 245))
        self.screen.blit(heading, (panel.x + 22, panel.y + 10))
        self.screen.blit(body, (panel.x + 24, panel.y + 62))
        hint = self.small_font.render('SPACE 또는 클릭: 스토리 건너뛰기   |   ESC: 방으로 돌아가기', True, (230, 230, 240))
        self.screen.blit(hint, (self.width - hint.get_width() - 20, 72))
        progress = min(1, self.story_time / self.story_length)
        pygame.draw.rect(self.screen, (75, 80, 95), (55, self.height - 14, self.width - 110, 6))
        pygame.draw.rect(self.screen, (245, 80, 80), (55, self.height - 14, int((self.width - 110) * progress), 6))
    def draw_center_message(self, title, subtitle, color=(255, 255, 255)):
        shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))
        main = self.big_font.render(title, True, color)
        sub = self.font.render(subtitle, True, (240, 240, 245))
        self.screen.blit(main, main.get_rect(center=(self.width // 2, self.height // 2 - 42)))
        self.screen.blit(sub, sub.get_rect(center=(self.width // 2, self.height // 2 + 28)))
    def draw(self):
        if self.state == 'intro':
            self.draw_intro()
            return
        self.draw_background()
        self.draw_hud()
        self.draw_paddle()
        self.draw_ball()
        self.draw_particles()
        if self.notice_timer > 0 and self.state == 'playing':
            notice = self.font.render(self.notice, True, (255, 205, 115))
            self.screen.blit(notice, notice.get_rect(center=(self.width // 2, 88)))
        if self.state == 'playing':
            self.draw_retry_popup()
        if self.level_flash > 0:
            flash = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            flash.fill((255, 35, 35, int(75 * self.level_flash / 1.3)))
            self.screen.blit(flash, (0, 0))
            warning = self.title_font.render('재제출 압박 증가!', True, (255, 235, 235))
            self.screen.blit(warning, warning.get_rect(center=(self.width // 2, 190)))
        if self.state == 'ready':
            self.draw_center_message('재제출 지옥', 'SPACE 또는 마우스 클릭으로 시작')
        elif self.state == 'paused':
            self.draw_center_message('일시정지', 'SPACE를 눌러 계속하기')
        elif self.state == 'gameover':
            self.draw_center_message('GAME OVER', 'F 확정, 재수강 신청 완료', (255, 85, 85))
            result = self.font.render(f'최종 점수: {self.score}점', True, (255, 230, 160))
            coin_result = self.font.render(f'이번 판: {self.round_money:,}원 (기본 {self.base_bonus:,}원 포함)', True, (255, 220, 65))
            quote = self.small_font.render('"다음 학기에 다시 봅시다."', True, (240, 240, 245))
            retry = self.small_font.render('R 또는 SPACE: 다시 도전', True, (220, 225, 235))
            for surface, offset in ((result, 75), (coin_result, 115), (quote, 155), (retry, 195)):
                self.screen.blit(surface, surface.get_rect(center=(self.width // 2, self.height // 2 + offset)))
