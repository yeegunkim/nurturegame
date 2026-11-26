# -*- coding: utf-8 -*-
"""
연구실 카드 맞추기
------------------------------------------------------------
- 실행:   pip install pygame   →   python card_match.py
- 카드:   연구실 물건 18종 (책, 연구 노트, 서류, 책 더미, 노트북, 연필, 안경, USB, 서류 가방,
          계산기, 화분, 커피, 키보드, 스탠드 조명, 체크리스트, 손목시계, 마우스, USB 허브)
- 규칙:   카드를 눌러 같은 그림 두 장을 찾으면 점수 + 콤보.  모두 맞추면 다음 스테이지.
- 난이도: 스테이지가 올라갈수록 카드가 늘어남 (2x2 → 2x3 → 3x4 → 4x4 → 4x5 → 5x6 → 6x6).
          6x6 에 도달한 뒤에는 스테이지마다 제한시간이 줄어듦.
- 종료:   시간이 다 되거나 ESC 를 누르면 게임 종료 → 점수에 비례해 상금 지급 (professor_save.json 의 "돈"에 누적, "보상배율" 적용)
- 오프닝: 게임 시작 전 오프닝 영상이 나오고, 오른쪽 위 [건너뛰기] 버튼(또는 ESC/Space/Enter)으로 언제든 넘길 수 있음.
          기본은 img 폴더 이미지로 만든 애니메이션. video/intro.mp4 를 넣고 opencv-python 이 설치되어 있으면 그 영상을 재생.
- 이미지: 모든 그림은 img 폴더의 PNG 를 pygame.image.load("img/...") 로 불러옴 (아래 이미지 섹션 참고).
          교수님 도트 이미지(18x34)는 img/professor/ 의 파일을 바꾸면 됨.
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
PREVIEW_BASE = 2.0                  # 시작할 때 카드를 미리 보여주는 시간(초). 스테이지가 오를수록 짧아짐

MATCH_SCORE = 100                   # 짝 하나당 기본 점수
COMBO_SCORE = 20                    # 연속으로 맞출 때마다 추가되는 점수
COMBO_MAX = 5                       # 콤보 보너스는 최대 +100 (20 x 5) 까지만
TIME_BONUS = 5                      # 스테이지 클리어 시 남은 시간 1초당 점수
STAGE_BONUS = 50                    # 스테이지 클리어 보너스 (스테이지 x 50)
# 기본 상금 = 점수 (1점 = 1원).  실제 상금 = 점수 x 보상배율

SAVE_FILE = os.path.join("..", "..", "career", "professor_save.json")   # src/career/professor_save.json (메인 게임과 공유, 미니게임 폴더에는 따로 만들지 않음)
VIDEO_FILE = "video/intro.mp4"      # 이 파일이 있고 opencv-python 이 있으면 오프닝으로 재생

BG = (28, 34, 50)
CREAM = (250, 246, 232)
INK = (44, 52, 78)

# 카드 그림 18종 (img/card/face_이름.png).  6x6 (36장) 은 18쌍이라 모든 그림이 한 쌍씩 나옴
KINDS = ["book", "notebook", "document", "books", "laptop", "pen", "glasses", "usb",
         "briefcase", "calc", "plant", "coffee", "keyboard", "lamp", "clipboard", "watch",
         "mouse", "hub"]

KOREAN_FONTS = ["malgungothic", "applegothic", "applesdgothicneo", "nanumgothic", "nanumbarungothic",
                "notosanscjkkr", "notosanskr", "notosanscjk", "notosanscjkkrregular",
                "notosanscjksc", "droidsansfallback", "gulim", "dotum", "unifont"]
KO = {
    "title": "연구실 카드 맞추기", "start": "클릭 또는 Enter 로 시작",
    "rule": "같은 그림 두 장을 찾아보세요!", "stage": "스테이지", "score": "점수", "time": "시간",
    "combo": "콤보", "coins": "보유", "clear": "스테이지 클리어!", "bonus": "시간 보너스",
    "stagebonus": "클리어 보너스", "next": "클릭하면 다음 스테이지", "over": "게임 종료",
    "reached": "도달한 스테이지", "earned": "획득 상금", "total": "보유 금액", "mult": "보상배율",
    "retry": "클릭 또는 R: 다시 하기   /   ESC: 종료", "hint": "ESC: 게임 끝내기",
    "memo": "카드를 기억하세요!", "timeup": "시간 종료!", "ended": "게임을 끝냈어요",
    "skip": "건너뛰기", "please": "부탁해요!",
    "sub": ["늦은 저녁, 연구실. 교수님이 퇴근 전 마지막 작업을 하고 계세요.",
            "앗! 교수님이 실수로 서류 더미를 쏟아버렸어요!",
            "책, 연구 노트, 노트북, 계산기, 서류 가방, 화분... 전부 뒤죽박죽!",
            "다 정리해야 퇴근할 수 있는데... 벌써 6시가 넘었어요.",
            "도와주세요! 같은 자료끼리 짝을 맞춰 정리하면 교수님이 퇴근하실 수 있어요."],
}
EN = {
    "title": "Lab Card Match", "start": "Click or press Enter to start",
    "rule": "Find two cards with the same picture!", "stage": "Stage", "score": "Score", "time": "Time",
    "combo": "Combo", "coins": "Money", "clear": "Stage Clear!", "bonus": "Time bonus",
    "stagebonus": "Clear bonus", "next": "Click for next stage", "over": "Game Over",
    "reached": "Stage reached", "earned": "Prize", "total": "Money", "mult": "Multiplier",
    "retry": "Click or R: retry   /   ESC: quit", "hint": "ESC: end game",
    "memo": "Memorize the cards!", "timeup": "Time's up!", "ended": "You ended the game",
    "skip": "Skip", "please": "Please help!",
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


def preview_time(stage):
    return max(0.8, PREVIEW_BASE - 0.1 * stage)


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
#   img/card/       face_종류.png (앞면 18종), back.png (뒷면)
#   img/intro/      room.png(연구실 배경), stack.png(서류 더미), page_0~2.png(서류),
#                   item_종류.png(카드와 같은 18종 물건), bubble.png(말풍선)
#   img/professor/  professor_방향_단계.png (방향: down/left/right/up, 단계: 0~2) + professor_shadow.png
#   img/button/     skip.png, skip_hover.png
# ----------------------------------------------------------------------------
def load_img(path):
    return pygame.image.load(path).convert_alpha()


def make_face(kind, size):
    return pygame.transform.smoothscale(load_img("img/card/face_" + kind + ".png"), (size, size))


def make_back(size):
    return pygame.transform.smoothscale(load_img("img/card/back.png"), (size, size))


# ----------------------------------------------------------------------------
# 오프닝 (교수님이 서류를 쏟아서 퇴근을 못 하는 이야기)
# ----------------------------------------------------------------------------
SCENE_STARTS = [0.0, 2.6, 5.8, 9.6, 13.4]      # 자막이 바뀌는 시각(초)
INTRO_TOTAL = 17.6
IOX, IOY = 70, -60                              # room.png 를 1100x720 으로 맞추며 생긴 이동량 (오프닝 물체 좌표에 더함)
PROF_Y = 580                                    # 교수님 발 위치(세로)
PROF_SCALE = 8                                  # 18x34 도트 이미지를 몇 배로 키워서 그릴지
STACK_POS = (232 + IOX, 481 + IOY)                          # 서류 더미 그림 위치
FACINGS = ("down", "left", "right", "up")       # 정면 / 왼쪽 / 오른쪽 / 뒷모습
STEPS = (0, 1, 0, 2)                            # 걷기 순서: 서기 → 왼발 → 서기 → 오른발
# 교수님 움직임: (시작 초, 끝 초, 시작 x, 끝 x, 보는 방향)  x 가 바뀌면 걷고, 같으면 서 있음
PLAN = [
    (0.0, 2.6, 395 + IOX, 395 + IOX, "left"),      # 책상에서 작업
    (2.6, 5.8, 395 + IOX, 395 + IOX, "down"),      # 서류를 쏟고 깜짝 놀람
    (5.8, 8.2, 395 + IOX, 650 + IOX, "right"),     # 어쩔 줄 몰라 서성임
    (8.2, 9.6, 650 + IOX, 650 + IOX, "down"),
    (9.6, 11.0, 650 + IOX, 500 + IOX, "left"),     # 벽시계 아래로 가서
    (11.0, 13.4, 500 + IOX, 500 + IOX, "up"),      # 시계를 올려다봄 (뒷모습)
    (13.4, 14.4, 500 + IOX, 450 + IOX, "left"),    # 플레이어 쪽으로 돌아옴
    (14.4, 999.0, 450 + IOX, 450 + IOX, "down"),   # 정면을 보고 부탁
]


def load_professor():
    """img/professor/professor_방향_단계.png (방향 4 x 걷기 3단계) 와 그림자를 불러와 PROF_SCALE 배로 키움"""
    frames = {}
    for f in FACINGS:
        for st in range(3):
            img = load_img("img/professor/professor_%s_%d.png" % (f, st))
            frames[(f, st)] = pygame.transform.scale(
                img, (img.get_width() * PROF_SCALE, img.get_height() * PROF_SCALE))
    sh = load_img("img/professor/professor_shadow.png")
    k = PROF_SCALE / 2.5
    shadow = pygame.transform.smoothscale(sh, (round(sh.get_width() * k), round(sh.get_height() * k)))
    return frames, shadow


class AnimIntro:
    """오프닝 애니메이션 (영상 파일이 없을 때 사용). 모든 그림은 img 폴더의 PNG"""

    def __init__(self, game):
        self.t, self.done, self.burst = 0.0, False, False
        self.total = INTRO_TOTAL
        self.room = load_img("img/intro/room.png")
        self.stack = load_img("img/intro/stack.png")
        self.bubble = load_img("img/intro/bubble.png")
        self.prof, self.shadow = load_professor()
        self.sweat = load_img("img/intro/sweat.png")
        pages = [load_img("img/intro/page_%d.png" % i) for i in range(3)]
        sources = [pages[i % 3] for i in range(10)] + [load_img("img/intro/item_" + k + ".png") for k in KINDS]
        rnd = random.Random(11)
        self.objs = []
        for img in sources:
            self.objs.append({"img": img, "x": rnd.uniform(205, 285) + IOX, "y": 490.0 + IOY,
                              "vx": rnd.uniform(60, 520), "vy": rnd.uniform(-760, -260),
                              "ang": rnd.uniform(0, 360), "va": rnd.uniform(-420, 420),
                              "floor": rnd.uniform(572, 648) + IOY, "bounce": 2, "landed": False, "cache": None})

    @property
    def progress(self):
        return min(1.0, self.t / self.total)

    def close(self):
        pass

    def update(self, dt):
        self.t += dt
        if self.t >= SCENE_STARTS[1]:
            self.burst = True
        if self.burst:
            for o in self.objs:
                if o["landed"]:
                    continue
                o["vy"] += 1500 * dt
                o["x"] += o["vx"] * dt
                o["y"] += o["vy"] * dt
                o["ang"] += o["va"] * dt
                if o["y"] >= o["floor"] and o["vy"] > 0:
                    o["y"] = o["floor"]
                    if o["bounce"] > 0:
                        o["bounce"] -= 1
                        o["vy"] *= -0.32
                        o["vx"] *= 0.55
                        o["va"] *= 0.5
                    else:
                        o["landed"] = True
        if self.t >= self.total:
            self.done = True

    def prof_state(self):
        """지금 시각의 교수님: (x, 보는 방향, 걷는 중인지)"""
        t = self.t
        for t0, t1, x0, x1, facing in PLAN:
            if t < t1:
                k = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
                return x0 + (x1 - x0) * k, facing, x0 != x1
        return PLAN[-1][3], PLAN[-1][4], False

    def draw_professor(self, s):
        t = self.t
        x, facing, moving = self.prof_state()
        step = STEPS[int(t * 8) % 4] if moving else 0
        img = self.prof[(facing, step)]
        dx = dy = 0
        if moving and step:
            dy = -PROF_SCALE                                       # 걸을 때 살짝 통통
        if t < SCENE_STARTS[1]:
            dy = -round(abs(math.sin(t * 9)) * 4)                  # 작업 중 들썩임
        elif t < SCENE_STARTS[1] + 0.8:                            # 서류를 쏟은 순간: 깜짝 점프
            k = (t - SCENE_STARTS[1]) / 0.8
            dy = -round(abs(math.sin(k * math.pi * 2)) * 60 * (1 - k))
        if SCENE_STARTS[1] <= t < SCENE_STARTS[2]:                 # 당황해서 떨림
            dx = round(math.sin(t * 40) * 5 * max(0.0, 1 - (t - SCENE_STARTS[1]) / 3.2))
        if t >= PLAN[-1][0]:
            dy = -round(abs(math.sin(t * 5)) * 14)                 # 부탁하며 통통
        top = PROF_Y - img.get_height() + dy
        sh = self.shadow
        s.blit(sh, sh.get_rect(center=(x, PROF_Y - 4)))
        s.blit(img, (x - img.get_width() // 2 + dx, top))
        if SCENE_STARTS[1] <= t < SCENE_STARTS[2] or 8.2 <= t < 9.6 or 11.0 <= t < 13.4:   # 땀방울
            s.blit(self.sweat, (x + 74 + dx, top + 20 + (t * 40) % 22))
        return x, top

    def draw(self, game):
        s = game.screen
        s.blit(self.room, (0, 0))
        if not self.burst:
            s.blit(self.stack, STACK_POS)
        ents = [(PROF_Y, lambda: self.draw_professor(s))]
        if self.burst:
            for o in self.objs:
                def drw(o=o):
                    if o["landed"]:
                        if o["cache"] is None:
                            o["cache"] = pygame.transform.rotate(o["img"], o["ang"])
                        img = o["cache"]
                    else:
                        img = pygame.transform.rotate(o["img"], o["ang"])
                    s.blit(img, img.get_rect(center=(o["x"], o["y"])))
                ents.append((o["y"], drw))
        for _, fn in sorted(ents, key=lambda e: e[0]):
            fn()
        # 말풍선 + 자막
        if self.t >= PLAN[-1][0] + 0.2:
            bx, by = PLAN[-1][3] + 60, PROF_Y - 34 * PROF_SCALE - 70
            s.blit(self.bubble, (bx, by))
            game.text(game.L["please"], game.f_m, (60, 60, 80), center=(bx + 75, by + 25))
        idx = max(i for i, st in enumerate(SCENE_STARTS) if self.t >= st)
        game.subtitle(game.L["sub"][idx])
        fade = min(1.0, self.t / 0.6, max(0.0, (self.total - self.t) / 0.6))
        if fade < 1.0:
            dim = pygame.Surface((W, H), pygame.SRCALPHA)
            dim.fill((0, 0, 0, int(255 * (1 - fade))))
            s.blit(dim, (0, 0))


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
        self.f_m, _ = load_font(24, True)
        self.f_l, _ = load_font(44, True)
        self.L = KO if ok else EN
        self.faces, self.backs = {}, {}
        self.state = "title"
        self.total_coins = load_coins()
        self.skip_rect = pygame.Rect(W - 176, 16, 156, 46)
        self.skip_img = load_img("img/button/skip.png")
        self.skip_hover = load_img("img/button/skip_hover.png")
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

    def finish_intro(self):
        if self.intro:
            self.intro.close()
        self.state = "title"
        self.lock = 0.3

    def subtitle(self, text):
        s = self.screen
        maxw = W - 160
        words, lines, cur = text.split(" "), [], ""
        for w in words:
            test = (cur + " " + w).strip()
            if not cur or self.f_m.render(test, True, (0, 0, 0)).get_width() <= maxw:
                cur = test
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        h = 24 + 34 * len(lines)
        panel = pygame.Surface((W - 100, h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 14, 28, 190), panel.get_rect(), border_radius=14)
        s.blit(panel, (50, H - h - 28))
        for i, ln in enumerate(lines):
            self.text(ln, self.f_m, (255, 255, 255), center=(W // 2, H - h - 28 + 12 + 17 + i * 34))

    def draw_skip(self):
        s = self.screen
        hover = self.skip_rect.collidepoint(pygame.mouse.get_pos())
        s.blit(self.skip_hover if hover else self.skip_img, self.skip_rect.topleft)
        col = (20, 24, 40) if hover else (255, 255, 255)
        self.text(self.L["skip"], self.f_m, col, center=(self.skip_rect.centerx - 14, self.skip_rect.centery))
        bar = pygame.Rect(0, H - 6, int(W * self.intro.progress), 6)       # 진행 막대
        pygame.draw.rect(s, (255, 226, 140), bar)

    # ---------------- 진행 ----------------
    def new_game(self, start=True):
        self.stage, self.score, self.combo = 1, 0, 0
        self.earned, self.over_reason = 0, ""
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
        self.preview_t = preview_time(self.stage)
        for c in self.cards:
            c.up = True
        self.state = "preview"

    def advance(self):
        if self.lock > 0:
            return
        if self.state == "title" or self.state == "over":
            self.new_game()
        elif self.state == "clear":
            self.stage += 1
            self.start_stage()

    def end_game(self, reason):
        if self.state in ("preview", "play"):
            self.state = "over"
            self.over_reason = reason
            self.earned, self.total_coins = add_coins(self.score)
            self.lock = 0.7

    def clear_stage(self):
        self.stage_time_bonus = int(self.time_left) * TIME_BONUS
        self.stage_clear_bonus = self.stage * STAGE_BONUS
        self.score += self.stage_time_bonus + self.stage_clear_bonus
        self.state = "clear"
        self.lock = 0.6

    # ---------------- 입력 ----------------
    def handle(self, e):
        if self.state == "intro":                       # 오프닝 중: 건너뛰기 버튼 / ESC / Space / Enter
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN):
                self.finish_intro()
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.skip_rect.collidepoint(e.pos):
                self.finish_intro()
            return True
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.state in ("preview", "play"):
                    self.end_game("ended")
                    return True
                return False
            if e.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.advance()
            elif e.key == pygame.K_r and self.state == "over":
                self.advance()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.state in ("title", "clear", "over"):
                self.advance()
            elif self.state == "play":
                self.click(e.pos)
        return True

    def click(self, pos):
        if self.resolve or len(self.up_cards) >= 2:
            return
        for c in self.cards:
            if c.rect.collidepoint(pos) and not c.up and not c.matched:
                c.up = True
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
        for c in getattr(self, "cards", []):
            c.update(dt)
        if self.state == "preview":
            self.preview_t -= dt
            if self.preview_t <= 0:
                for c in self.cards:
                    c.up = False
                self.state = "play"
        elif self.state == "play":
            self.time_left -= dt
            if self.resolve:
                self.resolve[1] -= dt
                if self.resolve[1] <= 0:
                    self.finish_pair(self.resolve[0])
                    self.resolve = None
            if self.state == "play" and self.time_left <= 0:
                self.time_left = 0.0
                self.end_game("timeup")

    def finish_pair(self, result):
        if result == "match":
            self.combo += 1
            self.score += MATCH_SCORE + COMBO_SCORE * min(self.combo - 1, COMBO_MAX)
            for c in self.up_cards:
                c.matched = True
            if all(c.matched for c in self.cards):
                self.clear_stage()
        else:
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
        self.screen.blit(img, (r.centerx - w // 2, r.y))
        if c.matched:
            pygame.draw.rect(self.screen, (110, 225, 150), r, 4, border_radius=14)
        elif hover:
            pygame.draw.rect(self.screen, (255, 226, 120), r, 4, border_radius=14)

    def draw_hud(self):
        s, L = self.screen, self.L
        pygame.draw.rect(s, (40, 48, 70), (0, 0, W, 104))
        rows, cols = grid_of(self.stage)
        self.text("%s %d  (%dx%d)" % (L["stage"], self.stage, rows, cols), self.f_m, (255, 255, 255), topleft=(30, 14))
        self.text("%s %d" % (L["score"], self.score), self.f_m, (255, 226, 140), midtop=(W // 2, 14))
        self.text("%s %s" % (L["coins"], won(self.total_coins)), self.f_s, (255, 220, 120), topright=(W - 30, 18))
        if self.combo >= 2:
            self.text("%s x%d" % (L["combo"], self.combo), self.f_s, (255, 150, 170), topright=(W - 30, 44))
        frac = max(0.0, self.time_left / self.time_limit)
        bar = pygame.Rect(30, 68, W - 60, 22)
        pygame.draw.rect(s, (60, 68, 92), bar, border_radius=11)
        fill = bar.copy()
        fill.width = int(bar.width * frac)
        if fill.width > 0:
            col = (110, 200, 130) if frac > 0.4 else ((240, 200, 90) if frac > 0.2 else (235, 90, 90))
            pygame.draw.rect(s, col, fill, border_radius=11)
        label = L["memo"] if self.state == "preview" else "%s %.1f" % (L["time"], self.time_left)
        self.text(label, self.f_s, (255, 255, 255), center=bar.center)

    def overlay(self, title, lines, color=(255, 255, 255)):
        s = self.screen
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 165))
        s.blit(dim, (0, 0))
        panel = pygame.Rect(0, 0, 560, 120 + 40 * len(lines) + 40)
        panel.center = (W // 2, H // 2)
        pygame.draw.rect(s, (36, 44, 66), panel, border_radius=18)
        pygame.draw.rect(s, (130, 150, 210), panel, 3, border_radius=18)
        self.text(title, self.f_l, color, center=(panel.centerx, panel.y + 58))
        y = panel.y + 118
        for txt, col in lines:
            self.text(txt, self.f_m, col, center=(panel.centerx, y))
            y += 40

    def draw(self):
        s, L = self.screen, self.L
        s.fill(BG)
        if self.state == "intro":
            self.intro.draw(self)
            self.draw_skip()
            return
        if self.state == "title":
            self.text(L["title"], self.f_l, (255, 255, 255), center=(W // 2, 140))
            # 예시 카드 6장
            size, gap = 100, 18
            x0 = (W - (6 * size + 5 * gap)) // 2
            for i, k in enumerate(KINDS[::3][:6]):                  # 타이틀 예시 카드 (6장)
                key = (k, size)
                if key not in self.faces:
                    self.faces[key] = make_face(k, size)
                s.blit(self.faces[key], (x0 + i * (size + gap), 215))
            self.text(L["rule"], self.f_m, (210, 220, 245), center=(W // 2, 350))
            self.text(L["start"], self.f_m, (255, 226, 140), center=(W // 2, 420))
            if self.total_coins:
                self.text("%s %s   (%s x%g)" % (L["total"], won(self.total_coins), L["mult"], load_multiplier()), self.f_s, (255, 220, 120), center=(W // 2, 480))
            return

        self.draw_hud()
        mouse = pygame.mouse.get_pos()
        for c in self.cards:
            hover = (self.state == "play" and not c.up and not c.matched and c.rect.collidepoint(mouse))
            self.draw_card(c, hover)
        if self.state == "play":
            self.text(L["hint"], self.f_s, (150, 160, 190), bottomright=(W - 16, H - 6))

        if self.state == "clear":
            self.overlay(L["clear"], [
                ("%s  +%d" % (L["bonus"], self.stage_time_bonus), (170, 235, 190)),
                ("%s  +%d" % (L["stagebonus"], self.stage_clear_bonus), (170, 235, 190)),
                ("%s  %d" % (L["score"], self.score), (255, 226, 140)),
                (L["next"], (210, 220, 245))], (150, 240, 170))
        elif self.state == "over":
            self.overlay(L["timeup"] if self.over_reason == "timeup" else L["ended"], [
                ("%s  %d" % (L["reached"], self.stage), (210, 220, 245)),
                ("%s  %d" % (L["score"], self.score), (255, 226, 140)),
                ("%s  +%s" % (L["earned"], won(self.earned)), (255, 220, 120)),
                ("%s  %s" % (L["total"], won(self.total_coins)), (255, 220, 120)),
                (L["retry"], (170, 180, 205))], (255, 150, 150))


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
