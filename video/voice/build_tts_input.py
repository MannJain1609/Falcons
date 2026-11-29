"""Extract the spoken narration from docs/demo-script.md (the `>` quoted lines, in order).

Paragraphs are joined with a blank line so the TTS take pauses naturally at beat breaks.
Usage: python video/voice/build_tts_input.py [--stats]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "docs" / "demo-script.md"


def paragraphs() -> list[str]:
    out = []
    for line in SCRIPT.read_text(encoding="utf-8").splitlines():
        if line.startswith("> "):
            out.append(line[2:].strip())
    return out


def main() -> None:
    paras = paragraphs()
    text = "\n\n".join(paras)
    if "--stats" in sys.argv:
        words = len(re.findall(r"\b[\w'-]+\b", text))
        print(f"paragraphs={len(paras)} words={words} chars={len(text)} "
              f"est@150wpm={words / 150 * 60:.0f}s est@160wpm={words / 160 * 60:.0f}s")
        word_re = re.compile(r"\b[\w'-]+\b")
        for i, p in enumerate(paras):
            print(f"  beat {i}: {len(word_re.findall(p))} words")
    else:
        sys.stdout.write(text + "\n")


if __name__ == "__main__":
    main()
