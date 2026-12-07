import json
import math
import os
import random
import sys
import tempfile
from pathlib import Path

import pygame


# 게임 설정과 공유 저장 경로 시작
W, H = 1100, 720
MINIGAME_DIR = Path(__file__).resolve().parent
SOURCE_DIR = MINIGAME_DIR.parents[1]
IMAGE_DIR = MINIGAME_DIR / "image"
SOUND_DIR = MINIGAME_DIR / "sound"
BGM_VOLUME = 0.25
CHARACTER_DIR = SOURCE_DIR / "img" / "character"
LEGACY_RECORD_PATH = MINIGAME_DIR / "professor_run_record.json"
BEST_DODGED_KEY = "업무피하기최고기록"

# 미니게임 메뉴와 단독 실행에서 같은 승급 저장 경로를 사용한다
career_dir = str(SOURCE_DIR / "career")
if career_dir not in sys.path:
    sys.path.insert(0, career_dir)
import career_state
# 게임 설정과 공유 저장 경로 끝


# 저장 파일 읽기와 최고 기록 불러오기 시작
def read_save(path):
    with path.open(encoding="utf-8-sig") as save_file:
        data = json.load(save_file)
    if not isinstance(data, dict):
        raise ValueError("저장 데이터는 JSON 객체여야 합니다.")
    return data


def best_dodged(data, key):
    value = data.get(key, 0)
    return value if type(value) is int and value >= 0 else 0


def load_record(game):
    game._professor_run_record = 0
    for path, key in ((career_state.SAVE_PATH, BEST_DODGED_KEY),
                      (LEGACY_RECORD_PATH, "best_dodged")):
        try:
            record = best_dodged(read_save(path), key)
            game._professor_run_record = max(game._professor_run_record, record)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            print("[교수님의 월급 루팡] 최고 기록을 읽지 못했습니다: %s" % exc,
                  file=sys.stderr)
# 저장 파일 읽기와 최고 기록 불러오기 끝


# 직책 배율 계산과 상금 지급 시작
def reward_multiplier(data):
    try:
        multiplier = float(data.get("보상배율", 1))
    except (TypeError, ValueError, OverflowError):
        return 1.0
    return multiplier if math.isfinite(multiplier) and multiplier > 0 else 1.0


def write_save(path, data):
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


def award(game):
    path = career_state.SAVE_PATH
    try:
        if not path.is_file():
            raise FileNotFoundError(path)
        # 승급과 같은 잠금 안에서 상금, 횟수, 최고 기록을 함께 반영한다
        with career_state._file_lock():
            data = read_save(path)
            base_reward = (game._professor_run_dodged // 10) * 1_000
            prize = int(round(base_reward * reward_multiplier(data)))
            for key, increment in (("돈", prize), ("누적상금", prize), ("미니게임횟수", 1)):
                data[key] = int(data.get(key, 0)) + increment
            best = max(game._professor_run_record, best_dodged(data, BEST_DODGED_KEY))
            data[BEST_DODGED_KEY] = best
            write_save(path, data)
        game._professor_run_record = best
        return prize
    except (OSError, ValueError, TypeError, OverflowError) as exc:
        print("[교수님의 월급 루팡] 상금을 저장하지 못했습니다: %s" % exc, file=sys.stderr)
        return None
# 직책 배율 계산과 상금 지급 끝


# 배경음과 효과음 시작
def load_audio(game):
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


def play_sound(game, name):
    sound = game._professor_run_sounds.get(name)
    if sound is not None:
        return sound.play(loops=-1 if name in ("bgm", "gameover") else 0)
    return None


def stop_bgm(game):
    channel = game._professor_run_bgm_channel
    if channel is not None:
        channel.stop()
    game._professor_run_bgm_channel = None


def stop_gameover(game):
    channel = game._professor_run_gameover_channel
    if channel is not None:
        channel.stop()
    game._professor_run_gameover_channel = None
# 배경음과 효과음 끝


# 한 판 종료와 기록 확정 시작
def finish_game(game):
    if not game._professor_run_started or game._professor_run_over:
        return
    game._professor_run_over = True
    stop_bgm(game)
    if game._professor_run_lives <= 0:
        game._professor_run_gameover_channel = play_sound(game, "gameover")
    game._professor_run_record = max(game._professor_run_record, game._professor_run_dodged)
    game._professor_run_prize = award(game)
# 한 판 종료와 기록 확정 끝


# 이미지와 버튼 영역 준비 시작
def load_assets(game):
    try:
        # 인트로, 결과 배경
        intro_path = IMAGE_DIR / "professor_run_intro.png"
        intro_image = pygame.image.load(str(intro_path)).convert()
        game._professor_run_intro_background = pygame.transform.smoothscale(intro_image, (W, H))

        gameover_path = IMAGE_DIR / "professor_run_gameover.png"
        gameover_image = pygame.image.load(str(gameover_path)).convert()
        game._professor_run_gameover_background = pygame.transform.smoothscale(gameover_image, (W, H))

        # 시간대별 배경
        background_name = ("office_morning.png", "office_afternoon.png", "office_sunset.png", "office_night.png")
        game._professor_run_backgrounds = []
        for filename in background_name:
            image = pygame.image.load(str(IMAGE_DIR / filename)).convert()
            background = pygame.transform.smoothscale(image, (W, H - 66))
            game._professor_run_backgrounds.append(background)

        # 업무 낙하 이미지
        hazard_name = ("work_phone.png", "work_email.png", "admin_documents.png")
        game._professor_run_hazards = []
        for filename in hazard_name:
            image = pygame.image.load(str(IMAGE_DIR / filename)).convert_alpha()
            game._professor_run_hazards.append(image)

        # 캐릭터 이미지
        game._professor_run_character_sprites = {}
        for facing in ("down", "left", "right"):
            for frame in range(3):
                filename = f"chara_{facing}_{frame}.png"
                image = pygame.image.load(str(CHARACTER_DIR / filename)).convert_alpha()
                sprite = pygame.transform.scale(image, (81, 153))
                game._professor_run_character_sprites[(facing, frame)] = sprite

        shadow_path = CHARACTER_DIR / "shadow.png"
        shadow = pygame.image.load(str(shadow_path)).convert_alpha()
        game._professor_run_shadow = pygame.transform.smoothscale(shadow, (76, 24))

    except (FileNotFoundError, pygame.error) as exc:
        raise RuntimeError(f"교수님의 월급루팡 이미지 파일을 불러오지 못했습니다: {exc}") from exc

    # 버튼 영역 준비
    game._professor_run_start_rect = pygame.Rect(W // 2 - 170, 535, 340, 52)
    game._professor_run_intro_exit_rect = pygame.Rect(W // 2 - 170, 593, 340, 52)
    game._professor_run_restart_rect = pygame.Rect(118, 488, 220, 76)
    game._professor_run_end_rect = pygame.Rect(W - 338, 488, 220, 76)

    load_audio(game)
    load_record(game)
    reset_game(game)
# 이미지와 버튼 영역 준비 끝


# 새 판 초기화와 재시작 시작
def reset_game(game):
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


def restart_game(game):
    stop_gameover(game)
    reset_game(game)
    game._professor_run_started = True
    play_sound(game, "start")
    if game._professor_run_bgm_channel is None:
        game._professor_run_bgm_channel = play_sound(game, "bgm")
    if game._professor_run_bgm_channel is not None:
        game._professor_run_bgm_channel.set_volume(BGM_VOLUME)
# 새 판 초기화와 재시작 끝


# 키보드와 마우스 입력 처리 시작
def handle_event(game, event):
    if not game._professor_run_active or event.type == pygame.QUIT:
        stop_bgm(game)
        stop_gameover(game)
        return False

    # 키보드 입력
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            finish_game(game)
            stop_bgm(game)
            stop_gameover(game)
            game._professor_run_active = False
            return False
        
        if not game._professor_run_started:
            if (event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER):
                restart_game(game)

        elif game._professor_run_over:
            if (event.key == pygame.K_r or event.key == pygame.K_SPACE or event.key == pygame.K_RETURN):
                restart_game(game)

    # 마우스 입력
    if event.type == pygame.MOUSEBUTTONDOWN:
        if event.button != 1:
            return True

        mouse_x, mouse_y = event.pos

        if not game._professor_run_started:
            if game._professor_run_intro_exit_rect.collidepoint(mouse_x, mouse_y):
                stop_bgm(game)
                game._professor_run_out_channel = play_sound(game, "out")
                game._professor_run_active = False
                return False
            
            if game._professor_run_start_rect.collidepoint(mouse_x, mouse_y):
                restart_game(game)

        elif game._professor_run_over:
            if game._professor_run_end_rect.collidepoint(mouse_x, mouse_y):
                stop_gameover(game)
                game._professor_run_out_channel = play_sound(game, "out")
                game._professor_run_active = False
                return False
            
            if game._professor_run_restart_rect.collidepoint(mouse_x, mouse_y):
                restart_game(game)

        elif game.game_back_rect.collidepoint(mouse_x, mouse_y):
                finish_game(game)
                game._professor_run_out_channel = play_sound(game, "out")
                game._professor_run_active = False
                return False
            
    return True
# 키보드와 마우스 입력 처리 끝


# 캐릭터 그리기 시작
def draw_character(game, x, foot_y, facing, moving):
    direction = {"x-": "left", "x+": "right"}.get(facing, "down")
    frame = (0, 1, 0, 2)[int(game._professor_run_elapsed * 8) % 4] if moving else 0
    sprite = game._professor_run_character_sprites[(direction, frame)]
    game.screen.blit(game._professor_run_shadow,
                     game._professor_run_shadow.get_rect(midbottom=(x, foot_y + 3)))
    game.screen.blit(sprite, sprite.get_rect(midbottom=(x, foot_y)))
# 캐릭터 그리기 끝


# 시간대별 배경 전환 시작
def draw_background(game):
    fade_duration = 12.0
    elapsed = game._professor_run_elapsed
    if elapsed < 180.0:
        stage = 0
        next_stage = None
    else:
        cycle_duration = 540.0
        cycle_elapsed = (elapsed - 180.0) % cycle_duration
        transition_stages = ((0, 1), (1, 2), (2, 3),
                             (3, 2), (2, 1), (1, 0))
        transition_index = int(cycle_elapsed // 90.0)
        transition_progress = cycle_elapsed % 90.0
        from_stage, to_stage = transition_stages[transition_index]
        if transition_progress < fade_duration:
            stage = from_stage
            next_stage = to_stage
        else:
            stage = to_stage
            next_stage = None

    screen = game.screen
    screen.blit(game._professor_run_backgrounds[stage], (0, 0))
    if next_stage is not None:
        next_background = game._professor_run_backgrounds[next_stage]
        alpha = int(255 * transition_progress / fade_duration)
        next_background.set_alpha(alpha)
        screen.blit(next_background, (0, 0))
        next_background.set_alpha(None)
# 시간대별 배경 전환 끝


# 시계 표시 시작
def draw_clock(game):
    screen = game.screen
    scale_y = (H - 66) / H
    center_x = 968
    center_y = int(240 * scale_y)
    clock_center = (center_x, center_y)

    # 시계판 원
    clock_face = pygame.Rect(0, 0, 150, int(178 * scale_y))
    clock_face.center = clock_center
    clock_border = clock_face.inflate(14, int(14 * scale_y))

    pygame.draw.ellipse(screen, (43, 48, 69), clock_border)
    pygame.draw.ellipse(screen, (211, 218, 210), clock_face)
    pygame.draw.ellipse(screen, (87, 91, 108), clock_face, 3)

    # 시계의 숫자
    for number in range(1, 13):
        angle = math.radians(number * 30)
        number_x = center_x + math.sin(angle) * 61
        number_y = center_y - math.cos(angle) * 73 * scale_y
        number_text = game.f_xs.render(str(number), True, (38, 42, 59))
        number_rect = number_text.get_rect(center=(int(number_x), int(number_y)))
        screen.blit(number_text, number_rect)

    # 바늘 위치 변화
    clock_minutes = (9 * 60 + game._professor_run_elapsed * 2) % (12 * 60)
    minute_angle = math.radians((clock_minutes % 60) * 6)
    hour_angle = math.radians((clock_minutes / 60.0) * 30)

    minute_x = center_x + math.sin(minute_angle) * 64
    minute_y = center_y - math.cos(minute_angle) * 78 * scale_y
    hour_x = center_x + math.sin(hour_angle) * 45
    hour_y = center_y - math.cos(hour_angle) * 55 * scale_y

    # 바늘 표시
    hand_color = (31, 35, 51)
    pygame.draw.line(screen, hand_color, clock_center, (int(hour_x), int(hour_y)), 7)
    pygame.draw.line(screen, hand_color, clock_center, (int(minute_x), int(minute_y)), 4)
    pygame.draw.circle(screen, hand_color, clock_center, 6)
# 시계 표시 끝


# 플레이 진행과 화면 그리기 시작
def draw_game(game):
    if not game._professor_run_active:
        return

    # 인트로 화면 시작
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
    # 인트로 화면 끝

    if game._professor_run_over:
        draw_result(game)
        return

    # 캐릭터 좌우 이동과 화면 경계 시작
    now = pygame.time.get_ticks()
    dt = game._professor_run_frame_dt
    game._professor_run_frame_dt = 0.0
    key = pygame.key.get_pressed()
    moving_left = False
    moving_right = False

    game._professor_run_elapsed += dt

    if key[pygame.K_LEFT] or key[pygame.K_a]:
        game._professor_run_player_x -= 330 * dt
        moving_left = True

    if key[pygame.K_RIGHT] or key[pygame.K_d]:
        game._professor_run_player_x += 330 * dt
        moving_right = True

    game._professor_run_player_x = max(80, min(W - 80, game._professor_run_player_x))
    # 캐릭터 좌우 이동과 화면 경계 끝

    # 난이도 상승과 업무 생성 시작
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
    # 난이도 상승과 업무 생성 끝

    # 충돌 판정과 회피 개수 계산 시작
    player_rect = pygame.Rect(int(game._professor_run_player_x - 33),
                              H - 178, 66, 100)
    remaining = []
    for item in game._professor_run_items:
        item[2] += item[4] * dt
        hazard_rect = pygame.Rect(int(item[1] - item[3] / 2), int(item[2]),
                                  item[3], item[3])
        if not game._professor_run_over and hazard_rect.colliderect(player_rect):
            play_sound(game, "hit")
            game._professor_run_lives -= 1
            if game._professor_run_lives <= 0:
                finish_game(game)
        elif item[2] < player_rect.bottom:
            remaining.append(item)
        elif not game._professor_run_over:
            game._professor_run_dodged += 1
            if game._professor_run_dodged % 10 == 0:
                play_sound(game, "score")
    game._professor_run_items = remaining
    # 충돌 판정과 회피 개수 계산 끝

    if game._professor_run_over:
        draw_result(game)
        return

    # 플레이 화면과 캐릭터 표시 시작
    screen = game.screen
    draw_background(game)
    draw_clock(game)
    pygame.draw.rect(screen, (37, 43, 61), (0, H - 66, W, 66))
    pygame.draw.line(screen, (245, 206, 119), (0, H - 66), (W, H - 66), 4)
    for item in game._professor_run_items:
        image, x, y, size = item[:4]
        screen.blit(image, (int(x - size / 2), int(y)))
    foot_y = H - 66
    facing = "x-" if moving_left and not moving_right else (
        "x+" if moving_right and not moving_left else "y+")
    draw_character(game, int(game._professor_run_player_x), foot_y,
                   facing, moving_left != moving_right)
    # 플레이 화면과 캐릭터 표시 끝

    # 기회·기록·난이도 안내 표시 시작
    score = game._professor_run_dodged

    # 제목과 기록 패널 시작
    title_panel = pygame.Rect(W // 2 - 220, game.game_back_rect.centery - 44, 440, 88)
    pygame.draw.rect(screen, (27, 33, 50), title_panel, border_radius=16)
    pygame.draw.rect(screen, (245, 206, 119), title_panel, 3, border_radius=16)

    title = game.f_m.render("교수님의 월급 루팡", True, (255, 244, 211))
    title_rect = title.get_rect(center=(title_panel.centerx, title_panel.y + 27))
    screen.blit(title, title_rect)

    record_message = f"최고 기록 {game._professor_run_record}개    이번 기록 {score}개"
    record_text = game.f_s.render(record_message, True, (255, 221, 143))
    record_rect = record_text.get_rect(center=(title_panel.centerx, title_panel.y + 63))
    screen.blit(record_text, record_rect)

    # 남은 기회 표시
    chance_panel = pygame.Rect(18, game.game_back_rect.y, 160, game.game_back_rect.height)
    pygame.draw.rect(screen, (37, 42, 59), chance_panel, border_radius=12)

    chance_message = "기회 " + str(game._professor_run_lives)
    chance_text = game.f_m.render(chance_message, True, (255, 255, 255))
    chance_text_rect = chance_text.get_rect(center=chance_panel.center)
    screen.blit(chance_text, chance_text_rect)

    # 조작 안내랑 나가기 버튼 표시
    help_text = game.f_xs.render("좌우 이동: ← → / A D", True, (255, 255, 255))
    help_text_rect = help_text.get_rect(center=(W // 2, H - 24))
    screen.blit(help_text, help_text_rect)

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
    # 기회·기록·난이도 안내 표시 끝
# 플레이 진행과 화면 그리기 끝

# 결과 화면과 상금 표시 시작
def draw_result(game):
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
    guide = game.f_xs.render("다시 시작·Enter / R / Space        나가기·ESC", True, (255, 244, 205))
    guide_rect = guide.get_rect(center=(W // 2, H - 24))
    screen.blit(guide, guide_rect)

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
# 결과 화면과 상금 표시 끝


# 버튼 글자 이미지와 글꼴 시작
def pixel_button_label(font, label, foreground, outline):
    text = font.render(label, True, foreground)
    small = (max(1, text.get_width() // 2), max(1, text.get_height() // 2))
    return tuple(pygame.transform.scale(pygame.transform.scale(layer, small), text.get_size())
                 for layer in (text, font.render(label, True, outline)))


def load_font(size):
    for name in ("malgungothic", "applegothic", "nanumgothic", "notosanscjkkr"):
        path = pygame.font.match_font(name)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size + 6)
# 버튼 글자 이미지와 글꼴 끝


# 메인 게임과 연결되는 미니게임 클래스 시작
class Game:
    def __init__(self, screen):
        self.screen = screen
        self.f_xs = load_font(18)
        self.f_s = load_font(22)
        self.f_m = load_font(28)
        self.f_l = load_font(34)
        self.button_labels = {
            **{label: pixel_button_label(self.f_l, label, (255, 246, 220), (22, 27, 43))
               for label in ("게임 시작", "나가기")},
            **{label: pixel_button_label(self.f_l, label, (255, 242, 205), (20, 25, 39))
               for label in ("다시 시작", "게임 종료")},
        }
        self.game_back_rect = pygame.Rect(W - 130, 66, 112, 42)
        self._professor_run_out_channel = None
        self._professor_run_frame_dt = 0.0
        load_assets(self)
        self._professor_run_active = True
        self._professor_run_bgm_channel = play_sound(self, "bgm")

    def handle(self, event):
        return handle_event(self, event)

    def update(self, dt):
        self._professor_run_frame_dt = min(max(dt, 0.0), 0.05)

    def styled_button(self, rect, label, color):
        pygame.draw.rect(self.screen, (23, 29, 45), rect.move(0, 4), border_radius=10)
        pygame.draw.rect(self.screen, color, rect, border_radius=10)
        pygame.draw.rect(self.screen, (238, 224, 190), rect, 2, border_radius=10)
        text = self.f_s.render(label, True, (255, 248, 229))
        self.screen.blit(text, text.get_rect(center=rect.center))

    def draw(self):
        draw_game(self)
# 메인 게임과 연결되는 미니게임 클래스 끝


# 미니게임 단독 실행 시작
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
# 미니게임 단독 실행 끝
