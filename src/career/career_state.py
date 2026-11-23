# -*- coding: utf-8 -*-
"""교수님 키우기: 다른 미니게임과 공유하는 JSON 저장/승급 규칙.

모든 금액은 실제 화폐가 아닌 게임 속 원화(정수)입니다.
미니게임 측 사용 예시:
    from career_state import get_status, award_minigame
    if get_status()["직책"] == "학부생":
        print("현재 학부생입니다")
    result = award_minigame(15000, "코딩 미니게임")
    print(result["지급액"])  # 학부생 15,000원, 석사 150,000원 ...

저장 파일: 이 파이썬 파일과 같은 폴더의 professor_save.json
"""

import json
import os
import random
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

SAVE_PATH = Path(os.environ.get(
    "PROFESSOR_SAVE_PATH", str(Path(__file__).resolve().parent / "professor_save.json")
)).resolve()

# 각 직책에서 벌 수 있는 상금은 '기본 상금 1~2만원 × 배율' 입니다.
# upgrade_cost, success_rate, success_bonus는 다음 직책에 도전할 때 사용합니다.
CAREER = [
    {"직책": "학부생", "배율": 1, "승급대상": "석사", "참가비": 100_000, "확률": 0.70,
     "성공보너스": 50_000, "시나리오": "연구실 프로젝트 입단 심사"},
    {"직책": "석사", "배율": 10, "승급대상": "박사", "참가비": 1_500_000, "확률": 0.60,
     "성공보너스": 750_000, "시나리오": "박사과정 연구계획서 심사"},
    {"직책": "박사", "배율": 100, "승급대상": "교수", "참가비": 15_000_000, "확률": 0.45,
     "성공보너스": 7_500_000, "시나리오": "교수 임용 공개 심사"},
    {"직책": "교수", "배율": 1000, "승급대상": "일본 진출 교수", "참가비": 150_000_000, "확률": 0.30,
     "성공보너스": 75_000_000, "시나리오": "일본 명문대 초빙 교수 최종 면접"},
    {"직책": "일본 진출 교수", "배율": 10000, "승급대상": None, "참가비": 0, "확률": 0.0,
     "성공보너스": 0, "시나리오": "세계 무대로!"},
]
RANK_NAMES = [entry["직책"] for entry in CAREER]

SUCCESS_STORIES = [
    ["교수님이 코드를 보고 감탄했다! 연구실 합격!", "밤샘 디버깅이 빛을 발했다! 석사과정 진출!"],
    ["실험 결과 대성공! 박사과정 합격 통보!", "심사위원이 연구계획서에 만점을 줬다!"],
    ["전설의 논문이 학계를 뒤흔들었다! 교수 임용!", "최종 공개강의에서 박수갈채! 정교수의 길!"],
    ["도쿄에서 초빙장이 도착했다! 일본 진출 성공!", "국제 학술대회에서 스카우트! 일본 교수 취임!"],
]
FAIL_STORIES = [
    ["프로젝트 서버가 다운됐다! 참가비 증발...", "발표 도중 코드를 잘못 실행했다! 탈락!"],
    ["논문 심사 직전에 실험 데이터가 꼬였다!", "연구계획서 보완 요청! 이번에는 탈락..."],
    ["공개강의에서 질문 폭탄! 임용 불발!", "경쟁 후보가 엄청난 논문을 냈다!"],
    ["최종 면접에서 통역 사고! 일본 진출 좌절!", "일본 연구비 예산 삭감! 초빙 무산!"],
]


def format_won(amount):
    return f"{int(amount):,}원"


def default_status():
    return {
        "버전": 1,
        "직책": "학부생",
        "돈": 0,
        "보상배율": 1,
        "멘탈": 100,
        "에너지": 100,
        "재미": 100,
        "승급시도": 0,
        "승급성공": 0,
        "미니게임횟수": 0,
        "누적상금": 0,
        "최근이벤트": "새내기 학부생의 연구 인생 시작!",
        "기록": [],
    }


def _normalize(source):
    data = default_status()
    if isinstance(source, dict):
        data.update(source)
    if data["직책"] not in RANK_NAMES:
        data["직책"] = "학부생"
    for key in ("돈", "승급시도", "승급성공", "미니게임횟수", "누적상금"):
        try:
            data[key] = max(0, int(data[key]))
        except (ValueError, TypeError, OverflowError):
            data[key] = 0
    for key in ("멘탈", "에너지", "재미"):
        try:
            data[key] = max(0, min(100, int(data[key])))
        except (ValueError, TypeError, OverflowError):
            data[key] = 100
    data["보상배율"] = CAREER[RANK_NAMES.index(data["직책"])]["배율"]
    if not isinstance(data.get("기록"), list):
        data["기록"] = []
    data["기록"] = data["기록"][-20:]
    return data


@contextmanager
def _file_lock():
    """다른 파이썬 게임 프로세스와 저장 동시 수정할 때 순서대로 처리."""
    SAVE_PATH.parent.mkdir(parents=True, exist_ok=True)
    lock_path = str(SAVE_PATH) + ".lock"
    with open(lock_path, "a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _read():
    if not SAVE_PATH.exists():
        return default_status()
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as fp:
            return _normalize(json.load(fp))
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError(f"저장 파일 형식에 문제가 있습니다: {SAVE_PATH}") from exc


def _write(data):
    """임시 파일을 완성한 뒤 교체해 JSON 절반만 저장되는 일 방지."""
    fd, tmp = tempfile.mkstemp(prefix=".professor_", suffix=".json", dir=str(SAVE_PATH.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(_normalize(data), fp, indent=2, ensure_ascii=False)
            fp.write("\n")
        os.replace(tmp, SAVE_PATH)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _log(data, message):
    data["최근이벤트"] = message
    data["기록"].append({"시간": datetime.now().isoformat(timespec="seconds"), "내용": message})
    data["기록"] = data["기록"][-20:]


def get_status():
    """미니게임과 메인 게임에서 공유하는 최신 JSON 데이터(딕셔너리)."""
    if not SAVE_PATH.exists():
        with _file_lock():
            if not SAVE_PATH.exists():
                _write(default_status())
    return _read()


def get_job():
    return get_status()["직책"]


def get_multiplier():
    return get_status()["보상배율"]


def get_money():
    return get_status()["돈"]


def award_minigame(base_reward, game_name="미니게임"):
    """승리 시 기본상금 × 현 직책 배율을 지급. 실패면 base_reward=0.

    기본상금 예시: 10,000~20,000원. 금액 계산/저장은 한 번만 호출할 것.
    반환: {"지급액": int, "직책": str, "배율": int, "현재돈": int, "멘탈": int}
    """
    if isinstance(base_reward, bool) or not isinstance(base_reward, int) or base_reward < 0:
        raise ValueError("base_reward는 0 이상의 정수(원)여야 합니다")
    with _file_lock():
        data = _read()
        earned = base_reward * data["보상배율"]
        data["돈"] += earned
        data["누적상금"] += earned
        data["미니게임횟수"] += 1
        if earned > 0:
            data["멘탈"] = min(100, data["멘탈"] + 8)
            data["에너지"] = min(100, data["에너지"] + 5)
            data["재미"] = min(100, data["재미"] + 4)
        msg = f"{game_name}: {format_won(earned)} 획득" if earned else f"{game_name}: 보상 없이 종료"
        _log(data, msg)
        _write(data)
        return {"지급액": earned, "직책": data["직책"], "배율": data["보상배율"],
                "현재돈": data["돈"], "멘탈": data["멘탈"]}


def attempt_promotion(rng=None):
    """재화가 충분할 때 비용을 먼저 소모하고, 확률대로 단 한 번 승급 판정.

    실패하면 비용 손실 + 멘탈 -25, 에너지 -20, 재미 -15.
    멘탈이 40 미만이면 미니게임으로 회복 후 재도전.
    성공하면 다음 직책 + 비용의 50% 보너스 + 멘탈 20/에너지 10/재미 10 회복.
    rng: random.Random과 유사한 객체(자동 테스트에서만 사용).
    """
    rng = rng if rng is not None else random
    with _file_lock():
        data = _read()
        idx = RANK_NAMES.index(data["직책"])
        conf = CAREER[idx]
        if idx == len(CAREER) - 1:
            return {"시도함": False, "성공": False, "내용": "최고 직책에 도달했습니다!", "상태": data}
        if data["돈"] < conf["참가비"]:
            need = conf["참가비"] - data["돈"]
            return {"시도함": False, "성공": False,
                    "내용": f"연구비 부족! {format_won(need)} 더 필요합니다.", "상태": data}
        if data["멘탈"] < 40:
            return {"시도함": False, "성공": False,
                    "내용": "멘탈이 40 미만입니다. 미니게임 성공으로 회복하세요!", "상태": data}

        data["돈"] -= conf["참가비"]
        data["승급시도"] += 1
        won = rng.random() < conf["확률"]
        if won:
            data["직책"] = CAREER[idx + 1]["직책"]
            data["보상배율"] = CAREER[idx + 1]["배율"]
            data["돈"] += conf["성공보너스"]
            data["승급성공"] += 1
            data["멘탈"] = min(100, data["멘탈"] + 20)
            data["에너지"] = min(100, data["에너지"] + 10)
            data["재미"] = min(100, data["재미"] + 10)
            story = rng.choice(SUCCESS_STORIES[idx])
            message = f"승급 성공! {story} 보너스 {format_won(conf['성공보너스'])}!"
        else:
            data["멘탈"] = max(0, data["멘탈"] - 25)
            data["에너지"] = max(0, data["에너지"] - 20)
            data["재미"] = max(0, data["재미"] - 15)
            story = rng.choice(FAIL_STORIES[idx])
            message = f"승급 실패! {story} 참가비 {format_won(conf['참가비'])} 손실!"
        _log(data, message)
        _write(data)
        return {"시도함": True, "성공": won, "내용": message, "줄거리": story,
                "사용비용": conf["참가비"], "보너스": conf["성공보너스"] if won else 0,
                "이전직책": conf["직책"], "현재직책": data["직책"], "상태": data}
