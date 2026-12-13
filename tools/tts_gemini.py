#!/usr/bin/env python3
"""index.html 의 DATA 카드를 Gemini TTS 로 읽어 mp3 로 저장한다.

사용 예:
    python tools/tts_gemini.py --only 1 --voice Kore --out _samples

API 키는 환경변수 GEMINI_API_KEY (없으면 GOOGLE_API_KEY) 에서만 읽는다.
표준 라이브러리만 쓰며, mp3 변환에 ffmpeg 가 필요하다.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = [
    "gemini-2.5-pro-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-flash-preview-tts",
]
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
INSTRUCTION = (
    "Bacakan teks berikut dalam bahasa Indonesia dengan jelas dan wajar, "
    "dengan kecepatan bicara normal seperti rekaman pembacaan Alkitab pada umumnya:"
)

# ---------- 숫자 → 인도네시아어 ----------
_ONES = ["nol", "satu", "dua", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan"]


def num_id(n: int) -> str:
    """0~999 정도까지 지원 (성경 장·절 번호용)."""
    if n < 10:
        return _ONES[n]
    if n == 10:
        return "sepuluh"
    if n == 11:
        return "sebelas"
    if n < 20:
        return _ONES[n - 10] + " belas"
    if n < 100:
        t, o = divmod(n, 10)
        return _ONES[t] + " puluh" + (" " + _ONES[o] if o else "")
    if n < 1000:
        h, r = divmod(n, 100)
        head = "seratus" if h == 1 else _ONES[h] + " ratus"
        return head + (" " + num_id(r) if r else "")
    raise ValueError(f"지원하지 않는 숫자: {n}")


def ref_to_words(ref: str) -> str:
    """'Filipi 4:6-7' → 'Filipi pasal empat ayat enam sampai tujuh.'"""
    m = re.fullmatch(r"(.+?)\s+(\d+):(\d+)(?:-(\d+))?", ref.strip())
    if not m:
        raise ValueError(f"주소를 해석할 수 없음: {ref}")
    book, ch, v1, v2 = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
    bm = re.match(r"(\d+)\s+(.*)", book)  # '1 Korintus' → 'Satu Korintus'
    if bm:
        book = num_id(int(bm.group(1))).capitalize() + " " + bm.group(2)
    verses = num_id(v1) + (" sampai " + num_id(int(v2)) if v2 else "")
    return f"{book} pasal {num_id(ch)} ayat {verses}."


# ---------- 데이터 ----------
def load_data():
    s = (ROOT / "index.html").read_text(encoding="utf-8")
    i = s.index("const DATA=") + len("const DATA=")
    return json.JSONDecoder().raw_decode(s[i:])[0]


def card_text(card: dict) -> str:
    body = " ".join(t.strip() for _, t in card["tb"])
    return ref_to_words(card["ref"]) + " " + body


# ---------- Gemini 호출 ----------
def get_key() -> str:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        sys.exit("GEMINI_API_KEY (또는 GOOGLE_API_KEY) 환경변수가 없습니다.")
    return key


def call_model(model: str, text: str, voice: str, key: str) -> bytes:
    payload = {
        "contents": [{"parts": [{"text": f"{INSTRUCTION}\n\n{text}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    req = urllib.request.Request(
        API.format(model=model),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        resp = json.load(r)
    for part in resp["candidates"][0]["content"]["parts"]:
        if "inlineData" in part:
            return base64.b64decode(part["inlineData"]["data"])
    raise RuntimeError("응답에 오디오가 없음")


def synth(text: str, voice: str, key: str, preferred=None):
    """모델을 순서대로 시도해 처음 성공한 (모델명, PCM) 을 돌려준다."""
    order = ([preferred] if preferred else []) + [m for m in MODELS if m != preferred]
    errors = []
    for model in order:
        try:
            return model, call_model(model, text, voice, key)
        except urllib.error.HTTPError as e:
            errors.append(f"{model}: HTTP {e.code} {e.read().decode('utf-8', 'replace')[:200]}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{model}: {type(e).__name__} {e}")
        print(f"  ! {errors[-1]}", file=sys.stderr)
    raise RuntimeError("모든 모델 실패:\n" + "\n".join(errors))


def pcm_to_mp3(pcm: bytes, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
           "-i", "pipe:0", "-ac", "1", "-b:a", "64k", str(dest)]
    subprocess.run(cmd, input=pcm, check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", default="Kore", help="목소리 이름 (기본 Kore)")
    ap.add_argument("--only", type=int, help="카드 번호 1~25 (생략하면 전체)")
    ap.add_argument("--out", default="_samples", help="출력 폴더 (기본 _samples)")
    a = ap.parse_args()

    data = load_data()
    if a.only is not None and not 1 <= a.only <= len(data):
        sys.exit(f"--only 는 1~{len(data)} 사이여야 합니다.")
    key = get_key()
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    idx = [a.only] if a.only else range(1, len(data) + 1)

    preferred = None
    for n in idx:
        text = card_text(data[n - 1])
        print(f"[{n:02d}] {data[n-1]['ref']} / {a.voice}\n  글: {text}")
        model, pcm = synth(text, a.voice, key, preferred)
        preferred = model  # 한 번 되는 모델은 다음 카드에도 먼저 쓴다
        dest = out / f"{n:02d}_{a.voice}.mp3"
        pcm_to_mp3(pcm, dest)
        print(f"  모델: {model} → {dest} ({len(pcm)/48000:.1f}초)")


if __name__ == "__main__":
    main()
