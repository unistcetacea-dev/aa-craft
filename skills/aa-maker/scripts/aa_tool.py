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
 15. `canvas set` refuses a new cluster that joins two glyphs the artist never joined, or one of SELDOM (shapes the artist wants
     only where nothing else fits), unless `--new` gives the reason.
 16. `face`: measures nose, mouth and chin against the eyes, and says where the nose and mouth belong.
 17. `eyetype`: shows both eyes without ruler or glyph and asks what kind of eyes they are; the answer decides what the glyphs of the
     lash row have to do, and with it the sizes that `eyespot` tries. `eyespot`: tries sizes, heights and turns of the picture and shows where the rows cut both eyes;
     `--move` shows one size moved up and down. Eyes are refused on a canvas that was not framed from such a place. `eyeparts`: takes both
     eyes apart on the canvas, lid and iris edge place by place, and lays single glyphs on each.
 18. `frame`: puts the picture on the canvas at that place; draws the line-art out of a colour picture when there is none.
 19. `steps` / `pick` / `done` / `skip` / `review` / `report`: numbered rules (resources/steps.json). A form is chosen before drawing,
     `canvas set` refuses a part that lacks it or breaks a rule, later parts wait, and the check list shows what was skipped.
 20. Each token on the canvas belongs to a part (`--part hair:bangs`): a patch only touches its own part. `canvas zoom`
     shows source, AA and 1x side by side, and `--try` compares variants without saving.
 21. `canvas tidy` moves strokes by 1-2 dots to places that need no width dot, specks that show first, and leaves eyes, jaw and mouth alone. A part that only stepped aside that far stays finished.
 22. Every canvas carries a seal. One that was changed outside this tool is refused until `canvas adopt` puts that on the record.
 23. `check` and `canvas set` print `[JOINT]` (hardly any corners and joints) and `[HABIT]` (one mark leaned on), counted against
     resources/diary_marks.json, and `[CURVE]` (`)` `(` `ノ` where no line turns); `frame` prints `[SIZE]` when the canvas is far larger than the diary makes it for such eyes.
"""

import argparse
from collections import Counter, deque
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import heapq
import itertools
import json
import math
import os
from pathlib import Path
import random
import re
import sys
import time
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from PIL.PngImagePlugin import PngInfo

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
BUNDLED_FONT = SKILL_DIR / "resources" / "HeadKasen-Web.ttf"
FACE_DATA = SKILL_DIR / "resources" / "diary_faces.json"
PAIR_DATA = SKILL_DIR / "resources" / "diary_pairs.json"
LASH_DATA = SKILL_DIR / "resources" / "diary_lashes.json"
MARK_DATA = SKILL_DIR / "resources" / "diary_marks.json"
RULES_DOC = SKILL_DIR / "references" / "rules-by-part.md"  # each rule once, marked with every part it holds for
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

NO_WORK = re.compile(r"[ⅰ-ⅹたやキ∠]|\(:\)|_　-　￣|￣　-　_|,,　　''\^~")  # in none of 309 diary works: `canvas set` refuses them, `check` names them
BEGINNER_TRAPS = [
    (r"[●◉◎★♥♡■□▲▼◆]", "Filled/geometric symbol (avoid for anime eyes; use kanji/kana layering)"),
    (r"[─━]{3,}", "3+ rigid box-drawing horizontals (use '￣', '＿', or '_ - ￣' for organic curves)"),
    (r"│", "Box-drawing vertical '│' (use '|' 4d, 'ｉ' 4d, or 'l' 3d)"),
    (r"╱|╲|╳", "Unicode box-drawing diagonal (breaks Shift-JIS / MS PGothic)"),
    (r"[ⓐ-ⓩⒶ-Ⓩ]", "Circled alphabet (width mismatch between MS PGothic and HeadKasen)"),
    (r"∥", "Parallel symbol '∥' (glyph shape differs across web AA fonts)"),
    (r"[ⅰ-ⅹたやキ∠]|\(:\)", "Reads as a letter or an emoticon, not as a line (in none of 309 diary works)"),
    (r"_　-　￣|￣　-　_|,,　　''\^~", "Line with wide gaps inside: it falls apart into dust (in none of 309 diary works)"),
]

FORM_TRAP_PATTERNS = [
    (r"/=+>|<+=＼|<=>|<=|=>", "Schematic ASCII-arrow prop ('<=', '=>'); sculpt ribbons/bows with r㍉, 〕〔, 厂/┐/┘, ノ, ⌒"),
    (r">r<", "Schematic '>r<' bow/knot symbol (sculpt ribbon loops with r㍉/ノ/乂/⌒/厂)"),
    (r"^ ", "Leading halfwidth space ' ' at column 0 (may collapse on boards; start indented lines with '　' or '.')"),
    (r"(?<=[^.\n])[ 　]\.[ 　]", "Floating mid-air '.' isolated inside spaces (tuck '.' next to a stroke or at column 0)"),
    (r"\.[ 　]+\.", "Two separated '.' inside one blank gap (combine at col-0 or tuck adjacent to stroke)"),
    (r"(?:^|(?<=[ 　]))\.\.(?=[ 　])", "Double period '..' used as a blank adjuster (use one '.' or shift the token 1-2d)"),
    (r"[ 　]〕I", "Unpreceded vertical bracket cliff '〕I' (starts with a 15px vertical wall; precede with '⌒' or '√')"),
]

# Sparse tone such as `. . . .` or `: . : .`: three or more dots at a steady one-blank pitch are shading, not stray dots.
SPARSE_TONE = re.compile(r"(?:[.:]+[ 　]){2,}[.:]+|(?<=[^ 　.:])[.:] [.:](?=[^ 　.:])")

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
            if (prev_c in " 　.:" and next_c in " 　.:") or prev_c in " 　":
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
            "Show more of the picture to the sides or crop at the waist; the size of the eyes stays (`rules eyes`)."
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


BOX_INK = 6  # `│` is 16 dots wide and draws the same line as a `|` that starts 6 dots further right
STEADY_STROKES = {"|": ("|lｉ", -3, 3), "/": ("/", -12, -4), "／": ("／", -22, -13), "＼": ("＼", 12, 22), "√": ("√", -8, 0)}


def stroke_runs(font: ImageFont.FreeTypeFont, lines: list[str], need: int = 4) -> list[tuple[int, list[int]]]:
    """Runs of one repeated stroke over `need`+ rows: (first row, X in every row)."""
    cols, runs = [], []
    for ln in lines:
        x, row = 0, []
        for ch in ln:
            row.append(("|", x + BOX_INK) if ch == "│" else (ch, x))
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
    wobbles, solid = [], stroke_runs(font, lines)
    for k, (r, run) in enumerate(solid + dotted_runs(font, lines)):
        bend = [run[i + 1] - 2 * run[i] + run[i - 1] for i in range(1, len(run) - 1)]
        if k < len(solid):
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
# Rarer handovers, for `strand` only: too few (0.5-4%) to call another place wrong, but the peak stands at the same dot in both
# halves of the 268 works and at least twice above its surroundings. `|` straight into `／` or `＼` is left out: that bend takes `八`.
STROKE_TURN = {
    ("＼", "‘,"): (13, .008), ("＼", "`､"): (15, .011), ("‘,", "＼"): (11, .017),
    ("`､", "|"): (10, .039), ("‘i,", "|"): (10, .038), ("`､", "‘,"): (8, .042), ("八", "‘,"): (12, .010), ("八", "`､"): (14, .007),
}
# Joins only the planner uses: a steep line is a run of `√` (141 works at -4d), a dark edge falling right a run of `V/` (108 works)
STROKE_PLAN = {("√", "√"): (-4, .54), ("|", "√"): (-5, .010), ("√", "|"): (1, .10), ("/", "√"): (-7, .010), ("√", "/"): (-6, .054),
               ("V/", "V/"): (6, .44), ("V/", "|"): (4, .039), ("V/", "＼"): (8, .029), ("＼", "V/"): (17, .005)}
# Strokes that do not join, from the artist: a halfwidth `ﾉ` goes on in `／`, never in `/`. (upper, lower) -> X of the `／` that
# takes the place of the `/`, counted from the `ﾉ`. In the 309 works `ﾉ` runs on into `／` 293 times, usually at -16 to -19.
NO_JOIN = {("ﾉ", "/"): -18, ("/", "ﾉ"): 6}
# Gentle curves: groups that cross 28-59 dots in one row, for hair and cloth that flows sideways. `FLOW_NEXT` = (upper, lower,
# gap between the end of the upper and the start of the lower one, share); measured in the same 268 works. A pair that is not
# listed joins end to end (0). The bands `_ -=ﾆ￣` overlap instead.
FLOW_LEFT = ("_､ ''｀", "､丶｀", "_､＜⌒", "__,,.､vヽ`", ",,. 　　''^｀", "_ -=ﾆ￣", "_ -￣")
# `￣＼` is not among them: it marks the one place where a flat line bends down (KNEE), it is no slope.
FLOW_RIGHT = ("⌒)iｯ｡,", "｀`～､、", "´\"''～　,,", "￣ﾆ=- _")
FLOW_NEXT = [
    ("_､ ''｀", "_､ ''｀", 3, .22), ("_､ ''｀", "／", -3, .14), ("､丶｀", "､丶｀", -2, .16), ("､丶｀", "／", -4, .16),
    ("_､＜⌒", "_､＜⌒", 11, .27), (",,. 　　''^｀", ",,. 　　''^｀", -2, .11), ("_ -=ﾆ￣", "_ -=ﾆ￣", 12, .05),
    ("_ -=ﾆ￣", "／", -1, .16), ("_ -=ﾆ￣", "/", -1, .07), ("／", "､丶｀", 0, .02), ("／", "__,,.､vヽ`", -2, .02),
    ("／", "_､ ''｀", -3, .02), ("／", "_ -=ﾆ￣", 8, .02), ("｀`～､、", "｀`～､、", -10, .11), ("｀`～､、", "＼", -5, .23),
    ("´\"''～　,,", "´\"''～　,,", 0, .11), ("´\"''～　,,", "＼", 0, .25), ("⌒)iｯ｡,", "⌒)iｯ｡,", -6, .40),
    ("￣ﾆ=- _", "￣ﾆ=- _", -14, .11), ("￣ﾆ=- _", "＼", 0, .19), ("＼", "｀`～､、", -1, .02),
    ("_ -￣", "_ -￣", 12, .24), ("_ -￣", "／", -1, .05), ("／", "_ -￣", 7, .02),
]
GENTLE_CURVE = re.compile(r"_[､、] ?''｀|､丶｀|_[､、][＜<]⌒|__,,\.､v|,,\.[ 　]*''\^｀|~''[＜<]_|⌒\)[iｉ][ｯッ]|｀`～､|´\"''～|´\^''[=冖]|_ -=ﾆ￣|￣ﾆ=- ?_|≦⌒|うぅ=")
LOCK_TIP = re.compile("[八人乂彡叭]")
CHEEK_BLUNT = re.compile("[_＿]*彡|乂[_＿]+[ノﾉ]")  # a brush and a bowl: beside the face the diary has them in 8 of 71 faces


def sharp_points(font, tokens: dict) -> int:
    """Locks closed by two strokes that meet in a point: `＼` with `￣` under its foot, or `／` the other way round."""
    def found(r, pattern):
        return [(x + str_width(font, t[:m.start()]), x + str_width(font, t[:m.end()])) for x, t in tokens.get(r, []) for m in re.finditer(pattern, t)]
    count = 0
    for r in tokens:
        flat = found(r + 1, "￣+")
        count += sum(any(a <= x1 + 8 and -10 <= b - x1 <= 38 for a, b in flat) for _, x1 in found(r, "＼[_＿]*"))
        count += sum(any(b >= x0 - 8 and -10 <= x0 - a <= 38 for a, b in flat) for x0, _ in found(r, "[_＿]*／"))
    return count


def blunt_cheeks(font, eyes: dict, tokens: dict) -> list[tuple[int, int, str, str]]:
    """(row, x, cluster, side) of locks that end over the cheek in a brush or a bowl; the source has a point there."""
    zones = {"left": (eyes["le"][0] - 45, eyes["le"][1] + 15), "right": (eyes["re"][0] - 15, eyes["re"][1] + 45)}
    return [(r, x + str_width(font, t[:m.start()]), m[0], side) for r in range(eyes["row"] + 1, eyes["row"] + 6) for x, t in tokens.get(r, [])
            for m in CHEEK_BLUNT.finditer(t) for side, (a, b) in zones.items() if a <= x + str_width(font, t[:m.start()]) <= b]
STROKE_TOKEN = re.compile(r"‘i,|‘,|`､|.")
LIGHT_STROKES = ("‘,", "‘i,", "`､")


def stroke_tokens(font: ImageFont.FreeTypeFont, line: str) -> list[tuple[int, str]]:
    out, x = [], 0
    for tok in STROKE_TOKEN.findall(line):
        out.append((x + BOX_INK, "|") if tok == "│" else (x, tok))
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


CHAIN_TOKEN = re.compile(r"‘i,|‘,|`､|/∧|V/|_ ?-￣|￣-_|_､＜⌒|__ア|[|l│／＼/√′∧V}{ﾉノ]")


@lru_cache(maxsize=None)
def stroke_ends(font: ImageFont.FreeTypeFont, tok: str) -> tuple[float, float]:
    """Where the ink of a stroke enters its row and where it leaves: (mean X of the top ink row, of the bottom one)."""
    ink = render_token_bitmap(font, tok, 150)["pts"]
    ys = [y for _, y in ink]
    top, foot = [[x for x, y in ink if y == e] for e in (min(ys), max(ys))]
    return sum(top) / len(top), sum(foot) / len(foot)


def stroke_chains(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[list[tuple[int, int, str]]]:
    """Lines that run down the rows, whatever glyphs they are made of: [[(row, x, glyph), ...], ...]"""
    rows = []
    for ln in lines:
        at = [0, *itertools.accumulate(str_width(font, ch) for ch in ln)]
        rows.append([(at[m.start()] + BOX_INK, "|") if m.group() == "│" else (at[m.start()], m.group()) for m in CHAIN_TOKEN.finditer(ln)])
    follows, taken = {}, set()
    for r, (upper, lower) in enumerate(zip(rows, rows[1:])):
        near = sorted((abs(z + stroke_ends(font, b)[0] - x - stroke_ends(font, a)[1]) + 2 * (a != b), i, j)
                      for i, (x, a) in enumerate(upper) for j, (z, b) in enumerate(lower))
        for d, i, j in near:
            if d <= 9 + 2 * (upper[i][1] != lower[j][1]) and (r, i) not in follows and (r + 1, j) not in taken:
                follows[r, i] = j
                taken.add((r + 1, j))
    out = []
    for r, row in enumerate(rows):
        for i in range(len(row)):
            if (r, i) not in taken:
                q, k, run = r, i, [(r, *row[i])]
                while (q, k) in follows:
                    q, k = q + 1, follows[q, k]
                    run.append((q, *rows[q][k]))
                out.append(run)
    return out


@lru_cache(maxsize=1)
def slope_groups() -> dict[str, list]:
    """How many dots a group crosses in one row when the artist repeats it row under row: {group: [step, step, works, works that
    repeat it, longest run]}, negative = down to the left. Measured by tests/make_diary_slopes.py."""
    return json.loads(SLOPE_DATA.read_text(encoding="utf-8"))["groups"]


SLOPE_RARE = 8  # works under which a group is marked as hardly ever used


GROUP_LOOK = {"faint": ("‘,", "‘i,", "`､", "｀､", "ﾟ｡", "ﾟ,"), "band": ("_ -￣", "_ -ﾆ￣", "_ -=ﾆ￣", "_ 　-=ﾆ￣", "_ 　 -=ﾆ￣", "_　　-=ﾆ￣", "￣ﾆ=- _", "￣ﾆ=-　 _", "￣ﾆ=-　　_"),
              "bulges up": ("､丶｀", "_､ ''｀", "_､ ''~", "_､＜⌒", "＜⌒", "_､‐^", ".ｨi「⌒", ".ィi「⌒", "⌒>｡", ")>｡", "⌒)ｈ､", "⌒＞", "⌒〕iト", "⌒)iｯ｡,")}


def groups_for(slope: float) -> list[tuple[str, int]]:
    """Groups that make an even line at this many dots per row (negative = down to the left), nearest step first, with their works."""
    fit = [(abs(slope - (v[0] + v[1]) / 2), t, v[2]) for t, v in slope_groups().items() if min(v[:2]) - 1 <= slope <= max(v[:2]) + 1]
    return [(t, n) for _, t, n in sorted(fit)]


# One row of a line that crosses more than 46 dots in it: the tapering band, from 60 dots on with longer ends (6 diary works and more each)
LONG_BANDS = {-1: (("_ -=ﾆ￣", 52), ("_　-=ﾆ￣", 58), ("_　 -=ﾆ￣", 63), ("_　-=ﾆ￣￣", 74), ("_ -=ﾆ￣￣￣", 84), ("＿＿_ -=ﾆ￣￣", 100)), 1: (("￣ﾆ=- _", 52), ("￣ﾆ=-　_", 58), ("￣￣ﾆ=- _", 68), ("￣￣ﾆ=-　_", 74), ("￣￣￣ﾆ=-　_", 90))}


def slope_words(slope: float) -> str:
    if abs(slope) < 1:
        return "| in one column"
    if abs(slope) <= 2.5:
        return "blocks of | in one column, one or two rows of " + ("√ or /" if slope < 0 else "‘, or V/") + " where the line has slipped"
    if abs(slope) > 46:
        near = sorted(LONG_BANDS[-1 if slope < 0 else 1], key=lambda b: abs(b[1] - abs(slope)))[:3]
        return "one band for the whole row: " + "  ·  ".join(f"{t} ({w} wide)" for t, w in near) + ". Shorter pieces do as well when the next row overlaps by about 12 dots"
    look = {t: f" ({k})" for k, ts in GROUP_LOOK.items() for t in ts}
    fit = [(t + look.get(t, ""), n) for t, n in groups_for(slope)]
    often, rare = [t for t, n in fit if n >= SLOPE_RARE][:7], [t for t, n in fit if n < SLOPE_RARE][:3]
    if not often and not rare:
        near = min((v for t, v in slope_groups().items() if v[0] * slope > 0), key=lambda v: min(abs(slope - v[0]), abs(slope - v[1])))
        return f"nothing in the diary (nearest {near[0]:+d} to {near[1]:+d} dots): move a bend point, or split the line with one row of another slope"
    if -6.5 <= slope <= -3:
        often.append("_ and ｀ in turns, one mark a row (faint, for a soft edge)")
    return "  ·  ".join(often) + ("  ; hardly used: " + "  ·  ".join(rare) if rare else "")


GENTLE_RUN = re.compile(r"[_＿\-－‐￣ｰ=ﾆ／＼/～~､丶｀`'\"´^⌒〕iｉトｯ｡,<＜)>＞≧s]+(?: [_＿\-－‐￣=ﾆ'～､|]+)*")
# A flat piece glued to a slash or to another flat piece, one above the other, is a staircase: 1 of 309 diary works each
MADE_STEP = re.compile(r"[_＿]+ ?[／/]|[／/]￣+|￣{2,}[-‐_＿]+|￣[-‐]＿+|[-‐_＿]+￣{2,}|＼ ?[_＿]+|￣{2,}＼")
STAIR_ROWS, STAIR_SLACK = 3, 3


def stairs_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[tuple[int, int, str, int, int]]:
    """
    (first row, x, group, rows, dots per row) where one flat group is repeated row under row at a slope it does not have, so the
    line falls apart into steps. 4 of 309 diary works have such a place.
    """
    rows = []
    for ln in lines:
        mine = [(m.start() + m.group().index(g), g) for m in GENTLE_RUN.finditer(ln) for g in [m.group().strip(" .,")] if len(g) > 1 and re.search("[_＿￣～⌒丶＜=]", g)]
        rows.append([(str_width(font, ln[:i]), g) for i, g in mine])
    used, out = set(), []
    for r, row in enumerate(rows):
        for x, g in row:
            known = slope_groups().get(g)
            if (r, x) in used or not (known or MADE_STEP.fullmatch(g)):
                continue
            wide, q, z, run = str_width(font, g), r, x, []
            while q + 1 < len(rows):
                near = [y for y, h in rows[q + 1] if h == g and 4 < abs(y - z) <= wide + 12
                        and (not run or (y - z) * run[-1] > 0 and abs(y - z - run[-1]) <= max(6, wide // 4))]
                if not near:
                    break
                y = min(near, key=lambda y: abs(y - z))
                run.append(y - z)
                q, z = q + 1, y
                used.add((q, z))
            if len(run) + 1 >= STAIR_ROWS:
                step = sorted(run)[len(run) // 2]
                if not known or not min(known[:2]) - STAIR_SLACK <= step <= max(known[:2]) + STAIR_SLACK:
                    out.append((r, x, g, len(run) + 1, step))
    return out


def stairs_words(r: int, x: int, g: str, n: int, step: int) -> str:
    own = slope_groups().get(g)
    return (f"R{r:02d}-R{r + n - 1:02d} {g!r} from x={x} goes {step:+d} dots a row, " + (f"its own step is {own[0]:+d} to {own[1]:+d}" if own else "a group the artist never repeats")
            + f", so the line breaks into stairs. At this slope: {slope_words(step)}")


# `￣＼` is the knee of a line: flat, then down. In 358 diary works 1,801 lines falling right have one, 38 have two, none has three;
# where the line goes on, the knee stands at its head in 451 of 571. Taken as a slope of its own and stacked, it is a staircase.
KNEE = re.compile(r"￣+＼|＼")
KNEE_LINES = 1  # 2 of 358 works have more than one line with two knees


def knees_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[tuple[int, int, int, list[str]]]:
    """(first row, x, knees, pieces row by row) of every line falling right, made of `＼` and `￣＼`, that bends from flat to steep more than once"""
    rows = [[(str_width(font, ln[:m.start()]), m.group()) for m in KNEE.finditer(ln)] for ln in lines]
    used, out = set(), []
    for r, row in enumerate(rows):
        for x, t in row:
            if (r, x) in used:
                continue
            q, end, run = r, x + str_width(font, t), [t]
            while q + 1 < len(rows):
                near = [(abs(y - end - 1), y, u) for y, u in rows[q + 1] if abs(y - end) <= 8 and (q + 1, y) not in used]
                if not near:
                    break
                _, y, u = min(near)
                q, end = q + 1, y + str_width(font, u)
                used.add((q, y))
                run.append(u)
            if sum(len(u) > 1 for u in run) > 1:
                out.append((r, x, sum(len(u) > 1 for u in run), run))
    return out


def knee_words(r: int, x: int, n: int, run: list[str]) -> str:
    return (f"R{r:02d}-R{r + len(run) - 1:02d} from x={x} {' '.join(run)} goes flat and steep {n} times: `￣＼` is the one place where a flat line bends down, no slope of its own. "
            "Look at the source line again: where it is steep and where shallow (`strand` shows the step of each stretch)")


def upright(tok: str) -> str:
    return "|" if tok == "l" else tok


# A gentle band goes on in the next row: the upper piece and the lower one overlap by 12 dots (820 places in the diary, half of them
# 9 to 15; 36 of 358 works have one outside LAP). With more overlap or none the band falls apart into steps.
LAP, LAP_USUAL = (2, 19), 12
RISE_END, RISE_START = re.compile(r"_[ 　]?(?:[-=ﾆニ‐ 　○()]|(?<=[-=ﾆニ‐])\()*[-=ﾆニ‐]￣+"), re.compile(r"_[ 　]?[-=ﾆニ‐]")
FALL_END, FALL_START = re.compile(r"￣+[-=ﾆニ‐][-=ﾆニ‐ 　]*[_＿]+"), re.compile(r"￣+[-=ﾆニ‐]")


def laps_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[tuple[int, str, int, int]]:
    """(row, piece that goes on, its x, overlap) where a rising or falling band is carried on in the next row with too much overlap or a gap"""
    out = []
    for r in range(1, len(lines)):
        for left, right, end, start in ((r, r - 1, RISE_END, RISE_START), (r - 1, r, FALL_END, FALL_START)):
            begins = [(str_width(font, lines[right][:m.start()]), m.group()) for m in start.finditer(lines[right])]
            for m in end.finditer(lines[left]):
                x = str_width(font, lines[left][:m.start()])
                stop = x + str_width(font, m.group())
                near = [(stop - y, t, y) for y, t in begins if y > x + 4 and -12 <= stop - y <= 45]
                if near:
                    lap, t, y = min(near, key=lambda q: abs(q[0] - LAP_USUAL))
                    if not LAP[0] <= lap <= LAP[1]:
                        out.append((right, t, y, lap))
    return out


TREAD_LEAN = {"|": 0, "√": -4, "/": -8, "／": -18, "‘,": 6, "V/": 6, "/∧": 8, "‘i,": 8, "`､": 11, "＼": 17}
TREAD_ROWS = 8


def tread_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[tuple[int, int, int, str]]:
    """
    (first row, last row, x, blocks) where one line that leans to one side stands up and lies down twice, `| / | /`: every block is
    clean, and the whole still reads as stairs. 18 of 396 diary works have such a place, none has two.
    """
    return [hit for run in stroke_chains(font, lines) for hit in tread_of(run)]


def tread_of(run: list[tuple[int, int, str]]) -> list[tuple[int, int, int, str]]:
    """The first place of one line, [(row, x, glyph), ...], where it stands up and leans twice."""
    blocks = []
    for r, x, t in run if len(run) >= TREAD_ROWS else ():
        if blocks and blocks[-1][0] == upright(t):
            blocks[-1][3] += 1
        elif t != "八":  # it only softens a turn
            blocks.append([upright(t), r, x, 1])
    for i in range(len(blocks) - 3):
        four = blocks[i:i + 4]
        lean = [TREAD_LEAN.get(b[0]) for b in four]
        if None in lean or min(lean) < 0 < max(lean) or min(four[1][3], four[2][3]) < 2:
            continue
        a, b, c = (q - p for p, q in zip(lean, lean[1:]))
        if a * b < 0 and b * c < 0:
            return [(four[0][1], four[3][1] + four[3][3] - 1, four[0][2], " ".join(f"{t}x{n}" for t, _, _, n in four))]
    turns = []  # five blocks in turns, `V/ | ‘, | ‘,`, are stairs also when one of them is a single row (9 of 300 diary works, one place each)
    for t, r, x, n in blocks:
        side = None if t not in TREAD_LEAN else (TREAD_LEAN[t] > 0) - (TREAD_LEAN[t] < 0)
        if side is None or side and any(s == -side for s, *_ in turns):
            turns = []
        if side is None:
            continue
        if turns and bool(turns[-1][0]) == bool(side):
            turns[-1][3] += n
        else:
            turns.append([side, r, x, n, t])
        if len(turns) == 5:
            return [(turns[0][1], r + n - 1, turns[0][2], " ".join(f"{g}x{m}" for *_, m, g in turns))]
    return []


def tread_words(r0: int, r1: int, x: int, blocks: str) -> str:
    return (f"R{r0:02d}-R{r1:02d} from x={x} goes {blocks}: it stands up and leans twice, which reads as stairs. "
            "Turn once and stay there; a lean of 3-5 dots a row all the way is `√` to the left and `/,` to the right, 5-7 to the right `V/` or `‘,`")


def steady_report(font: ImageFont.FreeTypeFont, lines: list[str]) -> dict:
    """
    The habit that makes a line look crumpled.
    `slides` = (row, x, better x) where an upright stroke stands 2+ dots beside the one above it, out of `uprights` such pairs,
    held as (row, x) (the artist's diary: usually 0-7 in 100). `lean` = (first row, last row, X at the top, X at the foot) of
    each run of uprights that slides.
    """
    out = {"slides": [], "uprights": [], "lean": []}
    for run in stroke_chains(font, lines):
        ink = [x + sum(stroke_ends(font, t)) / 2 for _, x, t in run]
        start = slid = None
        for i in range(1, len(run) + 1):
            if i < len(run) and upright(run[i][2]) == upright(run[i - 1][2]) == "|":
                r, x, _ = run[i]
                start = i - 1 if start is None else start
                out["uprights"].append((r, x))
                if abs(ink[i] - ink[i - 1]) > 1:
                    out["slides"].append((r, x, round(x + ink[i - 1] - ink[i])))
                    slid = True
            else:
                if slid:
                    out["lean"].append((run[start][0], run[i - 1][0], round(ink[start]), round(ink[i - 1])))
                start = slid = None
    return {k: sorted(v) for k, v in out.items()}


def broken_joins(font: ImageFont.FreeTypeFont, lines: list[str]) -> list[tuple[int, int, str, str, int]]:
    """
    (row of the lower glyph, its x, upper, lower, X for a `／` in place of the `/`) where one line runs through a pair of NO_JOIN.
    Quiet when the ends lie more than 4 dots apart (6 in a line of four rows and more, which is surely one line), when either stroke goes on in a nearer one, and for `_ﾉ`, which closes a bowl.
    """
    out = []
    for run in stroke_chains(font, lines):
        for (r, x, a), (_, z, b) in zip(run, run[1:]):
            if (a, b) in NO_JOIN and abs(z + stroke_ends(font, b)[0] - x - stroke_ends(font, a)[1]) <= (6 if len(run) >= 4 else 4):
                at = r if a == "ﾉ" else r + 1
                mark = x if a == "ﾉ" else z
                before = next((c for c, cx in zip(lines[at], glyph_starts(font, lines[at])) if cx + str_width(font, c) == mark), "")
                if before not in ("_", "＿"):
                    out.append((r + 1, z, a, b, max(0, mark + NO_JOIN[a, b])))
    return sorted(out)


def flow_steps(font: ImageFont.FreeTypeFont) -> dict:
    """`{(upper, lower): (X offset of the lower group, share)}` for gentle curves, in the form of STROKE_NEXT."""
    def step(a, b, gap):
        return gap - str_width(font, b) if a in FLOW_LEFT or b in FLOW_LEFT else str_width(font, a) + gap
    out = {}
    for side, near in ((FLOW_LEFT, ("／", "/")), (FLOW_RIGHT, ("＼", "`､", "‘i,", "‘,"))):
        for a in side + near:
            for b in side + near:
                if a in side or b in side:
                    out[a, b] = (step(a, b, 0), .004)
    out.update({(a, b): (step(a, b, gap), share) for a, b, gap, share in FLOW_NEXT})
    return out


def smooth_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The same bend points joined by one soft curve, a point every quarter row; it never swings out past a bend point."""
    slope = [(b[0] - a[0]) / (b[1] - a[1]) for a, b in zip(points, points[1:])]
    lean = [slope[0]] + [2 * p * q / (p + q) if p * q > 0 else 0.0 for p, q in zip(slope, slope[1:])] + [slope[-1]]
    out = []
    for (xa, ya), (xb, yb), m, n in zip(points, points[1:], lean, lean[1:]):
        h, k = yb - ya, max(1, round((yb - ya) * 4))
        for i in range(k):
            s = i / k
            out.append((xa * (1 + 2 * s) * (1 - s) ** 2 + h * m * s * (1 - s) ** 2 + xb * s * s * (3 - 2 * s) - h * n * s * s * (1 - s), ya + h * s))
    return out + [points[-1]]


SLACK, TURN = 1.0, 2.5  # how far a row may leave the path for free, and what a change of glyph costs: the closest to 1,016 lines of the artist
BULGE = 5  # `⌒)iｯ｡,` bulges upwards and stands in 17 works: only where nothing straight comes near
ONE_ROW = 1.5  # what a glyph used for one row only costs a planned line: about two dots of distance from the path


STRAND_STROKES = ("|", "√", "/", "／", "＼", "‘,", "`､", "八")


def plan_strand(font: ImageFont.FreeTypeFont, points: list[tuple[float, float]], strokes=STRAND_STROKES, curve: bool = False,
                bands: float = 1.5, slack: float = SLACK, turn_cost: float = TURN):
    """
    Strokes for one long line through a few bend points (x in dots, y in rows): straight between the points (one soft
    curve with `curve`), each row placed where the artist's diary continues the stroke above. It keeps one glyph over several
    rows even when that leaves the path by some dots. Where the line crosses more than 24 dots in a row it takes the
    gentle-curve groups; `bands` is what the tapering ones cost (they draw ribbons and limbs, hardly ever hair). Returns [(row, x, token)].
    """
    def center(tok):
        im = Image.new("L", (80, LINE_HEIGHT), 255)
        ImageDraw.Draw(im).text((4, 1), tok, fill=0, font=font)
        px = im.load()
        xs = [x - 4 for y in range(LINE_HEIGHT) for x in range(80) if px[x, y] < 150]
        return sum(xs) / len(xs)

    def at(y):
        for (xa, ya), (xb, yb) in zip(points, points[1:]):
            if y <= yb:
                break
        return xa + (xb - xa) * (y - ya) / max(yb - ya, 1e-6)

    if len(points) < 2 or any(b[1] <= a[1] for a, b in zip(points, points[1:])):
        raise ValueError("A strand needs two or more points, each lower than the one before")
    if curve:
        points = smooth_points(points)
    top, end = points[0][1], points[-1][1]
    rows = [r for r in range(math.floor(top), math.ceil(end)) if min(end, r + 1) - max(top, r) >= 0.5]
    joints = {**STROKE_NEXT, **STROKE_TURN, **STROKE_PLAN}
    if any(abs(at(r + 1) - at(r)) > 24 for r in rows):
        joints.update(flow_steps(font))
        strokes = tuple(strokes) + FLOW_LEFT + FLOW_RIGHT
    mid = {t: str_width(font, t) / 2 if t in FLOW_LEFT + FLOW_RIGHT else center(t) for t in strokes}
    faint = {"‘,": 1.2, "‘i,": 0.6, "_ -=ﾆ￣": bands, "￣ﾆ=- _": bands, "_ -￣": bands, "⌒)iｯ｡,": BULGE}  # light strokes fade in a long line (lecture 2-37); bands are for ribbons
    best = {}  # (stroke, x, it has just changed to this stroke) -> (cost, plan)
    for i, r in enumerate(rows):
        now = {}
        for t in strokes:
            want, slope = at(r + 0.5) - mid[t], at(r + 1) - at(r)
            lean = joints[t, t][0] if (t, t) in joints else slope  # 八 turns either way
            flows = t in FLOW_LEFT + FLOW_RIGHT
            if flows and (abs(slope) < 20 or slope * lean < 0):
                continue
            for x in range(round(want) - (12 if flows else 9), round(want) + (13 if flows else 10)):
                cost = 0.6 * max(0, abs(x - want) - slack) ** 1.3 + 0.06 * abs(slope - lean) + faint.get(t, 0)
                if i == 0:
                    if t != "八":
                        now[t, x, False] = (cost, [(r, x, t)])
                    continue
                prev = {}
                for (a, z, lone), (c, path) in best.items():
                    if (a, t) not in joints:
                        continue
                    dx, share = joints[a, t]
                    miss = abs(x - z - dx)
                    if miss and a == t == "|":  # an upright stands exactly under the one above; a lean comes from another stroke
                        continue
                    loose = flows or a in FLOW_LEFT + FLOW_RIGHT  # a wide group hides 2-3 dots
                    if miss <= (3 if loose else 1):
                        turn = 0 if a == t else turn_cost - 0.35 * math.log(share) + (ONE_ROW if lone else 0)
                        total, fresh = c + (0.5 if loose else 1.6) * miss + turn, a != t and t != "八"
                        if fresh not in prev or total < prev[fresh][0]:
                            prev[fresh] = (total, path)
                for fresh, (c, path) in prev.items():
                    now[t, x, fresh] = (c + cost, path + [(r, x, t)])
        if not now:
            raise ValueError(f"No stroke joins at row {r}: end this strand above it and restart beside it")
        best = now
    plan = min(best.values(), key=lambda q: q[0])[1] if best else []
    blocks = len(list(itertools.groupby(plan, key=lambda q: q[2] in FLOW_LEFT + FLOW_RIGHT)))  # steep, shallow, steep: a line changes over twice at most
    if (tread_of(plan) or blocks > 3) and turn_cost < 9 * TURN:  # stands and leans in turns: go farther off the path rather than make stairs
        return plan_strand(font, points, strokes, False, bands, slack + 3, turn_cost * 2)
    return plan


LINE_DATA = SKILL_DIR / "resources" / "diary_lines.json"
SLOPE_DATA = SKILL_DIR / "resources" / "diary_slopes.json"
LINE_FAINT = {"‘,": 0.9, "'，": 0.9, "'": 0.9, "‘": 0.9, "’": 0.9, "′": 0.9, ",": 0.9, "‘i,": 0.45, "`､": 0.45,
              "L": 1.0, "┐": 1.0, "┘": 1.0, "┌": 1.0, "└": 1.0, "ﾚ": 1.0}  # faint marks, and corners that stand out in a soft curve


def line_pieces(font, without: dict[str, int] | None = None) -> list[dict]:
    """The diary's contour pieces with their ink. `without` lowers the work counts (tests leave one work out)."""
    out, usual = [], json.loads(LINE_DATA.read_text(encoding="utf-8"))["pieces"]
    for bar in "￣＿":  # a flat line takes as many bars as it is long
        usual.update({bar * n: usual[bar * 2] for n in range(2, 8)})
    for tok, works in usual.items():
        works -= (without or {}).get(tok, 0)
        if works < 2:
            continue
        ink = render_token_bitmap(font, tok, 150)["pts"]
        if len(ink) >= 3:
            xs = [x for x, _ in ink]
            out.append({"tok": tok, "works": works, "ink": ink, "x0": min(xs), "x1": max(xs)})
    return out


def follow_line(im: Image.Image | None, pts: list[tuple[float, float]], reach: int = 6) -> tuple[list[tuple[float, float]], float]:
    """
    Pulls a hand-pointed polyline (dots) onto the darkest path of the line-art within `reach` dots.
    Returns points about one dot apart and the share of them that lie on ink.
    """
    base = []
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        n = max(1, round(math.hypot(xb - xa, yb - ya)))
        nx, ny = -(yb - ya) / n, (xb - xa) / n
        base += [(xa + (xb - xa) * i / n, ya + (yb - ya) * i / n, nx, ny) for i in range(n)]
    base.append((*pts[-1], *base[-1][2:]))
    if im is None:
        return [(x, y) for x, y, _, _ in base], 0.0
    px, (w, h) = im.load(), im.size

    def dark(b, d):
        x, y = round(b[0] + d * b[2]), round(b[1] + d * b[3])
        return px[x, y] / 255 if 0 <= x < w and 0 <= y < h else 1.0

    best, back = {d: dark(base[0], d) + 0.03 * abs(d) for d in range(-reach, reach + 1)}, []
    for b in base[1:]:
        now, frm = {}, {}
        for d in best:
            c, e = min((best[e] + 0.25 * abs(d - e), e) for e in (d - 1, d, d + 1) if e in best)
            now[d], frm[d] = c + dark(b, d) + 0.03 * abs(d), e
        best = now
        back.append(frm)
    ds = [min(best, key=best.get)]
    for frm in reversed(back):
        ds.append(frm[ds[-1]])
    ds.reverse()
    on = sum(min(dark(b, d + k) for k in (-1, 0, 1)) < 0.6 for b, d in zip(base, ds)) / len(base)
    return [(b[0] + d * b[2], b[1] + d * b[3]) for b, d in zip(base, ds)], on


def line_cells(path: list[tuple[float, float]], shortest: int = 5, widest: int = 100) -> list[tuple[int, int, int]]:
    """Cuts a path into stretches that one piece can draw: (row, first index, last index + 1), in path order."""
    runs = []
    for i, (_, y) in enumerate(path):
        r = int(y // LINE_HEIGHT)
        if runs and runs[-1][0] == r:
            runs[-1][2] = i + 1
        else:
            runs.append([r, i, i + 1])
    cells = []
    for r, a, b in runs:
        if b - a < shortest:
            continue
        if cells and cells[-1][0] == r and a - cells[-1][2] < shortest:  # it only grazed the next row
            cells[-1][2] = b
        else:
            cells.append([r, a, b])
    out = []
    for i, (r, a, b) in enumerate(cells):
        if i in (0, len(cells) - 1) and b - a < 9 and len(cells) > 2:
            continue  # a few dots at an open end would only be a speck
        n = max(1, math.ceil(abs(path[b - 1][0] - path[a][0]) / widest))
        out += [(r, a + (b - a) * k // n, a + (b - a) * (k + 1) // n) for k in range(n)]
    return out


def bend_points(marks: list[tuple[float, float]], reach: float = 5.0) -> list[tuple[float, float]]:
    """The few points that keep a line within `reach` dots: what a hand would mark as its bends."""
    if len(marks) < 3:
        return marks
    (xa, ya), (xb, yb) = marks[0], marks[-1]
    far, k = max((abs(x - xa - (xb - xa) * (y - ya) / (yb - ya)), i) for i, (x, y) in enumerate(marks[1:-1], 1))
    return [marks[0], marks[-1]] if far <= reach else bend_points(marks[:k + 1], reach)[:-1] + bend_points(marks[k:], reach)


def steep_strokes(font, path, cells) -> dict[int, tuple[int, str]]:
    """
    Stretches of 4+ rows that cross at most 20 dots a row, drawn as `strand` draws them: {cell number: (x, stroke)}. Pieces picked
    row by row for closeness slide uprights sideways and swap glyphs every row; the artist keeps the glyph and leaves the path a little.
    """
    out, run = {}, []

    def close():
        order = sorted(run, key=lambda k: cells[k][0])
        if len(order) < 4:
            return
        (r0, a0, b0), (r1, a1, b1) = cells[order[0]], cells[order[-1]]
        top, foot = min((path[a0], path[b0 - 1]), key=lambda q: q[1]), max((path[a1], path[b1 - 1]), key=lambda q: q[1])
        mids = [(path[(a + b) // 2][0], r + 0.5) for r, a, b in (cells[k] for k in order[1:-1])]
        try:
            plan = plan_strand(font, bend_points([(top[0], r0), *mids, (foot[0], r1 + 1)]))
        except ValueError:
            return  # no stroke joins there: the pieces draw it
        if len(plan) == len(order):
            out.update({k: (x, t) for k, (_, x, t) in zip(order, plan)})

    for k, (r, a, b) in enumerate(cells):
        steep = abs(path[b - 1][0] - path[a][0]) <= 20
        if run:
            step = r - cells[run[-1]][0]
            if not steep or abs(step) != 1 or (len(run) > 1 and step != cells[run[1]][0] - cells[run[0]][0]):
                close()
                run = []
        if steep:
            run.append(k)
    close()
    return out


def fit_cell(path, cell, pieces, keep: int = 18) -> list[tuple[float, int, str]]:
    """Best (cost, x, piece) for one stretch: ink on the line, line under ink, and how many works use the piece."""
    r, a, b = cell
    top, goal = r * LINE_HEIGHT, path[a:b]
    near = [(x, y - top) for x, y in path[max(0, a - 12):b + 12]]
    lo, hi = min(x for x, _ in goal), max(x for x, _ in goal)
    ox, wide = int(lo) - 26, int(hi - lo) + 53
    far = [[min(8.0, min(math.hypot(x + ox - u, y - v) for u, v in near)) for x in range(wide)] for y in range(LINE_HEIGHT)]
    goal = [(x, y - top) for x, y in goal[:: 2 if len(goal) > 30 else 1]]
    rough = []
    for p in pieces:
        size = p["x1"] - p["x0"]
        if not 0.6 * (hi - lo) - 6 <= size <= 1.25 * (hi - lo) + 10:
            continue
        a0, b0 = sorted((round(lo) - p["x0"], round(hi) - p["x1"]))
        for x in range(a0 - 4, b0 + 5):
            cols = [(x + i - ox, j) for i, j in p["ink"]]
            if x >= 0 and all(0 <= i < wide for i, _ in cols):
                off = [far[j][i] for i, j in cols]
                stray = sum(d > 3.5 for d in off)  # a leg or corner that leaves the line shows more than an even drift
                rough.append((sum(off) / len(off) + min(4, 0.15 * stray) - 0.25 * math.log(p["works"]) + LINE_FAINT.get(p["tok"], 0), x, p))
    rough.sort(key=lambda q: q[0])
    out, seen = [], {}
    for c, x, p in rough[:260]:
        miss = sum(min(8.0, min(math.hypot(u - x - i, v - j) for i, j in p["ink"])) for u, v in goal) / len(goal)
        out.append((c + miss, x, p["tok"]))
    out.sort()
    best = []
    for q in out:
        seen[q[2]] = seen.get(q[2], 0) + 1
        if seen[q[2]] <= (7 if upright(q[2]) == "|" else 3):  # an upright has to be able to stay in its column
            best.append(q)
        if len(best) == keep:
            break
    return best


def fit_line(font, path, pieces, count: int = 3) -> list[list[tuple[int, int, str]]]:
    """
    Up to `count` different ways to draw the path with diary pieces: [[(row, x, piece), ...], ...]. The first draws its steep
    stretches as `strand` does, in blocks of one glyph; the others follow the path more closely with pieces only.
    """
    cells = [c for c in line_cells(path) if c[0] >= 0]
    options = [(c, fit_cell(path, c, pieces)) for c in cells]
    options = [(c, o) for c, o in options if o]
    joints = {**STROKE_NEXT, **STROKE_TURN, **flow_steps(font)}
    steep = steep_strokes(font, path, [c for c, _ in options])
    used, plans = {}, []
    for turn in range(count + bool(steep)):
        if len(plans) == count:
            break
        best = {}
        for k, ((r, a, b), opts) in enumerate(options):
            if turn == 0 and k in steep:
                opts = [(0.0, *steep[k])]
            now = {}
            for i, (c, x, t) in enumerate(opts):
                c += 0.9 * used.get((k, t), 0)
                if not best:
                    now[i] = (c, [(r, x, t)])
                    continue
                prev = []
                for total, plan in best.values():
                    r0, x0, t0 = plan[-1]
                    extra = 0.0
                    if r == r0 + 1 and (t0, t) in NO_JOIN:
                        extra = 9.0
                    elif r == r0 + 1 and upright(t) == upright(t0) == "|":  # an upright stays in its column, whatever the path does
                        extra = 1.5 * abs(x + sum(stroke_ends(font, t)) / 2 - x0 - sum(stroke_ends(font, t0)) / 2)
                    elif r == r0 + 1 and t == t0 and (t, t) in STROKE_NEXT:  # a slash keeps the step it always takes
                        extra = 0.7 * max(0, abs(x - x0 - STROKE_NEXT[t, t][0]) - 1)
                    elif r == r0 + 1 and t == t0 and len(t) == 1:  # any other stroke repeated steps as evenly as the line itself
                        mid = path[(a + b) // 2][0] - path[sum(options[k - 1][0][1:]) // 2][0]
                        extra = 0.35 * abs(x - x0 - mid)
                    elif r == r0 + 1 and (t0, t) in joints:
                        extra = 0.3 * min(4, max(0, abs(x - x0 - joints[t0, t][0]) - 1))
                    if len(t) > 3 and t == t0 and "=ﾆ" not in t and "ﾆ=" not in t:  # the same wide piece again and again reads as barbs; a hat brim is built that way
                        extra += 0.5 if len(plan) < 2 or plan[-2][2] != t else 1.5
                    prev.append((total + extra, plan))
                p, plan = min(prev, key=lambda q: q[0])
                now[i] = (p + c, plan + [(r, x, t)])
            best = now
        if not best:
            break
        plan = min(best.values(), key=lambda q: q[0])[1]
        if plan not in plans:
            plans.append(plan)
        for k, (_, _, t) in enumerate(plan):
            used[k, t] = used.get((k, t), 0) + 1
    return plans


def line_gap(font, path, plan) -> float:
    """Share of the path with no ink of the plan within 4 dots."""
    ink = {}
    for r, x, t in plan:
        for i, j in render_token_bitmap(font, t, 150)["pts"]:
            ink.setdefault((x + i) // 8, []).append((x + i, r * LINE_HEIGHT + j))
    bare = [1 for x, y in path if not any(math.hypot(x - u, y - v) <= 4 for k in (-1, 0, 1) for u, v in ink.get(int(x) // 8 + k, []))]
    return len(bare) / len(path)


def cmd_line(args):
    """Finds diary pieces that lie on long source lines: up to three ways each, a sheet to look at and a patch."""
    f_hk, _ = load_fonts()
    state = load_state(args.file)
    try:
        art = canvas_picture(state, "lineart").convert("L")
    except (OSError, ValueError, SystemExit):
        art = None
    if art is not None:
        art = art.resize((round(art.width * state["rows_count"] * LINE_HEIGHT / art.height), state["rows_count"] * LINE_HEIGHT), Image.LANCZOS)
    pieces, picks = line_pieces(f_hk), args.use.upper().split(",") if args.use else []
    rows, tiles = {}, []
    for n, spec in enumerate(args.points, 1):
        pts = [(float(a), float(b) * LINE_HEIGHT) for a, b in (p.split(",") for p in spec.split())]
        if len(pts) < 2:
            print(f"line {n}: needs two or more points 'x,row'")
            continue
        path, on = follow_line(art, pts)
        plans = fit_line(f_hk, path, pieces)
        print(f"line {n}: {spec}" + (f" | {on:.0%} of it lies on line-art ink" + ("  <- the points may miss the line, look at the sheet" if on < 0.7 else "") if art is not None else ""))
        for name, plan in zip("ABC", plans):
            print(f"  {name}: " + "  ".join(f"R{r:02d} {t}@{x}" for r, x, t in plan) + f"  | bare {line_gap(f_hk, path, plan):.0%}")
        pick = "ABC".find(picks[n - 1]) if n <= len(picks) else 0
        if plans and 0 <= pick < len(plans):
            for r, x, t in plans[pick]:
                rows.setdefault(str(r), []).append([x, t])
        tiles.append((n, path, plans))
    def mine(p):
        return bool(args.part) and (p == args.part or p.startswith(args.part + ":"))

    if args.part:  # the patch replaces the part's rows, so what stays there has to be in it
        spots = {(round(x) // 8, round(y) // 8): [] for _, path, plans in tiles if plans for x, y in path}
        for _, path, plans in tiles:
            for x, y in path if plans else ():
                spots[round(x) // 8, round(y) // 8].append((x, y))

        def on_path(r, x, t):
            ink = [(x + i, r * LINE_HEIGHT + j) for i, j in render_token_bitmap(f_hk, t, 150)["pts"]]
            hit = sum(any(math.hypot(u - a, v - b) <= 8 for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in spots.get((int(u) // 8 + i, int(v) // 8 + j), ())) for u, v in ink)
            return bool(ink) and hit >= 0.6 * len(ink)

        gone = []
        for r, owned in state.get("owner", {}).items():
            r, items = int(r), sorted((x, t) for x, t, p in owned if mine(p))
            old = [[x, t] for x, t in items if not on_path(r, x, t)]
            if len(old) < len(items):
                gone += [f"R{r:02d} {t}@{x}" for x, t in items if [x, t] not in old]
            if len(old) < len(items) or str(r) in rows:
                rows[str(r)] = old + rows.get(str(r), [])
        print(f"taken out of {args.part}: " + ("  ".join(gone) or "nothing"))
    for r, items in rows.items():
        items.sort(key=lambda p: p[0])
        others = [[p[0], p[1]] for p in state["row_items"].get(r, []) if not mine(owner_of(state, r, p[0], p[1]))]
        both = sorted(items + others, key=lambda p: p[0])
        for (xa, ta), (xb, tb) in zip(both, both[1:]):
            if xa + str_width(f_hk, ta) > xb + 1:
                print(f"  [OVERLAP] R{int(r):02d} {ta!r} ends at x={xa + str_width(f_hk, ta)}, {tb!r} starts at x={xb}")
    if args.out_patch:
        Path(args.out_patch).write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Saved", args.out_patch)
    if args.out and tiles:
        strips = []
        for n, path, plans in tiles:
            x0, x1 = int(min(x for x, _ in path)) - 30, int(max(x for x, _ in path)) + 30
            y0, y1 = int(min(y for _, y in path)) - 24, int(max(y for _, y in path)) + 24
            cell = Image.new("RGB", (x1 - x0, y1 - y0), "white")
            if art is not None:
                cell.paste(art.convert("RGB"), (-x0, -y0))
            ImageDraw.Draw(cell).line([(x - x0, y - y0) for x, y in path], fill=(225, 0, 0))
            panels = [(f"line {n}", cell)]
            for name, plan in zip("ABC", plans):
                cell = Image.new("RGB", (x1 - x0, y1 - y0), "white")
                for r, x, t in plan:
                    ImageDraw.Draw(cell).text((x - x0, r * LINE_HEIGHT + 1 - y0), t, fill=0, font=f_hk)
                panels.append((name, cell))
            strip = Image.new("RGB", (sum(c.width + 12 for _, c in panels), y1 - y0 + 24), (225, 225, 225))
            x = 0
            for name, c in panels:
                ImageDraw.Draw(strip).text((x + 4, 4), name, fill=(200, 0, 0))
                strip.paste(c, (x, 20))
                x += c.width + 12
            strips.append(strip)
        sheet = Image.new("RGB", (max(s.width for s in strips), sum(s.height for s in strips)), (225, 225, 225))
        y = 0
        for s in strips:
            sheet.paste(s, (0, y))
            y += s.height
        sheet.save(args.out)
        print("Saved", args.out, "- choose at real size, one letter per line: --use A,C,B")


# Dotted marks: nothing of them is drawn between one row and the next, so the eye has to join them
DOTTED = re.compile("‘i,|[‘’'][,，]|[`｀]､|ﾟ[｡,，]")
DOTTED_STEP = {"‘,": 6, "‘i,": 8, "ﾟ｡": 9, "`､": 11}
FAINT_MOST, PAIR_GAP, PAIRS_MOST = .10, 26, 3  # 161 of 165 diary heads stay under a tenth, and none has more than three such pairs


def faint_share(lines: list[str]) -> float:
    """Share of the dotted marks among all upright and slanted strokes."""
    text = "\n".join(lines)
    faint = len(DOTTED.findall(text))
    strong = sum(text.count(c) for c in "|/／＼√V")
    return faint / (faint + strong) if faint + strong else 0.0


def dotted_pairs(font, rows: dict[int, list]) -> list[tuple[int, int, int]]:
    """(row, x, x) of dotted marks that stand side by side within `PAIR_GAP` dots. `rows` = {row: [(x, token)]}."""
    out = []
    for r, items in sorted(rows.items()):
        at = sorted((x + str_width(font, t[:m.start()]), str_width(font, m.group())) for x, t in items for m in DOTTED.finditer(t))
        out += [(r, round(a), round(b)) for (a, w), (b, _) in zip(at, at[1:]) if 0 < b - a - w <= PAIR_GAP]
    return out


def dotted_runs(font, lines: list[str], need: int = 4) -> list[tuple[int, list[int]]]:
    """Runs of one repeated dotted mark over `need`+ rows, like `stroke_runs`."""
    runs = []
    for mark, step in DOTTED_STEP.items():
        xs, used = [[round(str_width(font, ln[:m.start()])) for m in DOTTED.finditer(ln) if m.group() == mark] for ln in lines], set()
        for r in range(len(xs)):
            for x in xs[r]:
                run, q = [x], r + 1
                while (r, x) not in used and q < len(xs):
                    near = [z for z in xs[q] if abs(z - run[-1] - step) <= 5 and (q, z) not in used]
                    if not near:
                        break
                    run.append(min(near, key=lambda z: abs(z - run[-1] - step)))
                    used.add((q, run[-1]))
                    q += 1
                if len(run) >= need:
                    runs.append((r, run))
    return runs


# One mark as the eye reads it, and the marks that stand where one thing meets another or a band ends
MARK = re.compile(r"_ ?-=ﾆ￣|￣ﾆ=- _|_､ ''｀|~''＜_|｀`～､[､、]|‘i,|‘,|'，|`､|/∧|V/|/,|､丶｀|_､＜⌒|´\^''[=冖][^｀]*｀|''\"ﾟ?~[~￣]*~ﾟ?\"''|[^\s　.:;,_￣＿ー‐\-=ﾆニiｉ]")
JOINT = re.compile(r"[\[\]┌┐┘└｢｣「」L⌒√厂冂乂八人]|/∧")


@lru_cache(maxsize=1)
def diary_marks() -> dict:
    return json.loads(MARK_DATA.read_text(encoding="utf-8"))


def mark_report(lines: list[str]) -> dict:
    """
    `marks` = how many marks the lines hold without shading, `joint` = how many in 100 are corners and joints,
    `habits` = (mark, count, share in 100, the most that 99 of 100 diary works have) for marks used twice as much as in those, 12 times or more.
    """
    text = "\n".join(TONE_FILL.sub(" ", ln) for ln in lines)
    got = Counter(MARK.findall(text))
    # The tool itself writes `l` (3d) for `|` (4d) to save a width dot, so both are one upright here.
    got["|"] += got.pop("l", 0)
    n = sum(got.values())
    if not n:
        return {"marks": 0, "joint": 0.0, "habits": []}
    most = diary_marks()["most"]
    habits = [(t, c, 100 * c / n, most.get(t, 0.0)) for t, c in got.most_common() if c >= 12 and t in most and 100 * c / n > 2 * max(most[t], .5)]
    return {"marks": n, "joint": 100 * len(JOINT.findall(text)) / n, "habits": habits}


@lru_cache(maxsize=None)
def pen_ends(ch: str) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Where the pen touches the top and the bottom of the row in this glyph: every leg by itself, so `八` has two of each."""
    ink = render_token_bitmap(load_fonts()[0], ch, 40)["pts"]
    ys = [y for _, y in ink]
    out = []
    for edge in (min(ys), max(ys)):
        legs = []
        for x in sorted(x for x, y in ink if y == edge):
            if legs and x - legs[-1][-1] <= 2:
                legs[-1].append(x)
            else:
                legs.append([x])
        out.append(tuple(sum(q) / len(q) for q in legs))
    return out[0], out[1]


CURVES_MOST = 2  # 303 of 309 diary works have no more


def placed_glyphs(font, items) -> list[tuple[str, int]]:
    """The glyphs of one row with their X, a blank between tokens that do not touch."""
    out, end = [], 0
    for x, t in sorted(items, key=lambda p: p[0]):
        if x - end > 1:
            out.append((" ", end))
        for ch in t:
            out.append((ch, x))
            x += str_width(font, ch)
        end = x
    return out


def thrown_curves(glyphs: list[list[tuple[str, int]]]) -> list[tuple[int, int, str]]:
    """
    `)` `(` `ノ` put on or beside a straight slanted stroke although nothing turns there: (row, x, glyph).
    In the diary `ノ` stands at the end of a floor (`__ノ`) or under an upright, `)` where `＼` turns back, at a fingertip or as half of a pair.
    """
    out = []
    rows = [[(ch, x, i) for i, (ch, x) in enumerate(row) if ch in "|lｌ/／＼ノﾉ√八V人乂)({}[]┐┘厂└┌L〈〉"] for row in glyphs]
    for r, row in enumerate(rows):
        for ch, x, i in row:
            if ch not in ")(ノ":
                continue
            ln, (head, foot) = "".join(c for c, _ in glyphs[r]), pen_ends(ch)
            before, after = ln[i - 1:i] or " ", ln[i + 1:i + 2] or " "

            def meets(other, end, side):
                near = min(((abs(z + leg - x - end), c) for c, z, _ in (rows[other] if 0 <= other < len(rows) else []) for leg in pen_ends(c)[side]), default=(9, ""))
                return near[1] if near[0] <= 5 else ""

            above = meets(r - 1, head[-1], 1)
            if ch == "ノ":
                thrown = before not in "_＿" and ln[max(0, i - 2):i] != "L/" and (above in ("/", "／", "ノ") or not above and before in "/／|")
            elif ch == ")":
                thrown = above not in tuple("＼八乂|)(") and before not in "⌒_＿(＼,､>＞つ" and after not in ">＞_⌒(" and (above in ("/", "／", "ノ") or before in "/／")
            else:
                thrown = above in ("/", "／") and meets(r + 1, foot[0], 0) in ("/", "／")
            if thrown:
                out.append((r, x, ch))
    return out


TALL, ROW_MOST = 6, 3  # like strokes of that height in one row: of 165 diary heads ten have more, nine of them with tone between the strokes
RAILS = (("|lｌ", 0, 1, 40), ("/", -8, 2, 80), ("＼", 17, 2, 80), ("／", -18, 2, 80))  # marks, step a row, slack, how far the next one may stand


def rails(font, tokens: dict[int, list]) -> list[tuple[str, int, int, int]]:
    """
    The largest row of like strokes beside each other that all run `TALL` rows and more with nothing happening: (mark, first row, x, rows).
    Neighbours only, never a total: a head may have many long lines as long as they do not stand side by side.
    `tokens` = {row: [(x, token)]}.
    """
    glyphs, best = {r: placed_glyphs(font, items) for r, items in tokens.items()}, []
    for marks, step, slack, reach in RAILS:
        at, runs, used = {r: [x for c, x in g if c in marks] for r, g in glyphs.items()}, [], set()
        for r in sorted(at):
            for x in at[r]:
                q, z = r, x
                while (q, z) not in used:
                    used.add((q, z))
                    below = [y for y in at.get(q + 1, []) if abs(y - z - step) <= slack]
                    if not below:
                        break
                    q, z = q + 1, below[0]
                if q - r + 1 >= TALL:
                    runs.append((x - step * r, r, q, x))
        for start in runs:
            group = [start]
            for a in group:
                group += [b for b in runs if b not in group and abs(a[0] - b[0]) <= reach and min(a[2], b[2]) - max(a[1], b[1]) >= 3]
            if len(group) > len(best):
                best = [(marks[0], r, x, q - r + 1) for _, r, q, x in sorted(group)]
    return best


RUN_MARKS, FORK_MARKS = set("|lｌ/／＼√∧V∨"), set("八人乂叭")  # what a strand is drawn with, and what parts or ends it
RUN_ROWS, RUNS_MOST, HANG_MOST = 8, 5, 3  # nineteen of twenty diary heads have no more lines of that length, or ends in the air, than this


def head_strands(font, lines: list[str], last: int, hair=lambda r, x: True) -> tuple[list[tuple], list[tuple]]:
    """
    The lines of the hair down to row `last` (the head, not long hair below it): `long` = (first row, x, rows) of those that run
    `RUN_ROWS` rows and more without a fork, `loose` = (row, x, glyph) where one of two rows and more ends with nothing under or beside its foot.
    """
    rows = [[(c, x) for c, x in placed_glyphs(font, [(0, ln)]) if c not in " 　.:;ｉi・"] for ln in lines[:last + 3]]
    after, before = {}, {}
    for r in range(min(last, len(rows) - 1)):
        near = [(min(abs(x + a - y - b) for a in pen_ends(c)[1] for b in pen_ends(d)[0]), i, j) for i, (c, x) in enumerate(rows[r]) if c in RUN_MARKS | FORK_MARKS
                for j, (d, y) in enumerate(rows[r + 1]) if d in RUN_MARKS | FORK_MARKS and abs(x - y) < 40]
        for d, i, j in sorted(near):
            if d <= 5 and (r + 1, j) not in before and (r, i) not in after:
                after[r, i], before[r + 1, j] = j, i
    long, loose = [], []
    for r, row in enumerate(rows[:last + 1]):
        for i, (c, x) in enumerate(row):
            if c not in RUN_MARKS or not hair(r, x) or (r, i) in before and rows[r - 1][before[r, i]][0] in RUN_MARKS:
                continue
            q, k, n = r, i, 1
            while (q, k) in after and rows[q + 1][after[q, k]][0] in RUN_MARKS:
                q, k, n = q + 1, after[q, k], n + 1
            if n >= RUN_ROWS:
                long.append((r, x, n))
            c, x = rows[q][k]
            if n < 2 or q < 3 or q >= last or (q, k) in after:
                continue
            foot, step = x + sum(pen_ends(c)[1]) / len(pen_ends(c)[1]), STROKE_NEXT.get((c, c), (0,))[0]
            spans = [[(y, y + str_width(font, d)) for j, (d, y) in enumerate(rows[p]) if (p, j) != (q, k)] if p < len(rows) else [] for p in (q, q + 1, q + 2)]
            if not (any(a <= foot <= b or min(abs(a + 2 - foot), abs(b - 2 - foot)) <= 12 for a, b in spans[0]) or any(a - 6 <= foot + step / 2 <= b + 6 for a, b in spans[1])
                    or any(a - 12 <= foot + step * 1.5 <= b + 12 for a, b in spans[2])):
                loose.append((q, x, c))
    return long, loose


def strand_hints(font, state: dict, lines: list[str]) -> list[str]:
    """`[RUN]` and `[HANG]` for the hair of a canvas, as long as it is line-art."""
    if not state.get("eyes") or tone_begun(state):
        return []
    own = {r: [(x - 2, x + str_width(font, t) + 2) for x, t in v] for r, v in part_tokens(state, "hair").items()}
    long, loose = head_strands(font, lines, parse_eyes(*state["eyes"])["row"] + 8, lambda r, x: any(a <= x < b for a, b in own.get(r, [])))
    out = []
    if len(long) > RUNS_MOST:
        out.append(f"[RUN] {len(long)} lines run {RUN_ROWS} rows and more without a fork: " + ", ".join(f"R{r:02d} x={x} ({n} rows)" for r, x, n in long)
                   + f". A head has 0-2, one in twenty more than {RUNS_MOST}: the hair is not divided. The outline may stay; fork the others with 八, or stop them and start the next line one row earlier, 8-16 dots aside")
    if len(loose) > HANG_MOST:
        out.append(f"[HANG] {', '.join(f'R{r:02d} {c} x={x}' for r, x, c in loose)}: the line ends with nothing under or beside its foot, like a thread hung on the head (usually 0-2 in a head). "
                   "Let it meet a second line in one point, fork it, rest it on a strand, brow or ear, or leave it out")
    return out


BOX_REACH = 6  # an upright of the hair this close beside the lash; on both sides of the face in 3 of 29 diary faces with level two-row eyes


def boxed_eyes(font, state: dict) -> list[str]:
    """Two-row eyes that stand between two uprights of the hair like in a frame."""
    if not state.get("eyes") or not all(state["eyes"]):
        return []
    hair, found = part_tokens(state, "hair"), []
    for side, eye in zip(("left", "right"), state["eyes"]):
        x0, x1, low = (int(v) for v in eye.split(","))
        near = [(gap, r, x) for r in (low - 1, low) for x, t in hair.get(r, []) if t in ("|", "l", "│") and -3 <= (gap := x0 - x - str_width(font, t) if side == "left" else x - x1) <= BOX_REACH]
        if near and x1 - x0 < FACE_BIG_EYE:
            found.append((side, *min(near)))
    if len(found) < 2:
        return []
    return ["[BOX] " + " and ".join(f"R{r:02d} x={x} stands {gap}d beside the {side} eye" for side, gap, r, x in found) + ": both eyes are shut in as in a frame (3 of 29 diary faces with two-row eyes). "
            "Where the source has more room, end one of the lines a row above the lash, or give it 8 dots of white"]


def mark_hints(lines: list[str]) -> list[str]:
    rep, low = mark_report(lines), diary_marks()["joint"]
    out = []
    if rep["marks"] >= 80 and rep["joint"] < low["5"]:
        out.append(f"[JOINT] {rep['joint']:.1f} corner and joint marks in 100 (artist's diary: middle {low['50']}, under {low['5']} in one work of twenty). "
                   "Lines alone look like a wire frame: see `rules ornament` for where straps, collars, hems and ornaments meet. Add one only where two things really meet")
    for t, c, share, most in rep["habits"]:
        out.append(f"[HABIT] {t!r} stands {c} times, {share:.0f} in 100 marks; 99 of 100 diary works stay under {most:.0f}. Look at each of these lines again on the source")
    curves = thrown_curves([placed_glyphs(load_fonts()[0], [(0, ln)]) for ln in lines])
    if len(curves) > CURVES_MOST:
        out.append(f"[CURVE] {', '.join(f'R{r:02d} {c} x={x}' for r, x, c in curves)}: a curved mark beside a straight slanted stroke, where no line turns. "
                   "220 of 309 diary works have none, only 6 have more than two. Look at the source there and draw the slope it has; another curved mark is no repair")
    return out


def hard_turns(font, lines: list[str], long: int = 3) -> list[tuple[int, int, int]]:
    """(row of the first `/`, its x, rows of the upright) where a long `|` breaks straight into a long `/`. The diary does it on hard edges; a soft curve turns with 八."""
    rows = [{x: "|" if c == "l" else c for c, x in placed_glyphs(font, [(0, ln)]) if c in "|l/"} for ln in lines]

    def run(r, x, ch, step, way):
        n = 0
        while 0 <= r < len(rows) and (hit := next((x + d for d in (0, 1, -1, 2, -2) if rows[r].get(x + d) == ch), None)) is not None:
            n, x, r = n + 1, hit + step, r + way
        return n
    return [(r + 1, y, up) for r in range(len(rows) - 1) for x, c in rows[r].items() if c == "|" and (up := run(r, x, "|", 0, -1)) >= long
            for y, d in rows[r + 1].items() if d == "/" and -12 <= y - x <= -3 and run(r + 1, y, "/", -8, 1) >= long]


def eye_room(state: dict) -> tuple[float, float]:
    """Both eyes together as a share of the canvas width, and canvas rows for every 100 dots of them. Zeros without a spot."""
    eyes = spot_points(state)
    if not eyes:
        return 0.0, 0.0
    span = eyes[1]["lid"][-1][0] - eyes[0]["lid"][0][0]
    return span / state["framing"]["cols"], 100 * state["rows_count"] / span


def print_one_dot(font: ImageFont.FreeTypeFont, lines: list[str], rows=None):
    rep = one_dot_report(font, lines)
    hits = [w for w in rep["wobbles"] if rows is None or any(abs(w[0] - r) <= 1 for r in rows)]
    joints, steady = joint_report(font, lines), steady_report(font, lines)
    if rows is None:
        even = f"{rep['within1']:.0f}% of {rep['pairs']} steps even within 1 dot (artist 87%)" if rep["pairs"] else "no stroke repeats over 4+ rows, nothing to judge"
        print(f"1-dot line: {even} | wobbles: {len(hits)}")
        runs = [len(xs) for _, xs in stroke_runs(font, lines)]
        print(f"Long strokes (4+ rows): {len(runs)}, longest {max(runs, default=0)} rows (artist's diary: usually 9-16, longest 6-10)")
        print(f"Faint strokes: {faint_share(lines):.0%} of slanted and upright strokes (artist's diary: usually 1-5%)")
        print(f"Joints between strokes: {joints['within1']:.0f}% of {joints['joints']} within 1 dot of the diary's place (artist 61%)")
        ups = 100 * len(steady["slides"]) / max(1, len(steady["uprights"]))
        print(f"Upright strokes that slide 2+ dots under the one above: {len(steady['slides'])} of {len(steady['uprights'])}, {ups:.0f}% (artist's diary: usually 0-7%)")
        text = "\n".join(lines)
        dots = re.findall(r"(?:^|(?<=[ 　]))([.:])[|l]", text, re.M)
        print(f"Forks and closed ends (八 人 乂 彡): {len(LOCK_TIP.findall(text))} (artist's diary: usually 8-17, under 3 in 3% of works)")
        print(f"Gentle curves (_､ ''｀ ､丶｀ ｀`～､、 ´^''=): {len(GENTLE_CURVE.findall(text))} (artist's diary: usually 6-15)")
        marks = mark_report(lines)
        print(f"Corner and joint marks ([ ] ┌ ┐ L √ 八 ...): {marks['joint']:.1f} in 100 marks (artist's diary: usually 9-15)")
        for hint in mark_hints(lines):
            print("  " + hint)
        if dots:
            print(f"Width dot in front of an upright stroke: `:` in {dots.count(':')} of {len(dots)} places (artist 89%; a `.` there leaves a speck)")
    for r, x, better in hits:
        ch = next((c for c, cx in zip(lines[r], glyph_starts(font, lines[r])) if cx == x), "│")
        print(f"  [1DOT] R{r:02d} {ch!r} x={x} jumps out of its line: move to x={better} ({better - x:+d}d)")
    for hit in stairs_report(font, lines):
        if rows is None or any(hit[0] <= r < hit[0] + hit[3] for r in rows):
            print("  [STAIRS] " + stairs_words(*hit))
    for hit in knees_report(font, lines):
        if rows is None or any(hit[0] <= r < hit[0] + len(hit[3]) for r in rows):
            print("  [STAIRS] " + knee_words(*hit))
    for hit in tread_report(font, lines):
        if rows is None or any(hit[0] <= r <= hit[1] for r in rows):
            print("  [STAIRS] " + tread_words(*hit))
    for r, t, x, lap in laps_report(font, lines):
        if rows is None or any(abs(r - q) <= 1 for q in rows):
            print(f"  [LAP] R{r:02d} x={x} {t!r} carries a band on with " + (f"{lap} dots of overlap" if lap > 0 else f"a gap of {-lap} dots")
                  + f", so it looks like a step: keep the pieces and slide one until they overlap by about {LAP_USUAL}")
    for r0, r1, x0, x1 in steady["lean"]:
        if rows is None or any(r0 <= r <= r1 for r in rows):
            fix = "put them in one column" if abs(x1 - x0) <= 3 else f"draw the lean in two blocks, `{'＼ | | |' if x1 > x0 else '/ / / | |'}`, not in turns: strand \"{x0},{r0} {x1},{r1 + 1}\""
            print(f"  [SLIDE] R{r0:02d}-R{r1:02d} `|` drifts sideways, x={x0} to {x1}: {fix}")
    same = {}
    for r, x, a, b, better in joints["off"]:
        if rows is None or r in rows or r - 1 in rows:
            same.setdefault((a, b), []).append(f"R{r:02d} x={x} ({better - x:+d}d)")
    for (a, b), at in same.items():
        print(f"  [JOIN] {b!r} under {a!r}, off the diary's place: {', '.join(at)}")
    if same:
        print("         (these are hints: skip those that are not one line)")
    for r, x, a, b, better in broken_joins(font, lines):
        if rows is None or r in rows or r - 1 in rows:
            print(f"  [JOIN] R{r:02d} {b!r} x={x} under {a!r}: halfwidth `ﾉ` does not join `/`, its partner is `／`. "
                  f"Put `／` at x={better} in R{r if a == 'ﾉ' else r - 1:02d} instead of the `/`. Skip only if they are not one line")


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
        for m in TONE_FILL.finditer(ln):  # shading has no line under it
            dr_aa.rectangle((str_width(font, ln[:m.start()]), idx * LINE_HEIGHT, str_width(font, ln[:m.end()].rstrip(" ")) - 1, (idx + 1) * LINE_HEIGHT - 1), fill=255)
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


def lash_upper(font, text: str) -> dict[int, float]:
    """The upper edge of a lash string, column by column: the outer points a ball rolling over it would touch (dots, heads of uprights, ends of strokes), and what runs between them."""
    tops, x, ball = {}, 0, 22
    for ch in text:
        for a, b in render_token_bitmap(font, ch)["pts"]:
            tops[x + a] = min(b, tops.get(x + a, 99))
        x += str_width(font, ch)
    if not tops:
        return {}
    dip = [ball - math.sqrt(ball * ball - k * k) for k in range(ball + 1)]
    rest = {c: min(tops[x] + dip[abs(x - c)] for x in tops if abs(x - c) <= ball) for c in range(min(tops) - ball, max(tops) + ball + 1) if any(abs(x - c) <= ball for x in tops)}
    return {x: max(rest[c] - dip[abs(x - c)] for c in range(x - ball, x + ball + 1) if c in rest) for x in range(min(tops), max(tops) + 1)}


def outer_heights(font, ch: str) -> tuple[int, int, int] | None:
    """How high the outer points of one glyph stand, in dots below the top of the row: at its left end, at its peak, at its right end."""
    pts = render_token_bitmap(font, ch)["pts"]
    if not pts:
        return None
    a, b = min(x for x, _ in pts), max(x for x, _ in pts)
    return tuple(min(y for x, y in pts if lo <= x <= hi) for lo, hi in ((a, a + 2), (a, b), (b - 2, b)))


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
        print("   upper edge  " + "  ".join(f"{ch} {h[0]}>{h[1]}>{h[2]}" for ch in tok for h in [outer_heights(f_hk, ch)] if h))
        z, im = 6, Image.new("RGB", (str_width(f_hk, tok), LINE_HEIGHT), "white")
        ImageDraw.Draw(im).text((0, 1), tok, fill=(150, 150, 150), font=f_hk)
        for x, y in lash_line(f_hk, tok):
            im.putpixel((x, y), (225, 0, 0))
        for x, y in lash_upper(f_hk, tok).items():  # where the ball touches ink
            if im.getpixel((x, round(y)))[1] < 200:
                im.putpixel((x, round(y)), (0, 70, 230))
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
    """
    Plans one or more lines through bend points and writes them as a patch; with a canvas, warns where they touch other ink.
    First it says for every stretch how many dots it crosses in a row and which groups have that step.
    """
    f_hk, _ = load_fonts()
    old = load_state(args.file)["row_items"] if args.file else {}
    rows, failed, plans = {}, 0, []
    for spec in args.points:
        try:
            pts = [tuple(float(v) for v in p.split(",")) for p in spec.split()]
            strokes = tuple("V/" if t == "‘," and args.dark else t for t in STRAND_STROKES if not (args.solid and DOTTED.fullmatch(t)))
            plan = plan_strand(f_hk, pts, strokes, curve=args.curve, bands=1.5 if args.part.partition(":")[0] == "hair" else 0.0)
        except ValueError as e:  # one bad strand must not cost the others
            failed += 1
            print(f"{spec} -> [NO PLAN] {e}")
            continue
        print(spec)
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            print(f"  R{ya:g}-R{yb:g}: {(xb - xa) / (yb - ya):+.0f} dots a row over {yb - ya:g} rows: {slope_words((xb - xa) / (yb - ya))}")
        print("  plan:", "  ".join(f"R{r:02d} {t}@{x}" for r, x, t in plan))
        dotted = [r for r, _, t in plan if DOTTED.fullmatch(t)]
        if len(dotted) > 2:
            print(f"  [DOTS] {len(dotted)} rows of dotted marks: good for a line that stands alone on wide white. Beside another one, or when it carries the form: --dark (V/), or on a short line --solid (one block of | and one of ＼)")
        plans.append(plan)
    for plan in plans:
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
        print("Saved", args.out_patch + (f" without the {failed} strand(s) marked [NO PLAN]" if failed else ""))
    if failed:
        sys.exit(1)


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


# `:` is as wide as `.` (3 dots). Beside these strokes the artist takes `:`, which melts into the line, where a `.` leaves a speck at
# its foot: `|` 89% of 2632 places (89% and 88% in the two halves of the diary), `l` 87%, `＼` 62%, `‘` 59%; `√` only 10%, `V` 20%.
SOFT_BEFORE, SOFT_AFTER = tuple("|l}{[]L＼‘ﾉ"), tuple("|l")


def soften_dot(pad: str, before: str, after: str) -> str:
    """The same padding with its width dot written as `:` where it touches an upright stroke."""
    if pad.endswith(".") and after.startswith(SOFT_BEFORE):
        return pad[:-1] + ":"
    if pad.startswith(".") and before.endswith(SOFT_AFTER):
        return ":" + pad[1:]
    return pad


# --- Moving the dots of a finished picture without touching its shape ---------------------------------------------

def glyph_runs(font: ImageFont.FreeTypeFont, line: str) -> list[tuple[int, str]]:
    """
    `(x, text)` of every run between blanks. A lone width dot (a `.` or `:` with a blank on one side and an upright stroke or
    a blank on the other) counts as blank. Uprights stand alone, and `│` becomes the thinner `|` at the same ink.
    """
    chars, x = [], 0
    for ch in line:
        chars.append((x, ch))
        x += str_width(font, ch)
    blank, runs, run, at = " 　", [], "", 0
    for i, (x, ch) in enumerate(chars):
        a, b = (chars[i - 1][1] if i else "　"), (chars[i + 1][1] if i + 1 < len(chars) else "　")
        pad = ch in blank or (ch in ".:" and ((a in blank and b in blank + "|l│") or (b in blank and a in "|l│") or (a in "|l│" and b in "|l│")))
        upright = ch in "|l│"
        if (pad or upright) and run:
            runs.append((at, run))
            run = ""
        if upright:
            runs.append((x + BOX_INK, "|") if ch == "│" else (x, ch))
        elif not pad:
            at, run = (at, run + ch) if run else (x, ch)
    return runs + ([(at, run)] if run else [])


def align_rows(font: ImageFont.FreeTypeFont, lines: list[str], dist=None, keep=(), clean=(), reach: int = 3, tries: int = 300):
    """
    Slides whole glyph runs sideways by at most `reach` dots and changes nothing else. Each row is solved exactly over the blanks
    Shift-JIS allows, with the rows around it held still, then the next row, until nothing moves. A place costs its distance from
    the source line (`dist`, a 2D map), the miss at every joint with the rows above and below (the diary's step where it is known,
    the drawn direction elsewhere) and the bend of repeated strokes past 1 dot. `tries` nudges follow, seeded, so the same
    picture always gives the same result. `keep` = {row: [(x0, x1)]} stays where it is.
    Returns (new lines, [(row, text, old x, new x)]).
    """
    rows = [glyph_runs(font, ln) for ln in lines]
    size = [[str_width(font, t) for _, t in row] for row in rows]
    pos = [[x for x, _ in row] for row in rows]
    fixed = [[any(a < x + w and x < b for a, b in dict(keep).get(r, ())) for (x, _), w in zip(rows[r], size[r])] for r in range(len(rows))]

    def ends(text):
        """Tops and bottoms of the strokes in a run, each with the stroke's own name and offset."""
        toks = stroke_tokens(font, text)
        name = lambda k: min(toks, key=lambda t: max(t[0] - k["x"], k["x"] - t[0] - str_width(font, t[1]), 0))  # noqa: E731
        return [[(k, *name(k)) for k in side] for side in get_token_band_strokes(font, text)]

    ink = [[ends(t) for _, t in row] for row in rows]

    def miss(up, x, low, z):
        (ku, ou, a), (kl, ol, b) = up, low
        if (a, b) in STROKE_NEXT:
            return (z + ol) - (x + ou) - STROKE_NEXT[a, b][0]
        return stroke_join_error(shift_stroke(ku, x), shift_stroke(kl, z))

    links = []  # (upper row, run, its bottom, lower run, its top): the joints of the picture as it stands
    for r in range(len(rows) - 1):
        found = []
        for i, (x, _) in enumerate(rows[r]):
            for up in ink[r][i][1]:
                for j, (z, _) in enumerate(rows[r + 1]):
                    for low in ink[r + 1][j][0]:
                        d = abs(miss(up, x, low, z))
                        if d <= 5:
                            found.append((d, i, j, up[1], low[1], up, low))
        used_up, used_low = set(), set()
        for d, i, j, a, b, up, low in sorted(found, key=lambda f: f[:5]):
            if (i, a) not in used_up and (j, b) not in used_low:
                used_up.add((i, a))
                used_low.add((j, b))
                links.append((r, i, up, j, low))
    above, below = {}, {}
    for r, i, up, j, low in links:
        above.setdefault((r + 1, j), []).append((i, up, low))
        below.setdefault((r, i), []).append((j, up, low))

    def source(r, i):
        if dist is None:
            return [0.0] * (2 * reach + 1)
        pts, x0 = render_token_bitmap(font, rows[r][i][1])["pts"], rows[r][i][0]
        h, w = len(dist), len(dist[0])
        cell = lambda x, y: min(dist[y][x], 6) ** 2 if 0 <= y < h and 0 <= x < w else 36  # noqa: E731
        return [sum(cell(x0 + d + a, r * LINE_HEIGHT + b) for a, b in pts) / max(1, len(pts)) for d in range(-reach, reach + 1)]

    pull = [[source(r, i) for i in range(len(rows[r]))] for r in range(len(rows))]

    joint = lambda up, low, x, z: 1.2 * max(0.0, abs(miss(up, x, low, z)) - 0.5) ** 2 / (1 if (up[2], low[2]) in STROKE_NEXT else 2)  # noqa: E731
    bend = lambda a, b, c: 6.0 * max(0, abs(a - 2 * b + c) - 1) ** 2  # noqa: E731
    triples = {}  # the same stroke over three rows: (row, run, offset) three times
    for (r, i), ups in below.items():
        for j, up, low in ups:
            for k, up2, low2 in below.get((r + 1, j), ()):
                if up[2] == low[2] == low2[2] and up2[1] == low[1]:
                    t = ((r, i, up[1]), (r + 1, j, low[1]), (r + 2, k, low2[1]))
                    for q in t:
                        triples.setdefault(q[:2], []).append(t)

    def own(r, i, x):
        x0 = rows[r][i][0]
        return 0.7 * pull[r][i][x - x0 + reach] + 0.05 * (x - x0) ** 2

    def cost(r, i, x):
        c = own(r, i, x)
        c += sum(joint(up, low, pos[r - 1][j], x) for j, up, low in above.get((r, i), ()))
        c += sum(joint(up, low, x, pos[r + 1][j]) for j, up, low in below.get((r, i), ()))
        return c + sum(bend(*((x if q[:2] == (r, i) else pos[q[0]][q[1]]) + q[2] for q in t)) for t in triples.get((r, i), ()))

    @lru_cache(maxsize=None)
    def gap(width, before, after, skin):
        """Cheapest blank of exactly this width between two runs: (cost, text) or None."""
        best = None
        for pad, w, dots in enumerate_clean_blanks(width, width, left_margin=not before, allow_dots=not before or not skin) if width else [("", 0, 0)]:
            if w != width or dots > 1:
                continue
            pad, c = soften_dot(pad, before, after) if before else pad, 0.02 * len(pad)
            if dots and before:  # dear on purpose: at half this price the lines were more even, yet a blind reviewer liked the untouched picture better
                front = pad[-1] in ".:"
                near = baseline_ink_gaps(font, after)[0] if front else baseline_ink_gaps(font, before)[1]
                c += (5 if near <= 4 else 13) * (1 if front else 2) if ":" in pad else (12 if near <= 2 else 40)
            elif dots:
                c += 8
            if best is None or c < best[0]:
                best = (c, pad)
        return best

    def solve(r):
        state = {(0, ""): (0.0, [], "")}
        for i, (x0, text) in enumerate(rows[r]):
            still = fixed[r][i]
            now = {}
            for x in (x0,) if still else range(max(0, x0 - reach), x0 + reach + 1):
                own = cost(r, i, x)
                for (end, before), (c, xs, out) in state.items():
                    if x < end:
                        continue
                    skin = any(end < b and a < x for a, b in dict(clean).get(r, ()))
                    g = gap(x - end, before, text, skin)
                    if g:
                        key, total = (x + size[r][i], text), c + own + g[0]
                        if key not in now or total < now[key][0]:
                            now[key] = (total, xs + [x], out + g[1] + text)
            if not now:
                return None
            state = now
        return min(state.values(), key=lambda s: s[0])

    out, blanks = list(lines), [0.0] * len(rows)

    def settle(some):
        """Solves these rows again and again, down and up, until they rest."""
        for turn in range(6):
            moved = 0
            for r in (some if turn % 2 == 0 else some[::-1]):
                got = solve(r) if rows[r] else None
                if got:
                    moved += got[1] != pos[r]
                    held = sum(cost(r, i, x) for i, x in enumerate(got[1]))
                    blanks[r], pos[r], out[r] = got[0] - held, got[1], got[2]
            if not moved and turn:
                break

    def total():
        c = sum(blanks) + sum(own(r, i, x) for r, row in enumerate(pos) for i, x in enumerate(row))
        c += sum(joint(up, low, pos[r][i], pos[r + 1][j]) for r, i, up, j, low in links)
        return c + sum(bend(*(pos[q[0]][q[1]] + q[2] for q in t)) for t in {t for ts in triples.values() for t in ts})

    settle(list(range(len(rows))))
    best, dice, long = total(), random.Random(0), [t for t in {t for ts in triples.values() for t in ts}]
    for _ in range(tries if long else 0):  # one row at a time gets stuck: nudge a line over a few rows, keep it only when the whole gets better
        t, d = dice.choice(sorted(long)), dice.choice((-2, -1, 1, 2))
        some = list(range(max(0, t[0][0] - 1), min(len(rows), t[2][0] + 2)))
        saved = [(r, pos[r], out[r], blanks[r]) for r in some]
        for r, i, _ in t[:dice.choice((1, 2, 3))]:
            x = pos[r][i] + d
            if not fixed[r][i] and abs(x - rows[r][i][0]) <= reach:
                pos[r] = pos[r][:i] + [x] + pos[r][i + 1:]
        settle(some if dice.random() < 0.5 else some[::-1])
        c = total()
        if c < best - 1e-9:
            best = c
        else:
            for r, a, b, e in saved:
                pos[r], out[r], blanks[r] = a, b, e
    moves = [(r, t, x, z) for r in range(len(rows)) for (x, t), z in zip(rows[r], pos[r]) if x != z]
    return out, moves


def cmd_align(args):
    f_hk, f_msp = load_fonts()
    lines = Path(args.aa).read_text(encoding="utf-8").rstrip("\n").split("\n")
    zones = {}
    for name in ("keep", "clean"):
        zones[name] = {}
        for z in filter(None, re.split(r"[;,]\s*(?=\d+(?:\.\.\d+)?:)", getattr(args, name))):
            rows, xs = z.split(":")
            r0, r1 = (int(v) for v in (rows.split("..") if ".." in rows else (rows, rows)))
            for r in range(r0, r1 + 1):
                zones[name].setdefault(r, []).append(tuple(int(v) for v in xs.split("..")))
    dist = None
    if args.lineart:
        im = Image.open(args.lineart).convert("L")
        wide = args.width or max(str_width(f_hk, ln) for ln in lines)
        tall = len(lines) * LINE_HEIGHT
        if abs(im.width / im.height - wide / tall) > 0.03 * wide / tall:
            raise SystemExit(f"The line art is {im.width}x{im.height}, the picture {wide}x{tall} dots: frame it to the same box first (`frame`, or --width)")
        dist = build_2d_distance_map(im.resize((wide, tall), Image.LANCZOS))
    new, moves = align_rows(f_hk, lines, dist, zones["keep"], zones["clean"], args.reach)
    for r, (old, now) in enumerate(zip(lines, new)):  # only blanks and width dots may differ
        if not re.fullmatch("[ 　.:]*" + "[ 　.:]*".join(re.escape(t) for _, t in glyph_runs(f_hk, old)), now):
            raise SystemExit(f"REFUSED, nothing saved: a glyph changed in R{r:02d}")
    Path(args.out).write_text("\n".join(new) + "\n", encoding="utf-8")
    total = sum(len(glyph_runs(f_hk, ln)) for ln in lines)
    print(f"{len(moves)} of {total} glyph runs moved ({sum(abs(b - a) == 1 for *_, a, b in moves)} by 1 dot, at most {max((abs(b - a) for *_, a, b in moves), default=0)}); every glyph is the same")
    for title, rows in (("before", lines), ("after", new)):
        one, joint = one_dot_report(f_hk, rows), joint_report(f_hk, rows)
        errs = [k["abs_err"] for k in analyze_bitmap_continuity(f_hk, rows)[0]]
        print(f"  {title:6s} 1-dot line {one['within1']:.0f}% of {one['pairs']}, wobbles {len(one['wobbles'])} | joints {joint['within1']:.0f}% of {joint['joints']} | "
              f"rows meeting within 2 dots {100 * sum(e <= 2 for e in errs) / max(1, len(errs)):.0f}% of {len(errs)}")
    if args.moves:
        for r, t, a, b in moves:
            print(f"  R{r:02d} {t!r} {a} -> {b} ({b - a:+d}d)")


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
    soft = state.get("soft_dots", False)  # canvases from before 2026-12-22 keep their `.`
    toned = not state.get("pure_lineart_stage", True)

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
                gives_way = toned and any(re.fullmatch(r"[.:;'iｉﾆニ二 　]+", t) for _, t in items[max(0, idx - 1):idx + 1])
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
                            if soft and not is_left:
                                pad = soften_dot(pad, prev_tok, v_tok)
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
                                if d_used and pw > 3 and ":" not in pad:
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
                                if tx < prev_x and gives_way and prev_x - tx == 1 and not pinned[idx]:  # `fill` let this stroke give way by one dot, and said so
                                    pass
                                elif tx < prev_x:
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

PARTS = ("eyes", "jaw", "mouth", "hair", "ear", "hands", "body", "bust", "ornament", "tone")
LINE_PARTS = ("hair", "ear", "ornament", "body", "bust", "hands")  # drawn with the shared rules of `rules line`, read once for all of them
TONE_FILL = re.compile(r"(?:[:;.][iｉ]|[iｉ][:;.]){2,}|(?:[.:;][ 　]?){4,}|:::|[ﾆニ]{2,}")  # shading; the bars of `_ -=ﾆ￣` are lines
RULES_HOURS = 2  # after this long the rules are read again: a long session forgets them
READ_STRETCH = 3000  # signs of printed rules that one read mark stands for


def passages(part: str) -> list[tuple[str, bool]]:
    """(text, whether other parts share it) of the passages marked `<!-- part: a, b -->` ... `<!-- /part -->` for this part."""
    found = [([p.strip() for p in m.group(1).split(",")], m.group(2).strip("\n")) for m in re.finditer(r"<!-- part: ([a-z, ]+) -->\n(.*?)<!-- /part -->", RULES_DOC.read_text(encoding="utf-8"), re.S)]
    return [(text, len(parts) > 1 or parts == ["all"]) for parts, text in found if part in parts]


def part_rules(part: str) -> str:
    return "\n".join(text for text, _ in passages(part))


def passage_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def said_before(state: dict, part: str) -> dict[str, str]:
    """{passage: part it was read with} for what need not be printed again. A part whose rules were read already is asked for a second time after a summary: then everything is."""
    if part in state.get("rules_read", {}):
        return {}
    return {sha: p for sha, (p, at) in state.get("passages_read", {}).items() if time.time() - at <= RULES_HOURS * 3600}


def told(part: str, known: dict[str, str]) -> str:
    """The passages of a part, those read before by their titles only."""
    out = []
    for text, _ in passages(part):
        p = known.get(passage_sha(text))
        out.append(text if p is None else f"- (read with `{p}`, holds here too: {' / '.join(re.findall(r'^- [*][*](.+?)[*][*]', text, re.M))})")
    return "\n".join(out)


def rules_stamp(part: str) -> dict:
    return {"sha": hashlib.sha256((part_rules("every") + part_rules("all") + part_rules(part) + rules_list(part)).encode("utf-8")).hexdigest()[:12], "at": int(time.time())}


def rules_problem(state: dict, part: str) -> str:
    """Why this part may not be drawn yet; empty when its rules were read."""
    seen = state.get("rules_read", {}).get(part)
    if not seen:
        return ("its rules were printed, but the read marks inside the text were not handed in (--marks)" if part in state.get("rules_shown", {})
                else "its rules were not read on this canvas")
    now = rules_stamp(part)
    if seen["sha"] != now["sha"]:
        return "its rules have changed since they were read"
    if now["at"] - seen["at"] > RULES_HOURS * 3600:
        return f"its rules were read more than {RULES_HOURS} hours ago"
    return ""


def rules_shut(state: dict, part: str, file: str) -> str:
    """Why this part may not be drawn yet and what to run; the chapter that all lines share comes before the part."""
    shut = [(p, why) for p in (("line",) if part in LINE_PARTS else ()) + (part,) if (why := rules_problem(state, p))]
    if not shut:
        return ""
    p, why = shut[0]
    return (f"{'' if p == part else 'how lines are drawn (`rules line`, once for all these parts) comes first: '}{why}.\n  Run: aa_tool.py rules {p} --file {file}"
            + "".join(f"\n  Then `{q}`, {again}: aa_tool.py rules {q} --file {file}" for q, again in shut[1:]))


def mark_sha(part: str, mark: str) -> str:
    return hashlib.sha256(f"{part} {mark}".encode("utf-8")).hexdigest()[:12]


def new_word() -> str:
    return "".join(random.SystemRandom().choice(c) for c in ("bdfgklmnprstvz", "aeiou", "bdfgklmnprstvz", "aeiou", "klmnrst"))


def ask_to_open(state: dict, key: str, path: str) -> None:
    """Write a random word under a picture. What somebody says about the picture is taken only together with that word: of 326 answers headed
    "what you see", 212 had been given without opening it. The word is never printed, so it cannot come back in the same command either."""
    word, im = os.environ.get("AA_SHEET_WORD") or new_word(), Image.open(path).convert("RGB")  # the variable is for tests/regress.py, which cannot look at a picture
    size = max(20, im.width // 50)
    out = Image.new("RGB", (max(im.width, 12 * size), im.height + 2 * size), "white")
    out.paste(im, (0, 0))
    ImageDraw.Draw(out).text((8, im.height + size // 2), f"word: {word}", fill=(0, 90, 220), font=load_fonts()[0].font_variant(size=size))
    out.save(path)
    state.setdefault("sheet_words", {})[key] = {"word": mark_sha(key, word), "at": str(path)}


def must_open(state: dict, keys: list[str], given: str) -> None:
    """Refuses while the word of one of these pictures has not come back."""
    words, said = state.get("sheet_words", {}), re.findall("[a-z]+", given.lower())
    for k in keys:
        if k in words and any(mark_sha(k, w) == words[k]["word"] for w in said):
            words[k]["seen"] = True
    if shut := [words[k]["at"] for k in keys if k in words and not words[k].get("seen")]:
        raise SystemExit(f"{REFUSED}the word under {' and '.join(shut)} is missing or wrong. Open the picture and look at it, then come back with {SEEN}")


SEEN = "--seen '<the word that stands under the picture>'"


def with_read_marks(text: str) -> tuple[str, list[str]]:
    """The text with a random word in every stretch of about READ_STRETCH signs, the last one at its very end."""
    lines, size = text.split("\n"), max(1, math.ceil(len(text) / READ_STRETCH))
    ends, total = [], 0
    for ln in lines:
        total += len(ln) + 1
        ends.append(total)
    free = [i for i, ln in enumerate(lines) if i and re.match(r"\s*(?:- |\d+\. |[A-Z]\d+ \[|===)", ln)]  # never inside a table or a drawing
    spots = []
    for k in range(size - 1):
        near = [i for i in free if k * total / size <= ends[i - 1] < (k + 1) * total / size]
        if near:
            spots.append(random.SystemRandom().choice(near))
    spots.append(len(lines))
    marks = [new_word() for _ in spots]
    out = []
    for i in range(len(lines) + 1):
        out += [f"[read mark {k} of {len(spots)}: {marks[k - 1]}]" for k, at in enumerate(spots, 1) if at == i] + lines[i:i + 1]
    return "\n".join(out), marks


def cmd_rules(args):
    """Prints the rules. A canvas opens for the part only when the marks that stand inside the text come back: a print that was
    thrown away, cut or filtered does not count as read. That the rules were followed is for `pick`, `done` and `review` to show."""
    path = Path(args.file) if args.file else None
    if args.part == "things":
        print(part_rules("things") + "\n\nThese are not drawn but written down: aa_tool.py things --file <canvas> (no read marks)")
        return
    if args.marks:
        if not path:
            raise SystemExit("--marks belongs to a canvas: give --file too")
        state = load_state(path)
        shown, now, again = state.get("rules_shown", {}).get(args.part), rules_stamp(args.part), f"aa_tool.py rules {args.part} --file {args.file}"
        if not shown or shown["sha"] != now["sha"]:
            raise SystemExit(f"{REFUSED}" + ("the rules have changed since they were printed" if shown else f"the rules of `{args.part}` were not printed for this canvas") + f". Run: {again}")
        given = {mark_sha(args.part, m) for m in re.findall("[a-z]+", args.marks.lower())}
        prints = [shown] + [q for q in shown.get("older", []) if q["sha"] == now["sha"]]  # printing them again, with --sheet for example, does not take back what was read
        shown = min(prints, key=lambda q: sum(m not in given for m in q["marks"]))
        gone = [str(i) for i, m in enumerate(shown["marks"], 1) if m not in given]
        if gone:
            raise SystemExit(f"{REFUSED}read mark {', '.join(gone)} of {len(shown['marks'])} is missing or wrong, so that stretch of the rules was not read. All marks have to come from one print.\n"
                             f"  Print them again and read all of it; when the output is cut, write it into a file and open that in pieces. Run: {again}")
        del state["rules_shown"][args.part]
        state.setdefault("rules_read", {})[args.part] = now
        state.setdefault("passages_read", {}).update({sha: [args.part, now["at"]] for sha in shown.get("full", [])})
        save_state(path, state)
        print(f"=== {path.name}: " + (f"the shared line rules count as read for {', '.join(LINE_PARTS)}" if args.part == "line" else f"`{args.part}` may be drawn") + f" for the next {RULES_HOURS} hours ===")
        return
    state = load_state(path) if path else {}
    if path and not args.sheet and args.part != "tone" and steps()["parts"].get(args.part, {}).get("slots") and args.part not in state.get("picks", {}):
        args.sheet = str(path.with_suffix(f".forms.{args.part}.png"))  # `pick` wants it opened, so it comes with the first call
    known = {} if args.full else said_before(state, args.part)
    text = f"=== every part ===\n{part_rules('every')}\n" + ("" if args.part == "line" else told("all", known) + "\n")
    if rules_list(args.part):
        text += f"\n=== {args.part}: rules by number, and forms to choose from ===\n{rules_list(args.part)}\n"
        if args.sheet and steps()["parts"].get(args.part, {}).get("slots"):
            forms_sheet(load_fonts()[0], args.part, args.sheet)
            if path:
                ask_to_open(state, f"forms {args.part}", args.sheet)
    text += f"\n=== {args.part}: what the skill says ===\n{told(args.part, known)}"
    if args.part in LINE_PARTS:
        text += "\n\nHow a line is drawn, everywhere: `rules line`."
    if known:
        text += "\n\nPassages named in brackets stand further up in this conversation. Not to be seen there, because the conversation was summarized or you are a fresh helper? `--full` prints them again."
    if path:
        if state.get("things") and args.part not in (*FACE_PARTS, "line"):
            text += f"\n\n=== what this picture has to show (`things`) ===\n{things_text(state)}"
        if args.part == "jaw" and small_face(state):
            small = steps()["parts"]["jaw"]["small"]
            text += "\n\n=== a small face (few rows from the eyes to the chin) ===\n" + small["say"] + "".join(f"\n     다이어리 {p['work']}번" + "".join("\n       " + q for q in p["rows"]) for p in small["pieces"])
        if args.part == "eyes" and eye_types(state):
            text += "\n\n=== what these two eyes are (`eyetype`) ===\n" + "\n".join("\n".join([f"{SIDE_NAMES[side]}: {type_words(t)}"] + (shut_lines(t) if "bend" in t else [])) for side, t in eye_types(state).items())
            if any(t.get("rows") == "1" for t in eye_types(state).values()):
                text += "\n" + "\n".join(one_row_lines())
        text, marks = with_read_marks(text)
        before = state.get("rules_shown", {}).get(args.part)
        older = [{k: v for k, v in before.items() if k != "older"}, *before.get("older", [])][:3] if before else []
        state.setdefault("rules_shown", {})[args.part] = {"older": older, "sha": rules_stamp(args.part)["sha"], "marks": [mark_sha(args.part, m) for m in marks],
                                                              "full": [sha for text_, shared in passages("all") * (args.part != "line") + passages(args.part) if shared and (sha := passage_sha(text_)) not in known]}
        save_state(path, state)
        text += (f"\n=== {path.name}: `{args.part}` is not open yet. {len(marks)} read marks stand in the text above. Read it, then hand them in: "
                 f"aa_tool.py rules {args.part} --file {args.file} --marks '<mark 1> <mark 2> ...' ===")
        if any(q["sha"] == rules_stamp(args.part)["sha"] for q in older):
            text += "\n(The words are new with every print. Those of the print before are still good: hand in all the marks of one print, whichever it is.)"
    print(text)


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
        c = c.replace("Ｙ", "Y")  # the artist writes the halfwidth one, which is not equally wide everywhere
        out += [a + b for a, b in zip(c, c[1:]) if b not in known.get(a, ())]
    return list(dict.fromkeys(out))


# Shapes the artist wants only where nothing else fits: shape -> (every way to write it, why). No shape to take instead: such advice came back as the next fault (X19)
SELDOM = {"~''＜_": (re.compile(r"[~～]''[＜<]_"), "one diary work of 309 has it. Look at the source line there and run `strand` for its slope"),
          "-‐''": (re.compile(r"(?<!'ー)[-‐]‐['\"]"), "none of 309 diary works has it. Look at the source line there and run `strand` for its slope")}


# Joints that are steps in height: they come with their conditions at the moment somebody wants to draw one (candidate C35)
WAVE_JOINT = re.compile(r"r[ 　]*[～-][ 　]*t|r[ 　]*～|～[ 　]*t")
WAVE_WHEN = ("`r～` climbs from the foot of its row to the middle, `～t_` goes down from the middle to the foot. All of this has to hold: the edge on the source is really wavy or ragged "
             "(frill, lace, fur; a smooth line is `｀`～､、`); climbing `r`, falling `t`; the line takes about 25 dots or more for one row; the frill is shallower than 15 dots; "
             "no blank inside the joint (move the whole joint instead); not one joint after the other as a pattern")


# Marks that break a frill apart or leave it open (the artist's lecture): only looked for in a layer called frill or lace
FRILL_LAYER, OPENS_FRILL = re.compile(r":.*(frill|lace|프릴|레이스)", re.I), re.compile(r"[V∨]/|寸|\(:\)|[｀`]+'?～[､、]*|冖冖")


# A line of beads: every mark stands at its own height in the row (middle of its ink, dots from the top)
BEAD_LAYER, BEADS = re.compile(r":.*(bead|pearl|chain|cord|구슬|진주|사슬|끈)", re.I), {"ﾟ": 2, '"': 2.5, "'": 4.5, "’": 2, "・": 6.5, "･": 6.5, "*": 8, "+": 8.5, "o": 10.5, "｡": 12, "。": 13, ".": 14, ",": 14.5, "_": 16}


def bead_hints(state: dict) -> list[str]:
    """Rows of beads that go up and down more than once: a hanging chain turns once, one that climbs or falls never."""
    out = []
    for r, own in sorted(state.get("owner", {}).items(), key=lambda q: int(q[0])):
        for x, t, part in own:
            for m in re.finditer("[" + re.escape("".join(BEADS)) + "]{4,}", t) if BEAD_LAYER.search(part) else []:
                high = [BEADS[m.group()[0]]]
                for c in m.group()[1:]:
                    if abs(BEADS[c] - high[-1]) >= 1.5:
                        high.append(BEADS[c])
                way = [b > a for a, b in zip(high, high[1:])]
                if sum(a != b for a, b in zip(way, way[1:])) > 1:
                    out.append(f"[BEAD] R{int(r):02d} {m.group()!r} at x={x} goes up and down more than once. Take each mark for the height of the line at its place: "
                               + "  ".join(f"{c} {h:g}" for c, h in BEADS.items() if c in "ﾟ'・*o｡,") + " dots from the top of the row")
    return out


def frill_hints(state: dict) -> list[str]:
    return [f"[FRILL] R{int(r):02d} {m.group()} at x={x}: breaks a frill apart. Repeat a unit closed on all sides, or end the row with one line (`rules ornament`)"
            for r, own in sorted(state.get("owner", {}).items(), key=lambda q: int(q[0])) for x, t, part in own if FRILL_LAYER.search(part) for m in OPENS_FRILL.finditer(t)]


# `＞` and `＜` belong to the chin. As the corner of an outline 2 of 228 diary works with a face have them (3 times)
WIDE_ANGLE = re.compile(r"_?[､、]?[＜<]⌒|⌒[＞>]|[~～]\'\'[＜<]_?")
NO_ANGLE = "let `／` stand right above `＼` where the outline juts out to the left, `＼` above `／` where it juts out to the right, so that the two meet, or turn with `|`, `〈` `〉`, `)`, `}` or `八`"


def bare_angles(text: str) -> str:
    """The `＞` `＜` that are not part of a wide curve such as `_､＜⌒`."""
    return "".join(re.findall("[＞＜<>]", WIDE_ANGLE.sub("", text)))


def outer_angles(items: list) -> list[str]:
    """Pieces that turn the outline of a row with a `＜` at its left or a `＞` at its right end."""
    row = [str(t) for _, t in sorted(items, key=lambda p: p[0]) if str(t).strip(" 　.:")]
    ends = [(row[0], row[0].lstrip(" 　.:")[:1], "＜<"), (row[-1], row[-1].rstrip(" 　.:")[-1:], "＞>")] if row else []
    return [t for t, c, bad in ends if c in bad and bare_angles(t)]


def seldom_in(text: str) -> list[str]:
    return [shape for shape, (written, _) in SELDOM.items() if written.search(text)]


def print_new_shapes(lines: list[str], reasons: dict[str, str]):
    for shape in SELDOM:
        at = [f"R{r:02d}" for r, ln in enumerate(lines) if shape in seldom_in(ln)]
        why = next((v for k, v in reasons.items() if shape in seldom_in(k)), "")
        if at:
            print(f"  [SELDOM] {shape} in {', '.join(at)}: only where nothing else fits; {SELDOM[shape][1]}" + (f" | reason: {why}" if why else ""))
    beside_tone = set("ﾆニ二ｉ") if any(TONE_FILL.search(ln) for ln in lines) else set()  # a fill may touch any stroke
    rows = [(r, c, [p for p in unknown_pairs(c) if not set(p) & beside_tone]) for r, ln in enumerate(lines) for c in clusters_of(ln)]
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
SMALL_MARKS = set("'’‘′｀`´,，､、丶ヽ;ｰー-‐_＇r┐┌")
CHIN_CRUMBS = re.compile(r"_,\.|､_,|｀`?～")
JAW_BAND = re.compile(r"-=ﾆ|ﾆ=-|[_＿][ 　]?-[ 　]?￣|￣[ 　]?-[ 　]?[_＿]")  # level strokes: near a slanting line, never along it
CHIN_CLOSED = re.compile(r"＞[ 　.]*-?[く＜]|[＞＼][ 　.]*[_＿]{1,3}[ 　.]*＜|＞[ 　.]*_*[ 　.]*-=ﾆ⌒|\)>｡?[ 　.]*＜|＞[ 　.]*_{1,3}／")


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


def measure_face(font, lines: list[str], eyes: dict, tip=None, mine=None) -> dict:
    """Eyes, nose, mouth and chin tip of a face in dots. A canvas knows its chin tip (`drawn_tip`) and which strokes are nose and mouth (`mine(row, x0, x1)`); a plain text has to be guessed from."""
    low, mid, span = eyes["row"], (eyes["le"][1] + eyes["re"][0]) / 2, eyes["span"]
    eye_y, chin = low * LINE_HEIGHT + 15, tip
    for r in range(low + 2, min(len(lines), low + 11)) if not tip else ():
        near = [k for k in face_marks(font, lines[r]) if abs((k[0] + k[1]) / 2 - mid) <= 0.4 * span]
        if any(re.search("[＞く＜]", k[3]) for k in near):
            tip = [k for k in near if set(k[3]) <= {"_"}]
            ends = tip or [k for k in near if re.search("[＞く＜]", k[3])]
            here = {"row": r, "y": r * LINE_HEIGHT + (16 if tip else 8), "x": (min(k[0] for k in ends) + max(k[1] for k in ends)) / 2, "closed": bool(CHIN_CLOSED.search(lines[r]))}
            if chin and not here["closed"]:
                break
            chin = here
            if chin["closed"] and not re.search("＞[ 　.]{2,}＜", lines[r]):
                break  # an open `＞ … イ`, or `＞ 　 ＜` with nothing between, is only the row above the tip when the next row closes
        elif chin:
            break
    marks = []
    for r in range(low + 1, chin["row"] if chin else min(len(lines), low + 6)):
        for a, b, y, t in face_marks(font, lines[r]):
            inside = mine(r, a, b) if mine else eyes["le"][1] <= (a + b) / 2 <= eyes["re"][0] if r == low + 1 else abs((a + b) / 2 - mid) <= 0.3 * span
            if set(t) <= SMALL_MARKS and inside and not (r == low + 1 and re.fullmatch("[´`｀]{2,}", t)):  # a lower lash is no nose
                marks.append({"row": r, "x0": a, "x1": b, "y": r * LINE_HEIGHT + y, "t": t})
    top = min((k["row"] for k in marks), default=None)
    nose = [k for k in marks if k["row"] == top]
    mouth = [k for k in marks if k["row"] != top]
    if not mouth and len(nose) > 1:
        nose, mouth = [], nose
    eye_w = sum(eyes[k][1] - eyes[k][0] for k in ("le", "re")) / 2
    return {"mid": mid, "span": span, "eye_w": eye_w, "eye_y": eye_y, "tilt": bool(eyes.get("stagger")), "chin": chin, "nose": nose[0] if nose else None, "mouth": mouth}


def drawn_tip(font, state: dict) -> dict | None:
    """The chin tip on the canvas: the mark in the lowest row of the jaw that stands nearest to the tip read off the source (`face --jaw`).
    Guessed from the text alone it lay 27-41 dots off on four of seven faces, all tilted or turned; looked up here it lies within 8 on all seven."""
    rows, jaw = part_tokens(state, "jaw"), state.get("jaw_line")
    if not rows or not jaw or abs(max(rows) - int(jaw["left"][-1][1])) > 1:
        return None
    r, at, near = max(rows), jaw["left"][-1][0], []
    for x, t in rows[r]:
        for i, ch in enumerate(t):
            if ch not in " 　.｡":
                a, b, _, _ = ink_box(font, ch)
                left = x + str_width(font, t[:i])
                near.append((max(0, left + a - at, at - left - b), abs(left + (a + b) / 2 - at), left + (a + b) / 2, ch))
    off, _, x, ch = min(near)
    line = "".join(part_text(font, {r: rows[r]}).values())
    return {"row": r, "x": x, "y": r * LINE_HEIGHT + (16 if ch in "_＿" else 8), "closed": bool(CHIN_CLOSED.search(line))} if off <= 20 else None


def face_of(font, state: dict, lines: list[str]) -> dict:
    """The face of a canvas, with the places nose and mouth have in the source (`face --nose --mouth`)."""
    own = {r: [(x - 3, x + str_width(font, t) + 3) for x, t in v] for r, v in part_tokens(state, "mouth").items()}
    f = measure_face(font, lines, parse_eyes(*state["eyes"]), drawn_tip(font, state), (lambda r, a, b: any(x0 <= a and b <= x1 for x0, x1 in own.get(r, []))) if own else None)
    return f | {"at": state.get("face_at") or {}}


def source_shares(state: dict) -> list[float] | None:
    """How far down from the eyes to the chin nose and mouth sit in the source, out of the places read off the framed picture; None while one is missing."""
    at, jaw = state.get("face_at") or {}, state.get("jaw_line")
    if not jaw or not state.get("eyes") or {"nose", "mouth"} - set(at):
        return None
    points = spot_points(state)
    eye = max(y for e in points for _, y in e["iris"]) if points else parse_eyes(*state["eyes"])["row"] * LINE_HEIGHT + 15
    nose, mouth, chin = (r * LINE_HEIGHT for r in (at["nose"][1], at["mouth"][1], jaw["left"][-1][1]))
    if not eye < nose < mouth < chin:
        raise SystemExit(f"{REFUSED}from top to bottom come the eyes (R{eye / LINE_HEIGHT:.1f}), the nose, the mouth and the chin tip (R{chin / LINE_HEIGHT:.1f}). Read --nose and --mouth again, x in dots and the row with its tenths, as for --jaw")
    return [round((nose - eye) / (chin - eye), 3), round((mouth - eye) / (chin - eye), 3)]


def face_axis(f: dict, y: float) -> float:
    """Where the middle of the face lies at this height: under the middle of the eyes, and on a tilted head on the line from there to the chin tip."""
    if not f.get("tilt") or not f["chin"] or "x" not in f["chin"]:
        return f["mid"]
    top = f["eye_y"] - LINE_HEIGHT / 2  # middle between the two iris rows
    return f["mid"] + (f["chin"]["x"] - f["mid"]) * min(1, max(0, (y - top) / (f["chin"]["y"] - top)))


def row_at(y: float, nose: bool = False) -> str:
    r, off = divmod(round(y), LINE_HEIGHT)
    if nose:
        return f"R{r:02d}, {off} dots down ({chr(39) if off <= 8 else ','})"
    marks = "‘ ’ or ' '" if off <= 5 else ("one low `､`, one high `'`: on a tilted head the low one on its lower side" if off <= 9 else "､ , or ， ，")
    return f"R{r:02d}, {off} dots down ({marks})"


FACE_BIG_EYE = 70  # one eye this wide has three rows or more: 9 of 10 two-row diary eyes stay under 67 dots, three-row ones are about 80
FACE_REACH, NOSE_REACH = 5, 8  # dots a mouth or a nose may sit from its place before the tool speaks up; for the nose the mark comes first (R87)


def face_place(f: dict, shares=None) -> tuple[float, float]:
    """Where the nose and the mouth belong (y in dots): the source face's own proportions if they were measured, else the diary's."""
    nose, mouth = shares or (FACE_NOSE[1], FACE_MOUTH[1])
    h = f["chin"]["y"] - f["eye_y"]
    return f["eye_y"] + nose * h, f["eye_y"] + mouth * h


def face_faults(f: dict, shares=None) -> list[str]:
    """What is off about the nose and mouth of a measured face, in dots."""
    if not f["chin"]:
        return []
    out, h, (nose_y, mouth_y) = [], f["chin"]["y"] - f["eye_y"], face_place(f, shares)

    def off(name, y, want):
        if abs(y - want) > (NOSE_REACH if name == "nose" else FACE_REACH):
            low = y > want
            high_marks, low_marks = ("'", ",") if name == "nose" else ("' ‘ ’ ｀ ´", ", ､ ，")
            out.append(f"{name} {abs(y - want):.0f} dots too {'low' if low else 'high'} ({(y - f['eye_y']) / h:.2f} of the way from the eyes to the chin, its place is {(want - f['eye_y']) / h:.2f}): "
                       + (f"take a mark that sits high in the row ({high_marks}) or the row above" if low else f"take a mark that sits low in the row ({low_marks}) or the row below"))

    if not f["chin"]["closed"]:
        out.append(f"R{f['chin']['row']:02d}: the chin is not closed with one of the forms of `rules jaw`")
    if f["nose"]:
        off("nose", f["nose"]["y"], nose_y)
        if (at := f.get("at", {}).get("nose")) and abs(aside := (f["nose"]["x0"] + f["nose"]["x1"]) / 2 - at[0]) > NOSE_REACH:
            out.append(f"nose {abs(aside):.0f} dots {'right' if aside > 0 else 'left'} of where the source has it (x={at[0]:.0f})")
        if f["nose"].get("t") in ("､", "丶", "ヽ"):
            out.append(f"nose {f['nose']['t']!r} slants and can read as a turned-up nose: take `,` or `'`, both plain marks (`;` only blurs a nose that stays undecided); a few dots off its place is the smaller fault")
    if f["mouth"]:
        m = f["mouth"]
        x0, x1, y = min(k["x0"] for k in m), max(k["x1"] for k in m), sum(k["y"] for k in m) / len(m)
        places = [face_axis(f, y)] + [at[0] for at in [f.get("at", {}).get("mouth")] if at]  # either will do: the middle of the face, or where the source has it
        side = min(((x0 + x1) / 2 - x for x in places), key=abs) / f["span"]
        off("mouth", y, mouth_y)
        if abs(side) > FACE_SIDE:
            out.append(f"mouth {side * f['span']:+.0f}d off " + (f"both the middle of the face (x={places[0]:.0f}) and its place in the source (x={places[1]:.0f})" if len(places) > 1 else "the line from the middle of the eyes to the chin tip, which is the middle of a tilted face" if f.get("tilt") else "the middle of the eyes: centre it on the eyes, not on the nose"))
        if len(m) == 1 and x1 - x0 >= 12 and f.get("eye_w", 0) < FACE_BIG_EYE:
            out.append(f"mouth {m[0]['t']!r} is one closed line on a small face: keep only its corners and let the eye join them")
        if f["nose"] and f["chin"]["y"] > y:
            ph = (y - f["nose"]["y"]) / (f["chin"]["y"] - y)
            if ph > 1:
                out.append(f"nose to mouth is {ph:.2f} times mouth to chin: in 18 of 19 diary faces it is no longer than that")
    return out


def face_now(f: dict) -> list:
    """Nose and mouth as they stand; a reason given for them holds only until one of them moves."""
    return [[k["t"], k["x0"], k["row"]] for k in [*([f["nose"]] if f["nose"] else []), *f["mouth"]]]


def print_face(font, lines: list[str], eyes: dict, shares=None, kept=None, state=None):
    f = face_of(font, state, lines) if state else measure_face(font, lines, eyes)
    if not f["chin"]:
        if len(at := f.get("at", {})) == 2 and state.get("jaw_line"):  # the source tells the places before there is a chin
            (nx, nr), (mx, mr), tip, half = at["nose"], at["mouth"], state["jaw_line"]["left"][-1], FACE_WIDTH[1] * f["span"] / 2
            print(f"[FACE] places of the source: nose {row_at(nr * LINE_HEIGHT, True)}, x={nx:.0f} | mouth {row_at(mr * LINE_HEIGHT)}, corners near x={mx - half:.0f} and {mx + half:.0f} | chin tip R{int(tip[1]):02d}, x={tip[0]:.0f}. "
                  "Put them there in every trial sheet of the face; when the drawn chin comes to stand elsewhere, run this again")
        else:
            print("[FACE] no chin tip found below the eyes: place it first (it fits the eyes), then the nose and mouth. Their places in the source: `face --jaw ... --nose x,row --mouth x,row`")
        return f
    nose_y, mouth_y = face_place(f, shares)
    half = FACE_WIDTH[1] * f["span"] / 2
    at = face_axis(f, mouth_y)
    if mouth := f.get("at", {}).get("mouth"):
        at = mouth[0]
    where = "mouth in the source" if mouth else "tilted face at the mouth" if f["tilt"] else "eyes"
    print(f"[FACE] middle of the {where} x={at:.0f} | nose about {row_at(nose_y, True)}" + (f", x={f['at']['nose'][0]:.0f}" if f.get("at", {}).get("nose") else "") + f" | mouth about {row_at(mouth_y)}, "
          f"corners near x={at - half:.0f} and {at + half:.0f}, nothing between them | " + ("proportions of the source face" if shares else "the diary's usual proportions: measure the source for its own, `face --nose x,row --mouth x,row` (`rules mouth`)"))
    ok = kept and kept["marks"] == face_now(f)
    for w in face_faults(f, shares):
        print(f"  [FACE] {w}" + (f" | kept on purpose: {kept['why']}" if ok else ""))
    return f


def read_jaw_line(state: dict, text: str) -> dict:
    """The jaw of the source in dots and rows, both sides down to the chin tip, `h` where hair or cloth hides it."""
    halves = [re.findall(r"([\d.]+)\s*,\s*([\d.]+)(h?)", half) for half in text.split("|")]
    if len(halves) != 2 or min(map(len, halves)) < 4:
        raise SystemExit("--jaw takes two sides, 'x,row x,row ... | x,row x,row ...', each from beside the eye down to the chin tip in at least four points; add h to a point that hair or cloth hides (222,15.4h)")
    sides = {}
    for pts in halves:
        pts = [[float(x), float(r), bool(h)] for x, r, h in pts]
        if any(b[1] < a[1] for a, b in zip(pts, pts[1:])):
            raise SystemExit("--jaw: the points of a side go down from the eye to the chin tip, no row may go back up")
        sides["left" if pts[0][0] < pts[-1][0] else "right"] = pts
    if len(sides) != 2 or abs(sides["left"][-1][0] - sides["right"][-1][0]) > 12:
        raise SystemExit("--jaw: one side comes from the left, one from the right, and both end at the same chin tip")
    row = parse_eyes(*state["eyes"])["row"] if state.get("eyes") else None
    if row is not None and max(p[0][1] for p in sides.values()) > row + 1.5:
        raise SystemExit(f"--jaw: a side starts below R{row + 1:02d}. Go on upwards to beside the eye, also where hair hides the cheek: that hidden piece decides how wide the face is")
    return sides


def jaw_path(pts: list) -> list[tuple[float, float, bool]]:
    """A soft curve through the points, in dots."""
    q, out = [pts[0], *pts, pts[-1]], []
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for t in (i / 12 for i in range(12)):
            x, y = (.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1))
            out.append((x, y * LINE_HEIGHT, b[2] or c[2]))
    return out + [(pts[-1][0], pts[-1][1] * LINE_HEIGHT, pts[-1][2])]


def draw_jaw_line(picture: Image.Image, state: dict, width: int, seen=(235, 190, 0), hidden=(0, 170, 210)):
    """Lay the jaw that was read over a picture of the whole canvas: unbroken where it shows, dashed behind the hair."""
    z = picture.width / picture.info["dots"]
    for pts in state["jaw_line"].values():
        way = jaw_path(pts)
        for i, (a, b) in enumerate(zip(way, way[1:])):
            if not a[2] or i // 2 % 2 == 0:
                ImageDraw.Draw(picture).line([(a[0] * z, a[1] * z), (b[0] * z, b[1] * z)], fill=hidden if a[2] else seen, width=width)


def jaw_line_sheet(state: dict, path: Path) -> str:
    pic = canvas_picture(state, "color")
    dots, k, pts = pic.info["dots"], 4, [p for v in state["jaw_line"].values() for p in v]
    pic = pic.resize((round(dots * k), round(pic.height * dots * k / pic.width)), Image.LANCZOS)
    pic.info["dots"] = dots
    plain = pic.copy()
    draw_jaw_line(pic, state, 5)
    box = [round(v * k) for v in (min(p[0] for p in pts) - 30, min(p[1] for p in pts) * LINE_HEIGHT - 40, max(p[0] for p in pts) + 30, max(p[1] for p in pts) * LINE_HEIGHT + 25)]
    out = Image.new("RGB", (2 * (box[2] - box[0]) + 12, box[3] - box[1]), "white")
    out.paste(plain.crop(box), (0, 0))
    out.paste(pic.crop(box), (box[2] - box[0] + 12, 0))
    font, strips = load_fonts()[0], []
    for q in jaw_fits(font, state):  # each mark that can lie on the line, laid on it
        if q["hidden"] or not q["marks"]:
            continue
        x0, x1 = round(min(q["from"], q["to"])) - 22, round(max(q["from"], q["to"])) + 26
        cells = []
        for m in q["marks"][:6]:
            cell = pic.crop((x0 * k, q["row"] * LINE_HEIGHT * k, x1 * k, (q["row"] + 1) * LINE_HEIGHT * k))
            ink = Image.new("L", (x1 - x0, LINE_HEIGHT), 255)
            ImageDraw.Draw(ink).text((m["x"] - x0, 1), m["mark"], fill=0, font=font)
            cell.paste((210, 0, 45), mask=ink.resize(cell.size, Image.NEAREST).point(lambda v: 255 if v < 150 else 0))
            cells.append(cell)
        strips.append((f"R{q['row']:02d} {q['side']}: " + "  ".join(f"{m['mark']} {m['x']}" for m in q["marks"][:6]), cells))
    if strips:
        sheet = Image.new("RGB", (max([out.width] + [sum(c.width + 6 for c in cells) for _, cells in strips]), out.height + sum(cells[0].height + 24 for _, cells in strips)), (228, 228, 228))
        sheet.paste(out, (0, 0))
        y = out.height
        for text, cells in strips:
            ImageDraw.Draw(sheet).text((4, y + 3), text, fill=(180, 0, 0), font=font)
            for i, c in enumerate(cells):
                sheet.paste(c, (i * (c.width + 6), y + 21))
            y += cells[0].height + 24
        out = sheet
    name = str(path.with_suffix(".jawline.png"))
    out.save(name)
    return name


def read_spot(text: str, flag: str) -> list[float]:
    m = re.fullmatch(r"\s*([\d.]+)\s*,\s*([\d.]+)\s*", text)
    if not m:
        raise SystemExit(f"{flag} takes 'x,row' off `grid.png`, x in dots and the row with its tenths, for example 171,14.4")
    return [float(m[1]), float(m[2])]


def cmd_face(args):
    f_hk, f_msp = load_fonts()
    path = Path(args.file)
    shares = None
    if args.src:
        eye, nose, mouth, chin = (float(v) for v in args.src.split(","))
        if not eye < nose < mouth < chin:
            raise SystemExit("--src takes the heights in the source picture from top to bottom: bottom of the iris (on a tilted head that of the lower eye), nose tip, middle of the mouth, chin tip")
        shares = [round((nose - eye) / (chin - eye), 3), round((mouth - eye) / (chin - eye), 3)]
    if path.suffix == ".json":
        state = load_state(path)
        if args.eye_l and args.eye_r:
            parse_eyes(args.eye_l, args.eye_r)
            if state.get("eyes") and state["eyes"] != [args.eye_l, args.eye_r] and state.get("done", {}).get("eyes") and not part_open(state, "eyes") and not args.again:
                raise SystemExit(f"{REFUSED}these eyes are finished and registered as --eye-l {state['eyes'][0]} --eye-r {state['eyes'][1]}; another place would open eyes, jaw and mouth again. "
                                 f"To only read the face: aa_tool.py face --file {args.file}. If the place really was wrong: --again")
            state["eyes"] = [args.eye_l, args.eye_r]
        if shares:
            state["face_shares"] = shares
        for name in ("nose", "mouth"):
            if getattr(args, name):
                state.setdefault("face_at", {})[name] = read_spot(getattr(args, name), f"--{name}")
        if args.jaw:
            state["jaw_line"] = read_jaw_line(state, args.jaw)
            name = jaw_line_sheet(state, path)
            ask_to_open(state, "jawline", name)
            save_state(path, state)
            print(f"Open {name}: unbroken = the jaw that shows, dashed = what you say runs on behind the hair. Does it go on from the part that shows in one soft bend, "
                  "as wide as this head is, and do the tips of the hair lie in front of it? Tips that stick into the face are not the edge of the cheek. "
                  f"Where is it farthest off the source? If it is off at all, give --jaw again. `pick jaw` takes {SEEN}")
            print(jaw_offer(f_hk, state))
            if len(state.get("face_at", {})) < 2 and not state.get("face_shares"):
                print("Read nose and mouth off the same picture now: --nose x,row --mouth x,row (the drawn line of the nose, not its shade). A sheet with a nose set by feel shows a wrong face, also when it is only a trial")
        if (args.jaw or args.nose or args.mouth) and (found := source_shares(state)):
            state["face_shares"] = found
        eyes, lines, shares = state.get("eyes"), assemble_canvas_rows(f_hk, f_msp, state)[0], state.get("face_shares")
        if args.keep.strip() and eyes:
            state["face_kept"] = {"marks": face_now(face_of(f_hk, state, lines)), "why": args.keep.strip()}
        if args.src or args.jaw or args.nose or args.mouth or args.keep.strip() or (args.eye_l and args.eye_r):
            save_state(path, state)
        kept = state.get("face_kept")
    else:
        state, eyes, lines, kept = None, [args.eye_l, args.eye_r], path.read_text(encoding="utf-8").splitlines(), None
    if not eyes or not all(eyes):
        raise SystemExit("Give both eyes once: --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row")
    print_face(f_hk, lines, parse_eyes(*eyes), shares, kept, state)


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


def part_text(font, tokens: dict[int, list[tuple[int, str]]], keep=lambda x, t: True) -> dict[int, str]:
    """What one part writes in each row; pieces that do not touch are parted by a blank, pieces not kept become blanks."""
    out = {}
    for r, items in tokens.items():
        s, end = "", None
        for x, t in items:
            s, end = s + ("　" if end is not None and x - end > 2 else "") + (t if keep(x, t) else "　" * len(t)), x + str_width(font, t)
        out[r] = s
    return out


def part_sha(state: dict, part: str) -> str:
    """Changes when the part, the eyes it is fitted to, or its choices change, so that old answers stop counting."""
    what = [part_tokens(state, part), state.get("eyes"), state.get("picks", {}).get(part)]
    return hashlib.sha256(json.dumps(what, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def part_base(state: dict, part: str) -> str:
    """What a part is fitted to: the eyes and its chosen forms."""
    return hashlib.sha256(json.dumps([state.get("eyes"), state.get("picks", {}).get(part)], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def form_places(rows: dict[int, str], patterns: list[str], span=None) -> set[tuple[int, int]]:
    """Where the patterns match a row and the ones right below it; `span` limits the first of those rows."""
    return {(r, m.start()) for r in rows if span is None or span[0] <= r <= span[1] for m in re.finditer(patterns[0], rows[r])
            if all(re.search(p, rows.get(r + i, "")) for i, p in enumerate(patterns))}


def find_form(rows: dict[int, str], patterns: list[str], span=None):
    return min((r for r, _ in form_places(rows, patterns, span)), default=None)


def slot_text(font, state: dict, part: str, slot: str) -> dict[int, str]:
    """`part_text` with everything blanked that lies on the wrong side of the eyes for this slot (`where` in steps.json)."""
    tokens = part_tokens(state, part)
    where = next((r.get("where") for r in steps()["parts"][part]["rules"] if r.get("slot") == slot), None)
    if where and state.get("eyes"):
        eyes = parse_eyes(*state["eyes"])
        lo, hi = (eyes["le"][0] - 24, eyes["re"][1] + 24) if where == "between" else (eyes["le"][0] + 8, eyes["re"][1] - 8)

        def right_place(x, t):
            return (lo <= x + str_width(font, t) / 2 <= hi) == (where == "between")
        return part_text(font, tokens, right_place)
    return part_text(font, tokens)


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
    if "new" in choice:  # a width dot between two of its glyphs does not make it another shape, a wide blank does
        pieces = ["[ .:]{0,2}".join(map(re.escape, p)) for p in re.split("[ 　]+", choice["new"].strip(" 　"))]
        return {"show": choice["new"], "match": ["[ 　.:]+".join(pieces)], "why": choice["why"]}
    return {"show": "", "match": [], "why": choice["none"]}


DOMES = r"､丶｀|_､ ''｀|_､＜⌒"  # bulge upwards only
FAINT_LEAD = re.compile(r"[-‐]+''")
OPEN_TIP = re.compile(r"(?<![┌厂])[rf](?=[ 　.:]|$)|ニ\}|ﾔ(?=[ 　.:]|$)")


def hand_fault(font, tokens: dict, rows: dict[int, str], check: str) -> str:
    if check == "open_end":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if OPEN_TIP.search(s)), "")
    if check == "twin_v":
        twins = {r for r, items in tokens.items() for x, t in items for y, u in items if 8 < y - x <= 44 and t[:2] in ("V/", "V∧") and u[:2] in ("V/", "V∧")}
        return next((f"R{r:02d} and R{r + 1:02d} hold two `V` chains side by side" for r in sorted(twins) if r + 1 in twins), "")
    out = []  # faint_lead: a line that starts under another stroke of the hand, with nothing to its left that it could go on from
    for r, items in tokens.items():
        end = -999
        for x, t in items:
            to = x + str_width(font, t)
            if FAINT_LEAD.match(t) and x - end > 6 and any(y < to + 8 and y + str_width(font, u) > x - 8 for y, u in tokens.get(r - 1, [])):
                out.append(f"R{r:02d} x={x} `{t}`")
            end = to
    return f"{'; '.join(out)}: begin the line between two fingers solid (`￣＼`, `|`, `／`), or join it to the outline on its left" if out else ""


def hand_measure(font, state: dict) -> str:
    """How far the drawn hands lie from the line-art, group by group: the source's proportions come before any glyph rule."""
    tokens, groups = part_tokens(state, "hands"), []
    if not state.get("lineart"):
        return ""
    try:
        pic = canvas_picture(state, "lineart")
    except (OSError, AttributeError, TypeError):
        return ""
    pic = pic.convert("L").resize((round(pic.info["dots"]), state["rows_count"] * LINE_HEIGHT), Image.LANCZOS)
    for r, items in tokens.items():
        a, b = min(x for x, _ in items), max(x + str_width(font, t) for x, t in items)
        near = next((g for g in groups if r - g[1] <= 1 and a < g[3] + 30 and b > g[2] - 30), None)
        if near:
            near[1:] = [r, min(a, near[2]), max(b, near[3])]
        else:
            groups.append([r, r, a, b])
    alone = {**state, "row_items": {str(r): [list(i) for i in items] for r, items in tokens.items()}, "locked_pins": {}, "clean_zones": {}}
    lines, out = assemble_canvas_rows(font, load_fonts()[1], alone)[0], []
    for r0, r1, x0, x1 in groups:
        zone = f"{r0}..{r1}:{max(0, x0)}..{x1}"
        fit, lean = zone_fit(font, lines, pic, zone), zone_angles(font, lines, pic, zone)
        if fit:
            out.append(f"R{r0:02d}..R{r1:02d} x={x0}..{x1}: {fit[1]:.0%} within 3 dots of the source lines, {fit[2]:.0%} beyond 8"
                       + (f", {lean[2]:.0%} of {lean[0]} strokes more than 12 degrees off" if lean else ""))
    return "; ".join(out) + " (the artist's own hands: 64-72% and 2-6%. A hint only, judge the shape at real size)" if out else ""


LINE_OFF, LINE_PLACES = 20, 6  # degrees between stroke and source line worth a look; places shown at a time


def slope(points: list[tuple[float, float]]) -> float:
    """Dots sideways per dot down, for points (y, x)."""
    my, mx = sum(y for y, _ in points) / len(points), sum(x for _, x in points) / len(points)
    return sum((y - my) * (x - mx) for y, x in points) / sum((y - my) ** 2 for y, _ in points)


@lru_cache(maxsize=None)
def pen_path(ch: str) -> dict[int, float]:
    """Middle of the ink of a one-stroke glyph at every height of the row."""
    at = {}
    for x, y in render_token_bitmap(load_fonts()[0], ch, 40)["pts"]:
        at.setdefault(y + 1, []).append(x)
    return {y: sum(v) / len(v) for y, v in at.items()}


def source_lines(gray: Image.Image, zoom: float, row: int, x0: float, x1: float) -> list[dict[int, float]]:
    """The lines of the line-art that run through this row between x0 and x1, each as {height in the row: x in dots}."""
    px, runs, out, seen = gray.load(), [], [], set()
    for v in range(LINE_HEIGHT):
        y, start, mine = min(gray.height - 1, int((row * LINE_HEIGHT + v + 0.5) * zoom)), None, []
        for x in range(max(0, int((x0 - 30) * zoom)), min(gray.width, int((x1 + 30) * zoom)) + 1):
            dark = x < gray.width and px[x, y] < 150
            if dark and start is None:
                start = x
            elif not dark and start is not None:
                mine.append((start + x) / 2 / zoom)
                start = None
        runs.append(mine)
    for mid in (9, 4, 13):
        for x in runs[mid]:
            if (mid, x) in seen or not x0 <= x <= x1:
                continue
            line = {mid: x}
            for step in (-1, 1):
                at, drift, v = x, 0.0, mid + step
                while 0 <= v < LINE_HEIGHT and runs[v]:
                    to = min(runs[v], key=lambda q: abs(q - at - drift))
                    if abs(to - at - drift) > 2.6:
                        break
                    drift, at = 0.6 * drift + 0.4 * max(-2.0, min(2.0, to - at)), to
                    line[v] = at
                    v += step
            seen.update(line.items())
            if len(line) >= 9:
                out.append(line)
    return out


def line_places(font, state: dict, part: str = "hair", only=None) -> list[dict]:
    """
    Strokes of one part (in the rows `only`) that go another way than the source line under them, the widest first, after the curved marks that no line asks for.
    Not a score: in the artist's own works a quarter of the strokes leave the source line by more than 12 degrees, because they straighten and leave out.
    """
    if not state.get("lineart"):
        return []
    try:
        pic = canvas_picture(state, "lineart")
    except (OSError, AttributeError, TypeError):
        return []
    gray, zoom, tokens = pic.convert("L"), pic.width / pic.info["dots"], part_tokens(state, part)
    rows = [placed_glyphs(font, tokens.get(r, [])) for r in range(max(tokens, default=-1) + 1)]
    thrown, out = {(r, x) for r, x, _ in thrown_curves(rows)}, []
    for r, row in enumerate(rows):
        if only is not None and r not in only:
            continue
        for ch, x in row:
            if ch not in "|l/／＼√ﾉノ)(" or ch == "/" and any(o in "V∨'∧,〉" and abs(y - x) <= 16 and (y < x) == (o in "V∨'") for o, y in row):  # half of `V/` `/,` `/∧` leans the other way
                continue
            path, best = {v: x + q for v, q in pen_path(ch).items()}, None
            for line in source_lines(gray, zoom, r, min(path.values()) - 10, max(path.values()) + 10):
                both = [v for v in path if v in line]
                if len(both) < 8 or (far := sum(abs(line[v] - path[v]) for v in both) / len(both)) > 8:
                    continue
                goes, drawn = slope([(v, line[v]) for v in both]), slope([(v, path[v]) for v in both])
                off = math.degrees(math.atan(goes) - math.atan(drawn))
                if best is None or abs(off) / 12 + far / 6 < best[0]:
                    best = (abs(off) / 12 + far / 6, off, goes, drawn)
            if (r, x) in thrown or best and abs(best[1]) > LINE_OFF:
                out.append({"row": r, "x": x, "ch": ch, "thrown": (r, x) in thrown, "off": best[1] if best else 0.0,
                            "goes": best and round(best[2] * LINE_HEIGHT), "drawn": round(slope(list(path.items())) * LINE_HEIGHT)})
    return sorted(out, key=lambda q: (not q["thrown"], -abs(q["off"])))


ARCHES = {"hangs": [("´^''冖''^｀", 58), ("´^''=―=''^｀", 74), ("´^''=‐- -‐=''^｀", 95)],
          "head": [("''\"~~\"''", 42), ("''\"ﾟ~￣~ﾟ\"''", 66)], "middle": [("-‐…‐-", 48), ("-‐━‐-", 48), ("-‐‥・・・‥‐-", 88)], "foot": [("_,,..､､､､､､..,,_", 76)]}


def flat_curves(font, state: dict, part: str, only=None) -> list[dict]:
    """
    Flat runs of three `￣` or `＿` and more under which the source line is a curve: how far its middle hangs below (+) or stands above (-) its ends, and the pieces that draw it.
    Also arches that stand 6 dots and more off the source line although another piece has its height (`low`: how far too low).
    """
    height = {t: h for kind, h in (("head", 1), ("middle", 6), ("foot", 12)) for t, _ in ARCHES[kind]}
    try:
        pic = canvas_picture(state, "lineart") if state.get("lineart") else None
    except (OSError, AttributeError, TypeError):
        pic = None
    if pic is None:
        return []
    gray, zoom, out = pic.convert("L").filter(ImageFilter.MinFilter(3)), pic.width / pic.info["dots"], []
    dark = lambda x, y: 0 <= (px := int(x * zoom)) < gray.width and 0 <= (py := int(y * zoom)) < gray.height and gray.getpixel((px, py)) < 200  # soft edges count too
    for r, items in part_tokens(state, part).items():
        for x, t in items if only is None or r in only else []:
            for m in re.finditer("￣{3,}|＿{3,}|" + "|".join(re.escape(a) for a in height), t):
                x0 = x + str_width(font, t[:m.start()])
                x1, lie = x0 + str_width(font, m.group()), r * LINE_HEIGHT + height.get(m.group(), 1 if m.group()[0] == "￣" else 15)
                mid, found = (x0 + x1) // 2, []
                for start in (y for y in range(lie - 14, lie + 15) if dark(mid, y)):
                    for hug in ((-2, -1, 0, 1, 2), (2, 1, 0, -1, -2)):  # along the upper edge of the line, then along the lower one: where two lines part, each finds its own
                        line = {mid: start}
                        for way in (1, -1):
                            y, miss = start, 0
                            for q in range(mid + way, x1 if way > 0 else x0 - 1, way):
                                near = next((y + d for d in hug if dark(q, y + d)), None)
                                y, miss = (y, miss + 1) if near is None else (near, 0)
                                if miss > 3:
                                    break
                                line[q] = y
                        a, b = line[min(line)], line[max(line)]
                        if len(line) >= .8 * (x1 - x0) and abs(a - b) <= 10:
                            found.append((sum(abs(y - lie) for y in line.values()) / len(line), round(line[mid] - (a + b) / 2), line[mid]))
                if found:
                    _, sag, y = min(found)
                    arch = m.group() in height
                    if 3 <= abs(sag) <= 12 if not arch else abs(lie - y) >= 6 and sag < 3:
                        high = y % LINE_HEIGHT
                        kind = "hangs" if sag > 0 and not arch else "head" if high < 5 else "middle" if high < 10 else "foot"
                        out.append({"row": r, "x": x0, "text": m.group(), "sag": sag, "source_row": y // LINE_HEIGHT, "kind": kind, "pieces": ARCHES[kind], "low": lie - y if arch else 0})
    return out


def line_sheet(f_hk, f_msp, state: dict, places: list[dict], path: str) -> str:
    """Every place large: the source lines alone, then the AA on them with the stroke in question framed."""
    pic, lines, cells = canvas_picture(state, "lineart"), assemble_canvas_rows(f_hk, f_msp, state)[0], []
    zoom, k, w, h = pic.width / pic.info["dots"], 4, 90, 5 * LINE_HEIGHT
    for i, q in enumerate(places, 1):
        x0, y0 = q["x"] + 6 - w // 2, (q["row"] - 2) * LINE_HEIGHT
        spot = Image.new("RGB", pic.size, "white")
        spot.paste(pic)
        src = spot.transform((w * k, h * k), Image.AFFINE, (zoom / k, 0, x0 * zoom, 0, zoom / k, y0 * zoom), resample=Image.BILINEAR, fillcolor="white")
        ink = Image.new("L", (w, h), 255)
        for j in range(5):
            if 0 <= q["row"] - 2 + j < len(lines):
                ImageDraw.Draw(ink).text((-x0, j * LINE_HEIGHT + 1), lines[q["row"] - 2 + j], fill=0, font=f_hk)
        both = Image.blend(src, Image.new("RGB", src.size, "white"), 0.4)
        both.paste((210, 0, 45), mask=ink.resize(both.size, Image.NEAREST).point(lambda v: 255 if v < 150 else 0))
        ImageDraw.Draw(both).rectangle(((q["x"] - 3 - x0) * k, 2 * LINE_HEIGHT * k, (q["x"] + str_width(f_hk, q["ch"]) + 3 - x0) * k, 3 * LINE_HEIGHT * k), outline=(0, 90, 220), width=2)
        cell = Image.new("RGB", (2 * w * k + 14, h * k + 26), (205, 205, 205))
        cell.paste(src, (4, 22))
        cell.paste(both, (w * k + 10, 22))
        ImageDraw.Draw(cell).text((6, 3), f"{i}: R{q['row']:02d} x={q['x']}  {q['ch']}", fill=(180, 0, 0), font=f_hk)
        cells.append(cell)
    out = Image.new("RGB", (cells[0].width * min(2, len(cells)), cells[0].height * ((len(cells) + 1) // 2)), "white")
    for i, cell in enumerate(cells):
        out.paste(cell, (i % 2 * cell.width, i // 2 * cell.height))
    name = str(Path(path).with_suffix(".lines.png"))
    out.save(name)
    return name


# --- What the source shows and the drawing leaves out ---------------------------------------------------------------
AROUND = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
LATER_PARTS = ("ear", "body", "bust", "hands", "ornament")  # a line left out while the hair is drawn may be handed to one of these
LEFT_NEAR, LEFT_LEAST, LEFT_SHOWN, LEFT_REACH = 6, 40, 12, 60  # dots from the AA that still count as drawn; dots a gap must be long; gaps asked at a time; dots to the nearest stroke of a part


def thin_ink(ink: set) -> set:
    """Zhang-Suen thinning: a set of dark points becomes lines one point wide."""
    edge = set(ink)
    while edge:
        gone = set()
        for first in (True, False):
            out = []
            for x, y in edge:
                if (x, y) not in ink:
                    continue
                p = [(x + a, y + b) in ink for a, b in AROUND]
                if not 2 <= sum(p) <= 6 or sum(not p[i] and p[(i + 1) % 8] for i in range(8)) != 1:
                    continue
                n, e, so, w = p[0], p[2], p[4], p[6]
                if (n and e and so) or (e and so and w) if first else (n and e and w) or (n and so and w):
                    continue
                out.append((x, y))
            ink.difference_update(out)
            gone.update(out)
        edge = {(x + a, y + b) for x, y in gone for a, b in AROUND} & ink
    return ink


def ink_paths(ink: set) -> list[list[tuple[int, int]]]:
    """Follow thin lines from end to end; where lines cross, each goes on along its own direction."""
    near = {(x, y): [(x + a, y + b) for a, b in sorted(AROUND, key=lambda q: abs(q[0]) + abs(q[1])) if (x + a, y + b) in ink] for x, y in ink}

    def arms(x, y):
        p = [(x + a, y + b) in ink for a, b in AROUND]
        return sum(not p[i] and p[(i + 1) % 8] for i in range(8))
    free = {p for p in ink if arms(*p) <= 2}
    pieces, seen = [], set()
    for p in sorted(free, key=lambda p: (sum(q in free for q in near[p]), p)):
        if p in seen:
            continue
        run = [p]
        seen.add(p)
        for _ in (0, 1):
            while (q := next((q for q in near[run[-1]] if q in free and q not in seen), None)) is not None:
                run.append(q)
                seen.add(q)
            run.reverse()
        if len(run) >= 6:
            pieces.append(run)

    def way(a, b):
        return math.atan2(b[1] - a[1], b[0] - a[0])

    def turn(u, v):
        return abs((u - v + math.pi) % (2 * math.pi) - math.pi)
    tails, cells = {}, {}
    for i, run in enumerate(pieces):
        for e, (a, b) in enumerate(((run[0], run[min(9, len(run) - 1)]), (run[-1], run[-min(10, len(run))]))):
            tails[i, e] = a, way(b, a)
            cells.setdefault((a[0] // 8, a[1] // 8), []).append((i, e))
    pairs = []
    for (i, e), (p, w) in tails.items():
        for j, g in (t for a in (-1, 0, 1) for b in (-1, 0, 1) for t in cells.get((p[0] // 8 + a, p[1] // 8 + b), ())):
            q, v = tails[j, g]
            d, bend = math.dist(p, q), turn(w, v + math.pi)
            if j > i and d <= 8 and bend < .6 and (d < 2.5 or turn(w, way(p, q)) < .8):
                pairs.append((bend + d / 12, i, e, j, g))
    link = {}
    for _, i, e, j, g in sorted(pairs):
        if (i, e) not in link and (j, g) not in link:
            link[i, e], link[j, g] = (j, g), (i, e)
    out, used = [], set()
    for i in range(len(pieces)):
        if i in used:
            continue
        at, been = (i, 0), {i}
        while at in link and link[at][0] not in been:
            j, g = link[at]
            been.add(j)
            at = j, 1 - g
        path = []
        while at[0] not in used:
            j, e = at
            used.add(j)
            path += pieces[j] if e == 0 else pieces[j][::-1]
            at = link.get((j, 1 - e), at)
        out.append(path)
    return out


@lru_cache(maxsize=4)
def paths_of(path: str, stamp: int, cols: int, rows: int) -> list:
    im = Image.open(path).convert("RGB")
    dark = extract_lines(im, cols / im.width).convert("L").resize((cols, rows * LINE_HEIGHT), Image.LANCZOS)
    px = dark.load()
    return ink_paths(thin_ink({(x, y) for y in range(2, dark.height - 2) for x in range(2, dark.width - 2) if px[x, y] < 150}))


def source_paths(state: dict) -> list[list[tuple[int, int]]]:
    """Every line the picture under the canvas shows, as points in dots; empty without a picture that can be opened."""
    ref = picture_path(state.get("image") or state.get("lineart") or "")
    if not ref or state.get("eye_box") or state.get("rotate") or state.get("dy"):  # only pictures that `frame` wrote match the canvas
        return []
    try:
        with Image.open(ref) as im:
            cols = round(im.width * state["rows_count"] * LINE_HEIGHT / im.height)
        return paths_of(ref, Path(ref).stat().st_mtime_ns, cols, state["rows_count"])
    except OSError:
        return []


def bend_points(path: list[tuple[int, int]], slack: float = 5) -> list[tuple[int, int]]:
    """The few points between which a line runs straight."""
    (ax, ay), (bx, by) = path[0], path[-1]
    long = math.dist(path[0], path[-1]) or 1
    far, i = max((abs((bx - ax) * (ay - y) - (ax - x) * (by - ay)) / long, i) for i, (x, y) in enumerate(path))
    return bend_points(path[:i + 1], slack)[:-1] + bend_points(path[i:], slack) if far > slack and 0 < i < len(path) - 1 else [path[0], path[-1]]


def hair_judge(font, state: dict):
    """Tells whether a source line that no stroke follows is a line of the hair. Near the hair lie mostly the lines of clothes and ornaments not drawn yet: of 462 lines
    in fifteen pictures 351 were of that kind. A line counts when it has the colour of the hair beside it and either runs between two strokes of the hair or has that colour on both sides (ledger R66)."""
    spans, beside = {}, []
    try:
        pic = canvas_picture(state, "color")
        pic = pic.resize((round(pic.info["dots"]), state["rows_count"] * LINE_HEIGHT), Image.BOX)
        px, w, h = pic.load(), pic.width, pic.height
    except (OSError, AttributeError, TypeError, ValueError):
        px = None

    def at(x, y):
        return px[min(max(int(x), 0), w - 1), min(max(int(y), 0), h - 1)]
    for r, items in state.get("owner", {}).items():
        for x, t, o in items:
            if o.partition(":")[0] == "hair":
                a, b = x, x + str_width(font, t)
                spans.setdefault(int(r), []).append((a, b))
                beside += [at(q, int(r) * LINE_HEIGHT + y) for q in (a - 5, b + 5) for y in (4, 13)] if px else []
    seen, colours, got = Counter(tuple(v // 24 for v in c) for c in beside), [], 0
    if px:
        rim = Counter(tuple(v // 24 for v in at(x, y)) for x, y in [*((x, 3) for x in range(0, w, 6)), *((x, y) for x in (3, w - 4) for y in range(0, h, 6))])
        ground, much = rim.most_common(1)[0]
        for c, n in seen.most_common():
            if c == ground and much > .3 * sum(rim.values()):  # the outline of the hair has the background on its other side
                continue
            colours.append(tuple(24 * v + 12 for v in c))
            got += n
            if got >= .5 * len(beside) or n < .03 * len(beside):
                break

    def judge(run: list) -> bool:
        pts = run[::6]
        between = sum(any(x - 60 <= b <= x + 3 for _, b in spans.get(int(y) // LINE_HEIGHT, [])) and any(x - 3 <= a <= x + 60 for a, _ in spans.get(int(y) // LINE_HEIGHT, [])) for x, y in pts) / len(pts)
        if not colours:
            return between >= .4
        one = two = 0
        for i in range(0, len(run), 4):
            (ax, ay), (bx, by), (x, y) = run[max(0, i - 3)], run[min(len(run) - 1, i + 3)], run[i]
            long = math.hypot(bx - ax, by - ay) or 1
            like = [any(sum(abs(p - q) for p, q in zip(at(x - k * (by - ay) / long, y + k * (bx - ax) / long), c)) <= 60 for c in colours) for k in (5, -5)]
            one, two = one + any(like), two + all(like)
        n = len(range(0, len(run), 4))
        return one >= .5 * n and (between >= .4 or two >= .5 * n)
    return judge


def left_out(f_hk, f_msp, state: dict) -> tuple[list[dict], float]:
    """
    Stretches of the source lines that no stroke of the AA follows, the longest first, each with the part that lies nearest and the
    reason when one was given; and the share of all line length the AA follows (four works of the artist with a known source: 60-78%).
    """
    paths = [p for p in source_paths(state) if len(p) >= 30]
    lines = [mask_tone_fills_for_contour_render(ln) for ln in assemble_canvas_rows(f_hk, f_msp, state)[0]]
    if not paths or not any(ln.strip() for ln in lines):
        return [], 0.0
    w, h = max(x for p in paths for x, _ in p) + 20, state["rows_count"] * LINE_HEIGHT
    im = Image.new("L", (w, h), 255)
    for r, ln in enumerate(lines):
        ImageDraw.Draw(im).text((0, r * LINE_HEIGHT + 1), ln, fill=0, font=f_hk)
        for a, b, _, p in pieces_stand(f_hk, state.get("owner", {}).get(str(r), []), ln):
            if p.partition(":")[0] == "tone":  # a fill beside a source line does not draw it
                ImageDraw.Draw(im).rectangle((a, r * LINE_HEIGHT, b - 1, (r + 1) * LINE_HEIGHT - 1), fill=255)
    dist = build_2d_distance_map(im, 180)
    marks = [(x + str_width(f_hk, t) / 2, int(r) * LINE_HEIGHT + 9, o.partition(":")[0]) for r, items in state.get("owner", {}).items() for x, t, o in items]
    out, followed, total, of_hair = [], 0, sum(map(len, paths)), hair_judge(f_hk, state)
    for path in paths:
        near = [dist[y][x] <= LEFT_NEAR for x, y in path]
        followed += sum(near)
        run, miss = [], 0
        for q, drawn in [*zip(path, near), (path[-1], None)]:
            if drawn is False:
                run.append(q)
                miss = 0
            elif drawn and run and miss < LEFT_NEAR:
                miss += 1
                run.append(q)
            else:
                run = run[:len(run) - miss]
                if len(run) >= LEFT_LEAST and math.dist(run[0], run[-1]) >= .6 * LEFT_LEAST:
                    run = run if run[0][1] <= run[-1][1] else run[::-1]
                    near_by = [min((math.hypot(m[0] - x, m[1] - y), m[2]) for m in marks) for x, y in run[::max(1, len(run) // 5)]] if marks else []
                    votes = [part if d <= LEFT_REACH else "" for d, part in near_by] or [""]  # far from every stroke: a part that is not drawn yet
                    part = max(sorted(set(votes)), key=votes.count)
                    out.append({"run": run, "part": "" if part == "hair" and not of_hair(run) else part, "why": left_why(state, run)})
                run, miss = [], 0
    return sorted(out, key=lambda q: -len(q["run"])), followed / total


def left_why(state: dict, run: list) -> str:
    """The reason given for this stretch, or for the place it lies in."""
    some, drawn = run[::6], {o[2].partition(":")[0] for v in state.get("owner", {}).values() for o in v}
    for k in state.get("left", []):
        if k.get("later") in drawn | set(state.get("skipped", {})):  # handed to a part that is drawn by now: if the line is still missing, it is asked again
            continue
        if "zone" in k:
            r0, r1, x0, x1 = k["zone"]
            hit = sum(r0 * LINE_HEIGHT <= y < (r1 + 1) * LINE_HEIGHT and x0 <= x <= x1 for x, y in some)
        else:
            hit = sum(any(abs(x - a) <= 8 and abs(y - b) <= 8 for a, b in k["at"]) for x, y in some)
        if hit >= .8 * len(some):
            return k["why"]
    return ""


def path_words(run: list) -> str:
    return " ".join(f"{x},{y / LINE_HEIGHT:.1f}".removesuffix(".0") for x, y in bend_points(run))


def path_sheet(f_hk, f_msp, state: dict, runs: list, path: str, box=None) -> str:
    """The source with the numbered stretches, and the AA with the same ones, side by side."""
    pic = Image.open(picture_path(state.get("image") or state.get("lineart"))).convert("RGB")
    h = state["rows_count"] * LINE_HEIGHT
    w = round(pic.width * h / pic.height)
    lines = assemble_canvas_rows(f_hk, f_msp, state)[0]
    aa = Image.new("RGB", (w, h), "white")
    for r, ln in enumerate(lines):
        ImageDraw.Draw(aa).text((0, r * LINE_HEIGHT + 1), ln, fill=(120, 120, 120), font=f_hk)
    if box is None:
        xs, ys = [x for q in runs for x, _ in q], [y for q in runs for _, y in q]
        box = max(0, min(xs) - 40), max(0, min(ys) - 36), min(w, max(xs) + 40), min(h, max(ys) + 36)
    k = 2 if (box[2] - box[0]) <= 460 else 1.5
    out = []
    for im in (Image.blend(pic.resize((w * 2, h * 2), Image.LANCZOS), Image.new("RGB", (w * 2, h * 2), "white"), .35), aa.resize((w * 2, h * 2), Image.NEAREST)):
        im = im.crop(tuple(2 * v for v in box)).resize((round((box[2] - box[0]) * k), round((box[3] - box[1]) * k)), Image.LANCZOS)
        d = ImageDraw.Draw(im)
        for i, run in enumerate(runs, 1):
            pts = [((x - box[0]) * k, (y - box[1]) * k) for x, y in run]
            d.line(pts, fill=(215, 0, 45), width=2)
            x, y = pts[len(pts) // 2]
            d.rectangle((x + 4, y - 9, x + 6 + 9 * len(str(i)), y + 9), fill="white")
            d.text((x + 5, y - 9), str(i), fill=(0, 60, 210), font=f_hk)
        out.append(im)
    both = Image.new("RGB", (out[0].width * 2 + 8, out[0].height), (190, 190, 190))
    both.paste(out[0], (0, 0))
    both.paste(out[1], (out[0].width + 8, 0))
    both.save(path)
    return path


def left_open(f_hk, f_msp, state: dict, part: str = "") -> list[dict]:
    return [q for q in left_out(f_hk, f_msp, state)[0] if not q["why"] and part in ("", q["part"])]


def cmd_left(args):
    """Lists the source lines nobody drew: a bustline, a fold or the strands inside the hair are missed because nothing asks for them."""
    f_hk, f_msp = load_fonts()
    state = load_state(args.file)
    if not source_paths(state):
        raise SystemExit(f"{REFUSED}this canvas names no framed picture to compare with (`frame --file`)")
    now = drawn_sha(state)
    if args.leave:
        shown = state.get("left_shown", {})
        if "left" not in state.get("sheet_words", {}):
            raise SystemExit(f"{REFUSED}run `left` without --leave first and open its picture")
        must_open(state, ["left"], args.seen)
        for name, why in parse_reasons(args.leave, "--leave").items():
            later = {"later": why} if why in LATER_PARTS else {}
            if later and part_tokens(state, why):
                raise SystemExit(f"{REFUSED}--leave '{name}=>{why}' hands a line to a part that is still to be drawn, and `{why}` is drawn already: draw the line, or give a reason the user can check")
            if len(why) < 5 and not later:
                raise SystemExit(f"{REFUSED}--leave '{name}=>...' needs a reason the user can check, or the part that will draw it: {', '.join(LATER_PARTS)}")
            if m := re.fullmatch(r"(\d+)\.\.(\d+):(\d+)\.\.(\d+)", name):
                state.setdefault("left", []).append({"zone": [int(v) for v in m.groups()], "why": why, **later})
            elif name.isdigit() and shown.get("sha") == now and 1 <= int(name) <= len(shown["runs"]):
                state.setdefault("left", []).append({"at": shown["runs"][int(name) - 1], "why": why, **later})
            else:
                raise SystemExit(f"{REFUSED}{name!r} is neither a number of the last list for this drawing nor a place 'r0..r1:x0..x1'. Run `left` again: the numbers change with the drawing")
        state.pop("left_shown", None)
    every, share = left_out(f_hk, f_msp, state)
    todo = [q for q in every if not q["why"] and args.part in ("", q["part"])]
    shown = todo[:LEFT_SHOWN]
    state["left_shown"] = {"sha": now, "runs": [[list(p) for p in q["run"][::6]] for q in shown]}
    if shown:
        name = path_sheet(f_hk, f_msp, state, [q["run"] for q in shown], str(Path(args.file).with_suffix(".left.png")))
        ask_to_open(state, "left", name)
    save_state(args.file, state)
    print(f"The drawing follows {share:.0%} of the line length in the source (four works of the artist with a known source: 60-78%). "
          f"{len(todo)} stretches of {LEFT_LEAST} dots and more are neither drawn nor explained{' near ' + args.part if args.part else ''}.")
    if not shown:
        return
    print(f"Open {name}: the source with these lines, and the AA with the same lines. For each decide whether a viewer needs it: an outline, a fold that shapes the cloth, "
          "the side of the body, a strand that shows where the hair flows. Draw those (the points go straight into `strand`), leave the rest with a reason:")
    for i, q in enumerate(shown, 1):
        print(f"  {i}: {len(q['run'])} dots, nearest part {q['part'] or 'none'}   strand \"{path_words(q['run'])}\"")
    if len(todo) > len(shown):
        print(f"  ... and {len(todo) - len(shown)} shorter ones, listed once these are settled")
    print(f"  Left out on purpose: aa_tool.py left --file {args.file} --leave '3=>why' --leave '0..20:500..620=>background, not drawn' {SEEN}\n"
          f"  A line of a part that comes later ({', '.join(LATER_PARTS)}): --leave '3=>body'. It is asked again once that part is drawn")


def line_answers(items: list[str], places: list[dict]) -> list[dict]:
    """'2=<which source line, and where it goes> => <why the stroke stays>' for every place shown."""
    got = {int(m[1]): (m[2].strip(), m[3].strip()) for v in items if (m := re.fullmatch(r"\s*(\d+)\s*=\s*(.+?)\s*=>\s*(.+)", v, re.S))}
    missing = [str(i) for i in range(1, len(places) + 1) if i not in got or min(map(len, got[i])) < 8]
    if missing or len(set(got.values())) < len(got):
        raise SystemExit(f"{REFUSED}" + (f"no full answer for place {', '.join(missing)}" if missing else "the same words for two places")
                         + ". Each needs --line '<number>=<which source line, and where it goes there> => <why this stroke stays>'; redraw the ones you cannot explain")
    return [{**q, "line": got[i][0], "why": got[i][1]} for i, q in enumerate(places, 1)]


def straight_cheeks(font, tokens: dict) -> str:
    """Both cheeks as two equal slashes straight into the chin tip, the lowest `＞ ＜`: a diamond. One side alone is a fine cheek in two diary faces (the artist said so); its steps are the business of [JOIN]."""
    at = {r: placed_glyphs(font, items) for r, items in tokens.items()}
    tip = max((r for r, g in at.items() if any(c in "＞＜" for c, _ in g)), default=max(at, default=0) + 1)
    rows = {c: [[x for g, x in at.get(tip - k, []) if g == c] for k in (2, 1)] for c in "＼／"}
    if all(any(abs(y - x - step) <= 5 for x in rows[c][0] for y in rows[c][1]) for c, step in (("＼", 17), ("／", -18))):
        return (f"both cheeks are two equal slashes (R{tip - 2:02d}, R{tip - 1:02d}) and then the tip: straight edges on both sides, a diamond. "
                "`＼` `＼` `＞` is fine on the side where the source runs so; on the other let every row lie flatter than the one above: ∧ or /, then 込､ or イ, then ＞ ＜ or )>｡")
    return ""


JAW_STROKES = {  # the stroke the eye follows in each jaw mark, top to bottom or towards the chin, in dots inside the glyph; side strokes left out
    ")>｡": [(5, 3), (10, 8), (15, 11)], "込､": [(9, 1), (9, 4), (14, 11), (19, 13)], "込": [(9, 1), (9, 4), (14, 11)], "_／": [(0, 15), (7, 15), (22, 0)],
    "-く": [(1, 8), (8, 8), (14, 1)], "-＜": [(1, 8), (10, 7), (20, 2)], "＞": [(2, 2), (12, 7)], "＜": [(12, 2), (2, 7)], "く": [(6, 1), (0, 7)],
    "＼": [(0, 0), (14, 14)], "／": [(14, 0), (0, 14)], "/": [(6, 2), (0, 14)], "|": [(1, 0), (1, 15)], "ｲ": [(6, 1), (4, 6), (0, 9)], "イ": [(11, 1), (7, 6), (0, 9)],
    "ﾉ": [(5, 1), (4, 8), (0, 13)], "ノ": [(9, 2), (7, 8), (0, 13)], "‘,": [(4, 1), (9, 14)], "｀`～､、": [(2, 0), (12, 3), (24, 8), (34, 13), (40, 14)],
    "∧": {"left": [(7, 1), (12, 13)], "right": [(7, 1), (2, 13)]}, "八": {"left": [(9, 0), (10, 8), (14, 14)], "right": [(4, 1), (4, 6), (0, 14)]}}
JAW_MARK = re.compile(r"＼[_＿]+|[_＿]+／|" + "|".join(map(re.escape, sorted(JAW_STROKES, key=len, reverse=True))) + r"|[^ 　.:]")
JAW_FLAT = 40  # dots one side of the jaw crosses in a row: the two tilted chins of eight sources 43 and 48, the others at most 34
JAW_LEAN, JAW_LEAN_JOINED, JAW_OFF, JAW_OUT, JAW_ON = 12, 20, 3.5, 4, 1.5  # three diary faces over their sources: lean within 9 degrees; pieces that lie on the line lie within 1.2 dots, one `ｲ` 3.9 outside beside such a piece; a `＼` 3.7 inside broke the cheek. A mark that joins its neighbours may lean more: the artist kept a `)>｡` 15 degrees off
JAW_NEAR, JAW_TILT = 3.5, 15  # what `face --jaw` offers: the kept jaws of eight pictures use such marks in most rows, not in all; never a reason to refuse (ledger C54)
JAW_HANG, JAW_GRAZE = 3, 8  # a tip that reaches less than 8 dots into its row: `＞＜` may hang 3 dots lower than any other mark, or that row had none to offer (ledger C57)
JAW_BENT = frozenset("込沁ｲィイ)∧八ハくノﾉ")  # marks that turn within themselves; each of 14 small diary faces with a bare jaw has one
JAW_JOINS = {  # upper mark, lower mark: usual start of the lower one minus start of the upper one, and from where to where the eye still runs on (309 diary works)
    "left": {("＼", "＼"): (17, 16, 19), ("∧", "＼"): (15, 12, 19), ("∧", "込､"): (6, 4, 9), ("込､", "＼"): (24, 21, 26), ("込､", "＞"): (25, 20, 34), ("＼", ")>｡"): (17, 14, 20), (")>｡", ")>｡"): (22, 20, 25),
             (")>｡", "＞"): (25, 22, 34), ("＼", "＞"): (18, 15, 26)},
    "right": {("／", "／"): (-18, -20, -16), ("|", "/"): (-6, -8, -4), ("/", "/"): (-8, -10, -7), ("/", "ｲ"): (-9, -11, -7), ("/", "イ"): (-14, -20, -11), ("/", "／"): (-17, -20, -15), ("ｲ", "イ"): (-21, -27, -17),
              ("ｲ", "／"): (-23, -26, -19), ("ｲ", "＜"): (-24, -36, -19), ("／", "イ"): (-17, -20, -14), ("／", "く"): (-12, -14, -9), ("／", "＜"): (-19, -26, -16), ("イ", "＜"): (-27, -37, -21)}}


def jaw_flat_side(state: dict) -> str:
    """A tilted face: one side of the jaw of the source runs nearly level into the chin tip. '' when neither does."""
    for side, pts in (state.get("jaw_line") or {}).items():
        way = jaw_path(pts)
        for r in range(int(pts[-1][1]) - 2, int(pts[-1][1]) + 1):
            xs = [p[0] for p in way if r * LINE_HEIGHT <= p[1] <= (r + 1) * LINE_HEIGHT]
            if xs and max(xs) - min(xs) >= JAW_FLAT:
                return (f"[CHIN] the {side} side of this jaw crosses {max(xs) - min(xs):.0f} dots in R{r:02d}, nearly level: the face is tilted. Tip and turn belong into one row, the rest stays open "
                        "(`＼__　＜`, `＞.　_／`), and no band of `-=ﾆ￣` along the level side; an even `＞＜` a row below them hangs on the neck like an x")
    return ""


def jaw_stroke(font, mark: str, side: str) -> tuple[list, list[tuple]]:
    """The stroke of a jaw mark in dots inside the glyph, and the pairs of points whose slope may count: a flat piece and the slash beside it are read as one line, or the slash alone."""
    if (wide := str_width(font, mark) - 1) and re.fullmatch("＼[_＿]+", mark):
        return [(0, 0), (14, 14), (wide, 15)], [((0, 0), (14, 14)), ((0, 0), (wide, 15))]
    if re.fullmatch("[_＿]+／", mark):
        return [(0, 15), (wide - 15, 15), (wide, 0)], [((wide - 15, 15), (wide, 0)), ((0, 15), (wide, 0))]
    way = JAW_STROKES.get(mark)
    way = way[side] if isinstance(way, dict) else way
    return (way or []), [(way[1], way[2]) if mark in ("-く", "-＜") else (way[0], way[-1])] if way else []


def jaw_lies(font, way: list, mark: str, side: str, left: float, r: int) -> dict | None:
    """How one mark lies on the jaw of the source: mean distance (+ = outside), largest distance, how much steeper it stands, whether hair hides the line there."""
    def foot(p):
        best = None
        for a, b in zip(way, way[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ((dx * dx + dy * dy) or 1)))
            q = (a[0] + t * dx, a[1] + t * dy)
            far = math.dist(p, q)
            if best is None or far < best[0]:
                best = (far, q, a[2] or b[2], 1 if dx * (p[1] - a[1]) - dy * (p[0] - a[0]) > 0 else -1)
        return best

    stroke, ends = jaw_stroke(font, mark, side)
    if not stroke:
        return None
    lean = lambda a, b: math.degrees(math.atan2(abs(b[1] - a[1]), abs(b[0] - a[0])))
    feet = [foot((left + a[0] + (b[0] - a[0]) * i / 8, r * LINE_HEIGHT + a[1] + (b[1] - a[1]) * i / 8)) for a, b in zip(stroke, stroke[1:]) for i in range(9)]
    leans = []
    for u, v in ends:
        a, b = (foot((left + w[0], r * LINE_HEIGHT + w[1]))[1] for w in (u, v))
        if math.dist(a, b) > 4:
            leans.append(lean(u, v) - lean(a, b))
    return {"off": sum(f[0] * f[3] for f in feet) / len(feet), "far": max(f[0] for f in feet), "lean": min(leans, key=abs, default=None), "hidden": sum(f[2] for f in feet) * 2 > len(feet)}


def jaw_follow(font, state: dict) -> list[dict]:
    """How each jaw mark follows the jaw of the source: mean distance in dots (+ = outside the face) and how much steeper or flatter it stands. Marks behind the hair are left out."""
    if not state.get("jaw_line"):
        return []
    ways = {k: jaw_path(v) for k, v in state["jaw_line"].items()}
    way, tip, out = ways["left"] + ways["right"][::-1], state["jaw_line"]["left"][-1][0], []
    for r, items in part_tokens(state, "jaw").items():
        for x, tok in items:
            for m in JAW_MARK.finditer(tok):
                left = x + str_width(font, tok[:m.start()])
                side = "left" if left + str_width(font, m.group()) / 2 < tip else "right"
                on = jaw_lies(font, way, m.group(), side, left, r)
                if on and not on["hidden"]:
                    out.append({"row": r, "side": side, "mark": m.group(), "x": left, "off": on["off"], "lean": (on["lean"] or 0) if len(m.group()) < 4 or m.group()[0] in "＼_＿" else 0})
    return out


def jaw_fits(font, state: dict) -> list[dict]:
    """Row by row and side by side: how the jaw of the source runs, and the marks that can lie on it, each with its x. An offer for the first drawing, measured with the ruler J12 uses later."""
    out = []
    for side, pts in state["jaw_line"].items():
        way = jaw_path(pts)
        for r in range(int(way[0][1] // LINE_HEIGHT), int((way[-1][1] - 1) // LINE_HEIGHT) + 1):
            on = [p for p in way if r * LINE_HEIGHT <= p[1] <= (r + 1) * LINE_HEIGHT]
            if len(on) < 2 or on[-1][1] - on[0][1] < 3:
                continue
            near, got = [p for p in way if (r - .4) * LINE_HEIGHT <= p[1] <= (r + 1.4) * LINE_HEIGHT], []
            sign = 1 if side == "left" else -1
            graze = r == int((way[-1][1] - 1) // LINE_HEIGHT) and on[-1][1] - on[0][1] < JAW_GRAZE
            for g in (*JAW_STROKES, "＼__"):
                stroke = jaw_stroke(font, g, side)[0]
                u, v = min(stroke, key=lambda q: q[1]), max(stroke, key=lambda q: q[1])
                if (v[0] - u[0]) * sign < -1 and g != "|":  # leans the other way than this side of a face
                    continue
                y = r * LINE_HEIGHT + (u[1] + v[1]) / 2
                start = min(on, key=lambda p: abs(p[1] - y))[0] - (u[0] + v[0]) / 2
                best = min(((q["far"], abs(k), round(start) + k, q) for k in range(-5, 6) if (q := jaw_lies(font, near, g, side, round(start) + k, r))), key=lambda q: q[:2])
                hangs = JAW_HANG if graze and g == ("＞" if side == "left" else "＜") else 0
                if best[0] <= JAW_NEAR + hangs and best[3]["lean"] is not None and abs(best[3]["lean"]) <= JAW_TILT + 3 * hangs:
                    got.append({"mark": g, "x": best[2], "far": best[0], "lean": best[3]["lean"]})
            out.append({"row": r, "side": side, "from": on[0][0], "to": on[-1][0], "tall": on[-1][1] - on[0][1], "hidden": sum(p[2] for p in on) * 2 > len(on),
                        "marks": sorted(got, key=lambda q: q["far"] + abs(q["lean"]) / 6)})
    return out


def chins_here(font, state: dict) -> list[int]:
    """The chin forms of the list whose first and last mark can both lie on this jaw, in the row of the tip or the one above."""
    fits, low, out = {(q["row"], q["side"]): {m["mark"] for m in q["marks"]} for q in jaw_fits(font, state)}, int((state["jaw_line"]["left"][-1][1] * LINE_HEIGHT - 1) // LINE_HEIGHT), []
    for i, form in enumerate(steps()["parts"]["jaw"]["slots"]["chin"], 1):
        marks = [m.group() for m in JAW_MARK.finditer(form["show"])]
        if any(marks[0] in fits.get((r, "left"), ()) and marks[-1] in fits.get((r, "right"), ()) for r in (low - 1, low)):
            out.append(i)
    return out


def small_face(state: dict) -> bool:
    """A jaw of few rows: eyes of one row, or a chin tip at most 4.6 rows under the lower eye."""
    if any(t.get("rows") == "1" for t in eye_types(state).values()):
        return True
    return bool(state.get("eyes") and state.get("jaw_line")) and state["jaw_line"]["left"][-1][1] - parse_eyes(*state["eyes"])["row"] <= 4.6


def small_jaw_lines(font, state: dict) -> list[str]:
    """What a jaw of few rows asks for: where the cheek turns with no row between, and how the space between the two bent marks closes."""
    fits, out = {(q["row"], q["side"]): q for q in jaw_fits(font, state) if not q["hidden"]}, []
    for (r, side), q in fits.items():
        up, run = fits.get((r - 1, side)), abs(q["to"] - q["from"])
        if up and up["tall"] >= 14 and q["tall"] >= 14 and abs(up["to"] - up["from"]) <= 10 and run >= 15:
            out.append(f"  Small face, {side} cheek: {abs(up['to'] - up['from']):.0f} dots in R{r - 1:02d}, {run:.0f} in R{r:02d}, no row between for the turn. One mark in R{r:02d} that bends in itself ({'`込､`' if side == 'left' else '`ｲ` `イ`'}), no bare slash")
    return out + ["  Small face, closing: starts of the two bent marks 55-71 dots apart: `＞＜` in the next row. 85-100: on a turned or tilted head `＞` and `_／`, open between them; facing front `＞　＜` where the line has them, or one more row of `＼ ／` first"]


def bare_cheeks(state: dict, tokens: dict) -> str:
    """One-row eyes and a jaw of nothing but straight strokes on both cheeks: a diamond."""
    if not state.get("jaw_line") or not any(t.get("rows") == "1" for t in eye_types(state).values()):
        return ""
    ink = "".join(t for items in tokens.values() for _, t in items)
    if "＼" not in ink or "／" not in ink or JAW_BENT & set(ink):
        return ""
    return ("a small face, and both cheeks are bare slashes: a diamond. The turn has no row of its own here, so one mark has to bend in itself: "
            "`込､` on the left, `ｲ` or `イ` on the right (`face --jaw` names the row)")


def jaw_offer(font, state: dict) -> str:
    """The jaw of the source row by row with the marks that can lie on it, for the first drawing."""
    out = ["The jaw row by row: dots it runs towards the chin, and the marks whose stroke can lie on it, each with its x (offers, no ranking):"]
    for q in jaw_fits(font, state):
        run = abs(q["to"] - q["from"])
        out.append(f"  R{q['row']:02d} {q['side']:<5} {run:2.0f} dots" + (f" in {q['tall']:.0f} of the 18 of this row" if q["tall"] < 14 else "") + ": " + (
            "behind the hair, no mark" if q["hidden"] else "  ".join(f"`{m['mark']}` {m['x']}" for m in q["marks"]) or "no single mark: it only grazes the row, or the next row takes it")
                   + (", nearly level: a mark where it turns (`" + ("＼__" if q["side"] == "left" else "__／") + "`), the rest stays open" if not q["hidden"] and run >= JAW_FLAT - 4 else ""))
    deep = (state["jaw_line"]["left"][-1][1] * LINE_HEIGHT - 1) % LINE_HEIGHT + 1
    if deep < 7:
        low = int((state["jaw_line"]["left"][-1][1] * LINE_HEIGHT - 1) // LINE_HEIGHT)
        out.append(f"  The tip reaches only {deep:.0f} dots into R{low:02d}. `＞＜` there hangs {7 - deep:.0f} dots lower than the source; or close at the foot of R{low - 1:02d}: `_／` on the right, `＼__` or the bent mark on the left. Lay both at 1x")
    if small_face(state):
        out += small_jaw_lines(font, state)
    if can := chins_here(font, state):
        out.append(f"  Chin forms of `rules jaw` that can lie here: {', '.join(map(str, can))}")
    else:
        out.append("  No chin form of the list lies here: the last mark of the left cheek and `_／` close it in the row of the tip (`pick jaw chin='shape=>reason'`)")
    return "\n".join(out + ["Draw ONE jaw out of these, every mark joining the one above it. Then change one mark at a time and compare; a mark from outside this list needs a reason you can see in the source"])


def jaw_joins(font, state: dict) -> tuple[list[str], set]:
    """Marks of one cheek that do not meet the one above or below, and (row, side) of those that meet every neighbour they have."""
    if not (state.get("jaw_line") or state.get("eyes")):
        return [], set()
    eyes = parse_eyes(*state["eyes"]) if state.get("eyes") else None
    tip = state["jaw_line"]["left"][-1][0] if state.get("jaw_line") else (eyes["le"][1] + eyes["re"][0]) / 2
    rows = {r: [(x + str_width(font, t[:m.start()]), m.group()) for x, t in items for m in re.finditer(r"込､|\)>｡|[^ 　.:_｡､-]", t)] for r, items in part_tokens(state, "jaw").items()}
    out, good = [], set()
    for side, table in JAW_JOINS.items():
        line = {}  # row: (mark that goes on downwards, mark that comes from above)
        for r, marks in rows.items():
            mine = [q for q in marks if (q[0] + str_width(font, q[1]) / 2 < tip) == (side == "left")]
            if mine:
                line[r] = (mine[-1], mine[0]) if side == "left" else (mine[0], mine[-1])
        meets = {r: table.get((line[r][0][1], line[r + 1][1][1])) for r in line if r + 1 in line}
        off = {r: line[r + 1][1][0] - line[r][0][0] for r, w in meets.items() if w and not w[1] <= line[r + 1][1][0] - line[r][0][0] <= w[2]}
        good |= {(r, side) for r in line if (near := [q for q in (r - 1, r) if q in meets]) and all(meets[q] and q not in off for q in near)}
        for r, d in off.items():  # name the miss, then what would stand there instead: at the lower mark, or at the upper one when the line ends below
            q = next((q for q in (r + 1, r) if q - 1 in line and q + 1 in line), None)
            above, below = (line[q - 1][0], line[q + 1][1]) if q else ((0, ""), (0, ""))
            fits = [(m, max(above[0] + u[1], below[0] - w[2]), min(above[0] + u[2], below[0] - w[1])) for (p, m), u in table.items() if p == above[1] and (w := table.get((m, below[1])))]
            fits = [f"`{m}` x={lo}" + (f"..{hi}" if hi > lo else "") for m, lo, hi in fits if lo <= hi]
            out.append(f"R{r + 1:02d} `{line[r + 1][1][1]}` ({side}) stands {d:+d} dots from `{line[r][0][1]}` above it; the eye runs on at {meets[r][1]:+d} to {meets[r][2]:+d}"
                       + (f". In R{q:02d} joins above and below: " + ", ".join(fits) if fits else ""))
    return out, good


def jaw_off_line(font, state: dict) -> str:
    """A cheek that joins well but does not run along the jaw of this face."""
    marks, bad, joined = jaw_follow(font, state), [], jaw_joins(font, state)[1]
    for m in marks:
        where = f"R{m['row']:02d} `{m['mark']}` ({m['side']})"
        if abs(m["lean"]) > (JAW_LEAN_JOINED if (m["row"], m["side"]) in joined else JAW_LEAN):
            bad.append(f"{where} stands {abs(m['lean']):.0f} degrees {'steeper' if m['lean'] > 0 else 'flatter'} than the jaw there"
                       + (" (a chin tip is round: read it with 3 or 4 more points before you change the mark)" if m["mark"][0] in "＞＜" and m["lean"] < 0 else ""))
        elif not -JAW_OFF <= m["off"] <= JAW_OUT and any(o["side"] == m["side"] and abs(o["row"] - m["row"]) == 1 and abs(o["off"]) <= JAW_ON for o in marks):
            bad.append(f"{where} lies {abs(m['off']):.0f} dots {'outside' if m['off'] > 0 else 'inside'} the jaw while the mark beside it lies on it: the line breaks there")
    return "; ".join(bad) + (". Go along the drawn jaw row by row: which height and slope has it here, and which mark has its stroke at that height? Among those take the one that joins the mark above" if bad else "")


def rule_fault(font, state: dict, part: str, rule: dict) -> str:
    """What breaks this rule in the drawing, '' when it is kept. Only rules a program can judge end up here."""
    tokens = part_tokens(state, part)
    rows, check = part_text(font, tokens), rule.get("check")
    if part == "tone":
        return tone_fault(font, state, check)
    if rule["kept"] == "pick":
        if rule["slot"] not in state.get("picks", {}).get(part, {}):  # drawn before this choice existed
            return f"no form chosen for {rule['slot']}: aa_tool.py pick {part}"
        form, picks = picked_form(part, rule["slot"], state["picks"][part][rule["slot"]]), state["picks"][part]
        if not form["match"]:
            return ""
        span = slot_span(state, part, rule["slot"])
        mine = form_places(slot_text(font, state, part, rule["slot"]), form["match"], span)
        if not mine:
            return f"the chosen form {form['show']!r} ({rule['slot']}) is not in the drawing" + (" beside the eyes" if rule.get("where") == "beside" else "") + (f" between R{span[0]:02d} and R{span[1]:02d}" if span else "")
        for s in picks:  # one 八 cannot part the hair and end a lock as well
            other = picked_form(part, s, picks[s])
            if s != rule["slot"] and len(mine) == 1 and other["match"] and form_places(slot_text(font, state, part, s), other["match"], slot_span(state, part, s)) == mine:
                return f"{form['show']!r} at R{min(mine)[0]:02d} already serves as {s}; {rule['slot']} needs its own"
        return ""
    if check == "spot":
        spot, fr = state.get("spot"), state.get("framing") or {}
        if not spot:
            return "this canvas was not framed from an eye spot: eyetype -> eyespot -> look -> eyespot --move N -> look -> frame --spot spots.json --take N --why '...'"
        same = all(abs(fr.get(k, 0) - spot["place"][k]) < 1e-6 for k in ("turn", "scale")) and abs((fr.get("dy", 0) - spot["place"]["dy"]) % LINE_HEIGHT) < 1e-6
        return "" if same else "the picture was moved after the eye spot was taken"
    if check == "eye_type":
        waits = set(state.get("eye_types", {}).get("boxes", {})) - set(eye_types(state))
        if eye_types(state) and not waits:
            return "" if state.get("eye_places") or not spot_points(state) else "the places of these eyes were not looked at one by one: eyeparts --file <canvas>, open the sheet, then choose glyph by glyph"
        return "" if not (state.get("image") or state.get("lineart")) else (
            "nobody has said yet what kind of eyes these are: eyetype --file <canvas> --box-l x0,y0,x1,y1 --box-r x0,y0,x1,y1 (in dots), look at the sheet, then --is-l / --is-r")
    if check in ("lid", "iris"):
        return "; ".join(w for w in (eye_fault(side, q, check) for side, q in zip(("left", "right"), eye_measures(font, state))) if w)
    if check == "eyes_first":
        return "" if state.get("eyes") or eyes_unmeasured(state) else "the eyes are not registered (`face --eye-l --eye-r`)"
    if check == "jaw_line":  # hair tips that stick into the face were taken for the edge of the cheek
        return "" if state.get("jaw_line") or not (state.get("image") or state.get("lineart")) else (
            "the jaw of the source was not read yet: face --jaw 'x,row x,row ... | x,row ...', both sides from beside the eye to the chin tip, h after a point that hair hides (222,15.4h)")
    if check == "crumbs":
        return next((f"R{r:02d} {s!r}" for r, s in rows.items() if CHIN_CRUMBS.search(s)), "")
    if check == "stray_tip":
        r = find_form(rows, picked_form(part, "chin", state["picks"][part]["chin"])["match"])
        tip = max((r + len(picked_form(part, "chin", state["picks"][part]["chin"])["match"]) - 1) if r is not None else 0, 0)
        return next((f"R{q:02d} has `＞` {tip - q} rows above the chin tip" for q, s in rows.items() if "＞" in s and tip - q > 1), "")
    if check == "diamond":
        return straight_cheeks(font, tokens) or bare_cheeks(state, tokens)
    if check == "band":
        return next((f"R{r:02d} {s.strip(' 　.')!r}: every stroke of a band is level, so it lies beside the jaw without its slope and reads as cloth. Close with a corner and leave the rest open (`＼__　＜`)"
                     for r, s in rows.items() if JAW_BAND.search(s)), "")
    if check == "follow":
        return jaw_off_line(font, state)
    if check == "narrowing":
        if not state.get("eyes"):  # hidden or single eye: no middle to measure from
            return ""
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
    if check == "angles":
        bad = [f"R{r:02d} {t!r}" for r, items in sorted(tokens.items()) for _, t in items if bare_angles(t)]
        return f"{', '.join(bad[:6])}: {NO_ANGLE}" if bad else ""
    if check == "curves":
        last = max(tokens, default=-1)
        bad = thrown_curves([placed_glyphs(font, tokens.get(r, [])) for r in range(last + 1)])
        return f"{', '.join(f'R{r:02d} {c} x={x}' for r, x, c in bad[:8])}: no line turns there; draw the slope it has (another curved mark is no repair)" if len(bad) > CURVES_MOST else ""
    if check == "tips":
        tips = sum(len(LOCK_TIP.findall(s)) for s in rows.values()) + sharp_points(font, tokens)
        return f"only {tips} lock(s) fork (八, 人) or end in 乂 or in a point (`＼` over `￣￣`, `＿／`)" if len(rows) > 10 and tips < 3 else ""
    if check == "cheek_tips":
        blunt = blunt_cheeks(font, parse_eyes(*state["eyes"]), tokens) if state.get("eyes") else []
        if len(blunt) < 2 and not any(side == "left" and "彡" in s for _, _, s, side in blunt):
            return ""
        return ", ".join(f"R{r:02d} x={x} {s!r}" for r, x, s, _ in blunt) + ": blunt. " + (
            "Left cheek: `＼` (or `＼_`), and in the next row `￣￣` whose right end passes the foot of `＼` by 0-20d. Right cheek: `＿_／`, or `／` with `￣￣` below. Also `∧`, `八`")
    if check == "faint_share":
        share, pairs = faint_share(["　".join(s for _, s in i) for i in tokens.values()]), dotted_pairs(font, tokens)
        out = [f"{share:.0%} of its slanted and upright strokes are dotted marks (`‘,` `‘i,` `` `､ `` ...): solid ones first where strands crowd beside the eye and cheek, the bend of a lone line on white may stay"] if share > FAINT_MOST else []
        if len(pairs) > PAIRS_MOST:
            out.append(f"dotted marks side by side in {len(pairs)} places: " + ", ".join(f"R{r:02d} x={a} and {b}" for r, a, b in pairs[:8]) + ". Keep one of each pair, the other line goes solid")
        return "; ".join(out) if len(rows) > 10 else ""
    if check == "clump":
        eyes = parse_eyes(*state["eyes"]) if state.get("eyes") else None
        row = rails(font, {r: i for r, i in tokens.items() if not eyes or eyes["row"] - 10 <= r <= eyes["row"] + 15})
        return f"{len(row)} times `{row[0][0]}` side by side for {TALL} rows and more, " + ", ".join(f"R{r:02d} x={x} ({n})" for _, r, x, n in row) + ": a fence, no strands. Beside the face let each fork or end in a row of its own; in the wide white let the line bend, come back and close with its neighbour in one point" if len(row) > ROW_MOST else ""
    if check == "faint_run":
        faint = {r: {x + str_width(font, t[:m.start()]) for x, t in items for m in re.finditer("‘,", t)} for r, items in tokens.items()}

        def length(r, x, n=1):
            return max((length(r + 1, z, n + 1) for z in faint.get(r + 1, ()) if abs(z - x - 6) <= 3), default=n)
        return next((f"`‘,` runs over {length(r, x)} rows from R{r:02d} x={x}" for r in faint for x in sorted(faint[r]) if length(r, x) > 10), "")
    if check in ("one_dot", "long_lines", "slides", "slope", "treads"):
        lines = assemble_canvas_rows(font, load_fonts()[1], state)[0]

        def mine(r, x):
            return any(a - 2 <= x < a + str_width(font, t) + 2 for a, t in tokens.get(r, []))
        if check == "slope":
            knees = [hit for hit in knees_report(font, lines) if mine(hit[0], hit[1])]
            if len(knees) <= KNEE_LINES and all(hit[2] < 3 for hit in knees):
                knees = []
            return "\n     ".join([stairs_words(*hit) for hit in stairs_report(font, lines) if mine(hit[0], hit[1])] + [knee_words(*hit) for hit in knees])
        if check == "treads":  # one line belongs to one part: a ribbon's tail that ends where the hair begins is not a stair
            lines = assemble_canvas_rows(font, load_fonts()[1], {**state, "row_items": {str(r): [[x, t] for x, t in v] for r, v in tokens.items()}})[0]
            return "\n     ".join(tread_words(*hit) for hit in tread_report(font, lines) if mine(hit[0], hit[2]))
        if check == "one_dot":
            hits = [w for w in one_dot_report(font, lines)["wobbles"] if mine(w[0], w[1])]
            return "; ".join(f"R{r:02d} x={x} should be x={to}" for r, x, to in hits) if len(hits) > rule.get("allow", 0) else ""
        if check == "slides":
            rep = steady_report(font, lines)
            hits, of = [h for h in rep["slides"] if mine(h[0], h[1])], sum(mine(r, x) for r, x in rep["uprights"])
            spots = "; ".join(f"R{h[0]:02d} x={h[1]}" for h in hits[:8]) + (" ..." if len(hits) > 8 else "")
            return f"{len(hits)} of {of} upright strokes stand 2+ dots beside the one above: {spots}" if len(hits) > max(2, .15 * of) else ""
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
    if check in ("faint_lead", "open_end", "twin_v"):
        return hand_fault(font, tokens, rows, check)
    raise ValueError(f"{rule['id']}: no check called {check!r}")


TONES = {"blank": "비움", ". . .": "아주 옅은 점", ": : :": "옅은 점", ";';'": "비치는 천, 망사", ".: .:": "옅은 점 두 개씩", "::::": "촘촘한 점 (`.:.:`, `.::.`도)", "i:": "검은 것", "ﾆ": "`=`계 (`ﾆﾆ`, `ニニ`)", "shade": "몸의 음영을 점으로만"}
TONE_NEAR = 24  # dots between two tones that still lie side by side
FACE_PARTS = ("eyes", "jaw", "mouth")


def tone_kind(text: str) -> str:
    """The texture a piece of tone reads as; '' when it is too short to tell."""
    marks = re.sub(r"[ 　]", "", text)
    if re.search("[iｉ]", marks):
        return "i:"
    if re.search("[ﾆニ二]", marks):
        return "ﾆ"
    if len(marks) >= 3 and set(marks) == set(";'"):
        return ";';'"
    if len(marks) < 3 or set(marks) - set(".:"):
        return ""
    if re.search(r"(?:^| )\.: \.", text):
        return ".: .:"
    if len(re.findall(r"[.:](?=[.:])", text)) >= len(marks) / 2:
        return "::::"
    colons = marks.count(":") * 2
    return "" if colons == len(marks) else ": : :" if colons > len(marks) else ". . ."


def token_places(font, items: list, line: str) -> list[tuple[int, int, str]]:
    """Where the pieces of a row really stand: from dot, to dot, the piece as it is stored."""
    out, at = [], 0
    for x, t in sorted(items, key=lambda i: i[0]):
        hits = [(abs(str_width(font, line[:m.start()]) - x), m.start(), v) for v in VERTICAL_WIDTH_SWAPS.get(t, [t]) for m in re.finditer(re.escape(v), line) if m.start() >= at]
        if hits:
            _, i, v = min(hits)
            out.append((str_width(font, line[:i]), str_width(font, line[:i + len(v)]), t))
            at = i + len(v)
    return out


def pieces_stand(font, items: list, line: str) -> list[tuple[int, int, str, str]]:
    """Where the owned pieces of a row really stand in `line`: from dot, to dot, the piece, its part."""
    items, out, i = sorted(items, key=lambda o: o[0]), [], 0
    for a, b, t in token_places(font, [[x, t] for x, t, _ in items], line):
        while items[i][1] != t:
            i += 1
        out.append((a, b, t, items[i][2]))
        i += 1
    return out


def strokes_slid(font, owner: dict, was: list[str], state: dict, now: list[str], least: int = 2) -> list[tuple[int, str, int, int, str]]:
    """Strokes that stand in both drawings, `least` dots or more apart: (row, stroke, then, now, part). `owner` and `was` are the drawing before.
    Measured on the drawn rows: a stroke 1 dot left of its mark before and 1 dot right of it now has moved by 2, though nobody touched it."""
    out = []
    for r in sorted(owner, key=int):
        if int(r) >= min(len(was), len(now)) or was[int(r)] == now[int(r)]:
            continue
        a, b = ([(q, o) for q, _, o, p in pieces_stand(font, items.get(r, []), lines[int(r)]) if p.partition(":")[0] != "tone"] for items, lines in ((owner, was), (state.get("owner", {}), now)))
        own = {(x, t): owner_of({"owner": owner}, int(r), x, t) for x, t, _ in owner[r]}
        for x, t in a:
            near = min((y for y, u in b if u.replace("l", "|") == t.replace("l", "|")), key=lambda y: abs(y - x), default=None)
            if near is not None and least <= abs(near - x) <= 6:
                out.append((int(r), t, x, near, next((p for (k, u), p in own.items() if u == t and abs(k - x) <= 3), "")))
    return out


def since_then(font, state: dict, lines: list[str], least: int = 2) -> list[tuple[int, str, int, int, str]]:
    """How far the strokes stand from their place in the drawing the user approved."""
    return strokes_slid(font, state.get("approved_ink", {}), state["approved_lines"], state, lines, least) if state.get("approved_lines") else []


def slid_note(font, hits: list, when: str) -> str:
    if not hits:
        return ""
    zones = ",".join(f"{r}:{max(0, min(min(q[2], q[3]) for q in hits if q[0] == r) - 2)}..{max(max(q[2], q[3]) + str_width(font, q[1]) for q in hits if q[0] == r) + 2}" for r in sorted({q[0] for q in hits}))
    return (f"[SLID] strokes that stand 2 dots or more beside their place {when}: " + "; ".join(f"R{r:02d} {t} {x} -> {y} ({p})" for r, t, x, y, p in hits[:8]) + (" ..." if len(hits) > 8 else "")
            + f". What was added to the row pushes them, if you did not move them yourself: give that another dot, or hold them with `canvas lock --zones '{zones}' --from-aa <the text exported before>`")


def sunk_lines(font, state: dict) -> list[tuple[int, int, str]]:
    """Dotted lines that have a dense tone on both sides in five rows or more: (first row, last row, what to say).
    Diary: of 100 dotted lines between dense tones one goes on that long, of 85 lines of `V/` `/∧` `/,` seven do."""
    at, out = {}, []
    dense = lambda t, p: p.partition(":")[0] == "tone" and tone_kind(t) in ("::::", "i:", "ﾆ")
    for r, items in state.get("owner", {}).items():
        row = sorted(items, key=lambda o: o[0])
        for i, (x, t, p) in enumerate(row):
            if DOTTED.fullmatch(t):
                a, b = row[i - 1] if i else None, row[i + 1] if i + 1 < len(row) else None
                at.setdefault(int(r), []).append((x, t, bool(a and b and dense(*a[1:]) and dense(*b[1:]) and x - a[0] - str_width(font, a[1]) <= 8 and b[0] - x - str_width(font, t) <= 8)))
    for r in sorted(at):
        for q in at[r]:
            if any(1 <= q[0] - y <= 12 for y, _, _ in at.get(r - 1, [])):
                continue
            run = [q]
            while (nxt := next((o for o in at.get(r + len(run), []) if 1 <= o[0] - run[-1][0] <= 12), None)):
                run.append(nxt)
            if (n := sum(o[2] for o in run)) >= 5:
                last = r + len(run) - 1
                out.append((r, last, f"[SUNK] R{r:02d}..R{last:02d}, the dotted line from x={q[0]} to x={run[-1][0]}: it has a dense tone on both sides in {n} rows and goes under there. "
                                     "The artist takes a solid pair for so long a line: `/∧` or `V/`, its peak on the source line. Compare at 1x"))
    return out


def tone_layers(state: dict) -> dict[int, list[tuple[int, str, str]]]:
    """Per row: where each piece of tone starts, what it is, and the object it belongs to (`tone:hood` -> 'hood')."""
    return {int(r): sorted((x, t, p.partition(":")[2]) for x, t, p in items if p.partition(":")[0] == "tone")
            for r, items in state.get("owner", {}).items() if any(p.partition(":")[0] == "tone" for _, _, p in items)}


def tone_meets(font, state: dict) -> list[tuple[int, str, str, bool]]:
    """Two objects with a tone each, side by side in a row or one above the other: (row, one, other, a line stands between)."""
    out, rows = [], tone_layers(state)
    for r, items in rows.items():
        lines = [x for x, t, p in state["owner"][str(r)] if p.partition(":")[0] != "tone"] + [x for x, t in state["row_items"].get(str(r), []) if not owner_of(state, r, x, t)]
        for (x, t, a), (y, _, b) in zip(items, items[1:]):
            end = x + str_width(font, t)
            if a != b and y - end <= TONE_NEAR:
                out.append((r, a, b, any(end - 2 <= k < y for k in lines)))
        for x, t, a in items:
            for y, u, b in rows.get(r + 1, []):
                if a != b and min(x + str_width(font, t), y + str_width(font, u)) - max(x, y) >= 12:
                    out.append((r, a, b, True))  # rows are apart by themselves
    return out


def tone_fault(font, state: dict, check: str) -> str:
    """The rules of the tone a program can judge (T1 to T5)."""
    plan, rows = state.get("picks", {}).get("tone", {}), tone_layers(state)
    if check == "one_tone":
        bad = []
        for name in sorted({p for items in rows.values() for _, _, p in items}):
            if name not in plan:
                bad.append(f"no tone chosen for {name or 'a tone without a name'!r}: --part tone:<object>, after pick tone '<object>=<tone>=>why'")
            elif plan[name] != "shade":
                odd = [f"R{r:02d} {t!r}" for r, items in rows.items() for x, t, p in items if p == name and tone_kind(t) not in ("", plan[name]) and t != tone_fill(str_width(font, t), plan[name])]
                bad += [f"`{name}` was given `{plan[name]}` but holds {', '.join(odd[:4])}"] if odd else []
        return "; ".join(bad)
    if check == "neighbours":
        seen = {}
        for r, a, b, _ in tone_meets(font, state):
            if plan.get(a) == plan.get(b) != "shade":
                seen.setdefault(tuple(sorted((a, b))), []).append(r)
        return "; ".join(f"`{a}` and `{b}` both carry `{plan.get(a)}` and touch in {len(r)} places from R{r[0]:02d}" + (": of two dark objects one takes `ﾆ`, the other `i:`" if plan.get(a) in ("i:", "ﾆ") else "")
                         for (a, b), r in seen.items() if len(r) >= 3)
    if check == "fenced":
        open_ = [f"R{r:02d} `{a}` | `{b}`" for r, a, b, line in tone_meets(font, state) if not line]
        return f"no line between {len(open_)} neighbours: {', '.join(open_[:5])}" if len(open_) > 2 else ""
    if check in ("flush", "face_still"):
        lines = assemble_canvas_rows(font, load_fonts()[1], state)[0]
    if check == "flush":
        ends, loose = 0, []
        for r in rows:
            put, tones = token_places(font, state["row_items"].get(str(r), []), lines[r]), {t for _, t, _ in rows[r] if tone_kind(t)}
            for i, (x, y, t) in enumerate(put):
                if t in tones:
                    for gap in ([x - put[i - 1][1]] if i else []) + ([put[i + 1][0] - y] if i + 1 < len(put) else []):
                        ends += 1
                        if 5 < gap <= 16:
                            loose.append(f"R{r:02d} x={x}")
        return f"{len(loose)} of {ends} ends stop 6 to 16 dots short of the line: {', '.join(loose[:6])}" if len(loose) > max(3, .15 * ends) else ""
    if check == "face_still":
        moved = []
        for r, at, v in state.get("face_held", []):
            if not any(str_width(font, lines[int(r)][:m.start()]) == at for m in re.finditer(re.escape(v), lines[int(r)])):
                moved.append(f"R{int(r):02d} {v!r} was at x={at}")
        return "; ".join(moved)
    raise ValueError(check)


def pin_face(font, state: dict, lines: list[str]) -> list[int]:
    """Hold eyes, jaw and mouth where the approved picture shows them: a row that takes a fill is spaced anew. Returns the rows it could not find them in."""
    for r, items in state.get("owner", {}).items():
        for x, t, p in items:
            if p.partition(":")[0] in FACE_PARTS and [x + 1, x + str_width(font, t) - 1] not in state["locked_zones"].setdefault(r, []):
                state["locked_zones"][r].append([x + 1, x + str_width(font, t) - 1])
    state["locked_zones"] = {r: z for r, z in state["locked_zones"].items() if z}
    missing = record_lock_pins(font, state, lines)
    state["face_held"] = [[r, at, v] for r, pins in state.get("locked_pins", {}).items() for x, tok, at, v in pins if owner_of(state, r, x, tok).partition(":")[0] in FACE_PARTS]
    return missing


def tone_fill(width: int, tone: str) -> str:
    """One stretch of a tone, exactly `width` dots wide, with the leftover dots placed as in the diary; '' when this width does not come out even.
    Diary: `i:` with 1 dot over takes one wide `ｉ` near its end (234 of 248), with 2 over a blank on the right (313 of 388, else two `ｉ`);
    dense dots with 2 over take a blank on the right (10 to 1, outline or not), with 1 over a blank on each side;
    `.: ` is as wide as `　`; what is left over goes to the right end, as a blank or as more dots (16 diary works, 45 times `.: .:`, 25 times `.: .: ` between two lines);
    `ﾆ` comes in steps of 5 with one `ニ`, 3 over take a `:` at the right end (187 of 1,416), and `二` is hardly used (6)."""
    if tone == "i:":
        n, wide = divmod(width, 3)
        if wide == 2 and width >= 8:
            return "".join("i:"[i % 2] for i in range((width - 5) // 3)) + " "
        spots = [i for i in range(n) if i % 2 == 0][-wide:] if wide else []
        return "" if n < 2 or len(spots) < wide else "".join(":" if i % 2 else "ｉ" if i in spots else "i" for i in range(n))
    if tone == "ﾆ":
        for end in ("", ":"):
            rest = width - 3 * len(end)
            if rest >= 10 and rest % 5 == 0:
                return ("ﾆ" * (rest // 10) if rest % 10 == 0 else "ﾆ" * ((rest - 15) // 10) + "ニ") + end
        return ""
    if tone in ("::::", ";';'"):
        for blank in (0, 1, 2):
            rest = width - 5 * blank
            if rest >= 3 and rest % 3 == 0:
                return " " * (blank == 2) + ("::" if tone == "::::" else ";'") * (rest // 6) + tone[0] * (rest // 3 % 2) + " " * (blank > 0)
        return ""
    if tone == ".: .:":
        thin = {10: 2, 7: 3, 4: 4}.get(width % 11, 0)  # `.:.:.:.` at the end looks like a stain: spread a few single `. ` over the stretch instead
        pairs = (width - 5 - 8 * thin) // 11
        if thin and pairs >= max(1, thin - 1):
            slots = thin + pairs
            single = {round((i + 1) * slots / thin) - 1 for i in range(thin)}
            return " " + "".join(". " if i in single else ".: " for i in range(slots))
        lead, end, least = {0: ("", "", 11), 1: ("", ".:.:", 12), 2: (" ", ". ", 24), 3: ("", ".", 14), 4: ("", ".:.:.", 15), 5: (" ", ".: ", 16), 6: ("", ".:", 6),
                            7: ("", ".:.:.:", 18), 8: ("", ". ", 19), 9: ("", ".:.", 9), 10: ("", ".:.:.:.", 21)}[width % 11]
        return "" if width < least else lead + ".: " * ((width - sum(3 if c in ".:" else 5 for c in lead + end)) // 11) + end
    dot, other = tone[0], "." if tone[0] == ":" else ":"
    n, over = divmod(width, 8)
    if n:
        if over == 3:
            return " ".join([dot] * (n + 1))
        if over in (0, 5):
            return " " * (over == 5) + " ".join([dot] * n) + " "
        if over == 6:  # one more mark beside the last
            return " ".join([dot] * (n + 1)) + other
        if over == 1 and n > 1:
            return other + " ".join([dot] * n) + other
    return ""


def clots(text: str) -> bool:
    """The leftover dots of `.: .:` stand in a lump at the right end (`.: .: .:.:.`), which looks like a stain at real size."""
    return bool(re.search(r"\.: ", text) and re.search(r"[.:]{4,}", text))


def reaches(width: int, tone: str) -> bool:
    """The tone runs from stroke to stroke without a blank on both sides or a clot of leftover dots.
    Diary, `.: .:` between two strokes: 65 of 94 gaps are 11n or 11n+6 dots wide, so the stroke was put where the tone fits."""
    return width % 11 in (0, 6) if tone == ".: .:" else width % 3 != 1 if tone == "::::" else True


def cmd_fill(args):
    """Tone for the gaps between lines that hold the given points, cut to fit; writes a patch for `canvas set`."""
    font, f_msp = load_fonts()
    state, name = load_state(args.file), args.object
    tone = state.get("picks", {}).get("tone", {}).get(name)
    if tone in (None, "blank", "shade"):
        raise SystemExit(f"{REFUSED}`{name}` " + ("has no tone yet: aa_tool.py pick tone --file " + args.file + f" '{name}=<tone>=>why'" if tone is None else f"was given `{tone}`; there is nothing to fill"))
    bare = json.loads(json.dumps(state))
    for r, items in tone_layers(state).items():
        gone = {(x, t) for x, t, p in items if p == name}
        bare["row_items"][str(r)] = [[x, t] for x, t in bare["row_items"][str(r)] if (x, t) not in gone]
    lines, rows, odd, aside = assemble_canvas_rows(font, f_msp, bare)[0], {}, [], []
    points, pushed = {}, {}  # `pushed`: row -> (which stroke gave way last, by how much); the next gap takes it back, or the dots add up over the row
    for chunk in filter(None, (c.strip() for c in args.at.split(";"))):
        span, _, xs = chunk.partition(":")
        first, _, last = span.partition("..")
        for r in range(int(first), int(last or first) + 1):
            points.setdefault(r, set()).update(int(v) for v in xs.split(","))
    for r in sorted(points):
        for x in sorted(points[r]):
            drawn = [(k, k + str_width(font, t)) for k, t in sorted(bare["row_items"].get(str(r), []), key=lambda i: i[0])]
            shown = [(a, b) for a, b, _ in token_places(font, bare["row_items"].get(str(r), []), lines[r])] if r < len(lines) else []
            gaps = []
            for runs in (drawn, shown):  # the places on the drawing first; without the tone a blank may have pushed a stroke 1 or 2 dots off
                left, right = max((b for _, b in runs if b <= x), default=0), min((a for a, _ in runs if a >= x), default=None)
                if right is not None and not any(a < x < b for a, b in runs):
                    gaps.append((left, right, sum(b <= x for _, b in runs) - 1))
            if not gaps:
                odd.append(f"R{r:02d} x={x}: " + ("stands on a line" if any(a < x < b for a, b in drawn) else "has no line on its right; close the outline first"))
                continue
            left, right, n = min(gaps, key=lambda g: (not tone_fill(g[1] - g[0], tone), tone_fill(g[1] - g[0], tone).strip(" ") != tone_fill(g[1] - g[0], tone)))
            beside, beyond = (next((t for k, t in bare["row_items"][str(r)] if edge(k, t)), "") for edge in
                              (lambda k, t: k + str_width(font, t) == left, lambda k, t: k == right))
            face = [owner_of(state, r, x0, t).partition(":")[0] in FACE_PARTS for x0, t in ((left - str_width(font, beside), beside), (right, beyond))]
            left += pushed[r][1] if n >= 0 and pushed.get(r, (-1,))[0] == n else 0
            text, at, gave = tone_fill(right - left, tone), left, 0
            if left == 0:
                odd.append(f"R{r:02d} x={x}: no line on its left, taken from the edge of the picture; right only if the object is cut off there")
            if text and left and not reaches(right - left, tone):  # a neighbour can give way by one dot, but an upright on the right stays in its column, and the face stays put
                even = [d for d in (1, -1) if reaches(right - left + d, tone)] or [d for d in (-1, 1) if clots(text) and not clots(tone_fill(right - left + d, tone))]
                for d in even:
                    swap = beside.endswith("|" if d > 0 else "l") and not face[0]
                    if tone_fill(right - left + d, tone) and (swap or not face[1] and beyond[:1] not in ("", *"|lｌ[]")):
                        text, at, gave = tone_fill(right - left + d, tone), left - d if swap else left, 0 if swap else d
                        aside.append(f"R{r:02d} x={right if not swap else left}")
                        break
            if not text or left == 0 and text.startswith(" "):  # one dot more or less: `|` and `l` trade places, or the stroke on the right gives way
                for d in (1, -1) if not beside.endswith("l") else (-1, 1):
                    swap = beside.endswith("|" if d > 0 else "l") and not face[0]
                    text = tone_fill(right - left + d, tone) if swap or not face[1] else ""
                    if text and left == 0 and text.startswith(" "):  # no row starts with a halfwidth space
                        text = ""
                    if text:
                        at, gave = left - d if swap else left, 0 if swap else d
                        aside.append(f"R{r:02d} x={right if not swap else left}")
                        break
                else:
                    if face[1] and left:  # the eye stays where it is: one blank before it
                        text = tone_fill(right - left - 5, tone)
            pushed[r] = (n + 1, gave)
            if text:
                piece = [at + 5 * text.startswith(" "), text.strip(" ")]
                if args.fine and tone == "::::":
                    piece[1] = (".:" * len(piece[1]))[:len(piece[1])]
                if piece not in rows.setdefault(str(r), []):
                    rows[str(r)].append(piece)
            else:
                odd.append(f"R{r:02d} {left}..{right}: {right - left} dots are too few for `{tone}`; leave it blank or move a stroke")
    if aside:
        odd.append(f"{len(aside)} gaps do not come out even; there `|` and `l` trade places or the stroke gives way by 1 dot, so look at these lines at 1x: {', '.join(aside)}")
    Path(args.out).write_text(json.dumps({"rows": {r: sorted(v) for r, v in rows.items()}}, ensure_ascii=False), encoding="utf-8")
    print(f"{sum(map(len, rows.values()))} stretches of `{tone}` in {len(rows)} rows -> {args.out}\n" + "".join(f"  {o}\n" for o in odd)
          + f"In these rows the patch replaces all tone of `{name}`. Then: aa_tool.py canvas set --file {args.file} --patch-json {args.out} --part tone:{name}")


def cmd_gaps(args):
    """Every space between two lines, with the colour the source has there: the points `fill --at` wants."""
    font, f_msp = load_fonts()
    state = load_state(args.file)
    first, _, last = args.rows.partition("..") if args.rows else ("0", "", str(state["rows_count"] - 1))
    picture = canvas_picture(state, "color")
    zoom, groups, rows = picture.width / picture.info["dots"], [], []
    for r in range(int(first), min(int(last or first), state["rows_count"] - 1) + 1):
        inside = {(x, t): p for x, t, p in tone_layers(state).get(r, [])}
        strokes = sorted((x, x + str_width(font, t)) for x, t in state["row_items"].get(str(r), []) if (x, t) not in inside)
        for a, b in zip([0] + [e for _, e in strokes], [s for s, _ in strokes]):
            if b - a < args.least:
                continue
            box = picture.crop((int((a + 2) * zoom), int((r * LINE_HEIGHT + 4) * zoom), max(int((b - 2) * zoom), int((a + 2) * zoom) + 1), int((r * LINE_HEIGHT + 14) * zoom))).tobytes()
            colour = tuple(sorted(box[c::3])[len(box) // 6] for c in range(3))
            group = min(groups, key=lambda g: sum(abs(p - q) for p, q in zip(g[0], colour)), default=None)
            if group is None or sum(abs(p - q) for p, q in zip(group[0], colour)) > args.tol:
                group = [colour, 0]
                groups.append(group)
            group[1] += 1
            rows.append((r, (a + b) // 2, b - a, group, next((p for (x, _), p in inside.items() if a <= x < b), "")))
    named = {id(g): chr(65 + i) if i < 26 else f"Z{i - 25}" for i, g in enumerate(sorted(groups, key=lambda g: -g[1]))}
    print("Colours of the source (middle value of each gap, similar ones together): " + "  ".join(f"{named[id(g)]} #{g[0][0]:02x}{g[0][1]:02x}{g[0][2]:02x} ({g[1]})" for g in sorted(groups, key=lambda g: -g[1])))
    print("Each gap: x of its middle, width in dots, colour, =tone it holds already. A colour is a hint, no object: compare with the picture. The first gap of a row lies left of all lines.")
    for r in sorted({v[0] for v in rows}):
        print(f"  R{r:02d} " + "  ".join(f"{x}({w}){named[id(g)]}{'=' + p if p else ''}" for q, x, w, g, p in rows if q == r))


def pick_tones(state: dict, choices: list[str]):
    """Which tone each object gets. The objects have the names their layers will have."""
    plan, whys = state.setdefault("picks", {}).setdefault("tone", {}), state.setdefault("pick_why", {}).setdefault("tone", {})
    for item in choices:
        m = re.fullmatch(r"\s*([^=:\s]+)=(.+?)=>(.*)", item, re.S)
        if not m or m[2].strip() not in TONES:
            raise SystemExit(f"{REFUSED}{item!r} must read '<object>=<tone>=>why', with one of these tones: " + ", ".join(f"`{t}` {n}" for t, n in TONES.items()))
        if len(m[3].strip()) < 8:
            raise SystemExit(f"{REFUSED}`{m[1]}`: say what the object is and which neighbours the tone sets it apart from")
        plan[m[1]], whys[m[1]] = m[2].strip(), m[3].strip()


def line_rules(part: str) -> list[dict]:
    """The rules every long line keeps, whatever part it belongs to; a part leaves out those it already has under its own number."""
    return [r for r in steps()["lines"]["rules"] if part == "line" or part in r["for"]]


def part_faults(font, state: dict, part: str) -> list[tuple[dict, str]]:
    own = steps()["parts"].get(part, {}).get("rules", [])
    found = [(r, rule_fault(font, state, part, r)) for r in own + line_rules(part) if r["kept"] != "answer"]
    return [(r, w) for r, w in found if w]


THING_WEIGHT = {"plain": "보통", "strong": "진하게", "quiet": "조용히"}
THING_INSIDE = {"blank": "비움", "dots": "점", "folds": "주름 몇 줄", "repeated unit": "되풀이 무늬", "tone later": "톤은 나중"}
THING_JOB = {"parts": "strong", "steps back": "quiet", "closes": "plain"}  # what a narrow thing does, and the weight that follows
THINGS_FOR = ("body", "ornament")  # parts that wait for the sheet
THINGS_FORM = """{"things": [{"name": "scarf", "at": [21, 240], "names_it": "the knot's upper left corner and one pointed end hanging down", "front_of": "coat", "behind": "chin",
             "weight": "plain", "why": "", "inside": "folds"}],
 "narrow": [{"name": "belt", "at": [30, 260], "between": "jacket | skirt", "job": "parts", "why": "both are pale and blank there"}],
 "leave_out": "the buttons", "hardest": "scarf and coat: folds against a blank coat"}"""


def read_things(sheet: dict, rows: int) -> dict:
    """Check a thing sheet: few things, each with what names it, and a reason for every weight that is not plain."""
    things, narrow, bad = sheet.get("things") or [], sheet.get("narrow") or [], []
    if not 2 <= len(things) <= 6 or len(narrow) > 4:
        raise SystemExit(f"{REFUSED}a sheet holds two to six things and at most four narrow ones, here {len(things)} and {len(narrow)}. Leave out what needs nothing special")
    for t in things + narrow:
        name, at = str(t.get("name", "")).strip(), t.get("at")
        if not re.fullmatch(r"[^\s:,=]+", name):
            bad.append(f"{name or t!r}: a name is one word, as in --part ornament:<name>")
        if not (isinstance(at, list) and len(at) == 2 and all(isinstance(v, (int, float)) for v in at) and 0 <= at[0] < rows and at[1] >= 0):
            bad.append(f"{name}: \"at\" is [row, x in dots], a point on the thing where nothing else lies")
    for t in things:
        if len(str(t.get("names_it", "")).strip()) < 10:
            bad.append(f"{t.get('name')}: \"names_it\" says which ends, corners or straight runs make it that thing")
        if t.get("weight", "plain") not in THING_WEIGHT or (t.get("weight", "plain") != "plain" and len(str(t.get("why", "")).strip()) < 10):
            bad.append(f"{t.get('name')}: \"weight\" is one of {', '.join(THING_WEIGHT)}; what is not plain needs \"why\" a plain outline fails there")
        if not str(t.get("inside", "")).startswith(tuple(THING_INSIDE)):
            bad.append(f"{t.get('name')}: \"inside\" begins with one of {', '.join(THING_INSIDE)}")
    for t in narrow:
        if t.get("job") not in THING_JOB or "|" not in str(t.get("between", "")):
            bad.append(f"{t.get('name')}: \"between\" is 'one side | other side', \"job\" one of {', '.join(THING_JOB)}")
    names = [t.get("name") for t in things + narrow]
    bad += [f"{n}: named twice" for n in sorted({n for n in names if names.count(n) > 1})]
    if not str(sheet.get("hardest", "")).strip():
        bad.append('"hardest" names the two things that will be hardest to tell apart, and what will do it')
    if bad:
        raise SystemExit(REFUSED + "\n  ".join(bad))
    return {k: sheet.get(k) or "" for k in ("leave_out", "hardest")} | {"things": things, "narrow": narrow}


def things_text(state: dict) -> str:
    """The sheet, short enough to stand at the end of the rules of a part."""
    sheet = state.get("things")
    if not sheet:
        return ""
    out = [f"- {t['name']} (R{int(t['at'][0]):02d} x={t['at'][1]}): {t['names_it']} · in front of {t.get('front_of') or '-'}, behind {t.get('behind') or '-'} · {t.get('weight', 'plain')}"
           + (f" ({t['why']})" if t.get("why") else "") + f" · inside {t['inside']}" for t in sheet["things"]]
    out += [f"- {t['name']} (R{int(t['at'][0]):02d} x={t['at'][1]}), narrow, {t['between']}: {t['job']} -> {THING_JOB[t['job']]}" + (f" ({t['why']})" if t.get("why") else "") for t in sheet["narrow"]]
    return "\n".join(out + [f"- left out: {sheet['leave_out'] or 'nothing named'}", f"- hardest to tell apart: {sheet['hardest']}"])


def drawn_sha(state: dict) -> str:
    return hashlib.sha256(json.dumps([state.get("row_items"), state.get("things")], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def cmd_things(args):
    """What the lines have to show, decided before clothes and ornaments are drawn."""
    state = load_state(args.file)
    if args.set:
        state["things"] = read_things(json.loads(Path(args.set).read_text(encoding="utf-8")), state["rows_count"])
        save_state(args.file, state)
        print(things_text(state))
    elif state.get("things"):
        print(things_text(state))
    else:
        print(f"{part_rules('things')}\n\nAs a UTF-8 file, for: aa_tool.py things --file {args.file} --set sheet.json\n{THINGS_FORM}")


def things_report(state: dict) -> list[str]:
    """The sheet in the check list, in Korean."""
    sheet = state.get("things")
    if not sheet:
        return []
    out = ["\n## 물건 표 (그리기 전에 정한 것)"]
    for t in sheet["things"] + sheet["narrow"]:
        weight = t.get("weight", "plain") if "names_it" in t else THING_JOB[t["job"]]
        inside = next((v for k, v in THING_INSIDE.items() if str(t.get("inside", "")).startswith(k)), "")
        out.append(f"- {t['name']}: 세기 {THING_WEIGHT[weight]}" + (f", 안쪽 {inside}" if inside else "") + f" · {t.get('names_it') or t.get('between')}")
    return out


def eye_tokens(state: dict) -> list:
    """What is drawn where the eyes are registered: a chin fitted to them has to be looked at again when they move."""
    if not state.get("eyes"):
        return []
    eyes = parse_eyes(*state["eyes"])
    return [[r, x, t] for r in (eyes["row"] - 1, eyes["row"]) for x, t in state["row_items"].get(str(r), [])
            if any(a - 2 <= x <= b for a, b in (eyes["le"], eyes["re"])) and owner_of(state, r, x, t).partition(":")[0] in ("", "eyes")]


def snapshot(state: dict, part: str) -> dict:
    """What an answer or a verdict was given for."""
    return {"sha": part_sha(state, part), "base": part_base(state, part), "at": {str(r): v for r, v in part_tokens(state, part).items()}}


def stepped_aside(then: dict, now: dict) -> int | None:
    """How many strokes stand elsewhere when all of them only made room for width dots: the same marks in the same rows, an upright 1 dot away at most, a leaning one 2.
    None when anything was drawn differently. Counted from the place that was looked at, so many small moves do not add up."""
    if {int(r) for r in then} != set(now) or any([t for _, t in then[str(r)]] != [t for _, t in now[r]] for r in now):
        return None
    moves = [(abs(a[0] - b[0]), b[1]) for r in now for a, b in zip(then[str(r)], now[r])]
    return None if any(d > (2 if t in LEANING else 1) for d, t in moves) else sum(d > 0 for d, _ in moves)


def as_seen(state: dict, part: str, rec: dict) -> bool:
    """Does the part still stand as it did when this was recorded? Eyes, jaw, mouth and tone to the dot; the others may have stepped aside for width dots."""
    if rec["sha"] == part_sha(state, part):
        return True
    return part not in (*FIT_TO_FACE, "tone") and rec.get("base") == part_base(state, part) and stepped_aside(rec["at"], part_tokens(state, part)) is not None


def last_review(state: dict, part: str) -> dict:
    """The newest review of the part as it stands now; older ones stay on the canvas. A `fix` belongs to exactly what was looked at, a pass also holds after a step aside."""
    return next((r for r in reversed(state.get("reviews", {}).get(part, [])) if r["sha"] == part_sha(state, part) or (all(v["ok"] for v in r["verdicts"].values()) and as_seen(state, part, r))), {})


def sent_back(state: dict, part: str) -> bool:
    """The newest look asked for a repair and nothing was repaired since: a step aside of 1-2 dots without a new `done` is none."""
    seen = state.get("reviews", {}).get(part, [])
    if not seen or all(v["ok"] for v in seen[-1]["verdicts"].values()):
        return False
    return seen[-1]["sha"] == part_sha(state, part) or (len(seen) > state["done"][part].get("after", len(seen)) and as_seen(state, part, seen[-1]))


def looks_at(part: str) -> int:
    """How often somebody else looks at a part. After the last look it is corrected and handed on. The tone comes after everything is drawn: that is the user's to judge."""
    return 0 if part == "tone" else 2 if part in steps()["seen_first"] else 1


def looked_at(state: dict, part: str) -> bool:
    """Somebody else has seen the part. One look is enough even if it was corrected afterwards; the eyes have to pass as they stand now, or to be corrected after a second look."""
    return bool(last_review(state, part) or len(state.get("reviews", {}).get(part, [])) >= looks_at(part))


def part_open(state: dict, part: str) -> str:
    """Why a part does not count as finished; '' when it is done or was skipped with a reason."""
    if part in state.get("skipped", {}):
        return ""
    done = state.get("done", {}).get(part)
    if not done:
        return "not finished with `done`" if part_tokens(state, part) else "not drawn yet"
    if not as_seen(state, part, done) or (part == "jaw" and done.get("eyes", eye_tokens(state)) != eye_tokens(state)):
        return "changed after `done`"
    return "sent back by the reviewer" if sent_back(state, part) else ""


def parse_reasons(items: list[str], flag: str) -> dict[str, str]:
    out = {}
    for item in items:
        k, _, why = item.partition("=>")
        if not k.strip() or len(why.strip()) < 4 and why.strip() not in LATER_PARTS:
            raise SystemExit(f"{flag} takes 'name=>reason'")
        out[k.strip()] = why.strip()
    return out


def step_gate(state: dict, parts: list[str], early: str, path: str):
    """Before drawing: earlier parts must be finished, and the forms of this part chosen."""
    for p in parts:
        for need in steps()["needs"].get(p, []):
            why = part_open(state, need)
            if not why and need in steps()["seen_first"] and need not in state.get("skipped", {}) and not looked_at(state, need):
                why = f"finished, but nobody else has looked at it yet (`review {need}`: the user, or someone who did not draw it)"
            if why and not early:
                raise SystemExit(f"{REFUSED}`{p}` comes after `{need}`, which is {why}.\n  See: aa_tool.py steps --file {path}\n"
                                 "  If the picture really has no such part: aa_tool.py skip. To draw out of order: --early 'reason' (both are shown to the user)")
            if why:
                state.setdefault("early", {})[p] = {"before": need, "why": early}
        if p == "mouth" and state.get("image") and not state.get("face_shares") and not eyes_unmeasured(state):
            if not early:
                raise SystemExit(f"{REFUSED}nose and mouth go where the source has them, and nobody has measured that yet. Read both off grid.png: aa_tool.py face --file {path} --nose x,row --mouth x,row\n"
                                 "  To place them by feel: --early 'reason' (shown to the user)")
            state.setdefault("early", {})[p] = {"before": "face --nose --mouth", "why": early}
        if p in THINGS_FOR and state.get("image") and not state.get("things"):
            if not early:
                raise SystemExit(f"{REFUSED}`{p}` waits for the thing sheet: what has to be told apart, and what names it. See the questions: aa_tool.py things --file {path}\n"
                                 "  To draw without one: --early 'reason' (shown to the user)")
            state.setdefault("early", {})[p] = {"before": "things", "why": early}
        if p in steps()["parts"]:
            open_slots = [s for s in steps()["parts"][p]["slots"] if s not in state.get("picks", {}).get(p, {})]
            if p == "tone" and len(state.get("picks", {}).get(p, {})) < 2:
                raise SystemExit(f"{REFUSED}list the objects first, those that stay blank too, and give each one tone. Run: aa_tool.py pick tone --file {path} 'hood=::::=>why' 'face=blank=>why' ...")
            if open_slots:
                raise SystemExit(f"{REFUSED}choose the forms first. Run: aa_tool.py pick {p} --file {path} " + " ".join(f"'{s}=N=>what the source line does there'" for s in open_slots))


def step_check(font, state: dict, parts: list[str], broken: dict[str, str]):
    """After drawing, before saving: refuse a part that breaks a rule, unless this call gives the reason."""
    for p in parts:
        if p not in steps()["parts"] and not line_rules(p):
            continue
        faults = part_faults(font, state, p)
        left = [(r, w) for r, w in faults if r["id"] not in broken]
        if left:
            raise SystemExit(f"{REFUSED}`{p}` breaks {len(left)} rule(s)." + ("" if p == "tone" else " Draw the whole part in one patch.") + "\n"
                             + "\n".join(f"  {r['id']} {r['say']}\n     {w}" for r, w in left)
                             + "\n  A rule may only be broken on purpose: --break 'ID=>reason' (shown to the user)")
        state.setdefault("broken", {})[p] = {r["id"]: broken[r["id"]] for r, _ in faults}


def rules_list(part: str) -> str:
    """The numbered rules and the forms to choose from, short enough to read right before drawing."""
    me = steps()["parts"].get(part) or {"rules": [], "slots": {}}
    if not me["rules"] + line_rules(part):
        return ""
    how = {"tool": "어기면 저장 안 됨", "pick": "골라야 함", "answer": "그린 뒤 답해야 함"}
    out = [f"{r['id']} [{how[r['kept']]}] {r['say']}" for r in me["rules"] + line_rules(part)]
    if part in steps()["seen_first"]:
        out.append("`done` 뒤에 사용자나 그리지 않은 사람의 `review`가 통과하거나 두 번 보고 고쳐야 다음 부위가 열린다")
    if me["slots"]:
        out.append("\n번호와 놓인 순서는 추천 순위가 아니다. 원본의 그 자리 선을 먼저 보고 고른 뒤, 그 선이 거기서 어떻게 가는지 몇 마디로 적는다")
    if me.get("jobs"):
        out.append("\n윗줄 글자에 맡기는 일 네 가지. 맞고 틀림이 아니라 쓰임이 다르다. 어느 것이 되는지는 줄이 눈의 어디를 자르느냐에 달려 있어, 그림을 위아래로 옮기면 바뀐다")
        out += [line for j in me["jobs"] for line in job_lines(j)]
    for slot, forms in me["slots"].items():
        out.append(f"\n{me['slot_names'][slot]} ('{slot}=번호=>원본 선이 어떻게 가는지')")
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
    print(f"Saved the pieces -> {out} (open it before choosing: on a canvas `pick` takes {SEEN})")


def seal_of(state: dict) -> str:
    """Fingerprint of a canvas as this tool wrote it."""
    plain = json.loads(json.dumps({k: v for k, v in state.items() if k != "seal"}))
    return hashlib.sha256(json.dumps(plain, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def load_state(path) -> dict:
    """Every command reads the canvas here, so rules, answers and reviews on it cannot be written in by hand unnoticed."""
    state = json.loads(Path(path).read_text(encoding="utf-8"))
    if state.get("kind") == "machine":
        raise SystemExit(f"{REFUSED}{Path(path).name} is the canvas of a machine: it belongs to the skill aa-mecha and its mecha_tool.py")
    if "seal" in state and state["seal"] != seal_of(state):  # canvases from before 2026-12-22 have no seal
        raise SystemExit(f"{REFUSED}{Path(path).name} was changed outside this tool, so its rules, answers and reviews no longer count.\n"
                         f"  Put the last good copy back, or keep the change on the record: aa_tool.py canvas adopt --file {path} --why 'reason'")
    return state


def save_state(path, state: dict):
    state["seal"] = seal_of(state)
    Path(path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


@contextmanager
def canvas_turn(path, wait: float = 90):
    """One command at a time writes a canvas: a reviewer and the drawer, or two `done` calls, would otherwise save over each other."""
    lock, start = Path(f"{path}.lock"), time.time()
    mine = None
    while mine is None:
        try:
            mine = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 180:  # left behind by a command that was stopped
                    lock.unlink()
                    continue
            except OSError:
                pass
        except OSError:  # Windows says so for a moment while the other one lets go; a folder nobody may write to stays that way
            if time.time() - start > 5 and not lock.exists():
                break
        if mine is None:
            if time.time() - start > wait:
                raise SystemExit(f"{REFUSED}another command has been working on {Path(path).name} for {wait:.0f} seconds. Try again; if none is running, delete {lock}")
            time.sleep(.1)
    try:
        yield
    finally:
        if mine is not None:
            os.close(mine)
            lock.unlink(missing_ok=True)


def cmd_adopt(args):
    if len(args.why.strip()) < 4:
        raise SystemExit("--why needs a reason; the user sees it in the check list")
    state = json.loads(Path(args.file).read_text(encoding="utf-8"))
    state.setdefault("hand_edits", []).append(args.why.strip())
    for k in ("done", "reviews", "looked", "review_looked", "sheet_words", "rules_read", "rules_shown", "broken"):
        state.pop(k, None)
    assemble_canvas_rows(*load_fonts(), state)  # stops here when the hand-made rows hold a glyph that is not allowed
    save_state(args.file, state)
    print(f"{args.file} is in use again. Every part has to be read, answered (`done`) and reviewed again; the check list names the change")


def cmd_pick(args):
    state, me = load_state(args.file), steps()["parts"][args.part]
    why = rules_shut(state, args.part, args.file)
    if why:
        raise SystemExit(f"{REFUSED}`{args.part}`: {why}")
    if args.part == "tone":
        pick_tones(state, args.choice)
        save_state(args.file, state)
        print("\n".join(f"  {name}: `{t}` {TONES[t]} · {state['pick_why']['tone'][name]}" for name, t in state["picks"]["tone"].items()))
        return
    if f"forms {args.part}" not in state.get("sheet_words", {}):
        raise SystemExit(f"{REFUSED}the pieces to choose from were not looked at. Run: aa_tool.py rules {args.part} --file {args.file} --sheet {Path(args.file).with_suffix(f'.forms.{args.part}.png').name}, open the picture, and come back with {SEEN}")
    must_open(state, [f"forms {args.part}"] + ["jawline"] * (args.part == "jaw"), args.seen)
    picks, whys = state.setdefault("picks", {}).setdefault(args.part, {}), state.setdefault("pick_why", {}).setdefault(args.part, {})
    for item in args.choice:
        slot, _, value = item.partition("=")
        if slot not in me["slots"]:
            raise SystemExit(f"{args.part} has the slots {', '.join(me['slots'])}")
        shape, given, reason = value.partition("=>")
        if shape.isdigit() and 1 <= int(shape) <= len(me["slots"][slot]):
            if len(reason.strip()) < 5:  # half of all numbers picked before this were a 1
                raise SystemExit(f"{REFUSED}'{slot}={shape}=>...': the numbers are no ranking. Say in a few words what the source line does there")
            picks[slot] = int(shape)
            whys[slot] = reason.strip()
        elif given and shape and not shape.isdigit() and len(reason.strip()) >= 4:
            whys.pop(slot, None)
            picks[slot] = {"none": reason.strip()} if shape == "none" else {"new": shape, "why": reason.strip()}
        else:
            raise SystemExit(f"{slot} takes 1..{len(me['slots'][slot])} with what the source line does there ('N=>...'), 'none=>reason' when the picture does not show it, or 'shape=>reason' for a shape outside the list")
    save_state(args.file, state)
    for slot in me["slots"]:
        c = picks.get(slot)
        print(f"  {slot}: " + ("not chosen yet" if c is None else picked_form(args.part, slot, c)["show"] or f"not in the picture ({c['none']})"))
    if args.part == "jaw" and (note := jaw_flat_side(state)):
        print(note)
    if args.part == "jaw" and state.get("jaw_line") and isinstance(picks.get("chin"), int) and picks["chin"] not in (can := chins_here(load_fonts()[0], state)):
        print(f"[CHIN] form {picks['chin']} does not lie on the jaw line you drew" + (f"; {', '.join(map(str, can))} can" if can else "") + ". Look at the line again before you draw it")


def cmd_skip(args):
    state = load_state(args.file)
    if len(args.why.strip()) < 4:
        raise SystemExit("--why needs the reason the user will read")
    if part_tokens(state, args.part):
        raise SystemExit(f"{REFUSED}`{args.part}` is drawn on this canvas; finish it with `done`")
    if args.part in ("bust", "hands", "hair") and (paths := source_paths(state)):
        m = re.fullmatch(r"(\d+)\.\.(\d+):(\d+)\.\.(\d+)", (args.at or "").strip())
        if not m:
            raise SystemExit(f"{REFUSED}say where `{args.part}` would be, --at 'r0..r1:x0..x1' in rows and dots: the lines the source has there are shown before it counts as absent")
        r0, r1, x0, x1 = map(int, m.groups())
        there = sorted((q for p in paths if len(p) >= 25 for q in [[(x, y) for x, y in p if r0 * LINE_HEIGHT <= y < (r1 + 1) * LINE_HEIGHT and x0 <= x <= x1]] if len(q) >= 25), key=len, reverse=True)[:LEFT_SHOWN]
        if state.get("looked", {}).get(f"skip {args.part}") != args.at.strip():
            f_hk, f_msp = load_fonts()
            pad = 30
            name = path_sheet(f_hk, f_msp, state, there, str(Path(args.file).with_suffix(f".skip.{args.part}.png")), (max(0, x0 - pad), max(0, r0 * LINE_HEIGHT - pad), x1 + pad, min(state["rows_count"] * LINE_HEIGHT, (r1 + 1) * LINE_HEIGHT + pad)))
            state.setdefault("looked", {})[f"skip {args.part}"] = args.at.strip()
            ask_to_open(state, f"skip {args.part}", name)
            save_state(args.file, state)
            print(f"Not skipped yet. Open {name}: the source has {len(there)} line(s) there" + ("".join(f"\n  {i}: {path_words(q)}" for i, q in enumerate(there, 1))))
            print(f"Is one of them the outline of `{args.part}`? Then draw it" + (". A slender body has no swell and no underbust to build, yet the side of the body and the crease under the arm are still lines: draw them as `body`" if args.part == "bust" else "")
                  + f". If it really is not there, run the same `skip` again with {SEEN}")
            sys.exit(1)
        must_open(state, [f"skip {args.part}"], args.seen)
    state.setdefault("skipped", {})[args.part] = args.why.strip()
    save_state(args.file, state)
    print(f"`{args.part}` counts as absent from this picture: {args.why.strip()}")


def squeeze(s: str) -> str:
    """A row as it is quoted: without the blanks, and `l` as the `|` it stands for where the width asked for it."""
    return re.sub(r"[ 　.]", "", s).replace("l", "|")


def shown_rows(f_hk, f_msp, state: dict, part: str) -> dict[int, str]:
    """What an answer may quote: the strokes of the part, for the tone the whole row, since it is judged by what it touches."""
    return whole_rows(f_hk, f_msp, state, part) if part == "tone" else part_text(f_hk, part_tokens(state, part))


def whole_rows(f_hk, f_msp, state: dict, part: str) -> dict[int, str]:
    """Every row the part stands in, with what stands beside it."""
    return {r: ln for r, ln in enumerate(assemble_canvas_rows(f_hk, f_msp, state)[0]) if part == "tone" or r in part_tokens(state, part)}


def parse_answers(items: list[str], rules: list[dict], rows: dict[int, str], whole: dict[int, str] | None = None) -> dict:
    """'J9=R17 ＞　 __ 　＜ => what was seen'. The shape must really stand in that row of the part; a question about the neighbour (`beside`) takes the neighbour's shape too, from `whole`."""
    out, known, wrong = {}, {r["id"]: r for r in rules}, []
    for item in items:
        m = re.fullmatch(r"\s*(\w+)\s*=\s*R(\d+)\s+(.+?)\s*=>\s*(.+?)\s*", item, re.S)
        if not m or m[1] not in known:
            raise SystemExit(f"{REFUSED}answer {item!r} must read 'ID=R<row> <shape in that row> => what you see', for {', '.join(known)}")
        there = [t.get(int(m[2]), "") for t in ([rows, whole] if whole and known[m[1]].get("beside") else [rows])]
        if not squeeze(m[3]) or not any(squeeze(m[3]) in squeeze(t) for t in there):
            wrong.append(f"{m[1]}: R{int(m[2]):02d} does not hold {m[3]!r}; it holds {there[-1]!r}")
            continue
        if len(m[4]) < 10:
            raise SystemExit(f"{REFUSED}{m[1]}: say what you see there, not only that it is fine")
        out[m[1]] = {"row": int(m[2]), "shape": m[3], "how": m[4]}
    if wrong:
        raise SystemExit(REFUSED + "\n  ".join(wrong))
    return out


def eye_measures(font, state: dict) -> list[dict]:
    points = spot_points(state)
    lines = {**state, "owner": {r: [o for o in v if o[2] != "eyes:brow"] for r, v in state.get("owner", {}).items()}}  # a brow is not the lash
    out = drawn_eyes(font, part_tokens(lines, "eyes"), points, [eye_types(state).get(s, {}).get("job", 0) for s in EYE_SIDES]) if points else []
    for side, q in zip(EYE_SIDES, out):
        if q:
            q["room"] = thick_room(state, side) if sum(q["ends"]) > 0 else 0
    return out


def thick_room(state: dict, side: str) -> int:
    """A kanji that fills a thick lash has its lowest bar below the middle of the band, where the lid was read."""
    return 2 if eye_types(state).get(side, {}).get("lash") == "thick" else 0


def eyes_unmeasured(state: dict) -> bool:
    """Hidden eyes, or only one of them in sight: chin and mouth are then placed without the measures taken from two eyes."""
    return "eyes" in state.get("skipped", {}) or "E1" in state.get("broken", {}).get("eyes", {})


def missing_eye_parts(font, state: dict) -> list[str]:
    """Outer corner and lower lash of each eye, the two that are easily forgotten."""
    points, rows = spot_points(state), part_tokens(state, "eyes")
    if not points:
        return []
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side in (0, 1):
        mine = [t for r in rows for x, t in rows[r] if (x + str_width(font, t) / 2 < mid) == (side == 0)]
        name = ("left", "right")[side]
        if eye_types(state).get(name, {}).get("rows") != "1" and not any(re.search("[込迄〃ヾ]", t) if side == 0 else re.search(r"[ﾉノ][ 　.]*$", t) for t in mine):
            out.append(f"outer corner of the {name} eye")
        if not any(LOWER_TICK.fullmatch(t) for t in mine):
            out.append(f"lower lash of the {name} eye")
    return out


def eye_fault(side: str, q: dict, check: str) -> str:
    """The lash line of an eye of three rows and more is built from several strings, so only its iris is judged."""
    if not q:
        return f"the {side} eye has no lash with an iris below it" if check == "lid" else ""
    if check == "lid" and q["rows"] == 1 and q["lid"] > EYE_LID + q.get("room", 0):
        return f"the {side} lash lies {q['lid']:.1f} dots from the lid (outer to inner thirds {q['ends'][0]:+.0f}, {q['ends'][1]:+.0f}; + = too low): other pieces, or another size or height"
    if check == "iris" and abs(q["floor"]) > EYE_FLOOR:
        return f"the {side} iris ends {abs(q['floor']):.0f} dots {'below' if q['floor'] > 0 else 'above'} the one in the picture: a smaller or different lower row, or another size or height"
    return ""


def cheek_steps(font, state: dict, part: str) -> str:
    """Numbers to look at together with the picture. Jaw: how far each cheek comes in per row. Eyes and hands: distance from the picture."""
    if part == "hands":
        return hand_measure(font, state)
    if part == "eyes":
        gone = missing_eye_parts(font, state)
        return (f"not drawn: {', '.join(gone)}. Leave out only what the picture or the size asks for\n  " if gone else "") + "; ".join(f"{side} eye: " + ("one row, " if eye_types(state).get(side, {}).get("rows") == "1" else f"lash {q['lid']:.1f}d from the lid (left end {q['ends'][0]:+.0f}, right end {q['ends'][1]:+.0f}, + = too low), ") + f"iris floor {q['floor']:+.0f}d, iris middle {q['side']:+.0f}d"
                         for side, q in zip(("left", "right"), eye_measures(font, state)) if q) + "".join(f"\n  {n}" for n in lash_words(font, state) if not n.startswith("[EYE GLYPH]"))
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
    off, flat = [], []
    for k, sign in (("left", 1), ("right", -1)) if state.get("jaw_line") else ():
        way = jaw_path(state["jaw_line"][k])
        falls = {r: [p[0] for p in way if r * LINE_HEIGHT <= p[1] <= (r + 1) * LINE_HEIGHT] for r, _ in side[k]}
        flat.append(f"{k} " + ", ".join(f"R{r:02d} {max(xs) - min(xs):.0f}d" for r, xs in falls.items() if xs))
        for r, x in side[k]:
            there = [p[0] for p in way if r * LINE_HEIGHT <= p[1] <= (r + 1) * LINE_HEIGHT]
            if there:
                gap = min((sign * (x - e) for e in (min(there), max(there))), key=abs) if not min(there) <= x <= max(there) else 0
                off.append(f"{k} R{r:02d} {'on it' if abs(gap) < 1 else f'{abs(gap):.0f}d ' + ('inside' if gap > 0 else 'outside')}")
    along = ", ".join(f"R{m['row']:02d} `{m['mark']}` {abs(m['off']):.1f}d {'outside' if m['off'] > 0 else 'inside'}, {m['lean']:+.0f} degrees" for m in jaw_follow(font, state))
    if along:
        off.append(f"each mark along the line: {along} (+ = steeper; the artist keeps within about 2d and 9 degrees)")
    note = "\n  ".join(([jaw_flat_side(state)] if jaw_flat_side(state) else []) + ["[JOIN] " + q for q in jaw_joins(font, state)[0]])
    return (note + "\n  " if note else "") + ("from the jaw line of the source: " + ", ".join(off) + "\n  the source itself comes in, row by row: " + "; ".join(flat) + " (a slash is 17d)\n  " if off else "") + "; ".join(f"{k} cheek " + ", ".join(f"R{p[0]:02d}->R{q[0]:02d} {abs(q[1] - p[1])}d" for p, q in zip(v, v[1:])) for k, v in side.items() if len(v) > 1)


def part_sheet(f_hk, f_msp, state: dict, part: str, path: str) -> str:
    """The part on the source, alone, and at real size; chin and mouth are shown together with the eyes they are fitted to."""
    tokens = part_tokens(state, part)
    r0, r1 = min(tokens), max(tokens)
    x0, x1 = min(x for i in tokens.values() for x, _ in i), max(x + str_width(f_hk, t) for i in tokens.values() for x, t in i)
    if part in ("jaw", "mouth") and state.get("eyes"):
        eyes = parse_eyes(*state["eyes"])
        r0, r1 = min(r0, eyes["row"] - 1), max(r1, *part_tokens(state, "jaw")) if part == "mouth" and part_tokens(state, "jaw") else r1
        x0, x1 = min(x0, eyes["le"][0]), max(x1, eyes["re"][1])
    box = (max(0, x0 - 40), x1 + 40, max(0, r0 - 1), min(state["rows_count"] - 1, r1 + 1))
    try:
        picture = canvas_picture(state, "color" if part == "eyes" else "lineart")
        if part == "eyes":
            dots, k = picture.info["dots"], picture.width / picture.info["dots"]
            picture = picture.copy()
            picture.info["dots"] = dots
            for e in spot_points(state):
                for v in e.values():
                    ImageDraw.Draw(picture).line([(x * k, y * k) for x, y in v], fill=(0, 150, 60), width=2)
        elif part == "jaw" and state.get("jaw_line"):
            draw_jaw_line(picture, state, 3)
    except (OSError, AttributeError, TypeError):  # no source picture on this canvas
        print("[NO SOURCE] the canvas names no picture that can be opened: the sheet shows the AA alone, so do not judge it against the source")
        picture = Image.new("RGB", (box[1] + 1, state["rows_count"] * LINE_HEIGHT), "white")
        picture.info["dots"] = picture.width
    w = box[1] - box[0]
    k = 3 if w <= 300 else 2 if w <= 400 else 1  # a wider sheet is shrunk on screen, and then nothing can be judged
    panels = region_panels(f_hk, assemble_canvas_rows(f_hk, f_msp, state)[0], picture, box, k, source_drawing(state))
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
    if args.part == "eyes" and not state.get("eyes") and not eyes_unmeasured(state):
        raise SystemExit(f"{REFUSED}register where the eyes are first, jaw and mouth are fitted to them: aa_tool.py face --file {args.file} --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row")
    sha = part_sha(state, args.part)
    ask = [r for r in me["rules"] if r["kept"] == "answer"]
    broken = state.get("broken", {}).get(args.part, {})
    left = [(r, w) for r, w in part_faults(f_hk, state, args.part) if r["id"] not in broken]
    places = line_places(f_hk, state) if args.part == "hair" and not left else []
    if args.part == "hair" and not left and (gaps := left_open(f_hk, f_msp, state, "hair")):
        raise SystemExit(f"{REFUSED}{len(gaps)} long line(s) of the source inside the hair are neither drawn nor explained; hair of edges alone looks like lumps. See them: aa_tool.py left --file {args.file} --part hair")
    if left:
        raise SystemExit(f"{REFUSED}" + "; ".join(f"{r['id']} {w}" for r, w in left))
    if not (args.answer or args.same) or state.get("looked", {}).get(args.part) != sha or f"done {args.part}" not in state.get("sheet_words", {}):
        out = part_sheet(f_hk, f_msp, state, args.part, args.file)
        ask_to_open(state, f"done {args.part}", out)
        if places:
            ask_to_open(state, "lines", drawn := line_sheet(f_hk, f_msp, state, places[:LINE_PLACES], args.file))
        state.setdefault("looked", {})[args.part] = sha
        save_state(args.file, state)
        if args.part == "tone" and (lost := since_approval(state).get("gone")):
            print("[LOST] strokes of the approved line-art that are gone: " + "; ".join(f"R{r:02d} {t} x={x} ({p})" for r, x, t, p in lost)
                  + ". A change of tone alone is no edge: does a line still close the thing there? Where the tone took its row, the edge may stand one row further (`￣￣` under a band)")
        for note in filter(None, [slid_note(f_hk, since_then(f_hk, state, assemble_canvas_rows(f_hk, f_msp, state)[0]), "in the approved line-art"), *(w for _, _, w in sunk_lines(f_hk, state))]) if args.part == "tone" else []:
            print(note)
        for note in lash_words(f_hk, state) + job_notes(f_hk, state) if args.part == "eyes" else strand_hints(f_hk, state, assemble_canvas_rows(f_hk, f_msp, state)[0]) + boxed_eyes(f_hk, state) if args.part == "hair" else []:
            print(note)
        if args.answer or args.same:
            print("Your answers were NOT taken: the part has changed since the last sheet, or none was drawn yet. Look at the new one and answer once more.")
        print(f"Look at {out} (source under AA | AA | 1x), then answer, with {SEEN}:\n  {cheek_steps(f_hk, state, args.part)}")
        for r in ask:
            print(f"  --answer '{r['id']}=R<row> <shape> => what you see'   {r['say']}")
        if state.get("done", {}).get(args.part, {}).get("answers"):
            print("  or --same: the answers of last time, as far as their shapes still stand in their rows and are still true on this sheet")
        if places:
            print(f"Then open {drawn} (it has a word of its own, give both): strokes that go another way than the source line there"
                  + (f" ({LINE_PLACES} of {len(places)}, the widest; redraw some and the next ones come up)" if len(places) > LINE_PLACES else "")
                  + ". Follow the source line with your eye first, then redraw the stroke, or say why it stays:")
            for i, q in enumerate(places[:LINE_PLACES], 1):
                print(f"  --line '{i}=<which source line, and where it goes> => <why the stroke stays>'   R{q['row']:02d} x={q['x']} {q['ch']}: "
                      + (f"the line goes {q['goes']:+d}d in this row, the stroke {q['drawn']:+d}d" if q["goes"] is not None else "no source line beside it")
                      + (", and a curved mark stands where nothing turns" if q["thrown"] else ""))
        return
    must_open(state, [f"done {args.part}"] + ["lines"] * bool(places), args.seen)
    rows, whole = shown_rows(f_hk, f_msp, state, args.part), whole_rows(f_hk, f_msp, state, args.part)
    if args.same:  # what was said of a shape still stands when the shape does
        given, beside = {a.partition("=")[0].strip() for a in args.answer}, {r["id"] for r in ask if r.get("beside")}
        old = {k: v for k, v in state.get("done", {}).get(args.part, {}).get("answers", {}).items() if k not in given and k in {r["id"] for r in ask}}
        if gone := [k for k, v in old.items() if squeeze(v["shape"]) not in squeeze((whole if k in beside else rows).get(v["row"], ""))]:
            raise SystemExit(f"{REFUSED}--same: the shape of {', '.join(gone)} is not in its row any more. Answer " + ("it" if len(gone) == 1 else "them") + " anew with --answer, --same keeps the rest")
        args.answer = [*args.answer, *(f"{k}=R{v['row']} {v['shape']} => {v['how']}" for k, v in old.items())]
    answers = parse_answers(args.answer, ask, rows, whole)
    missing = [r for r in ask if r["id"] not in answers]
    if missing:
        raise SystemExit(f"{REFUSED}no answer for " + "; ".join(f"{r['id']} {r['say']}" for r in missing))
    kept_lines = line_answers(args.line or [], places[:LINE_PLACES])
    where = {}
    for r in me["rules"]:
        if r["kept"] == "pick":
            form = picked_form(args.part, r["slot"], state["picks"][args.part][r["slot"]])
            where[r["id"]] = {"row": find_form(slot_text(f_hk, state, args.part, r["slot"]), form["match"], slot_span(state, args.part, r["slot"])) if form["match"] else None, "shape": form["show"], "why": form.get("why", ""), "chosen": state.get("pick_why", {}).get(args.part, {}).get(r["slot"], "")}
    state.setdefault("done", {})[args.part] = snapshot(state, args.part) | {"after": len(state.get("reviews", {}).get(args.part, [])), "answers": answers, "forms": where, "eyes": eye_tokens(state)}
    if args.part == "hair":
        state["done"]["hair"]["lines"] = {"kept": kept_lines, "all": len(places), "measured": bool(state.get("lineart"))}
    save_state(args.file, state)
    print(f"`{args.part}` is finished: {len(me['rules'])} rules accounted for." + ("" if args.part == "tone" else f" Still open: a reviewer who did not draw it (`review {args.part}`)"
          + ("" if args.part == "eyes" else ". While they look you may draw the next part on the same canvas; only this one has to stay as it is")))


def cmd_review(args):
    """The second pair of eyes: every rule a program cannot judge gets a verdict from someone who did not draw the part."""
    f_hk, f_msp = load_fonts()
    state, me = load_state(args.file), steps()["parts"][args.part]
    why, sha = part_open(state, args.part), part_sha(state, args.part)
    if args.part in state.get("skipped", {}) or why not in ("", "sent back by the reviewer"):
        raise SystemExit(f"{REFUSED}`{args.part}` cannot be reviewed: {why or 'it was skipped'}")
    looks = len(state.get("reviews", {}).get(args.part, []))
    if args.part == "tone" and not args.again:
        raise SystemExit(f"{REFUSED}the tone is not shown to anybody else; the user judges it. When they ask for a look: --again 'what they asked'")
    if looks >= looks_at(args.part) and not args.again:
        raise SystemExit(f"{REFUSED}`{args.part}` was already looked at {'once' if looks == 1 else f'{looks} times'}. Another round seldom changes the picture: correct what was found, `done`, and hand it over with the weak places named; "
                         "how it reads is the user's to judge. When the user asks for one more look: --again 'what they asked'")
    ask = [r for r in me["rules"] if r["kept"] == "answer"]
    if not args.verdict or state.get("review_looked", {}).get(args.part) != sha or f"review {args.part}" not in state.get("sheet_words", {}):
        out = part_sheet(f_hk, f_msp, state, args.part, args.file)
        ask_to_open(state, f"review {args.part}", out)
        state.setdefault("review_looked", {})[args.part] = sha
        save_state(args.file, state)
        if args.verdict:
            print("Your verdicts were NOT taken: the part has changed since the last sheet, or none was drawn yet. Look at the new one and give them once more.")
        print(f"Look at {out}. First, before any rule and before anything the drawer told you: is it the same thing as in the source, with the same tilt and outline, and does each line run on without a hole? A no is a `fix`. Then judge for yourself (not from the drawer's answers) and give a verdict on each, with {SEEN}:\n  {cheek_steps(f_hk, state, args.part)}")
        for r in ask:
            print(f"  --verdict '{r['id']}=ok R<row> <shape> => what you see'  or  '{r['id']}=fix R<row> <shape> => what to change'   {r['say']}")
        return
    must_open(state, [f"review {args.part}"], args.seen)
    verdicts = [re.fullmatch(r"\s*(\w+)\s*=\s*(ok|fix)\s+(.+)", v, re.S) for v in args.verdict]
    if not all(verdicts):
        raise SystemExit(f"{REFUSED}a verdict reads 'ID=ok R<row> <shape> => what you see' or 'ID=fix R<row> <shape> => what to change'")
    seen = parse_answers([f"{m[1]}={m[3]}" for m in verdicts], ask, shown_rows(f_hk, f_msp, state, args.part), whole_rows(f_hk, f_msp, state, args.part))
    if set(seen) != {r["id"] for r in ask}:
        raise SystemExit(f"{REFUSED}no verdict for {', '.join(r['id'] for r in ask if r['id'] not in seen)}")
    got = {m[1]: {"ok": m[2] == "ok", "row": seen[m[1]]["row"], "shape": seen[m[1]]["shape"], "note": seen[m[1]]["how"]} for m in verdicts}
    state.setdefault("reviews", {}).setdefault(args.part, []).append(snapshot(state, args.part) | {"by": args.by, "verdicts": got, **({"again": args.again} if args.again else {})})
    save_state(args.file, state)
    print(f"`{args.part}`: " + ", ".join(f"{i} {'ok' if v['ok'] else 'fix'}" for i, v in got.items()))


def since_approval(state: dict) -> dict:
    """What became of the strokes the user approved: gone, new, and how far the marks of the others moved (where they really stand: `since_then`). Empty while there is no tone."""
    then = state.get("approved_ink")
    if not then:
        return {}
    gone, new, moves = [], [], []
    for r in sorted({*then, *state.get("owner", {})}, key=int):
        left = [o for o in then.get(r, []) if o[2].partition(":")[0] != "tone"]
        for x, t, p in state.get("owner", {}).get(r, []):
            if p.partition(":")[0] == "tone":
                continue
            same = min((o for o in left if o[1].replace("l", "|") == t.replace("l", "|") and abs(o[0] - x) <= 6), key=lambda o: abs(o[0] - x), default=None)
            if same:
                left.remove(same)
                moves += [abs(same[0] - x)] if same[0] != x else []
            else:
                new.append((int(r), x, t, p))
        gone += [(int(r), x, t, p) for x, t, p in left]
    return {"gone": gone, "new": new, "moves": moves}


def tone_begun(state: dict) -> bool:
    return bool(state.get("approved") or part_tokens(state, "tone"))


def check_report(font, state: dict) -> tuple[str, list[str]]:
    """The check list that travels with the AA, in Korean for the user, and what keeps it from being complete."""
    out, open_, later = [], [], []
    begun = [p for p in steps()["parts"] if p != "tone" or tone_begun(state)]
    for p in begun:
        me = steps()["parts"][p]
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
        if p == "tone":
            out += [f"- {n}: {TONES[t]}" + (f" `{t}`" if t not in ("blank", "shade") else "") + f" · {state['pick_why']['tone'].get(n, '')}" for n, t in state["picks"]["tone"].items()]
        seen = last_review(state, p)
        for r in me["rules"]:
            i, form = r["id"], done["forms"].get(r["id"], {})
            if i in broken:
                line = f"어김: {broken[i]}"
            elif r.get("check") == "eye_type":
                line = "\n  - ".join([f"분위기: {m}" for m in [state.get("eye_types", {}).get("mood")] if m] + [f"{SIDE_NAMES[side]}: {type_words(t)}" for side, t in eye_types(state).items()] + job_notes(font, state, True)) or "적지 않음 (이 규칙이 생기기 전에 그렸거나 원본 그림이 없음)"
            elif r["kept"] == "tool":
                line = "지킴 (도구가 확인)"
            elif r["kept"] == "pick" and form["row"] is None:
                line = f"그림에 안 보임: {form['why']}"
            elif r["kept"] == "pick":
                line = f"R{form['row']:02d} {form['shape']}" + (f" (목록에 없는 모양: {form['why']})" if form["why"] else "") + (f" · 고른 까닭: {form['chosen']}" if form.get("chosen") else "")
            else:
                a, v = done["answers"][i], seen.get("verdicts", {}).get(i)
                line = f"R{a['row']:02d} {a['shape']} · {a['how']}" + ("" if not v and not looks_at(p) else " · ") + ("" if not v and not looks_at(p) else ("검수 뒤에 고침" if looked_at(state, p) else "검수 전") if not v else f"검수 {'통과' if v['ok'] else '고칠 것'}: {v['note']}")
            out.append(f"- {i} {r['say']}\n  - {line}")
            if i == "H11" and (seen_lines := done.get("lines")):
                out += [f"  - 원본 선과 방향이 다른 획 {seen_lines['all']}곳" + (f", 많이 다른 {len(seen_lines['kept'])}곳만 물음" if seen_lines["all"] > len(seen_lines["kept"]) else "")
                        if seen_lines["measured"] else "  - 원본 선화가 없어 획의 방향을 견주지 못함"]
                out += [f"    - R{q['row']:02d} {q['ch']} · 원본: {q['line']} · 남긴 까닭: {q['why']}" for q in seen_lines["kept"]]
        if not looked_at(state, p):
            open_.append(f"{name}: 그리지 않은 사람의 검수가 없음")
        elif not seen and looks_at(p):
            later.append(name)
        if (aside := done.get("at") and stepped_aside(done["at"], part_tokens(state, p))):
            out.append(f"- 확인한 뒤 폭을 맞추려고 1~2도트 옮긴 획: {aside}개")
        for old in state.get("reviews", {}).get(p, []):
            if old is not seen:
                out += [f"- 앞선 검수({old['by']})에서 고치라고 한 것: {i} {v['note']}" + (" → 다시 그린 뒤 검수 통과" if seen and seen["verdicts"].get(i, {}).get("ok") else " → 그 뒤에 고쳤고 다시 보지 않음" if looked_at(state, p) else " → 아직 다시 검수받지 않음")
                        for i, v in old["verdicts"].items() if not v["ok"]]
        if seen:
            out.append(f"- 검수한 이: {seen['by']}")
    if state.get("eyes") and all(state["eyes"]):
        rows, shares = assemble_canvas_rows(font, load_fonts()[1], state)[0], state.get("face_shares")
        f = face_of(font, state, rows)
        if f["chin"] and (f["nose"] or f["mouth"]):
            out.append("\n## 코와 입 자리")
            h, want = f["chin"]["y"] - f["eye_y"], face_place(f, shares)
            for name, y, w in (("코", f["nose"] and f["nose"]["y"], want[0]), ("입", f["mouth"] and sum(k["y"] for k in f["mouth"]) / len(f["mouth"]), want[1])):
                if y:
                    out.append(f"- {name}: 눈 밑에서 턱끝까지의 {(y - f['eye_y']) / h:.2f} 자리, {'원본 얼굴' if shares else '다이어리 보통'}은 {(w - f['eye_y']) / h:.2f} ({abs(y - w):.0f}도트 차이)")
            bad, kept = face_faults(f, shares), state.get("face_kept")
            if bad and kept and kept["marks"] == face_now(f):
                out += [f"- 알고 둔 것 ({kept['why']}): {b}" for b in bad]
            elif bad:
                open_.append("코와 입: 자리나 모양이 어긋남")
                out += [f"- 고칠 것: {b}" for b in bad]
    lines = assemble_canvas_rows(font, load_fonts()[1], state)[0]
    marks, low = mark_report(lines), diary_marks()["joint"]
    if marks["marks"] >= 80:
        out.append(f"\n- 모서리와 이음 글자: 획 100개에 {marks['joint']:.1f}개 (다이어리 가운데 값 {low['50']}개)" + (" → 적음. 옷깃, 끈, 장식이 맞물리는 자리를 볼 것" if marks["joint"] < low["5"] else ""))
        out += [f"\n- 버릇 글자: `{t}`가 {c}번. 다이어리에서는 이만큼 쓴 작품이 거의 없음" for t, c, _, _ in marks["habits"]]
    gaps, followed = left_out(font, load_fonts()[1], state)
    if followed:
        out.append(f"\n## 원본에 있는데 긋지 않은 선\n- 원본의 긴 선 가운데 {followed:.0%}를 따라감 (원본을 아는 작가 작품 넷은 60~78%)")
        out += [f"- 일부러 뺀 곳: {why}" for why in dict.fromkeys(q["why"] for q in gaps if q["why"] and q["why"] not in LATER_PARTS)]
        if n := sum(not q["why"] or q["why"] in LATER_PARTS for q in gaps):  # handed to a later part that was never drawn
            open_.append(f"원본의 긴 선 {n}곳을 긋지도, 뺀 까닭을 적지도 않음")
    share, tall = eye_room(state)
    if tall > 36 or 0 < share < .2:
        out.append(f"\n- 두 눈이 그림 폭의 {share:.0%}: 다이어리보다 그림이 커서 휑해 보일 수 있음")
    if state.get("approved"):
        out.append(f"\n- 선화 승인을 받고 명암을 시작함: {state['approved']}")
        if (was := since_approval(state)):
            out.append("\n## 승인받은 선화에서 달라진 선")
            for name, key in (("없어진 획", "gone"), ("새로 그은 획", "new")):
                out.append(f"- {name}: " + (", ".join(f"R{r:02d} {t}" for r, _, t, _ in was[key]) or "없음"))
            moved = [abs(y - x) for _, _, x, y, _ in since_then(font, state, assemble_canvas_rows(font, load_fonts()[1], state)[0], 1)] if state.get("approved_lines") else was["moves"]
            out.append(f"- 자리를 옮긴 획: {len(moved)}개" + (f", 많게는 {max(moved)}도트" if moved else ""))
    out += things_report(state)
    for p, e in state.get("early", {}).items():
        out.append(f"\n- 순서를 앞당김: {p}를 {e['before']}보다 먼저 그림. {e['why']}")
    drawn = [part_text(font, {r: sorted((x, t) for x, t, _ in items)})[r] for r, items in state.get("owner", {}).items() if items]
    for shape, why in state.get("new_shapes", {}).items():
        if any(shape in row for row in drawn):  # a reason outlives the shape it was given for
            out.append(f"\n- {'꼭 필요할 때만 쓰는' if seldom_in(shape) else '작가가 쓴 적 없는'} 모양: {shape} · {why}")
    out += [f"\n- 도구 밖에서 손으로 고친 적이 있음: {why}" for why in state.get("hand_edits", [])]
    known = state.get("new_shapes", {})
    odd = [(r, c) for r, ln in enumerate(assemble_canvas_rows(font, load_fonts()[1], state)[0]) for c in clusters_of(ln) if unknown_pairs(c) and not any(k in c for k in known)]
    if odd:  # joins that only arise where two tokens meet are not refused when drawn
        out.append("\n- 작가가 쓴 적 없는 붙임 (이유를 적지 않음): " + ", ".join(f"R{r:02d} {c}" for r, c in odd))
    seldom = [f"R{int(r):02d} {t}" for r, items in sorted(state.get("row_items", {}).items(), key=lambda q: int(q[0])) for _, t in items if seldom_in(t) and not any(seldom_in(k) and k in t for k in known)]
    if seldom:  # drawn before the rule came
        out.append("\n- 꼭 필요할 때만 쓰는 모양 (이유를 적지 않음): " + ", ".join(seldom))
    names = ", ".join(steps()["parts"][p]["name"] for p in begun if p not in state.get("skipped", {}))
    blank = other_parts(state)[1]
    if blank:
        out.append("\n- 그리지 않은 부위: 귀. 원본에 있는데 빠뜨린 것이 아닌지 보세요")
    out.append(f"\n이 표는 {names}만 봅니다. 규칙과 검수를 지켰다는 뜻이지 그림이 예쁘다는 뜻이 아닙니다. 1배 그림을 직접 보세요.")
    head = f"# 확인표: 통과 ({names}만)" if not open_ else "# 확인표: 미완성\n" + "\n".join(f"- {o}" for o in open_)
    if later:
        head += f"\n\n검수 뒤에 고친 부위: {', '.join(later)}. 고친 모습은 그린 쪽만 보았으니 먼저 보세요."
    return head + "\n" + "\n".join(out) + "\n", open_


def other_parts(state: dict) -> tuple[list[str], list[str]]:
    """Parts without steps: drawn, and not drawn."""
    mine = {o[2].partition(":")[0] for v in state.get("owner", {}).values() for o in v}
    rest = [p for p in PARTS if p not in steps()["parts"]]
    return [p for p in rest if p in mine], [p for p in rest if p not in mine]


def cmd_steps(args):
    state = load_state(args.file)
    todo = ""
    print("place of the eyes: " + ("registered" if state.get("eyes") else "not registered (`face --eye-l --eye-r`)"))
    for p in steps()["parts"]:
        if p == "tone" and not tone_begun(state):
            continue
        why, later = part_open(state, p), [q for q, need in steps()["needs"].items() if p in need]
        note = f"skipped, {state['skipped'][p]}" if p in state.get("skipped", {}) else why or ("finished and reviewed" if last_review(state, p) else "finished" if not looks_at(p) else "finished, corrected after its review (no further look)" if looked_at(state, p) else "finished, NOT REVIEWED")
        print(f"{p}: {note}" + (f" | keeps back {', '.join(later)}" if why and later else ""))
        todo = todo or ("" if p in state.get("skipped", {}) or (not why and looked_at(state, p)) else p)
    if state.get("image"):
        print("thing sheet: " + ("written" if state.get("things") else "not written (`things`; best before the hair; keeps back body, ornament)"))
    if state.get("image") and state.get("row_items"):
        print("lines left out: `left` " + ("was looked at" + ("" if state["left_shown"]["sha"] == drawn_sha(state) else " before the last change") if state.get("left_shown") else "NOT LOOKED AT; `done hair` and the check list ask for it"))
    drawn, blank = other_parts(state)
    print(f"parts without steps: drawn {', '.join(drawn) or 'none'}" + (f" | not drawn {', '.join(blank)}: nothing asks for them, so look at the picture" if blank else ""))
    if state.get("approved") or not state.get("pure_lineart_stage", True):
        print(f"stage: tone, approved: {state.get('approved') or 'NOT RECORDED'}")
    else:
        print("stage: line-art; tone waits for the user's approval")
    if todo and not part_open(state, todo):
        print(f"Next: review {todo}, by someone who did not draw it")
    elif todo:
        print("Next: " + ("eyetype -> eyespot -> frame --spot -> eyeparts -> rules eyes -> canvas set --part eyes -> face" if todo == "eyes" else "rules tone -> pick tone -> fill -> canvas set --part tone:<object>" if todo == "tone" else ("rules line -> " if todo in LINE_PARTS and rules_problem(state, "line") else "") + (f"rules {todo} --sheet -> pick {todo}" if steps()["parts"][todo]["slots"] else f"rules {todo}") + f" -> canvas set --part {todo}") + f" -> done {todo}" + (f" -> review {todo}" if looks_at(todo) else ""))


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


def fine_picture(im: Image.Image, scale: float) -> Image.Image:
    """The picture with three pixels per canvas dot, so that the radii used on it fit a picture of any size. `scale` = dots per pixel."""
    return im.convert("RGB").resize((max(1, round(im.width * 3 * scale)), max(1, round(im.height * 3 * scale))), Image.LANCZOS)


def darker_than_around(grey: Image.Image, wide: float, narrow: float, least: float, gain: float) -> Image.Image:
    dark = ImageChops.subtract(grey.filter(ImageFilter.GaussianBlur(wide)), grey.filter(ImageFilter.GaussianBlur(narrow)))
    return dark.point(lambda v: min(255, max(0, round((v - least) * gain))))


def extract_lines(im: Image.Image, scale: float) -> Image.Image:
    """Line-art out of a colour picture: lines darker than what surrounds them, plus the borders between colours."""
    g = fine_picture(im, scale)
    dark = darker_than_around(g.convert("L"), 12, 3, 2, 18)  # as wide as a stroke of the AA, so soft strands and creases count too
    edge = None
    for ch in g.filter(ImageFilter.GaussianBlur(2.2)).split():
        e = ImageChops.lighter(ImageChops.difference(ImageChops.offset(ch, 2, 0), ImageChops.offset(ch, -2, 0)),
                               ImageChops.difference(ImageChops.offset(ch, 0, 2), ImageChops.offset(ch, 0, -2)))
        edge = e if edge is None else ImageChops.lighter(edge, e)
    thin = ImageChops.subtract(edge, edge.filter(ImageFilter.GaussianBlur(5))).point(lambda v: min(255, max(0, (v - 6) * 14)))
    inner = Image.new("L", g.size, 0)  # `offset` wraps around, which draws a frame along the border
    inner.paste(255, (4, 4, max(5, g.width - 4), max(5, g.height - 4)))
    return ImageChops.invert(ImageChops.lighter(dark, ImageChops.multiply(thin, inner))).convert("RGB")


SOFT_PICTURE = .36  # seven pictures with firm lines: .39 to .60; the soft one, whose creases and strands were all left out, .33


def line_firmness(im: Image.Image, scale: float) -> float:
    """How much of the lines still stands out at a fine radius: low in a soft, blurred or glowing picture."""
    grey = fine_picture(im, scale).convert("L")
    fine, wide = (sum(darker_than_around(grey, a, b, 2, 18).histogram()[128:]) for a, b in ((3, .8), (12, 3)))
    return fine / wide if wide else 1.0


def take_spot(args) -> dict:
    """The chosen place of `eyespot`, refused while the search was too narrow to have found it."""
    log = json.loads(Path(args.spot).read_text(encoding="utf-8"))
    if not 1 <= args.take <= len(log["places"]):
        raise SystemExit(f"--take needs the number of a place, 1..{len(log['places'])}")
    place = log["places"][args.take - 1]
    if len(log["sizes"]) < SPOT_SIZES:
        raise SystemExit(f"REFUSED: only {len(log['sizes'])} size(s) tried, {SPOT_SIZES} are the least. Run eyespot without --scales")
    if [place["turn"], place["scale"]] not in log["moved"]:
        raise SystemExit(f"REFUSED: this size was never moved up and down. Run: eyespot --move {args.take} --save {args.spot} --out moves.png, look at it, then take one of its places")
    if len(args.why.strip()) < 15:
        raise SystemExit("REFUSED: --why says what you saw on the sheets: why this size and height, and not a smaller, larger, higher or lower one")
    if args.eye_row >= 0:
        place = {**place, "dy": place["dy"] + (args.eye_row - 11) * LINE_HEIGHT}
    args.image, args.turn, args.scale, args.dy = log["image"], place["turn"], place["scale"], place["dy"]
    return {"place": place, "points": log["eyes"], "size": list(Image.open(log["image"]).size), "why": args.why.strip(),
            "tried": {"sizes": log["sizes"], "turns": log["turns"], "looked": len(log["places"])}}


def cmd_frame(args):
    spot = take_spot(args) if args.spot else None
    if not args.image or not args.scale:
        raise SystemExit("frame takes --spot spots.json --take N --why '...', or --image with --scale")
    if args.file and Path(args.file).exists():
        raise SystemExit(f"{REFUSED}{args.file} exists already, and a canvas keeps the place it was framed at. For another size or height give a new --file and a new --out-dir")
    if (Path(args.out_dir) / "color.png").exists():
        print(f"[SAME FOLDER] the pictures in {args.out_dir} are replaced: a canvas that was framed on them earlier no longer matches")
    src = Image.open(args.image).convert("RGB")
    fr = {"turn": args.turn, "scale": args.scale, "dx": args.dx, "dy": args.dy}
    ends = [frame_point(x, y, src.size, fr) for x in (0, src.width) for y in (0, src.height)]
    cols, rows = args.cols or round(max(x for x, _ in ends)), args.rows or math.ceil(max(y for _, y in ends) / LINE_HEIGHT)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    size = PngInfo()
    size.add_text("aa_rows", str(rows))  # so that every later command knows its scale
    apply_frame(src, src.size, fr, cols, rows).save(out / "color.png", pnginfo=size)
    lines = Image.open(args.lineart) if args.lineart else extract_lines(src, args.scale)
    apply_frame(lines, src.size, fr, cols, rows).save(out / "lineart.png", pnginfo=size)
    grid = Image.blend(Image.open(out / "color.png").convert("RGB"), Image.open(out / "lineart.png").convert("RGB"), 0.3)
    draw_ruler(grid, (0, cols, 0, rows - 1), 2)
    grid.save(out / "grid.png")
    print(f"Canvas {cols} dots x {rows} rows; the picture covers x {min(x for x, _ in ends):.0f}..{max(x for x, _ in ends):.0f}, "
          f"rows {min(y for _, y in ends) / LINE_HEIGHT:.1f}..{max(y for _, y in ends) / LINE_HEIGHT:.1f}")
    if (firm := line_firmness(lines.convert("RGB"), args.scale) if args.lineart else line_firmness(src, args.scale)) < SOFT_PICTURE:
        print(f"[SOFT] the lines of this {'line-art' if args.lineart else 'picture'} are soft (firmness {firm:.2f}, clear ones have .39 and more): strands, folds and body creases are easily overlooked. "
              "Best get a clean line drawing first (Step 0); otherwise go through lineart.png piece by piece, and take `left` seriously")
    print(f"Saved color.png, lineart.png ({'given' if args.lineart else 'drawn out of the colour picture: look at it before trusting it'}), grid.png -> {out}")
    if args.file:
        path = Path(args.file)
        state = {"image": str(out / "color.png"), "lineart": str(out / "lineart.png"), "rows_count": rows, "eye_box": "", "eye_lines": 2,
                 "eye_row": -1, "dy": 0, "rotate": 0.0, "pure_lineart_stage": True, "soft_dots": True, "row_items": {}, "clean_zones": {}, "locked_zones": {},
                 "framing": {**fr, "cols": cols}, **({"spot": spot, "eye_types": json.loads(Path(args.spot).read_text(encoding="utf-8")).get("eye_types", {})} if spot else {})}
        save_state(path, state)
        print(f"New canvas -> {path}")
        for side, e in zip(("left", "right"), spot_points(state)):  # the sheets of `eyespot` number their rows otherwise
            print(f"  {side} eye here: lid x {e['lid'][0][0]:.0f}..{e['lid'][-1][0]:.0f}, highest in R{int(min(y for _, y in e['lid']) // LINE_HEIGHT):02d}; "
                  f"iris x {min(e['iris'])[0]:.0f}..{max(e['iris'])[0]:.0f}, ends in R{int((max(y for _, y in e['iris']) - 1) // LINE_HEIGHT):02d}")
        share, tall = eye_room(state)
        if share:
            print(f"Both eyes take {share:.0%} of the canvas width, {tall:.0f} rows for every 100 dots of them (30 diary faces: usually 25-35% and 15-27 rows)")
            if tall > 36 or share < .2:
                print("[SIZE] the canvas is large for these eyes, larger than nearly all diary works: the picture will look empty. Crop the body, or decide now what fills the wide places. "
                      "Never shrink the eyes for it. Tell the user before you go on")


LID_START = (",x", "x", "r", "jI", "ｨ", "抖", "斗")  # single glyphs that can lie on an upper lid: at its first end, along it, at its last end
LID_MID = ("斗", "f", "‐", "-", "笊", "笏", "妥", "芥", "示", "宍", "芹", "竿", "羔", "尖", "劣", "斧", "芯", "ぞ", "抒", "う", "ぅ")
LID_END = ("ミ", "㍉", "ﾐ")
# iris outlines: glyph -> (side of the iris, dots it moves sideways over one row going down, the same for its upper and for its lower half, what else it brings,
# how often it opens or closes the iris row under 164 lashes of the diary)
IRIS_EDGES = {"ん": ("L", -7, -9, -6, "opens the top", 8), "灯": ("L", -3, -3, -3, "dark top", 1), "f": ("L", -2, -4, 0, "thin top", 9), "{": ("L", 0, 0, 0, "plain", 4), "ﾋ": ("L", 0, 0, 0, "plain, closes the floor", 9),
              "V": ("L", 8, 8, 8, "narrow, ends in a point", 25), "代": ("L", 6, 6, 6, "dark", 11), "弋": ("L", 10, 2, 15, "plain", 3), "乂": ("L", 14, 6, 18, "plain, round floor", 10), "う": ("L", 5, 7, -13, "light, open", 7),
              "心": ("R", 11, 18, -5, "goes on outwards", 1), "沁": ("R", 9, 8, -1, "bends like `)`, twice", 4), "狄": ("R", 10, 5, 8, "outer lash too", 2), "寸": ("R", 0, 0, 0, "dark", 1), "}": ("R", 0, 0, 0, "plain", 6),
              "ﾘ": ("R", -4, 0, -7, "white inside", 4), "り": ("R", -7, 0, -12, "white inside", 7), "リ": ("R", -7, 0, -10, "white inside", 12), "じ": ("R", -25, -25, -25, "light, round floor", 1), "ソ": ("R", -13, -6, -17, "plain, round floor", 4),
              "ﾂ": ("R", -11, 0, -15, "plain, round floor", 1), "ノ": ("R", -15, -7, -18, "plain", 15), "少": ("R", -30, 13, -22, "pale, flat floor", 1), "沙": ("R", -30, 10, -23, "dark, flat floor", 1),
              "ﾉ": ("R", -7, -3, -12, "plain, narrow", 12), "ｿ": ("R", -8, -4, -12, "plain, narrow, round floor", 4), "ツ": ("R", -11, -3, -18, "pale, round floor", 3), "シ": ("R", -3, 27, -20, "light, flat floor", 4), "〉": ("R", 0, 9, -9, "plain, a corner", 5)}
LOWER_TICK = re.compile(r"[´｀ﾞ'\"’‘ 　.]+|(?:ﾞ[;:]?|[;:]ﾞ)[ﾞ;: 　]*")  # the lower lash, or blush in its place; it is not part of the iris
EYE_LID, EYE_FLOOR = 4.0, 5.0  # refused beyond this: the accepted pictures reach 3.8 and 3.5 (ledger R42)
SPOT_SIZES = 5  # sizes that have to be tried before one is taken
EYE_SIZES = {1: (30, 62), 2: (38, 76), 3: (62, 102), 4: (88, 130)}  # dots the wider lid gets while searching, by rows: diary medians 38 (one), 48 (two) and 80 (three)


@lru_cache(maxsize=1)
def lid_strokes(font) -> dict[str, dict[int, float]]:
    """For every single glyph of the lid: how many dots below the top of the row its lid stroke runs, column by column."""
    return {g: lash_heights(lash_line(font, g)) for g in {*LID_START, *LID_MID, *LID_END, "､", "ヾ"}}


def lid_height(lid: list[tuple[float, float]], x: float) -> float:
    k = 0
    while k < len(lid) - 2 and x > lid[k + 1][0]:
        k += 1
    (xa, ya), (xb, yb) = lid[k], lid[k + 1]
    return ya + (yb - ya) * min(1, max(0, (x - xa) / max(xb - xa, 1e-6)))


def fit_lid(font, lid: list[tuple[float, float]], shift: float, job: int = 0) -> dict:
    """How closely single glyphs, laid side by side in one row, can follow a lid moved down by `shift`: it judges the place, it does not draw the eye.
    `job`: only glyphs that do it, or none in particular. A stretch no glyph reaches counts as 5 dots off (the next row takes it)."""
    x0, x1 = round(lid[0][0]), round(lid[-1][0])
    ys = {x: lid_height(lid, x) + shift for x in range(x0, x1 + 1)}
    row, strokes = math.floor(min(ys.values()) / LINE_HEIGHT), lid_strokes(font)
    mine = set(job_of(job)["glyphs"]) if job in (2, 3) else set()
    other = {g for j in steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]} - mine
    mids = [g for g in LID_MID if g not in other and (job != 1 or g in "斗f‐-")]

    def cost(g, x):
        d = [min(5, abs(h + LINE_HEIGHT * row - ys[x + c])) if x + c in ys else .5 for c, h in strokes[g].items()]
        return sum(d) / len(d) * str_width(font, g)
    best = {}  # (x reached, a glyph of the job among them) -> (cost, glyphs laid)
    for g in LID_START:
        for x in range(x0 - 6, x0 + max(8, (x1 - x0) // 4)):
            at, c = (x + str_width(font, g), not mine), cost(g, x) + 4 * max(0, x - x0)
            if at not in best or c < best[at][0]:
                best[at] = (c, ((g, x),))
    done = None
    for x in range(x0 - 6, x1 + 1):
        for has in (False, True):
            if (x, has) not in best:
                continue
            c0, laid = best[x, has]
            for g in mids:
                at, c = (x + str_width(font, g), has or g in mine), c0 + cost(g, x)
                if at not in best or c < best[at][0]:
                    best[at] = (c, laid + ((g, x),))
            for g in LID_END if has else ():
                c = c0 + cost(g, x) + 4 * max(0, x1 + 1 - x - str_width(font, g))
                if done is None or c < done[0]:
                    done = (c, laid + ((g, x),))
    if not done:
        return {}
    line = sorted((x + c, h + LINE_HEIGHT * row) for g, x in done[1] for c, h in strokes[g].items())
    off = [(abs(y - ys[x]), x) for x, y in line if x in ys]
    worst = max((sum(d for d, _ in off[k:k + 8]) / 8, off[k + 4][1]) for k in range(max(1, len(off) - 7))) if len(off) > 7 else (0, x0)
    return {"score": done[0] / (x1 - x0 + 1), "off": sum(d for d, _ in off) / max(1, len(off)), "worst": worst[0], "worst_at": (worst[1] - x0) / (x1 - x0), "row": row, "line": line}


def fit_eye(font, lid, iris, shift: float, job: int = 0, rows: int = 2) -> dict:
    """How well an eye can be built at one height. `score` only sorts places, the picture decides."""
    if job == 4:
        return fit_strip(font, lid, iris, shift, rows)
    q = fit_lid(font, lid, shift, job)
    if not q:
        return q
    floor, best = max(y for _, y in iris) + shift, None
    for n in (rows, rows - 1)[:1 if rows < 3 else 2]:  # of two large eyes one often ends a row earlier
        drop = (q["row"] + n - 1) * LINE_HEIGHT + 14 - floor  # 14: where the lower strokes of nearly all iris glyphs end
        score = q["score"] + .25 * max(0, abs(drop) - 1.5) + 1.5 * (rows - n)
        if best is None or score < best["score"]:
            best = {**q, "score": score, "drop": drop, "rows": n}
    return best


def fit_strip(font, lid, iris, shift: float, rows: int = 2) -> dict:
    """An eye whose glyph is the iris itself: the lid lies at the top of its row or on the floor of the row above, the iris ends in it.
    `rows` 1: the lid is the upper part of that glyph, 2 to 8 dots down, and nothing stands in the row above."""
    floor, level = max(y for _, y in iris) + shift, sum(y for _, y in lid) / len(lid) + shift
    out = []
    for row in range(max(1, int(floor // LINE_HEIGHT) - 1), int(floor // LINE_HEIGHT) + 1):
        drop, off = row * LINE_HEIGHT + 14 - floor, max(-3 - (level - row * LINE_HEIGHT), level - row * LINE_HEIGHT - (8 if rows == 1 else 4), 0)
        out.append({"score": .5 * off + .25 * max(0, abs(drop) - 1.5), "off": off, "worst": off, "worst_at": .5, "row": row - (rows > 1), "drop": drop, "rows": min(rows, 2), "line": []})
    return min(out, key=lambda q: q["score"], default={})


def iris_shape(iris: list[tuple[float, float]]) -> tuple[float, float, float, float, float]:
    """(middle x, middle y, half width, half height, dots it leans per dot down) of the oval through the left edge, the lowest point and the right edge."""
    (xl, yl), (xr, yr), (xb, yb) = min(iris), max(iris), max(iris, key=lambda p: p[1])
    cx, cy = (xl + xr) / 2, min((yl + yr) / 2, yb - 3)
    return cx, cy, max(3, (xr - xl) / 2), yb - cy, max(-.6, min(.6, (xb - cx) / (yb - cy)))


def iris_edge(shape, y: float, side: int) -> float:
    cx, cy, a, b, lean = shape
    return cx + lean * (y - cy) + side * a * math.sqrt(max(0, 1 - ((y - cy) / b) ** 2))


def iris_sides(iris) -> dict[str, list[tuple[float, float]]]:
    """Its outline as (y, x) from the top down, left and right: as it was read from five points on, otherwise the oval through three."""
    if len(iris) >= 5:
        k = max(range(len(iris)), key=lambda i: iris[i][1])
        return {"L": sorted((y, x) for x, y in iris[:k + 1]), "R": sorted((y, x) for x, y in iris[k:])}
    shape = iris_shape(iris)
    ys = [shape[1] - shape[3] + shape[3] * k / 12 for k in range(25)]
    return {s: [(y, iris_edge(shape, y, k)) for y in ys] for s, k in (("L", -1), ("R", 1))}


def iris_ring(iris) -> list[tuple[float, float]]:
    sides = iris_sides(iris)
    return [(x, y) for y, x in sides["L"]] + [(x, y) for y, x in sides["R"][::-1]]


@lru_cache(maxsize=None)
def outer_ink(font, g: str, side: str) -> dict[int, int]:
    """The outermost ink of a glyph on one side, dot row by dot row: this is what draws the edge of the iris."""
    out = {}
    for x, y in render_token_bitmap(font, g)["pts"]:
        out[y] = min(out.get(y, x), x) if side == "L" else max(out.get(y, x), x)
    return out


def iris_offers(font, iris, p: dict, side: str, first: list[str], most: int = 6) -> tuple[list[str], int]:
    """Glyphs for one edge of the iris in one row, and how many more there are. Ranked by how evenly their outer ink runs along the edge that was read,
    with a little for those the artist sets there often; `first` holds the ones the lid or a leaning iris asks for (ledger C55)."""
    line, top, (lo, hi), cost = iris_sides(iris)[side], p["row"] * LINE_HEIGHT, p["y"], {}
    for g, v in IRIS_EDGES.items():
        if v[0] == side:
            ink = outer_ink(font, g, side)
            off = sorted(ink[y] - lid_height(line, y + top) for y in range(int(lo), int(hi) + 1) if y in ink)
            if len(off) >= 4:  # what the glyph leaves empty at its top or foot is an edge nobody draws
                cost[g] = sum(abs(d - off[len(off) // 2]) for d in off) / len(off) + .15 * (int(hi) - int(lo) + 1 - len(off)) - .2 * math.log(1 + v[5])
    ranked = first + [g for g in sorted(cost, key=cost.get) if g not in first]
    return ranked[:most], max(0, len(ranked) - most)


def eye_places(e: dict) -> tuple[list[dict], list[dict], tuple[float, float]]:
    """What the source does at every place where a glyph can stand: the lid stretch by stretch, the iris edges row by row, and the white left and right of the iris."""
    lid, shape = e["lid"], iris_shape(e["iris"])
    x0, x1, floor = lid[0][0], lid[-1][0], shape[1] + shape[3]
    mids = max(1, math.ceil((x1 - x0 - 19) / 16 - .35))
    cuts = [x0, x0 + 8, *(x0 + 8 + (x1 - x0 - 19) * k / mids for k in range(1, mids)), x1 - 11, x1]
    lash = []
    for a, b in zip(cuts, cuts[1:]):
        r = int(lid_height(lid, (a + b) / 2) // LINE_HEIGHT)
        lash.append({"row": r, "x": (a, b), "y": tuple(lid_height(lid, x) - r * LINE_HEIGHT for x in (a, b)),
                     "over": "iris" if min(b, shape[0] + shape[2]) - max(a, shape[0] - shape[2]) > (b - a) / 2 else "white"})
    sides, rows = iris_sides(e["iris"]), []
    top = max(lid_height(lid, shape[0]), min(sides["L"][0][0], sides["R"][0][0]))
    for r in range(int(top // LINE_HEIGHT), int((floor - 1) // LINE_HEIGHT) + 1):
        lo, hi = max(r * LINE_HEIGHT, top) + 1, min((r + 1) * LINE_HEIGHT, floor) - 1
        if hi - lo >= 4:
            ends = {s: tuple(lid_height(line, y) for y in (lo, (lo + hi) / 2, hi)) for s, line in sides.items()}
            rows.append({"row": r, "y": (lo - r * LINE_HEIGHT, hi - r * LINE_HEIGHT), **ends, "lash": r == int(lid_height(lid, shape[0]) // LINE_HEIGHT), "floor": hi >= floor - 1.5})
    return lash, rows, (shape[0] - shape[2] - x0, x1 - shape[0] - shape[2])


def leans_out(rows: list[dict]) -> bool:
    """A leaning iris: in its last row the left side still runs on to the left before the floor turns in."""
    (a, m, b), (lo, hi) = rows[-1]["L"], rows[-1]["y"]
    return not rows[-1]["lash"] and (m - a) / (hi - lo) * 2 * LINE_HEIGHT < -1 and b > m


def lid_tail(e: dict, r: int) -> tuple[list[tuple[int, float]], bool]:
    """How the lid runs on through row `r`, right of the middle of the iris: its points, and whether it hides the side of the iris there. Nothing when it only grazes the row."""
    mid, line = iris_shape(e["iris"])[0], e["lid"]
    on = [(x, y) for x, y in ((x, lid_height(line, x)) for x in range(math.ceil(mid), math.floor(line[-1][0]) + 1)) if r * LINE_HEIGHT <= y < (r + 1) * LINE_HEIGHT]
    if not on or on[-1][1] - on[0][1] < 6:
        return [], False
    x, y = on[len(on) // 2]
    return on, lid_height(iris_sides(e["iris"])["R"], y) >= x - 4


def lid_ways(font, ch: str) -> list[dict[int, float]]:
    """The strokes of a glyph that can lie on a falling lid instead of its lowest one: the upper strokes of `ミ` `ﾐ` (the others then darken the iris top) and the falling arm of `x`."""
    if ch == "x":
        return [{k: 8 + k for k in range(7)}]
    if ch not in "ミﾐ":
        return []
    left, ways = {(x, y) for x, y in render_token_bitmap(font, ch)["pts"]}, []
    while left:
        todo, one = [left.pop()], []
        while todo:
            x, y = todo.pop()
            one.append((x, y))
            near = {(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)} & left
            left -= near
            todo += near
        ways.append({x: sum(b for a, b in one if a == x) / sum(a == x for a, _ in one) for x in sorted({a for a, _ in one})})
    return sorted(ways, key=lambda w: sum(w.values()) / len(w))[:-1]


def flat_top(font, ch: str) -> tuple[int, int] | None:
    """(first, last) dot of a level bar of eight dots and more right at the top of a glyph, as in `示` `芥` `宍`."""
    pts = set(render_token_bitmap(font, ch)["pts"])
    for y in range(4):
        row = [x for x in range(20) if (x, y) in pts]
        for x in row:
            if all((x + k, y) in pts for k in range(8)):
                return x, max(k for k in row if all((q, y) in pts for q in range(x, k + 1)))
    return None


IRIS_ENDS = frozenset("沁心狄りリﾘ)}｝）ソｿツﾂノﾉ")  # they draw the right side of an iris


def roofs(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[str]:
    """Neighbouring glyphs whose tops form one level bar while the lid under them bends: the eye then has a flat roof instead of an arch, however near each stroke lies."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        rows = {r: [(x, t) for x, t in v if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, v in tokens.items()}
        for r in [r for r in sorted(rows) if rows[r]][:1]:
            line, run = [(x + sum(str_width(font, c) for c in t[:i]), ch) for x, t in rows[r] for i, ch in enumerate(t)], []
            for x, ch in line + [(0, "")]:
                bar = flat_top(font, ch) if ch else None
                if bar:
                    run.append((ch, x + bar[0], x + bar[1]))
                    continue
                if len(run) > 1:
                    ys = [lid_height(e["lid"], min(max(k, e["lid"][0][0]), e["lid"][-1][0])) for k in range(run[0][1], run[-1][2] + 1)]
                    if max(ys) - min(ys) >= 4:
                        out.append(f"[EYE ROOF] R{r:02d} x {run[0][1]}..{run[-1][2]} `{''.join(q[0] for q in run)}` ({EYE_SIDES[side]}): their top bars stand level side by side, while the lid under them bends {max(ys) - min(ys):.0f} dots. "
                                   "The eye reads the top edge first: keep one such glyph, at the highest place of the lid, and take pointed or slanting tops beside it (`劣` `尖` `符` `斗` before, `ミ` `ﾐ` `x` after)")
                run = []
    return out


def reach(font, p: dict) -> list[tuple[str, float, str]]:
    """Single glyphs whose lid stroke lies near this stretch: (glyph, dots too low (+) or too high (-), what it carries)."""
    (a, b), (ya, yb), out = p["x"], p["y"], []
    pool = dict.fromkeys((LID_START if p["at"] == "first" else ()) + LID_MID + (() if p["at"] == "first" else (*LID_END, "､", "ヾ")))
    jobs = {g: j["n"] for j in steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]}
    for g in pool:
        hs = list(lid_strokes(font)[g].values())
        side = [sum(v) / len(v) - y for v, y in ((hs[:3], ya), (hs[-3:], yb))]
        if abs(sum(side) / 2) <= 3 and max(map(abs, side)) <= 5.5:
            out.append((g, sum(side) / 2, ", ".join(filter(None, ({2: "dark below", 3: "light below"}.get(jobs.get(g), ""), "flat top" if flat_top(font, g) else "")))))
    if yb - ya >= 3 and p["at"] != "first":
        for g in ("ミ", "ﾐ", "x"):
            near = min(((sum(hs[:3]) / 3 - ya + sum(hs[-3:]) / 3 - yb) / 2 for hs in (list(w.values()) for w in lid_ways(font, g))), key=abs)
            if abs(near) <= 4 and g not in [q[0] for q in out]:
                out.append((g, near, "its falling arm" if g == "x" else "by its upper strokes, the lower ones darken the iris"))
    return out


def laid_anywhere(font, p: dict) -> list[tuple[str, float, str]]:
    """For a stretch no glyph fits from end to end: glyphs whose lid stroke lies on it when they stand a little further left or right."""
    (a, b), (ya, yb), out = p["x"], p["y"], []
    for g, hs in lid_strokes(font).items():
        best = min((max(map(abs, d)), abs(x - a), sum(d) / len(d)) for x in range(round(a) - (6 if p["at"] == "first" else 2), max(round(b) - 3, round(a) + 1))
                   for d in [[h - ya - (yb - ya) / (b - a) * (x + c - a) for c, h in hs.items()]])
        if best[0] <= 4:
            out.append((g, best[2], "moved a little"))
    return out


@lru_cache(maxsize=1)
def lash_habits() -> dict:
    return json.loads(LASH_DATA.read_text(encoding="utf-8"))


LASH_OFFERS = 6  # glyphs shown for one place of the lid: these six hold the artist's own glyph in 88 of 100 places of 158 diary lashes (ledger C55)


def lash_offers(font, lash: list[dict], job: int = 0, most: int = LASH_OFFERS) -> list[tuple[list[tuple[str, float, str]], int]]:
    """For every place of one lid the few glyphs worth trying, and how many more reach it. First the slope and height of the stroke, then whether the
    artist sets the glyph at this end of a lash, then whether it has stood beside one that the next place offers."""
    at, after = lash_habits()["at"], lash_habits()["next"]
    jobs = {g: j["n"] for j in steps()["parts"]["eyes"]["jobs"] for g in j["glyphs"]}
    x0, x1, pools, out = lash[0]["x"][0], lash[-1]["x"][1], [], []
    for p in lash:
        (a, b), pool = p["x"], {}
        mid, half = ((a + b) / 2 - x0) / (x1 - x0), (b - a) / (x1 - x0) / 2 + .08
        found = reach(font, p) or laid_anywhere(font, p)
        for g, off, what in found:
            seen, hs = at.get(g[0], []), list(lid_strokes(font)[g].values())
            here = sum(abs(q - mid) <= half for q in seen) / len(seen) if len(seen) > 3 else .3
            if here >= .1 and not (job and p["over"] == "iris" and jobs.get(g, job) != job):
                pool[g] = abs(off) + abs(sum(hs[-3:]) - sum(hs[:3]) - 3 * (p["y"][1] - p["y"][0])) / 6 - 2 * here
        pools.append((found, pool))
    for i, (found, pool) in enumerate(pools):
        cost = {}
        for g, c in pool.items():
            for k in (i - 1, i + 1):
                near = sorted(pools[k][1], key=pools[k][1].get)[:most] if 0 <= k < len(lash) and lash[k]["row"] == lash[i]["row"] else []
                c -= not near or any((h[0] in after.get(g[-1], "")) if k > i else (g[0] in after.get(h[-1], "")) for h in near)
            cost[g] = c
        first = sorted(cost, key=cost.get)[:most]
        out.append((sorted((q for q in found if q[0] in first), key=lambda q: first.index(q[0])), len(found) - len(first)))
    return out


def lash_off(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[dict]:
    """Each glyph of the drawn lash rows by itself: how far its own stroke lies from the lid (+ = too low). A mean over the whole string hides the one that is off."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        mine = {r: [(x, t) for x, t in v if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, v in tokens.items()}
        for r in [r for r in sorted(mine) if mine[r]][:1]:
            for x, t in mine[r]:
                hs, at = lash_heights(lash_line(font, t)), 0
                for ch in t:
                    w = str_width(font, ch)
                    ways = [{k: h for k, h in hs.items() if at <= k < at + w}] + [{at + k: h for k, h in v.items()} for v in lid_ways(font, ch)]
                    fars = [[h + r * LINE_HEIGHT - lid_height(e["lid"], x + k) for k, h in v.items() if e["lid"][0][0] <= x + k <= e["lid"][-1][0]] for v in ways]
                    far = min((f for f in fars if len(f) > 3), key=lambda f: abs(sum(f) / len(f)), default=[])
                    if far:
                        edge = [h + r * LINE_HEIGHT - lid_height(e["lid"], x + at + k) for k, h in lash_upper(font, ch).items() if e["lid"][0][0] <= x + at + k <= e["lid"][-1][0]]
                        out.append({"edge": sum(edge) / len(edge) if edge else 99, "side": EYE_SIDES[side], "row": r, "x": x + at, "ch": ch, "off": sum(far) / len(far), "ends": (sum(far[:3]) / 3, sum(far[-3:]) / 3)})
                    at += w
    return out


def floor_fit(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict]) -> list[str]:
    """An iris of two rows and more: does each side run on from one row into the next, and is the floor closed? Depth alone lets a floor pass that shrinks at once,
    and either side alone lets one pass that shrinks a little on both. Then the rows of an iris: does one end with an iris side where the lid still runs?"""
    out, mid = [], (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2
    for side, e in enumerate(points):
        rows, shape = [], iris_shape(e["iris"])
        for p in [p for p in eye_places(e)[1] if p["row"] > lid_height(e["lid"], shape[0]) // LINE_HEIGHT]:
            ink, text = [], ""
            for x, t in tokens.get(p["row"], []):
                for ch in t:
                    w = str_width(font, ch)
                    if abs(x + w / 2 - shape[0]) <= shape[2] + 3 and ch not in " 　":
                        ink, text = ink + [(x + a, b) for a, b in render_token_bitmap(font, ch)["pts"]], text + ch
                    x += w
            if ink:
                rows.append((p["row"], text, ink))
        for (r, up, a), (s, low, b) in zip(rows, rows[1:]):
            foot, head = [x for x, y in a if 10 <= y <= 16], [x for x, y in b if y <= 6]
            if s != r + 1 or not foot or not head:
                continue
            lt, rt = min(head) - min(foot), 0 if lid_tail(e, r)[1] else max(foot) - max(head)  # under the lid the side of the iris starts anew
            narrow = [f"{n:.0f} dots on its {w}" for n, w in ((lt, "left"), (rt, "right")) if n > 2] if lt > 4 or rt > 5 or min(lt, rt) > 2 else []
            xs = sorted({x for x, _ in b})
            hole = max(((k - j - 1, j) for j, k in zip(xs, xs[1:])), default=(0, 0))
            if narrow or hole[0] > 8:
                out.append(f"[EYE FLOOR] R{s:02d} `{low}` under `{up}` ({EYE_SIDES[side]}): " + " and ".join(filter(None, (narrow and "it starts narrower than the row above, by " + ", ".join(narrow), hole[0] > 8 and f"{hole[0]} dots stand open at x {hole[1] + 1}")))
                           + f". The iris then closes twice, like two bowls. In the row above its sides end at x {min(foot):.0f}" + ("" if lid_tail(e, r)[1] else f" and {max(foot):.0f}")
                           + ": start this row there, within 2 dots, and close the ring, as `乂;;ノツ` under `んう心`: move the glyphs, one more, or wider ones")
        for p in [p for p in eye_places(e)[1] if not p["lash"]]:
            on, hidden = lid_tail(e, p["row"])
            if max(y for _, y in e["iris"]) < (p["row"] + 1) * LINE_HEIGHT + 2:
                continue  # the iris ends in this row: nothing below could close it
            put = [(ch, x + sum(str_width(font, c) for c in t[:i])) for x, t in tokens.get(p["row"], []) if (x + str_width(font, t) / 2 < mid) == (side == 0) for i, ch in enumerate(t) if ch not in " 　"]
            if not hidden or not put:
                continue
            shut = [ch for ch, x in put if ch in IRIS_ENDS and x + str_width(font, ch) > on[0][0] and x < on[-1][0]]
            ink = {(x + a, b) for ch, x in put if ch not in IRIS_ENDS for a, b in render_token_bitmap(font, ch)["pts"]}
            kept = sum(any((x + k, round(y) - p["row"] * LINE_HEIGHT) in ink for k in range(-5, 6)) for x, y in on) / len(on)
            if kept < .5:
                out.append(f"[EYE LID] R{p['row']:02d} ({EYE_SIDES[side]}): the row still ends with the lid here, which falls from x {on[0][0]} to {on[-1][0]} and hides the side of the iris; "
                           + (f"`{shut[-1]}` turns in and closes the iris one row too early" if shut else "nothing carries it on") + ". Take marks that fall with it (`ミ` `ﾐ` `x` `ヾ` `､`), and let the iris close in the row below")
    return out


def lash_words(font, state: dict, least: float = 3) -> list[str]:
    """What the eye steps can say about single glyphs: a flat roof, an iris floor that does not fit the row above, and each lash glyph that leaves the lid."""
    points = spot_points(state)
    lines = {**state, "owner": {r: [o for o in v if o[2] != "eyes:brow"] for r, v in state.get("owner", {}).items()}}
    drawn = part_tokens(lines, "eyes") if points else {}
    return (roofs(font, drawn, points) + floor_fit(font, drawn, points) if points else []) + [f"[EYE GLYPH] R{q['row']:02d} x {q['x']} `{q['ch']}` ({q['side']}): its stroke lies {abs(q['off']):.0f} dots {'below' if q['off'] > 0 else 'above'} the lid"
            + (f", {q['ends'][0]:+.0f} at its left end and {q['ends'][1]:+.0f} at its right" if abs(q["ends"][0] - q["ends"][1]) > 4 else "") + (f"; its outer points lie on it ({q['edge']:+.0f}), which is right where they are the lash and the stroke below is already iris" if q["off"] > 0 and abs(q["edge"]) <= 2.5 else "") + ". What does the source line do there? `eyeparts` names glyphs for that place"
            for q in (lash_off(font, drawn, points) if points else []) if eye_types(state).get(q["side"], {}).get("rows") != "1"  # there the lid is the head of the kanji
            for room in [thick_room(state, q["side"]) if q["off"] > 0 else 0] if abs(q["off"]) > least + room or max(map(abs, q["ends"])) > least + 3 + room]


def cmd_eyeparts(args):
    """Every place of both eyes, one by one: what the source line does there, and single glyphs whose stroke does the same. Choose each by looking."""
    font, path = load_fonts()[0], Path(args.file)
    state = load_state(path)
    points, types = spot_points(state), eye_types(state)
    if not points:
        raise SystemExit("this canvas was not framed from an eye spot, so there is nothing to read the places from: draw on `canvas zoom --try`, glyph by glyph")
    pic, strips = canvas_picture(state, "color"), []

    def edge_ink(g, s):  # where the upper half of a glyph has its outermost ink: that is the end that meets the iris edge
        xs = [x for x, y in render_token_bitmap(font, g)["pts"] if y <= 9]
        return min(xs) if s == "L" else max(xs)
    if mood := state.get("eye_types", {}).get("mood"):
        print(f"The character: {mood}")
    k, z = 4, pic.width / pic.info["dots"]

    def cell(x0, x1, r0, r1, items=(), ring=()):
        im = pic.crop(tuple(round(v * z) for v in (x0, r0 * LINE_HEIGHT, x1, r1 * LINE_HEIGHT))).resize(((x1 - x0) * k, (r1 - r0) * LINE_HEIGHT * k), Image.LANCZOS)
        if items or ring:
            im = Image.blend(im, Image.new("RGB", im.size, "white"), .4)
        d = ImageDraw.Draw(im)
        for r in range(r0, r1 + 1):
            d.line((0, (r - r0) * LINE_HEIGHT * k, im.width, (r - r0) * LINE_HEIGHT * k), fill=(120, 150, 255))
        if ring:
            d.line([((x - x0) * k, (y - r0 * LINE_HEIGHT) * k) for x, y in ring], fill=(0, 170, 60), width=2)
        if items:
            ink = Image.new("L", (x1 - x0, (r1 - r0) * LINE_HEIGHT), 255)
            for r, x, t in items:
                ImageDraw.Draw(ink).text((x - x0, (r - r0) * LINE_HEIGHT + 1), t, fill=0, font=font)
            im.paste((210, 0, 45), mask=ink.resize(im.size, Image.NEAREST).point(lambda v: 255 if v < 150 else 0))
        return im
    for side, e in zip(EYE_SIDES, points):
        lash, rows, (lw, rw) = eye_places(e)
        for i, p in enumerate(lash):
            p["at"] = "first" if i == 0 else "last" if i == len(lash) - 1 else "mid"
        t, shape = types.get(side, {}), iris_shape(e["iris"])
        print(f"\n{side} eye: {type_words(t) if t else 'no answers yet, run `eyetype --file`'}")
        if t.get("rows") == "1":
            said, put = one_row_parts(font, side, e)
            print("\n".join(said))
            r, x0, x1 = put[0][0], int(e["lid"][0][0]) - 12, int(e["lid"][-1][0]) + 12
            strips.append((f"{side}: the source, and what you read off it", [cell(x0, x1, r - 1, r + 1), cell(x0, x1, r - 1, r + 1, ring=e["lid"]), cell(x0, x1, r - 1, r + 1, ring=iris_ring(e["iris"]))]))
            real = [cell(x0, x1, r - 1, r + 1).resize((x1 - x0, 2 * LINE_HEIGHT), Image.LANCZOS)]
            for _, x, g in put:
                real.append(Image.new("RGB", (x1 - x0, 2 * LINE_HEIGHT), "white"))
                ImageDraw.Draw(real[-1]).text((x - x0, LINE_HEIGHT + 1), g, fill=0, font=font)
            strips.append((f"{side}, one kanji on it: " + " ".join(g for _, _, g in put), [cell(x0, x1, r, r + 1, [q]) for q in put]))
            strips.append((f"{side}, the same at real size: source, then " + " ".join(g for _, _, g in put), real))
            continue
        looks = "left" if lw < rw - 6 else "right" if rw < lw - 6 else "middle"
        print(f"  white: {lw:.0f} dots left of the iris, {rw:.0f} right of it" + (f"  <- you answered gaze={t['gaze']}: look again" if t.get("gaze") in ("left", "right", "middle") and {t["gaze"], looks} == {"left", "right"} else "")
              + f"; iris {2 * shape[2]:.0f} wide, its middle leans {shape[4] * LINE_HEIGHT:+.0f} dots per row. Keep these blanks: they are the gaze")
        x0, x1 = int(e["lid"][0][0]) - 10, int(e["lid"][-1][0]) + 14
        r0, r1 = min(p["row"] for p in lash), max([p["row"] for p in lash] + [p["row"] for p in rows]) + 2
        strips.append((f"{side}: the source, and what you read off it", [cell(x0, x1, r0, r1), cell(x0, x1, r0, r1, ring=e["lid"]), cell(x0, x1, r0, r1, ring=iris_ring(e["iris"]))]))
        print("  lid, from left to right (height = dots below the top of the row):")
        offers = [(reach(font, p), 0) for p in lash] if args.all else lash_offers(font, lash, t.get("job") or 0)
        for p, (got, more) in zip(lash, offers):
            (a, b), (ya, yb) = p["x"], p["y"]
            lean = math.degrees(math.atan2(ya - yb, b - a))
            print(f"   R{p['row']:02d} x {a:.0f}..{b:.0f}  height {ya:.0f} to {yb:.0f}, " + ("flat" if abs(lean) < 6 else f"{'rises' if lean > 0 else 'falls'} {abs(lean):.0f} degrees") + f", over the {p['over']}: "
                  + ("  ".join(f"{g} {o:+.0f}" + (f" {w}" if w else "") for g, o, w in got) or "no single glyph runs here: a lighter one, a blank, or the next row takes it") + (f"  ({more} more: --all)" if more > 0 else ""))
            if got:
                strips.append((f"{side} lid x {a:.0f}..{b:.0f}: source, then " + " ".join(g for g, _, _ in got),
                               [cell(int(a) - 8, int(b) + 12, p["row"], p["row"] + 1)] + [cell(int(a) - 8, int(b) + 12, p["row"], p["row"] + 1, [(p["row"], round(a) - min(lid_strokes(font)[g]), g)]) for g, _, _ in got]))
        print("  iris, row by row (dots its edge moves sideways over one row):")
        right = shape[0] + shape[2]
        falls = lid_height(e["lid"], min(right, e["lid"][-1][0])) - lid_height(e["lid"], right - 16) >= 4  # the lid runs on downwards over the right edge
        tails = {p["row"]: lid_tail(e, p["row"]) for p in rows if not p["lash"]}
        below = next((r for r, (_, hidden) in tails.items() if not hidden), -1)
        for p in rows:
            if p["lash"]:
                print(f"   R{p['row']:02d} the lash row holds its top {p['y'][1] - p['y'][0]:.0f} dots: a glyph with an iris below its stroke, or leave them out")
                continue
            on, hidden = tails[p["row"]]
            if on:
                print(f"   R{p['row']:02d} right end: the lid still runs here, x {on[0][0]}..{on[-1][0]}, falling. " + ("It hides the side of the iris: end this row with marks that fall with it (`ミ` `ﾐ` `x` `ヾ` `､`). `沁` `心` `り` would close the iris here and once more in the next row"
                      if hidden else "It passes outside the iris: first the side of the iris, then the lid beside it (`ヾ` or `x､`, starting 9-15 dots after the end of the lash)"))
            for s, name in (("L", "left"), ("R", "right"))[:1 if hidden else 2]:
                (a, m, b), tall = p[s], p["y"][1] - p["y"][0]
                up, low = ((v - u) / tall * 2 * LINE_HEIGHT for u, v in ((a, m), (m, b)))
                bend = s == "R" and falls and p["row"] == below
                leans = s == "L" and p is rows[-1] and leans_out(rows)
                got, more = iris_offers(font, e["iris"], p, s, ["沁", "心"] * bend + ["ん"] * leans, 99 if args.all else LASH_OFFERS)
                print(f"   R{p['row']:02d} {name} edge x {a:.0f} > {m:.0f} > {b:.0f}, {up:+.0f} per row in its upper half, {low:+.0f} in its lower" + (", and the floor " + f"{p['y'][1]:.0f} dots down" if p["floor"] else "") + ": "
                      + ("  ".join(f"{g} " + (f"{v[1]:+d}" if v[2] == v[3] else f"{v[2]:+d}>{v[3]:+d}") + f" ({v[4]})" for g in got for v in [IRIS_EDGES[g]]) + (f"  ({more} more: --all)" if more else "")))
                if bend:
                    print("       here the outline bends: it comes down with the falling lid, gets steeper and turns in. `リ` stands upright at once and leaves a corner under the lash; 沁 falls and turns with it, 心 falls flatter and goes on outwards")
                if leans:
                    print("       the side falls to the left before the floor turns in, for the iris leans: the long stroke of `ん` falls with it, the upper arm of `乂` `V` `弋` crosses it the other way")
                if got:
                    lo, hi = int(min(a, m, b)) - 14, int(max(a, m, b)) + 14
                    strips.append((f"{side} iris R{p['row']:02d} {name} edge: source, then " + " ".join(got), [cell(lo, hi, p["row"], p["row"] + 1, ring=iris_ring(e["iris"]))] + [
                        cell(lo, hi, p["row"], p["row"] + 1, [(p["row"], round(a) - edge_ink(g, s), g)]) for g in got]))
        look = t.get("iris", "")
        if look:
            print(f"   Its colour ({look}): " + {"dark": "`沙` `炒` `代` close it dark, `;;;` fills it", "mid": "`少` `シ` close it, a few `;;` fill it", "pale": "`ツ` `ソ` `り` close it, blanks fill it"}[look])
        if len(tails) > 1:
            print("   From one iris row to the next each side goes on within 2 dots: the lower glyph starts where the upper one ends (`乂` 2 dots left of `ん`, straight under `{`, 1 right of `Υ`; `ツ` 3, `り` 5, `ｿ` 7 right of `沁` `心`)")
        if len(e["iris"]) < 5:
            print("   (only three points of this iris were read, so its edges are those of an oval: give `eyespot` six to eight round the edge when the angle matters)")
        print("  then the outer corner (`込､` or `〃` left of the left eye, `ﾉ` `ノ` `狄` right of the right one) and the lower lash (`´´`), where the source has them")
    out = args.out or str(path.with_suffix(".eyeparts.png"))
    strips = [(name if k == 0 else "   (and)", cells[k:k + 12]) for name, cells in strips for k in range(0, len(cells), 12)]
    sheet = Image.new("RGB", (max(sum(c.width + 6 for c in cells) for _, cells in strips) + 8, sum(max(c.height for c in cells) + 26 for _, cells in strips)), (228, 228, 228))
    y = 0
    for name, cells in strips:
        ImageDraw.Draw(sheet).text((6, y + 3), name, fill=(180, 0, 0), font=font)
        x = 6
        for c in cells:
            sheet.paste(c, (x, y + 21))
            x += c.width + 6
        y += max(c.height for c in cells) + 26
    sheet.save(out)
    state["eye_places"] = True
    save_state(path, state)
    if any(t.get("rows") == "1" for t in types.values()):
        print(f"\nOpen {out}. An eye of one row stands there with every kanji of the list on it, large and at real size: which of them says at real size what the source eye says? The list is no ranking, and one row flattens every eye. "
              "Then the marks beside it, each as an item of its own, and `canvas zoom --try`. In 8 of 11 diary pairs the two eyes take different kanji (candidate C56)." + ("" if all(t.get("rows") == "1" for t in types.values()) else " The other eye, place by place, as below."))
        if all(t.get("rows") == "1" for t in types.values()):
            return
    print(f"\nOpen {out}: each place, and the few glyphs that lie on it, usually stand there and can join a neighbour. They are offers and no ranking: a glyph outside them may be right.\n"
          "Choose place by place: is the lash thick here or thin, is there iris, dark or light under it, does the glyph before it leave at the height where this one starts? A kanji where the source is thin is too much; a blank is a choice too.\n"
          "Then write the patch with every glyph as an item of its own, [x, glyph], and look at it with `canvas zoom --try`. A ready string from the diary shows how one eye was solved, not this one.")


def spot_points(state: dict) -> list[dict]:
    """The lids and irises read off the picture, in canvas dots; empty when the canvas was not framed from an eye spot."""
    spot, fr = state.get("spot"), state.get("framing")
    return [{k: [frame_point(*p, spot["size"], fr) for p in v] for k, v in e.items()} for e in spot["points"]] if spot and fr else []


def drawn_eyes(font, tokens: dict[int, list[tuple[int, str]]], points: list[dict], jobs=(0, 0)) -> list[dict]:
    """How far each drawn eye lies from the picture: lash from the lid (mean, and at either end), iris floor and middle.
    Where the glyph is the iris itself (job 4) one row holds the whole eye: only its floor is measured then."""
    mid, out = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2, []
    for side, e in enumerate(points):
        mine = {r: [(x, t) for x, t in items if (x + str_width(font, t) / 2 < mid) == (side == 0)] for r, items in tokens.items()}
        rows = [r for r in sorted(mine) if mine[r]]
        flat = jobs[side] == 4 and not iris_below(mine, rows[0]) if rows else False
        if len(rows) < 2 and not flat:
            out.append({})
            continue
        top, hs = rows[0], {}
        for x, t in mine[top]:
            hs.update({x + k: LINE_HEIGHT * top + v for k, v in lash_heights(lash_line(font, t)).items()})
        far = {x: y - lid_height(e["lid"], x) for x, y in hs.items() if e["lid"][0][0] <= x <= e["lid"][-1][0]}
        for x, t in mine[top]:  # `ﾐ` and `x` may carry the lid with another stroke than their lowest one
            for i, ch in enumerate(t):
                at = x + sum(str_width(font, c) for c in t[:i])
                was = [abs(far[k]) for k in range(at, at + str_width(font, ch)) if k in far]
                for way in lid_ways(font, ch):
                    new = {at + k: h + LINE_HEIGHT * top - lid_height(e["lid"], at + k) for k, h in way.items() if at + k in far}
                    if len(new) > 3 and was and sum(map(abs, new.values())) / len(new) < sum(was) / len(was):
                        far.update(new)
                        was = list(map(abs, new.values()))
        far = list(far.items())
        ink = []
        whole = {g for k in one_row()["kanji"] for g in k["glyphs"] + k["list"]} if flat else ()
        eye = [(x + sum(str_width(font, c) for c in t[:i]), ch) for x, t in mine[top] for i, ch in enumerate(t) if ch in whole]
        if eye:  # the marks beside the kanji are lash: its middle is the middle of the iris alone
            x, ch = min(eye, key=lambda q: abs(q[0] + 8 - sum(p[0] for p in e["iris"]) / len(e["iris"])))
            a, b, _ = iris_box(font, ch)
            ink.append((x + a, x + b, top * LINE_HEIGHT + ink_box(font, ch)[3]))
        for r in [] if eye else rows[:1] if flat else rows[1:]:
            for x, t in mine[r]:
                body = re.sub(r"[ﾉノ^ 　.]+$", "", t)
                lead = re.match(r"[⌒込､ 　.^]*", body).end()
                if body[lead:] and not LOWER_TICK.fullmatch(body[lead:]):
                    a, b, _, low = ink_box(font, body[lead:])
                    ink.append((x + str_width(font, body[:lead]) + a, x + str_width(font, body[:lead]) + b, r * LINE_HEIGHT + low))
        if not far or not ink:
            out.append({})
            continue
        far.sort()
        third = max(1, len(far) // 3)
        xs = [x for x, _ in e["iris"]]
        out.append({"lid": 0.0 if flat else sum(abs(d) for _, d in far) / len(far), "ends": [sum(d for _, d in v) / len(v) for v in (far[:third], far[-third:])],
                    "rows": len({i[2] // LINE_HEIGHT for i in ink}),
                    "floor": max(i[2] for i in ink) - max(y for _, y in e["iris"]), "side": (min(i[0] for i in ink) + max(i[1] for i in ink) - min(xs) - max(xs)) / 2})
    return out


def read_points(text: str, least: int, what: str) -> list[tuple[float, float]]:
    try:
        pts = [tuple(float(v) for v in p.split(":")) for p in text.split(",")]
        if len(pts) >= least and all(len(p) == 2 for p in pts):
            return pts
    except ValueError:
        pass
    raise SystemExit(f"{what} takes at least {least} points 'x:y,x:y,...' in picture pixels, left to right")


EYE_SIDES = ("left", "right")  # as seen on the screen
SIDE_NAMES = {"left": "왼눈", "right": "오른눈"}
EYE_LOOK = {  # what is read off an eye before any glyph, in this order: word -> how the check list says it
    "open": ("how far it is open", {"closed": "감은 눈", "narrow": "가늘게 뜬 눈", "half": "반쯤 뜬 눈", "usual": "보통으로 뜬 눈", "wide": "크게 뜬 눈"}),
    "corner": ("the outer corner against the inner one", {"up": "눈꼬리가 올라감", "level": "눈꼬리가 나란함", "down": "눈꼬리가 처짐"}),
    "gaze": ("where the eye looks: the side of the white to which the iris has moved", {"left": "화면 왼쪽을 봄", "right": "화면 오른쪽을 봄", "middle": "정면을 봄", "up": "올려다봄", "down": "내려다봄"}),
    "lean": ("how the iris stands: its long axis, and to which side its top leans", {"upright": "홍채가 곧게 선 타원", "round": "홍채가 동그람", "flat": "꺼풀에 잘려 납작한 홍채", "left": "홍채 위쪽이 왼쪽으로 기욺", "right": "홍채 위쪽이 오른쪽으로 기욺"}),
    "lash": ("the band of the upper lash", {"thin": "얇은 속눈썹", "usual": "보통 속눈썹", "thick": "굵은 속눈썹"}),
    "under": ("what lies right below that band: a gap before the iris, its dark top, a white light, or a flat strip of iris under a mere line",
              {"apart": "아래가 떠 있고 홍채는 더 밑에서 시작", "dark": "바로 아래 어두운 홍채", "light": "바로 아래 흰빛", "strip": "얇은 꺼풀에 납작한 홍채가 바로 붙음"}),
    "iris": ("its colour", {"pale": "옅은 홍채", "mid": "중간 홍채", "dark": "짙은 홍채"}),
    "shine": ("where the largest white light sits in the iris", {"none": "흰빛 없음", "left": "흰빛 왼쪽", "right": "흰빛 오른쪽", "middle": "흰빛 가운데", "top": "흰빛 위쪽"}),
    "rows": ("rows from the lash to the iris floor at the size you want (1: the glyph holds the whole eye, so job 4)", {"1": "한 줄", "2": "두 줄", "3": "세 줄", "4": "네 줄"}),
}
SHUT_LOOK = {k: EYE_LOOK[k] for k in ("open", "corner")} | {  # the same for a closed eye, which is one line and no iris
    "bend": ("which way the one line of the closed eye bends: `down` hangs (at rest, eyes cast down), `up` arches (a smile), `slant` hardly bends",
             {"down": "아래로 처진 선", "up": "위로 볼록한 선", "slant": "기운 선"}), "lash": EYE_LOOK["lash"]}


def shut_form(bend: str) -> dict:
    return next((c for c in steps()["parts"]["eyes"]["closed"] if c["bend"] == bend), {})


def shut_lines(t: dict) -> list[str]:
    c = shut_form(t["bend"])
    out = [f"  {c['name']}: {c['when']}", f"  다이어리 {c['work']}" if c["work"][0].isdigit() else f"  {c['work']}"]
    for r in c["thick" if t["lash"] == "thick" else "light"]:
        out += ["     " + r[0]] + ["     " + q for q in r[1:]] + [""]
    return out[:-1]


def line_bend(font, items: dict[int, list[tuple[int, str]]]) -> float:
    """How far the middle of one drawn line stands above its two ends, in dots; negative when it hangs."""
    r0, x0 = min(items), min(x for v in items.values() for x, _ in v)
    im = Image.new("L", (max(x + str_width(font, t) for v in items.values() for x, t in v) - x0 + 4, (max(items) - r0 + 1) * LINE_HEIGHT), 255)
    for r, v in items.items():
        for x, t in v:
            ImageDraw.Draw(im).text((x - x0, (r - r0) * LINE_HEIGHT), t, fill=0, font=font)
    ink = [(x, y) for x in range(im.width) for y in range(im.height) if im.getpixel((x, y)) < 128]
    a, b = min(x for x, _ in ink), max(x for x, _ in ink)
    mean = lambda lo, hi: sum(q := [y for x, y in ink if a + lo * (b - a) <= x <= a + hi * (b - a)]) / max(1, len(q))
    return (mean(0, .2) + mean(.8, 1)) / 2 - mean(.35, .65)


def shut_note(font, t: dict, mine: dict[int, list[tuple[int, str]]]) -> str:
    """What is wrong with a drawn closed eye: an iris under it, several kanji, or a line that bends the other way."""
    dark = [c for v in mine.values() for _, s in v for c in s if re.match("[一-鿿々〆]", c) and c not in "冖二三彡込"]
    if len(dark) > (1 if t["lash"] == "thick" else 0):
        return f"{''.join(dark)!r} makes it look half open: " + ("a thick closed lash takes one kanji, in the middle" if t["lash"] == "thick" else "a closed eye with a light lash takes none")
    bend = line_bend(font, mine)
    if t["bend"] == "up" and bend < 0 or t["bend"] == "down" and bend > 0:
        return f"it bends {'up' if bend > 0 else 'down'} by {abs(bend):.0f} dots, chosen was `{t['bend']}`"
    return ""


def eye_types(store: dict) -> dict[str, dict]:
    """The answers of `eyetype` per eye, from a canvas or a spots file."""
    t = store.get("eye_types", {})
    return {side: t[side] for side in EYE_SIDES if side in t}


def job_of(n: int) -> dict:
    return next((j for j in steps()["parts"]["eyes"]["jobs"] if j["n"] == n), {})


def job_lines(job: dict) -> list[str]:
    out = [f"  {job['n']}. {job['name']}: {job['shows']}. {job['when']}"]
    for p in job["pieces"]:
        out += [f"     다이어리 {p['work']}번"] + ["       " + q for q in p["rows"]]
    return out


def one_row() -> dict:
    return steps()["parts"]["eyes"]["one_row"]


def one_row_lines() -> list[str]:
    """The kanji that hold a whole eye, by the form of the iris they draw; the marks before and after them; pairs of the diary."""
    one = one_row()
    out = [f"  한 줄 눈: {one['say']}"]
    for k in one["kanji"]:
        out.append(f"   {k['form']}: {' '.join(k['glyphs'])}" + (f" (강의 목록에만: {' '.join(k['list'])})" if k["list"] else "") + f". {k['note']}")
    for side in EYE_SIDES:
        out.append(f"   {SIDE_NAMES[side]}: 앞에 {' '.join(f'`{m}`' for m in one['before'][side])}, 뒤에 {' '.join(f'`{m}`' for m in one['after'][side])}, 또는 아무것도 없음")
    out.append(f"   {one['below']}")
    for p in one["pieces"]:
        out += [f"     다이어리 {p['work']}번"] + ["       " + q for q in p["rows"]]
    return out


def iris_box(font, g: str) -> tuple[int, int, int]:
    """(left, right, height of the lid) of a kanji that holds a whole eye: its lowest long bar in the upper half is the lid, the ink below it the iris; -1 = no lid of its own."""
    pts, lid = set(render_token_bitmap(font, g)["pts"]), -1
    for y in range(9):
        lid = max([lid] + [y for x in range(20) if all((x + k, y) in pts for k in range(8))])
    xs = [x for x, y in pts if y > lid]
    return min(xs), max(xs), lid


def one_row_parts(font, side: str, e: dict) -> tuple[list[str], list[tuple[int, int, str]]]:
    """One eye of one row: where each kanji stands when its iris lies on the one that was read, and how much room is left before and after it."""
    one, shape = one_row(), iris_shape(e["iris"])
    row, (x0, x1) = fit_strip(font, e["lid"], e["iris"], 0, 1)["row"], (e["lid"][0][0], e["lid"][-1][0])
    lines, put = [], []
    for k in one["kanji"]:
        at = {}
        for g in k["glyphs"] + k["list"]:
            a, b, _ = iris_box(font, g)
            put.append((row, round(shape[0] - (a + b) / 2), g))
            at.setdefault(put[-1][1], []).append(g)
        lines.append(f"   {k['form']}: " + ", ".join(f"{' '.join(v)} at x {x}" for x, v in sorted(at.items())))
    x = sorted(q[1] for q in put)[len(put) // 2]
    out = [f"  one row, R{row:02d}: lid x {x0:.0f}..{x1:.0f}, middle of the iris x {shape[0]:.0f}, iris {2 * shape[2]:.0f} wide. The kanji is lid and iris at once, so nothing is matched stroke by stroke.",
           "  What kind of iris is it (round, closed below, open to one side, dark, no lid)? Here the iris of each kanji lies on the one you read:", *lines,
           f"  Beside a kanji at x {x}: {max(0, x - x0):.0f} dots to the start of the lid, {max(0, x1 - x - 16):.0f} from the kanji to its end; the outer corner lies {'before' if side == 'left' else 'after'} it. Marks of the diary for this eye, with their widths:"]
    for name, marks in (("before", one["before"][side]), ("after", one["after"][side])):
        out.append(f"   {name}: " + "  ".join(f"`{m}` {str_width(font, m)}" for m in marks) + ", or nothing")
    return out + [f"  R{row + 1:02d}: {one['below']}", f"  R{row - 1:02d}: brow or crease, where the source has one: `--` `___` `''^~￣`"], put


def eye_jobs(text: str, below: bool = True) -> set[int]:
    """What the glyphs of a lash row do, as far as they are sorted; empty for the others. `below`: an iris follows in the next rows."""
    found = {j["n"] for j in steps()["parts"]["eyes"]["jobs"] if set(j["glyphs"]) & set(text)}
    return {4} if found and not below else found or ({1} if re.search(r"[斗f⌒][‐\-]{1,3}[ミ㍉ﾐ]", text) else set())


def type_words(t: dict) -> str:
    look = EYE_LOOK if t.get("job") else SHUT_LOOK
    words = " · ".join(look[k][1][t[k]] for k in look if k in t)
    return words + (f" → {t['job']}번 {job_of(t['job'])['name']}" if t.get("job") else " → 홍채 없이 선 하나") + f" · {t['why']}"


def iris_below(mine: dict[int, list[tuple[int, str]]], top: int) -> bool:
    """Whether anything but a lower lash, a corner or a soft arch stands below the row `top` of one eye."""
    rest = [t for r, items in mine.items() if r > top for _, t in items]
    return any(not LOWER_TICK.fullmatch(t) and not re.fullmatch(r"[込､⌒ﾉノ^´｀'\"冖‐\- 　.]*", t) for t in rest)


def job_notes(font, state: dict, korean: bool = False) -> list[str]:
    """Where a drawn lash row does another job than the one chosen for it: a remark, since the four groups overlap."""
    types, out = eye_types(state), []
    lines = {**state, "owner": {r: [o for o in v if o[2] != "eyes:brow"] for r, v in state.get("owner", {}).items()}}
    rows, points = part_tokens(lines, "eyes"), spot_points(state)
    mid = (points[0]["lid"][-1][0] + points[1]["lid"][0][0]) / 2 if points else sum(parse_eyes(*state["eyes"])[k][i] for k, i in (("le", 1), ("re", 0))) / 2 if state.get("eyes") and all(state["eyes"]) else None
    box = state.get("eye_types", {}).get("boxes", {})
    if mid is None and len(box) == 2:  # closed eyes have no `eyespot`; `eyetype --file` has their boxes, two pixels per dot
        mid = (box["left"][2] + box["right"][0]) / 4
    for side, t in types.items():
        mine = {r: [(x, s) for x, s in items if mid is None or (x + str_width(font, s) / 2 < mid) == (side == "left")] for r, items in rows.items()}
        if not t.get("job"):  # a closed eye
            drawn = {r: v for r, v in mine.items() if v}
            if said := shut_note(font, t, drawn) if drawn and "bend" in t else "":
                out.append(f"{SIDE_NAMES[side]}, 감은 눈: {said}" if korean else f"[EYE TYPE] R{min(drawn):02d} closed eye ({side}): {said}. Look at the eye again, then change the line, or the answer (`eyetype --file`)")
            continue
        for r in sorted(mine):
            text = "".join(s for _, s in mine[r])
            if jobs := eye_jobs(text, iris_below(mine, r)):
                if t.get("job") not in jobs:
                    does = ", ".join(f"{n} {job_of(n)['name']}" for n in sorted(jobs))
                    out.append(f"{SIDE_NAMES[side]}에 그린 `{text.strip('　 ')}`는 {does} 쪽 글자라 고른 일과 다름" if korean else
                               f"[EYE TYPE] R{r:02d} {text.strip('　 ')!r} ({side}) does job {does}; chosen was {t['job']} {job_of(t['job'])['name']}" +
                               ". One of the two is wrong: look at the eye again, then change the string, or the answer (`eyetype --file`)")
                break
    return out


def read_type(text: str) -> dict:
    """'open=usual lash=thick ... job=2 => what the eye says, and why this job'"""
    head, _, why = text.partition("=>")
    got = dict(w.split("=", 1) for w in head.split() if "=" in w)
    look = SHUT_LOOK if got.get("open") == "closed" else EYE_LOOK
    need = [*look] if look is SHUT_LOOK else [*look, "job"]
    bad = [f"{k}={got[k]}: one of {' | '.join(look[k][1])}" for k in need if k in got and k != "job" and got[k] not in look[k][1]]
    bad += [f"{k} is missing" for k in need if k not in got] + [f"{k}: no such question" + (" for a closed eye" if need[-1] != "job" else "") for k in got if k not in need]
    if "job" in need and "job" in got and got["job"] not in "1234":
        bad.append(f"job={got['job']}: 1 | 2 | 3 | 4")
    elif "job" in need and got.get("rows") == "1" and got.get("job", "4") != "4":
        bad.append(f"rows=1 job={got['job']}: in an eye of one row the glyph is lid and iris at once, that is job 4")
    if len(why.strip()) < 15:
        bad.append("after `=>`: what this eye says (awake, drowsy, sharp, soft ...), and why the lash row gets this job")
    if bad:
        raise SystemExit(REFUSED + "\n  ".join(bad))
    return {**{k: got[k] for k in need if k != "job"}, **({"job": int(got["job"])} if "job" in need else {}), "why": why.strip()}


def cmd_eyetype(args):
    """What kind of eyes are these? First call: both eyes, large and plain. Second call: the answers, which later steps read."""
    if bool(args.save) == bool(args.file):
        raise SystemExit("eyetype takes --save spots.json before the picture is framed, or --file canvas.json afterwards")
    f_hk, path = load_fonts()[0], Path(args.save or args.file)
    if args.file:
        store = load_state(path)
        im = canvas_picture(store, "color")
        k = im.width / im.info["dots"]
    else:
        store = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if args.image and store.get("image") != str(Path(args.image).resolve()):
            store = {"image": str(Path(args.image).resolve())}
        if not Path(store.get("image") or "-").is_file():
            raise SystemExit(f"cannot open {store['image']}" if store.get("image") else "the first call needs --image")
        im, k = Image.open(store["image"]).convert("RGB"), 1
    types = store.setdefault("eye_types", {})

    def keep():
        if args.file:
            save_state(path, store)
        else:
            path.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    boxes, answers = {"left": args.box_l, "right": args.box_r}, {"left": args.is_l, "right": args.is_r}
    if any(boxes.values()):
        if any(answers.values()):
            raise SystemExit(f"{REFUSED}look at the sheet first, answer in a second call")
        for side, b in boxes.items():
            if b:
                x0, y0, x1, y1 = (round(float(v) * k) for v in b.split(","))
                if not (0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height):
                    raise SystemExit(f"--box-{side[0]} {b} lies outside the picture ({im.width / k:.0f} x {im.height / k:.0f})")
                types.setdefault("boxes", {})[side] = [x0, y0, x1, y1]
                types.pop(side, None)
        out = str(path.with_suffix(".eyetype.png"))
        type_sheet(f_hk, im, types["boxes"]).save(out)
        ask_to_open(store, "eyetype", out)
        keep()
        print(f"Open {out}: the eyes alone, and how much of them is left at one, two, three and four rows. No ruler, no points, no glyph yet. Whose eyes are these, and what do they say?\n"
              "First --mood: who is this, and what do the eyes show of the character? Then for each eye (--is-l the left one on the screen, --is-r the right one), and "
              f"{SEEN}:")
        for word, (ask, says) in EYE_LOOK.items():
            print(f"  {word:7}{' | '.join(says):44} {ask}")
        print(f"  {'job':7}{'1 | 2 | 3 | 4':44} what the lash row has to do. None is right or wrong, they are for different eyes (the glyphs come after your answer):")
        print("\n".join(f"    {j['n']}. {j['name']}: {j['when']}" for j in steps()["parts"]["eyes"]["jobs"]))
        print("  --mood '...' --is-l 'open=usual corner=up gaze=right lean=upright lash=thick under=dark iris=dark shine=top rows=2 job=2 => what this eye does, and why this job'\n"
              f"  A closed eye: 'open=closed corner=down bend=down lash=thin => ...'. bend: {' | '.join(SHUT_LOOK['bend'][1])}, {SHUT_LOOK['bend'][0]}")
        return
    if not any(answers.values()):
        raise SystemExit("eyetype takes --box-l / --box-r (around each eye, brow and cheek left out), then --is-l / --is-r")
    must_open(store, ["eyetype"], args.seen)
    for side, text in answers.items():
        if text and side not in types.get("boxes", {}):
            raise SystemExit(f"{REFUSED}the {side} eye was not looked at yet: --box-{side[0]} x0,y0,x1,y1")
        if text:
            types[side] = read_type(text)
    if args.mood:
        types["mood"] = args.mood.strip()
    if len(types.get("mood", "")) < 15:
        raise SystemExit(f"{REFUSED}--mood says who this is and what the eyes show of it (startled, calm, sly, drowsy ...), in one line. The glyphs have to give that back, not only the lines")
    keep()
    got = eye_types(store)
    for side, t in got.items():
        print(f"{side}: {type_words(t)}")
        if t.get("job") and t["rows"] != "1" and job_of(t["job"])["under"] != t["under"]:
            print(f"  you saw `{t['under']}`, which mostly goes with job {next(j['n'] for j in steps()['parts']['eyes']['jobs'] if j['under'] == t['under'])}. Job {t['job']} is right only where the row cut makes it so: the place you take has to show that")
        if t["open"] == "closed":
            print("\n".join(shut_lines(t)))
            print("  One line, no iris: these forms show how it is built, the source line decides (candidate C30). Let its thick stretch fall into one row and hand the bend to the next. "
                  "No `eyespot`: `frame --image --scale`, then `canvas set --part eyes --break 'E1=>the eyes are closed'`")
    if len({t.get("job") for t in got.values()}) > 1 or len({t.get("rows") for t in got.values()}) > 1:
        print("The two eyes differ. In 39 of 53 diary faces both lash rows do the same job; a tilted head, a wink or another row cut is a reason, two answers given apart from each other are none")
    waits = [s for s in types.get("boxes", {}) if s not in got]
    if waits:
        print(f"Still to answer: {', '.join(waits)}")
    elif any(t.get("job") for t in got.values()):
        out = str(path.with_suffix(".eyejobs.png"))
        small = [side for side, t in got.items() if t.get("rows") == "1"]
        type_sheet(f_hk, im, types["boxes"], {side: {**job_of(t["job"]), **({"pieces": one_row()["pieces"]} if side in small else {})} for side, t in got.items() if t.get("job")}).save(out)
        print("\n".join([line for n in sorted({t["job"] for side, t in got.items() if t.get("job") and side not in small}) for line in job_lines(job_of(n))] + (one_row_lines() if small else [])))
        print(f"Open {out}: your eyes beside diary eyes with that job. Would yours look right drawn this way? If not, answer again."
              + ("" if args.file or len(got) < 2 else f"\nNext: eyespot --save {path}, which tries sizes for {' and '.join(sorted({t['rows'] for t in got.values() if 'rows' in t}))} row(s)"))


def type_sheet(font, im: Image.Image, boxes: dict, jobs: dict | None = None) -> Image.Image:
    """The eyes cut out of the picture, large; beside them how they look at the size of one to four rows, or diary eyes of the chosen job."""
    rows = []
    for side in EYE_SIDES:
        if side not in boxes or (jobs is not None and side not in jobs):
            continue
        x0, y0, x1, y1 = boxes[side]
        cut, wide = im.crop((x0, y0, x1, y1)), 420 if jobs is None else 260
        cells = [cut.resize((wide, max(1, round(wide * cut.height / cut.width))), Image.LANCZOS)]
        if jobs is None:
            cells += [cut.resize((w, max(1, round(w * cut.height / cut.width))), Image.LANCZOS) for w in (42, 60, 100, 138)]
        else:
            for p in jobs[side]["pieces"]:
                ink = Image.new("RGB", (max(str_width(font, r) for r in p["rows"]) + 8, len(p["rows"]) * LINE_HEIGHT + 4), "white")
                for i, r in enumerate(p["rows"]):
                    ImageDraw.Draw(ink).text((4, 2 + i * LINE_HEIGHT), r, fill=0, font=font)
                cells += [ink.resize((ink.width * 2, ink.height * 2), Image.NEAREST), ink]
            if len(cells) > 7:  # the pairs of one-row eyes: three to a line
                lines = [cells[i:i + 6] for i in range(1, len(cells), 6)]
                block = Image.new("RGB", (max(sum(c.width + 14 for c in line) for line in lines), sum(max(c.height for c in line) + 8 for line in lines)), (225, 225, 225))
                at = 0
                for line in lines:
                    for i, c in enumerate(line):
                        block.paste(c, (sum(q.width + 14 for q in line[:i]), at))
                    at += max(c.height for c in line) + 8
                cells = [cells[0], block]
        rows.append((f"{side}" + ("   large | about one row | two | three | four" if jobs is None else f"   job {jobs[side]['n']}: diary {', '.join(str(p['work']) for p in jobs[side]['pieces'])}, each at x2 and x1"), cells))
    out = Image.new("RGB", (max(sum(c.width + 14 for c in cells) for _, cells in rows) + 14, sum(max(c.height for c in cells) + 34 for _, cells in rows)), (225, 225, 225))
    y = 0
    for name, cells in rows:
        ImageDraw.Draw(out).text((8, y + 4), name, fill=(180, 0, 0), font=font)
        x = 14
        for c in cells:
            out.paste(c, (x, y + 26))
            x += c.width + 14
        y += max(c.height for c in cells) + 34
    return out


def cmd_eyespot(args):
    """Where can both eyes be drawn well? Every size at its best height, or one size moved up and down (`--move`). Look at the sheet."""
    f_hk, _ = load_fonts()
    path = Path(args.save)
    log = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    types = eye_types(log or {})
    if len(types) < 2 or not all(t.get("job") for t in types.values()):
        raise SystemExit(f"{REFUSED}look at the eyes before measuring them: eyetype --image <picture> --box-l x0,y0,x1,y1 --box-r x0,y0,x1,y1 --save {path}\n"
                         "  Its answers say which sizes and which strings to try. One visible eye or closed eyes have no spot: `frame --image --scale`, then `eyetype --file`")
    kinds = [types[side] for side in EYE_SIDES]
    if args.move:
        if not 1 <= args.move <= len(log.get("places", [])):
            raise SystemExit(f"--move takes the number of a place in {path}; run the search over sizes first")
        base = log["places"][args.move - 1]
        turns, sizes = [base["turn"]], [base["scale"]]
    else:
        if not all((args.image, args.lid_l, args.iris_l, args.lid_r, args.iris_r)):
            raise SystemExit("the search needs --image, --lid-l, --iris-l, --lid-r and --iris-r")
        eyes = [{"lid": read_points(lid, 4, "--lid-l / --lid-r"), "iris": read_points(iris, 3, "--iris-l / --iris-r")}
                for lid, iris in ((args.lid_l, args.iris_l), (args.lid_r, args.iris_r))]
        if log["image"] != str(Path(args.image).resolve()):
            raise SystemExit(f"{REFUSED}{path.name} belongs to {Path(log['image']).name}: run `eyetype` for this picture")
        if json.dumps(log.get("eyes")) != json.dumps(eyes):
            log = {"image": log["image"], "eye_types": log["eye_types"], "eyes": json.loads(json.dumps(eyes)), "sizes": [], "turns": [], "moved": [], "places": []}
        width, room = max(e["lid"][-1][0] - e["lid"][0][0] for e in eyes), EYE_SIZES[max(int(t["rows"]) for t in kinds)]
        lo, hi, step = (float(v) for v in args.scales.split(",")) if args.scales else (room[0] / width, room[1] / width, 2 / width)
        turns, sizes = [float(v) for v in args.turns.split(",")], [round(lo + i * step, 4) for i in range(int((hi - lo) / step + 1e-6) + 1)]
    im = Image.open(log["image"]).convert("RGB")
    found = []
    for turn in turns:
        for s in sizes:
            fr = {"turn": turn, "scale": s, "dx": 0, "dy": 0}
            put = [{k: [frame_point(*p, im.size, fr) for p in v] for k, v in e.items()} for e in log["eyes"]]
            here = []
            for shift in range(0, LINE_HEIGHT, 2):
                q = [fit_eye(f_hk, e["lid"], e["iris"], shift, t["job"], int(t["rows"])) for e, t in zip(put, kinds)]
                if all(q):
                    here.append({"turn": turn, "scale": s, "shift": shift, "score": q[0]["score"] + q[1]["score"], "eyes": q})
            if here:
                found += sorted(here, key=lambda h: h["shift"]) if args.move else [min(here, key=lambda h: h["score"])]
    if not found:
        raise SystemExit("No place where both eyes can be built: check the points, or widen --scales / --turns")
    if not args.move:
        log["sizes"], log["turns"] = sorted({*log["sizes"], *sizes}), sorted({*log["turns"], *turns})
        ranked = sorted(found, key=lambda h: h["score"])
        if len(sizes) > 2 and ranked[0]["scale"] in (sizes[0], sizes[-1]):
            print(f"[EDGE] the best size {ranked[0]['scale']:.3f} is the {'smallest' if ranked[0]['scale'] == sizes[0] else 'largest'} one tried: the real one may lie outside, go on in that direction")
        found = sorted(ranked[: args.top], key=lambda h: (h["turn"], h["scale"]))
    elif [turns[0], sizes[0]] not in log["moved"]:
        log["moved"].append([turns[0], sizes[0]])
    sheets = []
    for h in found:
        up = min(q["row"] for q in h["eyes"])
        h["dy"] = h["shift"] + (11 - up) * LINE_HEIGHT  # the higher lash in R11; `frame --eye-row` moves it by whole rows
        log["places"].append({k: h[k] for k in ("turn", "scale", "dy", "score", "eyes")})
        n = len(log["places"])
        fr = {"turn": h["turn"], "scale": h["scale"], "dx": 0, "dy": h["shift"]}
        put = [{k: [frame_point(*p, im.size, fr) for p in v] for k, v in e.items()} for e in log["eyes"]]
        span = put[1]["lid"][-1][0] - put[0]["lid"][0][0]
        sizes_say = " ".join(f"{e['lid'][-1][0] - e['lid'][0][0]:.0f}" for e in put)
        words = []
        for side, e, t, q in zip(EYE_SIDES, put, kinds, h["eyes"]):
            hs = [y - q["row"] * LINE_HEIGHT for _, y in (e["lid"][0], min(e["lid"], key=lambda p: p[1]), e["lid"][-1])]
            near = min((o for n in (1, 2, 3) if t["job"] in (1, 2, 3) and n != t["job"] for o in [{**fit_lid(f_hk, e["lid"], 0, n), "n": n}] if "off" in o), key=lambda o: o["off"], default=None)
            words.append(f"{side}: lid {'-'.join(f'{v:.0f}' for v in hs)} below the top of its row, single glyphs {q['off']:.1f} off (worst {q['worst']:.0f}, {('first', 'middle', 'last')[min(2, int(q['worst_at'] * 3))]} third), iris floor {q['drop']:+.0f}"
                         + (f", {q['rows']} rows" if max(int(t["rows"]) for t in kinds) > 2 else "") + (f" (job {near['n']} would lie closer: {near['off']:.1f})" if near and near["off"] < q["off"] - 1 else ""))
        print(f"{n}: turn {h['turn']:+g}  scale {h['scale']:.3f}  dy {h['dy']}  | lids {sizes_say} dots wide, both {span:.0f}\n     " + "\n     ".join(words))
        sheets.append(spot_panel(f_hk, im, fr, put, h["eyes"], f"{n}: turn {h['turn']:+g} scale {h['scale']:.3f}"))
    path.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    cols = 2 if len(sheets) > 3 else 1
    w, tall = max(i.width for i in sheets) + 6, [max(i.height for i in sheets[k:k + cols]) + 6 for k in range(0, len(sheets), cols)]
    sheet = Image.new("RGB", (cols * w, sum(tall)), (60, 60, 60))
    for k, i in enumerate(sheets):
        sheet.paste(i, (k % cols * w, sum(tall[: k // cols])))
    sheet.save(args.out)
    print("Row lines are blue, the lid you read is green, red is the line that single glyphs of the chosen job can draw there; `iris floor` = where the lowest iris glyph would end, below (+) or above (-) yours, all in dots.\n"
          "There is no eye on the sheet on purpose: ready strings hide how far they are off. " + ("Look where the rows cut the two eyes: does each lie in one row, lid at its top and iris down to its foot? A source eye taller than a row only has to keep its floor and its middle, the glyph flattens it.\n"
          if all(t["rows"] == "1" for t in kinds) else "Look where the rows cut the two eyes: can lash, light and iris each get a row of their own, in both?\n")
          + ("(no red line) = the lid is the floor of the row above, `＿` or `__,,`, or the top stroke of the glyph itself.\n" if any(t["job"] == 4 for t in kinds) else "")
          + f"Saved {len(sheets)} places -> {args.out}, numbered in {path.name}. The numbers only sort: open the sheet.\n"
          + ("Next: frame --spot ... --take N --why '...', then eyeparts --file" if args.move else "Next: eyespot --move N moves that size up and down; try other sizes or turns when no place looks right"))


def spot_panel(font, im: Image.Image, fr: dict, put: list[dict], eyes: list[dict], name: str) -> Image.Image:
    """One place: the source with the rows, the points that were read off (green) and the line single glyphs can reach (red); beside it the source at real size."""
    pts = [p for e in put for p in e["lid"] + e["iris"]]
    x0, x1 = int(min(x for x, _ in pts)) - 24, int(max(x for x, _ in pts)) + 24
    r0, r1, k = max(0, min(q["row"] for q in eyes) - 1), max(q["row"] + q["rows"] for q in eyes) + 1, 4
    move = {**fr, "dx": fr["dx"] - x0, "dy": fr["dy"] - r0 * LINE_HEIGHT}
    area, plain = (apply_frame(im, im.size, move, x1 - x0, r1 - r0, z) for z in (k, 1))
    d = ImageDraw.Draw(area)
    for e, q in zip(put, eyes):
        for v in (e["lid"], iris_ring(e["iris"])):
            d.line([((x - x0) * k, (y - r0 * LINE_HEIGHT) * k) for x, y in v], fill=(0, 170, 60), width=2)
        for x, y in q["line"]:
            d.rectangle(((x - x0) * k, (y - r0 * LINE_HEIGHT) * k, (x - x0 + 1) * k - 1, (y - r0 * LINE_HEIGHT + 1) * k - 1), fill=(220, 0, 45))
    draw_ruler(area, (x0, x1, r0, r1 - 1), k, 11 - min(q["row"] for q in eyes))  # as `frame` puts it: the higher lash in R11
    out = Image.new("RGB", (area.width + plain.width + 12, area.height + 22), "white")
    out.paste(area, (0, 22))
    out.paste(plain, (area.width + 8, 22))
    ImageDraw.Draw(out).text((4, 2), name, fill=(180, 0, 0), font=font)
    return out


def draw_ruler(im: Image.Image, box: tuple[int, int, int, int], k: int, down: int = 0):
    """Row lines and numbers, and a tick every 10 dots, on a picture that shows `x0, x1, first row, last row` at `k` pixels a dot; `down` is added to the row numbers."""
    x0, x1, r0, r1 = box
    d = ImageDraw.Draw(im)
    for r in range(r0, r1 + 1):
        y = (r - r0) * LINE_HEIGHT * k
        d.line((0, y, im.width, y), fill=(150, 180, 255))
        d.text((2, y + 1), f"R{r + down:02d}", fill=(0, 0, 220))
    for x in range((x0 // 10 + 1) * 10, x1, 10):
        d.line(((x - x0) * k, 0, (x - x0) * k, im.height if x % 50 == 0 else 5 * k), fill=(255, 150, 150))
        if x % (20 if k > 2 else 50) == 0:
            d.text(((x - x0) * k + 2, 1), str(x), fill=(200, 0, 0))


def source_drawing(state: dict) -> Image.Image | None:
    """The line-art of the source without the jaw that shows, to stand in for the parts that are not drawn yet."""
    try:
        pic = canvas_picture(state, "lineart") if state.get("lineart") else None
    except (OSError, AttributeError, TypeError, ValueError):
        return None
    if pic and state.get("jaw_line"):
        z = pic.width / pic.info["dots"]
        for pts in state["jaw_line"].values():
            way = jaw_path(pts)
            for a, b in zip(way, way[1:]):
                if not a[2]:
                    ImageDraw.Draw(pic).line([(a[0] * z, a[1] * z), (b[0] * z, b[1] * z)], fill="white", width=round(6 * z))
    return pic


def region_panels(font, lines: list[str], picture: Image.Image, box: tuple[int, int, int, int], k: int, drawing: Image.Image | None = None) -> Image.Image:
    """Source under the AA, the AA alone, and the AA at its real size, side by side; below the last, the same with the lines of
    the source that nobody has drawn yet in grey, since a face without its hair cannot be judged. `picture` covers the whole canvas."""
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
    if drawing and k > 1:
        z = drawing.width / drawing.info["dots"]
        rest = drawing.crop((round(x0 * z), round(r0 * LINE_HEIGHT * z), round(x1 * z), round((r1 + 1) * LINE_HEIGHT * z))).resize((w, h), Image.LANCZOS)
        rest = Image.blend(rest, Image.new("RGB", rest.size, "white"), 0.45)
        rest.paste("white", mask=ink.filter(ImageFilter.MinFilter(9)).point(lambda v: 255 if v < 150 else 0))
        rest.paste("black", mask=ink.point(lambda v: 255 - v))
        out.paste(rest, (2 * w * k + 18, h + 12))
    return out


def change_sheet(font, state: dict, old: list[str], new: list[str], changed: list[int], path: Path) -> None:
    """Source, the place before and the place now, all at real size: numbers can improve while the picture gets worse."""
    r0, r1 = max(0, min(changed) - 4), min(len(new) - 1, max(changed) + 4)
    w, h = max(str_width(font, ln) for ln in old + new) + 12, (r1 - r0 + 1) * LINE_HEIGHT
    panels = []
    try:
        pic = canvas_picture(state, "color")
    except (OSError, AttributeError, TypeError, ValueError):  # no picture, or it was moved away
        pic = None
    if pic:
        z = pic.width / pic.info["dots"]
        panels.append(("source", pic.convert("RGB").crop((0, round(r0 * LINE_HEIGHT * z), round(w * z), round((r1 + 1) * LINE_HEIGHT * z))).resize((w, h), Image.LANCZOS)))
    for name, lines in (("before", old), ("now", new)):
        im = Image.new("RGB", (w, h), "white")
        for i, r in enumerate(range(r0, min(r1 + 1, len(lines)))):
            ImageDraw.Draw(im).text((4, i * LINE_HEIGHT + 1), lines[r], fill=0, font=font)
        panels.append((name, im))
    out = Image.new("RGB", (len(panels) * (w + 8), h + 20), (205, 205, 205))
    for i, (name, im) in enumerate(panels):
        ImageDraw.Draw(out).text((i * (w + 8) + 6, 2), f"{name}  R{r0:02d}-R{r1:02d}", fill=(200, 0, 0), font=font)
        out.paste(im, (i * (w + 8) + 4, 20))
    out.save(str(path))


CANVAS_DIR = Path()  # folder of the canvas in use, set in main()


def picture_path(ref: str) -> str:
    """A canvas may name its pictures relative to itself, or have moved together with them."""
    near = [Path(ref), CANVAS_DIR / ref, CANVAS_DIR / Path(ref).name] if ref else []
    return str(next((p for p in near if p.is_file()), ref or ""))


def canvas_picture(state: dict, base: str) -> Image.Image:
    """The picture that lies under the canvas, remembering how many dots wide it is."""
    ref = picture_path((state.get("image") if base == "color" else "") or state.get("lineart") or state.get("image"))
    if state.get("eye_box") or state.get("rotate") or state.get("dy"):
        im = prepare_reference_image(ref, rows=state["rows_count"], rotate=state.get("rotate", 0.0), eye_box=state.get("eye_box", ""),
                                     eye_lines=state.get("eye_lines", 2), target_eye_row=state.get("eye_row", -1), dy=state.get("dy", 0))[0].convert("RGB")
        im.info["dots"] = im.width
        return im
    im = Image.open(ref).convert("RGB")
    im.info["dots"] = im.width * state["rows_count"] * LINE_HEIGHT / im.height
    return im


def dotless_gaps(widest: int = 1200) -> tuple[set[int], set[int]]:
    """Gaps between two strokes, and gaps at the start of a row, that blanks alone can fill without a width dot."""
    inside, lead = {0}, {0}
    for wide in range(widest // 11 + 1):
        for narrow in range(wide + 2):  # never two halfwidth blanks side by side, and none at the start of a row
            inside.add(11 * wide + 5 * narrow)
            if narrow <= wide:
                lead.add(11 * wide + 5 * narrow)
    return inside, lead


FIT_TO_FACE = ("eyes", "jaw", "mouth")  # placed by eye, so `tidy` leaves them where they are
LEANING = ("‘i,", "‘,", "/", "／", "＼", "`､")


def speck_cost(tok: str) -> float:
    """What a width dot in front of this stroke costs: it hides before `/`, melts into an upright, and shows as a speck before anything else."""
    return .4 if tok[0] in "/／√" else .8 if tok[0] in "|l" else 2.5


def shown_specks(line: str) -> int:
    return len(re.findall(r"[.:](?=[^ 　.:/／√|l])", line))


def tidy_rows(font, state: dict, parts: set[str], still: set[int] = frozenset()) -> dict[int, list[tuple[int, int, str]]]:
    """
    New places `{row: [(old x, new x, token)]}` that need fewer width dots. Strokes of `parts` move by 1 dot, leaning ones by up
    to 2; everything else, locked ink and the rows in `still` stay. A stroke keeps its step from the same stroke one row above.
    Both limits count from the place it was drawn at (`drawn_at`), so running this again does not carry a line away,
    and from the place at which a finished part was answered for and reviewed, so that it stays finished.
    """
    inside, lead = dotless_gaps()
    looked = {}
    for p in parts:
        for rec in (state.get("done", {}).get(p, {}), last_review(state, p)):
            if "at" in rec and as_seen(state, p, rec):
                for r, now in part_tokens(state, p).items():
                    for (x, t), (x0, _) in zip(now, rec["at"][str(r)]):
                        looked.setdefault((r, x, t), []).append(x0)
    out, above = {}, []
    for r in range(int(state["rows_count"])):
        row = sorted((int(x), t) for x, t in state["row_items"].get(str(r), []))
        locks = state.get("locked_zones", {}).get(str(r), [])
        drawn = {(x, t): x0 for x, t, x0 in state.get("drawn_at", {}).get(str(r), [])}
        ways = {0: (0.0, 0, [])}  # shift of the last token -> (cost, where it ends, shifts so far)
        for i, (x, t) in enumerate(row):
            w = str_width(font, t)
            free = (owner_of(state, r, x, t).partition(":")[0] in parts and r not in still
                    and not any(x < b and x + w > a for a, b in locks))
            reach = 0 if not free else 2 if t in LEANING else 1
            near = [(new, old) for old, new, tok in above if tok == t and abs(old - x) <= 20] if free else []
            now = {}
            home, kept = drawn.get((x, t), x) - x, looked.get((r, x, t), [])
            for d in {0} | {home + k for k in range(-reach, reach + 1) if all(abs(x + home + k - x0) <= reach for x0 in kept)} if free else (0,):
                cost = 0.22 * abs(d) + (0.5 if abs(d) >= 2 else 0)
                for new, old in near:
                    off = abs((x + d - new) - (x - old))
                    cost += 0.35 * off + (4 if off > 1 else 0)
                for c, end, path in ways.values():
                    gap = x + d - end
                    if gap < 0:
                        c += 9 if gap < -1 else 2
                    elif gap not in (inside if i else lead):
                        c += speck_cost(t)
                    if d not in now or c + cost < now[d][0]:
                        now[d] = (c + cost, x + d + w, path + [d])
            ways = now
        best = min(ways.values(), key=lambda q: q[0])[2]
        above = [(x, x + d, t) for (x, t), d in zip(row, best)]
        if row:
            out[r] = above
    return out


def tidy_canvas(f_hk, f_msp, state: dict, parts: set[str]) -> tuple[dict, dict]:
    """The canvas with its strokes on places that need fewer width dots, and what changed. Rows where a line would get less even stay as they were."""
    def look(st):
        lines = assemble_canvas_rows(f_hk, f_msp, st)[0]
        steady = steady_report(f_hk, lines)
        dots = [len(re.findall("[.:]", ln)) - sum(len(re.findall("[.:]", t)) for _, t in st["row_items"].get(str(r), [])) for r, ln in enumerate(lines)]
        rough = {(k, w[0], w[1]) for k, found in (("jump", one_dot_report(f_hk, lines)["wobbles"]), ("slide", steady["slides"])) for w in found}
        shown = [shown_specks(ln) - sum(shown_specks(t) for _, t in st["row_items"].get(str(r), [])) for r, ln in enumerate(lines)]
        return lines, [(s, d) for s, d in zip(shown, dots)], rough

    lines, dots, rough = look(state)
    still, new = set(), state
    for _ in range(8):
        new = json.loads(json.dumps(state))
        moved = 0
        for r, items in tidy_rows(f_hk, state, parts, still).items():
            to = {(old, t): x for old, x, t in items}
            moved += sum(a != b for a, b, _ in items)
            new["row_items"][str(r)] = [[x, t] for _, x, t in items]
            drawn = {(x, t): x0 for x, t, x0 in state.get("drawn_at", {}).get(str(r), [])}
            new.setdefault("drawn_at", {})[str(r)] = [[x, t, drawn.get((old, t), old)] for old, x, t in items if drawn.get((old, t), old) != x]
            new.setdefault("owner", {})[str(r)] = [[to[x, t], t, p] for x, t, p in state.get("owner", {}).get(str(r), []) if (x, t) in to]
        lines2, dots2, rough2 = look(new)
        worse = {r for r in range(len(dots)) if dots2[r] > dots[r]}
        worse |= {r + i for k, r, x in rough2 if not any(k == a and r == b and abs(x - c) <= 3 for a, b, c in rough) for i in (-1, 0, 1)}
        if not worse - still:
            break
        still |= worse
    return new, {"before": lines, "after": lines2, "dots": tuple(sum(d for _, d in q) for q in (dots, dots2)), "shown": tuple(sum(s for s, _ in q) for q in (dots, dots2)), "rough": (len(rough), len(rough2)), "moved": moved, "still": sorted(still)}


def cmd_tidy(args):
    f_hk, f_msp = load_fonts()
    state = load_state(args.file)
    names = {p.partition(":")[0] for row in state.get("owner", {}).values() for _, _, p in row}
    if args.part:
        parts = {p.strip().partition(":")[0] for p in args.part.split(",")}
        if parts & {*FIT_TO_FACE, "tone"} or not parts <= set(PARTS):
            raise SystemExit(f"--part takes any of {', '.join(p for p in PARTS if p not in (*FIT_TO_FACE, 'tone'))}: eyes, jaw and mouth are placed by eye")
    else:  # what is still open; a part that was finished or reviewed is only touched when it is named
        parts = {p for p in names - {*FIT_TO_FACE, "tone"} if p not in state.get("done", {}) or part_open(state, p)}
    if not parts & names:
        raise SystemExit("Nothing to move: no open part on this canvas. Name the finished ones, all in one call: --part hair,body,ornament. Moves of 1-2 dots leave them finished")
    was = {p: {r["id"] for r, _ in part_faults(f_hk, state, p)} for p in parts & names if p in steps()["parts"]}
    new, rep = tidy_canvas(f_hk, f_msp, state, parts)
    print(f"{', '.join(sorted(parts & names))}: width dots that show as specks {rep['shown'][0]} -> {rep['shown'][1]}, all width dots {rep['dots'][0]} -> {rep['dots'][1]}, {rep['moved']} stroke(s) moved by 1-2 dots | "
          f"jumps and slides {rep['rough'][0]} -> {rep['rough'][1]}" + (f" | rows left alone: {', '.join(map(str, rep['still']))}" if rep["still"] else ""))
    if (rep["shown"][1], rep["dots"][1]) >= (rep["shown"][0], rep["dots"][0]):
        print("Nothing saved: no place needs fewer dots.")
        return
    for p, old in was.items():
        broke = {r["id"] for r, _ in part_faults(f_hk, new, p)} - old
        if broke:
            raise SystemExit(f"{REFUSED}`{p}` would break {', '.join(sorted(broke))}. Give the other parts with --part")
    if args.out:
        for name in ("before", "after"):
            sheet = Image.new("RGB", (max(str_width(f_hk, ln) for ln in rep["before"] + rep["after"]) + 20, len(rep[name]) * LINE_HEIGHT + 20), "white")
            for r, ln in enumerate(rep[name]):
                ImageDraw.Draw(sheet).text((10, 10 + r * LINE_HEIGHT + 1), ln, fill="black", font=f_hk)
            sheet.save(str(Path(args.out).with_suffix(f".{name}.png")))
            print(f"{name}: {Path(args.out).with_suffix(f'.{name}.png')}")
    if not args.save:
        print("Nothing saved. Open both pictures at real size; if the lines look no worse, run it again with --save.")
        return
    save_state(args.file, new)
    print(f"Saved {args.file}")
    for p in sorted(p for p in parts & names if state.get("done", {}).get(p) and not part_open(state, p) and part_open(new, p)):
        print(f"  `{p}` was finished and moved: run `done {p}` again, then the review")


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
            "soft_dots": True,
            "row_items": {},
            "clean_zones": {},
            "locked_zones": {},
        }
        cpath.parent.mkdir(parents=True, exist_ok=True)
        save_state(cpath, state)
        print(f"Initialized AA canvas ({args.rows} rows, dy={args.dy:+d}px, pure_stage={not args.shaded}) -> {cpath}")
        print("Eyes cannot be drawn on it (E1): for a picture with a face start with eyespot and `frame --spot ... --file` instead")
        return

    if not cpath.exists():
        raise FileNotFoundError(f"Canvas file not found: {cpath}")
    state = load_state(cpath)
    state.setdefault("locked_zones", {})
    state.setdefault("clean_zones", {})

    if args.sub == "show":
        r_lo, r_hi = 0, int(state["rows_count"]) - 1
        if args.rows:
            parts = [int(v.strip()) for v in re.split(r",|\.\.", args.rows)]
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
            state.pop("face_held", None)  # the next tone patch holds the face where it stands then
            save_state(cpath, state)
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
            for chunk in re.split("[,;]", args.zones):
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
        save_state(cpath, state)
        print(f"Applied {added} lock entry/entries on {cpath.name}: {state['locked_zones']}")
        return

    if args.sub == "audit":
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        ref_path = picture_path(state.get("lineart") or state.get("image"))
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
            why = rules_shut(state, p, args.file)
            if why:
                raise SystemExit(f"REFUSED, nothing saved: `{p}` cannot be drawn, {why}")
        if set(parts) & {"jaw", "mouth"} and not state.get("eyes") and not eyes_unmeasured(state):
            raise SystemExit("REFUSED, nothing saved: jaw and mouth are fitted to the eyes. Run: aa_tool.py face --file "
                             f"{args.file} --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row")
        patch = json.loads(Path(args.patch_json).read_text(encoding="utf-8"))
        patch = {"rows": patch} if is_rows(patch) and not args.take else patch
        if "rows" not in patch and "clean_zones" not in patch or args.take:  # the file with the variants that `zoom --try` drew
            names = ", ".join(k for k in patch if isinstance(patch[k], dict))
            if args.take not in patch or args.take == "rows":
                raise SystemExit(f"REFUSED, nothing saved: this file holds the variants {names}. Say which one you chose at 1x: --take NAME")
            patch = {"rows": patch_rows(patch[args.take])}
        if not (state.get("pure_lineart_stage", True) and "tone" in parts and not args.approved.strip()):  # without the approval nothing else matters
            step_gate(state, parts, args.early.strip(), args.file)
        if state.get("pure_lineart_stage", True):
            tone = [] if "eyes" in parts else [f"R{int(rk):02d} {tok}" for rk, items in patch.get("rows", {}).items() for _, tok in items
                                               if any(not ("hands" in parts and set(m.group()) <= set("ﾆニ")) for m in TONE_FILL.finditer(str(tok)))]  # `ニニ` in a hand: the two edges of a lying finger
            if args.approved.strip():
                state["approved"], state["pure_lineart_stage"] = args.approved.strip(), False
                state.setdefault("approved_ink", json.loads(json.dumps(state.get("owner", {}))))
            elif tone or "tone" in parts or patch.get("pure_lineart_stage") is False:
                raise SystemExit(f"{REFUSED}this canvas is still line-art, and tone waits until the user has approved it" + (f" ({', '.join(tone[:6])})" if tone else "")
                                 + ".\n  Show the user the line-art. After their yes: --part tone:<object> --approved 'what the user said' (shown in the check list)")
        broken = parse_reasons(args.breaks, "--break")
        reasons, given_now = state.setdefault("new_shapes", {}), set()
        for item in args.new:
            shape, _, why = item.partition("=>")
            if not shape or not why.strip():
                raise SystemExit("--new takes 'cluster=>reason'")
            reasons[shape] = why.strip()
            given_now.add(shape)
        before_lines, before_owner = assemble_canvas_rows(f_hk, f_msp, state)[0], json.loads(json.dumps(state.get("owner", {})))
        if args.approved.strip():
            state.setdefault("approved_lines", before_lines)
        updated_rows, replaced = [], []
        strange, none, seldom, stops = [], [], [], []  # everything that stops this save is said at once, not row by row
        if state["locked_zones"] and "locked_pins" not in state:
            record_lock_pins(f_hk, state, before_lines)  # canvases locked before pins existed
        if "tone" in parts and "face_held" not in state:
            loose = pin_face(f_hk, state, before_lines)
            replaced.append("Eyes, jaw and mouth are locked where the approved picture shows them" + (f"; not found in rows {loose}, watch them yourself" if loose else ""))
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
                    if hit and own[x, t] == owners[0].partition(":")[0]:  # a layer takes over strokes of the same part drawn without a layer
                        replaced.append(f"  R{r_int:02d}: {t!r} at x={x} of `{own[x, t]}` is replaced")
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
            beads = any(BEAD_LAYER.search(p) for p in owners)  # there the height decides which marks stand side by side, not the diary
            strange += [(r_int, t, p) for t in fresh if t not in excused and (p := [q for q in unknown_pairs(t) if not (beads and set(q) <= set(BEADS)) and not any(q in s and s in t for s in given_now)])]
            none += [(r_int, t, m.group()) for t in fresh if t not in excused and (m := NO_WORK.search(t)) and m.group() not in given_now]
            seldom += [(r_int, t, s) for t in fresh if t not in excused for s in seldom_in(t) if s not in excused and not (s == "-‐''" and "hands" in parts)]  # hands have their own rule, F1
            if not set(parts) & {"eyes", "jaw", "mouth", "hands", "tone"}:
                corner = [t for t in outer_angles(new_norm) if t in fresh and t not in excused]
                if corner:
                    stops.append(f"R{r_int:02d} {', '.join(map(repr, corner))} turns an outline with an angle mark. The artist hardly ever does: {NO_ANGLE}.\n"
                                     "  If it is really needed, pass --new 'cluster=>what you tried instead and why it failed'.")
            if "jaw" in parts:
                crumbs = [t for t in fresh if CHIN_CRUMBS.search(t) and t not in [o for _, o in old_norm]]
                if crumbs:
                    stops.append(f"R{r_int:02d} {crumbs}: dots and underscores under the chin make it lumpy")
            # Validate every token upfront!
            for x, tok in new_norm:
                if not is_cp932_and_crossfont_safe(f_hk, f_msp, tok):
                    raise ValueError(f"R{r_int:02d} token {tok!r} failed CP932 / cross-font width check!")
            state["row_items"][str(r_int)] = new_norm
            state.setdefault("owner", {})[str(r_int)] = [
                [x, t, p] for x, t in new_norm
                for p in [own.get((x, t), "") if [x, t] not in given else (args.whole_row and own.get((x, t))) or owners[0]] if p]
            updated_rows.append(r_int)
        if strange:
            stops.append(f"glyphs are joined that the artist never joined in {json.loads(PAIR_DATA.read_text(encoding='utf-8'))['works']} works:\n"
                         + "\n".join(f"  R{r:02d} {t!r}: {' '.join(p)}" for r, t, p in strange)
                         + ("\n  " + WAVE_WHEN if any(WAVE_JOINT.search(t) for _, t, _ in strange) else "")
                         + "\n  Use a form from `rules`, `parts` or `suggest`; if the shape is really needed, pass " + " ".join(f"--new '{q}=>reason'" for q in dict.fromkeys(q for _, _, p in strange for q in p)) + " (or with the whole cluster).")
        if none:
            stops.append("; ".join(f"R{r:02d} {t!r} holds {g!r}" for r, t, g in none) + ", which stands in none of 309 diary works and reads as a letter, a sign or dust. "
                         "Draw the corner with the glyphs of `rules`; if it is really needed, pass --new 'glyph=>reason'.")
        if seldom:
            stops.append("; ".join(f"R{r:02d} {t!r}: {s} is for places where nothing else fits, {SELDOM[s][1]}" for r, t, s in seldom)
                         + ".\n  If it is really needed, pass --new 'cluster=>what you tried instead and why it failed' (a UTF-8 @file for the quotes).")
        try:
            step_check(f_hk, state, parts, broken)
        except SystemExit as e:
            stops.append(str(e).removeprefix(REFUSED))
        if stops:
            raise SystemExit(REFUSED + "\n".join(stops))
        print("\n".join(replaced) + "\n" if replaced else "", end="")
        for rk, zones in patch.get("clean_zones", {}).items():
            state["clean_zones"][str(int(rk))] = [[int(a), int(b)] for a, b in zones]
        if "dy" in patch:
            state["dy"] = int(patch["dy"])
        if patch.get("pure_lineart_stage"):  # back to line-art; the way forward is --approved
            state["pure_lineart_stage"] = bool(patch["pure_lineart_stage"])

        cpath.with_suffix(".before.json").write_bytes(cpath.read_bytes())
        save_state(cpath, state)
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
        slid = strokes_slid(f_hk, before_owner, before_lines, state, lines)
        for note in filter(None, [slid_note(f_hk, [q for q in slid if any([x, t] in state["row_items"].get(str(q[0]), []) for x, t, _ in before_owner[str(q[0])] if t == q[1] and abs(x - q[2]) <= 2)], "before this save"),
                                  *(w for a, b, w in sunk_lines(f_hk, state) if any(a <= r <= b for r in changed))]):
            print("  " + note)
        known = state["new_shapes"]
        for r in changed:  # pieces saved one by one can meet in a join the artist never made
            for c in clusters_of(lines[r]):
                odd = [q for q in unknown_pairs(c) if not any(q in t for _, t in state["row_items"].get(str(r), []))]
                if odd and c not in clusters_of(before_lines[r]) and not any(k in c for k in known) and not TONE_FILL.search(lines[r]):
                    print(f"  [NEW] R{r:02d} {c!r}: {' '.join(odd)} meet there, a join the artist never made. Look at it at 1x: move one of them, take another glyph, or leave it and say so at hand-over")
        for hint in jaw_joins(f_hk, state)[0] if any(p.partition(":")[0] == "jaw" for p in parts) else []:
            print("  [JOIN] " + hint)
        for hint in strand_hints(f_hk, state, lines) + boxed_eyes(f_hk, state) if any(p.partition(":")[0] == "hair" for p in parts) else []:
            print("  " + hint)
        if {p.partition(":")[0] for p in parts} & {"body", "ornament", "ear", "hands"}:
            for hint in mark_hints(lines):
                print("  " + hint)
            for r, x, n in hard_turns(f_hk, lines) if {p.partition(":")[0] for p in parts} & {"body", "hands"} else []:
                if r in updated_rows:
                    print(f"  [TURN] R{r:02d} x={x}: '|' ({n} rows) breaks straight into '/'. On a soft curve (leg, arm, waist) put 八 in the last row of the upright, "
                          "about 3 dots left of it, and the next '/' 9 dots further left. A hard edge may stay")
        for p in sorted({p.partition(":")[0] for p in parts} & {"body", "ornament", "ear", "bust", "hands"}):
            for q in flat_curves(f_hk, state, p, set(updated_rows)):
                print(f"  [ARCH] R{q['row']:02d} x={q['x']} {q['text']!r} " + (f"stands {abs(q['low'])} dots too {'low' if q['low'] > 0 else 'high'}, the source line there goes over its top" if q["low"] else
                      f"is flat, the source line there {'hangs' if q['sag'] > 0 else 'rises'} by {abs(q['sag'])} dots in the middle") + f" (R{q['source_row']:02d}): "
                      + "  ".join(f"{t} {w}d" for t, w in q["pieces"]) + (". Take the one at that height, or say why not" if q["low"] else ". Leave it when the thing is really flat"))
            off = line_places(f_hk, state, p, set(updated_rows))
            for q in off[:LINE_PLACES]:
                print(f"  [SOURCE] R{q['row']:02d} {q['ch']!r} x={q['x']} " + (f"goes {q['drawn']:+d} dots a row, the source line there {q['goes']:+d}: {slope_words(q['goes'])}"
                                                                              if q["goes"] is not None else "curves where no line turns"))
            if len(off) > LINE_PLACES:
                print(f"  [SOURCE] ... and {len(off) - LINE_PLACES} more")
        for hint in (frill_hints(state) if any(FRILL_LAYER.search(p) for p in owners) else []) + (bead_hints(state) if any(BEAD_LAYER.search(p) for p in owners) else []):
            print("  " + hint)
        for note in lash_words(f_hk, state) + job_notes(f_hk, state) if "eyes" in parts else []:
            print("  " + note)
        if state.get("eyes") and set(parts) & {"eyes", "jaw", "mouth"}:
            print_face(f_hk, lines, parse_eyes(*state["eyes"]), state.get("face_shares"), state.get("face_kept"), state)
        if changed:
            sheet = cpath.with_suffix(".change.png")
            change_sheet(f_hk, state, before_lines, lines, changed, sheet)
            print(f"Open {sheet.name}: source, before, now. Look at the whole thing, not at the stroke: does it keep its width, its bend and its taper? "
                  f"Worse than before: copy {cpath.stem}.before.json back over {cpath.name} and redraw the whole line")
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
        save_state(cpath, state)
        print(f"Removed {len(gone)} token(s) from {cpath.name}: " + " ".join(t for _, t in gone)[:200])
        return

    if args.sub == "spots":
        row = state["row_items"].get(str(args.row), [])
        at = [i for i, (x, _) in enumerate(row) if x == args.x]
        if not at:
            raise SystemExit(f"R{args.row:02d} has nothing at x={args.x}; it holds " + ", ".join(f"{t}@{x}" for x, t in row))
        for d in sorted(range(-args.reach, args.reach + 1), key=abs):
            tried = json.loads(json.dumps(state))
            tried["row_items"][str(args.row)][at[0]][0] += d
            line = assemble_canvas_rows(f_hk, f_msp, tried)[0][args.row]
            print(f"  x={args.x + d:<4} ({d:+d}d) {len(re.findall('[.:]', line.lstrip('.')))} dot(s)  {line.strip(' 　')}")
        print("Nothing saved. Take the fewest dots within 1d on an upright, 2d on a diagonal, and put the new x into the patch.")
        return

    if args.sub == "zoom":
        lines, shifts = assemble_canvas_rows(f_hk, f_msp, state)
        r0, r1 = [int(v) for v in re.split(r",|\.\.", args.rows)]
        x0, x1 = [int(v) for v in re.split(r",|\.\.", args.x)]
        picture, scale, out_p = canvas_picture(state, args.base), args.scale, Path(args.out)
        cx0, cx1, box = x0, x1, (x0, x1, r0, r1)
        drawing = source_drawing(state)
        sheets = [("now", region_panels(f_hk, lines, picture, box, scale, drawing))]
        if args.try_json:  # variants of this region, or a whole patch, drawn without touching the canvas
            tries = json.loads(Path(args.try_json).read_text(encoding="utf-8"))
            whole = "rows" in tries or is_rows(tries)
            patch = whole or bool(args.part)  # drawn as `canvas set` would save it
            for name, rows in ({"patch": patch_rows(tries)} if whole else {k: patch_rows(v) for k, v in tries.items() if isinstance(v, dict)}).items():
                trial = json.loads(json.dumps(state))
                for r, items in rows.items():
                    if patch:  # as `canvas set` would do it: out with what this part had here, everything else stays
                        keep = [[x, t] for x, t in state["row_items"].get(r, []) if not args.part or owner_of(state, r, x, t) != args.part]
                        for x, t in items:
                            for a, u in keep:
                                if x < a + str_width(f_hk, u) - 1 and x + str_width(f_hk, t) - 1 > a:
                                    print(f"  [OVERLAP] R{int(r):02d} {t!r} at x={x} lies on {u!r} (x={a}) of `{owner_of(state, r, a, u) or 'no part'}`")
                    else:
                        keep = [[x, t] for x, t in state["row_items"].get(r, []) if x + str_width(f_hk, t) <= x0 or x >= x1]
                    trial["row_items"][r] = sorted(keep + [[int(x), t] for x, t in items], key=lambda p: p[0])
                    odd = [t for _, t in items if unknown_pairs(t)]
                    if odd:
                        print(f"  {name} R{int(r):02d}: {odd} hold joins the artist never made")
                    for shape in dict.fromkeys(s for _, t in items for s in seldom_in(t)):
                        print(f"  {name} R{int(r):02d}: {shape} only where nothing else fits; {SELDOM[shape][1]}")
                part = args.part.partition(":")[0]
                if patch and part in PARTS and (part in steps()["parts"] or line_rules(part)) and all(isinstance(r, str) for r in rows):
                    for r, items in rows.items():
                        put = [[int(x), t] for x, t in items]
                        trial.setdefault("owner", {})[r] = [o for o in state.get("owner", {}).get(r, []) if o[2] != args.part and o[:2] not in put] + [[x, t, args.part] for x, t in put]
                    if part not in steps()["parts"] or all(s in state.get("picks", {}).get(part, {}) for s in steps()["parts"][part]["slots"]):
                        for q, w in part_faults(f_hk, trial, part):
                            print(f"  {name}: `canvas set` would refuse it, {q['id']} {w}")
                sheets.append((name, region_panels(f_hk, assemble_canvas_rows(f_hk, f_msp, trial)[0], picture, box, scale, drawing)))
        out_p.parent.mkdir(parents=True, exist_ok=True)
        fit = max(1, 2400 // (sheets[0][1].height + 20) - 1)  # variants that stand below "now" before the sheet gets shrunk on screen
        pages = [sheets[:1] + sheets[k:k + fit] for k in range(1, len(sheets), fit)] or [sheets]
        for n, page in enumerate(pages, 1):
            out_im = Image.new("RGB", (page[0][1].width, sum(i.height + 20 for _, i in page)), "white")
            y = 0
            for name, i in page:
                ImageDraw.Draw(out_im).text((8, y + 2), name, fill=(200, 0, 0), font=f_hk)
                out_im.paste(i, (0, y + 20))
                y += i.height + 20
            out_im.save(str(out_p if n == 1 else out_p.with_name(f"{out_p.stem}_{n}{out_p.suffix}")))

        reg_shifts = [s for s in shifts if any(s.startswith(f"R{r:02d}") for r in range(r0, r1 + 1))]
        print(f"Saved {scale}x region zoom R{r0:02d}..R{r1:02d} x=[{cx0}..{cx1}] -> {out_p} | Region shifts: {len(reg_shifts)}")
        if len(pages) > 1:
            print(f"  {len(sheets) - 1} variants do not fit one sheet at real size, so they stand on {len(pages)}, `now` on each: " + ", ".join([out_p.name] + [f"{out_p.stem}_{n}{out_p.suffix}" for n in range(2, len(pages) + 1)]))
        if out_im.height > 2400:
            print("  This sheet is so tall that it is shrunk on screen, and then the real-size panels cannot be judged: fewer rows, fewer variants or --scale 2")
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
            print_face(f_hk, lines, parse_eyes(*state["eyes"]), state.get("face_shares"), state.get("face_kept"), state)
        report, open_ = check_report(f_hk, state)
        rep_path = out_aa.with_suffix(".check.md")
        rep_path.write_text(report, encoding="utf-8")
        print(f"Check list -> {rep_path}: " + ("complete for " + ", ".join(p for p in steps()["parts"] if p not in state.get("skipped", {}) and (p != "tone" or tone_begun(state))) + " only; look at the rest at 1x yourself" if not open_ else "NOT FINISHED, say so to the user\n  " + "\n  ".join(open_)))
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
                image=picture_path(state.get("image") or state.get("lineart")),
                lineart=picture_path(state.get("lineart")),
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
                total_rows=state["rows_count"],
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


def patch_rows(data: dict) -> dict:
    """The rows of a patch, given as {"rows": {...}} or as the rows themselves."""
    return data["rows"] if isinstance(data.get("rows"), dict) else data


def is_rows(data: dict) -> bool:
    """{"15": [[x, "tok"], ...]}: rows without a wrapper, no names of variants."""
    return bool(data) and all(k.isdigit() and isinstance(v, list) for k, v in data.items())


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
        if all("ヽ" in ln.replace("vヽ`", "") for ln in lines[idx:idx + 2]):  # `__,,.､vヽ`` is a piece of its own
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


def use_framed_rows(args):
    """Pictures written by `frame` know how many rows they stand for; take that instead of the usual 35 (or the length of the AA)."""
    pic, name = getattr(args, "lineart", "") or getattr(args, "image", ""), "total_rows" if args.cmd == "check" else "rows"
    if args.cmd not in ("check", "region", "suggest", "grid", "trace", "phase") or not pic or not Path(pic).is_file() or getattr(args, "eye_box", ""):
        return
    rows = Image.open(pic).info.get("aa_rows")
    if rows and getattr(args, name) in (0, 35):
        setattr(args, name, int(rows))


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

    p_typ = sub.add_parser("eyetype", help="What kind of eyes are these? Shows them large and plain, asks, and keeps the answers for eyespot, rules, done and the check list")
    p_typ.add_argument("--image", default="", help="The picture (with --save)")
    p_typ.add_argument("--save", default="", help="spots.json, the file `eyespot` goes on with")
    p_typ.add_argument("--file", default="", help="Instead of --save: a canvas that is framed already (one visible eye, closed eyes, or another answer). Boxes are in dots then")
    p_typ.add_argument("--box-l", default="", help="Around the screen-left eye, lash and corner included: x0,y0,x1,y1 in picture pixels")
    p_typ.add_argument("--box-r", default="", help="Around the screen-right eye")
    p_typ.add_argument("--is-l", default="", help="Second call, the answers for the screen-left eye: 'open=.. lash=.. under=.. iris=.. shine=.. corner=.. rows=.. job=.. => what it says and why this job'")
    p_typ.add_argument("--is-r", default="")
    p_typ.add_argument("--mood", default="", help="Second call: who this is and what the eyes show of the character, one line for both eyes")
    p_typ.add_argument("--seen", default="", help="The word under each picture this step made you open, several with blanks between")
    p_typ.set_defaults(func=cmd_eyetype)

    p_epl = sub.add_parser("eyeparts", help="Every place of both eyes one by one: what the source line does there and which single glyphs do the same")
    p_epl.add_argument("--file", required=True, help="Canvas framed with frame --spot")
    p_epl.add_argument("--out", default="", help="Sheet (default: <file>.eyeparts.png)")
    p_epl.add_argument("--all", action="store_true", help="Every glyph that reaches each place of the lid, not only the few worth trying first")
    p_epl.set_defaults(func=cmd_eyeparts)

    p_spt = sub.add_parser("eyespot", help="Size, height and turn at which both whole eyes can be drawn well")
    p_spt.add_argument("--image", default="", help="The picture (or its line-art)")
    p_spt.add_argument("--lid-l", default="", help="Upper lid of the screen-left eye along the MIDDLE of the dark lash band, left to right, in picture pixels: 'x:y,x:y,...' (6-10 points)")
    p_spt.add_argument("--iris-l", default="", help="Its iris from the upper left round the floor to the upper right, 6-8 points on its edge (three do for a plain oval: left edge, lowest point, right edge): 'x:y,x:y,...'")
    p_spt.add_argument("--lid-r", default="")
    p_spt.add_argument("--iris-r", default="")
    p_spt.add_argument("--turns", default="0", help="Degrees, + clockwise. Start with 0; use --turns=-6,-3 when the first value is negative")
    p_spt.add_argument("--scales", default="", help="'low,high,step' in dots per picture pixel (default: the wider lid from 38 to 76 dots, 30 to 62 for one row, 62 to 102 for three rows, 88 to 130 for four)")
    p_spt.add_argument("--move", type=int, default=0, metavar="N", help="Take the size and turn of place N and show it moved up and down in steps of 2 dots")
    p_spt.add_argument("--save", required=True, help="spots.json: every place looked at, numbered; `frame --spot` reads it")
    p_spt.add_argument("--top", type=int, default=6)
    p_spt.add_argument("--out", required=True, help="PNG of the places, whole eyes over the picture and at real size")
    p_spt.set_defaults(func=cmd_eyespot)

    p_frm = sub.add_parser("frame", help="Put the picture on the canvas: colour, line-art and grid at the chosen turn, size and place")
    p_frm.add_argument("--spot", default="", help="spots.json of `eyespot`: size, turn and height come from the place that is taken")
    p_frm.add_argument("--take", type=int, default=0, metavar="N", help="Number of that place")
    p_frm.add_argument("--why", default="", help="What was seen on the sheets: why this size and height and no other")
    p_frm.add_argument("--eye-row", type=int, default=-1, help="With --spot: row of the higher lash (whole rows only, default 11)")
    p_frm.add_argument("--image", default="", help="Without --spot: a canvas framed this way refuses eyes")
    p_frm.add_argument("--lineart", default="", help="Line-art of the same picture; drawn out of the colours when missing")
    p_frm.add_argument("--turn", type=float, default=0.0, help="Degrees, + clockwise")
    p_frm.add_argument("--scale", type=float, default=0.0, help="Dots per picture pixel")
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

    p_str = sub.add_parser("strand", help="Start of every long line, hair, limb or cloth: how many dots it crosses in a row, which groups have that step, and a plan through its bend points")
    p_str.add_argument("points", nargs="+", help="One strand each: 'x,row x,row ...' (x in dots, row may be fractional), top to bottom")
    p_str.add_argument("--part", default="hair", help="Part the line belongs to; outside the hair the tapering bands `_ -=ﾆ￣` `￣ﾆ=- _` are as good as any other group")
    p_str.add_argument("--dark", action="store_true", help="A dark edge falling right: `V/` instead of the faint `‘,`")
    p_str.add_argument("--solid", action="store_true", help="No dotted marks: a lean to the right goes in blocks of | and ＼ (short lines; on a long one the blocks come back and make stairs, take --dark)")
    p_str.add_argument("--curve", action="store_true", help="Join the bend points with one soft curve instead of straight pieces")
    p_str.add_argument("--file", default="", help="Canvas to compare with: strokes that would touch other ink are listed")
    p_str.add_argument("--out-patch", default="", help="Write a patch for `canvas set --patch-json`")
    p_str.set_defaults(func=cmd_strand)

    p_lin = sub.add_parser("line", help="Draw long source lines with the diary's own pieces: up to three ways each (A keeps one glyph for several rows where the line is steep, B and C follow it more closely)")
    p_lin.add_argument("points", nargs="+", help="One line each: 'x,row x,row ...' (x in dots, row may be fractional) in the order the pen runs; it is pulled onto the line-art")
    p_lin.add_argument("--file", required=True, help="Canvas .json (its line-art is followed)")
    p_lin.add_argument("--part", default="", help="Part these lines belong to: its old strokes on the same path are taken out and the rest of its rows is kept in the patch")
    p_lin.add_argument("--use", default="", help="One letter per line, for example A,C,B (default: A for all)")
    p_lin.add_argument("--out", default="", help="Picture with the source line and every way to draw it")
    p_lin.add_argument("--out-patch", default="", help="Write the chosen ways as a patch for `canvas set --patch-json`")
    p_lin.set_defaults(func=cmd_line)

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
    c_set.add_argument("--take", default="", metavar="NAME", help="--patch-json is the file with variants that `canvas zoom --try` drew: save the one of this name, exactly as you saw it")
    c_set.add_argument("--part", required=True, help=f"What this patch draws ({', '.join(PARTS)}), with a layer if you like: hair:bangs. In the rows it names, "
                                                     "the patch replaces what this part or layer had and nothing else. Its rules must have been read with `rules`")
    c_set.add_argument("--whole-row", action="store_true", help="Replace the whole rows, whatever part they belong to (--part may then list several)")
    c_set.add_argument("--new", action="append", default=[], help="'cluster=>reason' for a shape the artist never made; kept in the canvas")
    c_set.add_argument("--break", dest="breaks", action="append", default=[], help="'J3=>reason': break a numbered rule on purpose; the user sees it in the check list")
    c_set.add_argument("--approved", default="", help="Opens the tone stage: what the user said when they approved the line-art. Kept in the canvas and shown in the check list")
    c_set.add_argument("--early", default="", help="Reason for drawing this part before the ones it depends on; the user sees it in the check list")
    c_set.add_argument("--force-unlock", action="store_true", help="Explicitly allow modifying locked_zones")
    c_set.set_defaults(func=cmd_canvas)

    c_spt = cnv_sub.add_parser("spots", help="Try one glyph a few dots to each side and count the width dots each place needs (saves nothing)")
    c_spt.add_argument("--file", required=True)
    c_spt.add_argument("--row", type=int, required=True)
    c_spt.add_argument("--x", type=int, required=True, help="Where the glyph stands now")
    c_spt.add_argument("--reach", type=int, default=2)
    c_spt.set_defaults(func=cmd_canvas)

    c_adp = cnv_sub.add_parser("adopt", help="Take a canvas into use again that was changed outside this tool; clears its answers and reviews")
    c_adp.add_argument("--file", required=True)
    c_adp.add_argument("--why", required=True, help="What was changed and why; the user sees it in the check list")
    c_adp.set_defaults(func=cmd_adopt)

    c_tdy = cnv_sub.add_parser("tidy", help="Move finished strokes by 1-2 dots to places that need no width dot; eyes, jaw and mouth stay")
    c_tdy.add_argument("--file", required=True)
    c_tdy.add_argument("--part", default="", help="Parts to move, 'hair,body'; default: every part that is not finished yet")
    c_tdy.add_argument("--out", default="", help="Write <name>.before.png and <name>.after.png at real size")
    c_tdy.add_argument("--save", action="store_true", help="Keep the new places; without it nothing is saved")
    c_tdy.set_defaults(func=cmd_tidy)

    c_zm = cnv_sub.add_parser("zoom")
    c_zm.add_argument("--file", required=True)
    c_zm.add_argument("--rows", required=True, help="'r0,r1' 0-based inclusive row range to zoom")
    c_zm.add_argument("--x", required=True, help="'x0,x1' dot range to zoom")
    c_zm.add_argument("--scale", type=int, default=3)
    c_zm.add_argument("--base", choices=["lineart", "color"], default="lineart", help="Picture under the AA")
    c_zm.add_argument("--try", dest="try_json", default="", help="JSON {'name': {'15': [[x, tok], ...]}}: draw variants of this region below the current one, without saving. A patch file for `canvas set` works too")
    c_zm.add_argument("--part", default="", help="With a patch file in --try: the part or layer it would replace")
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

    p_rul = sub.add_parser("rules", help="Print what the skill says about one part; with --file and then --marks, allow `canvas set` to draw it")
    p_rul.add_argument("part", choices=(*PARTS, "line", "things"), help="`line`: what all lines share, read once before the first of " + ", ".join(LINE_PARTS))
    p_rul.add_argument("--file", default="", help="Canvas the part will be drawn on")
    p_rul.add_argument("--marks", default="", help="Second call: the read marks that stood inside the printed text, 'tulan bemor ...'; opens the part")
    p_rul.add_argument("--full", action="store_true", help="Print everything, also what was read with another part of this canvas (after a summary)")
    p_rul.add_argument("--sheet", default="", help="Where to write the picture of the diary pieces to choose from; with --file it comes by itself, beside the canvas")
    p_rul.set_defaults(func=cmd_rules)

    stepped = list(steps()["parts"])
    for name, func, text in (("steps", cmd_steps, "Which part comes next and what is still open"), ("report", cmd_report, "The check list that goes with the finished AA"),
                             ("pick", cmd_pick, "Choose the forms of a part before drawing it, each with what the source line does there: 'chin=4=>...'"),
                             ("skip", cmd_skip, "The picture has no such part (cropped, covered); needs a reason"),
                             ("done", cmd_done, "Close a part: first call draws a sheet and asks, second call takes the answers"),
                             ("review", cmd_review, "Verdict of someone who did not draw the part")):
        p_stp = sub.add_parser(name, help=text)
        if name not in ("steps", "report"):
            p_stp.add_argument("part", choices=[p for p in stepped if name != "pick" or p == "tone" or steps()["parts"][p]["slots"]])
        if name == "pick":
            p_stp.add_argument("choice", nargs="+", help="'slot=number=>what the source line does there', 'slot=none=>reason' or 'slot=shape=>reason'")
        p_stp.add_argument("--file", required=True, help="Canvas .json")
        if name == "skip":
            p_stp.add_argument("--why", required=True)
            p_stp.add_argument("--at", default="", help="Bust, hands, hair: where it would be, 'r0..r1:x0..x1'; the first call shows the source lines there")
        if name == "done":
            p_stp.add_argument("--answer", action="append", default=[], help="'J9=R17 ＞　 __ 　＜ => what you see'")
            p_stp.add_argument("--same", action="store_true", help="After a repair: keep the answers of last time whose shapes still stand in their rows; --answer replaces single ones")
            p_stp.add_argument("--line", action="append", default=[], help="Hair, for each numbered place: '2=<which source line, and where it goes> => <why the stroke stays>'")
            p_stp.add_argument("--from", dest="from_file", help="The same, one per line in a UTF-8 text file: use it when a shape holds a quote or a backtick")
        if name == "review":
            p_stp.add_argument("--by", required=True, help="Who looked: 'aa-reviewer', 'another chat', a person")
            p_stp.add_argument("--verdict", action="append", default=[], help="'J9=ok R17 <shape> => what you see' or 'J9=fix R17 <shape> => what to change'; without it, draws the picture and asks")
            p_stp.add_argument("--from", dest="from_file", help="The same, one per line in a UTF-8 text file: use it when a shape holds a quote or a backtick")
            p_stp.add_argument("--again", default="", help="One more look at a part that had its look, only when the user asks for it: what they asked")
        if name == "report":
            p_stp.add_argument("--out", default="")
        elif name != "steps":
            p_stp.add_argument("--seen", default="", help="The word under each picture this step made you open, several with blanks between")
        p_stp.set_defaults(func=func)

    p_lft = sub.add_parser("left", help="Long lines of the source that no stroke follows: draw them, or say why they are left out")
    p_lft.add_argument("--file", required=True, help="Canvas .json")
    p_lft.add_argument("--part", default="", help="Only those nearest to this part, for example hair")
    p_lft.add_argument("--leave", action="append", default=[], help="'3=>why' for a number of the last list, or '0..20:500..620=>background, not drawn' for a whole place")
    p_lft.add_argument("--seen", default="", help="The word under each picture this step made you open, several with blanks between")
    p_lft.set_defaults(func=cmd_left)

    p_thg = sub.add_parser("things", help="The three to six things the lines have to tell apart: asks, then stores the sheet")
    p_thg.add_argument("--file", required=True, help="Canvas .json")
    p_thg.add_argument("--set", default="", help="JSON file with the filled sheet")
    p_thg.set_defaults(func=cmd_things)

    p_gap = sub.add_parser("gaps", help="List every space between the lines with its width and the colour of the source there: the points for `fill --at`")
    p_gap.add_argument("--file", required=True, help="Canvas .json")
    p_gap.add_argument("--rows", default="", help="'5..20'; default: all")
    p_gap.add_argument("--least", type=int, default=6, help="Leave out narrower gaps")
    p_gap.add_argument("--tol", type=int, default=70, help="How far colours may differ and still share a letter (sum over R, G, B)")
    p_gap.set_defaults(func=cmd_gaps)

    p_fil = sub.add_parser("fill", help="Cut the tone of one object to the exact width of the gaps between the lines; writes a patch")
    p_fil.add_argument("--file", required=True, help="Canvas .json")
    p_fil.add_argument("--object", required=True, help="The name it has in `pick tone`")
    p_fil.add_argument("--fine", action="store_true", help="Write `::::` as `.:.:`, the same width with a finer look")
    p_fil.add_argument("--at", required=True, help="Points inside the gaps, 'rows:x,x;rows:x': '5..9:330,400;10:350'")
    p_fil.add_argument("--out", required=True, help="Patch JSON for `canvas set`")
    p_fil.set_defaults(func=cmd_fill)

    p_fac = sub.add_parser("face", help="Where the nose and mouth belong for these eyes and chin, and what is off")
    p_fac.add_argument("--file", required=True, help="Canvas .json (remembers the eyes) or an AA .txt")
    p_fac.add_argument("--eye-l", default="", help="Screen-left eye: 'x0,x1,lower_row'")
    p_fac.add_argument("--eye-r", default="", help="Screen-right eye: 'x0,x1,lower_row'")
    p_fac.add_argument("--jaw", default="", help="Before drawing the jaw: its line in the source, 'x,row x,row ... | x,row ...', both sides from beside the eye to the chin tip, h after a point that hair hides. Drawn over the picture")
    p_fac.add_argument("--src", default="", help="Heights in the source picture, any scale: 'bottom of the iris (on a tilted head that of the lower eye),nose tip,middle of the mouth,chin tip'. Kept in the canvas")
    p_fac.add_argument("--nose", default="", help="With --jaw: 'x,row' of the nose in the source, off grid.png (its drawn line, not the shade)")
    p_fac.add_argument("--mouth", default="", help="With --jaw: 'x,row' of the middle of the mouth in the source, off grid.png")
    p_fac.add_argument("--again", action="store_true", help="Register finished eyes at another place: eyes, jaw and mouth open again")
    p_fac.add_argument("--keep", default="", help="Why the nose and mouth stay as they are although [FACE] objects, for example the user chose this mouth. Shown in the check list; holds until one of them moves")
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

    p_align = sub.add_parser("align", help="Slide the glyph runs of a finished AA onto even lines, without changing one glyph")
    p_align.add_argument("--aa", required=True)
    p_align.add_argument("--out", required=True)
    p_align.add_argument("--lineart", default="", help="Source lines framed to the same box as the picture (W x rows*18, any zoom)")
    p_align.add_argument("--width", type=int, default=0, help="Dots across the line art (default: the widest row)")
    p_align.add_argument("--keep", default="", help="Runs that must not move, 'r0..r1:x0..x1;...' (eyes, mouth, small ornaments)")
    p_align.add_argument("--clean", default="", help="Skin where no width dot may stand, 'r0..r1:x0..x1;...'")
    p_align.add_argument("--reach", type=int, default=3, help="How far a run may slide")
    p_align.add_argument("--moves", action="store_true", help="List every move")
    p_align.set_defaults(func=cmd_align)

    for s in (sys.stdout, sys.stderr):  # a Korean or Japanese Windows would stop at the first kana otherwise
        if hasattr(s, "reconfigure") and (s.encoding or "").lower().replace("-", "") != "utf8":
            s.reconfigure(encoding="utf-8")
    argv = []
    for a in sys.argv[1:]:  # '@file': one argument per line, for shapes with quotes and backticks that a shell would eat
        argv += [re.sub(r"^-(?![-a-z])", "\ue000-", ln) for ln in Path(a[1:]).read_text(encoding="utf-8-sig").splitlines() if ln.strip()] if a.startswith("@") and Path(a[1:]).is_file() else [a]
    args = ap.parse_args(argv)
    for k, v in list(vars(args).items()):  # a shape such as `-‐━‐-` is no option: the mark kept it from being read as one
        if isinstance(v, (str, list)):
            setattr(args, k, v.replace("\ue000", "") if isinstance(v, str) else [s.replace("\ue000", "") if isinstance(s, str) else s for s in v])
    use_framed_rows(args)
    if getattr(args, "file", None):
        global CANVAS_DIR
        CANVAS_DIR = Path(args.file).resolve().parent
    if getattr(args, "from_file", None):  # shapes hold quotes and backticks that a shell would eat
        given = [ln.strip() for ln in Path(args.from_file).read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
        if hasattr(args, "line"):  # a line that starts with a number answers a numbered place
            args.line = (args.line or []) + [ln for ln in given if re.match(r"\d+\s*=", ln)]
            given = [ln for ln in given if not re.match(r"\d+\s*=", ln)]
        setattr(args, "answer" if hasattr(args, "answer") else "verdict", given)
    canvas = getattr(args, "file", None)
    if canvas and Path(canvas).is_file() and getattr(args, "sub", "") not in ("zoom", "show", "spots", "audit"):  # those only look
        with canvas_turn(canvas):
            args.func(args)
    else:
        args.func(args)


if __name__ == "__main__":
    main()
