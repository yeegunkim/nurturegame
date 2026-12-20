두더지 잡기
1) pip install pygame   (pygame 2.x 필요)
2) python whack_a_mole.py
한글이 네모로 나오면 assets/font.ttf 로 한글 폰트를 넣어주세요.

[사운드]
- 인트로 BGM(장면 1~5 + 마지막 화면), 게임 BGM(LEVEL 1~5, 레벨이 오를수록 BPM 108→124→140→158→178),
  음성 대사 4종, 시작/레벨업/5초 카운트다운/교수님 등장 효과음이 whack_a_mole.py 에 직접 통합되어 있습니다.
- 별도의 사운드 모듈이나 생성 스크립트 없이 assets/sounds/ 의 WAV 파일만 pygame.mixer 로 재생합니다.
- 파일이 없거나 오디오 장치가 없어도 게임은 오류 없이 실행됩니다 (해당 소리만 생략).
- 음량/카운트다운 시작 초 등은 whack_a_mole.py 의 [BGM / 효과음 / 음성 시스템] 블록 위쪽 설정 값(BGM_VOLUME 등)에서 바꿉니다. ENABLE_SOUND = False 로 끌 수 있습니다.
