# -*- coding: utf-8 -*-
"""
연구실 카드 맞추기
------------------------------------------------------------
- 실행:   pip install pygame   →   python card_match.py
- 카드:   연구실 물건 18종 (책, 연구 노트, 서류, 책 더미, 노트북, 연필, 안경, USB, 서류 가방,
          계산기, 화분, 커피, 키보드, 스탠드 조명, 체크리스트, 손목시계, 마우스, USB 허브)
- 규칙:   카드를 눌러 같은 그림 두 장을 찾으면 점수 + 콤보.  모두 맞추면 다음 스테이지. 6스테이지까지 클리어하면 게임 종료.
- 난이도: 스테이지가 올라갈수록 카드가 늘어남 (2x2 → 2x3 → 3x4 → 4x4 → 4x5 → 5x6).
- 종료:   시간이 다 되거나, 일시정지 메뉴/클리어 화면에서 그만하기를 누르면 게임 종료 창이 뜸 (홈 화면 버튼으로 나감). 점수에 비례해 상금 지급 (professor_save.json 의 "돈"에 누적, "보상배율" 적용)
- 스테이지: 클리어하면 카드 파도타기(왼쪽 아래 → 오른쪽 위) 후 클리어 화면(그만하기 / 다음 버튼). 시작하면 바로 카드 앞면 공개 + 위 바 카운트다운(파란색, 카드가 많을수록 길게) → 다시 뒤집고 플레이
- 일시정지: 플레이 중 ESC → [그만하기] / [계속하기] 선택 (일시정지 중에는 시간이 흐르지 않음)
- 오프닝: 게임 시작 전 오프닝 영상이 나오고, 오른쪽 위 [건너뛰기] 버튼(또는 ESC/Space/Enter)으로 언제든 넘길 수 있음.
          기본은 img 폴더 이미지로 만든 애니메이션. video/intro.mp4 를 넣고 opencv-python 이 설치되어 있으면 그 영상을 재생.
- 이미지 / 소리: 이 파일과 같은 폴더의 img (PNG), sound (WAV) 폴더에서 불러옴 (아래 이미지 섹션 참고).
"""
import json
import math
import os
import random
import sys

import pygame

try:                                   # 오프닝 영상 재생용
    import cv2
except Exception:
    cv2 = None

# ----------------------------------------------------------------------------
# 설정 (여기 숫자만 고치면 난이도/보상 조절)
# ----------------------------------------------------------------------------
W, H = 1100, 720                  # MyLittleProfessor 와 같은 해상도
FPS = 60

GRIDS = [(2, 2), (2, 3), (3, 4), (4, 4), (4, 5), (5, 6)]   # 스테이지 (행, 열) / 순서대로 스테이지 1 ~ 6
SEC_PER_PAIR, BASE_SEC = 6, 15      # 제한시간 = 짝 수 x 6초 + 15초
PREVIEW_PER_CARD, PREVIEW_MIN = 0.25, 2   # 카드 앞면 공개(카운트다운) 시간(초) = 카드 수 x 0.25 (올림), 최소 2초

MATCH_SCORE = 100                   # 기본 점수
COMBO_SCORE = 20                    # 콤보 점수
COMBO_MAX = 5                       # 콤보 점수 최대 20 x 5 (100)
TIME_BONUS = 5                      # 스테이지 클리어 시 남은 시간 1초당 점수
STAGE_BONUS = 50                    # 스테이지 클리어 보너스 (스테이지 x 50)
# 기본 상금 = 점수 (1점 = 1원)
# 실제 상금 = 점수 x 보상배율

WAVE_HOP, WAVE_HOLD = 0.5, 0.35     # 클리어 파도타기: 카드 한 장이 튀어오르는 시간(초) / 끝난 뒤 클리어 창이 뜨기 전 멈춤(초)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(BASE_DIR, "img")
SND_DIR = os.path.join(BASE_DIR, "sound")
SAVE_FILE = os.path.join("..", "..", "career", "professor_save.json")   # src/career/professor_save.json (메인 게임과 공유)
VIDEO_FILE = "video/intro.mp4"      # 이 파일이 있고 opencv-python 이 있으면 오프닝으로 재생

HOVER_SCALE = 0.08                  # 마우스를 올린 카드가 커지는 정도 (0.08 = 8%)
BGM_VOLUME = 0.35                   # 배경음악 크기 (0.0 ~ 1.0).  sound/bgm.wav 반복 재생
SFX_VOLUME = 0.6                    # 효과음 크기 (0.0 ~ 1.0)
CURSOR_HOTSPOT = {"cursor_normal": (5, 10), "cursor_point": (6, 3)}   # 커서 그림에서 실제로 클릭되는 지점(손끝) 위치
SFX_NAMES = ("click", "flip", "match", "combo", "miss", "clear", "over", "spill", "write", "tick", "sigh")   # sound/ 폴더의 wav 파일 이름

# 카드 그림 18종 (img/card/item_이름.png)
KINDS = ["book", "notebook", "document", "books", "laptop", "pen", "glasses", "usb",
         "briefcase", "calc", "plant", "coffee", "keyboard", "lamp", "clipboard", "watch",
         "mouse", "hub"]

KOREAN_FONTS = ["malgungothic", "applegothic", "applesdgothicneo", "nanumgothic", "nanumbarungothic",
                "notosanscjkkr", "notosanskr", "notosanscjk", "notosanscjkkrregular",
                "notosanscjksc", "droidsansfallback", "gulim", "dotum", "unifont"]
TEXT = {
    "title": "연구실 카드 맞추기",
    "start": "시작",
    "rule": "제한 시간 안에 모든 짝을 맞추세요!",
    "pts": "%d점",
    "combo": "콤보",
    "over": "게임 종료",
    "clear": "스테이지 클리어",
    "bonus": "시간 보너스",
    "stagebonus": "클리어 보너스",
    "next": "다음",
    "quit": "그만하기",
    "reached": "도달한 스테이지",
    "earned": "보상",
    "total": "보유 금액",
    "pause": "일시정지",
    "resume": "계속하기",
    "home": "홈 화면",
    "howtodo1": "1. 위치 기억하기",
    "howtodo2": "2. 카드 뒤집기",
    "howtodo3": "3. 같은 그림 찾기",
    "skip": "건너뛰기",
    "sub": ["늦은 저녁 연구실, 교수님이 오늘의 마지막 작업을 하고 계세요.",
            "앗! 교수님이 실수로 서류 더미를 쏟아버리셨어요!",
            "\"어느 게 어느 건지 모르겠네...\" 교수님이 한숨을 쉬세요.",
            "시계는 벌써 6시를 지나고 있어요. 이대로는 퇴근이 어렵겠어요.",
            "같은 자료끼리 짝을 맞춰 정리하고 교수님이 퇴근하실 수 있도록 도와주세요!"],
}


def load_font(size, bold=False):
    for name in KOREAN_FONTS:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            try:
                return pygame.font.Font(path, size)
            except Exception:
                pass
    return pygame.font.Font(None, size + 6)


# ----------------------------------------------------------------------------
# 난이도 계산
# ----------------------------------------------------------------------------
def grid_of(stage):
    return GRIDS[stage-1]  #stage 1 -> GRIDS[0], stage 2 -> GRIDS[1], ... 


def stage_time(stage):
    rows, cols = grid_of(stage)     #행, 열 저장
    card_count = rows * cols            #카드 수

    seconds = (card_count // 2) * SEC_PER_PAIR + BASE_SEC  #제한시간 계산 = 짝 수 x SEC_PER_PAIR + BASE_SEC
    return seconds


def preview_time(card_count):
    seconds = math.ceil(card_count * PREVIEW_PER_CARD)  #math.ceil: 소수점 올림 / seconds = 카드 수 x PREVIEW_PER_CARD 를 올림
    return max(seconds, PREVIEW_MIN)   #seconds가 PREVIEW_MIN인 2 보다 작으면 PREVIEW_MIN 반환, 크면 seconds 그대로 반환


# ----------------------------------------------------------------------------
# 코인 저장
# ----------------------------------------------------------------------------
def save_path():
    return os.path.join(BASE_DIR, SAVE_FILE)


def read_save():
    try:
        with open(save_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_coins():
    try:       
        return int(read_save().get("돈", 0))    #.get("돈", 0)에서 0은 딕셔너리에 "돈" 항목이 없을 때 돌려주는 값
                                                #read_save()에서 "돈" 항목 가져오기, 없으면 0 반환/정수로 변환하여 반환
    except Exception:
        return 0                                #이상한 값이 들어있을 경우 0 반환하여 오류 예방
    

def load_multiplier():
    try:
        mul = int(read_save().get("보상배율", 1))  #저장 파일에서 "보상배율" 가져오기, 없으면 1 반환
        return mul
    except Exception:
        mul = 1  #이상한 값이 들어있을 경우 1 반환
        return mul


def add_coins(base):
    if not os.path.exists(save_path()):
        print("[저장 파일 없음]", save_path(), file=sys.stderr)
        return 0, 0
    prize = int(round(base * load_multiplier()))        #prize와 data가 밖에 있어야 try와 except가 prize,data를 읽을 수 있다.
    data = read_save()
    try:
        total = data.get("돈", 0) + prize
        data["돈"] = total
        data["누적상금"] = data.get("누적상금", 0) + prize
        data["미니게임횟수"] = data.get("미니게임횟수", 0) + 1
        with open(save_path(), "w", encoding="utf-8") as f:     #encoding="utf-8"은 한글 깨짐 방지  #ai코딩
            json.dump(data, f, ensure_ascii=False, indent=2)                                        #ai코딩

    except Exception as error: 
            print("[저장 실패]", error, file=sys.stderr)        #file=sys.stderr -> 에러 메시지용 통로
    return prize, total


def won(n):
    return f"{n:,}원"


# ----------------------------------------------------------------------------
# 이미지 (img 폴더)
#   img/card/   card_front.png (빈 앞면), card_back.png (뒷면), item_종류.png (그림 18종)
#   img/intro/  scene_work / spill / mess / clock / help.png (오프닝 장면 5장)
#   img/ui/     bg, hud, panel, panel_large, btn, btn_hover, bulb_on, bulb_off, coin,
#               howto, combo, bar_track, bar_green, bar_yellow, bar_red, bar_blue (.png)
# ----------------------------------------------------------------------------
def load_img(path):
    """IMG_DIR 아래의 이미지를 불러옴  예) load_img("card/card_back.png")"""
    return pygame.image.load(os.path.join(IMG_DIR, path)).convert_alpha()


def make_face(kind, size):
    """카드 앞면 = card_front.png 위에 item_종류.png 를 겹친 뒤 카드 크기로 줄임"""
    face = load_img("card/card_front.png")
    face.blit(load_img("card/item_" + kind + ".png"), (0, 0))
    return pygame.transform.smoothscale(face, (size, size))


def make_back(size):
    return pygame.transform.smoothscale(load_img("card/card_back.png"), (size, size))


# ----------------------------------------------------------------------------
# 오프닝 (교수님이 서류를 쏟아서 퇴근을 못 하는 이야기)
# ----------------------------------------------------------------------------
SCENE_STARTS = [0.0, 2.6, 5.8, 9.6, 13.4]      # 장면(자막)이 바뀌는 시각(초)
SCENE_SFX = {1: "spill", 2: "sigh", 3: "tick", 4: "match"}   # 장면이 시작될 때 나오는 효과음 (첫 장면은 시작과 함께 "write")
INTRO_TOTAL = 17.6


class AnimIntro:
    """img/intro 장면 5장으로 구성한 17.6초 오프닝"""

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
            self.game.sfx("write")
        for index, name in SCENE_SFX.items():
            if before < SCENE_STARTS[index] <= self.t:
                self.game.sfx(name)
        self.done = self.t >= self.total

    def scene_frame(self, index, elapsed):
        start = SCENE_STARTS[index]
        end = SCENE_STARTS[index + 1] if index + 1 < len(SCENE_STARTS) else self.total
        progress = min(1.0, max(0.0, elapsed / (end - start)))
        ease = progress * progress * (3.0 - 2.0 * progress)
        zoom = 1.015 + 0.025 * ease
        camera_scale = 2                                # 2배 크기로 그려서 반 픽셀 단위로 부드럽게 움직임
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
        self.kind = kind
        self.rect = rect

        self.up = False
        self.matched = False
        self.flip = 0.0         # 0 = 뒷면, 1 = 앞면
        self.wave_delay = 0.0   # 파도타기 시작 후 이 카드가 움직이기까지 기다리는 시간(초)

    def update(self, seconds):                          #카드 뒤집힘 애니메이션
        if self.up or self.matched:                     #target은 목표하는 값. target 0.0이면 뒷면, 1.0이면 앞면
            target = 1.0
        else:
            target = 0.0
        step = seconds * 6

        if self.flip < target:                          #flip이 target보다 작으면 flip 증가
            self.flip = min(self.flip + step, target)   #flip + step이 target보다 크면 target으로 고정
        else:                                           #flip이 target보다 크면 flip 감소
            self.flip = max(self.flip - step, target)   #flip - step이 target보다 작으면 target으로 고정


def layout(rows, cols):
    gap = 10    #카드 사이의 간격 설정
    area = pygame.Rect(30, 112, W - 60, H - 30 - 112)   #카드가 들어갈 영역 설정 (x,y,너비,높이)

    max_w = (area.width - gap * (cols - 1)) // cols   #가로 최대 크기 계산
    max_h = (area.height - gap * (rows - 1)) // rows   #세로 최대 크기 계산
    size = min(max_w, max_h, 130)                      #카드 한 장 크기

    total_w = cols * size + gap * (cols - 1)
    total_h = rows * size + gap * (rows - 1)

    x0 = area.x + (area.width - total_w) // 2           #카드덩어리 x 시작 좌표
    y0 = area.y + (area.height - total_h) // 2          #카드덩어리 y 시작 좌표

    rects = []
    for i in range(rows):
        for j in range(cols):
            card_x = x0 + j * (size + gap)      #card_x, card_y는 카드마다 값이 다르므로 for문 안에서 정의해야 한다.
            card_y = y0 + i * (size + gap)
            rects.append(pygame.Rect(card_x, card_y, size, size))
    return rects


class Game:
    def __init__(self, screen):
        self.screen = screen
        self.sfx_data = {n: pygame.mixer.Sound(os.path.join(SND_DIR, n + ".wav")) for n in SFX_NAMES}
        for snd in self.sfx_data.values():
            snd.set_volume(SFX_VOLUME)
        self.f_sb = load_font(18, True)
        self.f_m = load_font(24, True)
        self.f_l = load_font(44, True)
        self.L = TEXT
        self.faces, self.backs = {}, {}
        UI = "ui/"
        self.ui = {"bg": load_img(UI + "bg.png"), "hud": load_img(UI + "hud.png"),
                   "bulb_on": load_img(UI + "bulb_on.png"), "bulb_off": load_img(UI + "bulb_off.png"),
                   "coin": load_img(UI + "coin.png"), "howto": load_img(UI + "howto.png"), "combo": load_img(UI + "combo.png"),
                   "panel_large": load_img(UI + "panel_large.png")}
        for n in ("track", "green", "yellow", "red", "blue"):               # 시간 / 카운트다운 바
            self.ui["bar_" + n] = load_img(UI + "bar_%s.png" % n)
        self.ui["panel"] = load_img(UI + "panel.png")      # 일시정지 / 클리어 / 게임 종료 창 공통
        self.ui["btn"] = load_img(UI + "btn.png")          # 모든 버튼 공통 (일반 / 마우스 올림)
        self.ui["btn_hover"] = load_img(UI + "btn_hover.png")
        self.ui["cursor_normal"] = load_img(UI + "cursor_normal.png")      # 평상시 마우스 커서 (펼친 손)
        self.ui["cursor_point"] = load_img(UI + "cursor_point.png")        # 카드 위에 올렸을 때 (손가락으로 가리킴)
        pygame.mouse.set_visible(False)                                    # 기본 화살표 커서 숨김
        self.hover_amt = {}                                                # 카드별로 커진 정도 (0 ~ 1)
        self.total_coins = load_coins()
        self.skip_rect = pygame.Rect(W - 250, 16, 230, 56)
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
        pygame.mixer.music.load(os.path.join(SND_DIR, "bgm.wav"))
        pygame.mixer.music.set_volume(BGM_VOLUME)
        pygame.mixer.music.play(-1)                     # 오프닝 시작부터 배경음악 반복 재생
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

    def new_game(self, start=True): #새 게임 시작
        self.paused = False
        self.stage = 1
        self.score = 0
        self.combo = 0
        self.all_clear = False
        self.earned = 0     #상금 초기화
        self.lock = 0.0     #입력 무시 시간 초기화 -> 입력 가능
        if start == True:
            self.start_stage()  #첫 스테이지 만들기

    def start_stage(self):  #스테이지 시작 준비
        #스테이지 준비 (행, 열, 카드 칸, 카드 짝 수)
        rows, cols = grid_of(self.stage)
        rects = layout(rows, cols)  #카드 목록 가져오기
        pairs = rows * cols // 2  #카드 짝 수 계산

        #카드 복사 및 섞기
        order = KINDS[:]    #카드 목록 복사 <- 원본 카드와 섞이지 않도록 별도의 리스트에 저장
        random.shuffle(order)   #카드 섞기

        #카드 짝 수만큼 종류 뽑기
        picked = [] #뽑은 카드 리스트

        for i in range(pairs):
            kind = order[i % len(order)]
            picked.append(kind)

        #카드 두 개로 만들기
        kinds = picked * 2   #뽑은 카드 두 개로 만들기
        random.shuffle(kinds)   #무작위로 섞기

        #카드 생성
        self.cards = []

        for i in range(len(rects)):
            kind = kinds[i]         #카드 종류
            rect = rects[i]         #카드 위치와 크기
            card = Card(kind, rect)
            
            self.cards.append(card)     #카드 목록에 추가

        #시간 제한 설정
        self.time_limit = stage_time(self.stage)
        self.time_left = float(self.time_limit)

        #카드 상태 초기화
        self.up_cards = []
        self.resolve = None
        self.combo = 0

        #모든 카드 앞면으로 뒤집기
        for card in self.cards:
            card.up = True

        #카드 공개 시간 설정
        self.preview_total = float(preview_time(len(self.cards)))
        self.preview_t = self.preview_total

        #공개 상태로 설정
        self.state = "preview"

    def sfx(self, name):    #효과음 재생
        self.sfx_data[name].play()

    def quit_game(self):    #그만하기
        self.end_game(quiet=False)  #quiet=False: 종료 효과음 재생


    def window(self):
        """지금 떠 있는 창의 Rect 와 버튼 Rect 들 (그리기와 클릭 판정에 같이 사용). 버튼은 왼쪽부터 순서대로"""
        if self.paused:
            panel, names = pygame.Rect(0, 0, 560, 400), ("quit", "resume")
        elif self.state == "over":
            panel, names = pygame.Rect(0, 0, 560, 400), ("home",)
        elif self.state == "title":
            panel, names = pygame.Rect(0, 0, 820, 520), ("home", "start")
        elif self.state == "clear":
            panel, names = pygame.Rect(0, 0, 560, 400), ("quit", "next")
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
        """스테이지 클리어: 보너스를 점수에 더하고 파도타기 시작"""
        self.stage_time_bonus = int(self.time_left) * TIME_BONUS
        self.stage_clear_bonus = self.stage * STAGE_BONUS
        self.sfx("clear")
        self.score += self.stage_time_bonus + self.stage_clear_bonus
        rows, cols = grid_of(self.stage)                # 왼쪽 아래 → 오른쪽 위 순서로 카드가 차례로 튀어오름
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
        if self.stage >= len(GRIDS):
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
        if self.state == "wave":                        # 파도타기 중에는 입력 무시
            return True
        if self.paused:                                 # 일시정지 메뉴: 계속하기 / 그만하기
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
                    self.quit_game()                    # 클리어 창 ESC: 그만하기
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
        if self.paused != self.music_paused:            # 일시정지 중에는 배경음악도 멈춤
            self.music_paused = self.paused
            (pygame.mixer.music.pause if self.paused else pygame.mixer.music.unpause)()
        if self.paused:                                 # 일시정지 중에는 시간·카드 애니메이션도 멈춤
            return
        for c in getattr(self, "cards", []):
            c.update(dt)
            goal = 1.0 if self.over_card_one(c, pygame.mouse.get_pos()) else 0.0      # 마우스를 올린 카드는 커지고, 벗어나면 돌아옴
            amt = self.hover_amt.get(c, 0.0)
            self.hover_amt[c] = min(goal, amt + dt * 8) if goal > amt else max(goal, amt - dt * 8)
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
                self.clear_stage()                      # 마지막 짝은 클리어 효과음만 재생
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

    def draw_card(self, c):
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
        grow = self.hover_amt.get(c, 0.0) * HOVER_SCALE                # 마우스를 올리면 살짝 커짐
        w = max(2, int(r.w * sx * (1 + grow)))
        h = int(r.h * (1 + grow))
        if w != r.w or h != r.h:
            img = pygame.transform.smoothscale(img, (w, h))
        if self.state == "wave":                                   # 파도타기: 차례가 된 카드가 위로 튀었다 내려옴
            p = (self.wave_t - c.wave_delay) / WAVE_HOP
            if 0.0 <= p <= 1.0:
                r = r.move(0, -int(math.sin(math.pi * p) * min(30, r.h * 0.25)))
        self.screen.blit(img, (r.centerx - w // 2, r.centery - h // 2))
        box = r.inflate(int(r.w * grow), int(r.h * grow))               # 커진 카드 크기에 맞춘 테두리
        if c.matched:                                                   # 맞춘 카드: 노란 테두리
            pygame.draw.rect(self.screen, (255, 226, 120), box, 4, border_radius=14)

    def draw_hud(self):
        s, L = self.screen, self.L
        s.blit(self.ui["hud"], (0, 0))
        total = len(GRIDS)                                  # 스테이지 진행률: 클리어한 스테이지만큼 전구가 켜짐
        lit = min(self.stage if (self.state in ("clear", "wave") or self.all_clear) else self.stage - 1, total)
        for i in range(total):
            s.blit(self.ui["bulb_on" if i < lit else "bulb_off"], (30 + i * 32, 20))
        self.text(L["pts"] % self.score, self.f_m, (255, 226, 140), midtop=(W // 2, 14))
        amount = self.f_sb.render(won(self.total_coins), True, (255, 220, 120))     # 코인 아이콘 + 보유 금액
        arect = amount.get_rect(topright=(W - 30, 18))
        s.blit(amount, arect)
        coin = self.ui["coin"]
        s.blit(coin, coin.get_rect(midright=(arect.left - 8, arect.centery)))
        if self.combo >= 2:                                 # 점수 아래 콤보 표시
            badge = self.ui["combo"].get_rect(midtop=(W // 2, 43))
            s.blit(self.ui["combo"], badge)
            self.text("%s x%d" % (L["combo"], self.combo), self.f_sb, (255, 235, 225), center=(badge.x + 88, badge.centery))
        if self.state == "preview":                         # 카드 공개 중에는 같은 바가 카운트다운 (파란색)
            frac = max(0.0, self.preview_t / self.preview_total)
        else:
            frac = max(0.0, self.time_left / self.time_limit)
        bar = pygame.Rect(30, 68, W - 60, 22)
        s.blit(self.ui["bar_track"], bar)
        if self.state == "preview":
            fill_img = self.ui["bar_blue"]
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
        last = 134 + sum(steps[:-1]) if lines else 70                        # 제목 중심 ~ 마지막 줄 중심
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
        """화면 전체 + 마우스 커서.  메인 게임(MyLittleProfessor)은 game.draw() 만 부르므로 커서도 여기서 그림"""
        self.draw_scene()
        self.draw_cursor()

    def draw_scene(self):
        s, L = self.screen, self.L
        s.blit(self.ui["bg"], (0, 0))
        if self.state == "intro":
            self.intro.draw(self)
            self.draw_skip()
            return
        if self.state == "title":                           # 소개 창: 제목 → 설명 그림 3단계 → 규칙 → 홈 화면 / 시작
            panel, buttons = self.window()
            s.blit(self.ui["panel_large"], panel)
            self.text(L["title"], self.f_l, (255, 255, 255), center=(panel.centerx, panel.y + 62))
            ix = panel.centerx - self.ui["howto"].get_width() // 2
            iy = panel.y + 104
            s.blit(self.ui["howto"], (ix, iy))
            for cx, key in ((130, "howtodo1"), (380, "howtodo2"), (630, "howtodo3")):      # 그림 속 설명 칸 가운데
                self.text(L[key], self.f_m, (255, 240, 205), center=(ix + cx, iy + 202))
            self.text(L["rule"], self.f_m, (255, 255, 255), center=(panel.centerx, panel.y + 372))
            self.draw_buttons(buttons, {"home": L["home"], "start": L["start"]})
            return

        self.draw_hud()
        for c in self.cards:
            self.draw_card(c)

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

    def over_card_one(self, c, pos):
        """마우스가 이 카드(뒤집을 수 있는 카드) 위에 있는지"""
        return self.state == "play" and not self.paused and not c.up and not c.matched and c.rect.collidepoint(pos)

    def over_card(self, pos):
        """마우스가 뒤집을 수 있는 카드 위에 있는지 """
        if self.state != "play" or self.paused:                  # 카드가 아직 만들어지기 전(오프닝/타이틀)에는 검사하지 않음
            return False
        return any(self.over_card_one(c, pos) for c in self.cards)

    def over_button(self, pos):
        """마우스가 지금 화면의 버튼 위에 있는지 (오프닝의 건너뛰기 버튼 포함)"""
        if self.state == "intro":
            return self.skip_rect.collidepoint(pos)
        _, buttons = self.window()
        return any(rect.collidepoint(pos) for rect in buttons.values())

    def draw_cursor(self):
        """마우스 커서 그림 그리기: 카드나 버튼 위면 손가락, 아니면 펼친 손"""
        if not pygame.mouse.get_focused():
            return
        pos = pygame.mouse.get_pos()
        key = "cursor_point" if self.over_card(pos) or self.over_button(pos) else "cursor_normal"
        hx, hy = CURSOR_HOTSPOT[key]
        self.screen.blit(self.ui[key], (pos[0] - hx, pos[1] - hy))


def main():
    os.chdir(BASE_DIR)                                        # 어디서 실행해도 video 폴더 등을 찾도록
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
                game.end_game()                       # 창을 닫아도 점수는 상금으로 지급
                running = False
            elif not game.handle(e):
                running = False
        game.update(dt)
        game.draw()                                           # 화면 + 마우스 커서
        pygame.display.flip()
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
