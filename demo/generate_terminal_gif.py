"""Render the reproducible v0.2 terminal demo as a self-contained animated GIF."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1200, 760
FPS = 10
BG = "#080b10"
PANEL = "#0d1219"
TEXT = "#d8dee9"
MUTED = "#7d8a9b"
GREEN = "#72e0b1"
RED = "#ff7279"
YELLOW = "#f5c777"
CYAN = "#79c8ff"
BORDER = "#273140"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
FONT = ImageFont.truetype(FONT_PATH, 22)
SMALL = ImageFont.truetype(FONT_PATH, 18)
BOLD = ImageFont.truetype(BOLD_PATH, 22)
TITLE = ImageFont.truetype(BOLD_PATH, 20)

# (text, color, reveal duration, hold duration). Timing is presentation only;
# states and commands reproduce demo/differential_demo.py's real result.
SCRIPT = [
    ("soham@dev:~/payments-service$ catch verify --base main", TEXT, 1.8, 0.5),
    ("", TEXT, 0, 0.25),
    ("CatchDev v0.3.0    differential verification", CYAN, 0, 0.55),
    ("base    8f31c2a    main", MUTED, 0, 0.25),
    ("current 8f31c2a    working tree", MUTED, 0, 0.25),
    ("snapshots  base ready  /  current ready", GREEN, 0, 0.65),
    ("", TEXT, 0, 0.25),
    ("UNIT    junit    matched environment", TEXT, 0, 0.35),
    ("  PRE_EXISTING  demo.inherited", YELLOW, 0.4, 0.2),
    ("                same assertion at both revisions", MUTED, 0, 0.35),
    ("  NEW           demo.introduced", RED, 0.4, 0.2),
    ("                base passed; current failed", MUTED, 0, 0.55),
    ("", TEXT, 0, 0.2),
    ("SECURITY    sarif    matched environment", TEXT, 0, 0.35),
    ("  NEW           DEMO001:app.py", RED, 0.4, 0.2),
    ("                finding exists only at current", MUTED, 0, 0.65),
    ("", TEXT, 0, 0.2),
    ("RESULT: FAIL    exit 1", RED, 0, 0.8),
    ("2 new observations    1 inherited    evidence saved", TEXT, 0, 0.85),
    ("", TEXT, 0, 0.2),
    ("soham@dev:~/payments-service$ catch validate catch-evidence.json", TEXT, 1.6, 0.3),
    ("VALID    schema catchdev.evidence.v0    digest verified", GREEN, 0, 2.2),
]


def timeline():
    frames = []
    for index, (_, _, reveal, hold) in enumerate(SCRIPT):
        if reveal:
            for elapsed in range(1, max(2, round(reveal * FPS)) + 1):
                frames.append((index, elapsed / (reveal * FPS)))
        else:
            frames.append((index, 1.0))
        frames.extend([(index, 1.0)] * max(1, round(hold * FPS)))
    return frames


def draw_frame(position: int, fraction: float, frame_number: int) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((18, 18, WIDTH - 18, HEIGHT - 18), radius=20,
                           fill=PANEL, outline=BORDER, width=2)
    for x, color in [(50, "#ff5f57"), (82, "#febc2e"), (114, "#28c840")]:
        draw.ellipse((x - 8, 47 - 8, x + 8, 47 + 8), fill=color)
    draw.text((WIDTH / 2, 48), "CatchDev | differential verification", font=TITLE,
              fill=MUTED, anchor="mm")
    draw.line((36, 82, WIDTH - 36, 82), fill=BORDER, width=1)

    y = 116
    for index, (text, color, _, _) in enumerate(SCRIPT):
        if index > position:
            break
        visible = text
        if index == position and fraction < 1:
            visible = text[:round(len(text) * fraction)]
        font = BOLD if text.startswith(("UNIT", "SECURITY", "RESULT")) else FONT
        if text.startswith(("base ", "current", "snapshots")):
            font = SMALL
        if text:
            draw.text((52, y), visible, font=font, fill=color)
        if index == position and (frame_number // 5) % 2 == 0:
            cursor_x = 52 + draw.textlength(visible, font=font) + 3
            draw.rectangle((cursor_x, y + 2, cursor_x + 11, y + 25), fill=CYAN)
        y += 27 if text else 15
    draw.text((WIDTH - 48, HEIGHT - 40), "UNSIGNED EVIDENCE  /  DETERMINISTIC POLICY",
              font=SMALL, fill=MUTED, anchor="rs")
    return image


def main() -> None:
    output = Path(__file__).with_name("demo.gif")
    frames = timeline()
    rendered = [draw_frame(position, fraction, number)
                for number, (position, fraction) in enumerate(frames)]
    rendered[0].save(output, save_all=True, append_images=rendered[1:],
                     duration=round(1000 / FPS), loop=0, optimize=True,
                     disposal=2)
    print(f"Wrote {output} ({len(frames)} frames, {len(frames) / FPS:.1f}s)")


if __name__ == "__main__":
    main()
