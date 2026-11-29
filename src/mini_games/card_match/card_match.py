# -*- coding: utf-8 -*-
"""
연구실 카드 맞추기
------------------------------------------------------------
- 실행:   pip install pygame   →   python card_match.py
- 카드:   연구실 물건 18종 (책, 연구 노트, 서류, 책 더미, 노트북, 연필, 안경, USB, 서류 가방,
          계산기, 화분, 커피, 키보드, 스탠드 조명, 체크리스트, 손목시계, 마우스, USB 허브)
- 규칙:   카드를 눌러 같은 그림 두 장을 찾으면 점수 + 콤보.  모두 맞추면 다음 스테이지. 7스테이지까지 클리어하면 게임 종료.
- 난이도: 스테이지가 올라갈수록 카드가 늘어남 (2x2 → 2x3 → 3x4 → 4x4 → 4x5 → 5x6 → 6x6).
          6x6 에 도달한 뒤에는 스테이지마다 제한시간이 줄어듦.
- 종료:   시간이 다 되거나, 일시정지 메뉴/클리어 화면에서 그만하기를 누르면 게임 종료 창이 뜸 (홈 화면 버튼으로 나감). 점수에 비례해 상금 지급 (professor_save.json 의 "돈"에 누적, "보상배율" 적용)
- 스테이지: 클리어하면 카드 파도타기(왼쪽 아래 → 오른쪽 위) 후 클리어 화면(그만하기 / 다음 버튼). 시작하면 바로 카드 앞면 공개 + 위 바 카운트다운(파란색, 카드가 많을수록 길게) → 다시 뒤집고 플레이
- 일시정지: 플레이 중 ESC → [그만하기] / [계속하기] 선택 (일시정지 중에는 시간이 흐르지 않음)
- 오프닝: 게임 시작 전 오프닝 영상이 나오고, 오른쪽 위 [건너뛰기] 버튼(또는 ESC/Space/Enter)으로 언제든 넘길 수 있음.
          기본은 img 폴더 이미지로 만든 애니메이션. video/intro.mp4 를 넣고 opencv-python 이 설치되어 있으면 그 영상을 재생.
- 이미지: 모든 그림은 이 파일과 같은 폴더의 img 폴더 PNG 를 load_img("폴더/파일.png") 로 불러옴 (아래 이미지 섹션 참고).
"""
import json
import math
import os
import random
import sys

import pygame

try:                                   # 영상 재생용 (없어도 게임은 동작: 기본 애니메이션 오프닝 사용)
    import cv2
except Exception:
    cv2 = None

# ----------------------------------------------------------------------------
# 설정 (여기 숫자만 고치면 난이도/보상 조절)
# ----------------------------------------------------------------------------
W, H = 1100, 720                  # MyLittleProfessor 와 같은 해상도
FPS = 60

GRIDS = [(2, 2), (2, 3), (3, 4), (4, 4), (4, 5), (5, 6), (6, 6)]   # 스테이지별 (행, 열). 마지막이 최대 6x6
SEC_PER_PAIR, BASE_SEC = 6, 15      # 6x6 이전: 제한시간 = 짝 수 x 6초 + 15초
TIME_STEP, MIN_TIME = 10, 45        # 6x6 이후: 스테이지마다 10초씩 감소, 최소 45초
PREVIEW_PER_CARD, PREVIEW_MIN = 0.25, 2   # 카드 앞면을 보여주는 카운트다운(초) = 카드 수 x 0.25 (올림), 최소 2초. 카드가 많을수록 길어짐

MATCH_SCORE = 100                   # 짝 하나당 기본 점수
COMBO_SCORE = 20                    # 연속으로 맞출 때마다 추가되는 점수
COMBO_MAX = 5                       # 콤보 보너스는 최대 +100 (20 x 5) 까지만
TIME_BONUS = 5                      # 스테이지 클리어 시 남은 시간 1초당 점수
STAGE_BONUS = 50                    # 스테이지 클리어 보너스 (스테이지 x 50)
# 기본 상금 = 점수 (1점 = 1원).  실제 상금 = 점수 x 보상배율

SAVE_FILE = os.path.join("..", "..", "career", "professor_save.json")   # src/career/professor_save.json (메인 게임과 공유, 미니게임 폴더에는 따로 만들지 않음)
BGM_VOLUME = 0.35                   # 배경음악 크기 (0.0 ~ 1.0).  파일: sound/bgm.wav (반복 재생)
WAVE_HOP, WAVE_HOLD = 0.5, 0.35      # 클리어 파도타기: 카드 한 장이 튀어오르는 시간(초) / 끝난 뒤 클리어 창이 뜨기 전 멈춤(초)
SFX_VOLUME = 0.6                    # 효과음 크기 (0.0 ~ 1.0)
SFX_NAMES = ("click", "flip", "match", "combo", "miss", "clear", "over", "spill", "write", "tick", "sigh")   # sound/ 폴더의 wav 파일 이름
VIDEO_FILE = "video/intro.mp4"      # 이 파일이 있고 opencv-python 이 있으면 오프닝으로 재생

# 카드 그림 18종 (img/card/item_이름.png).  6x6 (36장) 은 18쌍이라 모든 그림이 한 쌍씩 나옴
KINDS = ["book", "notebook", "document", "books", "laptop", "pen", "glasses", "usb",
         "briefcase", "calc", "plant", "coffee", "keyboard", "lamp", "clipboard", "watch",
         "mouse", "hub"]

KOREAN_FONTS = ["malgungothic", "applegothic", "applesdgothicneo", "nanumgothic", "nanumbarungothic",
                "notosanscjkkr", "notosanskr", "notosanscjk", "notosanscjkkrregular",
                "notosanscjksc", "droidsansfallback", "gulim", "dotum", "unifont"]
KO = {
    "title": "연구실 카드 맞추기", "start": "시작",
    "rule": "제한 시간 안에 모든 짝을 맞추세요!", "pts": "%d점",
    "combo": "콤보", "over": "게임 종료", "clear": "스테이지 클리어", "bonus": "시간 보너스",
    "stagebonus": "클리어 보너스", "next": "다음", "quit": "그만하기",
    "reached": "도달한 스테이지", "earned": "보상", "total": "보유 금액",
    "pause": "일시정지", "resume": "계속하기", "home": "홈 화면",
    "how1": "1. 위치를 기억해요", "how2": "2. 카드를 뒤집어요", "how3": "3. 같은 그림을 찾아요",
    "skip": "건너뛰기",
    "sub": ["늦은 저녁, 연구실. 교수님이 퇴근 전 마지막 작업을 하고 계세요.",
            "앗! 교수님이 실수로 서류 더미를 쏟아버렸어요!",
            "책, 연구 노트, 노트북, 계산기, 서류 가방, 화분... 전부 뒤죽박죽!",
            "다 정리해야 퇴근할 수 있는데... 벌써 6시가 넘었어요.",
            "도와주세요! 같은 자료끼리 짝을 맞춰 정리하면 교수님이 퇴근하실 수 있어요."],
}
EN = {
    "title": "Lab Card Match", "start": "Start",
    "rule": "Match every pair before time runs out!", "pts": "%d pts",
    "combo": "Combo", "over": "Game Over", "clear": "Stage Clear", "bonus": "Time bonus",
    "stagebonus": "Clear bonus", "next": "Next", "quit": "Quit",
    "reached": "Stage reached", "earned": "Reward", "total": "Money",
    "pause": "Paused", "resume": "Resume", "home": "Home",
    "how1": "1. Memorize", "how2": "2. Flip cards", "how3": "3. Find pairs",
    "skip": "Skip",
    "sub": ["Late evening in the lab. The professor is finishing up before heading home.",
            "Oops! The professor accidentally knocked over the stack of documents!",
            "Books, lab notes, laptop, calculator, briefcase, a plant... a total mess!",
            "Everything must be sorted before going home... it's already past 6 PM.",
            "Please help! Match the same items to tidy up so the professor can go home."],
}


def load_font(size, bold=False):
    for name in KOREAN_FONTS:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            try:
                return pygame.font.Font(path, size), True
            except Exception:
                pass
    return pygame.font.Font(None, size + 6), False


# ----------------------------------------------------------------------------
# 난이도 계산
# ----------------------------------------------------------------------------
def grid_of(stage):
    return GRIDS[min(stage, len(GRIDS)) - 1]


def stage_time(stage):
    rows, cols = grid_of(stage)
    base = rows * cols // 2 * SEC_PER_PAIR + BASE_SEC
    extra = max(0, stage - len(GRIDS))                  # 6x6 에 도달한 뒤 지난 스테이지 수
    return max(MIN_TIME, base - extra * TIME_STEP) if extra else base


def preview_time(card_count):
    return max(PREVIEW_MIN, math.ceil(card_count * PREVIEW_PER_CARD))


# ----------------------------------------------------------------------------
# 코인 저장
# ----------------------------------------------------------------------------
def save_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SAVE_FILE)


def read_save():
    try:
        with open(save_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_coins():
    """보유 금액 ("돈")"""
    try:
        return int(read_save().get("돈", 0))
    except Exception:
        return 0


def load_multiplier():
    """상금 배율 ("보상배율"). 없거나 잘못된 값이면 1"""
    try:
        m = float(read_save().get("보상배율", 1))
        return m if m > 0 else 1.0
    except Exception:
        return 1.0


def add_coins(base):
    """기본 상금(점수) x 보상배율 을 "돈"에 더하고 "누적상금", "미니게임횟수"도 갱신.
    다른 항목(직책, 멘탈, 기록 등)은 그대로 둠.  (실제 지급액, 새 보유 금액) 반환"""
    data = read_save()
    if not os.path.exists(save_path()):                 # 저장 파일이 없으면 새로 만들지 않음
        print("[저장 파일 없음]", save_path(), file=sys.stderr)
        return 0, 0
    prize = int(round(base * load_multiplier()))
    try:
        total = int(data.get("돈", 0)) + prize
        data["돈"] = total
        data["누적상금"] = int(data.get("누적상금", 0)) + prize
        data["미니게임횟수"] = int(data.get("미니게임횟수", 0)) + 1
        with open(save_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as exc:
        print("[저장 실패]", exc, file=sys.stderr)
        total = load_coins()
    return prize, total


def won(n):
    return "{:,}원".format(int(n))


# ----------------------------------------------------------------------------
# 이미지 (이 파일과 같은 폴더의 img 폴더 안 PNG)
#   img/card/       card_front.png (빈 앞면), card_back.png (뒷면), item_종류.png (그림 18종)
#   img/intro/      scene_work/spill/mess/clock/help.png (오프닝 장면 5장)
#   img/ui/         bg.png, hud.png, panel.png, bar_*.png, btn.png, btn_hover.png
# ----------------------------------------------------------------------------
IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "img")   # card_match.py 와 같은 폴더의 img


def load_img(path):
    """IMG_DIR 아래의 이미지를 불러옴  예) load_img("card/back.png")"""
    return pygame.image.load(os.path.join(IMG_DIR, path)).convert_alpha()


def make_face(kind, size):
    """카드 앞면 = card_front.png (빈 카드) 위에 item_종류.png (그림, 같은 240x240) 를 그대로 겹친 뒤 카드 크기로 줄임"""
    face = load_img("card/card_front.png")
    face.blit(load_img("card/item_" + kind + ".png"), (0, 0))
    return pygame.transform.smoothscale(face, (size, size))


def make_back(size):
    return pygame.transform.smoothscale(load_img("card/card_back.png"), (size, size))


# ----------------------------------------------------------------------------
# 오프닝 (교수님이 서류를 쏟아서 퇴근을 못 하는 이야기)
# ----------------------------------------------------------------------------
SCENE_STARTS = [0.0, 2.6, 5.8, 9.6, 13.4]      # 자막이 바뀌는 시각(초)
INTRO_TOTAL = 17.6


class AnimIntro:
    """썸네일 스타일의 다섯 장면으로 구성한 17.6초 오프닝."""

    SCENES = ("work", "spill", "mess", "clock", "help")

    def __init__(self, game):
        self.game = game
        self.t = 0.0
        self.total = INTRO_TOTAL
        self.done = False
        self.frames = [
            pygame.transform.scale(load_img("intro/scene_" + name + ".png"), (W, H))
            for name in self.SCENES
        ]
        self.transition = 0.32

    @property
    def progress(self):
        return min(1.0, self.t / self.total)

    def close(self):
        pass

    def update(self, dt):
        before = self.t
        self.t = min(self.total, self.t + max(0.0, dt))
        if before == 0.0 and self.t > 0.0:
            self.game.sfx("write")                      # 첫 장면(책상에서 작업) 필기 소리
        if before < SCENE_STARTS[2] <= self.t:
            self.game.sfx("sigh")                       # 서류가 널린 장면 한숨 소리
        if before < SCENE_STARTS[4] <= self.t:
            self.game.sfx("match")                      # 마지막 장면 카드 맞춤 소리
        if before < SCENE_STARTS[3] <= self.t:
            self.game.sfx("tick")                       # 벽시계를 올려다보는 장면 째깍 소리
        if before < SCENE_STARTS[1] <= self.t:
            self.game.sfx("spill")                      # 서류가 쏟아지는 장면 시작 때 종이 소리
        self.done = self.t >= self.total

    def scene_frame(self, index, elapsed):
        start = SCENE_STARTS[index]
        end = SCENE_STARTS[index + 1] if index + 1 < len(SCENE_STARTS) else self.total
        progress = min(1.0, max(0.0, elapsed / (end - start)))
        ease = progress * progress * (3.0 - 2.0 * progress)
        zoom = 1.015 + 0.025 * ease
        # Render the camera at 2x resolution so it can move in half-pixel steps.
        # Filter scaling to prevent nearest-neighbor pixels from changing size abruptly.
        camera_scale = 2
        width = round(W * zoom * camera_scale)
        height = round(H * zoom * camera_scale)
        enlarged = pygame.transform.smoothscale(self.frames[index], (width, height))
        x = -(width - W * camera_scale) // 2
        y = -(height - H * camera_scale) // 2
        if index == 1 and elapsed < 0.55:
            strength = 1.0 - elapsed / 0.55
            x += round(math.sin(elapsed * 66) * 5 * strength * camera_scale)
            y += round(math.sin(elapsed * 48) * 3 * strength * camera_scale)
        frame = pygame.Surface((W * camera_scale, H * camera_scale))
        frame.blit(enlarged, (x, y))
        return pygame.transform.smoothscale(frame, (W, H))

    def draw_subtitle(self, game, index):
        lines = []
        current = ""
        for word in game.L["sub"][index].split():
            candidate = (current + " " + word).strip()
            if current and game.f_m.size(candidate)[0] > W - 140:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
        line_height = game.f_m.get_linesize()
        height = line_height * len(lines) + 28
        box = pygame.Surface((W - 80, height), pygame.SRCALPHA)
        pygame.draw.rect(box, (35, 16, 10, 225), box.get_rect(), border_radius=7)
        pygame.draw.rect(box, (181, 132, 67, 230), box.get_rect(), 1, border_radius=7)
        top = H - height - 24
        game.screen.blit(box, (40, top))
        for row, line in enumerate(lines):
            game.text(line, game.f_m, (255, 239, 210),
                      center=(W // 2, top + 14 + line_height * row + line_height // 2))

    def draw(self, game):
        index = max(i for i, start in enumerate(SCENE_STARTS) if self.t >= start)
        elapsed = self.t - SCENE_STARTS[index]
        frame = self.scene_frame(index, elapsed)
        if index and elapsed < self.transition:
            previous_duration = SCENE_STARTS[index] - SCENE_STARTS[index - 1]
            previous = self.scene_frame(index - 1, previous_duration)
            frame.set_alpha(round(255 * elapsed / self.transition))
            previous.blit(frame, (0, 0))
            frame = previous
        game.screen.blit(frame, (0, 0))
        self.draw_subtitle(game, index)
        visibility = min(1.0, self.t / 0.5, max(0.0, (self.total - self.t) / 0.6))
        if visibility < 1.0:
            fade = pygame.Surface((W, H), pygame.SRCALPHA)
            fade.fill((0, 0, 0, round(255 * (1.0 - visibility))))
            game.screen.blit(fade, (0, 0))


class VideoIntro:
    """video/intro.mp4 재생 (opencv-python 필요, 소리는 재생하지 않음)"""

    def __init__(self, path):
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            raise RuntimeError("영상을 열 수 없습니다: " + path)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.frames = max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))
        w, h = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        k = min(W / w, H / h)
        self.size = (max(1, int(w * k)), max(1, int(h * k)))
        self.acc, self.done, self.frame, self.n = 0.0, False, None, 0
        self.read()

    @property
    def progress(self):
        return min(1.0, self.n / self.frames)

    def read(self):
        ok, f = self.cap.read()
        if not ok:
            self.done = True
            return
        self.n += 1
        f = cv2.cvtColor(cv2.resize(f, self.size), cv2.COLOR_BGR2RGB)
        self.frame = pygame.image.frombuffer(f.tobytes(), self.size, "RGB")

    def update(self, dt):
        self.acc += dt
        while self.acc >= 1.0 / self.fps and not self.done:
            self.acc -= 1.0 / self.fps
            self.read()

    def close(self):
        self.cap.release()

    def draw(self, game):
        s = game.screen
        s.fill((0, 0, 0))
        if self.frame is not None:
            s.blit(self.frame, self.frame.get_rect(center=(W // 2, H // 2)))


class Card:
    def __init__(self, kind, rect):
        self.kind, self.rect = kind, rect
        self.up = False            # 앞면을 보이게 할지 (목표)
        self.matched = False
        self.flip = 0.0            # 0 = 뒷면, 1 = 앞면 (애니메이션 값)
        self.wave_delay = 0.0      # 클리어 파도타기에서 튀어오르기 시작하는 시각(초)

    def update(self, dt):
        target = 1.0 if (self.up or self.matched) else 0.0
        if self.flip < target:
            self.flip = min(target, self.flip + dt * 6)
        elif self.flip > target:
            self.flip = max(target, self.flip - dt * 6)


def layout(rows, cols):
    area = pygame.Rect(30, 112, W - 60, H - 112 - 30)
    gap = 10
    size = min((area.w - gap * (cols - 1)) // cols, (area.h - gap * (rows - 1)) // rows, 130)
    gw, gh = cols * size + gap * (cols - 1), rows * size + gap * (rows - 1)
    x0, y0 = area.x + (area.w - gw) // 2, area.y + (area.h - gh) // 2
    return [pygame.Rect(x0 + c * (size + gap), y0 + r * (size + gap), size, size)
            for r in range(rows) for c in range(cols)], size


class Game:
    def __init__(self, screen):
        self.screen = screen
        self.f_s, ok = load_font(18)
        SND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound")           # 효과음 (sound/이름.wav)
        self.music_paused = False
        self.sfx_data = {n: pygame.mixer.Sound(os.path.join(SND, n + ".wav")) for n in SFX_NAMES}
        for snd in self.sfx_data.values():
            snd.set_volume(SFX_VOLUME)
        self.f_sb, _ = load_font(18, True)                  # 금액 표시용 굵은 글씨
        self.f_m, _ = load_font(24, True)
        self.f_l, _ = load_font(44, True)
        self.L = KO if ok else EN
        self.faces, self.backs = {}, {}
        UI = "ui/"                       # 배경 / 창 패널 / 버튼 이미지
        self.ui = {"bg": load_img(UI + "bg.png"), "hud": load_img(UI + "hud.png"),
                   "bulb_on": load_img(UI + "bulb_on.png"), "bulb_off": load_img(UI + "bulb_off.png"),
                   "coin": load_img(UI + "coin.png"), "howto": load_img(UI + "howto.png"), "combo": load_img(UI + "combo.png"),
                   "panel_large": load_img(UI + "panel_large.png")}
        for n in ("track", "green", "yellow", "red", "blue"):                  # 시간 / 카운트다운 바
            self.ui["bar_" + n] = load_img(UI + "bar_%s.png" % n)
        self.ui["panel"] = load_img(UI + "panel.png")      # 일시정지 / 스테이지 클리어 / 게임 종료 창 공통
        self.ui["btn"] = load_img(UI + "btn.png")                  # 모든 버튼 공통 (일반 / 마우스 올림)
        self.ui["btn_hover"] = load_img(UI + "btn_hover.png")
        self.state = "title"
        self.paused = False                                 # ESC 일시정지 메뉴가 열려 있는지
        self.total_coins = load_coins()
        self.skip_rect = pygame.Rect(W - 250, 16, 230, 56)           # 건너뛰기 = 시작 버튼과 같은 버튼 이미지
        self.new_game(start=False)
        self.start_intro()

    # ---------------- 오프닝 ----------------
    def start_intro(self):
        self.intro = None
        if cv2 is not None and os.path.exists(VIDEO_FILE):
            try:
                self.intro = VideoIntro(VIDEO_FILE)
            except Exception as exc:
                print("[오프닝 영상]", exc, file=sys.stderr)
        if self.intro is None:
            self.intro = AnimIntro(self)
        self.state = "intro"
        pygame.mixer.music.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound", "bgm.wav"))
        pygame.mixer.music.set_volume(BGM_VOLUME)
        pygame.mixer.music.play(-1)                     # 오프닝이 시작될 때부터 배경음악 반복 재생
        self.music_paused = False

    def finish_intro(self):
        if self.intro:
            self.intro.close()
        self.state = "title"
        self.lock = 0.3

    def draw_skip(self):
        s = self.screen
        self.draw_buttons({"skip": self.skip_rect}, {"skip": self.L["skip"]})
        bar = pygame.Rect(0, H - 6, int(W * self.intro.progress), 6)       # 진행 막대
        pygame.draw.rect(s, (255, 226, 140), bar)

    # ---------------- 진행 ----------------
    def new_game(self, start=True):
        self.paused = False
        self.stage, self.score, self.combo = 1, 0, 0
        self.all_clear = False                              # 마지막 스테이지까지 클리어했는지
        self.earned = 0
        self.lock = 0.0
        if start:
            self.start_stage()

    def start_stage(self):
        rows, cols = grid_of(self.stage)
        rects, self.size = layout(rows, cols)
        pairs = rows * cols // 2
        order = KINDS[:]
        random.shuffle(order)
        kinds = [order[i % len(order)] for i in range(pairs)] * 2      # 카드 그림은 18종, 6x6 이면 18쌍이 모두 다름
        random.shuffle(kinds)
        self.cards = [Card(k, r) for k, r in zip(kinds, rects)]
        self.time_limit = stage_time(self.stage)
        self.time_left = float(self.time_limit)
        self.up_cards, self.resolve = [], None
        self.combo = 0
        for c in self.cards:
            c.up = True                                                # 딜레이 없이 바로 앞면 공개
        self.preview_total = float(preview_time(len(self.cards)))      # 카운트다운(초) = 카드 수에 비례
        self.preview_t = self.preview_total
        self.state = "preview"                                         # 카운트다운이 끝나면 다시 뒤집고 플레이

    def sfx(self, name):
        self.sfx_data[name].play()

    def quit_game(self):
        """그만하기: 지금까지의 점수를 상금으로 지급하고 게임 종료 창을 띄움"""
        self.end_game()

    def window(self):
        """지금 화면에 떠 있는 창의 Rect 와 버튼 Rect 들 (그리기와 클릭 판정에 같이 사용)"""
        if self.paused:
            panel, names = pygame.Rect(0, 0, 560, 400), ("quit", "resume")      # 왼쪽 그만하기 / 오른쪽 계속하기
        elif self.state == "over":
            panel, names = pygame.Rect(0, 0, 560, 400), ("home",)
        elif self.state == "title":
            panel, names = pygame.Rect(0, 0, 820, 520), ("home", "start")      # 왼쪽 홈 화면 / 오른쪽 시작
        elif self.state == "clear":
            panel, names = pygame.Rect(0, 0, 560, 400), ("quit", "next")      # 왼쪽 그만하기 / 오른쪽 다음
        else:
            return None, {}
        panel.center = (W // 2, H // 2)
        w, gap = 230, 24
        x0 = panel.centerx - (w * len(names) + gap * (len(names) - 1)) // 2
        buttons = {n: pygame.Rect(x0 + i * (w + gap), panel.bottom - 88, w, 56) for i, n in enumerate(names)}
        return panel, buttons

    def advance(self):
        if self.lock > 0:
            return
        if self.state == "title":
            self.new_game()

    def end_game(self, quiet=False):
        if self.state in ("preview", "play", "clear", "wave"):
            self.paused = False
            if not quiet:
                self.sfx("over")
            self.state = "over"
            self.earned, self.total_coins = add_coins(self.score)
            self.lock = 0.7

    def clear_stage(self):
        """스테이지 클리어: 보너스를 점수에 더하고 클리어 화면 (그만하기 / 다음 선택)"""
        self.stage_time_bonus = int(self.time_left) * TIME_BONUS
        self.stage_clear_bonus = self.stage * STAGE_BONUS
        self.sfx("clear")
        self.score += self.stage_time_bonus + self.stage_clear_bonus
        rows, cols = grid_of(self.stage)                # 왼쪽 아래 → 오른쪽 위 순서로 카드가 차례로 튀어오름 (파도타기)
        step = min(0.12, 0.7 / max(1, rows + cols - 2))
        for i, c in enumerate(self.cards):
            r, col = divmod(i, cols)
            c.wave_delay = ((rows - 1 - r) + col) * step
        self.wave_t = 0.0
        self.wave_total = (rows + cols - 2) * step + WAVE_HOP + WAVE_HOLD
        self.state = "wave"

    def finish_wave(self):
        """파도타기가 끝나면 클리어 창 (마지막 스테이지면 바로 게임 종료 창)"""
        self.state = "clear"
        if self.stage >= len(GRIDS):                    # 마지막(7) 스테이지까지 클리어하면 바로 게임 종료 창
            self.all_clear = True                       # 마지막 전구도 켜진 채로 종료 창 표시
            self.end_game(quiet=True)

    # ---------------- 입력 ----------------
    def handle(self, e):
        keep = self._handle(e)
        if keep is False:
            pygame.mixer.music.stop()                   # 홈 화면으로 나가면 배경음악도 멈춤
        return keep

    def _handle(self, e):
        if self.state == "intro":                       # 오프닝 중: 건너뛰기 버튼 / ESC / Space / Enter
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN):
                self.finish_intro()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.skip_rect.collidepoint(e.pos):
                self.sfx("click")
                self.finish_intro()
            return True
        if self.state == "wave":                        # 클리어 파도타기 중에는 입력 무시
            return True
        if self.paused:                                 # 일시정지 메뉴: 계속하기 / 홈 화면
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE):
                self.sfx("click")
                self.paused = False
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                _, buttons = self.window()
                if buttons["resume"].collidepoint(e.pos):
                    self.sfx("click")
                    self.paused = False
                elif buttons["quit"].collidepoint(e.pos):
                    self.sfx("click")
                    self.quit_game()
            return True
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.state == "clear":
                    self.sfx("click")
                    self.quit_game()                    # 스테이지 클리어 창 ESC: 그만하기
                    return True
                if self.state in ("preview", "play"):
                    self.sfx("click")
                    self.paused = True                  # 플레이 중 ESC: 일시정지
                    return True
                return False                            # 타이틀 / 게임 종료 화면 ESC: 홈 화면
            if e.key in (pygame.K_RETURN, pygame.K_SPACE) and self.state == "title":
                self.sfx("click")
                self.advance()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.state == "title":
                _, buttons = self.window()
                if buttons["start"].collidepoint(e.pos):
                    self.sfx("click")
                    self.advance()
                elif buttons["home"].collidepoint(e.pos):
                    self.sfx("click")
                    return False                        # 홈 화면으로 나감
            elif self.state == "clear":
                _, buttons = self.window()
                if buttons["next"].collidepoint(e.pos):
                    self.sfx("click")
                    self.stage += 1
                    self.start_stage()
                elif buttons["quit"].collidepoint(e.pos):
                    self.sfx("click")
                    self.quit_game()
            elif self.state == "play":
                self.click(e.pos)
            elif self.state == "over":
                _, buttons = self.window()
                if buttons["home"].collidepoint(e.pos):
                    self.sfx("click")
                    return False
        return True

    def click(self, pos):
        if self.resolve or len(self.up_cards) >= 2:
            return
        for c in self.cards:
            if c.rect.collidepoint(pos) and not c.up and not c.matched:
                c.up = True
                self.sfx("flip")
                self.up_cards.append(c)
                if len(self.up_cards) == 2:
                    same = self.up_cards[0].kind == self.up_cards[1].kind
                    self.resolve = ["match" if same else "miss", 0.45 if same else 0.8]
                return

    # ---------------- 갱신 ----------------
    def update(self, dt):
        self.lock = max(0.0, self.lock - dt)
        if self.state == "intro":
            self.intro.update(dt)
            if self.intro.done:
                self.finish_intro()
            return
        if self.state != "intro" and self.paused != self.music_paused:      # 일시정지 중에는 배경음악도 멈춤
            self.music_paused = self.paused
            (pygame.mixer.music.pause if self.paused else pygame.mixer.music.unpause)()
        if self.paused:                                    # 일시정지 중에는 시간·카드 애니메이션이 멈춤
            return
        for c in getattr(self, "cards", []):
            c.update(dt)
        if self.state == "preview":
            self.preview_t -= dt
            if self.preview_t <= 0:
                for c in self.cards:
                    c.up = False
                self.sfx("flip")
                self.state = "play"
        elif self.state == "wave":
            self.wave_t += dt
            if self.wave_t >= self.wave_total:
                self.finish_wave()
        elif self.state == "play":
            self.time_left -= dt
            if self.resolve:
                self.resolve[1] -= dt
                if self.resolve[1] <= 0:
                    self.finish_pair(self.resolve[0])
                    self.resolve = None
            if self.state == "play" and self.time_left <= 0:
                self.time_left = 0.0
                self.end_game()

    def finish_pair(self, result):
        if result == "match":
            self.combo += 1
            self.score += MATCH_SCORE + COMBO_SCORE * min(self.combo - 1, COMBO_MAX)
            for c in self.up_cards:
                c.matched = True
            if all(c.matched for c in self.cards):
                self.clear_stage()                      # 마지막 짝은 클리어 효과음만
            else:
                self.sfx("combo" if self.combo >= 2 else "match")
        else:
            self.sfx("miss")
            self.combo = 0
            for c in self.up_cards:
                c.up = False
        self.up_cards = []

    # ---------------- 그리기 ----------------
    def text(self, s, font, color, **pos):
        img = font.render(s, True, color)
        self.screen.blit(img, img.get_rect(**pos))

    def draw_card(self, c, hover):
        r = c.rect
        sx = abs(2 * c.flip - 1)
        if c.flip > 0.5:
            key = (c.kind, r.w)
            if key not in self.faces:
                self.faces[key] = make_face(c.kind, r.w)
            img = self.faces[key]
        else:
            if r.w not in self.backs:
                self.backs[r.w] = make_back(r.w)
            img = self.backs[r.w]
        w = max(2, int(r.w * sx))
        if w != r.w:
            img = pygame.transform.smoothscale(img, (w, r.h))
        if self.state == "wave":                                   # 파도타기: 차례가 된 카드가 위로 튀었다 내려옴
            p = (self.wave_t - c.wave_delay) / WAVE_HOP
            if 0.0 <= p <= 1.0:
                r = r.move(0, -int(math.sin(math.pi * p) * min(30, r.h * 0.25)))
        self.screen.blit(img, (r.centerx - w // 2, r.y))
        if c.matched:
            pygame.draw.rect(self.screen, (110, 225, 150), r, 4, border_radius=14)
        elif hover:
            pygame.draw.rect(self.screen, (255, 226, 120), r, 4, border_radius=14)

    def draw_hud(self):
        s, L = self.screen, self.L
        s.blit(self.ui["hud"], (0, 0))
        total = len(GRIDS)                                  # 스테이지 진행률: 전구 (클리어한 스테이지만 불이 켜짐)
        lit = min(self.stage if (self.state in ("clear", "wave") or self.all_clear) else self.stage - 1, total)
        for i in range(total):
            s.blit(self.ui["bulb_on" if i < lit else "bulb_off"], (30 + i * 32, 20))
        if self.stage > total:                               # 마지막 격자 이후의 스테이지 수
            self.text("+%d" % (self.stage - total), self.f_s, (255, 200, 120), midleft=(30 + total * 32 + 2, 33))
        self.text(L["pts"] % self.score, self.f_m, (255, 226, 140), midtop=(W // 2, 14))
        amount = self.f_sb.render(won(self.total_coins), True, (255, 220, 120))     # 보유 금액: 코인 아이콘 + 금액
        arect = amount.get_rect(topright=(W - 30, 18))
        s.blit(amount, arect)
        coin = self.ui["coin"]
        s.blit(coin, coin.get_rect(midright=(arect.left - 8, arect.centery)))
        if self.combo >= 2:                                 # 콤보는 점수 바로 아래
            badge = self.ui["combo"].get_rect(midtop=(W // 2, 43))              # 콤보 표시 이미지 + 글자
            s.blit(self.ui["combo"], badge)
            self.text("%s x%d" % (L["combo"], self.combo), self.f_sb, (255, 235, 225), center=(badge.x + 88, badge.centery))
        if self.state == "preview":                         # 카드 공개 중: 같은 바가 카운트다운으로 줄어듦 (파란색)
            frac = max(0.0, self.preview_t / self.preview_total)
        else:
            frac = max(0.0, self.time_left / self.time_limit)
        bar = pygame.Rect(30, 68, W - 60, 22)
        s.blit(self.ui["bar_track"], bar)                    # 바 틀 이미지
        if self.state == "preview":
            fill_img = self.ui["bar_blue"]                   # 카드 공개 카운트다운: 파란색
        else:
            fill_img = self.ui["bar_green" if frac > 0.4 else "bar_yellow" if frac > 0.2 else "bar_red"]
        fw = int(fill_img.get_width() * frac)                # 남은 비율만큼 채움 이미지를 잘라서 그림
        if fw > 0:
            s.blit(fill_img, (bar.x + 4, bar.y + 4), pygame.Rect(0, 0, fw, fill_img.get_height()))

    def draw_window(self, title, title_color, score, lines):
        """결과 창: 제목 → 큰 점수 → 안내 줄들 → 버튼.  lines = [(글자, 글꼴, 색), ...]"""
        s, L = self.screen, self.L
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 165))
        s.blit(dim, (0, 0))
        panel, buttons = self.window()
        s.blit(self.ui["panel"], panel)
        steps = [38 if font is self.f_m else 30 for _, font, _ in lines]
        last = 134 + sum(steps[:-1]) if lines else 70                        # 제목 중심 기준 마지막 줄 중심의 위치
        half = 19 if lines and lines[-1][1] is self.f_m else 15
        span = 22 + last + half                                              # 제목 윗면 ~ 마지막 줄 아랫면
        area = buttons[next(iter(buttons))].y - panel.y                      # 버튼 위쪽 영역 높이
        ty = panel.y + (area - span) // 2 + 22                               # 글자 덩어리를 그 영역 세로 가운데로
        self.text(title, self.f_l, title_color, center=(panel.centerx, ty))
        self.text(L["pts"] % score, self.f_l, (255, 226, 140), center=(panel.centerx, ty + 70))
        y = ty + 134
        for (txt, font, col), step in zip(lines, steps):
            self.text(txt, font, col, center=(panel.centerx, y))
            y += step
        self.draw_buttons(buttons, {"home": L["home"], "quit": L["quit"], "next": L["next"]})

    def draw_buttons(self, buttons, labels):
        mouse = pygame.mouse.get_pos()
        for name, rect in buttons.items():
            hover = rect.collidepoint(mouse)
            self.screen.blit(self.ui["btn_hover" if hover else "btn"], rect)
            self.text(labels[name], self.f_m, (255, 255, 255), center=rect.center)

    def draw(self):
        s, L = self.screen, self.L
        s.blit(self.ui["bg"], (0, 0))
        if self.state == "intro":
            self.intro.draw(self)
            self.draw_skip()
            return
        if self.state == "title":                           # 소개 창: 제목 → 설명 그림(3단계) → 짧은 설명 → 홈 화면 / 시작
            panel, buttons = self.window()
            s.blit(self.ui["panel_large"], panel)
            self.text(L["title"], self.f_l, (255, 255, 255), center=(panel.centerx, panel.y + 62))
            ix = panel.centerx - self.ui["howto"].get_width() // 2
            iy = panel.y + 104
            s.blit(self.ui["howto"], (ix, iy))
            for cx, key in ((130, "how1"), (380, "how2"), (630, "how3")):      # 그림 안 설명 칸 가운데
                self.text(L[key], self.f_m, (255, 240, 205), center=(ix + cx, iy + 202))
            self.text(L["rule"], self.f_m, (255, 255, 255), center=(panel.centerx, panel.y + 372))
            self.draw_buttons(buttons, {"home": L["home"], "start": L["start"]})
            return

        self.draw_hud()
        mouse = pygame.mouse.get_pos()
        for c in self.cards:
            hover = (self.state == "play" and not self.paused and not c.up and not c.matched and c.rect.collidepoint(mouse))
            self.draw_card(c, hover)

        if self.state == "clear":
            self.draw_window(L["clear"], (150, 240, 170), self.score, [
                ("%s  +%d" % (L["stagebonus"], self.stage_clear_bonus), self.f_sb, (170, 235, 190)),
                ("%s  +%d" % (L["bonus"], self.stage_time_bonus), self.f_sb, (170, 235, 190))])
        elif self.state == "over":
            self.draw_window(L["over"], (255, 150, 150), self.score, [
                ("%s  %d" % (L["reached"], self.stage), self.f_m, (210, 220, 245)),
                ("%s  +%s" % (L["earned"], won(self.earned)), self.f_m, (255, 220, 120)),
                ("%s  %s" % (L["total"], won(self.total_coins)), self.f_m, (255, 220, 120))])
        if self.paused:
            self.draw_pause()

    def draw_pause(self):
        s, L = self.screen, self.L
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        s.blit(dim, (0, 0))
        panel, buttons = self.window()
        s.blit(self.ui["panel"], panel)
        self.text(L["pause"], self.f_l, (255, 255, 255), center=(panel.centerx, panel.y + (buttons["resume"].y - panel.y) // 2))
        self.draw_buttons(buttons, {"resume": L["resume"], "quit": L["quit"]})


def main():
    os.chdir(os.path.dirname(os.path.abspath(__file__)))     # 어디서 실행해도 img 폴더를 찾도록
    pygame.init()
    pygame.display.set_caption("Lab Card Match")
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    game = Game(screen)
    running = True
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                game.end_game()                       # 창을 닫아도 지금까지의 점수는 상금으로 지급
                running = False
            elif not game.handle(e):
                running = False
        game.update(dt)
        game.draw()
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
