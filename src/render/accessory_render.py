"""악세사리 착용 합성 (렌더링 전용 모듈)

구매·장착·저장·상점 로직과는 완전히 분리되어 있고, '이미 장착된 악세사리를 캐릭터 위에 어떻게 그릴지'만 담당한다.

왜 이미지를 그대로 얹지 않는가
  원본 acc_*.png 는 수백 px 크기의 3/4 시점 3D풍 그림이라 18x34 도트 캐릭터와 화풍·시점·해상도가 맞지 않고,
  줄여서 얹으면 흐려지며 "붙여 놓은" 느낌이 난다.  그래서 착용용 도트 그림을 캐릭터 도트 격자(1칸 = 캐릭터 도트 1개)에
  맞춰 따로 정의하고, 시점(앞/옆/뒤)과 레이어(뒤쪽/앞쪽)를 나눠서 그린다.  (상점 썸네일은 원본 이미지를 그대로 쓴다.)

레이어
  'b' (뒤쪽) : 캐릭터 뒤에 있는 부분.  캐릭터 실루엣으로 마스크되어 머리카락·얼굴에 가려지고, 머리 밖으로 삐져나온 부분만 보인다.
  'f' (앞쪽) : 캐릭터 위에 그대로 그려진다.

좌표
  머리 기준 상대 좌표 (c, r).  c=0 은 머리카락이 가장 넓은 줄의 왼쪽 끝, r=0 은 머리카락 맨 윗줄.
  머리 폭 14 도트(c=0..13)를 기준으로 그려 두고, 캐릭터의 머리 폭이 다르면 가운데를 늘리거나 줄여서 맞춘다.
  오른쪽을 보는 모습은 왼쪽 모습을 머리 중심으로 좌우 반전한 것 (캐릭터 도트도 정확히 좌우 대칭).
"""
import pygame

SCALE = 2.5          # 캐릭터 도트 1칸을 화면 몇 픽셀로 그리는지 (게임의 SPR_SCALE 과 같아야 함)
BASE_HW = 14         # 아트를 그린 기준 머리 폭

# 캐릭터별 설정.  새 캐릭터가 생기면 여기에 항목만 추가하면 된다.
#   head_dy/face_dy : 머리 장식/얼굴 장식 전체를 위아래로 옮길 도트 수 (얼굴이 머리 윗줄에서 더 아래/위에 있는 캐릭터용)
#   dx              : 좌우로 옮길 도트 수
#   scale           : 아트 가로 비율 보정은 하지 않음 (도트 격자 유지).  머리 폭은 자동으로 맞춘다.
#   overrides       : {악세사리: {시점(front/side/back): (dx, dy)}}  악세사리 하나만 미세 조정
CHARACTER_PROFILES = {
    "professor": {"head_dy": 0, "face_dy": 0, "dx": 0, "overrides": {}},
}
DEFAULT_PROFILE = {"head_dy": 0, "face_dy": 0, "dx": 0, "overrides": {}}


# ───────────────────────── 도트 아트 정의 ─────────────────────────
def R(layer, r, c0, c1, ch):
    """r 줄의 c0..c1 칸을 ch 색으로 칠함"""
    return (layer, r, c0, c1, ch)


def P(layer, r, c, ch):
    return (layer, r, c, c, ch)


def mir(items, w=BASE_HW):
    """아트 조각을 머리 중심으로 좌우 반전"""
    return [(l, r, w - 1 - c1, w - 1 - c0, ch) for (l, r, c0, c1, ch) in items]


def sym(items):
    """왼쪽 절반만 그리고 오른쪽은 자동 대칭"""
    return list(items) + mir(items)


def band_arc(layer, ch, rows=((1, 3, 10), (2, 2, 2), (2, 11, 11), (3, 1, 1), (3, 12, 12), (4, 0, 0), (4, 13, 13))):
    """머리 둘레를 따라 한 칸 안쪽으로 지나가는 머리띠"""
    return [R(layer, r, a, b, ch) for r, a, b in rows]


ART = {}

# ── 비니 ── 머리 전체를 덮고, 접힌 밴드가 이마 위에 밀착. 머리카락은 비니 아래로 들어간다.
ART["beanie"] = dict(
    slot="head",
    pal=dict(a=(74, 62, 64), h=(112, 98, 98), s=(48, 40, 44), c=(60, 50, 54), d=(94, 82, 84), t=(220, 220, 228), u=(128, 128, 140)),
    front=[
        R('f', -1, 3, 10, 'a'), R('f', -1, 4, 5, 'h'),
        R('f', 0, 2, 11, 'a'), R('f', 0, 3, 5, 'h'), P('f', 0, 11, 's'),
        R('f', 1, 1, 12, 'a'), R('f', 1, 2, 4, 'h'), P('f', 1, 12, 's'),
        R('f', 2, 0, 13, 'a'), R('f', 2, 1, 3, 'h'), P('f', 2, 13, 's'),
        R('f', 3, -1, 14, 'c'), R('f', 4, -1, 14, 'c'),
    ] + [P('f', r, c, 'd') for r in (3, 4) for c in range(0, 14, 2)] + [R('f', 3, 10, 11, 't'), R('f', 4, 10, 11, 'u')],
    side=[
        R('f', -1, 3, 10, 'a'), R('f', -1, 4, 5, 'h'),
        R('f', 0, 2, 11, 'a'), R('f', 0, 3, 5, 'h'), P('f', 0, 11, 's'),
        R('f', 1, 1, 12, 'a'), R('f', 1, 2, 4, 'h'), P('f', 1, 12, 's'),
        R('f', 2, 0, 14, 'a'), R('f', 2, 1, 3, 'h'), P('f', 2, 14, 's'),
        R('f', 3, -1, 15, 'c'), R('f', 4, -1, 15, 'c'), R('f', 5, 7, 15, 'c'), R('f', 6, 10, 14, 'c'),
    ] + [P('f', r, c, 'd') for r in (3, 4) for c in range(0, 15, 2)] + [P('f', 5, c, 'd') for c in (8, 10, 12, 14)]
      + [P('f', 6, c, 'd') for c in (10, 12, 14)] + [R('f', 3, 2, 3, 't'), R('f', 4, 2, 3, 'u')],
    back=[
        R('f', -1, 3, 10, 'a'), R('f', -1, 4, 5, 'h'),
        R('f', 0, 2, 11, 'a'), R('f', 0, 3, 5, 'h'), P('f', 0, 11, 's'),
        R('f', 1, 1, 12, 'a'), R('f', 1, 2, 4, 'h'), P('f', 1, 12, 's'),
        R('f', 2, 0, 13, 'a'), R('f', 2, 1, 3, 'h'), P('f', 2, 13, 's'),
        R('f', 3, -1, 14, 'c'), R('f', 4, -1, 14, 'c'), R('f', 5, 0, 13, 'c'),
    ] + [P('f', r, c, 'd') for r in (3, 4, 5) for c in range(0, 14, 2)],
)

# ── 모자(야구모자) ── 챙은 얼굴 쪽으로 튀어나오고, 뒤에서는 사이즈 조절 스트랩이 보인다.
_CAP_PAL = dict(W=(244, 246, 252), w=(206, 214, 234), B=(112, 160, 230), b=(74, 114, 192), L=(150, 190, 246), H=(88, 132, 216), K=(52, 84, 150))
ART["hat"] = dict(
    slot="head", pal=_CAP_PAL,
    front=[
        R('f', -1, 3, 10, 'W'), R('f', -1, 3, 3, 'w'),
        R('f', 0, 2, 11, 'W'), R('f', 0, 2, 2, 'B'), R('f', 0, 11, 11, 'B'),
        R('f', 1, 1, 12, 'W'), R('f', 1, 1, 2, 'B'), R('f', 1, 11, 12, 'B'),
        R('f', 2, 0, 13, 'W'), R('f', 2, 0, 2, 'B'), R('f', 2, 11, 13, 'B'),
        P('f', 0, 5, 'H'), P('f', 0, 8, 'H'), R('f', 1, 5, 8, 'H'), R('f', 2, 6, 7, 'H'),
        R('f', 3, -1, 14, 'b'),
        R('f', 4, 0, 13, 'L'), R('f', 4, -1, -1, 'B'), R('f', 4, 14, 14, 'B'),
        R('f', 5, 2, 11, 'K'),
    ],
    side=[
        R('f', -1, 3, 10, 'W'), R('f', -1, 8, 10, 'B'),
        R('f', 0, 2, 11, 'W'), R('f', 0, 8, 11, 'B'),
        R('f', 1, 1, 12, 'W'), R('f', 1, 8, 12, 'B'),
        R('f', 2, 0, 14, 'W'), R('f', 2, 8, 14, 'B'),
        P('f', 0, 3, 'H'), P('f', 0, 6, 'H'), R('f', 1, 3, 6, 'H'), R('f', 2, 4, 5, 'H'),
        R('f', 3, -1, 15, 'b'),
        R('f', 3, -4, -1, 'L'), R('f', 4, -4, 1, 'B'), R('f', 5, -3, 0, 'K'),
        R('f', 4, 13, 15, 'b'),
    ],
    back=[
        R('f', -1, 3, 10, 'W'), R('f', -1, 6, 7, 'B'),
        R('f', 0, 2, 11, 'W'), R('f', 1, 1, 12, 'W'), R('f', 2, 0, 13, 'W'),
        P('f', 0, 6, 'w'), P('f', 0, 7, 'w'), P('f', 1, 6, 'w'), P('f', 1, 7, 'w'), P('f', 2, 6, 'w'), P('f', 2, 7, 'w'),
        P('f', 0, 2, 'w'), P('f', 1, 1, 'w'), P('f', 2, 0, 'w'),
        R('f', 3, -1, 14, 'b'),
        R('f', 4, 0, 4, 'B'), R('f', 4, 9, 13, 'B'), R('f', 4, 5, 8, 'L'),
    ],
)

# ── 토끼 머리띠 ── 띠는 머리카락 위, 귀는 위로 솟음. 옆모습에서는 먼 쪽 귀가 뒤쪽 레이어로 반쯤 가려진다.
def _bunny_ear(layer, tilt_left=True):
    # 왼쪽 귀(앞/뒤 시점): 끝이 바깥으로 기울어짐.  안쪽 분홍 'P'
    rows = []
    rows.append(R(layer, -8, 2, 3, 'W'))
    for r in (-7, -6, -5):
        rows += [P(layer, r, 1, 'w'), R(layer, r, 2, 3, 'P'), P(layer, r, 4, 'W')]
    for r in (-4, -3, -2, -1):
        rows += [P(layer, r, 2, 'w'), R(layer, r, 3, 4, 'P'), P(layer, r, 5, 'W')]
    rows += [R(layer, 0, 3, 5, 'W')]
    return rows


ART["bunnyheadband"] = dict(
    slot="head",
    pal=dict(W=(248, 244, 250), w=(206, 198, 220), P=(244, 176, 198), p=(226, 140, 172), s=(176, 164, 196)),
    front=sym(_bunny_ear('f')) + band_arc('f', 'W') + [R('f', 1, 4, 9, 'W')][0:0]
          + [P('f', 1, 3, 'w'), P('f', 1, 10, 'w')],
    back=sym([it for it in _bunny_ear('f')]) ,
    side=[],  # 아래에서 채움
)
# 뒤에서 본 토끼귀는 안쪽 분홍이 보이지 않고 흰 뒷면만 보인다
ART["bunnyheadband"]["back"] = sym([(l, r, a, b, 'W' if ch == 'P' else ch) for (l, r, a, b, ch) in _bunny_ear('f')]) + band_arc('f', 'W')
_bs_near = (
    [R('f', -8, 4, 5, 'W')]
    + [it for r in (-7, -6, -5, -4) for it in (P('f', r, 3, 'w'), R('f', r, 4, 5, 'P'), P('f', r, 6, 'W'))]
    + [it for r in (-3, -2, -1) for it in (P('f', r, 3, 'w'), R('f', r, 4, 5, 'P'), P('f', r, 6, 'W'))]
    + [R('f', 0, 3, 7, 'W')]
    + [R('f', 1, 6, 8, 'W'), R('f', 2, 6, 7, 'W'), R('f', 3, 6, 7, 'W'), R('f', 4, 6, 7, 'w')]                       # 귀 뒤로 내려가는 띠
)
_bs_far = ([R('b', -8, 9, 10, 'w')] + [R('b', r, 8, 11, 'w') for r in (-7, -6, -5, -4)] + [R('b', r, 8, 11, 'w') for r in (-3, -2, -1)]
           + [R('b', r, 9, 10, 'W') for r in (-6, -5, -4, -3, -2)] + [R('b', 0, 7, 11, 'w')])
ART["bunnyheadband"]["side"] = _bs_far + _bs_near

# ── 여우 귀 머리띠 ──
def _fox_ear(layer):
    return [
        P(layer, -4, 2, 'k'),
        R(layer, -3, 2, 2, 'k'), R(layer, -3, 3, 3, 'o'),
        P(layer, -2, 1, 'O'), P(layer, -2, 2, 'w'), R(layer, -2, 3, 4, 'o'),
        P(layer, -1, 1, 'O'), R(layer, -1, 2, 3, 'w'), R(layer, -1, 4, 5, 'o'),
        P(layer, 0, 1, 'O'), R(layer, 0, 2, 3, 'w'), R(layer, 0, 4, 5, 'o'),
    ]


_FOX_PAL = dict(o=(232, 124, 36), O=(176, 84, 26), k=(92, 48, 38), w=(252, 238, 222), x=(120, 62, 28))
ART["fox"] = dict(
    slot="head", pal=_FOX_PAL,
    front=sym(_fox_ear('f')) + band_arc('f', 'o') + [P('f', 1, 3, 'O'), P('f', 1, 10, 'O')],
    back=sym([(l, r, a, b, 'O' if ch == 'w' else ch) for (l, r, a, b, ch) in _fox_ear('f')]) + band_arc('f', 'o'),
    side=[
        P('b', -4, 9, 'k'), R('b', -3, 8, 10, 'x'), P('b', -3, 9, 'k'), R('b', -2, 8, 10, 'x'), R('b', -1, 7, 11, 'x'), R('b', 0, 7, 11, 'x'),
        P('f', -4, 4, 'k'), P('f', -3, 3, 'O'), P('f', -3, 4, 'k'), P('f', -3, 5, 'O'),
        P('f', -2, 3, 'o'), P('f', -2, 4, 'w'), P('f', -2, 5, 'o'),
        P('f', -1, 2, 'o'), R('f', -1, 3, 5, 'w'), P('f', -1, 6, 'o'),
        R('f', 0, 2, 6, 'o'), R('f', 0, 3, 5, 'w'),
        R('f', 1, 6, 8, 'o'), R('f', 2, 6, 7, 'o'), R('f', 3, 6, 7, 'o'), R('f', 4, 6, 7, 'O'), R('f', 5, 6, 7, 'O'),
    ],
)

# ── 고양이 머리띠 (파랑=짙은 보라 / 분홍) ── 귀 + 양옆에 매달린 방울
def _neko_ear(layer):
    return [
        P(layer, -5, 3, 'k'),
        R(layer, -4, 2, 3, 'k'), R(layer, -4, 4, 4, 'o'),
        P(layer, -3, 1, 'O'), R(layer, -3, 2, 3, 'i'), R(layer, -3, 4, 4, 'o'),
        P(layer, -2, 1, 'O'), R(layer, -2, 2, 3, 'i'), R(layer, -2, 4, 5, 'o'),
        P(layer, -1, 1, 'O'), R(layer, -1, 2, 4, 'i'), R(layer, -1, 5, 5, 'o'),
        P(layer, 0, 1, 'O'), R(layer, 0, 2, 3, 'i'), R(layer, 0, 4, 5, 'o'),
    ]


def _neko_art(pal):
    bell = [R('f', 5, -2, -1, 'y'), R('f', 6, -2, -1, 'Y'), P('f', 5, -2, 'z'), P('f', 4, -1, 'O')]
    return dict(
        slot="head", pal=pal,
        front=sym(_neko_ear('f')) + band_arc('f', 'o', rows=((1, 3, 10), (2, 2, 2), (2, 11, 11), (3, 1, 1), (3, 12, 12), (4, 0, 0), (4, 13, 13), (5, 0, 0), (5, 13, 13)))
              + sym(bell) + [P('f', 1, 3, 'O'), P('f', 1, 10, 'O')],
        back=sym([(l, r, a, b, 'o' if ch == 'i' else ch) for (l, r, a, b, ch) in _neko_ear('f')])
             + band_arc('f', 'o', rows=((1, 3, 10), (2, 2, 2), (2, 11, 11), (3, 1, 1), (3, 12, 12), (4, 0, 0), (4, 13, 13), (5, 0, 0), (5, 13, 13))) + sym(bell),
        side=[
            P('b', -5, 9, 'k'), R('b', -4, 8, 10, 'O'), P('b', -4, 9, 'k'), R('b', -3, 8, 10, 'O'), R('b', -2, 7, 11, 'O'), R('b', -1, 7, 11, 'O'), R('b', 0, 7, 11, 'o'),
            P('f', -5, 4, 'k'), P('f', -4, 3, 'O'), P('f', -4, 4, 'k'), P('f', -4, 5, 'O'),
            P('f', -3, 3, 'O'), P('f', -3, 4, 'i'), P('f', -3, 5, 'O'),
            P('f', -2, 2, 'O'), R('f', -2, 3, 5, 'i'), P('f', -2, 6, 'O'),
            P('f', -1, 2, 'O'), R('f', -1, 3, 5, 'i'), P('f', -1, 6, 'O'),
            R('f', 0, 2, 6, 'o'), R('f', 0, 3, 5, 'i'),
            R('f', 1, 6, 8, 'o'), R('f', 2, 6, 7, 'o'), R('f', 3, 6, 7, 'o'), R('f', 4, 6, 7, 'O'), R('f', 5, 6, 7, 'o'), P('f', 6, 7, 'O'),
            R('f', 7, 7, 8, 'y'), R('f', 8, 7, 8, 'Y'), P('f', 7, 7, 'z'),
        ],
    )


ART["neko_blue"] = _neko_art(dict(o=(86, 66, 120), O=(46, 32, 70), k=(36, 24, 52), i=(232, 118, 156), y=(250, 206, 56), Y=(206, 150, 30), z=(255, 244, 176)))
ART["neko_pink"] = _neko_art(dict(o=(242, 136, 172), O=(150, 62, 100), k=(96, 40, 70), i=(255, 196, 214), y=(250, 206, 56), Y=(206, 150, 30), z=(255, 244, 176)))

# ── 리본 ── 캐릭터 왼쪽 위 머리에 붙어 있다. 앞에서는 오른쪽(화면), 뒤에서는 왼쪽, 오른쪽을 볼 땐 먼 쪽이라 머리 밖으로 나온 부분만 보인다.
_RIB_PAL = dict(P=(246, 178, 198), p=(224, 130, 164), k=(196, 98, 140), h=(255, 214, 226))
_bow_front = [
    R('f', -1, 7, 9, 'p'), R('f', -1, 11, 13, 'p'),
    R('f', 0, 7, 9, 'P'), P('f', 0, 7, 'h'), P('f', 0, 10, 'k'), R('f', 0, 11, 13, 'P'),
    R('f', 1, 7, 9, 'P'), P('f', 1, 10, 'k'), R('f', 1, 11, 13, 'P'),
    R('f', 2, 7, 9, 'P'), P('f', 2, 10, 'k'), R('f', 2, 11, 13, 'P'),
    R('f', 3, 7, 9, 'p'), R('f', 3, 11, 13, 'p'),
    P('f', 4, 9, 'p'), P('f', 4, 11, 'p'),
]
_bow_side = [
    R('f', -1, 5, 6, 'p'), R('f', -1, 8, 9, 'p'),
    R('f', 0, 5, 6, 'P'), P('f', 0, 7, 'k'), R('f', 0, 8, 9, 'P'), P('f', 0, 5, 'h'),
    R('f', 1, 5, 6, 'P'), P('f', 1, 7, 'k'), R('f', 1, 8, 9, 'P'),
    R('f', 2, 5, 6, 'P'), P('f', 2, 7, 'k'), R('f', 2, 8, 9, 'P'),
    R('f', 3, 5, 6, 'p'), R('f', 3, 8, 9, 'p'),
    P('f', 4, 6, 'p'), P('f', 4, 8, 'p'),
]
ART["ribbon"] = dict(
    slot="head", pal=_RIB_PAL,
    front=_bow_front, back=mir(_bow_front), side=_bow_side,
    side_far=[('b',) + it[1:] for it in _bow_side],
)

# ── 선글라스 ── 기존 안경 위를 완전히 덮고, 옆에서는 다리가 귀 쪽으로 이어진다.
_SG_PAL = dict(K=(20, 20, 26), L=(58, 64, 90), G=(132, 144, 182), M=(40, 44, 64))
ART["sunglasses"] = dict(
    slot="face", pal=_SG_PAL,
    front=[
        R('f', 6, 6, 7, 'K'),
        R('f', 7, 0, 13, 'K'),
        R('f', 8, 1, 5, 'L'), R('f', 8, 8, 12, 'L'), P('f', 8, 6, 'K'), P('f', 8, 7, 'K'),
        R('f', 9, 1, 5, 'M'), R('f', 9, 8, 12, 'M'),
        R('f', 10, 1, 5, 'K'), R('f', 10, 8, 12, 'K'),
        P('f', 8, 2, 'G'), P('f', 8, 9, 'G'), P('f', 9, 1, 'G'), P('f', 9, 8, 'G'),
    ],
    side=[
        R('f', 6, 5, 9, 'K'),
        R('f', 7, 0, 6, 'K'),
        R('f', 8, 1, 5, 'L'), R('f', 9, 1, 5, 'M'), R('f', 10, 1, 5, 'K'),
        P('f', 8, 2, 'G'), P('f', 9, 1, 'G'),
        R('f', 8, 6, 8, 'K'),
    ],
    back=[R('f', 7, 0, 1, 'K'), R('f', 7, 12, 13, 'K')],
)

# ── 한냐 가면 ── 얼굴 앞에 쓰고 뿔은 이마 위로 솟는다. 옆/뒤에서는 끈이 머리를 감싼다.
_HN_PAL = dict(R=(204, 58, 44), r=(150, 36, 52), d=(100, 28, 40), Y=(246, 204, 70), y=(196, 150, 40), W=(250, 244, 226), e=(255, 226, 90), k=(40, 14, 24), c=(120, 34, 40))
ART["hanya"] = dict(
    slot="face", pal=_HN_PAL,
    front=[
        R('f', -3, 1, 1, 'Y'), R('f', -3, 12, 12, 'Y'),
        R('f', -2, 1, 2, 'Y'), R('f', -2, 11, 12, 'Y'),
        R('f', -1, 1, 2, 'Y'), R('f', -1, 11, 12, 'Y'), P('f', -1, 2, 'y'), P('f', -1, 11, 'y'),
        R('f', 0, 1, 2, 'Y'), R('f', 0, 11, 12, 'Y'),
        R('f', 1, 1, 2, 'y'), R('f', 1, 11, 12, 'y'),
        R('f', 3, 1, 12, 'r'),
        R('f', 4, 1, 12, 'R'), R('f', 4, 1, 2, 'Y'), R('f', 4, 11, 12, 'Y'),
        R('f', 5, 1, 12, 'R'), R('f', 5, 5, 8, 'd'),
        R('f', 6, 1, 12, 'R'), R('f', 6, 3, 5, 'k'), R('f', 6, 8, 10, 'k'), P('f', 6, 6, 'd'), P('f', 6, 7, 'd'),
        R('f', 7, 1, 12, 'R'), R('f', 7, 3, 5, 'e'), R('f', 7, 8, 10, 'e'), P('f', 7, 4, 'k'), P('f', 7, 9, 'k'), P('f', 7, 6, 'r'), P('f', 7, 7, 'r'),
        R('f', 8, 1, 12, 'R'), R('f', 8, 3, 5, 'd'), R('f', 8, 8, 10, 'd'), R('f', 8, 6, 7, 'r'),
        R('f', 9, 1, 12, 'R'), R('f', 9, 6, 7, 'd'), P('f', 9, 1, 'r'), P('f', 9, 12, 'r'),
        R('f', 10, 2, 11, 'R'), R('f', 10, 5, 8, 'r'), P('f', 10, 3, 'r'), P('f', 10, 10, 'r'),
        R('f', 11, 2, 11, 'k'), R('f', 11, 3, 10, 'W'), P('f', 11, 5, 'k'), P('f', 11, 8, 'k'),
        R('f', 12, 3, 10, 'r'), R('f', 12, 4, 9, 'k'), R('f', 12, 5, 8, 'W'),
        R('f', 13, 4, 9, 'd'),
    ],
    side=[
        R('f', -3, 3, 3, 'Y'),
        R('f', -2, 2, 3, 'Y'), R('f', -1, 1, 3, 'Y'), P('f', -1, 3, 'y'), R('f', 0, 0, 2, 'Y'), P('f', 0, 2, 'y'), R('f', 1, 0, 1, 'y'),
        R('f', 3, 1, 5, 'r'),
        R('f', 4, 0, 5, 'R'), R('f', 5, 0, 5, 'R'), P('f', 5, 0, 'd'),
        R('f', 6, -1, 4, 'R'), R('f', 7, -1, 4, 'R'), R('f', 6, 1, 3, 'k'), R('f', 7, 1, 3, 'e'), P('f', 7, 2, 'k'),
        R('f', 8, -2, 4, 'R'), P('f', 8, -2, 'd'), R('f', 9, -2, 4, 'R'), P('f', 9, -2, 'r'),
        R('f', 10, -1, 4, 'R'), P('f', 10, -1, 'r'),
        R('f', 11, -1, 3, 'k'), R('f', 11, 0, 3, 'W'), P('f', 11, 2, 'k'), R('f', 12, -1, 3, 'r'), R('f', 12, 0, 3, 'k'), R('f', 13, 0, 3, 'd'),
        R('f', 7, 5, 13, 'c'),
        R('f', 5, 4, 4, 'r'), R('f', 6, 4, 4, 'r'), R('f', 8, 4, 4, 'r'), R('f', 9, 4, 4, 'r'), R('f', 10, 4, 4, 'r'),
    ],
    back=[
        R('b', -3, 1, 1, 'Y'), R('b', -3, 12, 12, 'Y'), R('b', -2, 1, 2, 'Y'), R('b', -2, 11, 12, 'Y'),
        R('b', -1, 1, 2, 'Y'), R('b', -1, 11, 12, 'Y'), R('b', 0, 1, 2, 'y'), R('b', 0, 11, 12, 'y'),
        R('f', 7, 0, 13, 'c'),
    ],
)

# ── 대나무 입마개 ── 입 위치의 대나무 통, 분홍 끈이 뺨을 지나 머리 뒤로 이어진다.
_NZ_PAL = dict(G=(86, 150, 64), g=(52, 106, 52), H=(142, 200, 104), n=(34, 78, 40), P=(240, 150, 164), p=(204, 108, 128), E=(236, 214, 150))
ART["nezco"] = dict(
    slot="face", pal=_NZ_PAL,
    front=[
        R('f', 10, 0, 1, 'P'), R('f', 10, 12, 13, 'P'), P('f', 9, 0, 'p'), P('f', 9, 13, 'p'),
        R('f', 10, 2, 11, 'G'), R('f', 10, 2, 11, 'H'),
        R('f', 11, 2, 11, 'G'), R('f', 12, 2, 11, 'g'),
        R('f', 11, 0, 1, 'P'), R('f', 11, 12, 13, 'P'),
        R('f', 10, 4, 4, 'G'), R('f', 10, 9, 9, 'G'), R('f', 11, 4, 4, 'n'), R('f', 12, 4, 4, 'n'), R('f', 11, 9, 9, 'n'), R('f', 12, 9, 9, 'n'),
        P('f', 10, 3, 'H'), P('f', 10, 6, 'H'), P('f', 10, 7, 'H'),
    ],
    side=[
        R('f', 10, -1, 3, 'H'), R('f', 11, -1, 3, 'G'), R('f', 12, -1, 3, 'g'),
        P('f', 11, -1, 'E'), P('f', 12, -1, 'E'), P('f', 10, -1, 'E'),
        R('f', 11, 4, 8, 'P'), R('f', 10, 9, 11, 'P'), R('f', 9, 11, 13, 'p'),
        R('f', 10, 0, 0, 'n'), R('f', 12, 0, 0, 'n'),
    ],
    back=[R('f', 11, 0, 13, 'P'), R('f', 12, 1, 3, 'p'), R('f', 12, 10, 12, 'p')],
)

# 가운데 ‘늘리기 기준’ 설명용 상수: c<=6 은 그대로, c>=7 은 머리가 넓어진 만큼 오른쪽으로 민다.
_CENTER = 6


# ───────────────────────── 아트 → 도트 변환 ─────────────────────────
def _pixels(items, pal):
    px = {}
    for layer, r, c0, c1, ch in items:
        col = pal[ch]
        for c in range(c0, c1 + 1):
            px[(layer, c, r)] = col
    return px


def _stretch(px, d):
    """머리 폭이 기준(14)보다 d 도트 넓으면(음수면 좁으면) 가운데를 늘려(줄여) 맞춘다."""
    if d == 0:
        return px
    out = {}
    for (layer, c, r), col in px.items():
        if d > 0:
            nc = c if c <= _CENTER else c + d
        else:
            if _CENTER < c <= _CENTER - d:
                continue                                   # 가운데 |d| 칸 삭제
            nc = c if c <= _CENTER else c + d
        out[(layer, nc, r)] = col
    if d > 0:
        for (layer, c, r), col in list(out.items()):
            if c == _CENTER and (layer, _CENTER + 1 + d, r) in out:        # 띠·렌즈처럼 좌우가 이어진 줄은 가운데를 채움
                for g in range(_CENTER + 1, _CENTER + 1 + d):
                    out[(layer, g, r)] = col
    return out


def _mirror(px, hw):
    return {(layer, hw - 1 - c, r): col for (layer, c, r), col in px.items()}


_BUILD_CACHE = {}


def _build(key, view, mirror, hw, dx, dy):
    """(악세사리, 시점, 좌우반전, 머리폭, 오프셋) → 도트 사전 {(레이어, c, r): 색}.  없으면 None"""
    ck = (key, view, mirror, hw, dx, dy)
    if ck in _BUILD_CACHE:
        return _BUILD_CACHE[ck]
    art = ART.get(key)
    items = None
    if art:
        if view == "side" and mirror and art.get("side_far"):
            items = art["side_far"]                         # 오른쪽을 볼 때 먼 쪽에 있는 장식은 따로 그려 둔 것을 사용
        else:
            items = art.get(view)
    px = None
    if items:
        px = _stretch(_pixels(items, art["pal"]), hw - BASE_HW)
        if mirror:
            px = _mirror(px, hw)
        if dx or dy:
            px = {(l, c + dx, r + dy): col for (l, c, r), col in px.items()}
    _BUILD_CACHE[ck] = px
    return px


# ───────────────────────── 캐릭터 이미지에서 머리 찾기 ─────────────────────────
_LM_CACHE = {}


def _native_view(spr):
    """화면용으로 키운 캐릭터 이미지를 원래 도트 칸 단위로 다시 읽을 수 있게 한다."""
    w, h = spr.get_size()
    nw, nh = max(1, round(w / SCALE)), max(1, round(h / SCALE))
    return w, h, nw, nh


def landmarks(spr):
    """머리의 맨 윗줄(top), 가장 넓은 줄의 좌우 끝(hx0, hx1)을 도트 칸 단위로 찾는다. 머리를 못 찾으면 None.
    머리카락 색은 '캐릭터에서 가장 위에 있는 줄의 색'으로 정하므로 검정이 아닌 머리색(금발·갈색 등)도 동작한다."""
    hit = _LM_CACHE.get(id(spr))
    if hit is not None and hit[0] is spr:
        return hit[1]
    w, h, nw, nh = _native_view(spr)
    xs = [int((i + 0.5) * w / nw) for i in range(nw)]
    ys = [int((j + 0.5) * h / nh) for j in range(nh)]
    cols = [[spr.get_at((xs[i], ys[j])) for i in range(nw)] for j in range(nh)]
    top = next((j for j in range(nh) if sum(1 for c in cols[j] if c[3] > 128) >= 3), None)
    lm = None
    if top is not None:
        row = [tuple(c[:3]) for c in cols[top] if c[3] > 128]
        ref = max(set(row), key=row.count)                       # 맨 윗줄에서 가장 많은 색 = 머리카락 색
        def is_hair(c):
            return c[3] > 128 and abs(c[0] - ref[0]) + abs(c[1] - ref[1]) + abs(c[2] - ref[2]) < 120
        band = [i for j in range(top + 3, min(nh, top + 6)) for i in range(nw) if is_hair(cols[j][i])]
        if band:
            lm = (top, min(band), max(band))
    _LM_CACHE[id(spr)] = (spr, lm)
    return lm


# ───────────────────────── 합성 ─────────────────────────
_COMPOSE_CACHE = {}


def _compose(key, view, mirror, lm, spr, origin_native_offset, character):
    """한 악세사리의 (뒤쪽 Surface, 앞쪽 Surface, 화면 오프셋)을 만든다.  결과는 캐릭터 이미지별로 캐시."""
    top, hx0, hx1 = lm
    hw = hx1 - hx0 + 1
    ck = (key, view, mirror, hx0, hx1, top, id(spr), character)
    hit = _COMPOSE_CACHE.get(ck)
    if hit is not None and hit[0] is spr:
        return hit[1]
    prof = CHARACTER_PROFILES.get(character, DEFAULT_PROFILE)
    art = ART[key]
    slot_dy = prof["head_dy"] if art["slot"] == "head" else prof["face_dy"]
    ov = prof["overrides"].get(key, {}).get(view, (0, 0))
    px = _build(key, view, mirror, hw, prof["dx"] + ov[0], slot_dy + ov[1])
    result = None
    if px:
        xs = [hx0 + c for (_, c, _) in px]
        ys = [top + r for (_, _, r) in px]
        # 캐릭터 도트 격자와 확대 경계가 어긋나지 않도록 짝수 칸에서 시작해 짝수 칸 크기로 만든다 (SCALE=2.5 에서 정확히 맞물림)
        x0, y0 = (min(xs) // 2) * 2, (min(ys) // 2) * 2
        cw = ((max(xs) - x0 + 1) + 1) // 2 * 2
        ch = ((max(ys) - y0 + 1) + 1) // 2 * 2
        layers = {}
        for lay in ("b", "f"):
            s = pygame.Surface((cw, ch), pygame.SRCALPHA)
            for (l, c, r), col in px.items():
                if l == lay:
                    s.set_at((hx0 + c - x0, top + r - y0), (col[0], col[1], col[2], 255))
            layers[lay] = pygame.transform.scale(s, (round(cw * SCALE), round(ch * SCALE)))   # 최근접 확대: 도트 경계 유지, 블러 없음
        pos = (round(x0 * SCALE), round(y0 * SCALE))
        back = layers["b"]
        if any(l == "b" for (l, _, _) in px):
            # 뒤쪽 레이어: 캐릭터가 그려진 자리는 지우고, 머리 밖으로 나온 부분만 남긴다 (머리카락 뒤로 들어간 효과)
            cut = pygame.Surface(back.get_size(), pygame.SRCALPHA)
            cut.fill((255, 255, 255, 255))
            sil = pygame.mask.from_surface(spr, 100)
            sil.to_surface(cut, setcolor=(0, 0, 0, 0), unsetcolor=None, dest=(-pos[0], -pos[1]))
            back = back.copy()
            back.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        else:
            back = None
        front = layers["f"] if any(l == "f" for (l, _, _) in px) else None
        result = (back, front, pos)
    _COMPOSE_CACHE[ck] = (spr, result)
    return result


_VIEW = {"down": ("front", False), "up": ("back", False), "left": ("side", False), "right": ("side", True)}
_fallback = None


def set_fallback(fn):
    """도트 아트가 없는 새 악세사리를 위한 대비책: fn(key) -> 원본 Surface.  (현재 등록된 10종은 모두 아트가 있음)"""
    global _fallback
    _fallback = fn


def draw(screen, equipped, spr, origin, facing, character="professor"):
    """장착한 악세사리를 캐릭터(spr, origin)에 입혀서 그린다.
    equipped = {"head": 키, "face": 키}.  캐릭터를 먼저 그린 뒤 호출한다.
    순서: 뒤쪽 레이어(머리 → 얼굴) → 앞쪽 레이어(머리 → 얼굴)."""
    if not equipped:
        return
    lm = landmarks(spr)
    if lm is None:
        return
    view, mirror = _VIEW.get(facing, ("front", False))
    parts = []
    for slot in ("head", "face"):
        key = equipped.get(slot)
        if key in ART and ART[key]["slot"] == slot:
            res = _compose(key, view, mirror, lm, spr, None, character)
            if res:
                parts.append(res)
    ox, oy = origin
    for back, _, pos in parts:
        if back is not None:
            screen.blit(back, (ox + pos[0], oy + pos[1]))
    for _, front, pos in parts:
        if front is not None:
            screen.blit(front, (ox + pos[0], oy + pos[1]))
