#!/usr/bin/env python3
"""
aa_tool.py — Bitmap-Driven East Asian Line-Art AA (MS PGothic & HeadKasen) Engine.

Zero-dependency beyond Pillow (PIL) + Python 3 stdlib:
  1. `phase`: Sweeps vertical 18px-row phase offsets (`--dy -12..+12`) on a line-art image and
     renders a zoomed eye/face alignment strip so tilted or winged eyes straddle row splits cleanly.
  2. `ink-box`: Measures actual rendered 16px/18px glyph bitmaps (not just advance box width!),
     reporting true black-ink pixel bounds `ink_x=[x0..x1], ink_y=[y0..y1]` and ASCII micro-previews.
  3. `grid`: Generates 1x or 2x Orinrin-compatible 18px-row / 10-dot trace rulers (`--dy` supported).
  4. `trace`: Extracts connected black-ink vector segments `V(xt->xb, dx=...)` & `H-TOP/MID/BOT[...]`
     from each 18px row of a pure black-on-white line-art image (e.g. Nano Banana Step 0 output).
  5. `suggest`: Bitmap-matches all cross-font-safe Shift-JIS glyphs & idioms against any `(row, x0..x1)`
     window of a line-art image using bidirectional Chamfer distance on actual rendered ink pixels.
  6. `pad`: Exact Shift-JIS (`U`-off) blank solver (`　` 11d, non-adjacent ` ` 5d, `.` 3d).
  7. `canvas` (`init` / `set` / `clear` / `zoom` / `export`): Persistent Orinrin-style incremental
     canvas editor with `[ALIGN-SHIFT]` target-vs-actual X drift detection and 3x region zoom overlays,
     preventing 35-row blind batch scripting and attention collapse.
  8. `check`: Unbiased pixel-bitmap row-to-row continuity analyzer (works across ALL font glyphs without
     favoring hardcoded tokens), hard Shift-JIS format checks, anti-Goodhart form checks, and 2D
     distance-transform `[DRIFT]` scoring against Nano Banana line art.
  9. `parts`: Looks up which glyph clusters the artist's own finished faces put at a given row/side of the
     eyes, converted to X positions on your canvas; `--sheet` renders the most similar faces.
 10. `region`: Per-row X extents of one flat-coloured area (skin, hair...) of the source image.
 11. `check` also lists `[EDGE]` hints: rows that stop well short of their neighbours on the right side.
 12. `lash`: Follows the joined strokes of an eyelash string and reports the angle and height of each piece;
     `--line` compares it with an eyelid line read off the line art.
 13. `canvas set`, `canvas export` and `check` print `[1DOT]`: rows where a repeated stroke jumps out of its own
     line by more than 1 dot and comes back, with the X that fixes it.
 14. `rules`: prints what the skill says about one part and stamps the canvas. `canvas set --part` refuses a part whose
     rules were not read, were changed since, or were read too long ago.
 15. `canvas set` refuses a new cluster that joins two glyphs the artist never joined, unless `--new` gives the reason.
 16. `face`: measures nose, mouth and chin against the eyes, and says where the nose and mouth belong.
 17. `eyespot`: tries turns, sizes and row positions of the picture and lists where both eyelids can be drawn well.
 18. `frame`: puts the picture on the canvas at that place; draws the line-art out of a colour picture when there is none.
 19. `steps` / `pick` / `done` / `skip` / `review` / `report`: numbered rules (resources/steps.json). A form is chosen before drawing,
     `canvas set` refuses a part that lacks it or breaks a rule, later parts wait, and the check list shows what was skipped.
 20. Each token on the canvas belongs to a part (`--part hair:bangs`): a patch only touches its own part. `canvas zoom`
     shows source, AA and 1x side by side, and `--try` compares variants without saving.
"""

import argparse
from collections import deque
from functools import lru_cache
import hashlib
import heapq
import json
import math
from pathlib import Path
import re
import sys
import time
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
BUNDLED_FONT = SKILL_DIR / "resources" / "HeadKasen-Web.ttf"
FACE_DATA = SKILL_DIR / "resources" / "diary_faces.json"
PAIR_DATA = SKILL_DIR / "resources" / "diary_pairs.json"
SKILL_DOC = SKILL_DIR / "SKILL.md"
RULE_DOCS = (SKILL_DOC, SKILL_DIR / "references" / "vocabulary-and-parts.md")  # both hold marked rules per part
WINDOWS_MSGOTHIC = Path(r"C:\Windows\Fonts\msgothic.ttc")

FONT_SIZE = 16
LINE_HEIGHT = 18

UNICODE_FORBIDDEN_SPACES = {
    0x00A0: "NO-BREAK SPACE",
    0x2000: "EN QUAD",
    0x2001: "EM QUAD",
    0x2002: "EN SPACE",
    0x2003: "EM SPACE",
    0x2004: "THREE-PER-EM SPACE",
    0x2005: "FOUR-PER-EM SPACE",
    0x2006: "SIX-PER-EM SPACE",
    0x2007: "FIGURE SPACE",
    0x2008: "PUNCTUATION SPACE",
    0x2009: "THIN SPACE",
    0x200A: "HAIR SPACE",
    0x200B: "ZERO WIDTH SPACE",
    0x202F: "NARROW NO-BREAK SPACE",
    0x205F: "MEDIUM MATHEMATICAL SPACE",
    0xFEFF: "ZERO WIDTH NO-BREAK SPACE",
}

# Glyphs whose width differs between MS PGothic and HeadKasen, for computers without MS PGothic (private-use codes excluded).
WIDTH_DIFFERS = set("TYy‖ｷｼﾜ")

BEGINNER_TRAPS = [
    (r"[●○◉◎☆★♥♡■□▲▼◆]", "Filled/geometric black symbol (avoid for anime eyes; use kanji/kana layering)"),
    (r"[─━]{3,}", "3+ rigid box-drawing horizontals (use '￣', '＿', or '_ - ￣' for organic curves)"),
    (r"│", "Box-drawing vertical '│' (use '|' 4d, 'ｉ' 4d, or 'l' 3d)"),
    (r"╱|╲|╳", "Unicode box-drawing diagonal (breaks Shift-JIS / MS PGothic)"),
    (r"[ⓐ-ⓩⒶ-Ⓩ]", "Circled alphabet (width mismatch between MS PGothic and HeadKasen)"),
    (r"∥", "Parallel symbol '∥' (glyph shape differs across web AA fonts)"),
]

FORM_TRAP_PATTERNS = [
    (r"/=+>|<+=＼|<=>|<=|=>", "Schematic ASCII-arrow prop ('<=', '=>'); sculpt ribbons/bows with r㍉, >─<, 〕〔, 厂/┐/┘, ノ, ⌒"),
    (r">r<", "Schematic '>r<' bow/knot symbol (sculpt ribbon loops with r㍉/ノ/乂/⌒/＞＜/厂)"),
    (r"^ ", "Leading halfwidth space ' ' at column 0 (may collapse on boards; start indented lines with '　' or '.')"),
    (r"(?<=[^.\n])[ 　]\.[ 　]", "Floating mid-air '.' isolated inside spaces (tuck '.' next to a stroke or at column 0)"),
    (r"\.[ 　]+\.", "Two separated '.' inside one blank gap (combine at col-0 or tuck adjacent to stroke)"),
    (r"(?:^|(?<=[ 　]))\.\.(?=[ 　])", "Double period '..' used as a blank adjuster (use one '.' or shift the token 1-2d)"),
    (r"[ 　]〕I", "Unpreceded vertical bracket cliff '〕I' (starts with a 15px vertical wall; precede with '⌒' or '√')"),
]

# Sparse tone such as `. . . .` or `: . : .`: three or more dots at a steady one-blank pitch are shading, not stray dots.
SPARSE_TONE = re.compile(r"(?:[.:]+[ 　]){2,}[.:]+")

# Comprehensive candidate pool for bitmap template matching (`suggest`).
# Filtered dynamically at runtime to guarantee CP932 + (MS PGothic width == HeadKasen width).
CANDIDATE_GLYPHS_AND_IDIOMS = [
    # Singles: verticals, brackets, curves
    "|", "l", "ｉ", "i", "!", "{", "}", "(", ")", "[", "]", "〔", "〕", "｛", "｝",
    # Singles: diagonals & corners
    "/", "／", "＼", "ﾉ", "ノ", "丿", "ｲ", "イ", "ﾚ", "レ", "√", "ｿ", "ソ", "ﾝ", "ン",
    "厂", "┐", "┘", "└", "┌", "く", "〉", "〈", "＞", "＜", "∧", "∨", "V", "Ｙ",
    "人", "八", "乂", "込", "叭", "彡", "ミ", "ﾐ", "り", "リ", "ﾂ", "ツ", "匕", "ﾋ",
    "て", "と", "つ", "う", "ぅ", "っ", "し", "じ", "ム", "ﾑ", "ﾏ", "マ", "ア", "ｱ", "ﾔ",
    # Singles: horizontals & ticks
    "￣", "＿", "_", "‐", "ｰ", "-", "━", "─", "=", "ﾆ", "ニ", "¨", "~", "～",
    "‘", "’", "′", "´", "`", "｀", ",", "，", "､", "、", "｡", "ﾟ", "o", "O", "◇",
    # Verified multi-char structural & curve idioms
    "|/", ":/", ".:", ":.", ":|", "l|", "i|", "|i", "||", "//", "／／", "＼＼",
    "V/", "v/", "∨/", "/∧", "/〉", "〈/", "‘i,", "‘,", "'，", "`､", "｀､", "/,", "'/",
    "_]", "〔_", "_￣", "￣_", "_-", "-_", "_-￣", "￣-_", "_ -￣", "￣- _",
    "_ -=ﾆ￣", "￣ﾆ=- _", "､丶｀", "_､''｀", "_、''｀", "_､ ''｀", "''\"~￣", "_､＜", "_､＜⌒", "｀`～､", "｀`～､、",
    "〕Iｯ｡,,_", "__,,.､vヽ`", "⌒〕Iｯ｡,,_", "〕Iｯ｡,,_ __,,.､vヽ`", "_､rf〔",
    ")>｡", "込､", ".ｲ", "＞-く", "＞　-く", ")>＜", ")>｡ 　＜", "＞.　_／", ".＞＜", "＞＜",
    "´^''冖''^｀", "´^''=‐- -‐=''^｀", "-‐━‐-", "''\"ﾟ~￣~ﾟ\"''", "''\"~~\"''", "''^~￣",
    "／⌒＼", "/⌒＼", "／￣＼", "/￣＼", "r⌒i", "f⌒)", "/⌒)", "r㍉",
    "＿ノ", "＼_ノ", "＼＿ノ", "＿彡", "＼_／", "＼＿／", "＼／", "＼/", "/＼", "〈〉",
]


def load_fonts():
    if not BUNDLED_FONT.exists():
        raise FileNotFoundError(f"Bundled font missing: {BUNDLED_FONT}")
    f_hk = ImageFont.truetype(str(BUNDLED_FONT), FONT_SIZE)
    f_msp = None
    if WINDOWS_MSGOTHIC.exists():
        try:
            f_msp = ImageFont.truetype(str(WINDOWS_MSGOTHIC), FONT_SIZE, index=2)
        except Exception:
            f_msp = None
    return f_hk, f_msp


def str_width(font: ImageFont.FreeTypeFont, s: str) -> int:
    return int(round(sum(font.getlength(c) for c in s)))


def is_cp932_and_crossfont_safe(f_hk, f_msp, tok: str) -> bool:
    if not tok or "\\" in tok or "  " in tok:
        return False
    for c in tok:
        if ord(c) in UNICODE_FORBIDDEN_SPACES:
            return False
        if len(c.encode("cp932", errors="ignore")) == 0:
            return False
        if c in WIDTH_DIFFERS or "\ue000" <= c <= "\uf8ff":
            return False
        if f_msp is not None and int(round(f_hk.getlength(c))) != int(round(f_msp.getlength(c))):
            return False
    return True


def render_token_bitmap(font: ImageFont.FreeTypeFont, tok: str, ink_thresh: int = 185):
    """
    Renders `tok` at (x=4, y=1) in an `(adv_w + 8) x 18` grayscale cell so overhanging
    glyphs are captured accurately. Coordinates in `ink_pts` are relative to `x=0` of `tok`.
    """
    adv_w = max(1, str_width(font, tok))
    pad_x = 6
    im = Image.new("L", (adv_w + pad_x * 2, LINE_HEIGHT), 255)
    dr = ImageDraw.Draw(im)
    dr.text((pad_x, 1), tok, fill=0, font=font)
    px = im.load()
    pts = []
    for y in range(LINE_HEIGHT):
        for x in range(adv_w + pad_x * 2):
            if px[x, y] < ink_thresh:
                pts.append((x - pad_x, y))
    if not pts:
        bbox = (0, 0, 0, 0)
    else:
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        bbox = (min(xs), min(ys), max(xs), max(ys))
    return {
        "tok": tok,
        "adv_w": adv_w,
        "bbox": bbox,
        "pts": pts,
        "im": im,
        "pad_x": pad_x,
    }


_GLYPH_BANK_CACHE = None


def get_glyph_bank(f_hk, f_msp):
    global _GLYPH_BANK_CACHE
    if _GLYPH_BANK_CACHE is not None:
        return _GLYPH_BANK_CACHE
    bank = []
    seen = set()
    for tok in CANDIDATE_GLYPHS_AND_IDIOMS:
        if tok in seen:
            continue
        seen.add(tok)
        if not is_cp932_and_crossfont_safe(f_hk, f_msp, tok):
            continue
        info = render_token_bitmap(f_hk, tok)
        if len(info["pts"]) >= 3:
            bank.append(info)
    _GLYPH_BANK_CACHE = bank
    return bank


def enumerate_clean_blanks(
    min_w: int,
    max_w: int,
    left_margin: bool,
    allow_dots: bool = True,
) -> list[tuple[str, int, int]]:
    """
    Enumerates clean Shift-JIS ('U'-off) blank strings whose width lies in `[min_w..max_w]`,
    returning `[(blank_str, width, periods_used), ...]`.
      - Uses fullwidth `'　'` (11d), single halfwidth `' '` (5d, never `'  '`), and `'.'` (3d).
      - Never starts column 0 (`left_margin=True`) with a bare halfwidth space `' '` (prevents board stripping;
        `'. 　'` starting with `'.'` IS valid and standard!).
      - Never floats `'.'` isolated between spaces (`' . '` / `'　.　'`) and never puts two separated
        periods (`'.　.'`) in one gap; periods are placed at column 0 (`'.' + sp`, `'..' + sp`) or
        tucked directly adjacent to a stroke (`sp + '.'`, `sp + '..'`, `'.' + sp`).
    """
    if max_w <= 0:
        return [("", 0, 0)]

    # Base pure-space combinations: `a * 11 ('　') + b * 5 (' ')` with `b <= a + 1` (no `'  '`)
    space_for_w = {}
    for a in range(0, max_w // 11 + 2):
        for b in range(0, min(a + 2, (max_w - a * 11) // 5 + 3)):
            w_sp = a * 11 + b * 5
            if w_sp < 0 or w_sp > max_w + 3:
                continue
            if b == 0:
                sp = "　" * a
            elif b <= a:
                parts = []
                for k in range(a):
                    parts.append("　")
                    if k < b:
                        parts.append(" ")
                sp = "".join(parts)
            else:
                # b == a + 1: starts and ends with single ' ', e.g. ' ', ' 　 ', ' 　 　 '
                if a == 0:
                    sp = " "
                else:
                    chunks = [" "]
                    for _ in range(a):
                        chunks.append("　")
                        chunks.append(" ")
                    sp = "".join(chunks)
            if "  " in sp:
                continue
            if w_sp not in space_for_w or len(sp) < len(space_for_w[w_sp]):
                space_for_w[w_sp] = sp

    out = []
    # 0 periods (at left_margin, forbid starting col-0 with bare halfwidth ' '!)
    for w_sp, sp in space_for_w.items():
        if left_margin and sp.startswith(" "):
            continue
        if min_w <= w_sp <= max_w:
            out.append((sp, w_sp, 0))

    if allow_dots:
        if left_margin:
            # Column-0 dot adjustment: '.' + sp (+3d) or '..' + sp (+6d); '.' at col-0 safely guards leading ' '!
            for w_sp, sp in space_for_w.items():
                tw1 = 3 + w_sp
                if min_w <= tw1 <= max_w:
                    out.append(("." + sp, tw1, 1))
                tw2 = 6 + w_sp
                if min_w <= tw2 <= max_w:
                    out.append((".." + sp, tw2, 2))
        else:
            # Interior dot adjustment: at most ONE '.' (+3d) tucked right adjacent to a stroke (never '..' dashed lines!)
            for w_sp, sp in space_for_w.items():
                tw1 = w_sp + 3
                if min_w <= tw1 <= max_w:
                    out.append((sp + ".", tw1, 1))
                    if w_sp > 0 and not sp.startswith(" "):
                        out.append(("." + sp, tw1, 1))

    return out


def solve_shiftjis_blank(
    target_dots: int,
    max_dots: int = 2,
    left_margin: bool = True,
) -> tuple[str, int, int]:
    """
    Exact Shift-JIS ('U'-off) blank/dot-adjustment solver using:
      - Fullwidth space '　' (11d)
      - Single halfwidth space ' ' (5d, NEVER consecutive '  ' and NEVER bare at col 0)
      - Period '.' (3d, at col-0 or tucked adjacent to strokes, never floating mid-space)
    """
    if target_dots <= 0:
        return ("", 0, 0)

    cands = enumerate_clean_blanks(
        max(0, target_dots - 5),
        target_dots + 5,
        left_margin=left_margin,
        allow_dots=(max_dots >= 1),
    )
    cands = [c for c in cands if c[2] <= max_dots]
    if not cands:
        q11 = max(1, round(target_dots / 11))
        return ("　" * q11, q11 * 11, 0)

    cands.sort(key=lambda it: (abs(it[1] - target_dots), it[2], len(it[0])))
    return cands[0]


def prepare_reference_image(
    img_path: str,
    rows: int,
    crop_top: int = 0,
    crop_bottom: int = 0,
    crop_left: int = 0,
    crop_right: int = 0,
    rotate: float = 0.0,
    eye_box: str = "",
    eye_lines: int = 2,
    target_eye_row: int = -1,
    dy: int = 0,
) -> tuple[Image.Image, dict]:
    """
    Prepares and scales the source/line-art image onto `rows * 18` pixel height.
    `dy` shifts the image vertically in canvas pixels (+dy moves image down, -dy moves image up)
    so 18px row boundaries align optimally across both eyes, mouth, and chin.
    """
    im = Image.open(img_path).convert("RGBA")
    if abs(rotate) > 1e-3:
        im = im.rotate(rotate, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=(255, 255, 255, 255))

    if eye_box:
        parts = [float(x.strip()) for x in eye_box.split(",")]
        if len(parts) != 4:
            raise ValueError("--eye-box must be 'x,y,w,h' in source image pixels")
        ex, ey, ew, eh = parts
        target_eye_px = 35.0 if eye_lines == 2 else 50.0
        scale_h = target_eye_px / max(eh, 4.0)
        scale_w = 50.0 / max(ew, 6.0)
        scale = 0.55 * scale_h + 0.45 * scale_w

        nw = max(80, int(round(im.size[0] * scale)))
        nh = max(80, int(round(im.size[1] * scale)))
        scaled = im.resize((nw, nh), Image.Resampling.LANCZOS)

        pupil_split_src = (ey + eh * 0.54) * scale
        if target_eye_row >= 0:
            upper_row = target_eye_row
        else:
            ideal_r = int(round(pupil_split_src / LINE_HEIGHT)) - 1
            upper_row = max(3, min(ideal_r, int(rows * 0.40)))

        boundary_y_canvas = (upper_row + 1) * LINE_HEIGHT
        top_offset = int(round(pupil_split_src - boundary_y_canvas)) - int(dy)

        target_h = rows * LINE_HEIGHT
        framed = Image.new("RGBA", (nw, target_h), (255, 255, 255, 255))
        paste_y = -top_offset
        framed.paste(scaled, (0, paste_y))

        if crop_left or crop_right:
            framed = framed.crop((crop_left, 0, max(crop_left + 40, nw - crop_right), target_h))

        meta = {
            "mode": "eye-anchored",
            "scale": round(scale, 4),
            "upper_eye_row": upper_row,
            "lower_eye_row": upper_row + 1,
            "dy": dy,
            "cropped_bottom_px": max(0, (nh + paste_y) - target_h),
        }
        return framed, meta

    w0, h0 = im.size
    im = im.crop((crop_left, crop_top, max(crop_left + 10, w0 - crop_right), max(crop_top + 10, h0 - crop_bottom)))
    h = rows * LINE_HEIGHT
    w = int(round(im.size[0] * h / im.size[1]))
    resized = im.resize((w, h), Image.Resampling.LANCZOS)
    if dy != 0:
        shifted = Image.new("RGBA", (w, h), (255, 255, 255, 255))
        shifted.paste(resized, (0, int(dy)))
        resized = shifted
    meta = {"mode": "whole-crop", "aspect": round(w / max(h, 1), 3), "dy": dy}
    return resized, meta


def mask_tone_fills_for_contour_render(line: str) -> str:
    """
    Replaces interior dense tone fills (`:i:i:`, `. : . :`, `///`, `ﾆﾆﾆ`) with exact-width
    blank spaces when measuring pure contour continuity, so tone textures don't create false
    row-to-row sawtooth links while keeping every contour character at its exact X coordinate!
    """
    f_hk, _ = load_fonts()
    # Replace runs of >=3 shading chars with spaces of identical dot width (rendered per-token instead)
    return line


def render_contour_only_row(font: ImageFont.FreeTypeFont, line: str, width: int) -> Image.Image:
    """
    Renders a single AA line into a `width x 18` grayscale image, skipping interior tone-fill runs
    (`:i:i:`, `///`, `:::`, `. : .`) and column-0 phase-shift `.`, so pixel continuity measures
    ALL structural contour glyphs (`厂`, `√`, `込`, `八`, `′`, `‘i,`, `/`, `＼`, etc.) unbiasedly!
    """
    im = Image.new("L", (width + 40, LINE_HEIGHT), 255)
    dr = ImageDraw.Draw(im)
    n = len(line)
    i = 0
    cx = 0
    while i < n:
        ch = line[i]
        cw = str_width(font, ch)
        # Skip whitespace and col-0 phase dot
        if ch in (" ", "　") or (cx == 0 and ch == "."):
            cx += cw
            i += 1
            continue
        # Skip dense `:i:ｉ:` tone runs (>= 3 chars)
        if ch in "iｉ:" and i + 2 < n and line[i + 1] in "iｉ:" and line[i + 2] in "iｉ:":
            while i < n and line[i] in "iｉ:":
                cx += str_width(font, line[i])
                i += 1
            continue
        # Skip `///` shading runs (>= 3 slashes)
        if ch == "/" and i + 2 < n and line[i + 1] == "/" and line[i + 2] == "/":
            while i < n and line[i] == "/":
                cx += str_width(font, line[i])
                i += 1
            continue
        # Skip light hair tone dots `.` / `:` when surrounded by spaces/tones,
        # AND skip stroke-tucked `.` dot-adjusters (`prev_c in " 　"`) so contour continuity
        # measures actual line strokes rather than 3d spacing periods.
        if ch in ".:":
            prev_c = line[i - 1] if i > 0 else " "
            next_c = line[i + 1] if i + 1 < n else " "
            if (prev_c in " 　.:" and next_c in " 　.:") or (ch == "." and prev_c in " 　"):
                cx += cw
                i += 1
                continue
        dr.text((cx, 1), ch, fill=0, font=font)
        cx += cw
        i += 1
    return im.crop((0, 0, width, LINE_HEIGHT))


def extract_band_clusters(row_im: Image.Image, y0: int, y1: int, ink_thresh: int = 190, merge_gap: int = 2) -> list[float]:
    """Finds 1D X-centroids of black ink clusters in vertical band `[y0..y1]` of an 18px row bitmap."""
    W, _ = row_im.size
    px = row_im.load()
    active_x = []
    for x in range(W):
        for y in range(y0, y1 + 1):
            if px[x, y] < ink_thresh:
                active_x.append(x)
                break
    if not active_x:
        return []
    clusters = []
    cur = [active_x[0]]
    for x in active_x[1:]:
        if x - cur[-1] <= merge_gap:
            cur.append(x)
        else:
            clusters.append(sum(cur) / len(cur))
            cur = [x]
    clusters.append(sum(cur) / len(cur))
    return clusters


# Rows are 18px apart but a stroke's ink stops ~4px short of the row edge, so a straight diagonal must
# keep travelling through that blank strip. Joints are therefore judged against the *extrapolated* pen
# path, never against raw `entry_x == exit_x` (which only holds for verticals and bends diagonals into
# saw-teeth). Dotted idioms have no traceable pen path, so their straight-run step is taken from the
# median same-token step (px/row) measured in 3+ row runs of published line-art works.
IDIOM_ROW_STEP = {"‘i,": 8.0, "‘,": 6.0, "`､": 11.0, "､`": -11.0}


def find_idiom_spans(font: ImageFont.FreeTypeFont, line: str) -> list[tuple[int, int, float]]:
    """Returns `[(x0, x1, step_px_per_row), ...]` for every `IDIOM_ROW_STEP` token in `line`."""
    xs = [0]
    for ch in line:
        xs.append(xs[-1] + str_width(font, ch))
    out = []
    for tok, step in IDIOM_ROW_STEP.items():
        j = line.find(tok)
        while j >= 0:
            out.append((xs[j], xs[j + len(tok)], step))
            j = line.find(tok, j + 1)
    return out


def extract_band_strokes(
    row_im: Image.Image,
    y0: int,
    y1: int,
    from_bottom: bool,
    idiom_spans: list[tuple[int, int, float]] = (),
    ink_thresh: int = 190,
    merge_gap: int = 2,
) -> list[dict]:
    """
    Ink clusters of band `[y0..y1]` as `{"x", "y", "lo", "hi", "slope", "bar"}`:
      - `slope`: local pen direction (px of x per px of y), traced along the actual ink away from the
        band; `None` when the mark is too short to have one (ticks, dots).
      - `bar`: a flat horizontal run (`￣`, `＿`, `⌒`), which joins anywhere along `[lo..hi]`.
    """
    W, _ = row_im.size
    px = row_im.load()
    active = []
    for x in range(W):
        ys = [y for y in range(y0, y1 + 1) if px[x, y] < ink_thresh]
        if ys:
            active.append((x, sum(ys) / len(ys)))
    clusters = []
    for item in active:
        if clusters and item[0] - clusters[-1][-1][0] <= merge_gap:
            clusters[-1].append(item)
        else:
            clusters.append([item])

    strokes = []
    for cl in clusters:
        lo, hi = cl[0][0], cl[-1][0]
        cx = sum(a[0] for a in cl) / len(cl)
        cy = sum(a[1] for a in cl) / len(cl)
        slope = None
        for a, b, step in idiom_spans:
            if a - 1 <= cx <= b + 1:
                slope = step / LINE_HEIGHT
        if slope is None:
            pts = []
            last = None
            for y in (range(y1, -1, -1) if from_bottom else range(y0, LINE_HEIGHT)):
                xs = [x for x in range(max(0, lo - 9), min(W, hi + 10)) if px[x, y] < ink_thresh]
                if last is None:
                    xs = [x for x in xs if lo <= x <= hi]
                    if not xs:
                        continue
                else:
                    xs = [x for x in xs if abs(x - last) <= 2.5]
                if not xs or len(xs) > 6:
                    break
                last = sum(xs) / len(xs)
                pts.append((y, last))
                if len(pts) >= 8:
                    break
            if len(pts) >= 4:
                my = sum(p[0] for p in pts) / len(pts)
                mx = sum(p[1] for p in pts) / len(pts)
                slope = sum((p[0] - my) * (p[1] - mx) for p in pts) / sum((p[0] - my) ** 2 for p in pts)
        strokes.append({"x": cx, "y": cy, "lo": lo, "hi": hi, "slope": slope, "bar": slope is None and hi - lo >= 7})
    return strokes


def expected_join_dx(upper: dict, lower: dict) -> float:
    """X travel the pen should make across the blank strip between an exit and the next row's entry."""
    slopes = [k["slope"] for k in (upper, lower) if k["slope"] is not None]
    if not slopes:
        return 0.0
    return sum(slopes) / len(slopes) * (LINE_HEIGHT + lower["y"] - upper["y"])


def stroke_join_error(upper: dict, lower: dict) -> float:
    """Signed px gap between the extrapolated exit stroke and the actual entry stroke (0 = collinear)."""
    dx = expected_join_dx(upper, lower)
    ulo, uhi = (upper["lo"], upper["hi"]) if upper["bar"] else (upper["x"], upper["x"])
    llo, lhi = (lower["lo"], lower["hi"]) if lower["bar"] else (lower["x"], lower["x"])
    if llo > uhi + dx:
        return llo - (uhi + dx)
    if lhi < ulo + dx:
        return lhi - (ulo + dx)
    return 0.0


def analyze_bitmap_continuity(
    font: ImageFont.FreeTypeFont,
    lines: list[str],
    search_radius: float = 6.5,
    warn_threshold: float = 3.0,
):
    """
    Slope-aware pixel-bitmap continuity analyzer:
    Extrapolates every ink exit (`y=13..17`) of Row `r` along its own pen direction and measures how far
    the nearest ink entry (`y=0..4`) of Row `r+1` lies from that path. Works on rendered ink for every
    glyph; only the dotted idioms in `IDIOM_ROW_STEP` use a measured step instead of a traced one.
    """
    max_w = max((str_width(font, ln.rstrip(" 　")) for ln in lines), default=400) + 24
    row_ims = [render_contour_only_row(font, ln, max_w) for ln in lines]
    spans = [find_idiom_spans(font, ln) for ln in lines]
    bot_bands = [extract_band_strokes(im, 13, 17, True, sp) for im, sp in zip(row_ims, spans)]
    top_bands = [extract_band_strokes(im, 0, 4, False, sp) for im, sp in zip(row_ims, spans)]

    links = []
    warnings = []

    def char_at_x(ln: str, target_x: float) -> tuple[int, str]:
        cx = 0
        for ch in ln:
            cw = str_width(font, ch)
            if cx - 2 <= target_x <= cx + cw + 2 and ch not in (" ", "　", "."):
                return cx, ch
            cx += cw
        return int(round(target_x)), "?"

    for r in range(len(lines) - 1):
        entries = top_bands[r + 1]
        used_ent = set()
        for ex in bot_bands[r]:
            best = None
            for j, en in enumerate(entries):
                if j in used_ent:
                    continue
                err = stroke_join_error(ex, en)
                if abs(err) <= search_radius and (best is None or abs(err) < abs(best[2])):
                    best = (j, en, err)
            if best is not None:
                j, en, err = best
                used_ent.add(j)
                ux, utok = char_at_x(lines[r], ex["x"])
                lx, ltok = char_at_x(lines[r + 1], en["x"])
                rec = {
                    "r": r,
                    "u_tok": utok,
                    "l_tok": ltok,
                    "u_x": ux,
                    "l_x": lx,
                    "box_dx": lx - ux,
                    "u_bot": ex["x"],
                    "l_top": en["x"],
                    "err": err,
                    "abs_err": abs(err),
                }
                links.append(rec)
                if abs(err) >= warn_threshold:
                    warnings.append(rec)
    return links, warnings


def analyze_form_quality(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[str]:
    warnings = []
    non_empty = [ln for ln in lines if ln.strip(" 　.")]
    if not non_empty:
        return warnings

    widths = [str_width(font, ln.rstrip(" 　")) for ln in non_empty]
    max_w = max(widths)
    total_h = len(lines) * LINE_HEIGHT
    aspect = max_w / max(total_h, 1)

    if len(lines) >= 28 and aspect < 0.72:
        warnings.append(
            f"Canvas aspect W/H = {aspect:.2f} ({len(lines)}L x {max_w}d) is too narrow/squeezed! "
            f"Anchor scale to the eyes first (`--eye-box`) and crop at waist (~520-590d wide)."
        )

    for idx, ln in enumerate(lines):
        if ln.endswith(" ") or ln.endswith("　"):
            warnings.append(f"R{idx:02d}: Trailing right-end whitespace detected (strip trailing spaces)")
            break

    for idx, ln in enumerate(lines):
        plain = SPARSE_TONE.sub(lambda t: ":" * len(t.group()), ln)
        for pat, desc in FORM_TRAP_PATTERNS:
            if re.search(pat, plain):
                warnings.append(f"R{idx:02d}: {desc}")

    # Detect stacked identical parenthesis curl loops on consecutive rows
    curl_rows = [idx for idx, ln in enumerate(lines) if "(⌒" in ln or "⌒)" in ln or "f⌒" in ln]
    if len(curl_rows) >= 4:
        streak = 1
        for k in range(1, len(curl_rows)):
            if curl_rows[k] == curl_rows[k - 1] + 1:
                streak += 1
                if streak >= 4:
                    warnings.append(
                        f"R{curl_rows[k]-3:02d}..R{curl_rows[k]:02d}: 4+ consecutive '(⌒' / 'f⌒)' loops stacked "
                        f"(vary ruffle silhouette with 厂/┐/┘/く/＞/ノ/乂 instead of repeating identical parentheses)"
                    )
                    break
            else:
                streak = 1
    return warnings


def open_right_edges(font: ImageFont.FreeTypeFont, lines: list[str], need: int = 45, reach: int = 3) -> list[tuple[int, int, int]]:
    """`(row, end_x, gap)` where a row stops `need`+ dots short of rows both above and below: the outline may be open there."""
    ends = [str_width(font, ln.rstrip(" 　.")) for ln in lines]
    out = []
    for r in range(1, len(ends) - 1):
        gap = min(max(ends[max(0, r - reach):r]), max(ends[r + 1:r + 1 + reach])) - ends[r]
        if ends[r] and gap >= need:
            out.append((r, ends[r], gap))
    return out


STEADY_STROKES = {"|": ("|lｉ", -3, 3), "/": ("/", -12, -4), "／": ("／", -22, -13), "＼": ("＼", 12, 22), "√": ("√", -8, 0)}


def stroke_runs(font: ImageFont.FreeTypeFont, lines: list[str], need: int = 4) -> list[tuple[int, list[int]]]:
    """Runs of one repeated stroke over `need`+ rows: (first row, X in every row)."""
    cols, runs = [], []
    for ln in lines:
        x, row = 0, []
        for ch in ln:
            row.append((ch, x))
            x += str_width(font, ch)
        cols.append(row)
    for glyphs, lo, hi in STEADY_STROKES.values():
        xs, used = [[x for ch, x in row if ch in glyphs] for row in cols], set()
        for r in range(len(xs)):
            for x in xs[r]:
                if (r, x) in used:
                    continue
                run, q = [x], r + 1
                while q < len(xs):
                    near = [z for z in xs[q] if lo <= z - run[-1] <= hi and (q, z) not in used]
                    if not near:
                        break
                    step = run[-1] - run[-2] if len(run) > 1 else (lo + hi) / 2
                    z = min(near, key=lambda v: abs(v - run[-1] - step))
                    used.add((q, z))
                    run.append(z)
                    q += 1
                if len(run) >= need:
                    runs.append((r, run))
    return runs


def one_dot_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> dict:
    """
    How evenly repeated strokes step from row to row. `within1` = share of neighbouring steps that differ by
    0-1 dot (the artist's diary: 87%). `wobbles` = (row, x, better x): one row more than 1 dot off the line
    through its neighbours that comes back afterwards. A line that keeps bending one way is not a wobble.
    """
    pairs = even = 0
    wobbles = []
    for r, run in stroke_runs(font, lines):
        bend = [run[i + 1] - 2 * run[i] + run[i - 1] for i in range(1, len(run) - 1)]
        pairs += len(bend)
        even += sum(abs(b) <= 1 for b in bend)
        for i, b in enumerate(bend):
            near = [bend[j] for j in (i - 1, i + 1) if 0 <= j < len(bend)]
            if abs(b) >= 3 and any(n * b < 0 for n in near) and abs(b) >= max(abs(n) for n in near):
                wobbles.append((r + i + 1, run[i + 1], round((run[i] + run[i + 2]) / 2)))
    return {"pairs": pairs, "within1": 100.0 * even / pairs if pairs else 100.0, "wobbles": sorted(wobbles)}


# Where the artist's diary puts the next stroke: (upper, lower) -> (X offset of the lower glyph, share of the upper glyph
# followed that way beyond chance). 268 works; both halves of the diary agree within 1 dot on every pair listed.
STROKE_NEXT = {
    ("|", "|"): (0, .46), ("/", "/"): (-8, .38), ("／", "／"): (-18, .26), ("＼", "＼"): (17, .30),
    ("‘,", "‘,"): (6, .38), ("‘i,", "‘i,"): (8, .54), ("`､", "`､"): (11, .27),
    ("|", "/"): (-7, .017), ("/", "|"): (-1, .031), ("/", "／"): (-17, .017), ("／", "/"): (-9, .044),
    ("／", "|"): (-3, .017), ("＼", "|"): (15, .027), ("‘,", "|"): (8, .081), ("`､", "＼"): (13, .056),
    ("|", "八"): (-8, .037), ("八", "＼"): (17, .255), ("八", "/"): (-9, .127), ("八", "／"): (-17, .033),
    ("人", "＼"): (17, .236), ("|", "乂"): (-1, .010),
}
STROKE_TOKEN = re.compile(r"‘i,|‘,|`､|.")
LIGHT_STROKES = ("‘,", "‘i,", "`､")


def stroke_tokens(font: ImageFont.FreeTypeFont, line: str) -> list[tuple[int, str]]:
    out, x = [], 0
    for tok in STROKE_TOKEN.findall(line):
        out.append((x, tok))
        x += str_width(font, tok)
    return out


def joint_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> dict:
    """
    Joints where a line changes glyph (or repeats a light stroke), against the artist's usual place for that pair.
    `joints` = all found within 5 dots of it, `within1` = share at 0-1 dot (the artist's diary: 61%),
    `off` = (row, x, upper, lower, better x) for those 2-4 dots away. A hint only: two unrelated strokes can look like a joint.
    """
    rows = [stroke_tokens(font, ln) for ln in lines]
    first = {a for a, _ in STROKE_NEXT}
    gaps, off = [], []
    for r, (upper, lower) in enumerate(zip(rows, rows[1:]), 1):
        for x, a in upper:
            if a not in first:
                continue
            same = [abs(z - x - STROKE_NEXT[a, a][0]) for z, b in lower if b == a and (a, a) in STROKE_NEXT]
            if same and min(same) <= (1 if a in LIGHT_STROKES else 4):
                continue
            near = [(abs(z - x - STROKE_NEXT[a, b][0]), z, b) for z, b in lower if (a, b) in STROKE_NEXT]
            if near and min(near)[0] <= 5:
                d, z, b = min(near)
                gaps.append(d)
                if 2 <= d <= 4:
                    off.append((r, z, a, b, x + STROKE_NEXT[a, b][0]))
    return {"joints": len(gaps), "within1": 100.0 * sum(d <= 1 for d in gaps) / len(gaps) if gaps else 100.0, "off": off}


def plan_strand(font: ImageFont.FreeTypeFont, points: list[tuple[float, float]], strokes=("|", "/", "／", "＼", "‘,", "‘i,", "`､", "八")):
    """
    Strokes for one hair strand through a few bend points (x in dots, y in rows): straight between the points, each row
    placed where the artist's diary continues the stroke above. Returns [(row, x, token)].
    """
    def center(tok):
        im = Image.new("L", (40, LINE_HEIGHT), 255)
        ImageDraw.Draw(im).text((4, 1), tok, fill=0, font=font)
        px = im.load()
        xs = [x - 4 for y in range(LINE_HEIGHT) for x in range(40) if px[x, y] < 150]
        return sum(xs) / len(xs)

    def at(y):
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            if y <= yb:
                break
        return xa + (xb - xa) * (y - ya) / max(yb - ya, 1e-6)

    if len(points) < 2 or any(b[1] <= a[1] for a, b in zip(points, points[1:])):
        raise ValueError("A strand needs two or more points, each lower than the one before")
    top, end = points[0][1], points[-1][1]
    rows = [r for r in range(math.floor(top), math.ceil(end)) if min(end, r + 1) - max(top, r) >= 0.5]
    mid = {t: center(t) for t in strokes}
    faint = {"‘,": 1.2, "‘i,": 0.6}  # light strokes fade in a long line (lecture 2-37)
    best = {}
    for i, r in enumerate(rows):
        now = {}
        for t in strokes:
            want, slope = at(r + 0.5) - mid[t], at(r + 1) - at(r)
            lean = STROKE_NEXT[t, t][0] if (t, t) in STROKE_NEXT else slope  # 八 turns either way
            for x in range(round(want) - 4, round(want) + 5):
                cost = 0.6 * abs(x - want) ** 1.3 + 0.06 * abs(slope - lean) + faint.get(t, 0)
                if i == 0:
                    if t != "八":
                        now[t, x] = (cost, [(r, x, t)])
                    continue
                prev = []
                for (a, z), (c, path) in best.items():
                    if (a, t) not in STROKE_NEXT:
                        continue
                    dx, share = STROKE_NEXT[a, t]
                    miss = abs(x - z - dx)
                    if miss <= 1:
                        prev.append((c + 1.6 * miss + (0 if a == t else 1.0 - 0.35 * math.log(share)), path))
                if prev:
                    c, path = min(prev, key=lambda q: q[0])
                    now[t, x] = (c + cost, path + [(r, x, t)])
        if not now:
            raise ValueError(f"No stroke joins at row {r}: end this strand above it and restart beside it")
        best = now
    return min(best.values(), key=lambda q: q[0])[1] if best else []


def faint_share(lines: list[str]) -> float:
    """Share of the thin `‘,` `‘i,` `` `､ `` among all upright and slanted strokes."""
    text = "\n".join(lines)
    faint = len(re.findall("‘i?,|`､", text))
    strong = sum(text.count(c) for c in "|/／＼√V")
    return faint / (faint + strong) if faint + strong else 0.0


def print_one_dot(font: ImageFont.FreeTypeFont, lines: list[str], rows=None):
    rep = one_dot_report(font, lines)
    hits = [w for w in rep["wobbles"] if rows is None or any(abs(w[0] - r) <= 1 for r in rows)]
    joints = joint_report(font, lines)
    if rows is None:
        even = f"{rep['within1']:.0f}% of {rep['pairs']} steps even within 1 dot (artist 87%)" if rep["pairs"] else "no stroke repeats over 4+ rows, nothing to judge"
        print(f"1-dot line: {even} | wobbles: {len(hits)}")
        runs = [len(xs) for _, xs in stroke_runs(font, lines)]
        print(f"Long strokes (4+ rows): {len(runs)}, longest {max(runs, default=0)} rows (artist's diary: usually 9-16, longest 6-10)")
        print(f"Faint strokes: {faint_share(lines):.0%} of slanted and upright strokes (artist's diary: usually 1-5%)")
        print(f"Joints between strokes: {joints['within1']:.0f}% of {joints['joints']} within 1 dot of the diary's place (artist 61%)")
    for r, x, better in hits:
        ch = next(c for c, cx in zip(lines[r], glyph_starts(font, lines[r])) if cx == x)
        print(f"  [1DOT] R{r:02d} {ch!r} x={x} jumps out of its line: move to x={better} ({better - x:+d}d)")
    for r, x, a, b, better in joints["off"]:
        if rows is None or r in rows or r - 1 in rows:
            print(f"  [JOIN] R{r:02d} {b!r} x={x} under {a!r}: the diary puts it at x={better} ({better - x:+d}d). Hint: skip if they are not one line")


def glyph_starts(font: ImageFont.FreeTypeFont, line: str) -> list[int]:
    out, x = [], 0
    for ch in line:
        out.append(x)
        x += str_width(font, ch)
    return out


def build_2d_distance_map(gray_im: Image.Image, ink_thresh: int = 195):
    W, H = gray_im.size
    px = gray_im.load()
    INF = 9999.0
    dist = [[INF] * W for _ in range(H)]
    q = deque()
    ink_count = 0
    for y in range(H):
        row_d = dist[y]
        for x in range(W):
            if px[x, y] < ink_thresh:
                row_d[x] = 0.0
                q.append((y, x))
                ink_count += 1
    if ink_count == 0:
        return None
    dirs = (
        (-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
        (-1, -1, 1.414), (-1, 1, 1.414), (1, -1, 1.414), (1, 1, 1.414),
    )
    while q:
        cy, cx = q.popleft()
        cd = dist[cy][cx]
        for dy, dx, step in dirs:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < H and 0 <= nx < W:
                nd = cd + step
                if nd < dist[ny][nx]:
                    dist[ny][nx] = nd
                    q.append((ny, nx))
    return dist


def zone_fit(font: ImageFont.FreeTypeFont, lines: list[str], framed_nb: Image.Image, zone: str):
    """(median distance, share within 3 dots, share beyond 8 dots) of the ink inside 'r0..r1:x0..x1' from the line-art."""
    m = re.fullmatch(r"(\d+)\.\.(\d+):(\d+)\.\.(\d+)", zone.strip())
    if not m:
        raise SystemExit("--zone must look like 'r0..r1:x0..x1', for example '16..26:90..220'")
    r0, r1, x0, x1 = map(int, m.groups())
    W, H = framed_nb.size
    pad = 40
    cx0, cy0 = max(0, x0 - pad), max(0, r0 * LINE_HEIGHT - pad)
    dist = build_2d_distance_map(framed_nb.convert("L").crop((cx0, cy0, min(W, x1 + pad), min(H, (r1 + 1) * LINE_HEIGHT + pad))))
    if dist is None:
        return None
    im = Image.new("L", (max(W, x1) + 40, max(H, (r1 + 1) * LINE_HEIGHT)), 255)
    draw = ImageDraw.Draw(im)
    for r in range(r0, min(r1 + 1, len(lines))):
        draw.text((0, r * LINE_HEIGHT + 1), lines[r], fill=0, font=font)
    px = im.load()
    ds = sorted(dist[y - cy0][x - cx0] for y in range(r0 * LINE_HEIGHT, min(H, (r1 + 1) * LINE_HEIGHT))
                for x in range(x0, min(W, x1)) if px[x, y] < 180)
    if not ds:
        return None
    return ds[len(ds) // 2], sum(d <= 3 for d in ds) / len(ds), sum(d > 8 for d in ds) / len(ds)


# Dots each stroke moves sideways over one row, for comparing its angle with the line-art under it.
STROKE_LEAN = {"|": 0.0, "l": 0.0, "/": -8.0, "／": -18.0, "＼": 17.0, "‘,": 6.0, "‘i,": 8.0}


def zone_angles(font: ImageFont.FreeTypeFont, lines: list[str], framed_nb: Image.Image, zone: str, reach: int = 14):
    """
    (strokes judged, median angle error, share more than 12 degrees off) for strokes inside 'r0..r1:x0..x1'.
    A stroke can sit within 3 dots of the source line and still cross it: distance does not show that, angle does.
    """
    r0, r1, x0, x1 = map(int, re.fullmatch(r"(\d+)\.\.(\d+):(\d+)\.\.(\d+)", zone.strip()).groups())
    px, (W, H) = framed_nb.convert("L").load(), framed_nb.size
    errs = []
    for r in range(r0, min(r1 + 1, len(lines), H // LINE_HEIGHT)):
        i = x = 0
        while i < len(lines[r]):
            tok = next((t for t in ("‘i,", "‘,") if lines[r].startswith(t, i)), lines[r][i])
            if tok in STROKE_LEAN and x0 <= x < x1:
                box = font.getmask(tok, mode="1").getbbox()
                mid, lean, near = x + (box[0] + box[2] - 1) / 2, STROKE_LEAN[tok] / LINE_HEIGHT, []
                for v in range(2, LINE_HEIGHT - 1, 2):
                    y, at = r * LINE_HEIGHT + v, mid + lean * (v - 8.5)
                    dark = [u for u in range(max(0, round(at) - reach), min(W, round(at) + reach + 1)) if px[u, y] < 150]
                    if dark:
                        c = min(dark, key=lambda u: abs(u - at))
                        a = b = c
                        while a - 1 in dark:
                            a -= 1
                        while b + 1 in dark:
                            b += 1
                        near.append((v, ((a + b) / 2 if b - a < 6 else c) - at))
                if len(near) >= 4:
                    mv, mo = sum(v for v, _ in near) / len(near), sum(o for _, o in near) / len(near)
                    extra = sum((v - mv) * (o - mo) for v, o in near) / sum((v - mv) ** 2 for v, _ in near)
                    errs.append(abs(math.degrees(math.atan(lean + extra) - math.atan(lean))))
            x += str_width(font, tok)
            i += len(tok)
    if not errs:
        return None
    errs.sort()
    return len(errs), errs[len(errs) // 2], sum(e > 12 for e in errs) / len(errs)


def score_against_lineart(font: ImageFont.FreeTypeFont, lines: list[str], framed_nb: Image.Image):
    gray_nb = framed_nb.convert("L")
    W, H = gray_nb.size
    dist = build_2d_distance_map(gray_nb, ink_thresh=195)
    if dist is None:
        return None

    aa_im = Image.new("L", (W + 40, H), 255)
    dr_aa = ImageDraw.Draw(aa_im)
    for idx, ln in enumerate(lines):
        dr_aa.text((0, idx * LINE_HEIGHT + 1), ln, fill=0, font=font)
    aa_px = aa_im.load()

    total_ink = 0
    sum_d = 0.0
    cnt_25 = 0
    cnt_40 = 0
    for y in range(H):
        row_d = dist[y]
        for x in range(4, W):
            if aa_px[x, y] < 180:
                d = row_d[x]
                total_ink += 1
                sum_d += d
                if d <= 2.5:
                    cnt_25 += 1
                if d <= 4.0:
                    cnt_40 += 1

    drift_tokens = []
    for r, ln in enumerate(lines):
        cx = 0
        i = 0
        while i < len(ln):
            if ln[i] in (" ", "　"):
                cx += str_width(font, ln[i])
                i += 1
                continue
            j = i
            while j < len(ln) and ln[j] not in (" ", "　"):
                j += 1
            tok = ln[i:j]
            tw = str_width(font, tok)
            if not (cx == 0 and tok == "."):
                x0, x1 = max(0, cx), min(W, cx + tw)
                y0, y1 = r * LINE_HEIGHT, min(H, (r + 1) * LINE_HEIGHT)
                tdists = [dist[yy][xx] for yy in range(y0, y1) for xx in range(x0, x1) if aa_px[xx, yy] < 180]
                if tdists:
                    tdists.sort()
                    med = tdists[len(tdists) // 2]
                    if med > 4.0:
                        drift_tokens.append((med, r, cx, tok))
            cx += tw
            i = j

    drift_tokens.sort(reverse=True)
    return {
        "total_ink": total_ink,
        "mean_dist": (sum_d / total_ink) if total_ink else 0.0,
        "pct_25": (cnt_25 / total_ink * 100.0) if total_ink else 0.0,
        "pct_40": (cnt_40 / total_ink * 100.0) if total_ink else 0.0,
        "drift_tokens": drift_tokens,
    }


def extract_lineart_vectors(framed: Image.Image, ink_threshold: int = 185) -> list[str]:
    gray_im = framed.convert("L")
    W, H = gray_im.size
    px = gray_im.load()
    rows = H // LINE_HEIGHT
    report = []

    for r in range(rows):
        y_base = r * LINE_HEIGHT
        vis = [[False] * W for _ in range(LINE_HEIGHT)]
        segs = []
        for y0 in range(LINE_HEIGHT):
            for x0 in range(W):
                if vis[y0][x0] or px[x0, y_base + y0] >= ink_threshold:
                    continue
                q = deque([(y0, x0)])
                vis[y0][x0] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy_s in (-1, 0, 1):
                        ny = cy + dy_s
                        if ny < 0 or ny >= LINE_HEIGHT:
                            continue
                        for dx_s in (-1, 0, 1):
                            nx = cx + dx_s
                            if 0 <= nx < W and not vis[ny][nx] and px[nx, y_base + ny] < ink_threshold:
                                vis[ny][nx] = True
                                q.append((ny, nx))
                if len(pts) < 5:
                    continue
                ymin = min(p[0] for p in pts)
                ymax = max(p[0] for p in pts)
                xmin = min(p[1] for p in pts)
                xmax = max(p[1] for p in pts)
                yspan = ymax - ymin + 1
                xspan = xmax - xmin + 1
                top_xs = sorted(p[1] for p in pts if p[0] <= ymin + 2)
                bot_xs = sorted(p[1] for p in pts if p[0] >= ymax - 2)
                xt = float(top_xs[len(top_xs) // 2]) if top_xs else float(xmin)
                xb = float(bot_xs[len(bot_xs) // 2]) if bot_xs else float(xmax)
                if yspan >= 10 and ymax > ymin:
                    slope_18 = (xb - xt) * (17.0 / max(1.0, float(ymax - ymin)))
                    kind = f"V({xt:.0f}->{xb:.0f}, dx={slope_18:+.0f})"
                elif xspan >= 10 and yspan <= 9:
                    ymid = 0.5 * (ymin + ymax)
                    ybar = "TOP" if ymid < 6 else ("BOT" if ymid > 11 else "MID")
                    kind = f"H-{ybar}[{xmin}..{xmax}]"
                else:
                    kind = f"B[{xmin}..{xmax}, y={ymin}..{ymax}]"
                segs.append((xmin, kind))
        segs.sort(key=lambda t: t[0])
        report.append(f"R{r:02d}: " + " | ".join(s[1] for s in segs))
    return report


# ==============================================================================
# CLI SUBCOMMANDS
# ==============================================================================

def cmd_phase(args):
    """
    Sweeps vertical phase offsets `dy` (e.g. -12..+12 in steps of 3px) and renders a 2x zoomed
    comparison strip across the face/eye rows so you pick the exact `dy` where BOTH eyes, mouth,
    and chin sit naturally inside 18px row boundaries!
    """
    dys = [int(x.strip()) for x in args.dys.split(",")]
    r0, r1 = [int(x.strip()) for x in args.view_rows.split(",")]
    x0, x1 = [int(x.strip()) for x in args.view_x.split(",")]
    scale = 2

    cards = []
    for dy in dys:
        framed, meta = prepare_reference_image(
            args.lineart,
            rows=args.rows,
            crop_top=args.crop_top,
            crop_bottom=args.crop_bottom,
            crop_left=args.crop_left,
            crop_right=args.crop_right,
            rotate=args.rotate,
            eye_box=args.eye_box,
            eye_lines=args.eye_lines,
            target_eye_row=args.eye_row,
            dy=dy,
        )
        W, H = framed.size
        cx0, cx1 = max(0, x0), min(W, x1)
        cy0, cy1 = max(0, r0 * LINE_HEIGHT), min(H, (r1 + 1) * LINE_HEIGHT)
        sub = framed.crop((cx0, cy0, cx1, cy1)).convert("RGB")
        zw, zh = sub.width * scale, sub.height * scale
        big = sub.resize((zw, zh), Image.Resampling.NEAREST)
        card = Image.new("RGB", (zw + 44, zh + 30), (255, 255, 255))
        card.paste(big, (38, 24))
        dr = ImageDraw.Draw(card)
        dr.text((6, 4), f"dy={dy:+d}px (eye_row={meta.get('upper_eye_row')})", fill=(180, 0, 40))
        for r in range(r0, r1 + 2):
            py = 24 + (r - r0) * LINE_HEIGHT * scale
            dr.line([(38, py), (38 + zw, py)], fill=(40, 120, 230), width=2 if r == meta.get("upper_eye_row", -9) + 1 else 1)
            if r <= r1:
                dr.text((4, py + 8), f"R{r:02d}", fill=(30, 80, 170))
        cards.append(card)
        print(f"Candidate dy={dy:+3d}px -> upper_eye_row=R{meta.get('upper_eye_row'):02d}/R{meta.get('lower_eye_row'):02d}")

    cols = min(3, len(cards))
    rows_g = (len(cards) + cols - 1) // cols
    cw, ch = cards[0].size
    sheet = Image.new("RGB", (cw * cols + 12 * (cols + 1), ch * rows_g + 12 * (rows_g + 1)), (236, 238, 244))
    for i, c in enumerate(cards):
        gx = 12 + (i % cols) * (cw + 12)
        gy = 12 + (i // cols) * (ch + 12)
        sheet.paste(c, (gx, gy))
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(out_p))
    print(f"Saved {len(cards)}-candidate vertical phase comparison sheet -> {out_p}")


def cmd_ink_box(args):
    """
    Prints advance width AND exact black-ink pixel bounds `ink_x=[x0..x1], ink_y=[y0..y1]`
    inside the 18px cell (plus an optional ASCII micro-preview) so eye kanji, brows, and curves
    are aligned by actual rendered ink rather than blind advance-width boxes!
    """
    f_hk, f_msp = load_fonts()
    for tok in args.tokens:
        safe = is_cp932_and_crossfont_safe(f_hk, f_msp, tok)
        info = render_token_bitmap(f_hk, tok)
        ix0, iy0, ix1, iy1 = info["bbox"]
        w_msp = str_width(f_msp, tok) if f_msp else info["adv_w"]
        print(
            f"Token {tok!r:14s} | safe={str(safe):5s} | adv_w={info['adv_w']:2d}d (msp={w_msp:2d}d) | "
            f"ink_x=[{ix0:+2d}..{ix1:2d}] (span={ix1-ix0+1:2d}px) | ink_y=[{iy0:2d}..{iy1:2d}] (of 0..17)"
        )
        if args.ascii:
            px = info["im"].load()
            px0 = max(0, info["pad_x"] + ix0 - 1)
            px1 = min(info["im"].width, info["pad_x"] + ix1 + 2)
            for y in range(LINE_HEIGHT):
                row_s = "".join("#" if px[x, y] < 185 else "." for x in range(px0, px1))
                print(f"  y={y:02d}: {row_s}")


def lid_bar(font, ch: str):
    """(x, y) where the lowest long horizontal stroke of a glyph starts: the eyelid. Above it is lash, below it iris."""
    w = str_width(font, ch)
    im = Image.new("L", (w, LINE_HEIGHT), 255)
    ImageDraw.Draw(im).text((0, 1), ch, fill=0, font=font)
    px = im.load()
    for y in range(LINE_HEIGHT - 1, -1, -1):
        run = 0
        for x in range(w):
            run = run + 1 if px[x, y] < 128 else 0
            if run >= 7:
                return x - 6, y
    return None


def lash_line(font, text: str) -> list[tuple[int, int]]:
    """
    The line a lash string draws, as (x, y) pixels: from the lowest ink at the left end to the right end,
    travelling along strokes that touch. Horizontal strokes are cheap, blank pixels are dear, so the line
    does not hop onto a stroke that is not joined to it.
    """
    w, h = str_width(font, text), LINE_HEIGHT
    im = Image.new("L", (w, h), 255)
    ImageDraw.Draw(im).text((0, 1), text, fill=0, font=font)
    px = im.load()
    cost = {}
    for y in range(h):
        x = 0
        while x < w:
            e = x
            while e < w and px[e, y] < 128:
                e += 1
            for k in range(x, e):
                cost[k, y] = 0.55 if e - x >= 5 else 0.7 if e - x >= 3 else 0.85 if e - x == 2 else 1.25
            x = e + 1
    if not cost:
        return []
    a, b = min(x for x, _ in cost), max(x for x, _ in cost)
    start = (a, max(y for x, y in cost if x == a))
    bar = lid_bar(font, text[0])
    if bar and bar[0] <= a + 4:  # `芯` `芥` `笊`: start on the eyelid stroke, not on a leg below it
        start = bar
    low = max(y for x, y in cost if x >= b - 2)  # `ミ` and `ｋ` close the eye with their lowest stroke
    dist, prev, heap, best = {start: 0.0}, {}, [(0.0, start)], None
    while heap:
        d, (x, y) = heapq.heappop(heap)
        if d > dist[x, y]:
            continue
        if best and d >= best[0]:
            break
        if x >= b - 2 and (x, y) in cost:
            end = d + (b - x) * 1.5 + (low - y if text[-1] in "kｋ" else 0.5 * (low - y) if text[-1] in "ミﾐ" else 0)
            if best is None or end < best[0]:
                best = (end, (x, y))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                n = (x + dx, y + dy)
                if (dx or dy) and a <= n[0] <= b and 0 <= n[1] < h:
                    c = d + (1.0 if dy == 0 else 1.1) * cost.get(n, 2.4) + (0.6 if dx < 0 else 0)
                    if c < dist.get(n, 1e9):
                        dist[n], prev[n] = c, (x, y)
                        heapq.heappush(heap, (c, n))
    path = [best[1]]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    return path[::-1]


def lash_heights(path) -> dict[int, float]:
    cols = {}
    for x, y in path:
        cols.setdefault(x, []).append(y)
    return {x: sum(v) / len(v) for x, v in sorted(cols.items())}


def lash_pieces(font, text: str) -> list[dict]:
    """Per glyph: angle in degrees (+ = rises to the right) and the height (0 top .. 17 bottom) it enters and leaves at."""
    hs, out, x = lash_heights(lash_line(font, text)), [], 0
    for ch in text:
        w = str_width(font, ch)
        pts = [(k, v) for k, v in hs.items() if x <= k < x + w]
        x += w
        if len(pts) < 2:
            continue
        mx, my = sum(k for k, _ in pts) / len(pts), sum(v for _, v in pts) / len(pts)
        slope = sum((k - mx) * (v - my) for k, v in pts) / sum((k - mx) ** 2 for k, _ in pts)
        out.append({"ch": ch, "angle": -math.degrees(math.atan(slope)), "in": pts[0][1], "out": pts[-1][1]})
    return out


def fit_lash(font, text: str, line: list[tuple[float, float]], row: int):
    """(mean distance in dots from the eyelid line, x of the string) at the best horizontal place in `row`."""
    hs, line = lash_heights(lash_line(font, text)), sorted(line)
    x0, x1, best = line[0][0], line[-1][0], None

    def eyelid(x):
        for (xa, ya), (xb, yb) in zip(line, line[1:]):
            if x <= xb:
                return ya + (yb - ya) * (x - xa) / max(xb - xa, 1e-6)
        return line[-1][1]

    first, last = min(hs), max(hs)
    for x in range(int(x0) - first - 10, int(x1) - last + 11):
        d = [abs(y + row * LINE_HEIGHT - eyelid(x + k)) for k, y in hs.items() if x0 <= x + k <= x1]
        if not d:
            continue
        over = len(hs) - len(d)
        miss = max(0, x1 - x0 + 1 - len(d))
        score = sum(d) / len(d) + 0.07 * miss + 0.04 * over
        if best is None or score < best[0]:
            best = (score, sum(d) / len(d), x)
    return best[1:] if best else (float("inf"), 0)


def cmd_lash(args):
    """Prints the angle of every piece of a lash string, and how closely it follows `--line`."""
    f_hk, f_msp = load_fonts()
    line = [tuple(float(v) for v in p.split(":")) for p in args.line.split(",")] if args.line else []
    if line:
        seg = [f"{-math.degrees(math.atan2(yb - ya, xb - xa)):+.0f}°" for (xa, ya), (xb, yb) in zip(line, line[1:])]
        print("eyelid line, left to right:", " ".join(seg))
    strips = []
    for tok in args.tokens:
        note = "" if is_cp932_and_crossfont_safe(f_hk, f_msp, tok) else "  !! not CP932/cross-font safe"
        if line and args.row >= 0:
            off, x = fit_lash(f_hk, tok, line, args.row)
            note += f"  | off the line by {off:.1f}d at x={x}"
        print(f"{tok}  ({str_width(f_hk, tok)}d){note}")
        print("   " + "  ".join(f"{p['ch']} {p['angle']:+.0f}° {p['in']:.0f}>{p['out']:.0f}" for p in lash_pieces(f_hk, tok)))
        z, im = 6, Image.new("RGB", (str_width(f_hk, tok), LINE_HEIGHT), "white")
        ImageDraw.Draw(im).text((0, 1), tok, fill=(150, 150, 150), font=f_hk)
        for x, y in lash_line(f_hk, tok):
            im.putpixel((x, y), (225, 0, 0))
        strips.append(im.resize((im.width * z, im.height * z), Image.NEAREST))
    if args.out:
        sheet = Image.new("RGB", (max(s.width for s in strips), sum(s.height + 8 for s in strips)), (205, 205, 205))
        y = 0
        for s in strips:
            sheet.paste(s, (0, y))
            y += s.height + 8
        sheet.save(args.out)
        print("Saved", args.out)


# Degrees from vertical, + = falls to the right. Falling right steeply has no strong stroke, because a backslash is not usable.
STRONG_ANGLES = {"|": 0, "√": -12.5, "/": -24, "／": -45, "＼": 43.4, "￣": 90}
FAINT_ANGLES = {"‘,": 18.4, "‘i,": 24, "`､": 31.4}


def line_angles(im: Image.Image, width: int = 360, cell: int = 5) -> list[float]:
    """Share of line-art per direction, 180 bins; bin = degrees from vertical (+ falls right) modulo 180."""
    im = im.convert("L")
    im = im.resize((width, max(3, round(im.height * width / im.width))), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.6))
    w, h = im.size
    p = im.tobytes()
    bins = [0.0] * 180
    for y0 in range(1, h - cell, cell):
        for x0 in range(1, w - cell, cell):
            xx = yy = xy = 0
            for y in range(y0, y0 + cell):
                for i in range(y * w + x0, y * w + x0 + cell):
                    gx, gy = p[i + 1] - p[i - 1], p[i + w] - p[i - w]
                    xx, yy, xy = xx + gx * gx, yy + gy * gy, xy + gx * gy
            e = xx + yy
            if e >= 60 * cell * cell and math.hypot(xx - yy, 2 * xy) >= 0.6 * e:
                bins[round(-math.degrees(0.5 * math.atan2(2 * xy, xx - yy))) % 180] += 1
    total = sum(bins) or 1
    return [b / total for b in bins]


def tilt_shares(bins: list[float], turn: float, tol: float = 6) -> tuple[float, float, float]:
    """(strong stroke, faint stroke only, curve pieces) shares after turning the picture `turn` degrees clockwise."""
    out = [0.0, 0.0, 0.0]
    for b, share in enumerate(bins):
        t = (b - turn + 90) % 180 - 90
        strong = min(min(abs(t - a), 180 - abs(t - a)) for a in STRONG_ANGLES.values())
        faint = min(abs(t - a) for a in FAINT_ANGLES.values())
        out[0 if strong <= tol else 1 if faint <= tol else 2] += share
    return tuple(out)


def cmd_tilt(args):
    """For each turn of the picture, how much of the line-art falls on strong strokes, per part."""
    im = Image.open(args.lineart)
    parts = {"whole": (0, 0, *im.size)}
    for spec in args.box:
        name, _, box = spec.partition(":")
        parts[name] = tuple(int(v) for v in box.split(","))
    turns = [int(v) for v in args.turns.split(",")]
    print("strong / faint / curve pieces, turn in degrees (+ clockwise)")
    for name, box in parts.items():
        bins = line_angles(im.crop(box))
        print(f"{name}: " + "  ".join("{:+d}: {:.0%}/{:.0%}/{:.0%}".format(t, *tilt_shares(bins, t)) for t in turns))
    print("An outline falling steeply to the right can still be strong: V/ (+6 to +7 dots a row) or /, (+5).")


def cmd_strand(args):
    """Plans one or more strands through bend points and writes them as a patch; with a canvas, warns where they touch other ink."""
    f_hk, _ = load_fonts()
    old = json.loads(Path(args.file).read_text(encoding="utf-8"))["row_items"] if args.file else {}
    rows = {}
    for spec in args.points:
        pts = [tuple(float(v) for v in p.split(",")) for p in spec.split()]
        plan = plan_strand(f_hk, pts)
        print(spec, "->", "  ".join(f"R{r:02d} {t}@{x}" for r, x, t in plan))
        for r, x, t in plan:
            rows.setdefault(str(r), []).append([x, t])
    for r, new_items in rows.items():
        new_items.sort(key=lambda p: p[0])
        items = sorted(new_items + [list(p) for p in old.get(r, [])], key=lambda p: p[0])
        for (xa, ta), (xb, tb) in zip(items, items[1:]):
            if xa + str_width(f_hk, ta) > xb + 1:
                print(f"  [OVERLAP] R{int(r):02d} {ta!r} ends at x={xa + str_width(f_hk, ta)}, {tb!r} starts at x={xb}")
    if args.out_patch:
        Path(args.out_patch).write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Saved", args.out_patch)


def cmd_suggest(args):
    """
    Bitmap-matches all cross-font-safe Shift-JIS glyphs & idioms against a `(row, x0..x1)` window
    of the framed line-art image using symmetric Chamfer distance on actual rendered 18px ink pixels!
    """
    f_hk, f_msp = load_fonts()
    bank = get_glyph_bank(f_hk, f_msp)
    framed, _ = prepare_reference_image(
        args.lineart,
        rows=args.rows,
        crop_top=args.crop_top,
        crop_bottom=args.crop_bottom,
        crop_left=args.crop_left,
        crop_right=args.crop_right,
        rotate=args.rotate,
        eye_box=args.eye_box,
        eye_lines=args.eye_lines,
        target_eye_row=args.eye_row,
        dy=args.dy,
    )
    W, H = framed.size
    r = args.row
    x0, x1 = max(0, args.x0), min(W, args.x1)
    y0, y1 = r * LINE_HEIGHT, (r + 1) * LINE_HEIGHT
    sub_gray = framed.crop((x0, y0, x1, y1)).convert("L")
    sw = sub_gray.width
    spx = sub_gray.load()

    target_pts = [(x, y) for y in range(LINE_HEIGHT) for x in range(sw) if spx[x, y] < 190]
    if not target_pts:
        print(f"No black ink pixels found in R{r:02d} x=[{x0}..{x1}].")
        return

    dist_t = build_2d_distance_map(sub_gray, ink_thresh=190)
    scored = []

    for g in bank:
        adv_w = g["adv_w"]
        if adv_w > sw + 18:
            continue
        pts = g["pts"]
        # Slide glyph X across window in 2px steps (refined by 1px around best)
        best_cost = 9999.0
        best_gx = 0
        for gx in range(-4, sw - max(1, adv_w // 2) + 5, 2):
            # Precision: glyph ink -> target ink
            p_sum = 0.0
            valid = 0
            for px_i, py_i in pts:
                tx = gx + px_i
                if 0 <= tx < sw:
                    p_sum += dist_t[py_i][tx]
                    valid += 1
                else:
                    p_sum += 5.0
                    valid += 1
            p_cost = p_sum / max(1, valid)
            if p_cost > 4.5:
                continue
            # Recall: target ink -> glyph ink (fast bounding + point min)
            ix0, iy0, ix1, iy1 = g["bbox"]
            r_sum = 0.0
            for tx, ty in target_pts:
                # quick lower bound
                dx_b = 0 if (gx + ix0 <= tx <= gx + ix1) else min(abs(tx - (gx + ix0)), abs(tx - (gx + ix1)))
                dy_b = 0 if (iy0 <= ty <= iy1) else min(abs(ty - iy0), abs(ty - iy1))
                if dx_b + dy_b > 8:
                    dmin = float(dx_b + dy_b)
                else:
                    dmin = min(((tx - (gx + px_i)) ** 2 + (ty - py_i) ** 2) ** 0.5 for px_i, py_i in pts)
                r_sum += min(dmin, 10.0)
            r_cost = r_sum / len(target_pts)
            cost = 0.58 * p_cost + 0.42 * r_cost
            if cost < best_cost:
                best_cost = cost
                best_gx = gx
        if best_cost < 6.0:
            scored.append((best_cost, x0 + best_gx, g["tok"], g["adv_w"], g["bbox"]))

    scored.sort(key=lambda t: t[0])
    print(f"=== Top Bitmap Matches for R{r:02d} x=[{x0}..{x1}] ({len(target_pts)} target ink px) ===")
    for cost, abs_x, tok, aw, bbox in scored[: args.top]:
        print(
            f"  x={abs_x:3d}  {tok!r:12s} (w={aw:2d}d, ink_x=[{abs_x+bbox[0]:3d}..{abs_x+bbox[2]:3d}], "
            f"ink_y=[{bbox[1]:2d}..{bbox[3]:2d}]) | chamfer={cost:.2f}px"
        )


def cmd_grid(args):
    framed, meta = prepare_reference_image(
        args.image,
        rows=args.rows,
        crop_top=args.crop_top,
        crop_bottom=args.crop_bottom,
        crop_left=args.crop_left,
        crop_right=args.crop_right,
        rotate=args.rotate,
        eye_box=args.eye_box,
        eye_lines=args.eye_lines,
        target_eye_row=args.eye_row,
        dy=args.dy,
    )
    w, h = framed.size
    scale = args.scale
    zw, zh = w * scale, h * scale
    zoomed_ref = framed.resize((zw, zh), Image.Resampling.NEAREST if scale > 1 else Image.Resampling.LANCZOS)

    margin_l = 44 * scale // 2 + 22
    margin_t = 24 * scale // 2 + 12
    canvas = Image.new("RGBA", (zw + margin_l + 16, zh + margin_t + 16), (255, 255, 255, 255))
    faint = Image.blend(Image.new("RGBA", (zw, zh), (255, 255, 255, 255)), zoomed_ref, 0.72)
    canvas.paste(faint, (margin_l, margin_t))
    draw = ImageDraw.Draw(canvas)

    step_minor = 10 if scale >= 2 else 20
    for x in range(0, w + 1, step_minor):
        px = margin_l + x * scale
        is_100 = (x % 100 == 0)
        is_50 = (x % 50 == 0)
        col = (50, 90, 220, 195) if is_100 else ((90, 135, 235, 145) if is_50 else (180, 205, 245, 95))
        draw.line([(px, margin_t), (px, margin_t + zh)], fill=col, width=2 if is_100 else 1)
        if is_100 or (scale >= 2 and x % 20 == 0) or (scale == 1 and is_50):
            lbl_col = (30, 60, 175, 255) if is_50 else (100, 125, 185, 230)
            draw.text((px + 2, 4), f"{x}", fill=lbl_col)

    eye_r = meta.get("upper_eye_row", -99)
    for r in range(args.rows + 1):
        py = margin_t + r * LINE_HEIGHT * scale
        is_eye_split = (r == eye_r + 1)
        is_major = (r % 5 == 0)
        col = (20, 165, 80, 230) if is_eye_split else ((215, 55, 55, 195) if is_major else (195, 195, 205, 120))
        draw.line([(margin_l, py), (margin_l + zw, py)], fill=col, width=2 if (is_major or is_eye_split) else 1)
        if r < args.rows:
            rc = (15, 135, 65, 255) if r in (eye_r, eye_r + 1) else ((175, 35, 35, 255) if is_major else (85, 85, 95, 255))
            draw.text((4, py + 2 * scale), f"R{r:02d}", fill=rc)

    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(str(out_p))
    print(f"Saved trace grid ({args.rows} rows x {w} dots, scale={scale}x, meta={meta}) -> {out_p}")


def cmd_trace(args):
    framed, meta = prepare_reference_image(
        args.lineart,
        rows=args.rows,
        crop_top=args.crop_top,
        crop_bottom=args.crop_bottom,
        crop_left=args.crop_left,
        crop_right=args.crop_right,
        rotate=args.rotate,
        eye_box=args.eye_box,
        eye_lines=args.eye_lines,
        target_eye_row=args.eye_row,
        dy=args.dy,
    )
    report = extract_lineart_vectors(framed)
    text = "\n".join(report)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(text, encoding="utf-8")
        print(f"Saved {len(report)}-row line-art vector table ({framed.size[0]}x{framed.size[1]}, {meta}) -> {out_p}")
    else:
        print(text)


def cmd_fit_curve(args):
    """
    Multi-Row Continuous Curve Viterbi Fitter (`fit-curve`):
    Solves an entire K-row contour (`--waypoints "10:271->273,11:273->274,..."`) simultaneously
    instead of independent 1-row `suggest` calls!
    Jointly minimizes:
      1. Bidirectional Chamfer distance to the target segment `(xt -> xb)` on each row
      2. Row-to-row rendered pixel gap between Row `r`'s entry and Row `r-1`'s exit extrapolated along the segment slope
      3. Stroke-weight / ink-density drops (preventing solid `／` -> confetti `､丶｀` / `〕I` cliffs)
    """
    f_hk, f_msp = load_fonts()

    # Curated solid contour vocabulary (excludes vertical bracket cliffs `〕I`, tone dots, and confetti specks)
    SOLID_CURVE_TOKENS = [
        "|", "l", "ｉ", "/", "／", "＼", "ﾉ", "ノ", "丿", "ｲ", "イ", "√", "厂",
        "(", ")", "{", "}", "〔", "〕", "く", "〉", "〈", "＞", "＜",
        "人", "八", "乂", "込", "‘,", "‘i,", "'，", "`､", "/,", "′",
        "|/", "＼_", "＿／", "＿ノ", "＼_ノ", "＼＿ノ", "＿彡", "＼_／", "＼＿／",
        "_ -￣", "￣- _", "_ -=ﾆ￣", "￣ﾆ=- _", "_､-‐￣", "￣-‐､_",
        "_､＜", "_､＜￣", "／￣", "￣＼", "/￣", "￣)", "(＿", "＿)",
        "＼＿＿", "＿＿／", "_,. ィ(", "_,,.. -‐ ''^｀", "＼)>｡,,_",
    ]
    if args.extra_tokens:
        for et in args.extra_tokens.split("|"):
            et = et.strip()
            if et and et not in SOLID_CURVE_TOKENS:
                SOLID_CURVE_TOKENS.append(et)

    glyphs = []
    for tok in SOLID_CURVE_TOKENS:
        if not is_cp932_and_crossfont_safe(f_hk, f_msp, tok):
            continue
        info = render_token_bitmap(f_hk, tok)
        pts = info["pts"]
        if len(pts) < 4:
            continue
        top_xs = [x for (x, y) in pts if y <= 5]
        bot_xs = [x for (x, y) in pts if y >= 12]
        all_xs = [x for (x, _) in pts]
        all_ys = [y for (_, y) in pts]
        yspan = max(all_ys) - min(all_ys) + 1
        top_c = (sum(top_xs) / len(top_xs)) if top_xs else float(min(all_xs) if tok.startswith(("／", "/")) else sum(all_xs) / len(all_xs))
        bot_c = (sum(bot_xs) / len(bot_xs)) if bot_xs else float(max(all_xs) if tok.endswith(("＼", ",")) else sum(all_xs) / len(all_xs))
        glyphs.append({
            "tok": tok,
            "adv_w": info["adv_w"],
            "pts": pts,
            "top_c": top_c,
            "bot_c": bot_c,
            "has_top": len(top_xs) > 0,
            "has_bot": len(bot_xs) > 0,
            "yspan": yspan,
            "density": len(pts) / max(10.0, float(yspan)),
        })

    # Parse waypoints: "5:492->504,6:505->512,7:512->514"
    wps = []
    for chunk in args.waypoints.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        r_part, seg_part = chunk.split(":")
        xt_s, xb_s = seg_part.split("->")
        wps.append((int(r_part.strip()), float(xt_s.strip()), float(xb_s.strip())))

    if not wps:
        raise ValueError("No valid --waypoints provided (expected 'r:xt->xb,r2:xt2->xb2,...')")

    # Generate candidate `(x_pos, glyph, unary_cost, abs_top_x, abs_bot_x)` per row
    beam_per_row = []
    for idx, (r, xt, xb) in enumerate(wps):
        # Sample 18 target points along the row's desired curve segment
        t_pts = [(xt + (xb - xt) * (y / 17.0), float(y)) for y in range(LINE_HEIGHT)]
        x_min_t = int(min(xt, xb)) - 28
        x_max_t = int(max(xt, xb)) + 16
        cands = []
        dx_seg = abs(xb - xt)

        for g in glyphs:
            # Skip short horizontal-only tokens when segment is steep vertical/diagonal (`dx <= 14`)
            if dx_seg <= 14.0 and g["yspan"] < 11:
                continue
            pts = g["pts"]
            best_for_tok = None
            for gx in range(x_min_t, x_max_t + 1):
                # Quick endpoint filter
                et = gx + g["top_c"]
                eb = gx + g["bot_c"]
                if abs(et - xt) > 9.0 and abs(eb - xb) > 9.0:
                    continue
                # Precision: glyph -> target segment
                p_sum = 0.0
                for px_i, py_i in pts:
                    tx_y = xt + (xb - xt) * (py_i / 17.0)
                    p_sum += abs((gx + px_i) - tx_y)
                p_cost = p_sum / len(pts)
                if p_cost > 4.2:
                    continue
                # Recall: target segment -> glyph
                r_sum = 0.0
                for tx_y, ty_y in t_pts:
                    d2 = min((tx_y - (gx + px_i)) ** 2 + (ty_y - py_i) ** 2 for (px_i, py_i) in pts)
                    r_sum += min(d2 ** 0.5, 8.0)
                r_cost = r_sum / len(t_pts)
                # Interior rows strongly prefer tokens touching both top and bottom bands
                span_pen = 0.0
                if 0 < idx < len(wps) - 1 and not (g["has_top"] and g["has_bot"]):
                    span_pen = 2.5
                ucost = 0.55 * p_cost + 0.45 * r_cost + span_pen
                if best_for_tok is None or ucost < best_for_tok[0]:
                    best_for_tok = (ucost, gx, g, et, eb)
                # Also keep exact +/-1px shifts around good matches so Viterbi can lock 0.0px joins!
                if ucost < 3.4:
                    cands.append((ucost, gx, g, et, eb))
            if best_for_tok is not None and best_for_tok[0] >= 3.4 and best_for_tok[0] < 5.5:
                cands.append(best_for_tok)

        cands.sort(key=lambda t: t[0])
        beam_per_row.append(cands[: max(24, args.beam * 3)])

    # Viterbi Beam Search across rows
    paths = [
        (uc, [(wps[0][0], gx, g, et, eb, uc, 0.0)])
        for (uc, gx, g, et, eb) in beam_per_row[0][: args.beam]
    ]

    for step in range(1, len(wps)):
        r_prev, p_xt, p_xb = wps[step - 1]
        r_cur, c_xt, c_xb = wps[step]
        # Exit (~y=14) to next entry (~y=3+18) leaves ~7px of blank strip the diagonal must cross
        gap_dx = 0.5 * ((p_xb - p_xt) + (c_xb - c_xt)) / 17.0 * 7.0
        is_adjacent_row = (r_cur == r_prev + 1)
        next_paths = []

        for uc, gx, g, et, eb in beam_per_row[step]:
            best_prev_cost = 1e9
            best_prev_seq = None
            best_join_err = 0.0
            for p_cost, p_seq in paths:
                _, prev_gx, prev_g, _, prev_eb, _, _ = p_seq[-1]
                join_err = et - (prev_eb + gap_dx)
                if is_adjacent_row:
                    # Hard penalty on >2.0px breaks; quadratic lock toward 0.0px!
                    j_pen = 2.6 * (join_err * join_err) + (12.0 if abs(join_err) > 2.2 else 0.0)
                else:
                    j_pen = 0.2 * abs(join_err)
                # Stroke density consistency + mild bonus for clean repeating rhythm (`|`->`|`, `／`->`／`)
                dens_pen = 1.4 * abs(g["density"] - prev_g["density"])
                rhythm_bonus = -0.25 if g["tok"] == prev_g["tok"] and g["tok"] in ("|", "／", "/", "＼", "‘,") else 0.0
                tcost = p_cost + uc + j_pen + dens_pen + rhythm_bonus
                if tcost < best_prev_cost:
                    best_prev_cost = tcost
                    best_prev_seq = p_seq
                    best_join_err = join_err
            if best_prev_seq is not None:
                next_paths.append((best_prev_cost, best_prev_seq + [(r_cur, gx, g, et, eb, uc, best_join_err)]))

        next_paths.sort(key=lambda t: t[0])
        paths = next_paths[: args.beam]

    print(f"=== Multi-Row Viterbi Curve Fit ({len(wps)} rows: R{wps[0][0]:02d}..R{wps[-1][0]:02d}) ===")
    for rank_i, (tot_c, seq) in enumerate(paths[: args.top], 1):
        max_j = max((abs(it[6]) for it in seq[1:]), default=0.0)
        print(f"[Option #{rank_i}] total_cost={tot_c:.2f} | max_joint_err={max_j:.2f}px")
        for idx_s, (r, gx, g, et, eb, uc, jerr) in enumerate(seq):
            j_str = "start" if idx_s == 0 else f"join={jerr:+.1f}px"
            print(
                f"  R{r:02d}: [{gx:3d}, {g['tok']!r:10s}] (w={g['adv_w']:2d}d, top={et:5.1f}->bot={eb:5.1f}, "
                f"chamfer={uc:.2f}, {j_str})"
            )
def cmd_pad(args):
    if args.range:
        lo, hi = [int(x.strip()) for x in args.range.split(",")]
        print(f"=== Shift-JIS Exact Blank Table ({lo}d..{hi}d, max_dots={args.max_dots}) ===")
        for td in range(lo, hi + 1):
            s_lm, w_lm, d_lm = solve_shiftjis_blank(td, max_dots=args.max_dots, left_margin=True)
            s_in, w_in, d_in = solve_shiftjis_blank(td, max_dots=args.max_dots, left_margin=False)
            vis_lm = s_lm.replace("　", "[11]").replace(" ", "[5]")
            vis_in = s_in.replace("　", "[11]").replace(" ", "[5]")
            print(f"  {td:3d}d -> LeftMargin: {w_lm:3d}d ({d_lm}dot) {vis_lm:24s} | Internal(tucked): {w_in:3d}d ({d_in}dot) {vis_in}")
        return
    s, w, d = solve_shiftjis_blank(args.dots, max_dots=args.max_dots, left_margin=True)
    vis = s.replace("　", "[　11]").replace(" ", "[ 5]")
    print(f"Target: {args.dots}d -> Actual: {w}d (err={w - args.dots:+d}d, periods={d}) | {s!r} | {vis}")


# ==============================================================================
# PERSISTENT ORINRIN-STYLE INCREMENTAL CANVAS ENGINE (`canvas`)
# ==============================================================================

_TOKEN_BAND_CACHE = {}


def get_token_band_strokes(font: ImageFont.FreeTypeFont, tok: str) -> tuple[list[dict], list[dict]]:
    """
    Returns `(top_strokes, bot_strokes)` of `tok` with X relative to the token start
    (see `extract_band_strokes`), used by the DP assembler and `canvas audit` for slope-aware joints.
    """
    if tok in _TOKEN_BAND_CACHE:
        return _TOKEN_BAND_CACHE[tok]
    adv_w = max(8, str_width(font, tok) + 12)
    pad_x = 6
    im = Image.new("L", (adv_w + pad_x, LINE_HEIGHT), 255)
    dr = ImageDraw.Draw(im)
    dr.text((pad_x, 1), tok, fill=0, font=font)
    spans = [(a + pad_x, b + pad_x, st) for a, b, st in find_idiom_spans(font, tok)]
    tops = [shift_stroke(k, -pad_x) for k in extract_band_strokes(im, 0, 4, False, spans)]
    bots = [shift_stroke(k, -pad_x) for k in extract_band_strokes(im, 13, 17, True, spans)]
    _TOKEN_BAND_CACHE[tok] = (tops, bots)
    return (tops, bots)


def baseline_ink_gaps(font: ImageFont.FreeTypeFont, tok: str) -> tuple[float, float]:
    """
    `(left_gap, right_gap)`: px from the token's box edges to its nearest baseline ink. A `.` sits on the
    baseline, so it only hides against strokes that touch the baseline on that side (`.|`, `.／`, `＼.`);
    next to `＼`, `‘i,` or `￣` it reads as a stray speck.
    """
    _, bots = get_token_band_strokes(font, tok)
    if not bots:
        return (99.0, 99.0)
    return (min(b["lo"] for b in bots), str_width(font, tok) - 1 - max(b["hi"] for b in bots))


def shift_stroke(stroke: dict, dx: float) -> dict:
    """Copies a stroke record translated horizontally by `dx`."""
    return {**stroke, "x": stroke["x"] + dx, "lo": stroke["lo"] + dx, "hi": stroke["hi"] + dx}


VERTICAL_WIDTH_SWAPS = {"|": ["|", "l"], "l": ["l", "|"], "||": ["||", "|l", "l|"]}


def record_lock_pins(f_hk, state: dict, lines: list[str]) -> list[int]:
    """
    Stores the *rendered* X and glyph variant of every token inside `locked_zones` as
    `state["locked_pins"][row] = [[target_x, tok, rendered_x, rendered_tok], ...]`.
    Target coordinates alone do not protect approved ink: the solver may still move a token +/-1d when an
    unlocked neighbour changes. Returns the rows whose tokens could not be found in `lines`.
    """
    pins = {}
    missing = []
    for rk, locks in state.get("locked_zones", {}).items():
        line = lines[int(rk)] if int(rk) < len(lines) else ""
        row_pins = []
        pos = 0
        for tx, tok in sorted(state.get("row_items", {}).get(rk, []), key=lambda p: p[0]):
            hits = []
            for v in VERTICAL_WIDTH_SWAPS.get(tok, [tok]):
                j = line.find(v, pos)
                while j >= 0:
                    x = str_width(f_hk, line[:j])
                    if abs(x - tx) <= 2:
                        hits.append((abs(x - tx), j, x, v))
                    j = line.find(v, j + 1)
            in_lock = any(tx + str_width(f_hk, tok) > a and tx < b for a, b in locks)
            if not hits:
                if in_lock and int(rk) not in missing:
                    missing.append(int(rk))
                continue
            _, j, x, v = min(hits)
            pos = j + len(v)
            if in_lock:
                row_pins.append([int(round(tx)), tok, x, v])
        if row_pins:
            pins[rk] = row_pins
    state["locked_pins"] = pins
    return missing


def assemble_canvas_rows(f_hk, f_msp, state: dict) -> tuple[list[str], list[str]]:
    """
    Exact-Coordinate Whole-Row Dynamic Programming Shift-JIS Assembler:
      1. Uses `'　'` (11d), single `' '` (5d, never `'  '`, never bare at col 0), `'.'` (3d, at col 0 or
         tucked adjacent to strokes outside open-skin `clean_zones`, never floating `' . '`), and
         `|` (4d) <-> `l` (3d) vertical width swaps to hit **`0d` exact target coordinates** first (`max_tol = 0, 1, 2`).
      2. Tokens recorded in `locked_pins` keep their approved rendered X and glyph exactly (0d).
      3. Within `±1d` ties, gently prefers the joint collinear with Row `r-1`'s stroke direction and fewer `.` dots.
    """
    total_rows = int(state["rows_count"])
    row_map = state.get("row_items", {})
    clean_map = state.get("clean_zones", {})
    pin_map = state.get("locked_pins", {})

    lines = []
    shift_warnings = []
    prev_exits: list[dict] = []

    def token_variants(tok: str) -> list[tuple[str, int]]:
        """Returns `[(variant_tok, swap_penalty), ...]` for safe 1d vertical width adjustment."""
        if tok == "|":
            return [("|", 0), ("l", 3)]
        if tok == "l":
            return [("l", 0), ("|", 3)]
        if tok == "||":
            return [("||", 0), ("|l", 4), ("l|", 4)]
        return [(tok, 0)]

    for r in range(total_rows):
        rk = str(r)
        items = sorted(row_map.get(rk, []), key=lambda p: p[0])
        czones = clean_map.get(rk, [])
        if not items:
            lines.append("")
            prev_exits = []
            continue
        pins = {(p[0], p[1]): (p[2], p[3]) for p in pin_map.get(rk, [])}
        pinned = [pins.get((int(round(x)), tok)) for x, tok in items]
        items = [list(pin) if pin else [x, tok] for (x, tok), pin in zip(items, pinned)]

        for tx, txt in items:
            if not is_cp932_and_crossfont_safe(f_hk, f_msp, txt):
                raise ValueError(f"R{r:02d} token {txt!r} violates CP932 or MS PGothic == HeadKasen width identity!")

        best_line = None
        best_shifts = None

        # Allow +/-1d in the same DP pass so 6d/17d/28d use 0-dot ' '/'　 '/'　 　' (1px) while 8d/14d/19d/25d use 1-dot exact 0px!
        for max_tol in (1, 2):
            dp = {(0, ""): (0.0, "", [])}
            feasible = True

            for idx, (raw_tx, orig_tok) in enumerate(items):
                tx = int(round(raw_tx))
                is_left = (idx == 0)
                ndp = {}

                for (prev_x, prev_tok), (cost_so_far, s_so_far, sh_so_far) in dp.items():
                    in_clean = (not is_left) and any(
                        not (tx <= lo or prev_x >= hi) for (lo, hi) in czones
                    )
                    allow_dots = is_left or (not in_clean)

                    for v_tok, v_pen in [(orig_tok, 0)] if pinned[idx] else token_variants(orig_tok):
                        tw = str_width(f_hk, v_tok)
                        t_tops, _ = get_token_band_strokes(f_hk, v_tok)

                        matched_parents = []
                        if prev_exits and t_tops:
                            for top in t_tops:
                                ent = shift_stroke(top, tx)
                                parent = min(prev_exits, key=lambda ex: abs(stroke_join_error(ex, ent)))
                                if abs(stroke_join_error(parent, ent)) <= 3.5:
                                    matched_parents.append((top, parent))

                        min_gap = max(0, (tx - max_tol) - prev_x)
                        max_gap = max(0, (tx + max_tol) - prev_x)
                        if tx < prev_x:
                            blanks = [("", 0, 0)]
                        else:
                            blanks = enumerate_clean_blanks(
                                min_gap,
                                max_gap,
                                left_margin=is_left,
                                allow_dots=allow_dots,
                            )
                        for pad, pw, d_used in blanks:
                            if not is_left and d_used > 2:
                                continue
                            act_x = prev_x + pw
                            err = act_x - tx
                            if tx >= prev_x and abs(err) > max_tol:
                                continue
                            if idx + 1 < len(items):
                                next_tx = int(round(items[idx + 1][0]))
                                if act_x + tw > next_tx + max_tol:
                                    continue

                            cont_cost = 0.0
                            for top, parent in matched_parents:
                                d_prev = stroke_join_error(parent, shift_stroke(top, act_x))
                                cont_cost += 18.0 * (d_prev * d_prev)

                            pos_cost = (1e6 if pinned[idx] else 220.0) * (err * err)
                            if is_left:
                                # '..' at column 0 only when no single-dot margin lands within the tolerance
                                dot_cost = 3.0 if d_used == 1 else (900.0 if d_used == 2 else 0.0)
                            else:
                                dot_cost = 9.0 if d_used == 1 else (28.0 if d_used == 2 else 0.0)
                                if d_used and pw > 3:
                                    # A dot away from baseline ink is a visible speck: worse than a 1d offset
                                    if pad.endswith("."):
                                        ink_gap = baseline_ink_gaps(f_hk, v_tok)[0]
                                    else:
                                        ink_gap = baseline_ink_gaps(f_hk, prev_tok)[1]
                                    if ink_gap > 4:
                                        dot_cost += 300.0
                            ncost = cost_so_far + pos_cost + cont_cost + dot_cost + v_pen + 0.4 * len(pad)
                            nkey = (act_x + tw, v_tok)
                            prev_best = ndp.get(nkey)
                            if prev_best is None or ncost < prev_best[0]:
                                nshifts = sh_so_far
                                if tx < prev_x:
                                    nshifts = sh_so_far + [
                                        f"R{r:02d}: OVERLAP at {v_tok!r} target={tx} < cur_x={prev_x} ({tx - prev_x:+d}d)!"
                                    ]
                                elif abs(err) >= 2 or (pinned[idx] and err):
                                    nshifts = sh_so_far + [
                                        f"R{r:02d} {v_tok!r:10s}: target_x={tx:3d} -> actual_x={act_x:3d} ({err:+d}d)"
                                    ]
                                ndp[nkey] = (ncost, s_so_far + pad + v_tok, nshifts)

                if not ndp:
                    feasible = False
                    break
                if len(ndp) > 64:
                    top_items = sorted(ndp.items(), key=lambda kv: kv[1][0])[:64]
                    dp = dict(top_items)
                else:
                    dp = ndp

            if feasible and dp:
                winner = min(dp.values(), key=lambda t: t[0])
                best_line = winner[1].rstrip(" 　")
                best_shifts = winner[2]
                break

        if best_line is None:
            out = ""
            cur_x = 0
            b_shifts = []
            for idx, (raw_tx, txt) in enumerate(items):
                tx = int(round(raw_tx))
                tw = str_width(f_hk, txt)
                gap = max(0, tx - cur_x)
                pad, pw, _ = solve_shiftjis_blank(gap, max_dots=2, left_margin=(idx == 0))
                act_x = cur_x + pw
                if abs(act_x - tx) >= 2 or (pinned[idx] and act_x != tx):
                    b_shifts.append(f"R{r:02d} {txt!r:10s}: target_x={tx:3d} -> actual_x={act_x:3d} ({act_x - tx:+d}d)")
                out += pad + txt
                cur_x = act_x + tw
            best_line = out.rstrip(" 　")
            best_shifts = b_shifts

        lines.append(best_line)
        shift_warnings.extend(best_shifts)
        row_w = max(560, str_width(f_hk, best_line) + 24)
        row_im = render_contour_only_row(f_hk, best_line, row_w)
        prev_exits = extract_band_strokes(row_im, 13, 17, True, find_idiom_spans(f_hk, best_line))

    return lines, shift_warnings


# --- Reading the rules before drawing a part, and staying inside the artist's vocabulary ---------------------------

PARTS = ("eyes", "jaw", "mouth", "hair", "ear", "hands", "body", "bust", "ornament")
RULES_HOURS = 2  # after this long the rules are read again: a long session forgets them


def part_rules(part: str) -> str:
    """The passages of the rule documents marked `<!-- part: a, b -->` ... `<!-- /part -->` for this part."""
    out = []
    for m in re.finditer(r"<!-- part: ([a-z, ]+) -->\n(.*?)<!-- /part -->", "\n".join(d.read_text(encoding="utf-8") for d in RULE_DOCS), re.S):
        if part in [p.strip() for p in m.group(1).split(",")]:
            out.append(m.group(2).strip("\n"))
    return "\n".join(out)


def rules_stamp(part: str) -> dict:
    return {"sha": hashlib.sha256((part_rules(part) + rules_list(part)).encode("utf-8")).hexdigest()[:12], "at": int(time.time())}


def rules_problem(state: dict, part: str) -> str:
    """Why this part may not be drawn yet; empty when its rules were read."""
    seen = state.get("rules_read", {}).get(part)
    if not seen:
        return "its rules were not read on this canvas"
    now = rules_stamp(part)
    if seen["sha"] != now["sha"]:
        return "its rules have changed since they were read"
    if now["at"] - seen["at"] > RULES_HOURS * 3600:
        return f"its rules were read more than {RULES_HOURS} hours ago"
    return ""


def cmd_rules(args):
    if rules_list(args.part):
        print(f"=== {args.part}: rules by number, and forms to choose from ===\n{rules_list(args.part)}\n")
        if args.sheet:
            forms_sheet(load_fonts()[0], args.part, args.sheet)
    print(f"=== {args.part}: what the skill says ===\n{part_rules(args.part)}")
    if args.file:
        path = Path(args.file)
        state = json.loads(path.read_text(encoding="utf-8"))
        state.setdefault("rules_read", {})[args.part] = rules_stamp(args.part)
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"=== {path.name}: `{args.part}` may be drawn for the next {RULES_HOURS} hours ===")


@lru_cache(maxsize=1)
def known_pairs() -> dict[str, frozenset]:
    data = json.loads(PAIR_DATA.read_text(encoding="utf-8"))
    after = {k: set(v) for k, v in data["after"].items()}
    for a, b in data.get("also", {}):  # joins the artist named outside the works
        after.setdefault(a, set()).add(b)
    return {k: frozenset(v) for k, v in after.items()}


def clusters_of(line: str) -> list[str]:
    """Glyphs drawn as one piece: split at wide blanks, without the dots that only adjust the width."""
    out = []
    for c in re.split("　+", line):
        c = re.sub(r"\.(?=[ |/＼／(){}\[\]‘l]|$)", "", c.strip(" ."))
        c = re.sub(" +", " ", c).strip(" .")
        out += [d for d in ([c] if len(c) <= 24 else c.split(" ")) if len(d) >= 2]
    return out


def unknown_pairs(text: str) -> list[str]:
    """Neighbouring glyphs that never touch in the artist's works (tone alone is not judged)."""
    known, out = known_pairs(), []
    for c in clusters_of(text):
        if set(c) <= set(":.iｉ;ﾆニ二 "):
            continue
        out += [a + b for a, b in zip(c, c[1:]) if b not in known.get(a, ())]
    return list(dict.fromkeys(out))


def print_new_shapes(lines: list[str], reasons: dict[str, str]):
    rows = [(r, c, unknown_pairs(c)) for r, ln in enumerate(lines) for c in clusters_of(ln)]
    bad = [(r, c, p) for r, c, p in rows if p]
    if not rows:
        return
    print(f"Joins the artist never made: {len(bad)} of {len(rows)} clusters, {len(bad) / len(rows):.0%} (artist's own works 7%, one in ten above 14%)")
    for r, c, p in bad[:20]:
        why = next((v for k, v in reasons.items() if k in c), "")
        print(f"  [NEW] R{r:02d} {c!r}: {' '.join(p)}" + (f" | reason: {why}" if why else ""))


# --- Nose, mouth and chin against the eyes ------------------------------------------------------------------------

# Middle half of 20 diary faces with two mouth corners, by ink height: 0 = bottom of the eyes, 1 = tip of the chin.
FACE_NOSE, FACE_MOUTH = (0.21, 0.29, 0.38), (0.53, 0.57, 0.64)
FACE_WIDTH, FACE_SIDE = (0.11, 0.20, 0.25), 0.04  # mouth width and largest usual side shift, in outer eye spans
SMALL_MARKS = set("'’‘′｀`´,，､、丶;ｰー-‐_＇r┐┌")
CHIN_CRUMBS = re.compile(r"_,\.|､_,|｀`?～")  # SKILL.md 2.2, first mistake
CHIN_CLOSED = re.compile(r"＞[ 　.]*-?[く＜]|＞[ 　.]*_{1,2}[ 　.]*＜|\)>｡?[ 　.]*＜|＞[ 　.]*_／")


def ink_box(font, tok: str) -> tuple[int, int, int, int]:
    pts = render_token_bitmap(font, tok)["pts"]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def face_marks(font, line: str) -> list[tuple[int, int, float, str]]:
    """(ink x0, ink x1, ink middle y, text) of every piece in a row; blanks and the dots beside them separate pieces."""
    out = []
    for m in re.finditer(r"[^ 　.]+", line):
        x = str_width(font, line[: m.start()])
        a, b, t, u = ink_box(font, m.group())
        out.append((x + a, x + b, (t + u) / 2, m.group()))
    return out


def measure_face(font, lines: list[str], eyes: dict) -> dict:
    low, mid, span = eyes["row"], (eyes["le"][1] + eyes["re"][0]) / 2, eyes["span"]
    eye_y, chin = low * LINE_HEIGHT + 15, None
    for r in range(low + 2, min(len(lines), low + 11)):
        near = [k for k in face_marks(font, lines[r]) if abs((k[0] + k[1]) / 2 - mid) <= 0.4 * span]
        if any(re.search("[＞く＜]", k[3]) for k in near):
            tip = [k for k in near if set(k[3]) <= {"_"}]
            chin = {"row": r, "y": r * LINE_HEIGHT + (16 if tip else 8), "closed": bool(CHIN_CLOSED.search(lines[r]))}
            break
    marks = []
    for r in range(low + 1, chin["row"] if chin else min(len(lines), low + 6)):
        for a, b, y, t in face_marks(font, lines[r]):
            inside = eyes["le"][1] <= (a + b) / 2 <= eyes["re"][0] if r == low + 1 else abs((a + b) / 2 - mid) <= 0.3 * span
            if set(t) <= SMALL_MARKS and inside:
                marks.append({"row": r, "x0": a, "x1": b, "y": r * LINE_HEIGHT + y, "t": t})
    top = min((k["row"] for k in marks), default=None)
    nose = [k for k in marks if k["row"] == top]
    mouth = [k for k in marks if k["row"] != top]
    if not mouth and len(nose) > 1:
        nose, mouth = [], nose
    return {"mid": mid, "span": span, "eye_y": eye_y, "chin": chin, "nose": nose[0] if nose else None, "mouth": mouth}


def row_at(y: float) -> str:
    r, off = divmod(round(y), LINE_HEIGHT)
    marks = "‘ ’ or ' '" if off <= 5 else ("､ ' (one low, one high)" if off <= 9 else "､ , or ， ，")
    return f"R{r:02d}, {off} dots down ({marks})"


def print_face(font, lines: list[str], eyes: dict):
    f = measure_face(font, lines, eyes)
    if not f["chin"]:
        print("[FACE] no chin tip found below the eyes: place it first (it fits the eyes), then the nose and mouth")
        return f
    h = f["chin"]["y"] - f["eye_y"]
    at = lambda share: f["eye_y"] + share * h  # noqa: E731
    half = FACE_WIDTH[1] * f["span"] / 2
    print(f"[FACE] middle of the eyes x={f['mid']:.0f} | nose about {row_at(at(FACE_NOSE[1]))} | mouth about {row_at(at(FACE_MOUTH[1]))}, "
          f"corners near x={f['mid'] - half:.0f} and {f['mid'] + half:.0f}, nothing between them")
    if not f["chin"]["closed"]:
        print(f"  [FACE] R{f['chin']['row']:02d}: the chin is not closed with one of the forms of SKILL.md 2.2")
    if f["nose"]:
        v = (f["nose"]["y"] - f["eye_y"]) / h
        if not 0.06 <= v <= 0.50 or (f["mouth"] and not FACE_NOSE[0] - 0.06 <= v <= FACE_NOSE[2] + 0.08):
            print(f"  [FACE] nose at {v:.2f} of the way from the eyes to the chin (artist usually {FACE_NOSE[0]:.2f}-{FACE_NOSE[2]:.2f})")
    if f["mouth"]:
        m = f["mouth"]
        x0, x1, y = min(k["x0"] for k in m), max(k["x1"] for k in m), sum(k["y"] for k in m) / len(m)
        v, side = (y - f["eye_y"]) / h, ((x0 + x1) / 2 - f["mid"]) / f["span"]
        if not FACE_MOUTH[0] - 0.06 <= v <= FACE_MOUTH[2] + 0.04:
            print(f"  [FACE] mouth at {v:.2f} of the way from the eyes to the chin (artist usually {FACE_MOUTH[0]:.2f}-{FACE_MOUTH[2]:.2f})")
        if abs(side) > FACE_SIDE:
            print(f"  [FACE] mouth {side * f['span']:+.0f}d off the middle of the eyes: centre it on the eyes, not on the nose")
        if len(m) == 1 and x1 - x0 >= 12:
            print(f"  [FACE] mouth {m[0]['t']!r} is one closed line: keep only its corners and leave the middle blank")
        if f["nose"] and f["chin"]["y"] > y:
            ph = (y - f["nose"]["y"]) / (f["chin"]["y"] - y)
            if ph > 1:
                print(f"  [FACE] nose to mouth is {ph:.2f} times mouth to chin: in 18 of 19 diary faces it is no longer than that")
    return f


def cmd_face(args):
    f_hk, f_msp = load_fonts()
    path = Path(args.file)
    if path.suffix == ".json":
        state = json.loads(path.read_text(encoding="utf-8"))
        if args.eye_l and args.eye_r:
            parse_eyes(args.eye_l, args.eye_r)
            state["eyes"] = [args.eye_l, args.eye_r]
            path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        eyes, lines = state.get("eyes"), assemble_canvas_rows(f_hk, f_msp, state)[0]
    else:
        eyes, lines = [args.eye_l, args.eye_r], path.read_text(encoding="utf-8").splitlines()
    if not eyes or not all(eyes):
        raise SystemExit("Give both eyes once: --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row")
    print_face(f_hk, lines, parse_eyes(*eyes))


# --- Steps: choose a form, draw it, answer for every rule ---------------------------------------------------------

STEPS_DATA = SKILL_DIR / "resources" / "steps.json"
REFUSED = "REFUSED, nothing saved: "


@lru_cache(maxsize=1)
def steps() -> dict:
    """Numbered rules, forms to choose from, and which part has to be finished before which."""
    return json.loads(STEPS_DATA.read_text(encoding="utf-8"))


def part_tokens(state: dict, part: str) -> dict[int, list[tuple[int, str]]]:
    out = {}
    for r, items in state.get("owner", {}).items():
        mine = sorted((x, t) for x, t, p in items if p.partition(":")[0] == part)
        if mine:
            out[int(r)] = mine
    return dict(sorted(out.items()))


def part_text(font, tokens: dict[int, list[tuple[int, str]]]) -> dict[int, str]:
    """What one part writes in each row; pieces that do not touch are parted by a blank."""
    out = {}
    for r, items in tokens.items():
        s, end = "", None
        for x, t in items:
            s, end = s + ("　" if end is not None and x - end > 2 else "") + t, x + str_width(font, t)
        out[r] = s
    return out


def part_sha(state: dict, part: str) -> str:
    """Changes when the part, the eyes it is fitted to, or its choices change, so that old answers stop counting."""
    what = [part_tokens(state, part), state.get("eyes"), state.get("picks", {}).get(part)]
    return hashlib.sha256(json.dumps(what, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def form_places(rows: dict[int, str], patterns: list[str], span=None) -> set[tuple[int, int]]:
    """Where the patterns match a row and the ones right below it; `span` limits the first of those rows."""
    return {(r, m.start()) for r in rows if span is None or span[0] <= r <= span[1] for m in re.finditer(patterns[0], rows[r])
            if all(re.search(p, rows.get(r + i, "")) for i, p in enumerate(patterns))}


def find_form(rows: dict[int, str], patterns: list[str], span=None):
    return min((r for r, _ in form_places(rows, patterns, span)), default=None)


def slot_span(state: dict, part: str, slot: str):
    """The rows where a form of this slot counts, given in steps.json as rows from the lower eye row."""
    near = next((r.get("rows") for r in steps()["parts"][part]["rules"] if r.get("slot") == slot), None)
    if not near or not state.get("eyes"):
        return None
    row = parse_eyes(*state["eyes"])["row"]
    return row + near[0], row + near[1]


def picked_form(part: str, slot: str, choice) -> dict:
    if isinstance(choice, int):
        return steps()["parts"][part]["slots"][slot][choice - 1]
    return {"show": choice["new"], "match": [re.escape(choice["new"])], "why": choice["why"]} if "new" in choice else {"show": "", "match": [], "why": choice["none"]}


DOMES = r"､丶｀|_､ ''｀|_､＜⌒"  # bulge upwards only


def rule_fault(font, state: dict, part: str, rule: dict) -> str:
    """What breaks this rule in the drawing, '' when it is kept. Only rules a program can judge end up here."""
    tokens = part_tokens(state, part)
    rows, check = part_text(font, tokens), rule.get("check")
    if rule["kept"] == "pick":
        form, picks = picked_form(part, rule["slot"], state["picks"][part][rule["slot"]]), state["picks"][part]
        if not form["match"]:
            return ""
        span = slot_span(state, part, rule["slot"])
        mine = form_places(rows, form["match"], span)
        if not mine:
            return f"the chosen form {form['show']!r} ({rule['slot']}) is not in the drawing" + (f" between R{span[0]:02d} and R{span[1]:02d}" if span else "")
        for s in picks:  # one 八 cannot part the hair and end a lock as well
            other = picked_form(part, s, picks[s])
            if s != rule["slot"] and len(mine) == 1 and other["match"] and form_places(rows, other["match"], slot_span(state, part, s)) == mine:
                return f"{form['show']!r} at R{min(mine)[0]:02d} already serves as {s}; {rule['slot']} needs its own"
        return ""
    if check == "eyes_first":
        return "" if state.get("eyes") else "the eyes are not registered (`face --eye-l --eye-r`)"
    if check == "crumbs":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if CHIN_CRUMBS.search(s)), "")
    if check == "stray_tip":
        r = find_form(rows, picked_form(part, "chin", state["picks"][part]["chin"])["match"])
        tip = max((r + len(picked_form(part, "chin", state["picks"][part]["chin"])["match"]) - 1) if r is not None else 0, 0)
        return next((f"R{q:02d} has `＞` {tip - q} rows above the chin tip" for q, s in rows.items() if "＞" in s and tip - q > 1), "")
    if check == "narrowing":
        eyes, last = parse_eyes(*state["eyes"]), None
        mid = (eyes["le"][1] + eyes["re"][0]) / 2
        for r, items in tokens.items():
            left, right = [x for x, t in items if x < mid], [x + str_width(font, t) for x, t in items if x + str_width(font, t) > mid]
            if left and right:
                wide = max(right) - min(left)
                if last and wide > last[1] + 2:
                    return f"R{r:02d} is {wide}d wide, wider than R{last[0]:02d} above it ({last[1]}d)"
                last = (r, wide)
        return ""
    if check == "blunt":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if re.search(r"\{_+[／/]|[＜<]／", s)), "")
    if check == "faint_run":
        faint = {r: {x + str_width(font, t[:m.start()]) for x, t in items for m in re.finditer("‘,", t)} for r, items in tokens.items()}

        def length(r, x, n=1):
            return max((length(r + 1, z, n + 1) for z in faint.get(r + 1, ()) if abs(z - x - 6) <= 3), default=n)
        return next((f"`‘,` runs over {length(r, x)} rows from R{r:02d} x={x}" for r in faint for x in sorted(faint[r]) if length(r, x) > 5), "")
    if check in ("one_dot", "long_lines"):
        lines = assemble_canvas_rows(font, load_fonts()[1], state)[0]

        def mine(r, x):
            return any(a - 2 <= x < a + str_width(font, t) + 2 for a, t in tokens.get(r, []))
        if check == "one_dot":
            return "; ".join(f"R{r:02d} x={x} should be x={to}" for r, x, to in one_dot_report(font, lines)["wobbles"] if mine(r, x))
        runs = sum(sum(mine(r0 + i, x) for i, x in enumerate(xs)) >= 4 for r0, xs in stroke_runs(font, lines))
        return f"only {runs} stroke(s) run over 4 rows or more" if len(rows) > 10 and runs < 3 else ""
    if check == "floor":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if re.search(r"＼[ 　.]?＿{2,}|＿{3,}|_{6,}", s)), "")
    if check == "polarity":
        half = (min(rows) + max(rows)) / 2 if rows else 0
        return next((f"R{r:02d} {s!r} lies in the lower half (from R{math.ceil(half):02d})" for r, s in rows.items() if r > half and re.search(DOMES, s)), "")
    if check == "bare_bracket":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if re.search(r"(?:^|[ 　.])〕I", s) and not re.search(r"√[ 　.]?〕I", s)), "")
    if check == "stairs":
        return next((f"R{r:02d}..R{r + 2:02d}" for r in rows if all("_ -￣" in rows.get(r + i, "") for i in range(3))), "")
    if check == "corner":
        for r, items in tokens.items():
            for x, t in items:
                if t in ("|", "l"):
                    for y, u in tokens.get(r + 1, []):
                        if u[0] in "＼／" and abs((y + (16 if u[0] == "／" else 0)) - x) <= 6:
                            return f"R{r:02d} `{t}` at x={x} snaps into `{u[0]}` at x={y}"
        return ""
    raise ValueError(f"{rule['id']}: no check called {check!r}")


def part_faults(font, state: dict, part: str) -> list[tuple[dict, str]]:
    found = [(r, rule_fault(font, state, part, r)) for r in steps()["parts"][part]["rules"] if r["kept"] != "answer"]
    return [(r, w) for r, w in found if w]


def eye_tokens(state: dict) -> list:
    """What is drawn where the eyes are registered: a chin fitted to them has to be looked at again when they move."""
    if not state.get("eyes"):
        return []
    eyes = parse_eyes(*state["eyes"])
    return [[r, x, t] for r in (eyes["row"] - 1, eyes["row"]) for x, t in state["row_items"].get(str(r), [])
            if any(a - 2 <= x <= b for a, b in (eyes["le"], eyes["re"])) and owner_of(state, r, x, t).partition(":")[0] in ("", "eyes")]


def last_review(state: dict, part: str) -> dict:
    """The newest review of the part as it stands now; older ones stay on the canvas."""
    return next((r for r in reversed(state.get("reviews", {}).get(part, [])) if r["sha"] == part_sha(state, part)), {})


def part_open(state: dict, part: str) -> str:
    """Why a part does not count as finished; '' when it is done or was skipped with a reason."""
    if part in state.get("skipped", {}):
        return ""
    done = state.get("done", {}).get(part)
    if not done:
        return "not finished with `done`" if part_tokens(state, part) else "not drawn yet"
    if done["sha"] != part_sha(state, part) or (part == "jaw" and done.get("eyes", eye_tokens(state)) != eye_tokens(state)):
        return "changed after `done`"
    return "sent back by the reviewer" if any(not v["ok"] for v in last_review(state, part).get("verdicts", {}).values()) else ""


def parse_reasons(items: list[str], flag: str) -> dict[str, str]:
    out = {}
    for item in items:
        k, _, why = item.partition("=>")
        if not k.strip() or len(why.strip()) < 4:
            raise SystemExit(f"{flag} takes 'name=>reason'")
        out[k.strip()] = why.strip()
    return out


def step_gate(state: dict, parts: list[str], early: str, path: str):
    """Before drawing: earlier parts must be finished, and the forms of this part chosen."""
    for p in parts:
        for need in steps()["needs"].get(p, []):
            why = part_open(state, need)
            if why and not early:
                raise SystemExit(f"{REFUSED}`{p}` comes after `{need}`, which is {why}.\n  See: aa_tool.py steps --file {path}\n"
                                 "  If the picture really has no such part: aa_tool.py skip. To draw out of order: --early 'reason' (both are shown to the user)")
            if why:
                state.setdefault("early", {})[p] = {"before": need, "why": early}
        if p in steps()["parts"]:
            open_slots = [s for s in steps()["parts"][p]["slots"] if s not in state.get("picks", {}).get(p, {})]
            if open_slots:
                raise SystemExit(f"{REFUSED}choose the forms first. Run: aa_tool.py pick {p} --file {path} " + " ".join(f"{s}=N" for s in open_slots))


def step_check(font, state: dict, parts: list[str], broken: dict[str, str]):
    """After drawing, before saving: refuse a part that breaks a rule, unless this call gives the reason."""
    for p in parts:
        if p not in steps()["parts"]:
            continue
        faults = part_faults(font, state, p)
        left = [(r, w) for r, w in faults if r["id"] not in broken]
        if left:
            raise SystemExit(f"{REFUSED}`{p}` breaks {len(left)} rule(s). Draw the whole part in one patch.\n"
                             + "\n".join(f"  {r['id']} {r['say']}\n     {w}" for r, w in left)
                             + "\n  A rule may only be broken on purpose: --break 'ID=>reason' (shown to the user)")
        state.setdefault("broken", {})[p] = {r["id"]: broken[r["id"]] for r, _ in faults}


def rules_list(part: str) -> str:
    """The numbered rules and the forms to choose from, short enough to read right before drawing."""
    me = steps()["parts"].get(part)
    if not me:
        return ""
    how = {"tool": "어기면 저장 안 됨", "pick": "골라야 함", "answer": "그린 뒤 답해야 함"}
    out = [f"{r['id']} [{how[r['kept']]}] {r['say']}" for r in me["rules"]]
    for slot, forms in me["slots"].items():
        out.append(f"\n{me['slot_names'][slot]} ({slot}=번호)")
        for i, f in enumerate(forms, 1):
            out.append(f"  {i}. {f['show']}" + (f"   ({f['note']})" if f.get("note") else ""))
            for p in f["pieces"]:
                out += [f"     다이어리 {p['work']}번"] + ["       " + q for q in p["rows"]]
    return "\n".join(out)


def forms_sheet(font, part: str, out: str):
    """Draw the diary pieces at real size, since a shape is judged by eye and not from its characters."""
    cells = [(f"{slot}={i}  No.{p['work']}", p["rows"]) for slot, forms in steps()["parts"][part]["slots"].items()
             for i, f in enumerate(forms, 1) for p in f["pieces"]]
    w = max(str_width(font, r) for _, rows in cells for r in rows) + 16
    tall = [max(len(rows) for _, rows in cells[i:i + 4]) * LINE_HEIGHT + 28 for i in range(0, len(cells), 4)]
    im = Image.new("RGB", (4 * w, sum(tall)), "white")
    d = ImageDraw.Draw(im)
    for k, (name, rows) in enumerate(cells):
        x, y = k % 4 * w, sum(tall[:k // 4])
        d.rectangle((x, y, x + w - 1, y + tall[k // 4] - 1), outline=(205, 205, 205))
        d.text((x + 6, y + 3), name, fill=(200, 0, 0), font=font)
        for i, r in enumerate(rows):
            d.text((x + 6, y + 22 + i * LINE_HEIGHT), r, fill=(0, 0, 0), font=font)
    im.save(out)
    print(f"Saved the pieces -> {out} (look at it before choosing)")


def load_state(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_state(path: str, state: dict):
    Path(path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def cmd_pick(args):
    state, me = load_state(args.file), steps()["parts"][args.part]
    why = rules_problem(state, args.part)
    if why:
        raise SystemExit(f"{REFUSED}`{args.part}`: {why}.\n  Run: aa_tool.py rules {args.part} --file {args.file}")
    picks = state.setdefault("picks", {}).setdefault(args.part, {})
    for item in args.choice:
        slot, _, value = item.partition("=")
        if slot not in me["slots"]:
            raise SystemExit(f"{args.part} has the slots {', '.join(me['slots'])}")
        shape, given, reason = value.partition("=>")
        if shape.isdigit() and 1 <= int(shape) <= len(me["slots"][slot]):  # a number stays a number, with or without a reason
            picks[slot] = int(shape)
        elif given and shape and not shape.isdigit() and len(reason.strip()) >= 4:
            picks[slot] = {"none": reason.strip()} if shape == "none" else {"new": shape, "why": reason.strip()}
        else:
            raise SystemExit(f"{slot} takes 1..{len(me['slots'][slot])}, 'none=>reason' when the picture does not show it, or 'shape=>reason' for a shape outside the list")
    save_state(args.file, state)
    for slot in me["slots"]:
        c = picks.get(slot)
        print(f"  {slot}: " + ("not chosen yet" if c is None else picked_form(args.part, slot, c)["show"] or f"not in the picture ({c['none']})"))


def cmd_skip(args):
    state = load_state(args.file)
    if len(args.why.strip()) < 4:
        raise SystemExit("--why needs the reason the user will read")
    if part_tokens(state, args.part):
        raise SystemExit(f"{REFUSED}`{args.part}` is drawn on this canvas; finish it with `done`")
    state.setdefault("skipped", {})[args.part] = args.why.strip()
    save_state(args.file, state)
    print(f"`{args.part}` counts as absent from this picture: {args.why.strip()}")


def squeeze(s: str) -> str:
    return re.sub(r"[ 　.]", "", s)


def parse_answers(items: list[str], rules: list[dict], rows: dict[int, str]) -> dict:
    """'J8=R17 ＞　 __ 　＜ => what was seen'. The shape must really stand in that row of the part."""
    out, known = {}, {r["id"]: r for r in rules}
    for item in items:
        m = re.fullmatch(r"\s*(\w+)\s*=\s*R(\d+)\s+(.+?)\s*=>\s*(.+?)\s*", item, re.S)
        if not m or m[1] not in known:
            raise SystemExit(f"{REFUSED}answer {item!r} must read 'ID=R<row> <shape in that row> => what you see', for {', '.join(known)}")
        if not squeeze(m[3]) or squeeze(m[3]) not in squeeze(rows.get(int(m[2]), "")):
            raise SystemExit(f"{REFUSED}{m[1]}: R{int(m[2]):02d} does not hold {m[3]!r}; it holds {rows.get(int(m[2]), '')!r}")
        if len(m[4]) < 10:
            raise SystemExit(f"{REFUSED}{m[1]}: say what you see there, not only that it is fine")
        out[m[1]] = {"row": int(m[2]), "shape": m[3], "how": m[4]}
    return out


def cheek_steps(font, state: dict, part: str) -> str:
    """How far each cheek comes in from row to row, by ink; uneven steps show up as a kink."""
    if part != "jaw" or not state.get("eyes"):
        return ""
    eyes, side = parse_eyes(*state["eyes"]), {"left": [], "right": []}
    mid = (eyes["le"][1] + eyes["re"][0]) / 2
    for r, items in part_tokens(state, part).items():
        marks = [(x + str_width(font, t[:m.start()]) + b[0], x + str_width(font, t[:m.start()]) + b[1])
                 for x, t in items for m in re.finditer(r"[^ 　._]+", t) for b in [ink_box(font, m.group())]]
        left, right = [b for a, b in marks if b < mid], [a for a, b in marks if a > mid]
        if left:
            side["left"].append((r, max(left)))
        if right:
            side["right"].append((r, min(right)))
    return "; ".join(f"{k} cheek " + ", ".join(f"R{p[0]:02d}->R{q[0]:02d} {abs(q[1] - p[1])}d" for p, q in zip(v, v[1:])) for k, v in side.items() if len(v) > 1)


def part_sheet(f_hk, f_msp, state: dict, part: str, path: str) -> str:
    """The part on the source, alone, and at real size; a chin is shown together with the eyes it is fitted to."""
    tokens = part_tokens(state, part)
    r0, r1 = min(tokens), max(tokens)
    x0, x1 = min(x for i in tokens.values() for x, _ in i), max(x + str_width(f_hk, t) for i in tokens.values() for x, t in i)
    if part == "jaw" and state.get("eyes"):
        r0 = min(r0, parse_eyes(*state["eyes"])["row"] - 1)
    box = (max(0, x0 - 40), x1 + 40, max(0, r0 - 1), min(state["rows_count"] - 1, r1 + 1))
    try:
        picture = canvas_picture(state, "lineart")
    except (OSError, AttributeError, TypeError):  # no source picture on this canvas
        picture = Image.new("RGB", (box[1] + 1, state["rows_count"] * LINE_HEIGHT), "white")
        picture.info["dots"] = picture.width
    w = box[1] - box[0]
    k = 3 if w <= 300 else 2 if w <= 400 else 1  # a wider sheet is shrunk on screen, and then nothing can be judged
    panels = region_panels(f_hk, assemble_canvas_rows(f_hk, f_msp, state)[0], picture, box, k)
    out = Image.new("RGB", (panels.width if k > 1 else 2 * w + 15, panels.height + 20), "white")
    out.paste(panels, (0, 20))
    names = ((6, "source under AA, x1"), (w + 12, "AA alone, real size (judge here)")) if k == 1 else (
        (6, f"source under AA, x{k}"), (w * k + 12, f"AA alone, x{k}"), (w * k * 2 + 18, "real size (judge here)"))
    for x, name in names:
        ImageDraw.Draw(out).text((x, 2), name, fill=(200, 0, 0), font=f_hk)
    name = str(Path(path).with_suffix(f".{part}.png"))
    out.save(name)
    return name


def cmd_done(args):
    f_hk, f_msp = load_fonts()
    state, me = load_state(args.file), steps()["parts"][args.part]
    tokens = part_tokens(state, args.part)
    if not tokens:
        raise SystemExit(f"{REFUSED}nothing is drawn as `{args.part}`; if the picture has none, use `skip`")
    rows, sha = part_text(f_hk, tokens), part_sha(state, args.part)
    ask = [r for r in me["rules"] if r["kept"] == "answer"]
    broken = state.get("broken", {}).get(args.part, {})
    left = [(r, w) for r, w in part_faults(f_hk, state, args.part) if r["id"] not in broken]
    if left:
        raise SystemExit(f"{REFUSED}" + "; ".join(f"{r['id']} {w}" for r, w in left))
    if not args.answer or state.get("looked", {}).get(args.part) != sha:
        out = part_sheet(f_hk, f_msp, state, args.part, args.file)
        state.setdefault("looked", {})[args.part] = sha
        save_state(args.file, state)
        print(f"Look at {out} (source under AA | AA | 1x), then answer:\n  {cheek_steps(f_hk, state, args.part)}")
        for r in ask:
            print(f"  --answer '{r['id']}=R<row> <shape> => what you see'   {r['say']}")
        return
    answers = parse_answers(args.answer, ask, rows)
    missing = [r for r in ask if r["id"] not in answers]
    if missing:
        raise SystemExit(f"{REFUSED}no answer for " + "; ".join(f"{r['id']} {r['say']}" for r in missing))
    where = {}
    for r in me["rules"]:
        if r["kept"] == "pick":
            form = picked_form(args.part, r["slot"], state["picks"][args.part][r["slot"]])
            where[r["id"]] = {"row": find_form(rows, form["match"], slot_span(state, args.part, r["slot"])) if form["match"] else None, "shape": form["show"], "why": form.get("why", "")}
    state.setdefault("done", {})[args.part] = {"sha": sha, "answers": answers, "forms": where, "eyes": eye_tokens(state)}
    save_state(args.file, state)
    print(f"`{args.part}` is finished: {len(me['rules'])} rules accounted for. Still open: a reviewer who did not draw it (`review {args.part}`)")


def cmd_review(args):
    """The second pair of eyes: every rule a program cannot judge gets a verdict from someone who did not draw the part."""
    f_hk, f_msp = load_fonts()
    state, me = load_state(args.file), steps()["parts"][args.part]
    why, sha = part_open(state, args.part), part_sha(state, args.part)
    if args.part in state.get("skipped", {}) or why not in ("", "sent back by the reviewer"):
        raise SystemExit(f"{REFUSED}`{args.part}` cannot be reviewed: {why or 'it was skipped'}")
    ask = [r for r in me["rules"] if r["kept"] == "answer"]
    if not args.verdict or state.get("review_looked", {}).get(args.part) != sha:
        out = part_sheet(f_hk, f_msp, state, args.part, args.file)
        state.setdefault("review_looked", {})[args.part] = sha
        save_state(args.file, state)
        print(f"Look at {out}, judge for yourself (not from the drawer's answers), then give a verdict on each:\n  {cheek_steps(f_hk, state, args.part)}")
        for r in ask:
            print(f"  --verdict '{r['id']}=ok R<row> <shape> => what you see'  or  '{r['id']}=fix R<row> <shape> => what to change'   {r['say']}")
        return
    verdicts = [re.fullmatch(r"\s*(\w+)\s*=\s*(ok|fix)\s+(.+)", v, re.S) for v in args.verdict]
    if not all(verdicts):
        raise SystemExit(f"{REFUSED}a verdict reads 'ID=ok R<row> <shape> => what you see' or 'ID=fix R<row> <shape> => what to change'")
    seen = parse_answers([f"{m[1]}={m[3]}" for m in verdicts], ask, part_text(f_hk, part_tokens(state, args.part)))
    if set(seen) != {r["id"] for r in ask}:
        raise SystemExit(f"{REFUSED}no verdict for {', '.join(r['id'] for r in ask if r['id'] not in seen)}")
    got = {m[1]: {"ok": m[2] == "ok", "row": seen[m[1]]["row"], "shape": seen[m[1]]["shape"], "note": seen[m[1]]["how"]} for m in verdicts}
    state.setdefault("reviews", {}).setdefault(args.part, []).append({"sha": sha, "by": args.by, "verdicts": got})
    save_state(args.file, state)
    print(f"`{args.part}`: " + ", ".join(f"{i} {'ok' if v['ok'] else 'fix'}" for i, v in got.items()))


def check_report(font, state: dict) -> tuple[str, list[str]]:
    """The check list that travels with the AA, in Korean for the user, and what keeps it from being complete."""
    out, open_ = [], []
    for p, me in steps()["parts"].items():
        name = me["name"]
        out.append(f"\n## {name}")
        if p in state.get("skipped", {}):
            out.append(f"- 그림에 없음: {state['skipped'][p]}")
            continue
        why = part_open(state, p)
        if why:
            ko = {"not drawn yet": "아직 안 그림", "changed after `done`": "확인한 뒤에 바뀜", "sent back by the reviewer": "검수자가 고치라고 함"}.get(why, "그렸지만 확인을 안 끝냄")
            open_.append(f"{name}: {ko}")
            if why != "sent back by the reviewer":
                out.append(f"- {ko}")
                continue
        done, broken = state["done"][p], state.get("broken", {}).get(p, {})
        seen = last_review(state, p)
        for r in me["rules"]:
            i, form = r["id"], done["forms"].get(r["id"], {})
            if i in broken:
                line = f"어김: {broken[i]}"
            elif r["kept"] == "tool":
                line = "지킴 (도구가 확인)"
            elif r["kept"] == "pick" and form["row"] is None:
                line = f"그림에 안 보임: {form['why']}"
            elif r["kept"] == "pick":
                line = f"R{form['row']:02d} {form['shape']}" + (f" (목록에 없는 모양: {form['why']})" if form["why"] else "")
            else:
                a, v = done["answers"][i], seen.get("verdicts", {}).get(i)
                line = f"R{a['row']:02d} {a['shape']} · {a['how']} · " + ("검수 전" if not v else f"검수 {'통과' if v['ok'] else '고칠 것'}: {v['note']}")
            out.append(f"- {i} {r['say']}\n  - {line}")
        if not seen:
            open_.append(f"{name}: 그리지 않은 사람의 검수가 없음")
        for old in state.get("reviews", {}).get(p, []):
            if old is not seen:
                out += [f"- 앞선 검수({old['by']})에서 고치라고 한 것: {i} {v['note']}" for i, v in old["verdicts"].items() if not v["ok"]]
        if seen:
            out.append(f"- 검수한 이: {seen['by']}")
    for p, e in state.get("early", {}).items():
        out.append(f"\n- 순서를 앞당김: {p}를 {e['before']}보다 먼저 그림. {e['why']}")
    drawn = [part_text(font, {r: sorted((x, t) for x, t, _ in items)})[r] for r, items in state.get("owner", {}).items() if items]
    for shape, why in state.get("new_shapes", {}).items():
        if any(shape in row for row in drawn):  # a reason outlives the shape it was given for
            out.append(f"\n- 작가가 쓴 적 없는 모양: {shape} · {why}")
    head = "# 확인표: 통과" if not open_ else "# 확인표: 미완성\n" + "\n".join(f"- {o}" for o in open_)
    return head + "\n" + "\n".join(out) + "\n", open_


def cmd_steps(args):
    state = load_state(args.file)
    todo = ""
    print("eyes: " + ("registered" if state.get("eyes") else "not registered (`face --eye-l --eye-r`)"))
    for p in steps()["parts"]:
        why, later = part_open(state, p), [q for q, need in steps()["needs"].items() if p in need]
        note = f"skipped, {state['skipped'][p]}" if p in state.get("skipped", {}) else why or ("finished and reviewed" if last_review(state, p) else "finished, NOT REVIEWED")
        print(f"{p}: {note}" + (f" | keeps back {', '.join(later)}" if why and later else ""))
        todo = todo or ("" if p in state.get("skipped", {}) or (not why and last_review(state, p)) else p)
    if todo and not part_open(state, todo):
        print(f"Next: review {todo}, by someone who did not draw it")
    elif todo:
        print(f"Next: rules {todo} --sheet -> pick {todo} -> canvas set --part {todo} -> done {todo} -> review {todo}")


def cmd_report(args):
    text, open_ = check_report(load_fonts()[0], load_state(args.file))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    sys.exit(1 if open_ else 0)


# --- Placing the picture on the canvas ----------------------------------------------------------------------------

def frame_point(x: float, y: float, size: tuple[int, int], fr: dict) -> tuple[float, float]:
    """Source pixel -> canvas dot. Turn (+ clockwise) about the middle of the picture, then scale, then move."""
    r, (w, h) = math.radians(-fr["turn"]), size
    x, y = x - w / 2, y - h / 2
    return ((x * math.cos(r) + y * math.sin(r) + w / 2) * fr["scale"] + fr["dx"],
            (-x * math.sin(r) + y * math.cos(r) + h / 2) * fr["scale"] + fr["dy"])


def apply_frame(im: Image.Image, size: tuple[int, int], fr: dict, cols: int, rows: int, zoom: int = 2) -> Image.Image:
    """The canvas area of a picture, `zoom` pixels per dot. `size` is the source size that `fr` speaks of; `im` may be larger."""
    r, s, k, (w, h) = math.radians(-fr["turn"]), fr["scale"], im.width / size[0], size
    co, si, q = math.cos(r), math.sin(r), 1 / (2 * zoom * s)
    u, v = -fr["dx"] / s - w / 2, -fr["dy"] / s - h / 2
    m = [q * co, -q * si, u * co - v * si + w / 2, q * si, q * co, u * si + v * co + h / 2]
    full = (cols * zoom * 2, rows * LINE_HEIGHT * zoom * 2)
    out = im.convert("RGB").transform(full, Image.AFFINE, [c * k for c in m], resample=Image.BICUBIC, fillcolor="white")
    return out.resize((full[0] // 2, full[1] // 2), Image.LANCZOS)


def extract_lines(im: Image.Image, scale: float) -> Image.Image:
    """Line-art out of a colour picture: lines darker than what surrounds them, plus the borders between colours."""
    k = 3 / scale  # three pixels per canvas dot, so the radii below fit a picture of any size
    g = im.convert("RGB").resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    grey = g.convert("L")
    dark = ImageChops.subtract(grey.filter(ImageFilter.GaussianBlur(7)), grey.filter(ImageFilter.GaussianBlur(1.2)))
    dark = dark.point(lambda v: min(255, max(0, (v - 5) * 11)))
    edge = None
    for ch in g.filter(ImageFilter.GaussianBlur(2.2)).split():
        e = ImageChops.lighter(ImageChops.difference(ImageChops.offset(ch, 2, 0), ImageChops.offset(ch, -2, 0)),
                               ImageChops.difference(ImageChops.offset(ch, 0, 2), ImageChops.offset(ch, 0, -2)))
        edge = e if edge is None else ImageChops.lighter(edge, e)
    thin = ImageChops.subtract(edge, edge.filter(ImageFilter.GaussianBlur(5))).point(lambda v: min(255, max(0, (v - 6) * 14)))
    return ImageChops.invert(ImageChops.lighter(dark, thin)).convert("RGB")


def cmd_frame(args):
    src = Image.open(args.image).convert("RGB")
    fr = {"turn": args.turn, "scale": args.scale, "dx": args.dx, "dy": args.dy}
    ends = [frame_point(x, y, src.size, fr) for x in (0, src.width) for y in (0, src.height)]
    cols, rows = args.cols or round(max(x for x, _ in ends)), args.rows or math.ceil(max(y for _, y in ends) / LINE_HEIGHT)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    apply_frame(src, src.size, fr, cols, rows).save(out / "color.png")
    lines = Image.open(args.lineart) if args.lineart else extract_lines(src, args.scale)
    apply_frame(lines, src.size, fr, cols, rows).save(out / "lineart.png")
    grid = Image.blend(Image.open(out / "color.png").convert("RGB"), Image.open(out / "lineart.png").convert("RGB"), 0.3)
    draw_ruler(grid, (0, cols, 0, rows - 1), 2)
    grid.save(out / "grid.png")
    print(f"Canvas {cols} dots x {rows} rows; the picture covers x {min(x for x, _ in ends):.0f}..{max(x for x, _ in ends):.0f}, "
          f"rows {min(y for _, y in ends) / LINE_HEIGHT:.1f}..{max(y for _, y in ends) / LINE_HEIGHT:.1f}")
    print(f"Saved color.png, lineart.png ({'given' if args.lineart else 'drawn out of the colour picture: look at it before trusting it'}), grid.png -> {out}")
    if args.file:
        path = Path(args.file)
        if path.exists():
            raise SystemExit(f"{path} exists already: the pictures were saved, the canvas was left alone")
        state = {"image": str(out / "color.png"), "lineart": str(out / "lineart.png"), "rows_count": rows, "eye_box": "", "eye_lines": 2,
                 "eye_row": -1, "dy": 0, "rotate": 0.0, "pure_lineart_stage": True, "row_items": {}, "clean_zones": {}, "locked_zones": {},
                 "framing": {**fr, "cols": cols}}
        path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"New canvas -> {path}")


LASH_BASE = ("xfぞ㍉", "抖尖ミ", "jI抖尖ミ", "jI斗劣ミ", "jI斗f‐-ミ", "xf劣ミ", "笊抒ミ", "xf笊ぅトﾐ", "抖劣羔ミ", "抖劣-ミ", "抖宍ミ", "抖劣ミ")
LASH_RUN = re.compile(r"(?:x|r|xf|jI|j|xi)?[抖斗芥笊劣羔尖芯抒妥f‐\-ぞ灯宍ぅトr笏]{1,6}[㍉ミﾐ]")


def lash_library(font) -> list[tuple[str, int, int, list[float]]]:
    """(string, how many diary faces use it, first ink column, eyelid height per column) of every upper lash that ships with the skill."""
    count = dict.fromkeys(LASH_BASE, 2)
    for f in load_faces():
        for row in f["rows"]:
            for _, text, is_eye in row["cl"]:
                for t in LASH_RUN.findall(text) if is_eye and row["dr"] in (-1, 0) else []:
                    if len(t) >= 3:
                        count[t] = count.get(t, 0) + 1
    out = []
    for t, n in count.items():
        hs = lash_heights(lash_line(font, t))
        if not hs:
            continue
        a, b, ys = min(hs), max(hs), []
        for x in range(a, b + 1):
            ys.append(hs.get(x, ys[-1] if ys else 0))
        out.append((t, n, a, ys))
    return out


def fit_eye(library, lid: list[tuple[float, float]], floor: float, shift: float) -> list[tuple]:
    """Best strings for one eyelid: (score, string, x, upper row, iris floor minus the floor a two-line eye has, distance from the lid)."""
    x0, x1 = round(lid[0][0]), round(lid[-1][0])
    ys, k = {}, 0
    for x in range(x0, x1 + 1):
        while k < len(lid) - 2 and x > lid[k + 1][0]:
            k += 1
        (xa, ya), (xb, yb) = lid[k], lid[k + 1]
        ys[x] = ya + (yb - ya) * min(1, max(0, (x - xa) / max(xb - xa, 1e-6))) + shift
    best = {}
    top = math.floor((floor + shift - 32) / LINE_HEIGHT)
    for row in (top, top + 1):
        gap = floor + shift - (LINE_HEIGHT * row + 32)
        if row < 0 or abs(gap) > 7:
            continue
        for text, count, first, hs in library:
            w = len(hs)
            if abs(w - (x1 - x0 + 1)) > 11:
                continue
            for st in range(x0 - 6, x1 - w + 8):
                a, b = max(st, x0), min(st + w, x1 + 1)
                if b - a < 12:
                    continue
                d = [abs(hs[x - st] + LINE_HEIGHT * row - ys[x]) for x in range(a, b, 3)]
                off = sum(d) / len(d)
                score = off + 0.07 * (x1 + 1 - x0 - (b - a)) + 0.04 * (w - (b - a)) + 0.15 * max(0, abs(gap) - 1.5) + 0.25 / math.sqrt(count)
                if text not in best or score < best[text][0]:
                    best[text] = (score, text, st - first, row, gap, off)
    return sorted(best.values())[:3]


def cmd_eyespot(args):
    """Where can both eyes be drawn well? Sweeps turn, size and row position; the overlay sheet decides, not the number."""
    f_hk, _ = load_fonts()
    im = Image.open(args.lineart).convert("RGB")
    try:
        eyes = [([tuple(float(v) for v in p.split(":")) for p in lid.split(",")], tuple(float(v) for v in fl.split(":")))
                for lid, fl in ((args.lid_l, args.floor_l), (args.lid_r, args.floor_r))]
    except ValueError:
        raise SystemExit("--lid-l / --lid-r take 'x:y,x:y,...' left to right along the upper eyelid, --floor-l / --floor-r 'x:y' of the lowest iris point")
    width = max(lid[-1][0] - lid[0][0] for lid, _ in eyes)
    if args.scales:
        lo, hi, step = (float(v) for v in args.scales.split(","))
    else:
        lo, hi, step = 38 / width, 60 / width, 2 / width
    library, found = lash_library(f_hk), []
    for turn in (float(v) for v in args.turns.split(",")):
        s, rows = lo, []
        while s <= hi + 1e-9:
            fr = {"turn": turn, "scale": s, "dx": 0, "dy": 0}
            put = [([frame_point(*p, im.size, fr) for p in lid], frame_point(*fl, im.size, fr)[1]) for lid, fl in eyes]
            for shift in range(0, LINE_HEIGHT, 2):
                fits = [fit_eye(library, lid, floor, shift) for lid, floor in put]
                if all(fits):
                    rows.append((fits[0][0][0] + fits[1][0][0] + 0.03 * abs(turn), turn, s, shift, fits))
            s += step
        rows.sort(key=lambda t: t[0])
        for score, _, s, shift, fits in rows[:2]:
            print(f"turn {turn:+g}  scale {s:.3f}  | " + "  | ".join(
                f"{side} R{q[0][3]} " + " ".join(f"{t[1]}({t[5]:.1f}d)" for t in q) + f" iris floor {q[0][4]:+.0f}d" for side, q in zip(("left", "right"), fits)))
        found += rows[:2]
    if not found:
        raise SystemExit("No place where both eyes fit two lines: check the points, or widen --scales / --turns")
    found.sort(key=lambda t: t[0])
    sheets = []
    for n, (score, turn, s, shift, fits) in enumerate(found[: args.top], 1):
        fr = {"turn": turn, "scale": s, "dx": 0, "dy": shift}
        pts = [frame_point(*p, im.size, fr) for lid, _ in eyes for p in lid]
        x0, x1 = int(min(x for x, _ in pts)) - 18, int(max(x for x, _ in pts)) + 18
        up = min(q[0][3] for q in fits)
        r0, r1 = max(0, up - 1), max(q[0][3] for q in fits) + 2
        area = apply_frame(im, im.size, {**fr, "dx": -x0, "dy": shift - r0 * LINE_HEIGHT}, x1 - x0, r1 - r0 + 1, 4)
        area = Image.blend(area, Image.new("RGB", area.size, "white"), 0.35)
        ink = Image.new("L", (x1 - x0, (r1 - r0 + 1) * LINE_HEIGHT), 255)
        for q in fits:
            ImageDraw.Draw(ink).text((q[0][2] - x0, (q[0][3] - r0) * LINE_HEIGHT + 1), q[0][1], fill=0, font=f_hk)
        area.paste((210, 0, 45), mask=ink.resize(area.size, Image.NEAREST).point(lambda v: 255 if v < 150 else 0))
        draw_ruler(area, (x0, x1, r0, r1), 4)
        ImageDraw.Draw(area).text((40, area.height - 14), f"{n}: turn {turn:+g} scale {s:.3f}", fill=(200, 0, 0))
        sheets.append(area)
        dy = shift + (args.eye_row - up) * LINE_HEIGHT
        print(f"{n}: frame --image <picture> --turn {turn:g} --scale {s:.3f} --dy {dy}   (upper eye row R{args.eye_row}, eyes at x {pts[0][0]:.0f}..{pts[-1][0]:.0f} before --dx)")
    sheet = Image.new("RGB", (max(i.width for i in sheets), sum(i.height + 6 for i in sheets)), (60, 60, 60))
    y = 0
    for i in sheets:
        sheet.paste(i, (0, y))
        y += i.height + 6
    sheet.save(args.out)
    print(f"Saved overlay of the best {len(sheets)} -> {args.out}. The line-art shows the drawn eye, red is the lash: choose by looking, then weight and iris (vocabulary 3.1c)")


def draw_ruler(im: Image.Image, box: tuple[int, int, int, int], k: int):
    """Row lines and numbers, and a tick every 10 dots, on a picture that shows `x0, x1, first row, last row` at `k` pixels a dot."""
    x0, x1, r0, r1 = box
    d = ImageDraw.Draw(im)
    for r in range(r0, r1 + 1):
        y = (r - r0) * LINE_HEIGHT * k
        d.line((0, y, im.width, y), fill=(150, 180, 255))
        d.text((2, y + 1), f"R{r:02d}", fill=(0, 0, 220))
    for x in range((x0 // 10 + 1) * 10, x1, 10):
        d.line(((x - x0) * k, 0, (x - x0) * k, im.height if x % 50 == 0 else 5 * k), fill=(255, 150, 150))
        if x % (20 if k > 2 else 50) == 0:
            d.text(((x - x0) * k + 2, 1), str(x), fill=(200, 0, 0))


def region_panels(font, lines: list[str], picture: Image.Image, box: tuple[int, int, int, int], k: int) -> Image.Image:
    """Source under the AA, the AA alone, and the AA at its real size, side by side. `picture` covers the whole canvas."""
    x0, x1, r0, r1 = box
    w, h, z = x1 - x0, (r1 - r0 + 1) * LINE_HEIGHT, picture.width / picture.info["dots"]
    ink = Image.new("L", (w, h), 255)
    for i, r in enumerate(range(r0, min(r1 + 1, len(lines)))):
        ImageDraw.Draw(ink).text((-x0, i * LINE_HEIGHT + 1), lines[r], fill=0, font=font)
    big = ink.resize((w * k, h * k), Image.NEAREST)
    under = picture.crop((round(x0 * z), round(r0 * LINE_HEIGHT * z), round(x1 * z), round((r1 + 1) * LINE_HEIGHT * z))).resize((w * k, h * k), Image.LANCZOS)
    under = Image.blend(under, Image.new("RGB", under.size, "white"), 0.4)
    under.paste((210, 0, 45), mask=big.point(lambda v: 255 if v < 150 else 0))
    alone = big.convert("RGB")
    draw_ruler(under, box, k)
    out = Image.new("RGB", (w * k * 2 + w + 24, h * k + 12), (205, 205, 205))
    for im, x in ((under, 6), (alone, w * k + 12), (ink.convert("RGB"), 2 * w * k + 18)):
        out.paste(im, (x, 6))
    return out


def canvas_picture(state: dict, base: str) -> Image.Image:
    """The picture that lies under the canvas, remembering how many dots wide it is."""
    ref = (state.get("image") if base == "color" else "") or state.get("lineart") or state.get("image")
    if state.get("eye_box") or state.get("rotate") or state.get("dy"):
        im = prepare_reference_image(ref, rows=state["rows_count"], rotate=state.get("rotate", 0.0), eye_box=state.get("eye_box", ""),
                                     eye_lines=state.get("eye_lines", 2), target_eye_row=state.get("eye_row", -1), dy=state.get("dy", 0))[0].convert("RGB")
        im.info["dots"] = im.width
        return im
    im = Image.open(ref).convert("RGB")
    im.info["dots"] = im.width * state["rows_count"] * LINE_HEIGHT / im.height
    return im


def owner_of(state: dict, row, x: int, tok: str) -> str:
    return next((p for a, t, p in state.get("owner", {}).get(str(row), []) if a == x and t == tok), "")


def cmd_canvas(args):
    f_hk, f_msp = load_fonts()
    cpath = Path(args.file)

    if args.sub == "init":
        state = {
            "image": args.image,
            "lineart": args.lineart,
            "rows_count": args.rows,
            "eye_box": args.eye_box,
            "eye_lines": args.eye_lines,
            "eye_row": args.eye_row,
            "dy": args.dy,
            "rotate": args.rotate,
            "pure_lineart_stage": not args.shaded,
            "row_items": {},
            "clean_zones": {},
            "locked_zones": {},
        }
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Initialized AA canvas ({args.rows} rows, dy={args.dy:+d}px, pure_stage={not args.shaded}) -> {cpath}")
        return

    if not cpath.exists():
        raise FileNotFoundError(f"Canvas file not found: {cpath}")
    state = json.loads(cpath.read_text(encoding="utf-8"))
    state.setdefault("locked_zones", {})
    state.setdefault("clean_zones", {})

    if args.sub == "show":
        r_lo, r_hi = 0, int(state["rows_count"]) - 1
        if args.rows:
            parts = [int(v.strip()) for v in args.rows.split(",")]
            r_lo = parts[0]
            r_hi = parts[1] if len(parts) > 1 else parts[0]
        print(
            f"=== Canvas Summary: {cpath.name} ({state['rows_count']} rows, dy={state.get('dy', 0):+d}px, "
            f"pure_stage={state.get('pure_lineart_stage', True)}) ==="
        )
        for r in range(max(0, r_lo), min(int(state["rows_count"]), r_hi + 1)):
            rk = str(r)
            items = sorted(state.get("row_items", {}).get(rk, []), key=lambda p: p[0])
            locks = state.get("locked_zones", {}).get(rk, [])
            czs = state.get("clean_zones", {}).get(rk, [])
            tags = []
            if locks:
                tags.append("LOCK=" + ",".join(f"{a}..{b}" for a, b in locks))
            if czs:
                tags.append("CLEAN=" + ",".join(f"{a}..{b}" for a, b in czs))
            t_str = f" [{' | '.join(tags)}]" if tags else ""
            tok_str = "  ".join(f"{x}:{tok}({str_width(f_hk, tok)}d{'/' + own if own else ''})"
                                for x, tok in items for own in [owner_of(state, r, x, tok)])
            print(f"R{r:02d}{t_str}: {tok_str}")
        return

    if args.sub == "lock":
        if args.clear:
            state["locked_zones"] = {}
            state["locked_pins"] = {}
            cpath.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Cleared all locked_zones in {cpath.name}")
            return
        added = 0
        if args.rows:
            for rs in args.rows.split(","):
                rs = rs.strip()
                if not rs:
                    continue
                if ".." in rs:
                    a, b = [int(v) for v in rs.split("..")]
                    r_iter = range(a, b + 1)
                else:
                    r_iter = [int(rs)]
                for r_i in r_iter:
                    state["locked_zones"][str(r_i)] = [[0, 9999]]
                    added += 1
        if args.zones:
            # Format: "10..16:195..365,17:230..360"
            for chunk in args.zones.split(","):
                chunk = chunk.strip()
                if not chunk:
                    continue
                r_part, x_part = chunk.split(":")
                x0, x1 = [int(v) for v in x_part.split("..")]
                if ".." in r_part:
                    ra, rb = [int(v) for v in r_part.split("..")]
                    r_iter = range(ra, rb + 1)
                else:
                    r_iter = [int(r_part)]
                for r_i in r_iter:
                    rk = str(r_i)
                    cur_z = state["locked_zones"].setdefault(rk, [])
                    if [x0, x1] not in cur_z:
                        cur_z.append([x0, x1])
                    added += 1
        if args.from_aa:
            approved = Path(args.from_aa).read_text(encoding="utf-8").splitlines()
        else:
            approved, _ = assemble_canvas_rows(f_hk, f_msp, state)
        missing = record_lock_pins(f_hk, state, approved)
        if missing:
            raise ValueError(f"Cannot pin locked tokens: row(s) {missing} of the approved text do not match the canvas (+/-2d)")
        cpath.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Applied {added} lock entry/entries on {cpath.name}: {state['locked_zones']}")
        return

    if args.sub == "audit":
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        ref_path = state.get("lineart") or state.get("image")
        dist_map = None
        nb_W, nb_H = 600, len(lines) * LINE_HEIGHT
        if ref_path and Path(ref_path).exists():
            nb_framed, _ = prepare_reference_image(
                ref_path,
                rows=state["rows_count"],
                rotate=state.get("rotate", 0.0),
                eye_box=state.get("eye_box", ""),
                eye_lines=state.get("eye_lines", 2),
                target_eye_row=state.get("eye_row", -1),
                dy=state.get("dy", 0),
            )
            nb_W, nb_H = nb_framed.size
            dist_map = build_2d_distance_map(nb_framed.convert("L"), ink_thresh=195)

        def token_lineart_med(r_idx: int, gx: int, tok_s: str) -> float:
            if dist_map is None:
                return -1.0
            info = render_token_bitmap(f_hk, tok_s)
            y_base = r_idx * LINE_HEIGHT
            ds = []
            for px_i, py_i in info["pts"]:
                xx = gx + px_i
                yy = y_base + py_i
                if 0 <= xx < nb_W and 0 <= yy < nb_H:
                    ds.append(dist_map[yy][xx])
            if not ds:
                return 99.0
            ds.sort()
            return ds[len(ds) // 2]

        print(f"=== Vernier Dot & Silhouette Audit: {cpath.name} (shifts>=2d: {len(shifts)}) ===")
        prev_bot_list = []  # [(exit_stroke, x0, tok)]
        finding_cnt = 0
        for r in range(int(state["rows_count"])):
            items = sorted(state.get("row_items", {}).get(str(r), []), key=lambda p: p[0])
            cur_bot_list = []
            for tx, tok in items:
                tops, bots = get_token_band_strokes(f_hk, tok)
                for bot in bots:
                    cur_bot_list.append((shift_stroke(bot, tx), tx, tok))
                if r > 0 and tops and prev_bot_list:
                    # Check primary entry of single-stroke / diagonal / vertical tokens
                    if len(tops) == 1:
                        ent = shift_stroke(tops[0], tx)
                        ex, p_tx, p_tok = min(prev_bot_list, key=lambda it: abs(stroke_join_error(it[0], ent)))
                        err = stroke_join_error(ex, ent)
                        if 1.6 <= abs(err) <= 8.5:
                            snap_x = int(round(tx - err))
                            d_cur = token_lineart_med(r, tx, tok)
                            d_snp = token_lineart_med(r, snap_x, tok)
                            verdict = "SAFE-SNAP" if (d_snp <= max(2.2, d_cur + 0.4)) else "SLOPE-MISMATCH"
                            print(
                                f"  R{r-1:02d}->R{r:02d} [{verdict:14s}] {p_tx}:{p_tok!r} (exit={ex['x']:5.1f}) -> "
                                f"{tx}:{tok!r} (ent={ent['x']:5.1f}, off-path={err:+4.1f}px) | "
                                f"0px_x={snap_x:3d} (nb_dist: {d_cur:.1f}px -> {d_snp:.1f}px)"
                            )
                            finding_cnt += 1
            prev_bot_list = cur_bot_list
        print(f"Total 1.6..8.5px row-join findings: {finding_cnt}")
        return

    if args.sub == "set":
        # Accepts JSON patch file (`--patch-json`) containing {"rows": {"12": [[302, ",ｨ斗劣ア"], ...]}, "clean_zones": ...}
        owners = [p.strip() for p in args.part.split(",")]
        parts = [p.partition(":")[0] for p in owners]
        if len(owners) > 1 and not args.whole_row:
            raise SystemExit("Without --whole-row a patch draws one part, e.g. --part hair:bangs")
        for p in parts:
            if p not in PARTS:
                raise SystemExit(f"--part takes {', '.join(PARTS)}")
            why = rules_problem(state, p)
            if why:
                raise SystemExit(f"REFUSED, nothing saved: `{p}` cannot be drawn, {why}.\n  Run: aa_tool.py rules {p} --file {args.file}")
        if set(parts) & {"jaw", "mouth"} and not state.get("eyes"):
            raise SystemExit("REFUSED, nothing saved: jaw and mouth are fitted to the eyes. Run: aa_tool.py face --file "
                             f"{args.file} --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row")
        step_gate(state, parts, args.early.strip(), args.file)
        broken = parse_reasons(args.breaks, "--break")
        reasons, given_now = state.setdefault("new_shapes", {}), set()
        for item in args.new:
            shape, _, why = item.partition("=>")
            if not shape or not why.strip():
                raise SystemExit("--new takes 'cluster=>reason'")
            reasons[shape] = why.strip()
            given_now.add(shape)
        before_lines, _ = assemble_canvas_rows(f_hk, f_msp, state)
        if state["locked_zones"] and "locked_pins" not in state:
            record_lock_pins(f_hk, state, before_lines)  # canvases locked before pins existed
        patch = json.loads(Path(args.patch_json).read_text(encoding="utf-8"))
        updated_rows, replaced = [], []
        for rk, items in patch.get("rows", {}).items():
            r_int = int(rk)
            if not (0 <= r_int < state["rows_count"]):
                raise ValueError(f"Row {r_int} out of range 0..{state['rows_count']-1}")
            given = sorted([[int(round(x)), str(tok)] for x, tok in items], key=lambda p: p[0])
            old_norm = sorted(
                [[int(round(x)), str(tok)] for x, tok in state.get("row_items", {}).get(str(r_int), [])],
                key=lambda p: p[0],
            )
            own = {(x, t): owner_of(state, r_int, x, t) for x, t in old_norm}
            new_norm = given
            if not args.whole_row:  # leave what other parts have drawn in this row
                kept = []
                for x, t in old_norm:
                    hit = next((g for g in given if x < g[0] + str_width(f_hk, g[1]) - 1 and x + str_width(f_hk, t) - 1 > g[0]), None)
                    if own[x, t] == owners[0]:
                        continue
                    if hit and own[x, t]:
                        raise SystemExit(f"REFUSED, nothing saved: R{r_int:02d} {hit[1]!r} at x={hit[0]} lies on {t!r} (x={x}) of `{own[x, t]}`")
                    if hit:
                        replaced.append(f"  R{r_int:02d}: {t!r} at x={x} had no part and is replaced")
                        continue
                    kept.append([x, t])
                new_norm = sorted(kept + given, key=lambda p: p[0])
            # Enforce locked_zones protection unless --force-unlock is explicitly set!
            locks = state.get("locked_zones", {}).get(str(r_int), [])
            if locks and not getattr(args, "force_unlock", False):
                for lx0, lx1 in locks:
                    old_in_lock = [
                        p for p in old_norm
                        if not (p[0] + str_width(f_hk, p[1]) <= lx0 or p[0] >= lx1)
                    ]
                    new_in_lock = [
                        p for p in new_norm
                        if not (p[0] + str_width(f_hk, p[1]) <= lx0 or p[0] >= lx1)
                    ]
                    if old_in_lock != new_in_lock:
                        raise ValueError(
                            f"LOCKED ZONE VIOLATION on R{r_int:02d} x=[{lx0}..{lx1}]!\n"
                            f"  Locked tokens before: {old_in_lock}\n"
                            f"  Attempted tokens now: {new_in_lock}\n"
                            f"  (Preserve locked tokens verbatim or pass --force-unlock if intentionally unlocking.)"
                        )
            # Every cluster drawn now must be built from joins the artist makes, or carry a reason; locked ones were approved.
            # An old reason does not excuse the same shape in a new place.
            excused = given_now | {t for _, t in old_norm if args.whole_row and t in reasons}
            fresh = [t for x, t in given if not any(x < b and x + str_width(f_hk, t) > a for a, b in locks)]
            strange = [(t, unknown_pairs(t)) for t in fresh if t not in excused and unknown_pairs(t)]
            if strange:
                raise SystemExit(f"REFUSED, nothing saved: R{r_int:02d} joins glyphs the artist never joined in {json.loads(PAIR_DATA.read_text(encoding='utf-8'))['works']} works:\n"
                                 + "\n".join(f"  {t!r}: {' '.join(p)}" for t, p in strange)
                                 + "\n  Use a form from `rules`, `parts` or `suggest`; if the shape is really needed, pass --new 'cluster=>reason'.")
            if "jaw" in parts:
                crumbs = [t for t in fresh if CHIN_CRUMBS.search(t) and t not in [o for _, o in old_norm]]
                if crumbs:
                    raise SystemExit(f"REFUSED, nothing saved: R{r_int:02d} {crumbs}: dots and underscores under the chin make it lumpy (SKILL.md 2.2)")
            # Validate every token upfront!
            for x, tok in new_norm:
                if not is_cp932_and_crossfont_safe(f_hk, f_msp, tok):
                    raise ValueError(f"R{r_int:02d} token {tok!r} failed CP932 / cross-font width check!")
            state["row_items"][str(r_int)] = new_norm
            state.setdefault("owner", {})[str(r_int)] = [
                [x, t, p] for x, t in new_norm
                for p in [own.get((x, t), "") if [x, t] not in given else (args.whole_row and own.get((x, t))) or owners[0]] if p]
            updated_rows.append(r_int)
        step_check(f_hk, state, parts, broken)
        print("\n".join(replaced) + "\n" if replaced else "", end="")
        for rk, zones in patch.get("clean_zones", {}).items():
            state["clean_zones"][str(int(rk))] = [[int(a), int(b)] for a, b in zones]
        if "dy" in patch:
            state["dy"] = int(patch["dy"])
        if "pure_lineart_stage" in patch:
            state["pure_lineart_stage"] = bool(patch["pure_lineart_stage"])

        cpath.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        changed = [r for r in range(len(lines)) if r >= len(before_lines) or lines[r] != before_lines[r]]
        print(
            f"Updated {len(updated_rows)} row(s) {sorted(updated_rows)} in {cpath.name} "
            f"(rendered diff on {len(changed)} row(s)) | Alignment shifts (>=2d): {len(shifts)}"
        )
        for cr in changed[:16]:
            b_s = before_lines[cr] if cr < len(before_lines) else ""
            print(f"  R{cr:02d} - : {b_s}")
            print(f"  R{cr:02d} + : {lines[cr]}")
        for sw in shifts[:20]:
            print(f"  [ALIGN-SHIFT] {sw}")
        print_one_dot(f_hk, lines, changed)
        if state.get("eyes") and set(parts) & {"eyes", "jaw", "mouth"}:
            print_face(f_hk, lines, parse_eyes(*state["eyes"]))
        return

    if args.sub == "clear":
        r0, r1, x0, x1 = 0, state["rows_count"] - 1, -999, 99999
        if args.zone:
            r0, r1, x0, x1 = (int(v) for v in re.fullmatch(r"(\d+)\.\.(\d+):(\d+)\.\.(\d+)", args.zone).groups())
        if not args.zone and not args.part:
            raise SystemExit("Give --part, --zone, or both")
        gone = []
        for r in range(r0, r1 + 1):
            left = []
            for x, t in state["row_items"].get(str(r), []):
                own = owner_of(state, r, x, t)
                mine = x >= x0 and x + str_width(f_hk, t) <= x1 and (not args.part or own == args.part or own.startswith(args.part + ":"))
                if mine and any(x < b and x + str_width(f_hk, t) > a for a, b in state["locked_zones"].get(str(r), [])):
                    raise SystemExit(f"REFUSED, nothing saved: R{r:02d} {t!r} at x={x} is locked")
                (gone if mine else left).append([x, t])
            if str(r) in state["row_items"]:
                state["row_items"][str(r)] = left
                state.setdefault("owner", {})[str(r)] = [o for o in state.get("owner", {}).get(str(r), []) if [o[0], o[1]] in left]
        cpath.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Removed {len(gone)} token(s) from {cpath.name}: " + " ".join(t for _, t in gone)[:200])
        return

    if args.sub == "zoom":
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        r0, r1 = [int(v) for v in args.rows.split(",")]
        x0, x1 = [int(v) for v in args.x.split(",")]
        picture, scale, out_p = canvas_picture(state, args.base), args.scale, Path(args.out)
        cx0, cx1, box = x0, x1, (x0, x1, r0, r1)
        sheets = [("now", region_panels(f_hk, lines, picture, box, scale))]
        if args.try_json:  # variants of this region, drawn without touching the canvas
            for name, rows in json.loads(Path(args.try_json).read_text(encoding="utf-8")).items():
                trial = json.loads(json.dumps(state))
                for r, items in rows.items():
                    keep = [[x, t] for x, t in state["row_items"].get(r, []) if x + str_width(f_hk, t) <= x0 or x >= x1]
                    trial["row_items"][r] = sorted(keep + [[int(x), t] for x, t in items], key=lambda p: p[0])
                    odd = [t for _, t in items if unknown_pairs(t)]
                    if odd:
                        print(f"  {name} R{int(r):02d}: {odd} hold joins the artist never made")
                sheets.append((name, region_panels(f_hk, assemble_canvas_rows(f_hk, f_msp, trial)[0], picture, box, scale)))
        out_im = Image.new("RGB", (sheets[0][1].width, sum(i.height + 20 for _, i in sheets)), "white")
        y = 0
        for name, i in sheets:
            ImageDraw.Draw(out_im).text((8, y + 2), name, fill=(200, 0, 0), font=f_hk)
            out_im.paste(i, (0, y + 20))
            y += i.height + 20
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_im.save(str(out_p))

        reg_shifts = [s for s in shifts if any(s.startswith(f"R{r:02d}") for r in range(r0, r1 + 1))]
        print(f"Saved {scale}x region zoom R{r0:02d}..R{r1:02d} x=[{cx0}..{cx1}] -> {out_p} | Region shifts: {len(reg_shifts)}")
        for rs in reg_shifts:
            print(f"  [ALIGN-SHIFT] {rs}")
        return

    if args.sub == "export":
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        out_aa = Path(args.out_aa)
        out_aa.parent.mkdir(parents=True, exist_ok=True)
        out_aa.write_text("\n".join(lines), encoding="utf-8")
        print(f"Exported {len(lines)} rows -> {out_aa} | Alignment shifts (>=2d): {len(shifts)}")
        for sw in shifts[:15]:
            print(f"  [ALIGN-SHIFT] {sw}")
        if not args.out_preview:
            print_one_dot(f_hk, lines)
            print_new_shapes(lines, state.get("new_shapes", {}))
        if state.get("eyes"):
            print_face(f_hk, lines, parse_eyes(*state["eyes"]))
        report, open_ = check_report(f_hk, state)
        rep_path = out_aa.with_suffix(".check.md")
        rep_path.write_text(report, encoding="utf-8")
        print(f"Check list -> {rep_path}: " + ("complete" if not open_ else "NOT FINISHED, say so to the user\n  " + "\n  ".join(open_)))
        if args.out_white:
            white = Image.new("RGB", (max(str_width(f_hk, ln) for ln in lines) + 20, len(lines) * LINE_HEIGHT + 24), (255, 255, 255))
            wd = ImageDraw.Draw(white)
            for idx, ln in enumerate(lines):
                wd.text((10, 12 + idx * LINE_HEIGHT + 1), ln, fill=(0, 0, 0), font=f_hk)
            Path(args.out_white).parent.mkdir(parents=True, exist_ok=True)
            white.save(args.out_white)
            print(f"Saved 1x White Paper -> {args.out_white}")
        if args.out_preview:
            # Delegate to cmd_check for comprehensive report + preview
            chk_ns = argparse.Namespace(
                aa=str(out_aa),
                image=state.get("image") or state.get("lineart") or "",
                lineart=state.get("lineart") or "",
                crop_top=0,
                crop_bottom=0,
                crop_left=0,
                crop_right=0,
                rotate=state.get("rotate", 0.0),
                eye_box=state.get("eye_box", ""),
                eye_lines=state.get("eye_lines", 2),
                eye_row=state.get("eye_row", -1),
                dy=state.get("dy", 0),
                tol=3.0,
                out=args.out_preview,
            )
            cmd_check(chk_ns)


TONE_CHARS = set(".:;iｉ")
PART_ZONES = ("LL", "le", "mid", "re", "RR")


def load_faces() -> list[dict]:
    return json.loads(FACE_DATA.read_text(encoding="utf-8"))["faces"]


def parse_eyes(eye_l: str, eye_r: str) -> dict:
    """`x0,x1,row` of each eye on the canvas (row = its lower row) -> the measures `diary_faces.json` uses."""
    try:
        (l0, l1, lr), (r0, r1, rr) = ([int(v) for v in e.split(",")] for e in (eye_l, eye_r))
    except ValueError:
        raise SystemExit("--eye-l / --eye-r must be 'x0,x1,lower_row', e.g. 206,247,14")
    if not l0 < l1 <= r0 < r1:
        raise SystemExit("--eye-l must lie left of --eye-r")
    return {"le": (l0, l1), "re": (r0, r1), "cx": round((l1 + r0) / 2), "row": max(lr, rr), "gap": r0 - l1, "span": r1 - l0, "stagger": rr - lr}


def rank_faces(eyes: dict, faces: list[dict]) -> list[tuple[float, dict]]:
    """Closest faces first, by eye gap, outer eye span and how far the two eyes are staggered."""
    def dist(f):
        return (abs(f["gap"] - eyes["gap"]) / max(eyes["gap"], 20) + 1.5 * abs(f["span"] - eyes["span"]) / max(eyes["span"], 60)
                + 0.5 * min(2, abs(f["stagger"] - eyes["stagger"])))
    return sorted(((dist(f), f) for f in faces), key=lambda t: t[0])


def collect_parts(font, faces: list[dict]) -> dict:
    """`{(row, zone): {token: [offset, ...]}}`; row +n = below the lower eye row, -n = above the upper one."""
    table = {}
    for f in faces:
        (la, lb), (ra, rb) = f["le"], f["re"]
        for r in f["rows"]:
            row = r["dr"] if r["dr"] >= 1 else r["dr"] - f["top"]
            if r["dr"] < 1 and row >= 0:
                continue  # the eye rows themselves
            near = {}
            for dx, tok, is_eye in r["cl"]:
                if is_eye or set(tok) <= TONE_CHARS:
                    continue
                w = str_width(font, tok)
                c = dx + w / 2
                if dx + w <= la + 2 or c < la - 4:
                    if dx + w >= la - 160 and ("LL" not in near or dx + w > near["LL"][0]):
                        near["LL"] = (dx + w, tok[-4:], dx + w - la)
                elif dx >= rb - 2 or c > rb + 4:
                    if dx <= rb + 160 and ("RR" not in near or dx < near["RR"][0]):
                        near["RR"] = (dx, tok[:4], dx - rb)
                else:
                    zone, off = ("le", dx - la) if c <= lb + 4 else (("re", dx - ra) if c >= ra - 4 else ("mid", c))
                    table.setdefault((row, zone), {}).setdefault(tok if len(tok) <= 8 else tok[:8] + "…", []).append(round(off))
            for zone, (_, tok, off) in near.items():
                table.setdefault((row, zone), {}).setdefault(tok, []).append(round(off))
    return table


def cmd_parts(args):
    f_hk, _ = load_fonts()
    eyes = parse_eyes(args.eye_l, args.eye_r)
    faces = load_faces()
    large = eyes["span"] >= 130
    pool = [f for f in faces if (f["span"] >= 130) == large]
    ranked = rank_faces(eyes, faces)
    top_row = eyes["row"] - 1 - abs(eyes["stagger"])  # upper row of the higher two-line eye
    r0, _, r1 = args.rows.partition("..")
    zones = args.zone.split(",")
    if set(zones) - set(PART_ZONES):
        raise SystemExit(f"--zone takes {', '.join(PART_ZONES)}")
    print(f"Eyes: span={eyes['span']}d gap={eyes['gap']}d stagger={eyes['stagger']:+d} center x={eyes['cx']} | "
          f"{len(pool)} {'large' if large else 'small'} diary faces (candidates only: judge every placement by eye)")
    table = collect_parts(f_hk, pool)
    anchor = {"LL": eyes["le"][0], "le": eyes["le"][0], "mid": eyes["cx"], "re": eyes["re"][0], "RR": eyes["re"][1]}
    for row in range(int(r0), int(r1 or r0) + 1):
        for zone in zones:
            hits = sorted(table.get((row, zone), {}).items(), key=lambda kv: -len(kv[1]))[: args.top]
            if not hits:
                continue
            cells = []
            for tok, offs in hits:
                x = anchor[zone] + sorted(offs)[len(offs) // 2]
                w = str_width(f_hk, tok)
                x -= {"LL": w, "mid": w / 2}.get(zone, 0)
                cells.append(f"{tok} n={len(offs)} x~{round(x)}")
            print(f"  R{(eyes['row'] if row > 0 else top_row) + row:02d} ({row:+d}) {zone:3s}: " + " | ".join(cells))
    print("Most similar faces: " + ", ".join(f"#{f['id']} (span {f['span']}, gap {f['gap']}, stagger {f['stagger']:+d})" for _, f in ranked[:4]))
    if args.sheet:
        cw, up, dn = 300, 5, 8
        ch = (up + dn + 3) * LINE_HEIGHT + 16
        sheet = Image.new("RGB", (cw * 4, ch), "white")
        for i, (_, f) in enumerate(ranked[:4]):
            cell = Image.new("RGB", (cw - 6, ch), "white")
            d = ImageDraw.Draw(cell)
            d.text((2, 0), f"#{f['id']} span {f['span']} gap {f['gap']}", fill=(200, 0, 0))
            for r in f["rows"]:
                y = 16 + (r["dr"] - f["top"] + up) * LINE_HEIGHT
                if 16 <= y <= ch - LINE_HEIGHT:
                    for dx, tok, _ in r["cl"]:
                        d.text((cw // 2 + dx, y + 1), tok, fill=0, font=f_hk)
            sheet.paste(cell, (i * cw, 0))
        sheet.resize((sheet.width * 2, sheet.height * 2), Image.Resampling.NEAREST).save(args.sheet)
        print(f"Saved similar-face sheet -> {args.sheet}")


def flood_region(im: Image.Image, seeds: list[tuple[int, int]], tol: int) -> Image.Image:
    """`L` mask (255 = inside) of the areas connected to `seeds` whose colour stays within `tol` of the seed."""
    im = im.convert("RGB")
    mask = Image.new("L", im.size, 0)
    for xy in seeds:
        if not (0 <= xy[0] < im.width and 0 <= xy[1] < im.height):
            raise SystemExit(f"Seed {xy} lies outside the {im.width}x{im.height} canvas")
        seed = im.getpixel(xy)
        marker = tuple(255 - c if abs(255 - 2 * c) > 60 else (c + 128) % 256 for c in seed)
        filled = im.copy()
        ImageDraw.floodfill(filled, xy, marker, thresh=tol)
        diff = ImageChops.difference(im, filled).split()
        mask = ImageChops.lighter(mask, ImageChops.lighter(ImageChops.lighter(diff[0], diff[1]), diff[2]).point(lambda v: 255 if v else 0))
    return mask


def region_rows(mask: Image.Image, min_len: int = 6, join: int = 6) -> list[list[tuple[int, int]]]:
    """Per 18px row, the X spans that the region covers over at least half of the row height."""
    out = []
    for y in range(0, mask.height, LINE_HEIGHT):
        band = mask.crop((0, y, mask.width, y + LINE_HEIGHT)).resize((mask.width, 1), Image.Resampling.BOX)
        spans = []
        for x, v in enumerate(band.tobytes()):
            if v >= 128:
                if spans and x - spans[-1][1] <= join:
                    spans[-1][1] = x + 1
                else:
                    spans.append([x, x + 1])
        out.append([(a, b) for a, b in spans if b - a >= min_len])
    return out


def cmd_region(args):
    framed, _ = prepare_reference_image(
        args.image, rows=args.rows, crop_top=args.crop_top, crop_bottom=args.crop_bottom, crop_left=args.crop_left,
        crop_right=args.crop_right, rotate=args.rotate, eye_box=args.eye_box, eye_lines=args.eye_lines,
        target_eye_row=args.eye_row, dy=args.dy,
    )
    seeds = [tuple(int(v) for v in s.split(",")) for s in args.seeds.replace(";", " ").split()]
    mask = flood_region(framed, seeds, args.tol)
    print(f"Region from {seeds} (tol {args.tol}) on a {framed.width}x{framed.height} canvas; X spans per row:")
    for r, spans in enumerate(region_rows(mask)):
        if spans:
            print(f"  R{r:02d}: " + "  ".join(f"{a}..{b}" for a, b in spans))
    if args.out:
        rgb = framed.convert("RGB")
        Image.composite(Image.blend(rgb, Image.new("RGB", rgb.size, (0, 120, 255)), 0.5), rgb, mask).save(args.out)
        print(f"Saved region overlay -> {args.out}  (check that it covers the part you meant)")


def cmd_check(args):
    f_hk, f_msp = load_fonts()
    raw = Path(args.aa).read_text(encoding="utf-8")
    lines = raw.splitlines()
    if lines and lines[-1] == "":
        lines.pop()
    lines += [""] * (getattr(args, "total_rows", 0) - len(lines))

    hard_errors = []
    habit_warnings = []

    for idx, ln in enumerate(lines):
        rtag = f"R{idx:02d}"
        if "\\" in ln:
            hard_errors.append(f"{rtag}: Contains backslash '\\' (renders as Yen sign in Japanese AA fonts)")
        if "  " in ln:
            hard_errors.append(f"{rtag}: Contains 2+ consecutive halfwidth spaces '  ' (collapses on HTML boards)")
        for ch in ln:
            cp = ord(ch)
            if cp in UNICODE_FORBIDDEN_SPACES:
                hard_errors.append(f"{rtag}: Forbidden Unicode space U+{cp:04X} ({UNICODE_FORBIDDEN_SPACES[cp]})")
            elif len(ch.encode("cp932", errors="ignore")) == 0:
                hard_errors.append(f"{rtag}: Non-CP932 character {ch!r} (U+{cp:04X}) breaks U-off Shift-JIS boards")

        if f_msp is not None:
            w_hk = str_width(f_hk, ln)
            w_ms = str_width(f_msp, ln)
            if w_hk != w_ms:
                bad_chars = []
                for ch in sorted(set(ln)):
                    d1 = int(round(f_hk.getlength(ch)))
                    d2 = int(round(f_msp.getlength(ch)))
                    if d1 != d2:
                        bad_chars.append(f"'{ch}'(HK={d1},MSP={d2})")
                hard_errors.append(
                    f"{rtag}: Cross-font width mismatch HeadKasen={w_hk}d vs MS PGothic={w_ms}d [{', '.join(bad_chars)}]"
                )

        elif WIDTH_DIFFERS & set(ln):
            hard_errors.append(f"{rtag}: {sorted(WIDTH_DIFFERS & set(ln))} have another width in MS PGothic (not installed here, known from its table)")

        for pat, desc in BEGINNER_TRAPS:
            if re.search(pat, ln):
                habit_warnings.append(f"{rtag}: {desc}")
        if re.search(r"(?:rf|[^r])([rf])\s*$", ln):
            habit_warnings.append(f"{rtag}: Line ends with open 'r'/'f' (ensure fingertips/edges are closed)")

    for idx in range(len(lines) - 1):
        if "ヽ" in lines[idx] and "ヽ" in lines[idx + 1]:
            if "⌒ヽ" not in lines[idx] or "⌒ヽ" not in lines[idx + 1]:
                habit_warnings.append(f"R{idx:02d}->R{idx+1:02d}: Consecutive 'ヽ' across rows (breaks into dots)")

    form_warnings = analyze_form_quality(f_hk, lines)
    links, diag_warnings = analyze_bitmap_continuity(f_hk, lines, warn_threshold=args.tol)

    max_w = max((str_width(f_hk, ln.rstrip(" 　")) for ln in lines), default=400)
    print(f"=== AA Check Report: {args.aa} ===")
    print(f"Rows: {len(lines)} | Max width: {max_w} dots | Aspect (W/H): {max_w / max(len(lines)*LINE_HEIGHT, 1):.2f}")
    print(f"Hard format errors: {len(hard_errors)}")
    for e in hard_errors:
        print(f"  [ERROR] {e}")
    print(f"Habit warnings: {len(habit_warnings)}")
    for w in habit_warnings[:15]:
        print(f"  [HABIT] {w}")
    print(f"Form & proportion warnings: {len(form_warnings)}")
    for fw in form_warnings[:15]:
        print(f"  [FORM] {fw}")

    if links:
        within_2 = sum(1 for k in links if k["abs_err"] <= 2.0)
        within_tol = sum(1 for k in links if 2.0 < k["abs_err"] < args.tol)
        over_tol = len(diag_warnings)
        mean_err = sum(k["abs_err"] for k in links) / len(links)
        pct_ok = (within_2 + within_tol) / len(links) * 100.0
        print(
            f"Bitmap-continuity links: {len(links)} | Mean |err|: {mean_err:.2f}px | "
            f"<=2.0px: {within_2} | 2.0..{args.tol:.1f}px: {within_tol} | "
            f">={args.tol:.1f}px (break): {over_tol} ({pct_ok:.1f}% within tolerance)"
        )
        for dw in sorted(diag_warnings, key=lambda x: -x["abs_err"])[:18]:
            print(
                f"  [DIAG] R{dw['r']:02d}->R{dw['r']+1:02d} x={dw['u_x']:3d}->{dw['l_x']:3d}: "
                f"'{dw['u_tok']}' -> '{dw['l_tok']}' | pixel_err={dw['err']:+.1f}px"
            )

    print_one_dot(f_hk, lines)
    print_new_shapes(lines, {})
    edges = open_right_edges(f_hk, lines)
    if edges:
        print(f"Open right-edge hints (not errors): {len(edges)}")
        for r, x, gap in edges[:12]:
            print(f"  [EDGE] R{r:02d} ends at x={x}, {gap}d short of the rows above and below: close it or leave it on purpose")

    if getattr(args, "lineart", "") and Path(args.lineart).exists():
        nb_framed, _ = prepare_reference_image(
            args.lineart,
            rows=len(lines),
            crop_top=args.crop_top,
            crop_bottom=args.crop_bottom,
            crop_left=args.crop_left,
            crop_right=args.crop_right,
            rotate=args.rotate,
            eye_box=args.eye_box,
            eye_lines=args.eye_lines,
            target_eye_row=args.eye_row,
            dy=getattr(args, "dy", 0),
        )
        if getattr(args, "zone", ""):
            fit = zone_fit(f_hk, lines, nb_framed, args.zone)
            if fit is None:
                print(f"[FIT] {args.zone}: no ink or no line-art there")
            else:
                print(f"[FIT] {args.zone}: median {fit[0]:.1f}d from the line-art | within 3d: {fit[1]:.0%} | beyond 8d: {fit[2]:.0%} "
                      f"(the artist's hands: 64-72% and 2-6%){'  <- the shape has left the source' if fit[2] > 0.10 else ''}")
                ang = zone_angles(f_hk, lines, nb_framed, args.zone)
                if ang:
                    print(f"[ANGLE] {args.zone}: {ang[0]} strokes, median {ang[1]:.0f} degrees off the line under them | more than 12 off: {ang[2]:.0%} "
                          f"(the artist: 10-27%){'  <- strokes cross the source line instead of following it' if ang[0] >= 10 and ang[2] > 0.35 else ''}")
        la_score = score_against_lineart(f_hk, lines, nb_framed)
        if la_score is not None:
            print(
                f"Line-art pixel alignment: {la_score['total_ink']} ink px | "
                f"Mean dist: {la_score['mean_dist']:.2f}px | <=2.5px: {la_score['pct_25']:.1f}% | "
                f"<=4.0px: {la_score['pct_40']:.1f}% | Drifting tokens (>4.0px): {len(la_score['drift_tokens'])}"
            )
            for md, r, cx, tok in la_score["drift_tokens"][:15]:
                print(f"  [DRIFT] R{r:02d} x={cx:3d} {tok!r:14s} -> median_dist={md:.1f}px")

    if args.out:
        ref_framed = None
        if args.image and Path(args.image).exists():
            ref_framed, _ = prepare_reference_image(
                args.image,
                rows=len(lines),
                crop_top=args.crop_top,
                crop_bottom=args.crop_bottom,
                crop_left=args.crop_left,
                crop_right=args.crop_right,
                rotate=args.rotate,
                eye_box=args.eye_box,
                eye_lines=args.eye_lines,
                target_eye_row=args.eye_row,
                dy=getattr(args, "dy", 0),
            )

        W = max(max_w + 30, (ref_framed.size[0] + 24) if ref_framed else 0, 540)
        H = len(lines) * LINE_HEIGHT + 24

        p_white = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        dw_draw = ImageDraw.Draw(p_white)
        for idx, ln in enumerate(lines):
            dw_draw.text((10, 12 + idx * LINE_HEIGHT + 1), ln, fill=(0, 0, 0, 255), font=f_hk)

        p_diag = p_white.copy()
        dd_draw = ImageDraw.Draw(p_diag)
        for dw in diag_warnings:
            cx = int(round(10 + 0.5 * (dw["u_bot"] + dw["l_top"])))
            cy = 12 + (dw["r"] + 1) * LINE_HEIGHT
            dd_draw.ellipse([(cx - 5, cy - 5), (cx + 5, cy + 5)], outline=(230, 30, 30, 220), width=2)

        panels = []
        if ref_framed is not None:
            tw, th = ref_framed.size
            p_trace = Image.new("RGBA", (W, H), (255, 255, 255, 255))
            faint = Image.blend(Image.new("RGBA", (tw, th), (255, 255, 255, 255)), ref_framed, 0.45)
            p_trace.paste(faint, (10, 12))
            dt_draw = ImageDraw.Draw(p_trace)
            for idx, ln in enumerate(lines):
                dt_draw.text((10, 12 + idx * LINE_HEIGHT + 1), ln, fill=(195, 0, 45, 255), font=f_hk)
            panels.append(p_trace.convert("RGB"))

        panels.append(p_white.convert("RGB"))
        if diag_warnings:
            panels.append(p_diag.convert("RGB"))

        gap = 16
        combo = Image.new("RGB", (W * len(panels) + gap * (len(panels) - 1), H), (232, 234, 240))
        for i, p in enumerate(panels):
            combo.paste(p, (i * (W + gap), 0))
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        combo.save(str(out_p))
        print(f"Saved preview ({len(panels)} panel(s)) -> {out_p}")

    if hard_errors:
        sys.exit(1)


def add_framing_args(parser):
    parser.add_argument("--crop-top", type=int, default=0)
    parser.add_argument("--crop-bottom", type=int, default=0)
    parser.add_argument("--crop-left", type=int, default=0)
    parser.add_argument("--crop-right", type=int, default=0)
    parser.add_argument("--rotate", type=float, default=0.0, help="Pre-rotate source image in degrees")
    parser.add_argument("--eye-box", default="", help="Source pixel 'x,y,w,h' of one main eye to anchor zoom & waist crop")
    parser.add_argument("--eye-lines", type=int, choices=[2, 3], default=2, help="Target AA eye height in lines (default: 2)")
    parser.add_argument("--eye-row", type=int, default=-1, help="Optional target upper row index for the eye")
    parser.add_argument("--dy", type=int, default=0, help="Vertical pixel phase shift (-17..+17) to align eyes/mouth/chin to 18px rows")


def main():
    ap = argparse.ArgumentParser(description="Bitmap-Driven East Asian Line-Art AA (MS PGothic & HeadKasen) Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_phs = sub.add_parser("phase", help="Sweep vertical --dy offsets and render zoomed face/eye row-split comparison sheet")
    p_phs.add_argument("--lineart", required=True)
    p_phs.add_argument("--rows", type=int, default=35)
    p_phs.add_argument("--dys", default="-12,-9,-6,-3,0,3,6,9,12", help="Comma-separated dy pixel shifts to compare")
    p_phs.add_argument("--view-rows", default="9,18", help="Row range 'r0,r1' to crop in comparison sheet")
    p_phs.add_argument("--view-x", default="160,410", help="X dot range 'x0,x1' to crop in comparison sheet")
    add_framing_args(p_phs)
    p_phs.add_argument("--out", required=True)
    p_phs.set_defaults(func=cmd_phase)

    p_spt = sub.add_parser("eyespot", help="Turn, size and row position at which both eyelids can be drawn well")
    p_spt.add_argument("--lineart", required=True, help="Line-art, or the picture itself when there is none")
    p_spt.add_argument("--lid-l", required=True, help="Upper eyelid of the screen-left eye, left to right, in picture pixels: 'x:y,x:y,...' (6-10 points)")
    p_spt.add_argument("--floor-l", required=True, help="Lowest point of its iris: 'x:y'")
    p_spt.add_argument("--lid-r", required=True)
    p_spt.add_argument("--floor-r", required=True)
    p_spt.add_argument("--turns", default="-6,-3,0,3,6", help="Degrees, + clockwise. Start with 0; use --turns=-12,... when the first value is negative")
    p_spt.add_argument("--scales", default="", help="'low,high,step' in dots per picture pixel (default: eyes 38 to 60 dots wide)")
    p_spt.add_argument("--eye-row", type=int, default=11, help="Upper row the higher eye should get in the printed `frame` line")
    p_spt.add_argument("--top", type=int, default=4)
    p_spt.add_argument("--out", required=True, help="PNG of the best places, lash over line-art")
    p_spt.set_defaults(func=cmd_eyespot)

    p_frm = sub.add_parser("frame", help="Put the picture on the canvas: colour, line-art and grid at the chosen turn, size and place")
    p_frm.add_argument("--image", required=True)
    p_frm.add_argument("--lineart", default="", help="Line-art of the same picture; drawn out of the colours when missing")
    p_frm.add_argument("--turn", type=float, default=0.0, help="Degrees, + clockwise")
    p_frm.add_argument("--scale", type=float, required=True, help="Dots per picture pixel")
    p_frm.add_argument("--dx", type=float, default=0.0)
    p_frm.add_argument("--dy", type=float, default=0.0)
    p_frm.add_argument("--cols", type=int, default=0, help="Canvas width in dots (default: right edge of the picture)")
    p_frm.add_argument("--rows", type=int, default=0, help="Canvas height in rows (default: bottom of the picture)")
    p_frm.add_argument("--out-dir", required=True)
    p_frm.add_argument("--file", default="", help="Also start this canvas .json on the framed pictures")
    p_frm.set_defaults(func=cmd_frame)

    p_ibx = sub.add_parser("ink-box", help="Inspect true rendered black-ink pixel bounds (ix0..ix1, iy0..iy1) of tokens")
    p_ibx.add_argument("tokens", nargs="+", help="One or more AA tokens/kanji strings to measure")
    p_ibx.add_argument("--ascii", action="store_true", help="Print 18px ASCII bitmap preview of each token")
    p_ibx.set_defaults(func=cmd_ink_box)

    p_lsh = sub.add_parser("lash", help="Angle and height of each joined piece of an eyelash string, compared with an eyelid line")
    p_lsh.add_argument("tokens", nargs="+", help="Upper-lash strings such as 抖尖ミ")
    p_lsh.add_argument("--line", default="", help="Eyelid line on the canvas in dots: 'x:y,x:y,...' (y counted from the canvas top)")
    p_lsh.add_argument("--row", type=int, default=-1, help="Row the string goes into (with --line)")
    p_lsh.add_argument("--out", default="", help="Save an enlarged sheet with the line in red")
    p_lsh.set_defaults(func=cmd_lash)

    p_tlt = sub.add_parser("tilt", help="How many line-art lines land on strong strokes when the picture is turned, per part")
    p_tlt.add_argument("--lineart", required=True)
    p_tlt.add_argument("--box", nargs="*", default=[], help="Parts to judge on their own: 'hair:x0,y0,x1,y1' in image pixels")
    p_tlt.add_argument("--turns", default="-20,-12,-6,0,6,12,20")
    p_tlt.set_defaults(func=cmd_tilt)

    p_str = sub.add_parser("strand", help="Plan hair strands through a few bend points with the diary's stroke joints")
    p_str.add_argument("points", nargs="+", help="One strand each: 'x,row x,row ...' (x in dots, row may be fractional), top to bottom")
    p_str.add_argument("--file", default="", help="Canvas to compare with: strokes that would touch other ink are listed")
    p_str.add_argument("--out-patch", default="", help="Write a patch for `canvas set --patch-json`")
    p_str.set_defaults(func=cmd_strand)

    p_sug = sub.add_parser("suggest", help="Bitmap-match all safe Shift-JIS glyphs/idioms against a line-art cell window")
    p_sug.add_argument("--lineart", required=True)
    p_sug.add_argument("--rows", type=int, default=35)
    p_sug.add_argument("--row", type=int, required=True, help="Target 0-based row index")
    p_sug.add_argument("--x0", type=int, required=True)
    p_sug.add_argument("--x1", type=int, required=True)
    p_sug.add_argument("--top", type=int, default=10)
    add_framing_args(p_sug)
    p_sug.set_defaults(func=cmd_suggest)

    p_grid = sub.add_parser("grid", help="Generate 18px-row Orinrin trace grid on an image (--scale 2 & --dy supported)")
    p_grid.add_argument("--image", required=True)
    p_grid.add_argument("--rows", type=int, default=35)
    p_grid.add_argument("--scale", type=int, choices=[1, 2], default=1)
    add_framing_args(p_grid)
    p_grid.add_argument("--out", required=True)
    p_grid.set_defaults(func=cmd_grid)

    p_trc = sub.add_parser("trace", help="Extract per-row ink vector coordinates & slopes from a black-on-white line-art image")
    p_trc.add_argument("--lineart", required=True)
    p_trc.add_argument("--rows", type=int, default=35)
    add_framing_args(p_trc)
    p_trc.add_argument("--out", default="")
    p_trc.set_defaults(func=cmd_trace)

    p_fit = sub.add_parser("fit-curve", help="Multi-row Viterbi continuous curve fitter ('r0:xt0->xb0,r1:xt1->xb1,...')")
    p_fit.add_argument("--waypoints", required=True, help="Comma-separated 'row:x_top->x_bot' segments across rows")
    p_fit.add_argument("--beam", type=int, default=28, help="Viterbi beam width")
    p_fit.add_argument("--top", type=int, default=3, help="Number of top curve solutions to print")
    p_fit.add_argument("--extra-tokens", default="", help="Optional '|'-separated extra candidate idioms")
    p_fit.set_defaults(func=cmd_fit_curve)

    p_pad = sub.add_parser("pad", help="Solve exact Shift-JIS U-off spacing ('　' 11d + ' ' 5d + '.' 3d)")
    p_pad.add_argument("--dots", type=int, default=24)
    p_pad.add_argument("--range", default="")
    p_pad.add_argument("--max-dots", type=int, default=2)
    p_pad.set_defaults(func=cmd_pad)

    p_cnv = sub.add_parser("canvas", help="Persistent Orinrin-style incremental AA canvas (init / show / lock / audit / set / zoom / export)")
    cnv_sub = p_cnv.add_subparsers(dest="sub", required=True)

    c_init = cnv_sub.add_parser("init")
    c_init.add_argument("--file", required=True)
    c_init.add_argument("--lineart", required=True)
    c_init.add_argument("--image", default="")
    c_init.add_argument("--rows", type=int, default=35)
    c_init.add_argument("--shaded", action="store_true", help="Allow Stage 2 tone dots (default: pure Stage 1 line-art)")
    add_framing_args(c_init)
    c_init.set_defaults(func=cmd_canvas)

    c_show = cnv_sub.add_parser("show", help="Compact 1-line-per-row dump of all rows, locks, and clean_zones")
    c_show.add_argument("--file", required=True)
    c_show.add_argument("--rows", default="", help="Optional 'r0,r1' 0-based row range")
    c_show.set_defaults(func=cmd_canvas)

    c_lock = cnv_sub.add_parser("lock", help="Lock approved rows or 'r0..r1:x0..x1' zones against accidental overwrite")
    c_lock.add_argument("--file", required=True)
    c_lock.add_argument("--rows", default="", help="Full rows to lock, e.g. '11..17' or '12,13'")
    c_lock.add_argument("--zones", default="", help="Region locks, e.g. '10..16:195..365,17:230..360'")
    c_lock.add_argument("--from-aa", default="", help="Approved .txt whose rendered positions the lock must keep (default: current assembly)")
    c_lock.add_argument("--clear", action="store_true", help="Clear all locks")
    c_lock.set_defaults(func=cmd_canvas)

    c_aud = cnv_sub.add_parser("audit", help="Vernier pixel-ink continuity & lineart-distance audit across all rows")
    c_aud.add_argument("--file", required=True)
    c_aud.set_defaults(func=cmd_canvas)

    c_set = cnv_sub.add_parser("set")
    c_set.add_argument("--file", required=True)
    c_set.add_argument("--patch-json", required=True, help="JSON file with {'rows': {'12': [[x, tok], ...]}, 'clean_zones': ...}")
    c_set.add_argument("--part", required=True, help=f"What this patch draws ({', '.join(PARTS)}), with a layer if you like: hair:bangs. In the rows it names, "
                                                     "the patch replaces what this part or layer had and nothing else. Its rules must have been read with `rules`")
    c_set.add_argument("--whole-row", action="store_true", help="Replace the whole rows, whatever part they belong to (--part may then list several)")
    c_set.add_argument("--new", action="append", default=[], help="'cluster=>reason' for a shape the artist never made; kept in the canvas")
    c_set.add_argument("--break", dest="breaks", action="append", default=[], help="'J3=>reason': break a numbered rule on purpose; the user sees it in the check list")
    c_set.add_argument("--early", default="", help="Reason for drawing this part before the ones it depends on; the user sees it in the check list")
    c_set.add_argument("--force-unlock", action="store_true", help="Explicitly allow modifying locked_zones")
    c_set.set_defaults(func=cmd_canvas)

    c_zm = cnv_sub.add_parser("zoom")
    c_zm.add_argument("--file", required=True)
    c_zm.add_argument("--rows", required=True, help="'r0,r1' 0-based inclusive row range to zoom")
    c_zm.add_argument("--x", required=True, help="'x0,x1' dot range to zoom")
    c_zm.add_argument("--scale", type=int, default=3)
    c_zm.add_argument("--base", choices=["lineart", "color"], default="lineart", help="Picture under the AA")
    c_zm.add_argument("--try", dest="try_json", default="", help="JSON {'name': {'15': [[x, tok], ...]}}: draw variants of this region below the current one, without saving")
    c_zm.add_argument("--out", required=True)
    c_zm.set_defaults(func=cmd_canvas)

    c_clr = cnv_sub.add_parser("clear", help="Remove one part, one zone, or one part inside a zone")
    c_clr.add_argument("--file", required=True)
    c_clr.add_argument("--part", default="", help="'hair' takes all its layers, 'hair:bangs' only that one")
    c_clr.add_argument("--zone", default="", help="'r0..r1:x0..x1'")
    c_clr.set_defaults(func=cmd_canvas)

    c_exp = cnv_sub.add_parser("export")
    c_exp.add_argument("--file", required=True)
    c_exp.add_argument("--out-aa", required=True)
    c_exp.add_argument("--out-preview", default="")
    c_exp.add_argument("--out-white", default="", help="Standalone 1x White Paper PNG (no trace overlay, no diagnostics)")
    c_exp.set_defaults(func=cmd_canvas)

    p_rul = sub.add_parser("rules", help="Print what the skill says about one part; with --file, allow `canvas set` to draw it")
    p_rul.add_argument("part", choices=PARTS)
    p_rul.add_argument("--file", default="", help="Canvas to stamp")
    p_rul.add_argument("--sheet", default="", help="PNG of the diary pieces to choose from")
    p_rul.set_defaults(func=cmd_rules)

    stepped = list(steps()["parts"])
    for name, func, text in (("steps", cmd_steps, "Which part comes next and what is still open"), ("report", cmd_report, "The check list that goes with the finished AA"),
                             ("pick", cmd_pick, "Choose the forms of a part before drawing it: chin=4 left=1 right=1"),
                             ("skip", cmd_skip, "The picture has no such part (cropped, covered); needs a reason"),
                             ("done", cmd_done, "Close a part: first call draws a sheet and asks, second call takes the answers"),
                             ("review", cmd_review, "Verdict of someone who did not draw the part")):
        p_stp = sub.add_parser(name, help=text)
        if name not in ("steps", "report"):
            p_stp.add_argument("part", choices=stepped)
        if name == "pick":
            p_stp.add_argument("choice", nargs="+", help="slot=number, 'slot=none=>reason' or 'slot=shape=>reason'")
        p_stp.add_argument("--file", required=True, help="Canvas .json")
        if name == "skip":
            p_stp.add_argument("--why", required=True)
        if name == "done":
            p_stp.add_argument("--answer", action="append", default=[], help="'J8=R17 ＞　 __ 　＜ => what you see'")
        if name == "review":
            p_stp.add_argument("--by", required=True, help="Who looked: 'aa-reviewer', 'another chat', a person")
            p_stp.add_argument("--verdict", action="append", default=[], help="'J8=ok R17 <shape> => what you see' or 'J8=fix R17 <shape> => what to change'; without it, draws the picture and asks")
        if name == "report":
            p_stp.add_argument("--out", default="")
        p_stp.set_defaults(func=func)

    p_fac = sub.add_parser("face", help="Where the nose and mouth belong for these eyes and chin, and what is off")
    p_fac.add_argument("--file", required=True, help="Canvas .json (remembers the eyes) or an AA .txt")
    p_fac.add_argument("--eye-l", default="", help="Screen-left eye: 'x0,x1,lower_row'")
    p_fac.add_argument("--eye-r", default="", help="Screen-right eye: 'x0,x1,lower_row'")
    p_fac.set_defaults(func=cmd_face)

    p_prt = sub.add_parser("parts", help="Glyph clusters the artist's finished faces use around the eyes, as canvas X positions")
    p_prt.add_argument("--eye-l", required=True, help="Screen-left eye on the canvas: 'x0,x1,lower_row'")
    p_prt.add_argument("--eye-r", required=True, help="Screen-right eye on the canvas: 'x0,x1,lower_row'")
    p_prt.add_argument("--rows", default="1..5", help="Rows from the eyes: '1..5' below, use --rows=-3..-1 for above")
    p_prt.add_argument("--zone", default="le,mid,re", help="LL left of eyes, le under left eye, mid between, re under right eye, RR right")
    p_prt.add_argument("--top", type=int, default=6)
    p_prt.add_argument("--sheet", default="", help="PNG of the four most similar faces")
    p_prt.set_defaults(func=cmd_parts)

    p_reg = sub.add_parser("region", help="Per-row X extents of one flat-coloured area of the source image")
    p_reg.add_argument("--image", required=True, help="Coloured source image")
    p_reg.add_argument("--rows", type=int, default=35)
    p_reg.add_argument("--seeds", required=True, help="Canvas points inside the area: 'x,y;x,y'")
    p_reg.add_argument("--tol", type=int, default=60, help="Allowed colour difference from the seed (sum over R, G, B)")
    add_framing_args(p_reg)
    p_reg.add_argument("--out", default="", help="PNG overlay to confirm the area")
    p_reg.set_defaults(func=cmd_region)

    p_chk = sub.add_parser("check", help="Validate format, form, unbiased bitmap continuity, line-art hit rate, and preview")
    p_chk.add_argument("--aa", required=True)
    p_chk.add_argument("--image", default="")
    p_chk.add_argument("--lineart", default="")
    p_chk.add_argument("--zone", default="", help="With --lineart: how far the ink of one part strays and turns away, 'r0..r1:x0..x1'")
    p_chk.add_argument("--total-rows", type=int, default=0, help="Rows the line-art stands for, when the last rows of the AA are empty (the scale depends on it)")
    add_framing_args(p_chk)
    p_chk.add_argument("--tol", type=float, default=3.0)
    p_chk.add_argument("--out", default="")
    p_chk.set_defaults(func=cmd_check)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
