# AA Vocabulary, Dot Metrics & Part Construction Guide

All widths below are exact pixel/dot advance widths at `16px` (`12pt`, line-height `18px`), verified identical (`0.0` dot difference) between **`MS PGothic`** and **`HeadKasen`**.

---

## 1. Fundamental Dot Widths & Micro-Adjustment Formulas

### 1.1 Base Spacing & Vertical Atoms
| Glyph | Unicode | Width (dots) | Usage & Alignment Role |
| :--- | :---: | :---: | :--- |
| `　` (Fullwidth space) | `U+3000` | **11** | Primary blank unit (`U`-off safe) |
| ` ` (Halfwidth space) | `U+0020` | **5** | Secondary blank unit (**never** repeat `  ` consecutively) |
| `.` `,` `:` `;` `'` | ASCII | **3** | Micro-adjuster (`+3d`), tone dot; avoid littering stray `...` |
| `i` `l` | ASCII | **3** | `i:i:` tone atom (`i`); `l` eases `|` by 1d with top/bottom margin |
| `|` `!` `ｉ` (Fullwidth) | `U+007C` / `U+FF49` | **4** | Standard vertical line `|`; swap `i`(3) → `ｉ`(4) for **exact +1d** or `/`→`ｉ`→`|` curve transition! |
| `{` `}` | ASCII | **4** | Crisp narrow vertical/curve closure (do not stack `{{{` alone without `|` straightening) |
| `(` `)` `[` `]` `_` | ASCII | **5** | Soft 1-row inward curve `)`, narrow bracket `[` `]`, low horizontal `_` |
| `r` | ASCII | **6** | Left curve starter (`r㍉`, `r⌒`); **never** leave `r` or `f` open as a fingertip |
| `` ` `` `^` `~` `｣` `｡` | Mixed | **7** | Curve connectors |
| `/` `"` `´` `¨` `-` `‐` `=` `<` `>` `〈` `〉` `〔` `〕` `「` `」` `‘` `’` `ﾉ` `ﾘ` `ﾋ` `v` `o` | Mixed | **8** | Standard steep up-right `/` (`-8d/row`), symbols, halfwidth kana |
| `L` `ｿ` `ｲ` | Mixed | **9** | Sharp corner `L`, pupil/hair strokes |
| `ﾆ` `ﾊ` `V` `ぅ` `ﾂ` `Ｙ` (Fullwidth) | Mixed | **10** | Halfwidth tone `ﾆ` (`10d`), `V` (`V/` = `18d`), fullwidth `Ｙ` (`10d` in both fonts, safe replacement for mismatched ASCII `Y`!) |
| `ノ` `ミ` `う` | Fullwidth | **11** | **Exact 11d** (same width as `　`!), `‘,` (`8+3=11d`), `/,` (`8+3=11d`) |
| `り` | Fullwidth | **12** | Lower pupil / soft curve |
| `ソ` | Fullwidth | **13** | Medium up-right curve |
| `ツ` | Fullwidth | **14** | Bright pupil (`乂ツ`), `‘i,` (`8+3+3=14d`) |
| `ニ` `そ` | Fullwidth | **15** | Fullwidth katakana tone `ニ` (`15d`, **exact +5d** over `ﾆ` `10d`!) |
| `／` `＼` `￣` `＿` `―` `…` `冖` `宀` `八` `人` `乂` `∧` `∨` `⌒` `彡` `㍉` `二` `′` `丶` `丿` `√` | Fullwidth | **16** | Fullwidth structural strokes (`√` = steep `-4d/row` straight edge!) |

### 1.2 Exact `U`-Off Shift-JIS Dot-Adjustment Table (`　` `11d` + ` ` `5d` + `.` `3d`)
Never place two halfwidth spaces (`  `) together and never use Unicode thin spaces.
- **Left margin (`테라진 3 #3–6`)**: a row starts with `　` or with a single `.` at column 0, never with a halfwidth space. That reaches these widths: `3d` = `.` | `8d` = `. ` | `11d` = `　` | `14d` = `.　` | `16d` = `　 ` | `19d` = `.　 ` | `22d` = `　　` | `24d` = `. 　 ` | `25d` = `.　　` | `27d` = `　　 ` | `30d` = `.　　 ` | `32d` = `　 　 ` | `33d` = `　　　` | `35d` = `.　 　 ` | `36d` = `.　　　` | `38d` = `　　　 `. The widths between them (`12 13 15 17 18 20 21 23 26 28 29 31 34 37 …`) do not exist: be `1d` off, swap `|`↔`l` or `i`↔`ｉ`, or shift the whole picture right by `33d`. `aa_tool.py pad --dots N` prints the choices for one width.
- **Interior Dot Adjustment, Row Steps & Clean Zones**:
  - `.` (`3d`) tucked directly adjacent to a stroke, or at column 0 (`". 　"`), IS standard Shift-JIS dot adjustment (`#420`, `#473`, `#474`, `#482`); banning it forces `±2–4d` coordinate warping. It hides against baseline-touching strokes (`./`, `.／`, `.√`, `＼.`). Before `|` and `l` the diary writes `:` instead (`89%`, `87%`); `:` is also `3d` and melts into the upright. `.＼` / `.‘i,` are legal (masterworks put a dot before `~9%` of indented `＼`) but show as a speck, so take a `±1d` offset first.
  - Reserve `clean_zones` strictly for open facial skin around nose/mouth ticks; **forbid** bare leading halfwidth space `' '` at column 0, floating mid-air `.` (`[ 　]\.[ 　]`), and interior double periods (`..` / `.　.`).
  - **Row steps for straight runs** (median same-token step in 3+ row runs of published works; 10th–90th percentile in brackets): `|`/`l` `0d`, `√` `-4d`, `‘,` `+6d` [5–7], `V/` `+6d` [5–8], `/` `-8d` [7–9], `‘i,` `+8d` [5–10], `` `､ `` `+11d` [9–12], `＼` `+17d` [16–18], `／` `-18d` [17–19].
  - Do not derive steps from a glyph's own ink width (`＼` ink is `~12px` wide): ink stops short of the row edge, and the stroke keeps travelling through that blank strip.
<!-- part: tone -->
- **Inside Tones (`1d` Micro-Shifts)**: always in this order (`ｉ → 반각 공백 → 획 1도트`): **1.** change the tone itself (`i` → `ｉ`, `ﾆ` → `ニ`, one more `:`); **2.** if that does not come out, **one halfwidth blank ` ` (`5d`)**, at the right end first, at both ends next, inside only in loose dot tones like `.:.:`; **3.** only then let the stroke beside it give way by `1d`. Never two halfwidth blanks side by side, never one at the start of a row. `aa_tool.py fill` works in this order.
  - **`:.:.` tone**: Break uniform `:.:.` by inserting ` ` (`5d`) or extra `.` (`3d`) inside the tone (`: . : . :`, replacing `:` `3d` → ` ` `5d` = **`+2d`**; replacing `:.` `6d` → ` ` `5d` = **`-1d`**!).
  - **`i:i:` tone (`전각 ｉ로 1도트 맞추기`)**: swap one halfwidth `i` (`3d`) for the fullwidth **`ｉ` (`4d`)**: **exactly `+1d`**, and nobody sees it (`테라진 2 #978`). So this tone fits a gap of any width. Divide the gap by three; what is left over decides (`309` diary works):

    | Left over | Do | Diary |
    |---|---|---|
    | `0d` | `:i:i:i` as it is | |
    | `1d` | one `ｉ`, among the last three marks: `:i:i:ｉ:` | `234` places, a blank instead in `14` |
    | `2d` | one blank on the right `:i:i: \|`, or two `ｉ` where it must touch | `313` and `75` places |

    Along a straight edge repeat the same make-up in every row (`:ｉ:ｉ:i|` five rows running), so the texture stands still and only the line is seen.
  - **`.: .:` tone**: `.: ` is `11d`, exactly one `　`, so it takes the place of blanks one for one. A small remainder goes to the right end, a large one is spread as single `. ` over the stretch (`fill` does it), since `.:.:.:.` at one end looks like a stain: `.: .:|`, `.: .: |`, `.: .: .|`, `.: .:.:|`.
  - **A line that hardly leans, inside a tone** (candidate C41): move `l` by one whole `:` in every row, `-3d` or `+3d`; the tone gives and takes the mark, and no row needs a width dot. Without tone take `√` or two blocks.
  - **`::::` tone**: `2d` left over → one blank on the right (ten times as often as on the left, at the outline too); `1d` left over → a blank on both sides (`221` places).
  - **`ﾆニ` tone**: swap one `ﾆ` (`10d`) for **`ニ` (`15d`)**: `+5d`. With `3d` left over close the right end with one `:` (`ﾆﾆﾆ:|`, `187` of `1,416` places); with any other remainder move a neighbouring stroke by `1d`. `二` (`16d`, `+1d`) is legal but almost never used (`6` places).
  - **Golden 11-dot vertical pillar**: `ｉ|i` (`4+4+3 = 11d`) or `i|!` (`3+4+4 = 11d`) matches `　` (`11d`) 1:1 across rows.
<!-- /part -->

<!-- part: line -->
### 1.3 Which Group For Which Slope (`한 줄에 몇 도트 가는 선인가`)
Measured in `300` works of the diary where the same group stands row under row, and checked against a public collection of diagonals from `1` to `75` dots. **A group has one step of its own.** Repeated at another slope it makes stairs, even when every piece lies on the source line. `aa_tool.py strand "x,row x,row" --part <part>` reads the slope and lists the groups; the data is `resources/diary_slopes.json`.

| Dots per row | Down to the left | Down to the right |
| :---: | :--- | :--- |
| `0–2` | `\|` `l` `ｉ` `{` `[` `〔` `][` `i\|` in one column | `\|` `l` `ｉ` `}` `]` `〕` `][` `i\|` in one column |
| `3–4` | `√` `_〕` | `/,` `〔_` |
| `5–6` | `_￣` | `V/` (dark edge) `/,` `￣_` `‘,` (faint) |
| `7–9` | `/` `_｀` | `/∧` `V/` `￣_` `‘i,` (not in chains) |
| `10–14` | `_-` `` ､` `` | `-_` `` `､ `` (faint) |
| `15–16` | `_-￣` | `￣-_` |
| `17–19` | `／` `_-￣` | `＼` `￣-_` |
| `20–25` | `_ -￣` | `)>｡` `⌒>｡` |
| `26–32` | `_､ ''｀` `_､‐^` | `´'＜` |
| `31–40` | `_､＜⌒` `＜⌒` `､丶｀` `_ -=ﾆ￣` | `⌒＞` `⌒)iｯ｡,` `⌒〕iト` `￣ﾆ=- _` |
| `41–46` | `_ -=ﾆ￣` | `` ｀`～､、 `` `￣ﾆ=- _` `~''～ ,,` |
| `49–60` | `_ 　-=ﾆ￣` `_　　-=ﾆ￣` | `￣ﾆ=-　 _` `´"''～　,,` `~^''～　,,` |
| over `60` | `_　 -=ﾆ￣` (`63d`) `_　-=ﾆ￣￣` (`74d`) `_ -=ﾆ￣￣￣` (`84d`) `＿＿_ -=ﾆ￣￣` (`100d`) | `￣￣ﾆ=- _` (`68d`) `￣￣ﾆ=-　_` (`74d`) `￣￣￣ﾆ=-　_` (`90d`) |

- **A long shallow line takes one group from this table per row, and the rows overlap by about `12d` (`띠는 12도트 겹치기`)**: the upper `_` starts before the lower `￣` ends. `[LAP]`: slide, do not swap.
- `_､ ''｀` `_､＜⌒` `､丶｀` and `⌒＞` `⌒〕iト` `)>｡` bulge upwards, so they never close a bottom; `_ -=ﾆ￣` and `￣ﾆ=- _` are straight and swell in the middle: ribbons, limbs, hems.
- **`20–36d` a row to the right** has no group of its own that goes on for long. The diary draws two blocks: `＼` rows where the line is steep, one stretch of `｀`～､、` / `￣ﾆ=- _` / `￣-_` where it is shallow. `￣＼` is not a slope but the one bend from flat to steep (`451` of `571` stand at the head of the line).
- Hardly used (under `8` works): `__ア` `.ｨi「⌒` `_ -ﾆ￣` `⌒)ｈ､`. Take one only when nothing else of that slope fits.
- **Faint, down to the left at `3–6d` a row**: `_` and `｀` in turns, one mark per row, between two solid ends (`옅은 선`).
- **Not a line when repeated**: `_／`, `／￣`, `￣￣-_`, `￣-＿`, `￣＼`. One of `309` works does it. Row under row it is a staircase.
<!-- /part -->

### 1.4 Encyclopedia Trap Filter ("대각선 모음집에 있어도 쓰면 안 되는 파츠")
Reference collections list every theoretically alignable character from `1dot` to `75dot`, **most of which ruin modern line-art AA if used indiscriminately**:
1. **Hiragana / High-Ego Katakana (`た`, `ャ`, `や`, `仏`, `寸L`, `ﾔ`, `ｬ`, `ﾏ`, `ﾑ`, `_ｱ`, `_ｧ`, `__ア`, `∠`)**: Read as literal text characters rather than strokes (`0–3` uses in portfolio). Never use as generic contour lines.
2. **Roman Numerals (`ⅰ`–`ⅷ`, `Ⅳ`, `Ⅵ`, `Ⅶ`, `Ⅷ`)**: Heavy serifs blotch line weight and render inconsistently across fonts (`0` uses for lowercase). Use `i|`, `|`, `/,` instead.
3. **Jagged Double-Brackets & Square Hooks (`_」「`, `_｣｢`, `｢i，`, `~'マ[__`, `~'≪[__`, `｀ ≪[__`, `,《`, `_《`, `》_`, `≪⌒`, `⌒≫`)**: Produce noisy mechanical teeth that clash with clean strokes (`0–2` uses).
4. **Dated Bubble / Heavy-Quote Ornamentals (`,.｡o:Sﾟ⌒`, `⌒うぅo｡`, `⌒≧s｡`, `｡o≦⌒`, `⌒”“ ｰ-　..,,_`, `_,,..　-‐ '' ”⌒`)**: Noisy shojo-bubble clutter (`0–4` uses); replace with `_ -=ﾆ￣`, `_､＜⌒`, or `´"''～　,,`.
5. **Wide-Gapped Floating Dot-Lines (`_　-　￣`, `￣　-　_`, `,,　　''^~`, single-dot `ﾟ`/`｡` chains)**: Internal whitespace breaks closure (`사방 폐쇄 실패`) so the outline vanishes. Two exceptions: the faint line `′ _ ｀ _ ｀` between two solid ends on a soft edge (SKILL.md §2.4), and a line of beads (§4.1).

---

## 2. Lines, Curves, Angles & Forbidden Habits

### 2.1 Recommended Slope & Curve Formulas
<!-- part: bust -->
- **Gentle low-angle & parabolic volume curves**:
  - Up-right upper swell: **`､丶｀`** (`31d`), **`_､ ''｀`** (`31d`), **`_ -￣`** (`34d`), **`_ -=ﾆ￣`** (`52d`), **`_､＜⌒`** (`44d`, use once with `⌒`, never stack `_､＜` twice).
  - Parabolic underbust / rounded bottom closure:
    - Close weighty round bottom curves with **`__,,.､vヽ``**, **`⌒〕Iｯ｡,,_`** (`54d`), or both in one row (`112d`, one diary work, no. 482) — **always** precede `〕I` horizontally with `⌒` or `√` (never bare `[ 　]〕I` in mid-air), **never** flatten a round underbust into `＼＿＿＿＿` concrete floors (`직선빌런` octagon breasts), and **never** use convex-upward `､丶｀` (`╭`) upside-down on a convex-downward lower-right underbust (`╯`, where `__,,.､vヽ`` / `ノ` / `／` belong)!
  - Vary the slope row by row on the way up the outer side (`／` → `ノ` → `/` → `)` or `|`); two or more equal `／` ending in a `|` wall is what makes the octagon.
  - Side-apex curve softeners: **`√`** (`16d`, `-4d/row`), **`′`** (`16d`), **`叭`** (`16d`), **`八`** (`16d`), **`人`** (`16d`), **`)>｡`** (`20d`).
<!-- /part -->
<!-- part: line -->
- **Other small arcs** (the main ones: `얕은 호와 그릇`): `''^~￣` (`36d`) for brows, hems and folds; `｀^''冖''^´` (`58d`), `´^''冖冖''^｀` (`74d`), `/( _-‐…‐-ミ` (ahoge), `｀¨´` (`24d`, compact bottom closure).
<!-- /part -->
<!-- part: tone -->
- **Dark-tone diagonal border `V/`**: Soft strokes (`‘,`, `'，`) vanish next to dense `:i:i:` or `ﾆニ` tones; border dense tones with crisp **`V/`** (multi-row only; for a single isolated row use `‘i,` instead of lone `V/`).
<!-- /part -->

### 2.2 Strictly Forbidden Glyphs & Beginner Traps
- **Never chain `ヽ` for diagonals**: `ヽ` repeated across rows breaks into dotted confetti. Use `＼`, `丶`, `‘,`, or `‘i,`; reserve `ヽ` strictly for `⌒ヽ` rounded tips.
- **No lone `V` or `∨` on an outer curve**: it stands out darkly like a stray letter. (Inside a picture the artist does use a single `V` now and then, in a quarter of the works.) On the outline replace with `‘,`, `〉`, `)`, or `ノ`.
- **Avoid beginner trap glyphs `ｨ`, `厶`, `ﾄ`, `ぃ`, `ゝ`, lone `'` for line drawing**: `ﾄ` pokes out a stray horizontal bar; `ぃ`/`ゝ`/`ヽ` are not line connectors; lone `'` looks like dirt and ruins nearby tone shading.
- **Avoid high-ego standalone katakana/kanji (`ﾔ`, `キ`, `ﾘ`, `《`, `マ`, `寸ﾑマ厶`, `ア`)** unless tightly fused in specialized props.
- **Never mix dot-lines, kanji-lines, and straight bars in one messy span** (e.g., `_,,,,,,,､--―''''''"ﾞﾞ＾`, `／ヽ---‐‐‐==￢`, `_､＜` directly above `¨´`, `^'T''─-`).
- **Mismatched cross-font glyphs**: Never use `T`, `Y`, `y`, `ｷ`, `ｼ`, `ﾜ`, `∥`, or `ⓐ`–`ⓩ`.

### 2.3 Where The Next Stroke Goes (`이음 자리 표`)
<!-- part: line -->
- **Where the next stroke goes** (`268` diary works; X of the lower glyph minus X of the upper one):

  | upper | lower and offset |
  |---|---|
  | `\|` | `八` `-8` before `＼`, `-3` before `/`; `/` `-7`, `乂` `-1` |
  | `八` | `＼` `+17`, `/` `-9`, `／` `-17` |
  | `人` | `＼` `+17` |
  | `/` | `\|` `-1`, `／` `-17` |
  | `／` | `/` `-9`, `\|` `-3` |
  | `ﾉ` | `／` `-18`; never `/` |
  | `＼` | `\|` `+15` |
  | `‘,` | `\|` `+8` |
  | `` `､ `` | `＼` `+13` |

  The most useful one is the split: a vertical lock ends in `八` at `-8`, then goes on as `＼` or `/`, or both. Three in four go on below with some stroke (`|` counted too), often with one leg only; the other leg is then the short tip.
- **Where the next gentle curve goes** (`268` diary works; gap in dots between the end of the upper group and the start of the lower one on the side the line runs to, `-` = overlap):

  | runs to | upper → lower and gap |
  |---|---|
  | lower left | `_､ ''｀` → itself `+3`, `／` `-3`; `､丶｀` → itself `-2`, `／` `-4`; `,,. 　　''^｀` → itself `-2`; `／` → `､丶｀` `0`, `__,,.､vヽ`` `-2`, `_､ ''｀` `-3` |
  | lower right | `｀`～､、` → itself `0`, `＼` `+5`; `´"''～　,,` → itself `0`, `＼` `0`; `￣＼`, once at the bend, → `＼` `+1`; `⌒)iｯ｡,` → itself `-6`; `＼` → `｀`～､、` `-1` |
  | short band | `_-￣` runs only about `17d` a row, as steep as `／` but softer: lay its `-` on the source line. `／` `/` above it start `19d` right of its start, `／` below `16d` left, `/` below `9d` left; `_-￣` → itself `-12` |
  | bands | `_ -=ﾆ￣` → itself `-15`; `￣ﾆ=- _` → itself `-14`; `_､＜⌒` overlaps itself by `11` |

  In one line: a gentle curve starts where the row above ended, within `0–5d`; only bands overlap by `11–15d`.
<!-- /part -->

---

## 3. Eyes, Face & Profile Construction

<!-- part: eyes -->
### 3.1 Two-Line Eyes (두줄눈), Built From The Artist's Diary
Source: `51` two-line faces of the diary (percentages are approximate). The older lecture list taught only the first two parts; draw all four.

| Part | Row | Diary forms |
| :--- | :---: | :--- |
| **1. Upper lash + upper iris** | `N` | `xfぞ㍉` (`43d`), `抖尖ミ` (`43d`), `jI抖尖ミ` (`51d`), `jI斗劣ミ` (`51d`), `jI斗f‐-ミ` (`56d`), `xf劣ミ` (`39d`), `笊抒ミ` (`43d`), `xf笊ぅトﾐ` (`55d`) |
| **2. Lower iris** | `N+1` | bright: `Vり`, `Vrり`, `Vじｿ`, `Vツ`, `ﾋりリ`, `乂うリ` · dark: `代;;)ﾉ`, `代;;;)`, `ん;沁` |
| **3. Outer corner (`눈꼬리`)** | `N+1` | screen-left eye: **`込､`** *before* the iris (`込､Vrり`, `込､ Vツ`, `⌒込､乂rり`) · screen-right eye: **`ﾉ`** / **`ノ`** *after* the iris (`Vrり ﾉ`, `Vツ ノ`) |
| **4. Lower lash (`아래 속눈썹`)** | `N+2` | short soft tick right under the iris: `´´`, `｀｀`, `´´´` (`76%` of faces); blush `ﾞ;ﾞ;ﾞ;` may take its place |

1. **Golden rule: the upper lash is wider than the iris** (`84%`). Compare it with the iris only: the outer corner belongs outside. `込` starts from `~25d` left of the lash up to level with it, and the iris starts `7–12d` after `込` (the `､` plus at most one narrow blank).
2. **Mirror the order, not the glyphs**: left = corner, gap, iris; right = iris, gap, corner. An optional inner-corner tick `^` sits on the nose side (`Vrり^` … `^Vりノ`, `31%`).
3. **Build order**: row boundary across the lower iris → lower iris → upper lash laid piece by piece along the eyelid line (§3.1b), then checked for openness → outer corners → lower lash → judge both eyes at `1x`.
4. **Mood**: the slope of the lash sets it, and the job of the lash row (`eyetype`): 1 the lid alone, 2 lash and dark iris top, 3 lash and white light, 4 the glyph is the iris. `rules eyes` shows the glyphs and diary eyes of each.
5. **Whole pairs, to see how the parts meet, not to paste** (upper / lower, screen-left | screen-right; each fits the eye it was made for, `eyeparts` shows yours):
   - Clear standard (job 2): `jI斗劣ミ` / `込､ Vツ` | `jI斗劣ミ` / `Vツ ノ`
   - Soft, bright (3): `xfぞ㍉` / `込 .Vrり` | `笊抒ミ` / `Vrり ﾉ`
   - Half-lidded (1): `jI斗f‐-ミ` / `込､Vrり^` | `jI斗f‐-ミ` / `^Vりノ`
   - Sharp, one row apart (tilted head): `抖rfぞ㍉` / `込､ V;;り` | `抖尖ミ` / `^Vしｿノ`
   - Big and round: `xf笊ぅトﾐ` / `込､Vり` | `jI劣笊ぅトﾐ` / `Vしシ`
   - Dark iris (2): `,xi劣示ミｋ` / `込 代;;)ﾉ` | `,xi劣示ミｋ` / `代;;)ﾉ ﾉ`
6. **Tilted head**: put the higher eye on rows `N / N+1` and the lower one on `N+1 / N+2`; the lower lash follows each eye. Offset both irises slightly toward the gaze.
7. **Three-line eyes** for larger faces: lash row / middle row / floor (`乂;ソ`, `乂;;ﾂ`), then the lower lash: the two-line eye with its lash one row higher and one row of iris between (candidate C39). **The three rows have to run on into each other (`상중하 이음`)**:
   - **Middle row, right end: lid or iris?** Where the lid still falls through this row, end it with the lid (`ミx`, `㍉`, `ヾ`) and close the iris one row lower. `沁` `心` `り` stand here only where the source shows the side of the iris at this height; put above their place they fold the eye.
   - **Floor: each side starts within `2d` of where the row above ends.** The lower glyph stands, from the upper one: `ん`→`乂` `-2d`, `{`→`乂` `0`, `Υ`→`乂` `+1d`; `心`→`ツ` `+3d`, `沁`→`り` `+5d`, `心`→`ｿ` `+7d`. Both sides in by `3d` or more and the eye is two bowls, one on the other; a floor somewhat wider than the row above does no harm.
8. **SD / Chibi Rule**: **Never** use solid black symbols (`●`, `★`, `☆`, `■`) as eyeballs! Assemble from strokes (`r㍉` / `|:::|` / `ゞ'`).

#### 3.1b What line each lash piece draws
A lash string is one line: the horizontal strokes of neighbouring glyphs join. Read it from the lowest stroke at the left end and never hop to a stroke that is not joined. Heights count from the top of the row (`0`) to the bottom (`17`); `+` rises to the right. Measured on `282` two-line lashes of the diary.

| Line | Pieces (angle, height in → out) | Usual place |
| :--- | :--- | :--- |
| Lead-in along the floor | `_,,` `,,` `_､` (`15`–`16`) | before or after the lash, when the lid runs long |
| Steep start | `x` +45° 14→8 · `ｨ` +41° 11→7 · `r` +42° 12→8 · `jI` 16→14, then `斗` | left end |
| Rising | `斗` +14° 12→9 · `ｾ` +15° 7→5 · `勿` +9° 7→4 · `灯` +16° 6→2 · `圷` +16° 5→2 | `斗` left or middle; `灯` `圷` middle or right end |
| Nearly flat, middle height | `ぞ` 7→6 · `抒` 9→7 · `笊` 7→6 · `笏` 10→7 · `f` 8 · `妥` 8 · `宍` 8 · `‐` 8 | middle |
| Flat, low | `尖` 10 · `羔` 10 · `劣` 10 · `-` 9 · `抖` (hand part 9–10 flat, `斗` part 12→10 rising) | middle; `抖` left end |
| Flat, high | `芥` 2 · `尤` 4 · `⌒` 3 | middle |
| Falling | `ト` −21° 7→9 · `㍉` −11° 7→9 · `ミ` −20° 11→14 · `ﾐ` −31° 11→14 | right end |

- **Join equal heights**: `斗` leaves at `9`, `羔` `尖` `劣` run at `10`, `ミ` starts at `11`, so `jI斗羔尖ミ` is one unbroken low arch. `x` leaves at `8`, `f` runs at `8`, `ぞ` at `7`, so `xfぞ㍉` is one higher arch.
- **Shapes**: up then down `jI斗劣ミ`, `抖尖ミ`, `xfぞ㍉`; rising to the right corner `jI斗fｾﾁｱ`; falling from a raised left corner `灯抒尖ミ`; the last two are the pair of one face with both outer corners raised.
- **Which stroke is the lid**: the lowest long horizontal stroke of the kanji. Strokes above it are lash, strokes below it are iris. `芯`: top bar (`3`) = lid, `心` = iris. `芥` `尤`: high bar = lid, legs = open iris. `芹`: the bar at `9` = lid, everything above = thick lash.
- `ｋ` `k` at the end (`笊ミk`, `ｨfぞぅk`) closes the outer end: its lower arm falls `11`→`14`, continuing `ミ`.
- Any other string: `aa_tool.py lash <string> --out sheet.png` draws its line in red. Look at the sheet.

#### 3.1c Same lid line: what density and the part below change
Fix the lid line first, then decide these separately.

| Change | Effect on the eye | Choice, light → heavy |
| :--- | :--- | :--- |
| **Strokes above the lid** | thickness of the lash only; size stays | `jI斗--ミ` → `jI斗尖ミ` → `jI斗劣ミ` → `jI斗羔ミ` → `jI斗弃ミ` |
| **Room below the lid in the same row** | how far down the iris reaches: lid to iris floor is about `32 - lid height` | low lid `劣` `尖` `羔` `21`–`22d` → `ぞ` `抒` `笊` `24`–`25d` → `芥` `30d` |
| **Darkness of the lower iris** | eye colour | `ツ` (gold) → `少` → `沙` → `炒` (deep red); dots `代;;)` fill it; a blank inside (`うリ`) is white light |
| **Outline of the lower iris** | size and which way the edge closes | small `ゞ`, usual `Vツ`, wide `Vじｿ`; falling lid `V心` `V沁` |

- Heavy lash and little room usually come together (diary `r = -0.86`), so a heavy lash over a small iris makes the eye smaller than intended: widen the lower part. Lash weight and iris darkness are chosen independently (`r = 0.10`): lash from the lash, iris from the eye colour.
- **Where the lid keeps falling to the lower right past `ミ`, close the iris, in its last row, with `沁` or `心`**: their dots step down along the lid and the bottom hook closes the floor, so lash and iris become one line. `ツ` `り` `ｿ` end toward the lower left and break it. **Between the two the angle decides**: the edge of `沁` moves `+8d` a row in its upper half and `-1d` in its lower, falling and turning in like a round iris, and its three left dots bend the same way along the pupil; `心` runs `+18d`, for an edge that really lies that flat. Only the eye that falls needs it; the other one keeps `Vじｿ` / `Vrソ` (diary pair `抖尖ミ` / `V沁` | `抖尖ミ` / `Vrソ`).
- **When the lid falls on past the iris, let its tail go into the lower row** (candidate C22): the lash row stops at `ミ`, and the lower row carries the rest of the lid beside the iris: `,,尖ミ` over `ん沁x､､`, `抖劣羔尖ミ` over `ん_)沁ヾ`. A tail that still fits in the lash row is `ﾐx､､` (`抒劣ﾐx､､`, `,,xぅ羔ﾐx､､`). Four diary faces (nos. 240, 347, 146, 407), so compare it at real size with a plain `ミ` before choosing.
<!-- /part -->

### 3.2 Nose, Mouth, Chin & Ear
<!-- part: jaw, mouth -->
- **The cheek lies flatter in every row (`볼은 줄마다 더 눕는다`)**: a cheek is a curve, so no row repeats the slope of the row above: `|` `∧` `/` → `込､` `イ` → `＞ ＜` `)>｡` → tip. `＼` `＼` or `／` `／` straight into the tip lies close to the source and still makes a diamond; none of `71` diary faces does it, one `＼` before the tip is fine. "Straight strokes between the bend points" (`각도 재정립`) is for hair and cloth, not for skin. Closings and widths: SKILL.md §2.2. Open `parts --sheet` before choosing: source, the artist's faces and yours beside each other.
- **Mouth**: Vary corner height for expression (`‘　 ’` smiles, `､ 　 ,` sinks) rather than drawing a line across; closed lines only from three-row eyes up (SKILL.md §2.0, §2.2). Always relocate mouth proportionally if eye size/angle was adjusted.
- **Side Profile**: Sculpt nose bridge cleanly with `ﾉ`, `ノ`, `丿`, `乂`, `〈` (sharper `<` looks masculine; softer `〈` suits bishoujo) and drop straight to chin with a single `､` lip hint or `沁`/`心` cheek curve.
<!-- /part -->
<!-- part: ear -->
- **Ear**: Simplify to `{:`, `〈⌒‘,` + `＼:_〉`, or `|rう　〉`. Never stuff `ぃ` inside ears.
<!-- /part -->

---

## 4. What Repeats, Hair, Hands & Tones

### 4.1 Things That Repeat Go By Their Size (`크기대로: 외곽 → 중간 → 단위`)
<!-- part: hair, ear, body, ornament -->
- **One rule for frills, braids, fur, chains and beads (`되풀이되는 것은 크기대로`)**: they differ in shape, not in method. The only question is how far to simplify, so count on the source how many rows one wave, lobe or tuft takes.
  - **Large**: no pattern. Draw its outline like any other line, each lobe as long and as wide as it is there.
  - **Middle**: the same outline with the lobes made even, or one unit that changes a little from row to row. The hardest stage.
  - **One row and less**: one small closed unit, the same in every row at one constant step, its foot at the head of the next.
  - A thing that tapers passes through all three. A unit laid over a large thing looks poorer than its plain outline; a small one traced curve by curve crumples like paper.
<!-- /part -->
<!-- part: hair, ornament -->
- **A braid goes by its size (`땋은 머리는 크기대로`)**: **large from two rows a lobe**: both edges with their pinches, and the crossing line from the pinch on one side to the next one on the other, drawn as the layer `hair:braid`, where a glyph that turns at a pinch for one row is not counted as a fault. A braid without pinches reads as a strap. **Middle about one and a half.** **Units** of the diary: falling right `＼八┐` (`+16d`), `くリ┐` (`+17d`), `┌L]` (`+9d`); upright `}り`, `{り|`, `)}{(`; falling left `厂L/ノ` (`-11d`), `┌L[リ` (`-13d`), `fリ┘` (`-14d`); a chain is `8` in every row. No `)` or `ノ` thrown at the side of every lobe: the sides are slanting lines, so draw their slope. `/ / /` side by side still reads as a rope.
<!-- /part -->
<!-- part: hair, ear, body, ornament -->
- **Fur (`털`)**: draw it as a layer of its own (`body:fur`, `ornament:fur`).
  - **Large**: clump by clump. The edge moves in and out and changes its closing mark almost every row (`乂` `)` `く` `}` `ノ`). Tufts two or three rows high jut out `20–45d` and are cut back sharply: `＼＿彡`, `一=彡`, `´^''=一` (work 371, an animal with the tone up to the edge). White fur stays blank inside, with a few short curves at most. Worn over an arm, it stands wider than the arm.
  - **Middle** (candidate C29): `}(` in three rows running (work 182).
  - **Unit**, `23–31d` wide (work 77): straight down `爻x{` or `爻x}{` in one column; falling left `x爻Ｙ⌒` (`-11d` to `-17d`); falling right `⌒爻うぅx､` (about `+38d`).
  - The kind of fur (white trim, animal, spiky) only decides what the outline looks like. `爻` is a matter of size, not of colour.
<!-- /part -->
<!-- part: ornament, body -->
- **Bead lines (`구슬 줄`, candidate C31)**: pearls, thin chains, narrow cords, the tiny white frill on dark cloth. Draw them as a layer of their own (`ornament:beads`, `ornament:chain`).
  - **Every mark stands at its own height in the row** (dots from the top): `ﾟ` `2`, `'` `4.5`, `・` `6.5`, `*` `8`, `o` `10.5`, `｡` `12`, `,` `14.5`. Follow the line and take at each place the mark that stands there: falling `ﾟ'*｡,` over `ﾟ''+ ｡,,_` (work 446), rising `,,｡*''ﾟ`, hanging `ﾟ'*｡,_,,｡*'ﾟ` (464, 460) or `‘''・**++**・''’` (37). The next row begins where this one ended.
  - Steep: one mark in each row, `｡*''"` over `,+ﾟ` over `,:ﾞ` over `,ﾟ` (413), or `8` (95, 480).
  - Bigger beads `｡` → `o` → `O` → `○`, two that touch `8`; higher than one row: an outline of brackets.
  - `[BEAD]` names a row that goes up and down more than once.
- **Frills and lace (`프릴`): repeat one small closed shape, do not trace.** Copied curve by curve, a frill crumples like paper. Look at the source for its height, width and direction, then turn it off. Draw the frill as a layer of its own (`--part ornament:frill` or `body:frill`), whole edge in one patch. Its height in rows decides the way (in brackets where the next row stands):
  - `0.5` row: laid on like a tone, `rf|0|ぅ`, `い㍉`, `rf`.
  - `1` row, upright: the same unit in every row, one straight under the other, `廴|0|_ソ`, `ζ|0|ζ`, `廴｝ 　 {__｝`.
  - `1` row, along a slanting edge: one unit going on, `ノ⌒)┘` (`-11d`), left edge `廴ハ` (`+6d`, more towards the hem); or two taking turns, right edge `ア⌒ﾌ` and `ノ__..ノ` (`-9d`, then about `-16d`).
  - `1.5`–`2` rows, the hardest: one unit out of `ノ` `⌒` `乂` `ﾉ`, changed a little from row to row while the frill grows, such as `r㍉` over `/⌒)` over `ﾉ⌒〉` over `L /` (`-11d`, `-11d`, `0d`).
  - `3` rows and more: keep the outline, simplified, one arc for each wave, `／⌒＼`, `ノ⌒＼`, `乂__ノ`.
  - **Closed on all four sides, and each unit touching the next (`네 면을 막고 서로 잇기`)**: that is what makes it a frill. Arcs left open run together into a lump. So no `｀`～､､` and no `_､-‐-冖冖─` inside it, and no `V/`, `寸` or `(:)` at its lower right: end that side with one line. `[FRILL]` names them.
  - **Shallower than one row (candidate C32)**: where the cloth will get a tone, its end stands for the inner edge, so draw the outer one alone. From about `15d` on both edges, white between them. Where the source shows waves of different size along a steep edge, one mark per row that changes with them (`て` `弋` `〉` `廴` `(`) may stand instead of the repeated unit. The joints `r～` and `～t_` (candidate C35) pass only with a reason; `canvas set` names their conditions.
  - **The line inside a fold is one single line**, not a group such as `〈( 厶`.
  - Straight pieces alone do not read as a frill once it is `1.5` rows high: set the edge with a run of `√` if that helps, then put arcs on it.
  - **Where frills of different sizes meet** it gets hard: keep one unit as long as the size allows, and change it where a ribbon, an arm or a fold covers the place.
  - The shape may leave the source here: what looks pretty at `1x` wins. In a clump of ribbons and lace close every piece, but do not keep every curve.
<!-- /part -->

### 4.2 Hair, Ornaments, Hands & Tones
<!-- part: hair -->
- **Hair Tips & Long Hair**:
  - Give skull volume (`_､＜⌒￣￣`). Never close hair tips bluntly with `{_/`, `<／`, or `〉` ("mop/square hair"). End with sharp trailing strokes: **`ﾉ|_/`, `/|`, `|′`, `ﾉ′`, `八`, `＼/`, `＼` over `￣￣`, `＿_／`**; `＿彡` + `｀¨7` only where a tip flicks outwards, not over the cheek.
  - **Mid-strand break & restart (`새로 시작하는 사기`)**: around the face the rule (SKILL.md §2.4, `머릿결 나누기`), in long hair the remedy for strands that run side by side like a track. The new line starts a row early and a little aside, seldom glued on as `／|`.
  - **Tips the diary uses** (share of works with at least one): `八` `99%`, `＿_／` `85%`, `乂` `81%`, `＿_彡` `57%`, `人` `54%`, `乂_` `41%`, `＼＿_丿` `24%`. A work has about `12` tip glyphs, so finish many locks, not only the last one.
<!-- /part -->
<!-- part: ornament, ear, body -->
- **Thin Tapering Things (ears, thorn crowns, belts)**: use a band whose bars change height inside the row: `_ -=ﾆ￣` rises, `￣ﾆ=-　_` falls (in `71%` and `59%` of diary works). Falling above, rising below gives a closed pointed ear: `{￣￣ﾆ=-　_` over `乂__　_ -=ﾆ￣`. Spikes sit on the band as `￢￢`, `/|`, not beside it as loose `'ｰ-＞`.
<!-- /part -->
<!-- part: ornament, ear -->
- **Small Props: One Readable Sign, Attached** (candidate C17, four works by the artist so far): turn the prop into one sign the reader knows at `1x`, at its own size in the picture. Start with what names it (candidate C34): a ribbon with its knot, a small flower with its centre (`＊` `＠` `の`), then close as many loops, tails or petals around it as the size holds: petals above `Ｙ⌒Ｙ`, below `人` (work 153). Large ones petal by petal (459). Bow `((⌒]||[⌒))` over `¨¨||[¨¨`; round earring `Ｙ⌒Ｙ` over `ﾉ(り`; beads `8`; star `☆`; heart straw `/⌒ Ｙ` over `((⌒ }}`; thin rod `_-_ｱ` repeated at about `-11d`. When it is too small to read, use fewer and bigger ones: three drop earrings become two, `∧` over `乂`, hung from `r` hooks; fingertips get a cornered cap, `┌r` or `｢｢`, joined to the finger's own side line, never a `⌒` floating a row above; two bracelets close as `乂__ )X(＿__彡` with `冖＾冖` spikes under them.
<!-- /part -->
<!-- part: hair -->
- **Twin-Drills / Roll Hair** (`롤머리`, candidate C03, one picture so far; `테라진 1 #71–76`): smooth closed loops without rigid 45° corners. Stack closed tiers that shrink downward instead of tracing each highlight: outer tail line → open rim (`／￣ ⌒)` over `(　ノ`) → closed cup `＼＿＿_ノ` → smaller cup `＼＿ノ` → tip `ノ` / `_／`. Every tier closes both sides; mirror the order, not the exact glyphs, on the other side. `＜ ＞` stacks read as arrows.
<!-- /part -->
<!-- part: ornament -->
- **Ribbon Bow (`4` rows)** (candidate C04, one picture so far): `／￣＼ ／￣＼` / `〈＿＿_(_)_＿＿〉` / `／ ／＼ ＼` / `＼_／ ＼_／`.
<!-- /part -->
<!-- part: ornament, body -->
- **Small angular pieces**: **`_､rf〔`** and the corners **`厂`**, **`┐`**, **`┘`**, **`└`**, **`く`**, **`〉`**, **`〈`**, **`) (`** for horn plates, ribbon knots, and pleated cuffs.
<!-- /part -->
<!-- part: hands -->
- **Fingers & Hands**:
  - **Closed gesture window** (heart hands etc., `4–5` rows; candidate C02, one picture so far): lobes `/⌒＼` + `／⌒＼` → cleft `∨` inside with `￣)` → sides `＼ … ／` stepping `±17d` → both strokes stop at one point. No fingers, dots or bars inside.
  - **Finger thickness**: run the outer index/thumb line parallel to the window edge at a constant `~16d`, continuing straight into the wrist line. This is for the closed gesture window; other fingers keep the source's width.
  - **Finger closing table** (from seven works by the artist, five of them laid over their source): two like strokes at the source's own width and length (11 to 29 dots, two to five rows in these works), one small corner glyph at the tip. Where two fingers touch, one solid stroke serves both (SKILL.md §2.3).

    | Finger points | Sides | Tip |
    |---|---|---|
    | up | `|　|` | `┐` on the outer corner, `厂＼`, `┌r`, `｢｢` (two hands overlapping: `｢｢　|` over `|　|　|`); two fingers side by side `/^|^l` |
    | down | `|　|` | `┘`, `└`, `L`; two folded tips `じ:L` |
    | down-left | `／　／` | `〈_／`, `L／`, `└` |
    | down-right | `＼　＼` | `＼__〉`, `＼__)`, `┘` |
    | up-left | `＼　＼` | `〈￣＼` (nine diary works; the finger comes out about 35 dots wide) or, for a slim one, `〈＼` |
    | sideways, one row | none | `(￣__／`; also `につ`, `と二`, `と⌒` (candidate C13) |
    | thumb across the palm | `/　/` | `へ` |

    Never stand two `V` chains side by side as a finger: they read as letters.

    Knuckles of folded fingers: `へ`, `へ＼`, `⌒)`, or one `/＿＿.__ ノ` over two fingers. A dark nail is a small box inside the tip: `--` on top, `i:i:/` as fill, `└` below. Rings replace the side line for one row: `)]`, `r㍉`, `V」`.
  - **Folded fingers as one lump** (candidate C01, almost absent from published works; try the closing table first): `＼_)_)_)` or `(_ﾉ_ﾉ`, attached to the hand's bottom line. Avoid `| | |` cage bars, a lone `乂` (reads as a letter), and a stray `( )` on the back of the hand.
  - **Closed tips (`손끝 닫기`)**: only the tips and the outer side of the hand are closed. Never end fingertips with a bare open `r` or `f` (`┌r` is closed), `ニ}`, or `ﾔ`. Close with **`乂ﾉ`, `〈〉`, `<>`, `|/`, `}`, `Lﾉ_ﾉLﾉ`, `_へ`**. Omit nail and knuckle lines unless the nail is dark.
<!-- /part -->
<!-- part: tone -->
- **Choose tones by colour first**: fill dark hair and clothes, leave light ones blank. Mix at least two textures in one picture (`60%` of diary works do). One object, one tone (SKILL.md Step 3).
- **What each tone is for** (tone tells objects apart; it is no scale from light to dark):

  | Tone | For |
  |---|---|
  | blank | face, bare skin, white cloth, narrow trims, small ornaments |
  | `. . .`, `: : :`, `.: .:` | light coloured hair, thin cloth |
  | `::::`, `.:.:`, `.::.` | coloured or dark cloth; the usual choice |
  | `ﾆﾆ`, `ニニ`, also `-_-_` | black or dark cloth, above all where it lies against something in `i:` |
  | `i:i:` | black hair, black gloves, black inner clothes |
  | `///`, `\|=-\|=-` | metal and other small accents |

- **The `=` family needs a closed border**: never end it with `=` or `=-`; cap top and bottom with `￣￣` / `＿＿` and the sides with `/`, `＼`, `|`, `V/`, `/∧`.
- **A tone may thin out for its last two or three marks** (`:::. :`) where cloth fades into light, but it stays the same tone; never fade from one object into the next.
<!-- /part -->
