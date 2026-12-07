import json
import math
import os
import random
import sys
import tempfile
from pathlib import Path

import pygame


# === 게임 설정과 공유 저장 경로 시작 ===
W, H = 1100, 720
MINIGAME_DIR = Path(__file__).resolve().parent
SOURCE_DIR = MINIGAME_DIR.parents[1]
IMAGE_DIR = MINIGAME_DIR / "image"
SOUND_DIR = MINIGAME_DIR / "sound"
BGM_VOLUME = 0.25
CHARACTER_DIR = SOURCE_DIR / "img" / "character"
LEGACY_RECORD_PATH = MINIGAME_DIR / "professor_run_record.json"
BEST_DODGED_KEY = "업무피하기최고기록"

# 미니게임 메뉴와 단독 실행에서 같은 승급 저장 경로를 사용한다.
career_dir = str(SOURCE_DIR / "career")
if career_dir not in sys.path:
    sys.path.insert(0, career_dir)
import career_state
# === 게임 설정과 공유 저장 경로 끝 ===


# === 저장 파일 읽기와 최고 기록 불러오기 시작 ===
def _read_save(path):
    with path.open(encoding="utf-8-sig") as save_file:
        data = json.load(save_file)
    if not isinstance(data, dict):
        raise ValueError("저장 데이터는 JSON 객체여야 합니다.")
    return data


def _best_dodged(data, key):
    value = data.get(key, 0)
    return value if type(value) is int and value >= 0 else 0


def _professor_run_load_record(game):
    game._professor_run_record = 0
    for path, key in ((career_state.SAVE_PATH, BEST_DODGED_KEY),
                      (LEGACY_RECORD_PATH, "best_dodged")):
        try:
            record = _best_dodged(_read_save(path), key)
            game._professor_run_record = max(game._professor_run_record, record)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            print("[교수님의 월급 루팡] 최고 기록을 읽지 못했습니다: %s" % exc,
                  file=sys.stderr)
# === 저장 파일 읽기와 최고 기록 불러오기 끝 ===


# === 직책 배율 계산과 상금 지급 시작 ===
def _reward_multiplier(data):
    try:
        multiplier = float(data.get("보상배율", 1))
    except (TypeError, ValueError, OverflowError):
        return 1.0
    return multiplier if math.isfinite(multiplier) and multiplier > 0 else 1.0


def _write_save(path, data):
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent,
                prefix=".professor_save_", suffix=".tmp", delete=False) as save_file:
            temp_path = Path(save_file.name)
            json.dump(data, save_file, ensure_ascii=False, indent=2)
            save_file.write("\n")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _professor_run_award(game):
    path = career_state.SAVE_PATH
    try:
        if not path.is_file():
            raise FileNotFoundError(path)
        # 승급과 같은 잠금 안에서 상금, 횟수, 최고 기록을 함께 반영한다.
        with career_state._file_lock():
            data = _read_save(path)
            base_reward = (game._professor_run_dodged // 10) * 1_000
            prize = int(round(base_reward * _reward_multiplier(data)))
            for key, increment in (("돈", prize), ("누적상금", prize), ("미니게임횟수", 1)):
                data[key] = int(data.get(key, 0)) + increment
            best = max(game._professor_run_record, _best_dodged(data, BEST_DODGED_KEY))
            data[BEST_DODGED_KEY] = best
            _write_save(path, data)
        game._professor_run_record = best
        return prize
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print("[교수님의 월급 루팡] 상금을 저장하지 못했습니다: %s" % exc, file=sys.stderr)
        return None
# === 직책 배율 계산과 상금 지급 끝 ===


# === 배경음과 효과음 시작 ===
def _professor_run_audio(game):
    game._professor_run_sounds = {}
    game._professor_run_bgm_channel = None
    game._professor_run_gameover_channel = None
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except pygame.error as exc:
        print("[professor_run audio] %s" % exc, file=sys.stderr)
        return
    for name in ("bgm", "hit", "score", "start", "gameover", "out"):
        try:
            game._professor_run_sounds[name] = pygame.mixer.Sound(
                str(SOUND_DIR / (name + ".wav")))
        except (OSError, pygame.error) as exc:
            print("[professor_run audio: %s] %s" % (name, exc), file=sys.stderr)


def _professor_run_play(game, name):
    sound = game._professor_run_sounds.get(name)
    if sound is not None:
        return sound.play(loops=-1 if name in ("bgm", "gameover") else 0)
    return None


def _professor_run_stop_bgm(game):
    channel = game._professor_run_bgm_channel
    if channel is not None:
        channel.stop()
    game._professor_run_bgm_channel = None


def _professor_run_stop_gameover(game):
    channel = game._professor_run_gameover_channel
    if channel is not None:
        channel.stop()
    game._professor_run_gameover_channel = None
# === 배경음과 효과음 끝 ===


# === 한 판 종료와 기록 확정 시작 ===
def _professor_run_finish(game):
    if not game._professor_run_started or game._professor_run_over:
        return
    game._professor_run_over = True
    _professor_run_stop_bgm(game)
    if game._professor_run_lives <= 0:
        game._professor_run_gameover_channel = _professor_run_play(game, "gameover")
    game._professor_run_record = max(game._professor_run_record, game._professor_run_dodged)
    game._professor_run_prize = _professor_run_award(game)
# === 한 판 종료와 기록 확정 끝 ===


# === 이미지와 버튼 영역 준비 시작 ===
def _professor_run_assets(game):
    asset_dir = IMAGE_DIR
    try:
        intro = pygame.image.load(
            str(asset_dir / "professor_run_intro.png")).convert()
        game._professor_run_intro_background = pygame.transform.smoothscale(intro, (W, H))
        gameover = pygame.image.load(
            str(asset_dir / "professor_run_gameover.png")).convert()
        game._professor_run_gameover_background = pygame.transform.smoothscale(
            gameover, (W, H))
        game._professor_run_backgrounds = []
        for period in ("morning", "afternoon", "sunset", "night"):
            background = pygame.image.load(
                str(asset_dir / ("office_%s.png" % period))).convert()
            game._professor_run_backgrounds.append(
                pygame.transform.smoothscale(background, (W, H - 66)))
        game._professor_run_hazards = [
            pygame.image.load(str(asset_dir / name)).convert_alpha()
            for name in ("work_phone.png", "work_email.png", "admin_documents.png")
        ]
        game._professor_run_character_sprites = {}
        for facing in ("down", "left", "right"):
            for frame in range(3):
                sprite = pygame.image.load(
                    str(CHARACTER_DIR / ("chara_%s_%d.png" % (facing, frame)))
                ).convert_alpha()
                game._professor_run_character_sprites[(facing, frame)] = (
                    pygame.transform.scale(sprite, (81, 153)))
        shadow = pygame.image.load(str(CHARACTER_DIR / "shadow.png")).convert_alpha()
        game._professor_run_shadow = pygame.transform.smoothscale(shadow, (76, 24))
    except (FileNotFoundError, pygame.error) as exc:
        raise RuntimeError("교수님의 월급 루팡 이미지 파일을 불러올 수 없습니다: %s" % exc) from exc
    game._professor_run_start_rect = pygame.Rect(W // 2 - 170, 535, 340, 52)
    game._professor_run_intro_exit_rect = pygame.Rect(W // 2 - 170, 593, 340, 52)
    game._professor_run_restart_rect = pygame.Rect(118, 488, 220, 76)
    game._professor_run_end_rect = pygame.Rect(W - 338, 488, 220, 76)
    _professor_run_audio(game)
    _professor_run_load_record(game)
    _professor_run_reset(game)
# === 이미지와 버튼 영역 준비 끝 ===


# === 새 판 초기화와 재시작 시작 ===
def _professor_run_reset(game):
    game._professor_run_player_x = W // 2
    game._professor_run_items = []
    game._professor_run_elapsed = 0.0
    game._professor_run_spawn = 0.0
    game._professor_run_difficulty_level = 0
    game._professor_run_difficulty_notice_until = 0.0
    game._professor_run_last_hazard_index = None
    game._professor_run_hazard_batch = []
    game._professor_run_lives = 3
    game._professor_run_dodged = 0
    game._professor_run_prize = None
    game._professor_run_over = False
    game._professor_run_started = False


def _professor_run_restart(game):
    _professor_run_stop_gameover(game)
    _professor_run_reset(game)
    game._professor_run_started = True
    _professor_run_play(game, "start")
    if game._professor_run_bgm_channel is None:
        game._professor_run_bgm_channel = _professor_run_play(game, "bgm")
    if game._professor_run_bgm_channel is not None:
        game._professor_run_bgm_channel.set_volume(BGM_VOLUME)
# === 새 판 초기화와 재시작 끝 ===


# === 키보드와 마우스 입력 처리 시작 ===
def _professor_run_handle(game, event):
    if not game._professor_run_active or event.type == pygame.QUIT:
        _professor_run_stop_bgm(game)
        _professor_run_stop_gameover(game)
        return False
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            _professor_run_finish(game)
            _professor_run_stop_bgm(game)
            _professor_run_stop_gameover(game)
            game._professor_run_active = False
            return False
        if not game._professor_run_started:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                _professor_run_restart(game)
            return True
        if game._professor_run_over and event.key in (pygame.K_r, pygame.K_SPACE):
            _professor_run_restart(game)
        return True
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        if not game._professor_run_started:
            if game._professor_run_intro_exit_rect.collidepoint(event.pos):
                _professor_run_stop_bgm(game)
                game._professor_run_out_channel = _professor_run_play(game, "out")
                game._professor_run_active = False
                return False
            if game._professor_run_start_rect.collidepoint(event.pos):
                _professor_run_restart(game)
            return True
        if (not game._professor_run_over
                and game.game_back_rect.collidepoint(event.pos)):
            _professor_run_finish(game)
            game._professor_run_out_channel = _professor_run_play(game, "out")
            game._professor_run_active = False
            return False
        if game._professor_run_over:
            if game._professor_run_end_rect.collidepoint(event.pos):
                _professor_run_stop_gameover(game)
                game._professor_run_out_channel = _professor_run_play(game, "out")
                game._professor_run_active = False
                return False
            if game._professor_run_restart_rect.collidepoint(event.pos):
                _professor_run_restart(game)
        return True
    return True
# === 키보드와 마우스 입력 처리 끝 ===


# === 캐릭터 그리기 시작 ===
def _professor_run_draw_character(game, x, foot_y, facing, moving):
    direction = {"x-": "left", "x+": "right"}.get(facing, "down")
    frame = (0, 1, 0, 2)[int(game._professor_run_elapsed * 8) % 4] if moving else 0
    sprite = game._professor_run_character_sprites[(direction, frame)]
    game.screen.blit(game._professor_run_shadow,
                     game._professor_run_shadow.get_rect(midbottom=(x, foot_y + 3)))
    game.screen.blit(sprite, sprite.get_rect(midbottom=(x, foot_y)))
# === 캐릭터 그리기 끝 ===


# === 시간대별 배경 전환 시작 ===
def _professor_run_draw_background(game):
    elapsed = game._professor_run_elapsed
    transition_times = (180.0, 270.0, 360.0)
    fade_duration = 12.0
    stage = sum(elapsed >= transition + fade_duration
                for transition in transition_times)
    stage = min(stage, len(game._professor_run_backgrounds) - 1)
    screen = game.screen
    screen.blit(game._professor_run_backgrounds[stage], (0, 0))
    if stage < len(transition_times):
        transition = transition_times[stage]
    else:
        transition = 0.0
    if (stage < len(game._professor_run_backgrounds) - 1
            and transition <= elapsed < transition + fade_duration):
        next_background = game._professor_run_backgrounds[stage + 1]
        alpha = int(255 * (elapsed - transition) / fade_duration)
        next_background.set_alpha(alpha)
        screen.blit(next_background, (0, 0))
        next_background.set_alpha(None)
# === 시간대별 배경 전환 끝 ===


# === 시계 표시 시작 ===
def _professor_run_draw_clock(game):
    screen = game.screen
    background_scale_y = (H - 66) / H
    cx, cy = 968, int(240 * background_scale_y)
    face = pygame.Rect(0, 0, 150, int(178 * background_scale_y))
    face.center = (cx, cy)
    outer = face.inflate(14, int(14 * background_scale_y))
    pygame.draw.ellipse(screen, (43, 48, 69), outer)
    pygame.draw.ellipse(screen, (221, 218, 210), face)
    pygame.draw.ellipse(screen, (87, 91, 108), face, 3)

    for number in range(1, 13):
        angle = math.radians(number * 30)
        nx = cx + math.sin(angle) * 61
        ny = cy - math.cos(angle) * 73 * background_scale_y
        label = game.f_xs.render(str(number), True, (38, 42, 59))
        screen.blit(label, label.get_rect(center=(int(nx), int(ny))))

    minutes = (9 * 60 + game._professor_run_elapsed * 2) % (12 * 60)
    minute_angle = math.radians((minutes % 60) * 6)
    hour_angle = math.radians((minutes / 60.0) * 30)
    minute_end = (int(cx + math.sin(minute_angle) * 64),
                  int(cy - math.cos(minute_angle) * 78 * background_scale_y))
    hour_end = (int(cx + math.sin(hour_angle) * 45),
                int(cy - math.cos(hour_angle) * 55 * background_scale_y))
    pygame.draw.line(screen, (31, 35, 51), (cx, cy), hour_end, 7)
    pygame.draw.line(screen, (31, 35, 51), (cx, cy), minute_end, 4)
    pygame.draw.circle(screen, (31, 35, 51), (cx, cy), 6)
# === 시계 표시 끝 ===


# === 플레이 진행과 화면 그리기 시작 ===
def _professor_run_draw(game):
    if not game._professor_run_active:
        return

    # --- 인트로 화면 시작 ---
    if not game._professor_run_started:
        screen = game.screen
        screen.blit(game._professor_run_intro_background, (0, 0))
        subtitle = game.f_m.render("쏟아지는 업무를 피해 월급 루팡을 성공시켜 주세요!", True,
                                   (255, 248, 231))
        subtitle_rect = subtitle.get_rect(center=(W // 2, 426))
        pygame.draw.rect(screen, (24, 31, 52), subtitle_rect.inflate(24, 12),
                         border_radius=8)
        screen.blit(subtitle, subtitle_rect)
        record_panel = pygame.Rect(W // 2 - 190, 466, 380, 48)
        pygame.draw.rect(screen, (24, 31, 52), record_panel, border_radius=8)
        pygame.draw.rect(screen, (255, 204, 91), record_panel, 3, border_radius=8)
        record = game.f_m.render("최고 기록  %d개" % game._professor_run_record, True,
                                 (255, 238, 185))
        record_rect = record.get_rect(center=record_panel.center)
        screen.blit(record, record_rect)

        buttons = (
            (game._professor_run_start_rect, "게임 시작"),
            (game._professor_run_intro_exit_rect, "나가기"),
        )
        hovered = next((button[0] for button in buttons
                        if button[0].collidepoint(pygame.mouse.get_pos())), None)
        selected = hovered or game._professor_run_start_rect
        for rect, label in buttons:
            pixelated, outline = game.button_labels[label]
            text_x = rect.centerx - pixelated.get_width() // 2 + 16
            text_y = rect.centery - pixelated.get_height() // 2
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                screen.blit(outline, (text_x + dx, text_y + dy))
            screen.blit(pixelated, (text_x, text_y))
            if rect == selected:
                arrow_x = text_x - 30
                arrow_y = rect.centery
                arrow_rows = ((-12, 8), (-8, 16), (-4, 24), (0, 28),
                              (4, 24), (8, 16), (12, 8))
                for offset_y, width in arrow_rows:
                    pygame.draw.rect(screen, (24, 22, 31),
                                     (arrow_x + 2, arrow_y + offset_y + 2,
                                      width, 4))
                for offset_y, width in arrow_rows:
                    pygame.draw.rect(screen, (255, 204, 67),
                                     (arrow_x, arrow_y + offset_y, width, 4))
                pygame.draw.rect(screen, (255, 244, 181),
                                 (arrow_x + 8, arrow_y - 4, 12, 4))
        return
    # --- 인트로 화면 끝 ---

    if game._professor_run_over:
        _professor_run_draw_result(game)
        return

    # --- 캐릭터 좌우 이동과 화면 경계 시작 ---
    now = pygame.time.get_ticks()
    dt = game._professor_run_frame_dt
    game._professor_run_frame_dt = 0.0
    keys = pygame.key.get_pressed()
    moving_left = bool(keys[pygame.K_LEFT] or keys[pygame.K_a])
    moving_right = bool(keys[pygame.K_RIGHT] or keys[pygame.K_d])
    game._professor_run_elapsed += dt
    if moving_left:
        game._professor_run_player_x -= 330 * dt
    if moving_right:
        game._professor_run_player_x += 330 * dt
    game._professor_run_player_x = max(80, min(W - 80, game._professor_run_player_x))
    # --- 캐릭터 좌우 이동과 화면 경계 끝 ---

    # --- 난이도 상승과 업무 생성 시작 ---
    difficulty_level = int(game._professor_run_elapsed // 30)
    if difficulty_level > game._professor_run_difficulty_level:
        game._professor_run_difficulty_level = difficulty_level
        game._professor_run_difficulty_notice_until = game._professor_run_elapsed + 3.0

    game._professor_run_spawn -= dt
    if game._professor_run_spawn <= 0:
        difficulty = game._professor_run_difficulty_level
        if not game._professor_run_hazard_batch:
            batch_size = 2 + difficulty
            hazard_indices = random.choices(
                range(len(game._professor_run_hazards)), k=batch_size)
            if (len(game._professor_run_hazards) > 1
                    and hazard_indices[0] == game._professor_run_last_hazard_index):
                alternatives = [index for index in range(len(game._professor_run_hazards))
                                if index != game._professor_run_last_hazard_index]
                hazard_indices[0] = random.choice(alternatives)
            game._professor_run_hazard_batch = hazard_indices
        image_index = game._professor_run_hazard_batch.pop(0)
        game._professor_run_last_hazard_index = image_index
        image = game._professor_run_hazards[image_index]
        size = random.randint(54, 72)
        image = pygame.transform.smoothscale(image, (size, size))
        x = random.uniform(75, W - 75)
        speed = random.uniform(280, 320) + difficulty * 120
        game._professor_run_items.append([image, x, -size, size, speed])
        if game._professor_run_hazard_batch:
            game._professor_run_spawn = max(
                0.12, random.uniform(0.25, 0.4) - difficulty * 0.01)
        else:
            game._professor_run_spawn = max(
                0.25, random.uniform(0.7, 1.0) - difficulty * 0.03)
    # --- 난이도 상승과 업무 생성 끝 ---

    # --- 충돌 판정과 회피 개수 계산 시작 ---
    player_rect = pygame.Rect(int(game._professor_run_player_x - 33),
                              H - 178, 66, 100)
    remaining = []
    for item in game._professor_run_items:
        item[2] += item[4] * dt
        hazard_rect = pygame.Rect(int(item[1] - item[3] / 2), int(item[2]),
                                  item[3], item[3])
        if not game._professor_run_over and hazard_rect.colliderect(player_rect):
            _professor_run_play(game, "hit")
            game._professor_run_lives -= 1
            if game._professor_run_lives <= 0:
                _professor_run_finish(game)
        elif item[2] < player_rect.bottom:
            remaining.append(item)
        elif not game._professor_run_over:
            game._professor_run_dodged += 1
            if game._professor_run_dodged % 10 == 0:
                _professor_run_play(game, "score")
    game._professor_run_items = remaining
    # --- 충돌 판정과 회피 개수 계산 끝 ---

    if game._professor_run_over:
        _professor_run_draw_result(game)
        return

    # --- 플레이 화면과 캐릭터 표시 시작 ---
    screen = game.screen
    _professor_run_draw_background(game)
    _professor_run_draw_clock(game)
    pygame.draw.rect(screen, (37, 43, 61), (0, H - 66, W, 66))
    pygame.draw.line(screen, (245, 206, 119), (0, H - 66), (W, H - 66), 4)
    for item in game._professor_run_items:
        image, x, y, size = item[:4]
        screen.blit(image, (int(x - size / 2), int(y)))
    foot_y = H - 66
    facing = "x-" if moving_left and not moving_right else (
        "x+" if moving_right and not moving_left else "y+")
    _professor_run_draw_character(game, int(game._professor_run_player_x), foot_y,
                                  facing, moving_left != moving_right)
    # --- 플레이 화면과 캐릭터 표시 끝 ---

    # --- 기회·기록·난이도 안내 표시 시작 ---
    score = game._professor_run_dodged
    title_panel = pygame.Rect(W // 2 - 220, game.game_back_rect.centery - 44, 440, 88)
    pygame.draw.rect(screen, (27, 33, 50), title_panel, border_radius=16)
    pygame.draw.rect(screen, (245, 206, 119), title_panel, 3, border_radius=16)
    title = game.f_m.render("교수님의 월급 루팡", True, (255, 244, 211))
    screen.blit(title, title.get_rect(center=(title_panel.centerx, title_panel.y + 27)))
    record_text = game.f_s.render("최고 기록 %d개     이번 기록 %d개" %
                                  (game._professor_run_record, score),
                                  True, (255, 221, 143))
    screen.blit(record_text, record_text.get_rect(center=(title_panel.centerx,
                                                          title_panel.y + 63)))
    hud = game.f_m.render("기회 %d" % game._professor_run_lives, True, (255, 255, 255))
    chance_panel = pygame.Rect(18, game.game_back_rect.y, 160, game.game_back_rect.height)
    pygame.draw.rect(screen, (37, 42, 59), chance_panel, border_radius=12)
    screen.blit(hud, hud.get_rect(center=chance_panel.center))
    help_text = game.f_s.render("좌우 이동: ← → 또는 A / D", True,
                                (255, 255, 255))
    screen.blit(help_text, help_text.get_rect(center=(W // 2, H - 24)))
    game.styled_button(game.game_back_rect, "나가기", (91, 142, 168))
    if game._professor_run_elapsed < game._professor_run_difficulty_notice_until:
        notice_panel = pygame.Rect(W // 2 - 255, 145, 510, 86)
        pulse = 0.82 + 0.18 * math.sin(now / 90.0)
        notice_color = (int(245 * pulse), int(125 * pulse), int(91 * pulse))
        pygame.draw.rect(screen, (27, 33, 50), notice_panel, border_radius=16)
        pygame.draw.rect(screen, notice_color, notice_panel, 4, border_radius=16)
        notice = game.f_l.render("난이도 상승!", True, (255, 225, 180))
        screen.blit(notice, notice.get_rect(center=(notice_panel.centerx,
                                                    notice_panel.y + 30)))
        batch_size = min(max(1, game._professor_run_difficulty_level),
                         len(game._professor_run_hazards))
        if game._professor_run_difficulty_level == 1:
            notice_message = "업무 낙하 속도 증가!"
        else:
            notice_message = "업무 %d개씩, 더 빠르게 낙하!" % batch_size
        notice_detail = game.f_s.render(notice_message, True, (255, 238, 220))
        screen.blit(notice_detail, notice_detail.get_rect(
            center=(notice_panel.centerx, notice_panel.y + 63)))
    # --- 기회·기록·난이도 안내 표시 끝 ---
# === 플레이 진행과 화면 그리기 끝 ===

# === 결과 화면과 상금 표시 시작 ===
def _professor_run_draw_result(game):
    screen = game.screen
    screen.blit(game._professor_run_gameover_background, (0, 0))
    prize = game._professor_run_prize
    reward_label = "상금 저장 실패" if prize is None else f"상금 +{prize:,}원"
    reward = game.f_m.render(
        f"피한 업무 {game._professor_run_dodged}개 · {reward_label}",
        True, (255, 244, 205))
    reward_rect = reward.get_rect(center=(W // 2, 455))
    reward_panel = reward_rect.inflate(40, 16)
    pygame.draw.rect(screen, (20, 28, 48), reward_panel)
    pygame.draw.rect(screen, (224, 190, 111), reward_panel, 2)
    screen.blit(reward, reward_rect)

    buttons = (
        (game._professor_run_restart_rect, "다시 시작", (247, 205, 103), (111, 77, 42)),
        (game._professor_run_end_rect, "게임 종료", (154, 190, 225), (53, 73, 110)),
    )
    mouse = pygame.mouse.get_pos()
    for rect, label, light, dark in buttons:
        pygame.draw.rect(screen, (18, 24, 39), rect.move(0, 7))
        pygame.draw.rect(screen, dark, rect)
        pygame.draw.rect(screen, light, rect, 4)
        pygame.draw.rect(screen, (29, 34, 50), rect.inflate(-12, -12), 3)
        shine = (255, 255, 231) if rect.collidepoint(mouse) else light
        pygame.draw.rect(screen, shine, (rect.x + 9, rect.y + 8, rect.width - 18, 5))
        pixel_label, outline = game.button_labels[label]
        text_rect = pixel_label.get_rect(center=rect.center)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            screen.blit(outline, text_rect.move(dx, dy))
        screen.blit(pixel_label, text_rect)
# === 결과 화면과 상금 표시 끝 ===


# === 버튼 글자 이미지와 글꼴 시작 ===
def _pixel_button_label(font, label, foreground, outline):
    text = font.render(label, True, foreground)
    small = (max(1, text.get_width() // 2), max(1, text.get_height() // 2))
    return tuple(pygame.transform.scale(pygame.transform.scale(layer, small), text.get_size())
                 for layer in (text, font.render(label, True, outline)))


def _professor_run_font(size):
    for name in ("malgungothic", "applegothic", "nanumgothic", "notosanscjkkr"):
        path = pygame.font.match_font(name)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size + 6)
# === 버튼 글자 이미지와 글꼴 끝 ===


# === 메인 게임과 연결되는 미니게임 클래스 시작 ===
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.f_xs = _professor_run_font(18)
        self.f_s = _professor_run_font(22)
        self.f_m = _professor_run_font(28)
        self.f_l = _professor_run_font(34)
        self.button_labels = {
            **{label: _pixel_button_label(self.f_l, label, (255, 246, 220), (22, 27, 43))
               for label in ("게임 시작", "나가기")},
            **{label: _pixel_button_label(self.f_l, label, (255, 242, 205), (20, 25, 39))
               for label in ("다시 시작", "게임 종료")},
        }
        self.game_back_rect = pygame.Rect(W - 130, 66, 112, 42)
        self._professor_run_out_channel = None
        self._professor_run_frame_dt = 0.0
        _professor_run_assets(self)
        self._professor_run_active = True
        self._professor_run_bgm_channel = _professor_run_play(self, "bgm")

    def handle(self, event):
        return _professor_run_handle(self, event)

    def update(self, dt):
        self._professor_run_frame_dt = min(max(dt, 0.0), 0.05)

    def styled_button(self, rect, label, color):
        pygame.draw.rect(self.screen, (23, 29, 45), rect.move(0, 4), border_radius=10)
        pygame.draw.rect(self.screen, color, rect, border_radius=10)
        pygame.draw.rect(self.screen, (238, 224, 190), rect, 2, border_radius=10)
        text = self.f_s.render(label, True, (255, 248, 229))
        self.screen.blit(text, text.get_rect(center=rect.center))

    def draw(self):
        _professor_run_draw(self)
# === 메인 게임과 연결되는 미니게임 클래스 끝 ===


# === 미니게임 단독 실행 시작 ===
def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("교수님의 월급 루팡")
    game = Game(screen)
    clock = pygame.time.Clock()
    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for event in pygame.event.get():
            if not game.handle(event):
                running = False
        game.update(dt)
        game.draw()
        pygame.display.flip()
    channel = game._professor_run_out_channel
    while channel is not None and channel.get_busy():
        pygame.time.wait(10)
    pygame.quit()


if __name__ == "__main__":
    main()
# === 미니게임 단독 실행 끝 ===
