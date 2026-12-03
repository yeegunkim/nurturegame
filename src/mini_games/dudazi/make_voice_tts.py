# -*- coding: utf-8 -*-
"""
make_voice_tts.py ― (선택) 음성 대사 4개를 '진짜 TTS 목소리'로 교체  [SOUND 추가]

기본으로 들어있는 voice_*.wav 는 make_sounds.py 가 합성한 임시 목소리입니다.
인터넷이 되는 PC 에서 아래처럼 실행하면 한국어 남성 신경망 TTS 로 4개 대사를 새로 만들어
assets/sounds/voice_*.wav 를 덮어씁니다. (기존 임시 파일은 assets/sounds/_synth_backup/ 에 보관)

    pip install edge-tts
    python make_voice_tts.py

  * ffmpeg 가 설치돼 있으면 무음 제거 + 44.1kHz 모노 WAV 로 변환합니다.
  * 목소리/속도/음높이는 아래 VOICE, LINES 에서 조절하세요.  (50대 아저씨 느낌 → 음높이를 더 낮추고 속도를 늦춤)
  * 직접 녹음했거나 다른 TTS 로 만든 파일을 같은 이름(voice_catch.wav 등)으로 넣어도 됩니다.
"""
import asyncio
import os
import shutil
import subprocess
import sys

try:
    import edge_tts
except ImportError:
    print("edge-tts 가 필요합니다:  pip install edge-tts")
    sys.exit(1)

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "sounds")
BACKUP = os.path.join(OUT_DIR, "_synth_backup")
VOICE = "ko-KR-InJoonNeural"          # 한국어 남성 목소리 (다른 후보: ko-KR-HyunsuMultilingualNeural)

# 파일명: (대사, 속도, 음높이, 음량)  ― 속도 +는 빠르게, 음높이 -는 낮게
LINES = {
    "voice_catch":   ("으악!!",            "+10%", "-12Hz", "+25%"),   # 놀라 당황
    "voice_miss":    ("놓쳤네~",            "-12%", "-22Hz", "+0%"),    # 능청스럽고 아쉽게
    "voice_aim":     ("조준 미스!!",        "+8%",  "-10Hz", "+30%"),   # 크고 장난스럽게
    "voice_levelup": ("어이쿠, 빨라졌네!",  "+22%", "-8Hz",  "+15%"),   # 당황해서 빠르게
}


async def synth(name, text, rate, pitch, volume):
    tmp = os.path.join(OUT_DIR, name + "._tts.mp3")
    await edge_tts.Communicate(text, VOICE, rate=rate, pitch=pitch, volume=volume).save(tmp)
    wav = os.path.join(OUT_DIR, name + ".wav")
    old_mp3 = os.path.join(OUT_DIR, name + ".mp3")
    if os.path.isfile(wav):                                  # 임시 합성 음성 백업
        os.makedirs(BACKUP, exist_ok=True)
        shutil.copy2(wav, os.path.join(BACKUP, name + ".wav"))
    if shutil.which("ffmpeg"):
        flt = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
               "silenceremove=start_periods=1:start_threshold=-45dB,areverse,loudnorm=I=-14:TP=-1.5")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-af", flt, "-ar", "44100", "-ac", "1", wav], check=True)
        os.remove(tmp)
        print("  %s.wav  ←  \"%s\"" % (name, text))
    else:                                                    # ffmpeg 가 없으면 mp3 로 사용 (wav 가 우선이라 wav 는 치워둠)
        os.replace(tmp, old_mp3)
        if os.path.isfile(wav):
            os.remove(wav)
        print("  %s.mp3  ←  \"%s\"   (ffmpeg 없음: mp3 로 저장, pygame 버전에 따라 mp3 재생이 안 될 수 있음)" % (name, text))


async def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name, (text, rate, pitch, vol) in LINES.items():
        await synth(name, text, rate, pitch, vol)
    print("완료! 게임을 다시 실행하세요.")


if __name__ == "__main__":
    asyncio.run(main())
