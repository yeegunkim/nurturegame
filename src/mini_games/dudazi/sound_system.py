# -*- coding: utf-8 -*-
"""
sound_system.py ― 두더지 잡기 BGM / 효과음 / 음성 시스템  [SOUND 추가]

기존 게임 코드(whack_a_mole.py)의 로직·UI·점수·타이머는 한 줄도 바꾸지 않고,
Game / IntroCutscene 의 메서드를 '감싸서(wrap)' 원래 동작이 끝난 뒤에 소리만 얹습니다.
  - 사운드 쪽에서 예외가 나도 try/except 로 삼켜서 게임은 계속 진행됩니다.
  - 파일이 없거나 오디오 장치가 없으면 해당 소리만 조용히 생략됩니다.
  - 전용 채널(0~6)을 예약해서 기존 효과음(Sound.play)과 채널을 다투지 않습니다.
  - mixer 는 별도 오디오 스레드에서 재생되므로 게임 프레임에 영향이 없습니다.

whack_a_mole.py 에서는  sound_system.install(Game, IntroCutscene)  한 번만 호출합니다.
"""
import functools
import math
import os
import time

try:
    import pygame
except Exception:           # pygame 이 없으면 아무것도 하지 않음
    pygame = None

# ──────────────── 설정 (필요하면 여기 숫자만 바꾸세요) ────────────────
ENABLE_SOUND = True          # False 면 이 모듈 전체가 꺼짐 (기존 게임 그대로)
BGM_VOLUME = 0.42            # BGM 기본 볼륨 (0~1)
BGM_DUCK = 0.5               # 음성이 나오는 동안 BGM 을 이 배율로 낮춤
VOICE_VOLUME = 1.0
SFX_VOLUME = 0.7
APPEAR_VOLUME = 0.38         # 교수님 등장음은 자주 나오므로 작게
COUNTDOWN_FROM = 5           # 남은 시간이 이 값(초) 이하가 되면 매초 카운트다운음
LEVELUP_VOICE_DELAY = 0.5    # 레벨업 효과음 뒤에 음성이 나오기까지의 지연(초) → 소리가 겹치지 않게

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SOUND_DIR = os.path.join(BASE_DIR, "assets", "sounds")        # 상대 경로 (프로젝트 폴더 기준)
EXTS = (".wav", ".ogg", ".mp3")

# 음성 우선순위: 높은 음성은 낮은 음성 재생 중에 끼어들 수 있고, 같거나 낮으면 겹치지 않도록 건너뜀
VOICE_PRIORITY = {"catch": 1, "miss": 2, "aim": 2, "levelup": 3}

_director = None


def _warn(msg):
    print("[사운드]", msg)


class SoundDirector:
    CH_BGM = (0, 1, 2)       # BGM (크로스페이드용 3채널 순환)
    CH_VOICE, CH_JINGLE, CH_COUNT, CH_APPEAR = 3, 4, 5, 6
    RESERVED = 7

    def __init__(self):
        self.ok = False
        self.mute = set()                 # 이번 호출 동안 소리를 끌 '기존 효과음' 이름
        self.in_click = False
        self.bgm, self.sfx, self.voices = {}, {}, {}
        self.cur_key = None
        self._cur_ch = None
        self._next = 0
        self._want = None
        self._paused = False
        self._last_tick = None
        self._pending = None
        self._voice_pri = 0
        self._bgm_cur = BGM_VOLUME
        self._appear_i = 0
        self._missing = []
        if pygame is None or not pygame.mixer.get_init():
            _warn("오디오 장치를 사용할 수 없어 사운드를 끕니다 (게임은 그대로 진행)")
            return
        pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
        pygame.mixer.set_reserved(self.RESERVED)                  # 기존 Sound.play() 가 이 채널들을 쓰지 못하게 예약
        self.bgm_ch = [pygame.mixer.Channel(i) for i in self.CH_BGM]
        self.voice_ch = pygame.mixer.Channel(self.CH_VOICE)
        self.jingle_ch = pygame.mixer.Channel(self.CH_JINGLE)
        self.count_ch = pygame.mixer.Channel(self.CH_COUNT)
        self.appear_ch = pygame.mixer.Channel(self.CH_APPEAR)
        self.voice_ch.set_volume(VOICE_VOLUME)
        self.jingle_ch.set_volume(SFX_VOLUME)
        self.count_ch.set_volume(SFX_VOLUME)
        self.appear_ch.set_volume(APPEAR_VOLUME)
        self._load_all()
        self.ok = bool(self.bgm or self.sfx or self.voices)
        if self._missing:
            _warn("없는 파일 %d개는 건너뜁니다. (python make_sounds.py 로 생성 가능): %s"
                  % (len(self._missing), ", ".join(self._missing[:6]) + (" ..." if len(self._missing) > 6 else "")))

    # ──────────────── 로딩 ────────────────
    def _load(self, name):
        for ext in EXTS:
            p = os.path.join(SOUND_DIR, name + ext)
            if os.path.isfile(p):
                try:
                    return pygame.mixer.Sound(p)
                except Exception as e:
                    _warn("%s 를 읽지 못했습니다: %s" % (name + ext, e))
                    return None
        self._missing.append(name)
        return None

    def _load_all(self):
        for i in range(1, 6):
            self._put(self.bgm, ("intro", i - 1), "bgm_intro_%d" % i)
        self._put(self.bgm, ("intro", 5), "bgm_intro_final")
        for lv in range(5):
            self._put(self.bgm, ("game", lv), "bgm_game_%d" % (lv + 1))
        self._put(self.sfx, "start", "sfx_game_start")
        self._put(self.sfx, "levelup", "sfx_level_up")
        self._put(self.sfx, "tick", "sfx_countdown")
        self._put(self.sfx, "tick_last", "sfx_countdown_last")
        for i in range(1, 4):
            self._put(self.sfx, ("appear", i - 1), "sfx_prof_appear_%d" % i)
        for key in VOICE_PRIORITY:
            self._put(self.voices, key, "voice_" + key)

    def _put(self, store, key, fname):
        s = self._load(fname)
        if s is not None:
            store[key] = s

    def has(self, key):
        return self.ok and (key in self.sfx or key in self.voices)

    # ──────────────── BGM ────────────────
    def play_bgm(self, key, loops=-1, fade_in=250, fade_out=450):
        """같은 곡이 이미 재생 중이면 다시 시작하지 않음(중복 재생 방지), 곡이 바뀌면 크로스페이드"""
        snd = self.bgm.get(key)
        if snd is None:
            self.stop_bgm(fade_out)
            return
        if self.cur_key == key and self._cur_ch is not None and self._cur_ch.get_busy():
            return
        if self._cur_ch is not None and self._cur_ch.get_busy():
            self._cur_ch.fadeout(fade_out)
        ch = self.bgm_ch[self._next]
        self._next = (self._next + 1) % len(self.bgm_ch)
        ch.set_volume(self._bgm_cur)
        ch.play(snd, loops=loops, fade_ms=fade_in)
        self._cur_ch, self.cur_key = ch, key
        if self._paused:
            ch.pause()

    def stop_bgm(self, fade_ms=400):
        if self._cur_ch is not None and self._cur_ch.get_busy():
            self._cur_ch.fadeout(fade_ms)
        self._cur_ch, self.cur_key = None, None

    # ──────────────── 효과음 / 음성 ────────────────
    def voice(self, name):
        """음성은 한 채널에서만 재생 → 겹치지 않음. 재생 중이면 우선순위가 더 높을 때만 끼어들고 아니면 건너뜀."""
        snd = self.voices.get(name)
        if not self.ok or snd is None or self._paused:
            return
        pri = VOICE_PRIORITY[name]
        if self.voice_ch.get_busy() and pri <= self._voice_pri:
            return
        self.voice_ch.play(snd)
        self._voice_pri = pri

    def jingle(self, key):
        snd = self.sfx.get(key)
        if self.ok and snd is not None:
            self.jingle_ch.play(snd)

    def tick(self, n):
        snd = self.sfx.get("tick_last" if n <= 1 else "tick")
        if self.ok and snd is not None:
            self.count_ch.play(snd)

    def appear(self):
        keys = [k for k in self.sfx if isinstance(k, tuple) and k[0] == "appear"]
        if not self.ok or not keys:
            return
        self._appear_i = (self._appear_i + 1) % len(keys)
        self.appear_ch.play(self.sfx[("appear", self._appear_i)])

    def pause(self, flag):
        chans = list(self.bgm_ch) + [self.voice_ch, self.jingle_ch, self.count_ch, self.appear_ch]
        for ch in chans:
            if flag:
                ch.pause()
            else:
                ch.unpause()

    # ──────────────── 이벤트 훅 ────────────────
    def intro_scene(self, idx):
        """인트로 장면 1~5 → 장면별 BGM (마지막 화면은 반복)"""
        self._paused = False
        self.play_bgm(("intro", idx), loops=-1 if idx == 5 else 0, fade_in=700 if idx == 0 else 250, fade_out=450)

    def on_start(self):
        """게임 시작: 인트로 음악 정리 + 시작음"""
        self.stop_bgm(350)
        self._want = None
        self._last_tick = None
        self._pending = None
        self._paused = False
        self.jingle("start")

    def on_levelup(self):
        self.jingle("levelup")
        self._pending = ("levelup", time.monotonic() + LEVELUP_VOICE_DELAY)

    def sync(self, g, dt):
        """Game.update 직후 매 프레임 호출 (아주 가벼운 상태 비교만 수행)"""
        if g.paused != self._paused:
            self._paused = g.paused
            self.pause(g.paused)
        if g.paused:
            return
        st = g.state
        # ── 게임 BGM: 플레이 중에만 재생, 레벨이 오르면 해당 레벨 곡(더 빠른 BPM)으로 교체
        want = ("game", min(g.level, 4)) if st == "play" else None
        if want != self._want:
            self._want = want
            if want is None:
                self.stop_bgm({"banner": 350, "dying": 700}.get(st, 300))
            else:
                self.play_bgm(want, loops=-1, fade_in=120, fade_out=300)
        # ── 남은 시간 5초 카운트다운
        if st == "play":
            n = math.ceil(max(0.0, g.time_left))
            if 1 <= n <= COUNTDOWN_FROM:
                if n != self._last_tick:
                    self._last_tick = n
                    self.tick(n)
            else:
                self._last_tick = None
        else:
            self._last_tick = None
        # ── 대기 중인 음성(레벨업)
        if self._pending and time.monotonic() >= self._pending[1]:
            name = self._pending[0]
            self._pending = None
            if st == "banner":
                self.voice(name)
        # ── 음성이 나오는 동안 BGM 을 부드럽게 낮췄다가 복구
        target = BGM_VOLUME * (BGM_DUCK if self.voice_ch.get_busy() else 1.0)
        if abs(target - self._bgm_cur) > 0.003:
            self._bgm_cur += (target - self._bgm_cur) * min(1.0, dt * 10.0)
            for ch in self.bgm_ch:
                ch.set_volume(self._bgm_cur)


# ══════════════════════════════════════════════════════════════
#  기존 클래스에 소리만 얹는 래퍼
# ══════════════════════════════════════════════════════════════
def _safe(fn, *a):
    d = _director
    if d is None or not d.ok:
        return
    try:
        fn(*a)
    except Exception as e:                 # 소리 쪽 오류가 게임을 멈추지 않도록
        _warn("오류로 사운드를 비활성화합니다: %s" % e)
        d.ok = False


def install(Game, IntroCutscene):
    if not ENABLE_SOUND or getattr(Game, "_sound_installed", False):
        return
    Game._sound_installed = True

    # ── Game.__init__ 직후(믹서 초기화 이후)에 디렉터 생성
    o_init = Game.__init__

    @functools.wraps(o_init)
    def init(self, *a, **k):
        global _director
        o_init(self, *a, **k)
        try:
            _director = SoundDirector()
        except Exception as e:
            _warn("초기화 실패, 사운드 없이 진행합니다: %s" % e)
            _director = None
    Game.__init__ = init

    # ── 기존 효과음 이름 중 '새 소리로 대체되는 것'만 해당 상황에서 끔 (겹침/충돌 방지)
    o_play = Game.play

    @functools.wraps(o_play)
    def play(self, name):
        d = _director
        if d is not None and name in d.mute:
            return
        return o_play(self, name)
    Game.play = play

    def around_mute(cls, meth, muted, hook=None, key=None):
        orig = getattr(cls, meth)

        @functools.wraps(orig)
        def wrapper(self, *a, **k):
            d = _director
            on = d is not None and d.ok and (key is None or d.has(key))
            if on:
                d.mute.add(muted)
            try:
                r = orig(self, *a, **k)
            finally:
                if d is not None:
                    d.mute.discard(muted)
            if hook and on:
                _safe(hook, self)
            return r
        setattr(cls, meth, wrapper)

    # 게임 시작 : 새 시작음이 있으면 기존 'start' 삐 소리는 생략 / 인트로 음악 정리
    around_mute(Game, "start", "start", lambda g: _director.on_start(), key="start")
    # 레벨업(구간 클리어) : 새 레벨업 효과음이 있으면 기존 'speedup' 은 생략 + 음성 예약
    around_mute(Game, "stage_clear", "speedup", lambda g: _director.on_levelup(), key="levelup")

    # 교수님 등장 : 새 등장음이 있으면 기존 'pop' 은 생략
    o_spawn = Game.spawn

    @functools.wraps(o_spawn)
    def spawn(self, *a, **k):
        d = _director
        on = d is not None and d.ok and any(isinstance(x, tuple) for x in d.sfx)
        n0 = len(self.moles)
        if on:
            d.mute.add("pop")
        try:
            r = o_spawn(self, *a, **k)
        finally:
            if d is not None:
                d.mute.discard("pop")
        if len(self.moles) > n0:
            _safe(lambda: d.appear())
        return r
    Game.spawn = spawn

    # 교수님 잡기 성공
    o_hit = Game.hit_mole

    @functools.wraps(o_hit)
    def hit_mole(self, *a, **k):
        r = o_hit(self, *a, **k)
        _safe(lambda: _director.voice("catch"))
        return r
    Game.hit_mole = hit_mole

    # 엉뚱한 곳 클릭 : click() 안에서 맞힌 두더지가 없었으면 '조준 미스'
    o_click = Game.click

    @functools.wraps(o_click)
    def click(self, *a, **k):
        d = _director
        hits0 = self.hits
        if d is not None:
            d.in_click = True
        try:
            r = o_click(self, *a, **k)
        finally:
            if d is not None:
                d.in_click = False
        if self.hits == hits0:
            _safe(lambda: _director.voice("aim"))
        return r
    Game.click = click

    # 교수님 놓침 : 클릭 때문이 아니라(=두더지가 도망가서) 하트가 줄었을 때
    o_lose = Game.lose_heart

    @functools.wraps(o_lose)
    def lose_heart(self, *a, **k):
        h0 = self.hearts
        r = o_lose(self, *a, **k)
        d = _director
        if d is not None and self.hearts < h0 and not d.in_click:
            _safe(lambda: d.voice("miss"))
        return r
    Game.lose_heart = lose_heart

    # 일시정지(P) 와 매 프레임 상태 동기화 (BGM 레벨 전환, 카운트다운, 음성 지연 재생, 덕킹)
    o_update = Game.update

    @functools.wraps(o_update)
    def update(self, dt):
        r = o_update(self, dt)
        _safe(lambda: _director.sync(self, dt))
        return r
    Game.update = update

    # ── 인트로: 장면이 바뀔 때마다 해당 장면 BGM 으로 크로스페이드
    o_scene = IntroCutscene.begin_scene

    @functools.wraps(o_scene)
    def begin_scene(self, idx):
        r = o_scene(self, idx)
        _safe(lambda: _director.intro_scene(idx))
        return r
    IntroCutscene.begin_scene = begin_scene
