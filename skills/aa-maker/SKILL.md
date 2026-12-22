---
name: aa-maker
description: >-
  Creates, edits, lints, and visually verifies East Asian line-art ASCII Art
  (2ch / Yaruo / TunaGround Shift-JIS AA) drawn and measured in the HeadKasen font
  (16px/18px variable-width dots). Use whenever the user asks to make,
  fix, critique, or convert an image or character into 어장/2ch-style AA
  (not Western density/halftone ASCII art).
---

# AA Maker (HeadKasen Bitmap-Driven Line-Art AA)

East Asian AA (2ch / Yaruo / 어장식 아스키 아트) is **variable-width vector-like line art** rendered at `16px` (`12pt`) font size and `18px` line height in **`HeadKasen`**. The font comes with this skill (`resources/HeadKasen-Web.ttf`) and everything here is drawn and measured with it; people who read the AA get it from [github.com/Da1eth/HeadKasen](https://github.com/Da1eth/HeadKasen). Tell the user to view the AA in HeadKasen `16px` / `18px`. No other font is needed. Never produce Western density-shaded ASCII (`@#%*+-:.`) or monospace-aligned blocks.

Before drafting or editing any AA, read [references/vocabulary-and-parts.md](references/vocabulary-and-parts.md) for verified glyph combinations and exact dot-adjustment math, and [references/aesthetics-and-examples.md](references/aesthetics-and-examples.md) for master-level composition benchmarks.

---

## 1. Non-Negotiable Technical Constraints & Stroke-Tucked `U`-Off Dot Adjustment

1. **Zero Backslash (`\`)**: In Japanese AA fonts, `U+005C` renders as the Yen sign (`¥`). Never output `\`. Use `＼` (16d), `‘,` (11d), `/,` (11d), `‘i,` (14d), `/∧` (24d), `V/` (18d, bordering dark tones), `八` (16d), `)` (5d), or `}` (4d).
2. **Glyphs Of One Width Only (`HeadKasen` == `MS PGothic`)**:
   - Some readers still see the AA in `MS PGothic` (old boards, Orinrin Editor), so use only glyphs as wide there as in `HeadKasen`. The tool knows the list; `MS PGothic` need not be installed.
   - **Excluded mismatched glyphs**: halfwidth `T` (`10 vs 9`), `Y` (`10 vs 9` — replace with fullwidth `Ｙ` `10/10` or Greek `Υ` `16/16`!), `y` (`7 vs 8`), `ｷ` (`11 vs 10`), `ｼ` (`10 vs 9`), `ﾜ` (`10 vs 9`), circled letters `ⓐ`–`ⓩ`, and `∥` (glyph shape breaks on web boards).
   - **Trim Trailing Right Whitespace**: Strip meaningless spaces at the right end of every row before finishing so multi-character board composites/overlays never break.
3. **Exact `U`-Off Dot Adjustment (`　` `11d` + Single ` ` `5d` + `.` `3d`) & Measured Row Steps**:
   - Never use Unicode thin/hair spaces (`U+2000`–`U+200A`, `U+00A0`), **never place two halfwidth spaces (`  `) side by side**, and **never start column 0 with a bare halfwidth space `' '`** (start indented lines with `'　'` or `'.'`, e.g. `'. 　'`).
   - **`.` (`3d`) IS Standard & Required for Exact Dot Adjustment**:
     1. Pure `{11d '　', 5d ' '}` cannot form `3, 4, 7..9, 12..14, 18, 19, 24, 25, 29, 30...` dots; banning interior `.` forces `±2–4d` coordinate warping that breaks vertical `|` columns and diagonal chains!
     2. Allow at most **one `.` (`3d`) tucked directly adjacent to a stroke**, or at column 0 (`". 　"`). A `.` sits on the baseline, so it only disappears against strokes that touch the baseline on that side (`.|`, `./`, `.／`, `＼.`). Before `＼`, `‘i,`, `‘,`, `￣` it is legal but reads as a speck: accept a `±1d` offset instead (the solver does this by default). Keep `clean_zones` strictly on open facial skin (around nose/mouth ticks so no mole appears on the face) and on the inside of small closed windows. Never float `.` isolated between spaces (`[ 　]\.[ 　]`) or put two periods (`..` / `.　.`) inside an interior gap.
     3. **Step Repeated Strokes by the Measured Masterwork Step, Not by Glyph Ink Width**: per row, `|`/`l` `0d`; `√` `-4d`; `‘,` `+6d`; `/` `-8d`; `‘i,` `+8d`; `` `､ `` `+11d`; `＼` `+17d`; `／` `-18d` (`±1d`; see [aesthetics-and-examples.md §2.1](references/aesthetics-and-examples.md)). A glyph's own ink is narrower than that (`＼` ink spans only `~12px`) because ink stops short of the row edge; the pen still has to cross that blank strip, so stepping by ink width saw-teeth the line and drifts it off the line-art. `aa_tool.py canvas audit` / `check` judge joints against the extrapolated stroke path. Corners and curve turns legitimately show up there: fix only links that should be straight.
4. **One-Dot Line (`1도트 라인`)**: a stroke that continues from row to row steps **evenly, within `1d`**; `2d` is the limit, `3d` is a mistake.
   - What counts is the even step, not a zero step: a line may lean or keep bending, but no single row may jump out and come back. In the artist's works `87%` of neighbouring steps differ by `0–1d` (verticals `96%`).
   - `canvas set`, `canvas export` and `check` print **`[1DOT]`** with the X that repairs the row. **Do not leave a gate while one is open**; if you keep one, say why.
   - Repair in this order: move the token; swap `|`↔`l` or `i`↔`ｉ`, one dot each; move its left neighbour; only then use a `.`. **When to spend a dot (`점을 쓰는 기준`)**: on a vertical, already at `1d` off; on a diagonal accept `1d` and spend it at `2d`. Aim every row at the ideal straight line, not at the row above, so small misses do not add up. Leave `1d` alone when the repair would put a visible dot on skin or white hair. `/∧` next to a tone may be off by `1–2d`.
   - `[1DOT]` reads repeated `|` `/` `／` `＼` `√` only. `[JOIN]` is a softer hint for places where one stroke hands over to another (§2.4). Curves and eyes still need `canvas zoom` and your eyes.
5. **Start From the Eye's Dot Size**: one two-line eye is about `43d` wide (`32–67d`) and `36d` tall; that sets the picture (`~540d` wide, `~32` rows in the diary). Blanks at the start of a row cannot be every width below `54d` (`1 2 4 5 6 7 9 10 12 13 15 17 18 …`), so when the left outline starts in that zone, shift the whole picture right by `33d` (three `　`) before placing the first glyph.

---

5. **Read before you draw, and stay in the artist's vocabulary (`그리기 전에 규칙부터`)**: a rule that is written down but not looked at gives a different picture every time.
   - Before each part run **`aa_tool.py rules <part> --file stage1.json`** (`eyes`, `jaw`, `mouth`, `hair`, `ear`, `hands`, `body`, `ornament`) and read all of it. `canvas set --part <part>` refuses the patch when that was not done, when the rules changed since, or after two hours.
   - `canvas set` also refuses a new cluster that joins two glyphs the artist never put side by side (`resources/diary_pairs.json`, `268` works), such as `｀丶､` or `,.ｨ'´`. Those are generic 2ch habits. Look for the form in `rules`, `parts` or `suggest` first. The artist invents too (`7%` of clusters in any one work are new), so a shape that is really needed passes with `--new 'cluster=>reason'`; tell the user about each one.
   - Never write the canvas JSON by hand or from a helper script, never filter this tool's output, and never stamp a part without reading it. If the tool is in the way, say so instead of going around it.
   - **After the conversation was summarized, do not trust the copy of this file you still see**: it can be an older version, and details of parts you have not drawn yet are gone. Run `rules <part>` again; it always reads the current file. Keep nothing only in the conversation: framing, eyes, parts and reasons live in the canvas file.

## 2. Core Principles: Eye Phase, Authentic Jawlines, Parabolic Bustlines & Omission

### 2.1 Eye-Anchored Framing & Vertical Phase (`--eye-box` + `phase --dys`)
<!-- part: eyes -->
- **Find the eye spot before anything else (`눈 자리 먼저`)**: scale, move and slightly rotate the picture until both eyes fall where they can be built well; never reuse the framing of an earlier attempt. `aa_tool.py eyespot` sweeps turn, size and row position with the artist's lash strings and lays the best ones over the picture; look at that sheet, choose, and let `aa_tool.py frame` put the picture there (Step 1). The two eyes may sit on different rows, each with its own lash and iris. A turn also moves every other line (candidate C16): `aa_tool.py tilt --lineart ... --box hair:... hand:...` shows how much of each part stays on strong strokes. Start unturned: five works of the artist laid over their sources all sit within `3°` of the original, tilted heads included, with the eyes on different rows. Turn only when the eyes cannot be built otherwise.
- **Lay lash pieces along the eyelid line (`아이라인에 맞춰 배치`)**: read the upper eyelid off the **line-art** as 6–10 points, take the angle of each stretch, and choose for each stretch a piece that draws that angle at that height ([vocabulary-and-parts.md §3.1b](references/vocabulary-and-parts.md)), so the horizontal strokes join into one line. Width and height alone are not a fit. Then choose lash weight, room for the iris, and the lower iris one by one (§3.1c). `aa_tool.py lash <strings...> --line "x:y,..." --row <N> --out sheet.png` prints the angles and the mean distance from the lid; confirm on the overlay.
- **Anchor Scale (`배율`) to the Eyes First**: Zoom `--eye-box x,y,w,h` until one main eye spans **`~42–55d` wide × `2 rows` (`33–36px`)**, giving a **`520–590d` wide waist-cropped canvas** (`32–36 rows`, `W/H ≈ 0.80–1.00`).
- **Sweep Vertical Phase (`dy`) First**: Run `aa_tool.py phase --dys=-12,-9,-6,-3,0,3,6` on the face crop before placing any glyph, locking `--dy` where the `18px` row split bisects **both** eyes cleanly across their pupils, the mouth sits inside one row, and the chin closes cleanly on its row.
- **Draw all four eye parts (`눈은 네 부분`)**: upper lash + upper iris, lower iris, **outer corner** (`込､` before the left iris, `ﾉ`/`ノ` after the right one) and **lower lash** (`´´` under the iris). Pick the glyphs from the artist's diary set in [vocabulary-and-parts.md §3.1](references/vocabulary-and-parts.md), not from generic lists.
- **True Rendered Ink Registration (`ink-box`)**: Measure candidate eye kanji with `aa_tool.py ink-box <tokens...> --ascii` so the upper-eyelash ink (`ink_x`) is wider than the **iris** ink and covers it on both sides, with clean white room around the lashes. The outer corner is not part of the iris: it normally reaches past the lash.
<!-- /part -->

### 2.2 Authentic Bishoujo Jawline Architecture (`2~3단 점진 조임 + 군더더기 없는 예각 마감`)
<!-- part: jaw, mouth -->
- **Three Fatal Jawline Mistakes to Avoid**:
  1. **Never put `_,.` dot/underscore crumbs on the chin tip** (`_,. ＜`, `_,. イ`, `､_,.／`, `｀`～､_,. イ`) — they turn a slender anime chin into a lumpy ladle bottom.
  2. **Never place `＞` isolated mid-cheek with a gap before the chin** — `＞` belongs at the final chin convergence (`＞　-く`, `.＞＜`, `＞.　_／`), or paired with a `＜` on the same row (`＞　 __ 　＜`).
  3. **Never use heavy `ノ` inside a smiling mouth next to a `ノ` cheek line** — it duplicates the cheek stroke and muddies the lower face.
- **Verified Multi-Row Jawline Grammar**:
  1. **Nose Row**: Single tiny tick (`'`, `;`, `′`) for the nose, flanked by inward-curving cheek hair (`＼`, `＿彡`, `/`).
  2. **Mouth & Upper-Jaw Row**:
     - Left cheek steps inward with **`込､`** (or **`:)>｡`**).
     - Mouth: only its two corners, light 1–2 ticks, blank between them: **`､ 　 ,`**, **`丶　　 ,`**, **`､ 　 ′`**, **`' '`**, **`＇ ｀`**. Where it goes: next bullet.
     - Right cheek uses halfwidth **`.ｲ`** (`12d`) or **`ｲ`** (`9d`) / **`′`** (`16d`) — `.ｲ` simultaneously sets the 45° right jaw angle AND drops a vertical stem into the neck/choker line!
  3. **Chin Taper & Crisp Angular Closure (`턱 끝 닫기`)**:
     - **Fit the chin to the finished eyes, by eye (`눈에 맞춰 턱끝 잡기`)**: place it only after both eyes are locked, then judge eyes + chin together at `1x` and move it by a row or a few dots until the face reads right. No chin width or position is fixed. First guess from the artist's own diary (`40` faces): under the midpoint between the eyes, `0.47–0.62x` the outer eye span below the lower eye row (`4–5` rows at `~150d`). It is a starting point, not a pass/fail check; when two placements both look plausible, show both and let the user choose.
     - Step inward via **`)>｡ ... イ`** (when height allows 3 jaw rows) and close the chin apex in one crisp angular unit with **zero bottom crumbs**:
       - **`＞　-く`** (`44d` — classic tilted/front slender chin)
       - **`)>＜`** (`29d`) or **`)>｡ 　＜`** (`52d` — smooth 3/4 rounded cheek into pointed chin)
       - **`.＞＜`** / **`＞＜`** (`32–35d` — compact V-chin; this **is** the chin tip, not the collar)
       - **`＞　 __ 　＜`** (`74d`, inner gap usually `37–48d` — large faces, eye span `>= 130d`): the short `__` is the tip, or leave the gap empty and put `＞＜` on the very next row
       - **`＞.　_／`** (`51d` — tilted 3/4 chin merging directly into choker/collar)
- **Place the mouth after the chin, by proportion (`입은 턱 다음에, 비율로`)**: do not copy the source's mouth height. The drawn eyes, nose and chin never sit exactly where the source has them, and "if the eyes or nose change size, the mouth has to move too" (the artist's lecture, vol. 2 no. 723). Order: eyes → chin → nose → mouth.
  - **Height**: from the bottom of the eyes to the chin tip, the nose sits at about `0.29` and the mouth at about `0.57` (candidate C20: `20` diary faces, middle half `0.21–0.38` and `0.53–0.64`). Count ink height, not rows: `､` `,` sit low in a row, `‘` `’` `'` high, so the choice of tick moves the mouth by half a row.
  - **Nose to mouth stays shorter than mouth to chin** (`0.64x`, `18` of `19` faces no longer than `1.0x`). A long upper lip is the usual reason a mouth looks lost: lower the nose first, then look at the mouth.
  - **Sideways**: centre it on the middle between the two eyes, within `0.04` of the outer eye span, even when the nose points to one side. It does not follow the nose.
  - **Shape**: keep the two corners `0.11–0.25` of the eye span apart and leave the middle blank. A straight line across is seldom pretty (vol. 2 no. 725); the corners carry the mood (no. 727). `､ ,` lean inward like a small smile, `， ，` and `’ ’` stay neutral, `＇ ｀` turn down.
  - A mouth that straddles two rows is easier to fit (no. 729). When no place looks right, leave the mouth out (no. 679).
  - `aa_tool.py face --file stage1.json --eye-l x0,x1,row --eye-r x0,x1,row` prints both places as row and dots down; after that `canvas set` prints `[FACE]` for every `eyes`, `jaw` and `mouth` patch. Numbers are the first guess, `1x` decides.
<!-- /part -->

### 2.3 Hands, Drills & Other Small Parts: Definite Shape Before Tracing
<!-- part: hands, ornament -->
- Tracing a small part literally yields cage bars (`| | |`) and loose `( )`. Decide the one shape the viewer must read at `1x`, close it, then attach the rest. Unit patterns: [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md).
- **Gesture window first** (heart, ring, V): draw the closed negative space as its own outline, symmetric lobes and a single meeting point, and give it a `clean_zone`. Then run the outer finger line parallel to it at a constant thickness, and fold the remaining fingers into one attached lump.
- **Fingers: the source's proportions first, glyphs last (`손가락은 원본 비례가 먼저`)**: in five hands the artist drew from a known source, `64–72%` of the ink lies within 3 dots of the source outline and only `2–6%` strays past 8.
  - Take each finger's width, length and lean from the source. Never widen, shorten or re-pose a finger to suit a glyph pattern: slim fingers can be 11 dots wide and five rows long.
  - Choose the stroke by that finger's real lean: `|`, `/`, `＼`, or `‘,` when it leans a little to the right. Straighten a bend only while the line stays within about 3 dots.
  - Keep fingertips at the heights they have. Close each with a small corner: up `┐` / `┌r` / `｢`, down `┘` / `L`, down-left `〈_／` / `L／`, down-right `＼__〉` / `＼__)` (table in [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md)).
  - Draw a second hand behind the first as a close parallel line instead of dropping it. Let one line run from the little fingertip along the palm to the wrist.
  - When no stroke fits most fingers, the hand is turned too far: stand it upright, as in the source, before placing glyphs.
  - Then measure: `aa_tool.py check --lineart <line-art> --zone "<r0>..<r1>:<x0>..<x1>"`. `[FIT]` is the distance, `[ANGLE]` the share of strokes that cross the source line instead of following it. Being closer than the artist is no goal in itself, so judge the shape at `1x`. If the last rows are empty, add `--total-rows <N>`; otherwise the line-art is scaled wrongly.
- Close every finger on all four sides, and use a fingertip idiom such as `につ` or `と二` once per hand at most: the artist never stacks it. No perfect rectangles and no `r` / `f` as a finger's end.
- Enlarging a whole hand slightly is fine when the shape would not fit otherwise; keep its proportions.
<!-- /part -->

### 2.4 Authentic Voluptuous Bustline, Curve Polarity & Hair Simplification
<!-- part: hair, body, bust -->
- **Four Fatal Bustline & Curve Mistakes to Avoid**:
  1. **Never flatten round underbusts or hair into `45°` straight slashes + `＼＿＿＿` concrete floors (`직선빌런`)**: Building breasts out of `_ -￣` staircases, straight `／`/`|`/`＼` walls, and `＼＿＿＿＿` flat floors turns soft volume into rigid octagons!
  2. **Never invert curve polarity (`╭` vs `╯`)**: `､丶｀` and `_､ ''｀` are **convex-upward (`╭`, top-left dome/upper swell ONLY)**. Placing `､丶｀` on a lower-right underbust (`╯`, convex-downward) dents the breast inward! For convex-downward lower-right sweeps use **`__,,.､vヽ``**, **`ノ`**, **`冫`**, or **`_,. ィ´`**.
  3. **Never place bare `[ 　]〕I` in mid-air**: `〕Iｯ｡,,_` starts with a `15px` vertical wall; always lead into it horizontally with **`⌒`** (`⌒〕Iｯ｡,,_ __,,.､vヽ``) or **`√`** (`√ 〕Iｯ｡,,_`), aligned to `0–1d` with the descending side curve (`)>｡`, `八`, `叭`, `＼`).
  4. **Never slice complex hair or twin-drills into 1-row toothpick debris**: Group hair into 3–5 continuous S-curves softened at inflections with **`八`**, **`ノ`**, **`′`**, **`√`**, **`_､ ''｀`**, and sculpt twin-drills (`롤머리`, `테라진 1 #71–76`) as smooth closed spiral loops without rigid 45° polygon corners.
<!-- /part -->
<!-- part: hair -->
- **Realign hair, do not trace it (`각도 재정립`)**: for each lock mark only the root, `1–3` bend points and the tip on the line-art, run straight strokes between them, and drop the small wobbles. Hair traced literally looks like crumpled paper. Then:
  - Turn at a bend with `八`, not by snapping `|` straight into `／` or `＼`; keep `‘,` for one or two rows, since it fades in a long line.
  - Let the two edges of a lock run parallel and **meet in one sharp point**; do not cap the end with a flat or boxed glyph.
  - Leave white between locks. If two lines come closer than about one `　`, stop one and restart it beside the other.
- **Join different strokes where the diary joins them (`획 이음 자리`)**: when a line changes glyph, the next glyph has a usual X offset (table in [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md)). `aa_tool.py strand "x,row x,row ..." --file stage1.json --out-patch p.json` plans a lock through its bend points with those offsets; it draws the edge only, so add tips and curves by hand. `check` and `canvas set` print `[JOIN]` for handovers `2–4d` away: fix it when the two strokes are one line, skip it when they only happen to be near each other.
- **Let long lines run (`긴 선은 길게`)**: pick the few lines that carry the mass (long hair, sleeves, forearms) and run them straight and parallel over `6–11` rows; do not bend every third row. `check` prints the count of strokes over `4+` rows. Around them:
  - Pack lines on the dark or shadowed side, leave the bright side almost blank, and stagger where lines start and stop.
  - Only the outer edge breaks: after two or three `＼`, a short `|`, `‘,` or `}`, then restart. That gives braids and curls their lumps while the inside stays calm.
  - At the edge of the source picture just stop the lines; do not invent tips.
<!-- /part -->
<!-- part: hair, body, hands -->
- **Steep lines falling right (`오른쪽 아래로 가파른 선`)**: there is no backslash, but the line need not go faint. Repeat **`V/`** or `V∧` at `+6d` to `+7d` per row for an outline (`107` of `268` diary works, about one in three with no tone beside it), or `/,` at about `+5d` for blades and ribbons. Keep `‘,` for light inner lines.
<!-- /part -->
<!-- part: hair -->
- **Close the crown with an arc**: start the top of the head with `''"ﾟ~￣~ﾟ"''` (or a shorter `''"~~"''`) between the first `／` and `＼` instead of leaving a gap or a flat `￣￣`.
<!-- /part -->
<!-- part: body, bust -->
- **Body outline: whole lines first (`몸 선은 한 줄씩 끝까지`)**: before any glyph, list the body's `5–9` long lines on the line-art (shoulder down the outer arm, inner arm crease, each garment edge, far shoulder, waist) with start, bend and end. Draw one line from end to end, then the next; never fill the body row by row or part by part.
  - **A curve turns one way**: let the strokes change in order, for example `_､ ''~￣~''～､` → `＼` → `‘i,` → `‘,` → `|` → `/`, and do not go back to an earlier slope inside the same curve. A real S-shape goes back once.
  - **Follow the angle, not only the place**: a stroke can lie on the source line and still cross it. Pick the glyph whose slope matches the line in that row, shift it a few dots if needed, and read `[ANGLE]` in `check --lineart --zone`.
  - **Ornaments stay at source size** and never cut a long line. Draw the line first, then set the ornament beside it.
  - Skip folds and small steps in the cloth; keep the inside of skin and cloth white (candidate C19: show a round bust or arm with two parallel bowls and leave the sides nearly open).
<!-- /part -->
<!-- part: body, bust -->
- **Verified Parabolic Bustline & Cleavage Grammar**:
  1. **Upper Swell & Softened Side Apex**:
     - Upper-left swell: **`､丶｀`** → **`_､ ''｀`** (or `_､＜⌒`) → overlapping **`_ -￣`** → **`／`** → **`/`**.
     - Side apex & turn: soften vertical transitions with **`√`**, **`′`**, **`|`**, **`叭`**, **`八`**, **`)>｡`** rather than abrupt `|` → `＼` corners.
  2. **Parabolic Underbust Closure (`밑가슴 포물선 원호`)**:
     - Close weighty round underbusts with **`⌒〕Iｯ｡,,_ __,,.､vヽ``** (`112d`), or **`⌒〕Iｯ｡,,_`**, keeping left/right 3/4 height asymmetry and leaving central chest skin open white around the cleavage Y-hint.
<!-- /part -->

### 2.5 Ears & Ornaments
<!-- part: ear -->
- **Ear**: simplify to `{:`, `〈⌒‘,` + `＼:_〉`, or `|rう　〉`; never stuff `ぃ` inside. Long elf ears: one closed outline, tip first, no inner detail that breaks it.
<!-- /part -->
<!-- part: ornament, ear -->
- **Ornament (`장식`)**: keep it at source size and attached to what carries it; it never cuts a long line, so draw the line first. When it is too small to read, swap it for one clear sign of the same outline (candidate C17).
<!-- /part -->

---

## 3. Bitmap-Driven Incremental Workflow (Mandatory Order)

Always execute [scripts/aa_tool.py](scripts/aa_tool.py) (`python` / `py -3`) relative to this skill folder. **Never write a monolithic 35-row Python coordinate generator script**—sculpt and inspect one region at a time on a persistent JSON canvas (`aa_tool.py canvas`)!

### Step 0: Nano Banana 1:1 Structural Line-Art Extraction (`나노바나나 단순화 흑백 선화 추출`)
Extract a 1:1 monochrome structural line-art sheet (`lineart_nb.png`) (`image-generator` subagent in Antigravity or `gemini-api image ... -m gemini-nano-banana-3`), resized to exact `(source_w, source_h)` and verified by 1:1 overlay:
1. **Exact 1:1 Pixel & Pose Registration** (zero re-posing, re-cropping, or head-leveling).
2. **Pure `#000000` `~2px` Outlines on `#FFFFFF` White** — leave dark parts (beret, gloves, choker, black bows, corset, dark hair) **unfilled white inside**.
3. **Omit Fake Non-Structural Edges** — forbid hair highlight bands, cel-shading boundaries, cheek blush, soft cloth wrinkles, and background scenery.
4. **Clear Key Negative Spaces** — remove clutter inside primary windows (e.g., necklace chains behind a hand-heart opening) and drop stray 1px flyaway hair threads.

### Step 1: Eye Spot (`eyespot`) & Framing (`frame`)
Read both upper eyelids and the lowest point of each iris off the picture (6–10 points per lid, source pixels), then:
```bash
python "<skill_dir>/scripts/aa_tool.py" eyespot --lineart "<line-art or picture>" --lid-l "x:y,x:y,..." --floor-l "x:y" --lid-r "x:y,..." --floor-r "x:y" --turns=-6,-3,0,3,6 --out "<scratch>/eyespot.png"
python "<skill_dir>/scripts/aa_tool.py" frame --image "<picture>" [--lineart "<line-art>"] --turn <T> --scale <S> --dx <DX> --dy <DY> --cols <520-590> --rows <32-36> --out-dir "<scratch>/framed" --file "<scratch>/stage1.json"
```
- `eyespot` prints up to three lash strings per eye with their distance from the lid, and a `frame` line for each of the best places. Prefer turn `0` when it is nearly as good. The number only sorts: decide on the overlay sheet, then choose weight and iris by [vocabulary-and-parts.md §3.1c](references/vocabulary-and-parts.md).
- `frame` writes `color.png`, `lineart.png` and `grid.png` in canvas dots and starts the canvas on them. **Without line-art it draws one out of the colour picture**, so Step 0 can be skipped when no image tool is at hand; look at the result before trusting it. Use `--dx` to choose which part of the picture the canvas shows; keep the leftmost outline at `33d` or more.
- Older way, still valid for whole pictures: `phase` (row splits at several `--dy`), `grid` (trace grid), `trace` (ink vectors per row), all with `--eye-box "<x,y,w,h>" --eye-row 12`.

### Step 1b: Measure Areas & Look Up The Artist's Own Parts (`region`, `parts`)
```bash
python "<skill_dir>/scripts/aa_tool.py" region --image "<source_color.png>" --rows 36 --eye-box "<x,y,w,h>" --eye-lines 2 --eye-row 12 --dy=<DY> --seeds "<x,y;x,y>" --out "<scratch>/region.png"
python "<skill_dir>/scripts/aa_tool.py" parts --eye-l <x0,x1,lower_row> --eye-r <x0,x1,lower_row> --rows 1..5 --zone le,mid,re --sheet "<scratch>/faces_like.png"
```
- `region` prints, per row, the X span of one flat-coloured area (skin, hair, cloth) in canvas dots, so cheek, jaw and hair borders are read off instead of guessed. Open the overlay first: gradients and blush can cut the area short.
- `parts` shows what the artist's own finished faces (`71` diary faces) put at each row beside and below the eyes, and renders the four most similar ones. Use it once both eyes are placed, to widen the choice of clusters for cheeks, bangs and collar. It only proposes candidates: **never paste a found face**, and §2.2 decides jaw and chin.

### Step 2: Persistent Canvas Init, `canvas show` / `lock` / `audit` Guardrails & 3-Gate Stage 1 Sculpting
Start `stage1.json` (`frame --file`, or `canvas init`), inspect the entire 36-row state in 40 lines via **`aa_tool.py canvas show`** (never partially read raw JSON or overwrite an existing canvas from a monolithic Python script!), **hard-lock approved regions immediately** via **`aa_tool.py canvas lock --zones "<r0>..<r1>:<x0>..<x1>" [--from-aa approved.txt]`** (this pins the approved *rendered* positions, so editing a neighbour cannot nudge locked ink by even `1d`), audit sub-pixel stroke joins against the Nano Banana line-art via **`aa_tool.py canvas audit`** (catching `2–4px` ViT vision blind spots without drifting off the silhouette), and sculpt region-by-region via `rules <part>` → `canvas set --part <part>` + **`3x`/`2x` `canvas zoom` AND standalone `1x` White Paper inspection**:
- **Steps nobody can skip (`건너뛸 수 없는 순서`)**: jaw, hair and bustline have numbered rules and a list of forms in `resources/steps.json`. For each, in this order:
  1. `rules jaw --file stage1.json --sheet forms.png`: read the numbers, **open the sheet** (diary pieces at real size).
  2. `pick jaw --file stage1.json chin=4 left=1 right=1`: choose before drawing. Outside the list: `'chin=<shape>=>reason'`; not visible in the picture: `'under=none=>reason'`.
  3. `canvas set --part jaw`: the whole part in one patch. Refused when a chosen form is missing or a numbered rule is broken.
  4. `done jaw`: the first call makes a picture to look at and asks; the second takes `--answer 'J8=R17 ＞　 __ 　＜ => what you see'`. The shape must stand in that row.
  5. `review jaw --by ...`: the first call draws the picture and asks, the second takes `--verdict 'J9=fix R17 ＜ => what to change'`. By someone who did not draw it (agent `aa-reviewer`, another chat, a person). Never review your own part.
  - The next part stays shut until `done`, and shuts again when a reviewer says `fix`: mouth, hair and ear wait for the jaw, ornament and body wait for the hair, hands wait for the bustline. Hair is one part with layers (`hair:crown`, `hair:bangs`, `hair:side`, `hair:long`), but the checks look at all of it, so the first patch holds every layer: `{"rows": ...}` with the whole hair and `--part hair`. `steps` shows where you are; `skip bust --why` is for a picture without one (a slender body or clothes that hide it: do not invent a bustline).
  - Breaking a rule (`--break`), drawing out of order (`--early`) and skipping all need a reason. `canvas export` writes them into `<name>.check.md`. **Hand that check list over with the AA.** While it says `미완성`, tell the user the AA is not finished and what is missing.
  - Never edit the canvas `.json` by hand to get past a refusal.
- **One part at a time (`부위마다 따로`)**: a patch replaces only what its own part drew in the rows it names. Give layers to parts with several pieces: `--part hair:crown`, `hair:bangs`, `hair:side`, `hair:long`. It refuses to land on another part's ink; move yours, or `canvas clear --part hair:bangs` / `--zone` first.
- **See it on the source (`원본에 겹쳐 보기`)**: `canvas zoom --rows r0,r1 --x x0,x1 --base color|lineart` shows source under AA, AA alone, and `1x` side by side. Unsure between two shapes? `--try variants.json` (`{"name": {"15": [[x, "tok"], ...]}}`) draws them below each other without saving: choose at `1x`.
- **Gate A — Face & Jawline (`3x` zoom + `canvas lock`)**: Lock both 2-line eyes (all four parts of §2.1, lash wider than the iris), brows, nose, light 2-tick mouth, and progressive angular jawline (`込､ ... ｲ` → `＼)>｡　 _／` / `＞　-く` with zero `_,.` chin crumbs), then **immediately run `canvas lock`** on the face/jaw zone so subsequent hair/body edits can never overwrite it.
- **Gate B — Crown, Horns/Headwear & Long-Strand Hair/Drills (`2x` zoom + `canvas audit`)**: Fit 3–5 unbroken multi-row hair streams and clean closed spiral twin-drills aligned by measured row steps (straight runs `<= 2px` off-path, zero `|` zig-zags, zero 1-row toothpick debris). Bend points first (§2.4), then `strand`, then tips; walk the `[JOIN]` hints and look at the hair alone at `1x`.
- **Gate C — Hands, Parabolic Bustline/Cleavage, Sleeves & Waist (`2x` zoom + `1x` White Paper alone)**: Sculpt the gesture window and simplified finger groups (§2.3), cleavage Y-hint with open negative space, convex-upward upper swells (`､丶｀` / `_､ ''｀` / overlapping `_ -￣`), softened side turns (`√`, `′`, `八`, `)>｡`), and parabolic underbust arcs (`⌒〕Iｯ｡,,_ __,,.､vヽ`` — never flat `＼＿＿＿＿` floors, never inverted `､丶｀` on bottom-right), then verify the **standalone White Paper PNG** (`canvas export --out-white`, no trace overlay) and get the user's Stage 1 approval before adding tones!
- **Gate D — Closing Sweep (`마무리 훑기`)**: before showing anything, walk the outline once, right edge first, and close broken strokes, missing parts and (Stage 2) unfilled tone; then delete leftover specks. `aa_tool.py check` lists rows that end `45d+` short of both neighbours as `[EDGE]` hints: open each one and either close it or leave it on purpose. Most of the artist's own corrections are of this kind. Also compare the render with the one before each patch (candidate C14): a row patch can silently drop a neighbouring stroke, and `check` does not see it.

### Step 3: Stage 2 — Three-Tier Tone Hierarchy & Final Bitmap Audit (`2차 음영·톤 채우기`)
Copy `stage1.json` to `stage2.json` (`"pure_lineart_stage": false`). **Decide by colour first**: dark hair and dark clothes get a fill, light ones stay blank. Use at least two tone textures so neighbouring areas separate. Then fill contrasting tones (`:i:i:` core blacks/gloves/choker/bows, `-=ﾆ` beret/skirt rim gloss, `. :` / `:.` light hair shading) while preserving `clean_zones`, and run `aa_tool.py check --lineart ...` to verify `0` hard/habit/form errors and clean White Paper readability.

---

## 4. Growing This Skill From Finished Work

Patterns marked `candidate C##` rest on one picture or on statistics alone: offer them as options, never enforce them. Only when the user asks to improve this skill, read [references/rule-ledger.md](references/rule-ledger.md) and:

1. **Record the picture** in `cases/<date>_<name>/` of the source repository (two folders above this skill's real path; an installed skill folder may be a link, so resolve it first; `tests/` is there too): canvas before/after, patches, and what the user approved or rejected. In a shared repository, leave out the source picture and any line-art taken from it, and write down what the user meant instead of quoting the chat.
2. **Change 1–3 rules at a time** and log each in the ledger with its evidence. A new rule starts as a candidate; it becomes confirmed when the user says so or it holds in other pictures. Rejected ideas stay listed with the reason, so check there before proposing one.
3. **Ask the artist what a part is.** Statistics show where glyphs occur, not what they depict.
4. **Run `tests/regress.py`** before and after the change, then commit. For a change in drawing style, show old and new results unlabeled with `tests/blind_ab.py` and keep the one the user picks.
5. **Look before you count**: after loading a collection of works, render a few and look at them; the texts are plain, so never strip `<...>` from them. Before turning a pattern into a number, check at what scale those works were drawn: finger widths from pictures with large hands ruined a small one (X08, X09).
6. **When a finished work from the same source exists, compare with it first**, part by part, before inventing a rule.
7. **Put a new rule where the next picture meets it**: a check in the tool first (a numbered rule in `resources/steps.json` for a part that has steps), the part's passage in this file second. Its ledger entry must say how it is kept (`지키는 법:`); `tests/regress.py` fails without it. A rule kept only in notes or in the conversation reaches nobody else.
