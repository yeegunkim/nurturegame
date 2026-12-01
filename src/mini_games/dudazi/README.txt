두더지 잡기
1) pip install pygame   (pygame 2.x 필요)
2) python whack_a_mole.py
한글이 네모로 나오면 assets/font.ttf 로 한글 폰트를 넣어주세요.

[사운드 추가]
- 인트로 BGM(장면 1~5 + 마지막 화면), 게임 BGM(LEVEL 1~5, 레벨이 오를수록 BPM 108→124→140→158→178),
  음성 대사 4종, 시작/레벨업/5초 카운트다운/교수님 등장 효과음이 추가되었습니다.
- 기존 게임 코드는 그대로이고, whack_a_mole.py 맨 아래 [SOUND 추가] 블록 + sound_system.py 가 소리만 얹습니다.
- 소리 파일은 assets/sounds/ 에 있습니다. 없으면 python make_sounds.py 로 다시 만들 수 있습니다. (numpy 필요)
- 파일이 없거나 오디오 장치가 없어도 게임은 오류 없이 기존처럼 실행됩니다.
- 음량/카운트다운 시작 초 등은 sound_system.py 맨 위 설정 값(BGM_VOLUME 등)에서 바꿉니다. ENABLE_SOUND = False 로 끌 수 있습니다.
- voice_*.wav 는 합성한 임시 목소리입니다. 진짜 아저씨 TTS 목소리로 바꾸려면:  pip install edge-tts  후  python make_voice_tts.py
