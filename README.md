# Ayat Hafalan One-to-One · 일대일 암송말씀

Antioch Indonesian Community (안디옥인도네시아선교회) 일대일 교재(AIC판)의 암송말씀 25구절을
폰에서 보는 카드 앱(PWA)입니다. TB(Terjemahan Baru)를 위에, 우리말성경을 아래에 적었습니다.

- 열기: https://cura4world.github.io/aic-hafalan/
- 홈 화면에 추가
  - iPhone(Safari): 공유 버튼 → "홈 화면에 추가"
  - Android(Chrome): 메뉴(⋮) → "홈 화면에 추가" 또는 "앱 설치"
- 내용을 고친 뒤에는 `sw.js`의 `VERSION` 값을 올려야 이미 설치한 폰에도 새 내용이 반영됩니다.
- 인도네시아어 본문 음성: `audio/01.mp3`~`25.mp3` (Gemini TTS, 목소리 Charon). 다시 만들 때는 `tools/tts_gemini.py`를 쓰고, API 키는 환경변수(GEMINI_API_KEY)로만 넣습니다.
