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

---

## 0. Order Of Work (`작업 순서`)

**This section is the one to trust when the conversation was summarized**: a summary keeps only the beginning of this file, so everything further down is gone or out of date. Then run `aa_tool.py steps --file stage1.json`, which names the next step, and `aa_tool.py rules <part> --file stage1.json`, which prints the current rules of that part. Framing, eyes, parts and reasons live in the canvas file, not in the conversation.

1. **Line-art**: a clean black-and-white line drawing in the exact pose of the source (§3 Step 0). None at hand: `frame` draws one out of the colour picture.
2. **Eyes, which decide the size**: `eyespot` → `eyespot --move N` → `frame --spot` → `rules eyes` (then `--marks`, see 3) → `canvas set --part eyes` → `face --eye-l --eye-r` → `done eyes` → `review eyes` by the user or someone who did not draw them. A canvas made with `canvas init` or plain `--scale` refuses eyes.
3. **Every other part, one at a time**: `rules <part> --file` → the same with `--marks '<the read marks from the printed text>'`, which opens the part → `pick <part>` (jaw, hair, bust, hands) → `canvas zoom --try` → `canvas set --part <part>` → `done` and `review` (jaw, hair, bust, hands). Order: jaw → nose and mouth → `things` (§2.6, what the lines have to tell apart; `body` and `ornament` wait for it) → hair → ear, ornament, body → bust → hands.
4. **`x0,x1,lower_row` of an eye** (`face`, `parts`): where its lash string starts and ends in dots, without the outer corner `込､` / `ﾉ`, and the row of its iris.
5. **What goes under which name**: brows `eyes:brow` (before `done eyes`), nose and mouth together `mouth`, neck, shoulders, arms and clothes `body`, hat, horns, ribbon and jewellery `ornament:<name>`, hair in layers `hair:crown`, `hair:bangs`, `hair:side`, `hair:long`, shading `tone`.
6. **Closing sweep and hand-over**: `check`, Gate D (§3), `things --blind` by someone who has seen neither source nor sheet, then `canvas export`. Give the user the AA together with `<name>.check.md`. While that list says `미완성`, say that the AA is not finished and what is missing.
7. **Tone only after the user has approved the line-art**: until then `canvas set` refuses it. Tone tells objects apart, one object one tone: `rules tone` → `pick tone` → `gaps` → `fill` → `canvas set --part tone:<object>` → `done tone` → `review tone` (§3 Step 3).

**Another size or height means a new canvas**: `frame` again with a new `--file` and a new `--out-dir`. The old canvas keeps its old place and its measurements would be wrong on new pictures.

When the tool refuses, do what it asks or tell the user; never edit the canvas `.json`, write a script that places the whole picture, or draw a part from memory. Details of a single glyph: [references/vocabulary-and-parts.md](references/vocabulary-and-parts.md). What makes a finished work read well: [references/aesthetics-and-examples.md](references/aesthetics-and-examples.md).

<!-- part: all -->
- **In every part and every row** (reasons in SKILL.md §1):
  - **Blanks**: `　` `11d`, one ` ` `5d`, and a width dot `3d` that touches a stroke: `:` before an upright (`:|`), `.` before `/` `／` `√`. Never two halfwidth blanks together, no halfwidth blank at the start of a row, no dot standing alone between blanks, no dot on skin.
  - **Even steps, within `1d`**: `|` stands exactly under `|`. Per row: `√` `-4d`, `‘,` `+6d`, `V/` `+6d`, `/` `-8d`, `‘i,` `+8d`, `` `､ `` `+11d`, `＼` `+17d`, `／` `-18d`. Show a lean in blocks (`/ / / | | |`), never by sliding `|` or changing the glyph for a single row. Clear `[1DOT]`, `[SLIDE]` and `[BLIP]` before the next part, or say why one stays (a `1d` step whose repair would put a dot on skin).
  - **Not as lines**: backslash, `T` `Y` `y` `ｷ` `ｼ` `ﾜ` `∥` (other widths elsewhere), `た` `や` `キ` `∠` `ⅰ`–`ⅹ` `(:)` (read as text), chains of `ヽ`, and lines with wide gaps inside such as `_　-　￣`.
  - **No list is a ranking (`목록 순서는 순위가 아니다`)**: numbers, tables and rows of examples stand in no order of preference, and a shape that is common in the diary is not therefore right here. Look at the source line first, then take the shape that draws it, the first entry no sooner than the last.
  - **Only where nothing else fits (`꼭 필요할 때만`)**: `~''＜_`. The artist asked for this; one diary work of `309` has it, and repeated it looks like barbed wire. Where a line falls right by `24–34d` in one row take `￣＼` (the next `＼` at `+33d`, in `144` works), `⌒＼`, `｀`～､、` or one more `＼`. `canvas set` refuses it without a reason (`--new`).
  - **Gentle lines from the artist's own pieces (`완만한 선은 작가의 조각으로`)**: rising to the right `_-￣` (`29d`), `_ -=ﾆ￣` (`52d`), `､丶｀` (`31d`), `_､ ''｀` (`31d`), bulging down `__,,.､vヽ`` (`53d`); falling `￣-_` (`29d`), `￣ﾆ=- _` (`52d`), `｀`～､、`. Not `_,,..-‐''´`: `-‐''` is a 2ch habit that stands in none of `309` diary works, and `canvas set` refuses it without a reason.
  - **A curved mark only where the line curves (`휜 글자는 선이 휘는 자리에만`)**: `)` `(` `ノ` do not finish a line or soften it. Before placing one, name the turn on the source: `)` sends a line that came down as `＼` or `|` back to the left, closes a fingertip or pairs with `(`; `ノ` is the corner where an upright bends into a floor, `__ノ`. On or beside a straight `/` `／` nothing turns, and there they look tossed in. One curved mark in place of another is no repair: draw the slope the line has. `[CURVE]` names the places.
  - **Shapes come from this printout, `parts` or `suggest`**, not from habit. A join the artist never made needs `--new 'cluster=>reason'`.
  - **Patch file**: `{"rows": {"12": [[302, "jI斗劣ミ"], [398, "xf劣ミ"]]}, "clean_zones": {"14": [[330, 390]]}}`: row number → pairs of X in dots and string. Rows you do not name stay as they are; `clean_zones` marks skin that must stay free of dots.
  - **Shapes with quotes or backticks** are eaten by a shell. Write the arguments one per line into a UTF-8 file and give `@file.txt` in their place; every command takes it.
<!-- /part -->

---

## 1. Non-Negotiable Technical Constraints & Stroke-Tucked `U`-Off Dot Adjustment

1. **Zero Backslash (`\`)**: In Japanese AA fonts, `U+005C` renders as the Yen sign (`¥`). Never output `\`. Use `＼` (16d), `‘,` (11d), `/,` (11d), `‘i,` (14d), `/∧` (24d), `V/` (18d), `八` (16d), `)` (5d), or `}` (4d).
2. **Glyphs Of One Width Only (`HeadKasen` == `MS PGothic`)**:
   - Some readers still see the AA in `MS PGothic` (old boards, Orinrin Editor), so use only glyphs as wide there as in `HeadKasen`. The tool knows the list; `MS PGothic` need not be installed.
   - **Excluded mismatched glyphs**: halfwidth `T` (`10 vs 9`), `Y` (`10 vs 9` — replace with fullwidth `Ｙ` `10/10` or Greek `Υ` `16/16`!), `y` (`7 vs 8`), `ｷ` (`11 vs 10`), `ｼ` (`10 vs 9`), `ﾜ` (`10 vs 9`), circled letters `ⓐ`–`ⓩ`, and `∥` (glyph shape breaks on web boards).
   - **Trim Trailing Right Whitespace**: Strip meaningless spaces at the right end of every row before finishing so multi-character board composites/overlays never break.
3. **Exact `U`-Off Dot Adjustment (`　` `11d` + Single ` ` `5d` + `.` `3d`) & Measured Row Steps**:
   - Never use Unicode thin/hair spaces (`U+2000`–`U+200A`, `U+00A0`), **never place two halfwidth spaces (`  `) side by side**, and **never start column 0 with a bare halfwidth space `' '`** (start indented lines with `'　'` or `'.'`, e.g. `'. 　'`).
   - **`.` (`3d`) IS Standard & Required for Exact Dot Adjustment**:
     1. Pure `{11d '　', 5d ' '}` cannot form `3, 4, 7..9, 12..14, 18, 19, 24, 25, 29, 30...` dots; banning interior `.` forces `±2–4d` coordinate warping that breaks vertical `|` columns and diagonal chains!
     2. Allow at most **one width dot (`3d`) tucked directly adjacent to a stroke**, or a `.` at column 0 (`". 　"`). `:` and `.` are both `3d`: **before an upright stroke write `:`** (`:|` `89%` in the diary, `:l` `87%`), because it melts into the line where a `.` leaves a speck at its foot. The solver does this by itself; it is width, not tone, so it is allowed in Stage 1. A `.` sits on the baseline, so it hides against strokes that lean on the baseline on that side (`./`, `.／`, `.√`, `＼.`). Before `＼`, `‘i,`, `‘,`, `￣` it is legal but reads as a speck: accept a `±1d` offset instead (the solver does this by default). Keep `clean_zones` strictly on open facial skin (around nose/mouth ticks so no mole appears on the face) and on the inside of small closed windows. Never float `.` isolated between spaces (`[ 　]\.[ 　]`) or put two periods (`..` / `.　.`) inside an interior gap.
     3. **Step Repeated Strokes by the Measured Masterwork Step, Not by Glyph Ink Width**: per row, `|`/`l` `0d`; `√` `-4d`; `‘,` `+6d`; `/` `-8d`; `‘i,` `+8d`; `` `､ `` `+11d`; `＼` `+17d`; `／` `-18d` (`±1d`; see [aesthetics-and-examples.md §2.1](references/aesthetics-and-examples.md)). A glyph's own ink is narrower than that (`＼` ink spans only `~12px`) because ink stops short of the row edge; the pen still has to cross that blank strip, so stepping by ink width saw-teeth the line and drifts it off the line-art. `aa_tool.py canvas audit` / `check` judge joints against the extrapolated stroke path. Corners and curve turns legitimately show up there: fix only links that should be straight.
4. **One-Dot Line (`1도트 라인`)**: a stroke that continues from row to row steps **evenly, within `1d`**; `2d` is the limit, `3d` is a mistake.
   - What counts is the even step: a line of slashes may lean or keep bending, but no single row may jump out and come back. **An upright is the exception: its step is zero** (next point). In the artist's works `87%` of neighbouring steps differ by `0–1d` (verticals `96%`).
   - `canvas set`, `canvas export` and `check` print **`[1DOT]`** with the X that repairs the row. **Do not leave a gate while one is open**; if you keep one, say why.
   - **Keep one glyph in one column (`한 글자로 밀고 가기`)**: do not follow the line-art row by row. Sliding `|` `2–3d` every row, or swapping `|` `/` `|` one row at a time, is what makes a line look crumpled, even when every row lies close to the source.
     - `|` stands exactly under the `|` above it. In the artist's works about `2%` of uprights slide `2d` or more; nine works in ten stay under `7%`.
     - Draw a slight lean in blocks: `/ / / | | |`, `＼ | | |`, or a run of `√`. The line may leave the source by `8–10d` in the middle of a block; that reads better than a wobble.
     - Change the glyph where the line really bends, and then keep the new one. `[SLIDE]` and `[BLIP]` in `canvas set` and `check` name the rows. A repair is a new block, not one more width dot.
   - Repair in this order: move the token; swap `|`↔`l` or `i`↔`ｉ`, one dot each; move its left neighbour; only then use a `.`. `canvas spots --file stage1.json --row R --x X` lists the places around one glyph with the dots each needs. **When to spend a dot (`점을 쓰는 기준`)**: on a vertical, already at `1d` off; on a diagonal accept `1d` and spend it at `2d`. Aim every row at the ideal straight line, not at the row above, so small misses do not add up. Leave `1d` alone when the repair would put a visible dot on skin or white hair. `/∧` next to a tone may be off by `1–2d`.
   - **Place first, dots second (`자리가 먼저, 맞춤 점은 그다음`)**: never leave a stroke `1–2d` off to save a dot. Correcting one of our pictures the artist moved `17` uprights by `1–5d`, set `10` of them exactly above or below their neighbour, and paid with half as many width dots again.
   - **Fewer width dots by moving the stroke (`맞춤 점 줄이기`, candidate C24)**: most width dots come from X values that blanks alone cannot make. When a part is drawn and before `done`, run `aa_tool.py canvas tidy --file stage1.json --part hair --out sheet.png`: it writes `sheet.before.png` and `sheet.after.png` and moves strokes by `1d` (a chain of diagonals by up to `2d`) to places that need no dot, never touches eyes, jaw, mouth or locked ink, and saves nothing when a line would get less even. It prints the count before and after; compare both at `1x`, then repeat with `--save`.
   - `[1DOT]` reads repeated `|` `/` `／` `＼` `√` only. `[JOIN]` is a softer hint for places where one stroke hands over to another (§2.4). Curves and eyes still need `canvas zoom` and your eyes.
   - **Only the dots, not the shape (`도트만 맞추기`)**: when a finished AA looks right but its lines jitter, do not redraw it. `aa_tool.py align --aa in.txt --lineart lines.png --width <dots> --keep "15..17:395..645" --clean "17..24:435..620" --out out.txt` slides whole glyph runs by at most `3d` and refuses to change a single glyph. `--keep` the eyes, mouth and ornaments that span two rows (a hairpin `＼／` over `／＼` comes apart otherwise), `--clean` the skin. Compare both at `1x`: an even line is worth it only if the picture is as rich as before. The numbers can rise while the look gets worse: added `:` beside uprights read as dirt, so check that they did not multiply, and let someone who did not draw it choose between the two unlabeled. So far the untouched picture won both such tests (clearly, then slightly), so keep the original unless the aligned one wins.
5. **Start From the Eye's Dot Size**: one two-line eye is about `43d` wide (`32–67d`) and `36d` tall; that sets the picture (about `540d` wide and `32` rows in the diary, usually `500–590d`). Blanks at the start of a row cannot be every width below `54d` (`1 2 4 5 6 7 9 10 12 13 15 17 18 …`), so when the left outline starts in that zone, shift the whole picture right by `33d` (three `　`) before placing the first glyph.
6. **Read before you draw, and stay in the artist's vocabulary (`그리기 전에 규칙부터`)**: a rule that is written down but not looked at gives a different picture every time.
   - Before each part run **`aa_tool.py rules <part> --file stage1.json`** (`eyes`, `jaw`, `mouth`, `hair`, `ear`, `hands`, `body`, `bust`, `ornament`, `tone`) and read all of it. Single words, `[read mark 2 of 5: tulan]`, stand scattered through the text, the last one at its end. **Hand them in: `aa_tool.py rules <part> --file stage1.json --marks 'tulan bemor ...'`**; only that opens the part. A print that was thrown away, cut off by the shell or filtered lacks marks and does not count as read. `canvas set --part <part>` refuses the patch when that was not done, when the rules changed since, or after two hours.
   - `canvas set` also refuses a new cluster that joins two glyphs the artist never put side by side (`resources/diary_pairs.json`, `268` works), such as `｀丶､` or `,.ｨ'´`. Those are generic 2ch habits. Look for the form in `rules`, `parts` or `suggest` first. The artist invents too (`7%` of clusters in any one work are new), so a shape that is really needed passes with `--new 'cluster=>reason'`; tell the user about each one.
   - Never write the canvas JSON by hand or from a helper script, never filter this tool's output, and never search it for the read marks alone: they only prove that the text came through, not that you read it. If the tool is in the way, say so instead of going around it. A canvas carries a seal: once it was changed outside the tool, every command refuses it. Then put the last good copy back, or run `canvas adopt --why 'reason'`, which clears all answers and reviews and names the change in the check list.
   - **After the conversation was summarized, do not trust the copy of this file you still see**: it can be an older version, and details of parts you have not drawn yet are gone. Run `rules <part>` again; it always reads the current file. Keep nothing only in the conversation: framing, eyes, parts and reasons live in the canvas file.

---

## 2. Core Principles: Eye Phase, Authentic Jawlines, Parabolic Bustlines & Omission

### 2.0 Size Decides How Much To Leave Out (`작을수록 생략, 클수록 그대로`)
<!-- part: eyes, jaw, mouth, hair, hands, ornament -->
- **The smaller the picture, the more the viewer's eye has to finish it.** What looks awkward drawn out small can be fine drawn out large, so ask how many rows one eye has before copying a shape from another picture:
  - **Two rows**: suggest. Mouth as two corners with a blank middle, nose as one tick, gaps where the eye joins the line by itself.
  - **Three rows**: still lean on that effect, but some shapes may be closed, such as a mouth `'ー-‐'`.
  - **Four rows or more**: mostly draw what is there. Leaving things out now reads as missing, not as suggested.
- So a rule measured on two-row faces is not a fault on a large one, and a detail that works large is not a model for a small one. `[FACE]` objects to a closed mouth only while one eye is under about `70d` wide (two-row diary eyes are `48d`, three-row ones `80d`).
<!-- /part -->

### 2.1 Eyes First: Size, Place & Vertical Phase (`eyespot` + `frame --spot`)
<!-- part: eyes -->
- **The eyes come first and decide the size (`눈이 크기를 정한다`)**: nothing else can save a picture whose eyes are off, and chin, nose, mouth and hair are all fitted to them. So the size comes from the eyes, never from arms, width or row count that should also fit. If the body then runs out of the canvas, make the canvas larger or crop the body; do not shrink the eyes. No other part is drawn before the eyes are `done` and someone else has passed them.
- **Find the eye spot before anything else (`눈 자리 먼저`)**: scale, move and, last, slightly rotate the picture until both eyes fall where they can be built well; never reuse the framing of an earlier attempt. `aa_tool.py eyespot` lays whole eyes (lash, iris, corner, lower lash) over the picture at many sizes, `eyespot --move N` moves one size up and down, and `frame --spot` puts the picture there (Step 1). Open both sheets and compare the eyes at real size; the numbers only sort. The two eyes may sit on different rows, each with its own lash and iris.
  - **When an eye does not fit, go back to size and height first.** Swapping glyphs in a place that does not fit is not a fix. Only when no size and height helps: another lower row, a somewhat smaller eye, and at last a turn.
  - Read the lid along the **middle** of the dark lash band. Points on its upper edge push every lash too high; the green line on the sheets shows what you read.
  - Start unturned: five works of the artist laid over their sources all sit within `3°` of the original, tilted heads included, with the eyes on different rows. A turn also moves every other line (candidate C16): `aa_tool.py tilt --lineart ... --box hair:... hand:...` shows how much of each part stays on strong strokes.
- **Lay lash pieces along the eyelid line (`아이라인에 맞춰 배치`)**: read the upper eyelid off the **line-art** as 6–10 points, take the angle of each stretch, and choose for each stretch a piece that draws that angle at that height ([vocabulary-and-parts.md §3.1b](references/vocabulary-and-parts.md)), so the horizontal strokes join into one line. Width and height alone are not a fit. Then choose lash weight, room for the iris, and the lower iris one by one (§3.1c). `aa_tool.py lash <strings...> --line "x:y,..." --row <N> --out sheet.png` prints the angles and the mean distance from the lid; confirm on the overlay.
- **Anchor Scale (`배율`) to the Eyes First**: take a size at which one main eye spans **`~42–55d` wide × `2 rows` (`33–36px`)**. A standing picture cropped at the waist then comes out about `500–590d` wide (`32–36 rows`, `W/H ≈ 0.80–1.00`). For three-row eyes (about `80d` wide) `eyespot` has to be told to look there: `--scales low,high,step`. A landscape picture cut at the chest keeps the **eye size**, not these numbers: two separate tries at one came out at `670–680d` × `22–24` rows. Do not enlarge the eyes to reach a width.
- **Sweep Vertical Phase (`dy`) First**: a move of a few dots up or down decides whether the `18px` row split falls between lash and iris on **both** eyes. `eyespot --move N` shows nine heights of one size; also see that the mouth can sit inside one row and the chin closes cleanly on its row.
- **Brows (`눈썹`)** go in as `--part eyes:brow`, after the eyes and before `done eyes`: one short light curve per eye such as `_,..､､､` or `‐-`, following the slope of the lid. The eye check leaves them out. Hidden by the bangs: draw none.
- **Draw all four eye parts (`눈은 네 부분`)**: upper lash + upper iris, lower iris, **outer corner** (`込､` before the left iris, `ﾉ`/`ノ` after the right one) and **lower lash** (`´´` under the iris). Pick the glyphs from the artist's diary set in [vocabulary-and-parts.md §3.1](references/vocabulary-and-parts.md), not from generic lists.
- **What the eye steps cannot measure (`도구가 못 재는 눈`)**: `eyespot` fits two-row eyes, with both eyes visible. For eyes of three rows and more it finds the lid but judges only the iris; judge the lash on the overlay. For one visible eye or a profile there is no spot to find: draw the eye with `--break 'E1=>only one eye shows'` on a canvas framed with `--scale`; with closed or hidden eyes `skip eyes --why`. The jaw then goes on without the eye measurements. Tell the user that these parts were not measured.
- **True Rendered Ink Registration (`ink-box`)**: Measure candidate eye kanji with `aa_tool.py ink-box <tokens...> --ascii` so the upper-eyelash ink (`ink_x`) is wider than the **iris** ink and covers it on both sides, with clean white room around the lashes. The outer corner is not part of the iris: it normally reaches past the lash.
<!-- /part -->

### 2.2 Authentic Bishoujo Jawline Architecture (`2~3단 점진 조임 + 군더더기 없는 예각 마감`)
<!-- part: jaw, mouth -->
- **Three Fatal Jawline Mistakes to Avoid**:
  1. **Never put `_,.` dot/underscore crumbs on the chin tip** (`_,. ＜`, `_,. イ`, `､_,.／`, `｀`～､_,. イ`) — they turn a slender anime chin into a lumpy ladle bottom.
  2. **Never place `＞` isolated mid-cheek with a gap before the chin** — `＞` belongs at the final chin convergence (`＞　-く`, `.＞＜`, `＞.　_／`), or paired with a `＜` on the same row (`＞　 __ 　＜`).
  3. **Never use heavy `ノ` inside a smiling mouth next to a `ノ` cheek line** — it duplicates the cheek stroke and muddies the lower face.
- **Verified Multi-Row Jawline Grammar**:
  1. **Nose Row** (drawn with the mouth, `--part mouth`): Single tiny tick (`'`, `;`, `′`) for the nose, flanked by inward-curving cheek hair (`＼`, `＿彡`, `/`).
  2. **Mouth & Upper-Jaw Row**:
     - Left cheek steps inward with **`込､`** (or **`:)>｡`**).
     - Mouth: only its two corners, light 1–2 ticks, blank between them. A soft smile is **`‘　 ’`**; the marks that stand low (`､ 　 ,`, `丶　　 ,`) look calm or sad. Which one and where: next bullet.
     - Right cheek uses halfwidth **`.ｲ`** (`12d`) or **`ｲ`** (`9d`) / **`′`** (`16d`) — `.ｲ` simultaneously sets the 45° right jaw angle AND drops a vertical stem into the neck/choker line!
  3. **Chin Taper & Crisp Angular Closure (`턱 끝 닫기`)**:
     - **Fit the chin to the finished eyes, by eye (`눈에 맞춰 턱끝 잡기`)**: place it only after both eyes are locked, then judge eyes + chin together at `1x` and move it by a row or a few dots until the face reads right. No chin width or position is fixed. First guess from the artist's own diary (`40` faces): under the midpoint between the eyes, `0.47–0.62x` the outer eye span below the lower eye row (`4–5` rows at `~150d`). It is a starting point, not a pass/fail check; when two placements both look plausible, show both and let the user choose.
     - Step inward via **`)>｡ ... イ`** (when height allows 3 jaw rows) and close the chin apex in one crisp angular unit with **zero bottom crumbs**:
       - **`＞　-く`** (`44d` — classic tilted/front slender chin)
       - **`)>＜`** (`29d`) or **`)>｡ 　＜`** (`52d` — smooth 3/4 rounded cheek into pointed chin)
       - **`.＞＜`** / **`＞＜`** (`32–35d` — compact V-chin; this **is** the chin tip, not the collar)
       - **`＞　 __ 　＜`** (`74d`, inner gap usually `37–48d` — large faces, eye span `>= 130d`): the short `__` is the tip, or leave the gap empty and put `＞＜` on the very next row
       - **`＞.　_／`** (`51d` — tilted 3/4 chin merging directly into choker/collar)
- **Place the mouth after the chin, by proportion (`입은 턱 다음에, 비율로`)**: keep the source face's proportion, not its pixel height. The drawn eyes, nose and chin never sit exactly where the source has them, and "if the eyes or nose change size, the mouth has to move too" (the artist's lecture, vol. 2 no. 723). Order: eyes → chin → nose → mouth.
  - **Height**: measure four heights in the source (bottom of the irises, nose tip, middle of the mouth, chin tip) and give them once: `aa_tool.py face --file stage1.json --eye-l x0,x1,lower_row --eye-r x0,x1,lower_row --src 424,464,509,588`. It prints both places as row and dots down. Without a source it uses the diary: nose `0.29`, mouth `0.57` of the way from the eyes to the chin (`20` faces, middle half `0.21–0.38` and `0.53–0.64`).
  - **Then pick the mark whose ink stands at that height, not just the row (`글자마다 찍히는 높이`)**: `‘` `’` `'` `｀` `´` stand `2–5` dots below the top of the row, `ー` `‐` `-` at `8–9`, `､` `，` `,` at `13–15`. The same row with `､ ,` instead of `‘ ’` is a mouth `11` dots lower. `[FACE]` speaks up when the nose or mouth is more than `5` dots off; do not leave it open.
  - **Nose to mouth stays shorter than mouth to chin** (`0.64x`, `18` of `19` faces no longer than `1.0x`). A long upper lip is the usual reason a mouth looks lost.
  - **Sideways**: centre it on the middle between the two eyes, within `0.04` of the outer eye span, even when the nose points to one side. It does not follow the nose.
  - **Shape**: keep the two corners `0.11–0.25` of the eye span apart and leave the middle blank. On a small face (two-row eyes) a straight line across is seldom pretty (vol. 2 no. 725); from three rows up a closed line such as `'ー-‐'` holds (§2.0); the corners carry the mood (no. 727). **A soft smile is `‘　 ’`**: both ends stand high (the artist chose it over `'ー‐'`, `ー ’` and `､ ,` for one face). `､ ,` sinks and the smile is gone; `， ，` and `’ ’` stay neutral, `＇ ｀` turn down. **`´　｀` looks sulky (`뾰로통한 입`)**: two slanting marks settle the corners. `‘　’` settles nothing, so the eye finishes it as a mouth a little open; for a small parted mouth the artist took it over `´　｀`. An undecided mouth is the prettier one. For a face looking up, one slanted line such as `` `､_ `` may read better: show both. `[FACE]` objects to any closed line on a small face; when the user chose it, `aa_tool.py face --file stage1.json --keep 'why'` puts the reason into the check list until the nose or mouth moves.
  - A mouth that straddles two rows is easier to fit (no. 729). When no place looks right, leave the mouth out (no. 679).
  - After `face`, `canvas set` prints `[FACE]` for every `eyes`, `jaw` and `mouth` patch, and the check list shows both places. Numbers are the first guess, `1x` decides.
<!-- /part -->

### 2.3 Hands, Drills & Other Small Parts: Definite Shape Before Tracing
<!-- part: hands, ornament -->
- Tracing a small part literally yields cage bars (`| | |`) and loose `( )`. Decide the one shape the viewer must read at `1x`, close it, then attach the rest. Unit patterns: [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md).
- **Gesture window first** (heart, ring, V): draw the closed negative space as its own outline, symmetric lobes and a single meeting point, and give it a `clean_zone`. Then run the outer finger line parallel to it at a constant thickness. Draw the other fingers one by one as described next; fold them into one lump only when they are too small for that (candidate C01).
- **Fingers: the source's proportions first, glyphs last (`손가락은 원본 비례가 먼저`)**: in five hands the artist drew from a known source, `64–72%` of the ink lies within 3 dots of the source outline and only `2–6%` strays past 8.
  - Take each finger's width, length and lean from the source. Never widen, shorten or re-pose a finger to suit a glyph pattern: slim fingers can be 11 dots wide and five rows long.
  - Choose the stroke by that finger's real lean: `|`, `/`, `＼`, or `‘,` when it leans a little to the right. Straighten a bend only while the line stays within about 3 dots.
  - Keep fingertips at the heights they have. Close each with a small corner: up `┐` / `┌r` / `｢`, down `┘` / `L`, down-left `〈_／` / `L／`, down-right `＼__〉` / `＼__)` (table in [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md)).
  - Draw a second hand behind the first as a close parallel line instead of dropping it. Let one line run from the little fingertip along the palm to the wrist.
  - **Touching fingers share one solid line (`맞닿은 손가락은 진한 선 하나`)**: between two fingers that touch stands a single line, solid from its first glyph, `￣＼` row under row (`￣￣＼`, `￣￣￣＼`), or `|`, or `／`. Do not give each finger its own edge there, and do not let the line fade in with `-‐''￣`: that leaves loose threads instead of fingers. Close only what faces outwards, the outer side of the hand and the tips; towards the back of the hand and the wrist the lines stay open. Fingers that stand apart have two sides each.
  - When no stroke fits most fingers, the hand is turned too far: stand it upright, as in the source, before placing glyphs.
  - Then measure: `aa_tool.py check --lineart <line-art> --zone "<r0>..<r1>:<x0>..<x1>"`. `[FIT]` is the distance, `[ANGLE]` the share of strokes that cross the source line instead of following it. Being closer than the artist is no goal in itself, so judge the shape at `1x`. For line-art that `frame` did not write, add `--total-rows <N>` when the last rows are empty; otherwise it is scaled wrongly.
- Use a fingertip idiom such as `につ` or `と二` once per hand at most: the artist never stacks it. No perfect rectangles, and no open `r` / `f` as a finger's end (`┌r` closes, a bare `r` does not).
- Enlarging a whole hand slightly is fine when the shape would not fit otherwise; keep its proportions.
<!-- /part -->

### 2.4 Authentic Voluptuous Bustline, Curve Polarity & Hair Simplification
<!-- part: bust -->
- **Three Fatal Bustline & Curve Mistakes to Avoid**:
  1. **Never flatten round underbusts or hair into `45°` straight slashes + `＼＿＿＿` concrete floors (`직선빌런`)**: Building breasts out of `_ -￣` staircases (three rows or more; two overlapping ones are the usual upper swell), straight `／`/`|`/`＼` walls, and `＼＿＿＿＿` flat floors turns soft volume into rigid octagons!
  2. **Never invert curve polarity (`╭` vs `╯`)**: `､丶｀` and `_､ ''｀` are **convex-upward (`╭`, top-left dome/upper swell ONLY)**. Placing `､丶｀` on a lower-right underbust (`╯`, convex-downward) dents the breast inward! For convex-downward lower-right sweeps use **`__,,.､vヽ``**, **`ノ`** or **`／`**.
  3. **Never place bare `[ 　]〕I` in mid-air**: `〕Iｯ｡,,_` starts with a `15px` vertical wall; always lead into it horizontally with **`⌒`** (`⌒〕Iｯ｡,,_ __,,.､vヽ``) or **`√`** (`√ 〕Iｯ｡,,_`), aligned to `0–1d` with the descending side curve (`)>｡`, `八`, `叭`, `＼`).
<!-- /part -->
<!-- part: hair -->
- **Never slice hair or twin-drills into 1-row toothpick debris**: Group hair into 3–5 large masses, each made of a few locks that run on as continuous S-curves (`8–17` closed ends in the whole head, see below), softened at inflections with **`八`**, **`ノ`**, **`′`**, **`√`**, **`_､ ''｀`**. `､丶｀` and `_､ ''｀` bulge upward: upper left only. Sculpt twin-drills (`롤머리`, `테라진 1 #71–76`) as smooth closed spiral loops without rigid 45° polygon corners.
- **Realign hair, do not trace it (`각도 재정립`)**: for each lock mark only the root, `1–3` bend points and the tip on the line-art, run straight strokes between them, and drop the small wobbles. Hair traced literally looks like crumpled paper. Then:
  - Turn at a bend with `八`, not by snapping `|` straight into `／` or `＼`; `‘,` may run on where the lock really leans that way, up to about ten rows (in the diary a third of them stand in runs of `4+`), but keep it out of the lines that carry the mass, since it is faint.
  - Let the two edges of a lock run parallel and **meet in one sharp point**; do not cap the end with a flat or boxed glyph.
  - **No `＞` `＜` as a hair line (`머릿선에 ＞＜ 금지`)**: the artist's word; they belong to the chin. Where the outline juts out, let `／` stand right above `＼` so that the two meet, or turn with `|`, `〈` `〉`, `)`, `}` or `八`. The same holds for the outer corner of a bow, a petal or a sleeve. Wide curves such as `_､＜⌒` stay.
  - **A braid goes by its size (`땋은 머리는 크기대로`)**: count on the source how many rows one lobe takes. **Two rows and more**: no pattern. Draw it like any other hair, by its outline: both edges with their pinches, and the crossing line from the pinch on one side to the next one on the other, each lobe as long as it is there. **About one and a half**: the same, with the lobes made even. **One row and less**: a pattern, one closed unit, the same in every row at one constant step, its foot at the head of the next. Units of the diary: falling right `＼八┐` (`+16d`), `くリ┐` (`+17d`), `┌L]` (`+9d`); upright `}り`, `{り|`, `)}{(`; falling left `厂L/ノ` (`-11d`), `┌L[リ` (`-13d`), `fリ┘` (`-14d`); a chain is `8` in every row. A tapering braid passes through all three. A unit laid over a large braid looks poorer than its plain outline. So does a `)` or `ノ` thrown at the side of every lobe: the sides are slanting lines, so draw their slope. `/ / /` side by side still reads as a rope.
  - **A narrow lock beside a wide blank (candidate C27)**: the two edges of one lock may run close together; the white belongs beside the lock, not in equal shares between all lines. Only when lines of different locks run side by side like a track, stop one and restart it beside the other.
  - **Each lock from its own root (candidate C26)**: where the source shows locks leaving the parting, start each with its own small arch (`／￣＼`, `￣＼`, `へ`), let the arches nest row under row, and end the line of a lock behind at the edge of the lock in front. Single similar lines side by side read as a curtain. An arch that the source does not show is clutter, and under a hat or a hood there is no root to draw.
- **First the line, then the mark (`글자보다 선이 먼저`)**: before a stroke goes down, say which source line it draws and where that line goes in this row, for example "right edge of the braid, 13 dots to the left". Then take the mark that goes there. Asking "what fits at this X" gives marks that stand in the right place and run the wrong way.
  - `done hair` shows up to six numbered places where a stroke goes another way than the source line, curved marks first, and stays shut until each is redrawn or answered: `--line '1=<which source line, where it goes> => <why the stroke stays>'`. A line you straightened or kept in one column on purpose is a good reason. "It looks fine" is none.
  - This is no score. In the artist's own works about a quarter of the strokes leave the source by more than 12 degrees. Do not bend a long line row by row to empty the list.
- **Join different strokes where the diary joins them (`획 이음 자리`)**: when a line changes glyph, the next glyph has a usual X offset (table in [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md)). `aa_tool.py strand "x,row x,row ..." --file stage1.json --out-patch p.json` plans a lock through its bend points with those offsets; it draws the edge only, so add tips and curves by hand. `check` and `canvas set` print `[JOIN]` for handovers `2–4d` away: fix it when the two strokes are one line, skip it when they only happen to be near each other.
- **Close the locks and let them flow (`끝을 닫고 흘려 보내기`)**: a head of only long straight lines looks ruled. In the diary a picture closes `8–17` locks with `八` `人` `乂` `彡` and carries `6–15` gentle curves; `check` prints both counts.
  - Where a lock crosses more than about `24d` in one row, one slash is not enough: use a wide group (`_､ ''｀`, `､丶｀`, `__,,.､vヽ`` to the left, `￣＼`, `⌒)iｯ｡,`, `｀`～､、` to the right). `strand` picks them by itself, and `strand --curve` joins the bend points with one soft curve.
  - A curled end closes like a bowl: `´^''=‐- -‐=''^｀`, small `´^''冖''^｀`, its two ends against the ends of the strokes above.
  - Offsets: [vocabulary-and-parts.md §4](references/vocabulary-and-parts.md), "Where the next gentle curve goes".
- **Let long lines run (`긴 선은 길게`)**: pick the few lines that carry the mass (long hair, sleeves, forearms) and run them straight and parallel over `6–11` rows; do not bend every third row. `check` prints the count of strokes over `4+` rows. Around them:
  - Pack lines on the dark or shadowed side, leave the bright side almost blank, and stagger where lines start and stop.
  - Only the outer edge breaks: after two or three `＼`, a short `|`, `‘,` or `}`, then restart. That gives braids and curls their lumps while the inside stays calm.
  - At the edge of the source picture just stop the lines; do not invent tips.
<!-- /part -->
<!-- part: hair, body, hands -->
- **Halfwidth `ﾉ` joins `／`, not `/` (`ﾉ 다음은 ／`)**: when one line goes on from row to row, do not let `ﾉ` hand over to `/`, nor `/` to `ﾉ`. Put `／` there, at about `-18d` below a `ﾉ` or `+6d` above it. `八` and `/` do join (`-9d`). `[JOIN]` names the place. The rule is about halfwidth `ﾉ` alone, not `ノ`.
- **Steep lines falling right (`오른쪽 아래로 가파른 선`)**: there is no backslash, but the line need not go faint. Repeat **`V/`** or `V∧` at `+6d` to `+7d` per row for an outline (`107` of `268` diary works, about one in three with no tone beside it), or `/,` at about `+5d` for blades and ribbons. **Marks of two strokes have a side stroke (`곁선`)**: turn it inwards when the thing will get a dark tone; for a pretty bare leg or arm it sometimes belongs outside, so that the skin stays clean. Keep `‘,` for light inner lines. For a slope of `5–11d` per row over five rows and more the diary uses `‘,` (a quarter of the marks), `/∧`, `V/`, and blocks of `|` with a `＼` between. **Do not chain `‘i,`**: 44 of 309 works use it at all, mostly once or twice.
<!-- /part -->
<!-- part: hair -->
- **Under a hat**, hair starts in the row right below the brim, not in mid-air; keep that row free for it, since the hat is drawn after the hair, and pick `'crown=none=>the hat covers it'`.
- **Close the crown with an arc**: start the top of the head with `''"ﾟ~￣~ﾟ"''` (or a shorter `''"~~"''`) between the first `／` and `＼` instead of leaving a gap or a flat `￣￣`.
<!-- /part -->
<!-- part: body, bust -->
- **Body outline: whole lines first (`몸 선은 한 줄씩 끝까지`)**: the body has `5–9` long lines (shoulder down the outer arm, inner arm crease, each garment edge, far shoulder, waist). Draw one from end to end, then the next, never row by row.
  - **A curve turns one way**: let the strokes change in order, for example `_､ ''~￣~''～､` → `＼` → `‘i,` → `‘,` → `|` → `/`, and do not go back to an earlier slope inside the same curve. A real S-shape goes back once.
  - **Follow the angle, not only the place**: a stroke can lie on the source line and still cross it. Pick the glyph whose slope matches the line in that row, shift it a few dots if needed, and read `[ANGLE]` in `check --lineart --zone`.
  - **Ornaments stay at source size** and never cut a long line. Draw the line first, then set the ornament beside it.
  - **Folds (`옷 주름`)**: leave out wrinkles that begin and end in the middle of the cloth, but not a fold that shapes the garment. It starts where the outline has a kink (`〈`, `〉`), runs to another edge and stops there (candidate C28). Draw only folds the source shows: an invented one is clutter.
  - Keep the inside of skin white (candidate C19: show a round bust or arm with two parallel bowls and leave the sides nearly open).
<!-- /part -->
<!-- part: bust -->
- **Parabolic Bustline & Cleavage Grammar**:
  1. **Upper Swell & Softened Side Apex**:
     - Upper-left swell: **`､丶｀`** → **`_､ ''｀`** (or `_､＜⌒`) → overlapping **`_ -￣`** → **`／`** → **`/`**.
     - Side apex & turn: soften vertical transitions with **`√`**, **`′`**, **`|`**, **`叭`**, **`八`**, **`)>｡`** rather than abrupt `|` → `＼` corners.
  2. **Parabolic Underbust Closure (`밑가슴 포물선 원호`)**:
     - Close weighty round underbusts with **`__,,.､vヽ``**, **`⌒〕Iｯ｡,,_`**, or both in one row, `⌒〕Iｯ｡,,_ __,,.､vヽ`` (`112d`, one diary work, no. 482), keeping left/right 3/4 height asymmetry and leaving central chest skin open white around the cleavage Y-hint.
<!-- /part -->

### 2.5 Where Things Meet, Ears & Ornaments
<!-- part: body, bust, ornament, ear -->
- **Draw things lying on each other, not a wire frame (`물건이 맞물리는 자리`)**: a picture of long strokes alone looks empty even when every line is right. In the diary about `11` marks in `100` are corners and joints (`[` `]` `┌` `┐` `L` `√` `厂` `八` `/∧`), and never as few as in the line-art this skill used to give (`0–3`). They all stand where one thing meets another. Give each such place its joint:
  - **Every band has two edges and two ends**: collar, hem, strap, cuff, armlet, ribbon. Run both edges parallel, about `11–20d` apart, and close the ends with a corner. A single line is a crease, not a band.
  - **What lies in front stops the line behind it**: the line behind runs up to the front edge and ends there; it neither crosses nor fades out in the air before it.
  - **A strap or an edge that crosses the body**: `][`, `]|`, `] |`, one per row, in one column.
  - **A sleeve, a cuff or a collar that turns**: `┐` or `┘` at the end of the flat line, `√` or `厂` where an upright turns into it.
  - **Ear, earring, choker**: small uprights closed by corners.
  - **An ornament**: all four corners closed, one or two dots of white around it, lying on the hair or the cloth so that it cuts the line under it.
  - Pieces from the diary (works 317, 195, 319), to see how, not to paste:
```text
hairpin 317        hairpin 195          ear and choker 317     two edges of a sleeve 317
 ＼ __┐            ＿｢ﾆ|                :LL　 :|               ] |
＼ L ]=┐           　[ﾆﾆﾆﾆ]             厂[ | :|               ] |
 ＼　 Lへ]          　 〈ﾆ/__｢ﾆ__        ｲ :][ |:ﾉ/             ] |-|
```
  - `[JOINT]` in `check`, `canvas set` and the check list says when a picture has fewer than nearly every diary work. **The number is no goal**: a corner where nothing meets is worse than none. Go back to the source and look for a band drawn as one line.
- **Leaning on one mark (`버릇 글자`)**: `[HABIT]` names a mark used more than twice as much as in almost any diary work. Usually one slope was drawn the same way everywhere; look at those lines again on the source.
<!-- /part -->
<!-- part: ear -->
- **Ear**: simplify to `{:`, `〈⌒‘,` + `＼:_〉`, or `|rう　〉`; never stuff `ぃ` inside. Long elf ears: one closed outline, tip first, no inner detail that breaks it.
<!-- /part -->
<!-- part: ornament, ear -->
- **Ornament (`장식`)**: keep it at source size and attached to what carries it; it never cuts a long line, so draw the line first. When it is too small to read, swap it for one clear sign of the same outline (candidate C17).
- **Hats (`모자`, candidate C21)**: draw them as `--part ornament:hat`, after the hair. A brim is two long shallow curves, so build both from tapering bands: climbing `_ -=ﾆ￣`, falling `￣ﾆ=- _`, the flat stretch as one unbroken `￣` run. The next band starts about `15d` before the upper one ends, with no lone `_` or `＿` standing off its end. Close the two tips with `(`, `{` or `／` `＼`; let the crown rise from the brim as one arc. Hair starts in the row right under the brim, not in mid-air. Leave out twigs and folds that do not read at `1x`.
<!-- /part -->

### 2.6 The Thing Sheet: What The Lines Have To Show (`물건 표`)
<!-- part: things -->
- **Draw things, not lines (`선이 아니라 물건`)**: there is no colour, no grey and one stroke width, and a viewer has to see at `1x` what each thing is and where it ends. Decide that before any glyph, from the colour picture, best right after the jaw. Go over the whole picture once, also its lowest edge. Eyes, nose, mouth and chin have their own steps.
- **`things`: three to six**, the hair among them, that will run into a neighbour unless something is done, or that a viewer knows by their outline alone. Most things need nothing special; list nothing to fill the sheet. For each a `name` of one word, `at` (a point on it, row and dots), and:
  1. `names_it`: up to three ends, corners or straight runs that make a viewer say "that is a ...". Not every bend of the source, only those.
  2. `front_of`, `behind`: the one in front owns the edge they share, the line of the other stops there. Say so when it changes along the way.
  3. `weight`: `plain` (the normal case: one clean outline), `strong` (more strokes side by side) only when an outline alone will not hold it apart, `quiet` (a lighter mark or a broken line) only when it would drown something that matters more; what names the thing stays also then. Dark in the source is no reason for `strong`, pale none for `quiet`. `why`: what goes wrong with `plain`.
  4. `inside`: `blank`, `dots`, `folds` (a few lines in one direction), `repeated unit` or `tone later`; add words when two areas differ.
- **`narrow`: straps, belts, cords, trims**, anything too narrow to hold a blank at this size, at most four. They go wrong most often, because two thin edges look like two more folds. `between`: what lies on its one side and on its other. `job`: `parts` the two, which would run together without it (`strong`); `steps back`, because it lies on one thing or runs past the eyes or the face (`quiet`); `closes` a thing as its rim (`plain`).
- **`leave_out`**: what is dropped altogether, such as things cut by the frame that only colour explains. **`hardest`**: the two things hardest to tell apart, and what will do it.
<!-- /part -->
<!-- part: hair, ear, body, ornament -->
- **Draw what the sheet says (`물건 표대로`)**: the ends and corners that name a thing come first and stay when small bends go. `plain` is one clean outline; `strong` puts one more stroke beside it in every row, unbroken over the whole length; `quiet` is one thin or broken line, never a blank: with its folds or edges gone, a thing turns into an empty patch. Two things that touch or run side by side do not use the same mark in the same lean, or both read as one, such as a strap beside a braid. There is no table from a thing to a glyph: the source line decides the glyph, the sheet only how much of it.
<!-- /part -->

---

## 3. Bitmap-Driven Incremental Workflow (Mandatory Order)

Always execute [scripts/aa_tool.py](scripts/aa_tool.py) (`python` / `py -3`) relative to this skill folder. **Never write a monolithic 35-row Python coordinate generator script**—sculpt and inspect one region at a time on a persistent JSON canvas (`aa_tool.py canvas`)!

In Antigravity a conversation without a project may only `write_file` into its own artifact folder (seen 2026-12-22): keep the canvas, the patches and the exports together there.

### Step 0: Nano Banana 1:1 Structural Line-Art Extraction (`나노바나나 단순화 흑백 선화 추출`)
Get a 1:1 monochrome structural line-art sheet, resized to exact `(source_w, source_h)` and verified by 1:1 overlay. With an image tool that keeps the pose (Nano Banana, the `image-generator` agent of Antigravity), use it. Without one, write the prompt from the four points below and ask the user to run it and send the result back; or let `frame` draw the lines out of the colour picture (Step 1). Do not redraw the line-art yourself.
1. **Exact 1:1 Pixel & Pose Registration** (zero re-posing, re-cropping, or head-leveling).
2. **Pure `#000000` `~2px` Outlines on `#FFFFFF` White** — leave dark parts (beret, gloves, choker, black bows, corset, dark hair) **unfilled white inside**.
3. **Omit Fake Non-Structural Edges** — forbid hair highlight bands, cel-shading boundaries, cheek blush, soft cloth wrinkles, and background scenery.
4. **Clear Key Negative Spaces** — remove clutter inside primary windows (e.g., necklace chains behind a hand-heart opening) and drop stray 1px flyaway hair threads.

### Step 1: Eye Spot (`eyespot`) & Framing (`frame`)
Enlarge each eye of the picture with a pixel grid and read off, left to right: the upper lid along the middle of the lash band (6–10 points) and the iris (left edge, lowest point, right edge). Then:
```bash
python "<skill_dir>/scripts/aa_tool.py" eyespot --image "<picture>" --lid-l "x:y,x:y,..." --iris-l "x:y,x:y,x:y" --lid-r "x:y,..." --iris-r "x:y,..." --save "<scratch>/spots.json" --out "<scratch>/sizes.png"
python "<skill_dir>/scripts/aa_tool.py" eyespot --move <N> --save "<scratch>/spots.json" --out "<scratch>/moves.png"
python "<skill_dir>/scripts/aa_tool.py" frame --spot "<scratch>/spots.json" --take <N> --why "<what you saw>" [--eye-row <R>] [--lineart "<line-art>"] --dx <DX> --cols <W> --rows <H> --out-dir "<scratch>/framed" --file "<scratch>/stage1.json"
```
- **Open `sizes.png`, then move two or three promising sizes and open those sheets too.** For each place `eyespot` prints how far the lash lies from the lid, how far the iris ends below or above the drawn one, and how wide both eyes are together (a median of `149d` in the diary). `[EDGE]` means the best size lies at the end of the range: go on in that direction. Unturned first; `--turns=-6,-3` only when nothing fits.
- `frame --spot` refuses a place whose size was never moved up and down, and a search over fewer than five sizes. A canvas framed with plain `--scale` refuses eyes (`E1`).
- `frame` writes `color.png`, `lineart.png` and `grid.png` with **two pixels per dot** (halve an X that you read off the picture; `grid.png` has dots and rows written on it), starts the canvas on them, and prints where the eyes now lie. Use those rows, not the ones on the `eyespot` sheets; `--eye-row` moves the lash row. **Without line-art it draws one out of the colour picture**, so Step 0 can be skipped when no image tool is at hand; look at the result before trusting it. Use `--dx` to choose which part of the picture the canvas shows; keep the leftmost outline at `33d` or more.
- **Look at `[SIZE]`**: `frame` prints how much of the canvas width both eyes take and how many rows stand against them. Two-row eyes on a canvas of `70` rows gave a picture that was `70%` blank (a pale diary work: `37%`). When it speaks up, crop the body, or decide now what fills the wide places, and tell the user (candidate C25). The eyes stay as they are.
- For looking only: `phase` (row splits at several `--dy`), `grid` (trace grid), `trace` (ink vectors per row), all with `--eye-box "<x,y,w,h>" --eye-row 12`. Their coordinates do **not** match a canvas made by `frame`.

### Step 1b: Measure Areas & Look Up The Artist's Own Parts (`region`, `parts`)
```bash
python "<skill_dir>/scripts/aa_tool.py" region --image "<scratch>/framed/color.png" --rows <H> --seeds "<x,y;x,y>" --out "<scratch>/region.png"
python "<skill_dir>/scripts/aa_tool.py" parts --eye-l <x0,x1,lower_row> --eye-r <x0,x1,lower_row> --rows 1..5 --zone le,mid,re --sheet "<scratch>/faces_like.png"
```
- **After `frame`, give every command the pictures it wrote** (`framed/color.png`, `framed/lineart.png`) with `--rows <H>`, the row count of the canvas, and no `--eye-box` or `--dy`: they are framed already. The original picture with `--eye-box` gives other coordinates. This holds for `region`, `suggest --lineart` and `check --lineart`.
- `region` prints, per row, the X span of one flat-coloured area (skin, hair, cloth) in canvas dots, so cheek, jaw and hair borders are read off instead of guessed. Open the overlay first: gradients and blush can cut the area short.
- `parts` shows what the artist's own finished faces (`71` diary faces) put at each row beside and below the eyes, and renders the four most similar ones. Use it once both eyes are placed, to widen the choice of clusters for cheeks, bangs and collar. It only proposes candidates: **never paste a found face**, and §2.2 decides jaw and chin.

### Step 2: The Canvas, `canvas show` / `lock` / `audit` Guardrails & Gates A–D
`frame --file` has started `stage1.json` (`canvas init` is only for a picture without a face); inspect the entire 36-row state in 40 lines via **`aa_tool.py canvas show`** (never partially read raw JSON or overwrite an existing canvas from a monolithic Python script!), **hard-lock what the user has approved** via **`aa_tool.py canvas lock --zones "<r0>..<r1>:<x0>..<x1>" [--from-aa approved.txt]`** (this pins the approved *rendered* positions, so editing a neighbour cannot nudge locked ink by even `1d`), audit sub-pixel stroke joins against the line-art via **`aa_tool.py canvas audit`** (catching `2–4px` ViT vision blind spots without drifting off the silhouette), and sculpt region-by-region via `rules <part>` → `canvas set --part <part>` + **`3x`/`2x` `canvas zoom` AND standalone `1x` White Paper inspection**:
- **Steps nobody can skip (`건너뛸 수 없는 순서`)**: eyes, jaw, hair, bustline and hands have numbered rules in `resources/steps.json`, the last four also a list of forms.
  - **Eyes**: `eyespot` → `frame --spot` → `rules eyes`, `--marks` → `canvas set --part eyes` (both eyes in one patch) → `face --eye-l --eye-r` → `done eyes` → `review eyes`. Refused when the lash leaves the lid by more than about `4d` or the iris ends more than `5d` off the drawn one. Then go back to size and height; `--break` with a reason is the last way out. **The jaw stays shut until the review**: the user's word counts (`--by`), or a reviewer who did not draw it.
  - Jaw, hair, bustline and hands, each in this order:
  1. `rules jaw --file stage1.json --sheet forms.png`: read the numbers, **open the sheet** (diary pieces at real size), then hand in the read marks: `rules jaw --file stage1.json --marks '...'`.
  2. `pick jaw --file stage1.json 'chin=4=>why' 'left=1=>why' 'right=2=>why'`: choose before drawing, and say what the source line does there and why the other forms do not fit; a bare number is refused, and the reason goes into the check list. Outside the list: `'chin=<shape>=>reason'`; not visible in the picture: `'under=none=>reason'`.
  3. `canvas set --part jaw`: the whole part in one patch. Refused when a chosen form is missing or a numbered rule is broken.
  4. `done jaw`: the first call makes a picture to look at and asks; the second takes `--answer 'J8=R17 ＞　 __ 　＜ => what you see'`. The shape must stand in that row. Shapes with `'` or a backtick: answers one per line in a UTF-8 file, `--from <file>` (also for `review`).
  5. `review jaw --by ...`: the first call draws the picture and asks, the second takes `--verdict 'J9=fix R17 ＜ => what to change'`. Tell the reviewer the full path of `aa_tool.py`, the canvas and the framed pictures. By someone who did not draw it (agent `aa-reviewer`, which the Claude Code plugin calls `aa-craft:aa-reviewer`; another chat; a person). Never review your own part.
  - The next part stays shut until `done`, and shuts again when a reviewer says `fix`: the jaw waits for the eyes, mouth, hair and ear wait for the jaw, ornament and body wait for the hair, hands wait for the bustline. Hair is one part with layers (`hair:crown`, `hair:bangs`, `hair:side`, `hair:long`), but the checks look at all of it, so the first patch holds the whole hair, `--part hair`. Plan the edges with `strand --out-patch`, add crown and tips to the same file, and look at it with `canvas zoom --try`. Later corrections go layer by layer: `--part hair:bangs` with only the new strokes takes over those they lie on; a second `--part hair` patch replaces everything unlayered in the rows it names. `steps` shows where you are; `skip bust --why` is for a picture without one (a slender body or clothes that hide it: do not invent a bustline), `skip hands --why` for one without hands. Both hands go into one patch; `done hands` also prints how far they lie from the line-art.
  - Breaking a rule (`--break`), drawing out of order (`--early`) and skipping all need a reason. `canvas export` writes them into `<name>.check.md`. **Hand that check list over with the AA.** It covers eyes, jaw, hair, bustline and hands, and measures where the nose and mouth sit, so `통과` never means the whole picture is good. While it says `미완성`, tell the user the AA is not finished and what is missing.
  - Never edit the canvas `.json` by hand to get past a refusal.
- **One part at a time (`부위마다 따로`)**: a patch replaces only what its own part drew in the rows it names. It refuses to land on another part's ink; move yours, or `canvas clear --part hair:bangs` / `--zone` first.
- **See it on the source (`원본에 겹쳐 보기`)**: `canvas zoom --rows r0,r1 --x x0,x1 --base color|lineart` shows source under AA, AA alone, and `1x` side by side. Unsure between two shapes? `--try variants.json` (`{"name": {"15": [[x, "tok"], ...]}}`) draws them below each other without saving: choose at `1x`. A patch file (`{"rows": ...}`) works too: with `--part` it shows the patch in place of what that part has now, so look at a whole patch on the source before `canvas set`.
- **Seldom needed**: `fit-curve` (one long curve over several rows), `pad` (blanks for one width), `line` (diary pieces for a long source line; a picture rebuilt with it looked worse than the hand-placed one, so take single places from it at most).
- **Gate A — Face & Jawline (`3x` zoom + `canvas lock`)**: Both 2-line eyes (all four parts of §2.1, lash wider than the iris) with their brows, progressive angular jawline (`込､ ... ｲ` → `＼)>｡　 _／` / `＞　-く` with zero `_,.` chin crumbs), then nose and light 2-tick mouth, then show the face to the user. Parts already protect each other's strokes; run `canvas lock` only on what the user has approved, since it also shuts the blanks between the strokes (bangs, a moved mouth, a reviewer's `fix`). `canvas lock --clear` opens all locks.
- **Gate B — Crown, Horns/Headwear & Long-Strand Hair/Drills (`2x` zoom + `canvas audit`)**: Fit 3–5 large hair masses of unbroken multi-row strands and clean closed spiral twin-drills aligned by measured row steps (straight runs `<= 2px` off-path, zero `|` zig-zags, zero 1-row toothpick debris). Bend points first (§2.4), then `strand`, then tips; walk the `[JOIN]` hints and look at the hair alone at `1x`.
- **Gate C — Body, Parabolic Bustline/Cleavage, Sleeves & Waist, then Hands (`2x` zoom + `1x` White Paper alone)**: Sculpt the long body lines, cleavage Y-hint with open negative space, convex-upward upper swells (`､丶｀` / `_､ ''｀` / overlapping `_ -￣`), softened side turns (`√`, `′`, `八`, `)>｡`), and parabolic underbust arcs (`⌒〕Iｯ｡,,_ __,,.､vヽ`` — never flat `＼＿＿＿＿` floors, never inverted `､丶｀` on bottom-right), then the gesture window and the fingers (§2.3), then verify the **standalone White Paper PNG** (`canvas export --out-white`, no trace overlay) and get the user's Stage 1 approval before adding tones!
- **Gate D — Closing Sweep (`마무리 훑기`)**: before showing anything, walk the outline once, right edge first, and close broken strokes, missing parts and (Stage 2) unfilled tone; then delete leftover specks. `aa_tool.py check` lists rows that end `45d+` short of both neighbours as `[EDGE]` hints: open each one and either close it or leave it on purpose. Most of the artist's own corrections are of this kind. Also compare the render with the one before each patch (candidate C14): a row patch can silently drop a neighbouring stroke, and `check` does not see it.

### Step 3: Stage 2 — Tone That Tells Objects Apart (`2차 톤: 물건 가르기`)
<!-- part: tone -->
- **Tone says which object this is, not how bright it is (`구분 > 명암`)**: copying the light and dark of the picture gives a grey blur, because an AA has only a few textures and no gradient between them. One object keeps one tone from edge to edge, also where the source shines. Shape comes before tone: a stroke or a small ornament is never given up for a fill.
- **Shading is the exception (`shade`)**: only where a voluptuous body is shown on purpose. Then a few faint dots mark the spine, a shoulder blade or the underside of a curve, as a line weaker than a line. Never on a face.
- **Tone is half of the finished look**: `269` of `309` diary works carry it, and without it a body loses its weight. So hand the line-art over with one line that says which areas would get which tone, and ask whether to go on. Do not leave the user with the impression that line-art is the end.
- **Only after the user has approved the line-art.** Copy `stage1.json` to `stage2.json`, then give the first patch `--part tone:<object> --approved '<what the user said>'` (`--part tone --approved` in short); without it `canvas set` refuses every fill. The words go into the check list, so never write an approval that was not given. Eyes, jaw and mouth are locked from that patch on.
- **Order**: `rules tone` → `pick tone` → `gaps` → `fill` → `canvas set --part tone:<object>` → `done tone` → `review tone`.
  1. **List the objects first**, with short names, also the ones that stay blank: `pick tone --file stage2.json 'coat=ﾆ=>why' 'hair=i:=>why' 'face=blank=>why'`. **Decide by colour first**: dark hair and dark clothes get a fill, light ones stay blank or take the thinnest dots where they must come apart from a neighbour; face, bare skin, narrow trims and small ornaments always stay blank. Use at least two tone textures so neighbouring areas separate.
  2. **Dots are enough for most things**: `::::` (also `.:.:`), `.: .:`, `: : :`, `. . .`. Even a dark blue cloth reads well as `::::`. **`i:` belongs to black hair and other things that are really black**: from `i:` on a tone stands so far from its neighbours that nothing leads over to it.
  3. **Black on black (`검은 것끼리 겹칠 때`)**: give one the `=` family (`ﾆﾆ`, `ニニ`) and the other `i:`, so black hair on a black coat, gloves on a suit or a coat over dark clothes come apart at once. In the diary the two meet side by side in `11` works, and in `88` of `89` places a line stands between them.
  4. **Two objects that touch never share a tone, and a line stands between them.** A change of tone alone is no border. `ﾆ=-` ends are faint: close such a cloth with `＼`, `/`, `V/`, `/∧`, `|`.
  5. **Find the places**: `aa_tool.py gaps --file stage2.json` lists every space between the lines with its middle `x`, its width and the colour of the source there. Go through it with the picture beside you, object by object, also the folds and strands: a space forgotten inside a dark object shines out. Where an object has no line on one side, close its outline first (`body`, `ornament`), or its tone breaks off in the air.
  6. **The tone reaches the line**: `aa_tool.py fill --file stage2.json --object coat --at '5..9:330,400;10:350' --out patch.json` cuts each stretch to the dot, places the leftover dots as the diary does: first inside the tone (`i` → `ｉ` for one dot), then with one halfwidth blank at the right end, and it names every gap that still does not come out even. There `|` and `l` trade places or the stroke beside it gives way by `1d`: look at those lines at `1x`. The artist does the same instead of leaving a blank at both ends: `.: .:` runs from stroke to stroke where the gap is `11n` or `11n+6` dots wide. A row left blank tears a hole into the object.
- **Look at `1x` and count the objects you can tell apart** without the source. If one falls into two or two run together, change the tone of one, never the shape. Then run `aa_tool.py check --lineart ...` to verify `0` hard errors and nothing new against the approved line-art.
<!-- /part -->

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
