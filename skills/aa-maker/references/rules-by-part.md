# Rules By Part (`부위별 규칙`)

`aa_tool.py rules <part>` prints the passages of one part; do not read this file through. Each rule stands here once, marked with every part it holds for. What the tool refuses stands in `resources/steps.json` and is printed first, so it is not repeated here. Counts and sources stand in [rule-ledger.md](rule-ledger.md).

---

## 1. Every Part

<!-- part: every -->
- **Even steps, within `1d`**: `|` stands exactly under `|` (`l` and `ｉ` count as `|`). Per row: `√` `-4d`, `‘,` `+6d`, `V/` `+6d`, `/` `-8d`, `‘i,` `+8d`, `` `､ `` `+11d`, `＼` `+17d`, `／` `-18d`. An upright `1d` off is repaired, a slanting stroke at `2d`. Keep one glyph as long as the slope stays, and **never change the glyph for a single row** and back. A slight lean turns once, in two blocks (`/ / / | | |`); standing and leaning in turns makes stairs.
- Clear `[1DOT]`, `[SLIDE]` (an upright that drifts: set a new block, not one more width dot) and `[STAIRS]` before the next part, or say at hand-over why one stays. Against a line rule the part's own rule wins.
<!-- /part -->
<!-- part: all -->
- **In every part and every row**
  - **Words**: the *diary* is the artist's `309` finished AAs, a bare number (`317`) is one of them. `1x` is real size, `[NAME]` a message of the tool. Left and right are the screen's. Offsets run from the start of one mark to the start of the one below. `candidate C27` is an offer, never a duty.
  - **Blanks**: `　` `11d`, one ` ` `5d`, and a width dot `3d` that touches a stroke or opens the row: `:` before an upright (`:|`), `.` before `/` `／` `√`. Never two halfwidth blanks together, none at the start of a row, no dot alone between blanks, no dot on skin.
  - **Not as lines**: backslash, `T` `Y` `y` `ｷ` `ｼ` `ﾜ` `∥`, `た` `や` `キ` `∠` `ⅰ`–`ⅹ` `(:)` (read as text), chains of `ヽ`, lines with gaps inside such as `_　-　￣`.
  - **Only where nothing else fits (`꼭 필요할 때만`)**: `~''＜_`, and `-‐''`, which the diary never has. `canvas set` refuses both without `--new`.
  - **No list is a ranking (`목록 순서는 순위가 아니다`)**: take the shape that draws the source line, first on the list or not.
  - **Shapes come from this printout, `parts` or `suggest`**, not from habit. A join the artist never made needs `--new 'cluster=>reason'`; `°` marks one below.
  - **Patch file**: `{"rows": {"12": [[302, "／"]]}, "clean_zones": {"14": [[330, 390]]}}`: row → pairs of X in dots and string. What this part has in a named row is replaced, other rows stay; `clean_zones` keeps skin free of dots.
  - **Shapes with quotes or backticks** are eaten by a shell: put the arguments one per line into a UTF-8 file and give `@file.txt`.
<!-- /part -->
<!-- part: eyes, jaw, mouth, hair, ear, body, bust, hands, ornament -->
- **The smaller the picture, the more the viewer's eye has to finish it (`작을수록 생략, 클수록 그대로`)**: count the rows of one eye before copying a shape from another picture.
  - **One row**: an illusion. Lid and iris share one kanji (`한 줄 눈`).
  - **Two rows**: suggest. Mouth as two corners, nose as one tick, gaps where the eye joins the line by itself.
  - **Three rows** (one eye from about `70d` wide): the same, but some shapes may be closed, such as a mouth `'ー-‐'`.
  - **Four rows or more**: draw what is there; leaving things out now reads as missing.
<!-- /part -->
<!-- part: eyes, hair, body, ornament -->
- **A small head (`작은 머리`, candidate C38)**: at `11`–`14` rows from crown to chin each eye has one row (candidate C56); smaller still, one bare kanji, then only the shadow of the bangs. Drop inner strands and embroidery first; hair ornament, loose tuft and ribbon stay to the last, they say who it is.
<!-- /part -->

---

## 2. Eyes

<!-- part: eyes -->
- **The eyes come first and decide the size (`눈이 크기를 정한다`)**: chin, nose, mouth and hair are fitted to them. When an eye does not fit, go back to size and height first; swapping glyphs in a bad place is no fix. Then another lower row, a somewhat smaller eye, and at last a turn of the picture.
- **Build order**: row boundary → lower iris → upper lash along the lid → outer corners → lower lash → both eyes at `1x`.
- **One glyph at a time, no ready strings (`묶음 말고 한 글자씩`)**: `jI斗劣ミ` solved another eye, not this one. `eyeparts` lays on each place the few glyphs that fit there (candidate C55; `--all`: every one). Draw the eye once, then try one place at a time, by looking: is the lash thick or thin here, is iris or white below it, does the glyph before it leave at the height where this one starts? Write every glyph as its own `[x, glyph]`. `[EYE GLYPH]` names each one that leaves the lid.
- **The job of the lash row (`eyetype`)** is **1** the lid alone, **2** lash and dark iris top, **3** lash and white light, or **4** the whole iris. Four uses, none the better one; `劣` or `ぞ` is no default. When the row cuts the eye elsewhere, another job fits: move the picture, or answer again. `[EYE TYPE]` names a glyph that does another job than the one you gave.
- **One-row eyes (`한 줄 눈`, candidate C56)**: strong simplification, and an illusion. Keep from the source the place, the middle and floor of the iris, the width and what the eye says; no stroke has to lie on a source line, and a tall eye becomes flat. Answer `rows=1 job=4`: `eyetype` and `eyeparts` then show the kanji by the form of iris they draw, on your eye.
  - **One kanji holds the eye**: quite often, not always, its upper part is the lid and its lower part the iris. `芯` closes the floor, `芳` `芍` `笏` come down on the right and turn in, `尤` stands on two legs, `歩` stays pale. Where the kanji has no lid (`沙` `沁`), the row above or the marks before it draw one: `__,,.､v`, `jI才`.
  - **Mark + kanji + mark**: `弌芯㍉` | `r笏㍉`, `_彡f尤` | `xf笏}ｱ`. One eye is `21`–`64d` wide, mostly near `38d`, with `18`–`38d` between the two. The left eye begins with its long outer lash (`弌` lies flat, `_彡f` droops), the right one lightly (`r` `f` `xf`), and mostly the right one ends in `ﾃ` `ｱ`. `㍉` may end both.
  - **`´´` in the row below is the lower lash**, under the iris or towards its outer side; under the right eye also `｀｀`. The row above has room for a brow or a crease: `--`, `___`, `''^~￣`.
  - The two eyes mostly take different kanji, and stand one row apart when the head is tilted.
  - Nose `1`–`2` rows below the eyes, mouth `2`–`3`, chin tip `3`–`5`.
- **The eye reads the top edge first (`맨 윗선이 먼저 보인다`)**: `ぞ芥示`° each lay on the lid and still made a flat roof. Where the lid arches, keep one flat top (`芥` `示` `宍`) at its highest place, pointed tops before it, falling ones after it: `,x劣芥ﾐx､`. `[EYE ROOF]`.
- **The rows of an eye run on into each other (`줄과 줄이 이어지게`)**: ask of every iris row what stands at its right end. `[EYE LID]`.
  - **Still the lid**, because it falls on through this row: end the row with the lid (`ミ` `x` `ヾ`), never with `沁`.
  - **Already the side of the iris**, usually only in the last row: it has angles too (`홍채도 각도로`), so compare the upper and the lower half of the edge in each row. **Where the lid keeps falling to the lower right** past `ミ`, close the iris in its last row with `沁` or `心`. The angle decides: `沁` comes down, gets steeper and turns in (`+8d` a row in its upper half, `-1d` in its lower), `心` falls flatter and goes on outwards (`+18d`). `リ` stands upright at once; `ツ` `り` `ｿ` would break such a line. The other eye of the pair keeps `Vじｿ` / `Vrソ` (`抖尖ミ` / `V沁` | `抖尖ミ` / `Vrソ`).
  - **The left side**: an iris that leans with its top to the right falls to the left on both sides, so its lower row begins with `ん`, not with `乂`: `ん;;;ソ`.
  - Each side goes on within `2d` into the row below, and the floor closes the ring; drawn in by `3d` or more on both sides, the eye becomes two bowls; a floor a little wider does no harm. `[EYE FLOOR]`.
  - Leave white around the lash, with no `|/` clamped onto it.
- **All four parts (`눈은 네 부분`)**, glyphs from this diary set, not from generic lists:

  | Part | Row | Diary forms |
  | :--- | :---: | :--- |
  | Upper lash + upper iris | `N` | `xf劣ミ` (`39d`), `jI抖尖ミ` (`51d`) and those of the pairs below (`43`–`56d`) |
  | Lower iris | `N+1` | bright `Vり`, `Vrり`, `Vじｿ`, `Vツ`, `ﾋりリ`, `乂うリ`; dark `代;;)ﾉ`, `代;;;)`, `ん;沁` |
  | Outer corner (`눈꼬리`) | `N+1` | left eye `込､` before the iris (`込､Vrり`, `込､ Vツ`); right eye `ﾉ` / `ノ` after it (`Vrり ﾉ`) |
  | Lower lash (`아래 속눈썹`) | `N+2` | `´´`, `｀｀`, `´´´` right under the iris; blush `ﾞ;ﾞ;ﾞ;` may take its place. It does not count as a row of the eye |

  - **The upper lash is wider than the iris** and covers it on both sides (`ink-box <tokens...> --ascii` measures the ink); the outer corner belongs outside. `込` starts up to `25d` left of the lash, the iris `7–12d` after the end of `込`. Mirror the order, not the glyphs; an inner-corner tick `^` may sit on the nose side.
- **Whole pairs, to see how the parts meet, not to paste** (upper / lower row, left eye | right eye, with the job of the lash row):
  - clear, job 2: `jI斗劣ミ` / `込､ Vツ` | `jI斗劣ミ` / `Vツ ノ`
  - soft and bright, 3: `xfぞ㍉` / `込 .Vrり` | `笊抒ミ` / `Vrり ﾉ`
  - half-lidded, 1: `jI斗f‐-ミ` / `込､Vrり^` | `jI斗f‐-ミ` / `^Vりノ`
  - sharp, one row apart on a tilted head: `抖rfぞ㍉` / `込､ V;;り` | `抖尖ミ` / `^Vしｿノ`
  - big and round: `xf笊ぅトﾐ` / `込､Vり` | `jI劣笊ぅトﾐ` / `Vしシ`
  - dark iris, 2: `,xi劣示ミｋ` / `込 代;;)ﾉ` | `,xi劣示ミｋ` / `代;;)ﾉ ﾉ`
- **What line each lash piece draws.** The horizontal strokes of neighbours join into one line. The lid is the lowest long horizontal stroke of a kanji; strokes above it are lash, below it iris. Heights count from the top of the row (`0`) to the bottom (`17`), at the left end → at the right end; `+` rises to the right.

  | Line | Pieces | Usual place |
  | :--- | :--- | :--- |
  | Lead-in along the floor | `_,,` `,,` `_､` (`15`–`16`) | before or after the lash, when the lid runs long |
  | Steep start | `x` +45° 14→8 · `ｨ` +41° 11→7 · `r` +42° 12→8 · `jI` 16→14, then `斗` | left end |
  | Rising | `斗` +14° 12→9 · `ｾ` +15° 7→5 · `勿` +9° 7→4 · `灯` +16° 6→2 · `圷` +16° 5→2 | `斗` left or middle; `灯` `圷` middle or right end |
  | Nearly flat, middle height | `ぞ` 7→6 · `抒` 9→7 · `笊` 7→6 · `笏` 10→7 · `f` 8 · `妥` 8 · `宍` 8 · `‐` 8 | middle |
  | Flat, low | `尖` 10 · `羔` 10 · `劣` 10 · `-` 9 · `抖` (hand part 9–10 flat, `斗` part 12→10 rising) | middle; `抖` left end |
  | Flat, high | `芥` 2 · `尤` 4 · `⌒` 3 | middle |
  | Falling | `ト` −21° 7→9 · `㍉` −11° 7→9 · `ミ` −20° 11→14 · `ﾐ` −31° 11→14 | right end |

  - **The upper edge joins by outer points (`획만 보지 말고 외곽점과 점까지`, candidate C52)**: dots, heads of uprights and ends of strokes, in `劣` `尖` dot, head, dot. In nearly every kanji they stand at `1`–`3` and join by themselves; `ぞ` 7→1, `斗` 6→1→9, `尖` 4→1→3, `㍉` 1→9 bend the edge. In `笊` they can be the whole lash and the long stroke already iris. Judge a join on the overlay, by all the points the eye follows.
  - **Small marks at the sides (candidate C53)** go by the height at which the upper edge of the source lash enters→leaves them: left `,` 13→11, `x` 10→6, `i` 7→5, `f` 6→4; right `ミ` 1→5, `ﾐ` 3→7, `i` 5→7, `x` 7→12, `,` 12→14. The next one starts where this one leaves.
  - **Join equal heights**: `jI斗羔尖ミ` is one unbroken low arch, `xfぞ㍉` a higher one. Up then down `抖尖ミ`; rising to the right corner `jI斗fｾﾁｱ`; falling from a raised left corner `灯抒尖ミ`.
  - In `芯` the top bar (`3`) is the lid, `心` the iris; in `芹` the bar at `9` is the lid, all above it thick lash. `ｋ` `k` at the end closes the outer end. Any other string: `aa_tool.py lash <string> --out sheet.png`.
- **Same lid line: what density and the part below change**

  | Change | Effect | light → heavy |
  | :--- | :--- | :--- |
  | Strokes above the lid | thickness of the lash only | `jI斗--ミ` → `jI斗尖ミ` → `jI斗劣ミ` → `jI斗羔ミ` → `jI斗弃ミ` |
  | Room below the lid | how far down the iris reaches, this row and the next together (`32 - lid height`) | `劣` `尖` `羔` `21`–`22d` → `ぞ` `抒` `笊` `24`–`25d` → `芥` `30d` |
  | Darkness of the lower iris | eye colour | `ツ` (gold) → `少` → `沙` → `炒` (deep red); dots `代;;)` fill it; a blank inside (`うリ`) is white light |
  | Outline of the lower iris | size, and which way the edge closes | small `ゞ`, usual `Vツ`, wide `Vじｿ`; under a falling lid `V心` `V沁` |

  - Lash weight comes from the lash, iris darkness from the eye colour. A heavy lash over a small iris makes the eye smaller than meant: widen the lower part.
  - **When the lid falls on past the iris** (candidate C22), the lash row stops at `ミ` and the lower row carries the tail beside the iris: `,,尖ミ` over `ん沁x､､`. A tail that fits in the lash row is `ﾐx､､`.
- **Tilted head**: the higher eye on rows `N / N+1`, the lower one on `N+1 / N+2`; the lower lash follows each eye. Offset both irises slightly toward the gaze.
- **Three-line eyes** (candidate C39): the two-line eye with its lash one row higher and one row of iris between, then the floor (`乂;ソ`, `乂;;ﾂ`) and the lower lash. In the middle row, where the lid still falls at the right end: `ミx` `㍉` `ヾ`; `沁` `心` `り` there only when the source shows the side of the iris at this height, or they fold the eye. Where the floor starts, seen from the row above: `ん`→`乂` `-2d`, `{`→`乂` `0`, `Υ`→`乂` `+1d`; at the right end `心`→`ツ` `+3d`, `沁`→`り` `+5d`, `心`→`ｿ` `+7d`.
- **Closed eye** (candidate C30): one line without an iris; `eyetype` asks how it bends and shows how it is built. **Chibi**: never `●` `★` `■` as eyeballs, build them from strokes (`r㍉` / `|:::|` / `ゞ'`).
- **Brows (`눈썹`)** go in as `--part eyes:brow` before `done eyes`: one short light curve per eye such as `_,..､､､`, `‐-` or `''^~￣`, following the lid. Hidden by the bangs: none.
- The tool does not measure the darkness inside the iris, the outer corner and the lower lash; judge them on the overlay.
<!-- /part -->

---

## 3. Face

<!-- part: jaw -->
- **Read the jaw behind the hair first (`가린 턱선부터 잇기`)**: let the piece of jaw that shows run on behind the hair up to beside the eye, as wide as this head is, and give it to `aa_tool.py face --file stage1.json --jaw 'x,row x,row ... | x,row ...'` (left cheek | right cheek, `h` after a hidden point). Is that the jaw of this face? Draw what shows, at most a mark where it goes under the hair. In `canvas zoom` judge the face on the lower right panel, where the hair stands in grey.
- **Fit the chin to the finished eyes, by eye (`눈에 맞춰 턱끝 잡기`)**: judge both at `1x` and move the chin by a row or a few dots until the face reads right; then give `face --jaw` the line again. First guess: under the middle between the eyes, `0.47–0.62x` the outer eye span below the lower eye row (`4–5` rows at `~150d`).
- **The cheek lies flatter in every row (`볼은 줄마다 더 눕는다`)**: `|` `∧` `/` → `込､ … ｲ` → `＼)>｡　 _／`, `)>｡ … イ` or `＞ ＜` → tip. `＼＼＞` is fine where it joins; both cheeks straight are a diamond. Straight strokes between bends are for hair and cloth.
- **Where jaw marks meet (`턱 글자 이음 자리`)**, start of the lower mark minus start of the upper, `±3d`. Left: `∧` → `＼` `+15`, `込､` `+6`; `込､` → `＼` `+24`, `＞` `+25`; `＼` → `)>｡` `+17`, `＞` `+18`; `)>｡` → `)>｡` `+22`, `＞` `+25`. Right: `/` → `ｲ` `-9`, `イ` `-14`, `／` `-17`; `ｲ` → `イ` `-21`, `／` `-23`, `＜` `-24`; `／` → `イ` `-17`, `く` `-12`, `＜` `-19`; `イ` → `＜` `-27`. `[JOIN]` names a miss and the mark that joins both rows.
- **One jaw, then one mark at a time (candidate C54)**: `face --jaw` lists row by row the marks that lie on your line. Draw one jaw out of those that join, change single marks, lay all earlier versions beside it at `1x`.
- **Small face (`작은 얼굴의 턱`, candidate C57)**: `3–5` rows from eye to chin, no row for the turn: one mark per cheek bends in itself, `込､` … `ｲ` or `イ`; bare slashes make a diamond. Starts `55–71d` apart: `＞＜` in the next row. `85–100d` on a turned head: `＞　_／`. Trial sheets too: `face --jaw` first, or no jaw.
- `.ｲ` sets the angle of the jaw, its stem drops into the neck, its dot may touch the face.
- **Close the tip in one crisp corner (`턱 끝 닫기`)**, no crumbs: `pick jaw`, `chin=`. `＞＜` **is** the chin tip, not the collar. One side of the jaw nearly level (candidate C44): form 8, never `＞＜` a row below.
- Before choosing open `parts --sheet`: source, the four nearest diary faces and yours side by side.
<!-- /part -->
<!-- part: jaw, mouth -->
- **No heavy `ノ` in a smiling mouth beside a `ノ` cheek**: it doubles the cheek. **Side face**: nose bridge with `ﾉ` `ノ` `丿` `乂` `〈` (`<` looks masculine), then down to the chin with a single `､` as lip, or `沁` / `心` for the curve of the cheek. For a good jaw in profile the shape may leave the source a little.
<!-- /part -->
<!-- part: mouth -->
- **Place nose and mouth after the chin, by proportion (`입은 턱 다음에, 비율로`)**: keep the source face's proportion, not its pixel height; if the eyes or the chin moved, the mouth moves too.
  - **Measure, never by feel (`코와 입 자리 재기`)**: read both off `grid.png` with the jaw, before any trial sheet: `aa_tool.py face --file stage1.json --nose 167,14.4 --mouth 187,15.4` (x in dots, row with tenths; the drawn line of the nose, not its shade). It prints row, dots down and mark, also without a chin. No canvas: `--src`, four heights. No source: nose `0.29`, mouth `0.57` of the way from the eyes to the chin. Nose to mouth stays shorter than mouth to chin; a long upper lip is the usual reason a mouth looks lost.
  - **Then the mark whose ink stands at that height, not just the row (`글자마다 찍히는 높이`)**: `‘` `’` `'` `｀` `´` stand `2–5` dots below the top of the row, `ー` `‐` `-` at `8–9`, `､` `，` `,` at `13–15`. `､ ,` instead of `‘ ’` is a mouth `11` dots lower.
  - **Sideways**: on the middle between the two eyes (within `0.04` of the outer eye span), also when the nose points to one side. On a tilted head on the line from there to the chin tip (candidate C42), or where the source has it.
  - A mouth that straddles two rows is easier to fit. When no place looks right, leave it out.
- **Nose**: one tiny tick, `,` or `'`, both plain marks (`'` stands high in the row, `,` low). Only `;` is for a nose that stays undecided, which it blurs. The slanting `､` can read as a turned-up nose; a few dots off its place is the smaller fault.
- **Mouth**: only its two corners, `0.11–0.25` of the eye span apart, blank between them.
  - **A soft smile is `‘　 ’`**: both ends stand high. It settles nothing, so the eye finishes it as a mouth a little open; an undecided mouth is the prettier one. `´　｀` looks sulky (`뾰로통한 입`), `､ ,` sinks and looks calm or sad, `， ，` and `’ ’` are neutral, `＇ ｀` turn down.
  - A line across only from three-row eyes up (`'ー-‐'`). For a face looking up a slanted line such as `` `､_ `` may read better: show both. On a quite large face (candidate C36) give each corner the height it has in the source, and the shadow under the lower lip, where the source shows one, a short `ｰ` a row lower.
- Settle every `[FACE]` message: move the mark, or, when the user chose it, `aa_tool.py face --file stage1.json --keep 'why'`.
<!-- /part -->

---

## 4. Drawing A Line, The Same Everywhere

<!-- part: line -->
- **Every line is drawn the same way (`선 긋기는 어디서나 같다`)**: hair, cloth, limbs, straps and fur alike.
- **1. Which line (`어느 선인지`)**
  - **First the line, then the mark (`글자보다 선이 먼저`)**: before a stroke goes down, say which source line it draws and where that line goes in this row, for example "right edge of the braid, 13 dots to the left". Then take the mark that goes there. Asking "what fits at this X" gives marks that stand in the right place and run the wrong way.
  - **Draw whole lines first (`한 줄씩 끝까지`)**: one line from end to end, then the next, never row by row. An ornament comes after the line it lies on.
  - **Realign, do not trace (`각도 재정립`)**: mark only the two ends and `1–3` bend points on the line-art, run straight strokes between them, and drop the small wobbles. Followed row by row, with `|` sliding `2–3d` or `|` `/` `|` in turns, a line looks like crumpled paper, even when every row lies close to the source. On bare skin the strokes follow the curve itself instead of running straight between bend points; from row to row they step just as evenly.
- **2. Its slope (`기울기`)**
  - **Every long line starts with its slope (`선은 기울기부터`)**: read its ends and bends off the source, run `strand "x,row x,row ..." --part <part>`, and see how many dots it crosses in a row and which groups have that step (table below). Keep one group for as long as the slope stays. `canvas set` refuses `[STAIRS]`: a group outside its own step, or a flat piece glued to a slash and repeated.
  - **A slight lean turns once (`섰다 누웠다 금지`)**: two blocks, `/ / / | | |` or `＼ | | |` (one mark per row, going down), or a run of one group: to the left `√`, dark and a little toothed; to the right `/,`, over two or three rows also `〔_`. A line that stands and leans twice reads as stairs even though every block is straight. In the middle of a block the line may leave the source by `8–10d`; that reads better than a wobble.
  - **Follow the angle, not only the place**: a stroke can lie on the source line and still cross it. Shift it a few dots if needed, and look at every `[SOURCE]` (a stroke that goes another way than the source line under it). This is no score: in the artist's own works about a quarter of the strokes leave the source by more than 12 degrees. Do not bend a long line row by row to empty the list.
  - **Steep lines falling right (`오른쪽 아래로 가파른 선`)**: there is no backslash, but the line need not go faint. An outline: repeat **`V/`** or `V∧` at `+6d` to `+7d` per row (`strand --dark`), also with no tone beside it, or `/,` at about `+5d` for blades and ribbons. An inner line: `/∧`; one block of `＼` and one of `|` when it is short (`strand --solid`; on a long line those blocks come back and make stairs); `V/` when it is long and has neighbours; dotted marks when it stands alone.
  - **Dotted marks (`점 글자`)** `‘,` (`+6d` a row), `‘i,` (`+8d`), `` `､ `` (`+11d`), `｀`～､、` (about `+43d`): nothing is drawn between one row and the next, so the eye has to join them (candidate C46).
    - **Good**: one or two rows where a line turns from `＼` to `|` (`＼` `` `､ `` `‘,` `|`), the usual place in the diary's hair; a thin line that stands **alone** on wide white with one even slope, its two ends on solid strokes, up to ten rows; `` `､ `` as a lighter strand beside a bundle of `＼`; `｀`～､、` for one row, on the right shoulder of a crown or in a bang that sweeps flat over the eye.
    - **Worst**: **two dotted lines side by side** (within `26d`: one of them goes solid); a row `2d` out of step or a width dot right in front (three specks); another dotted mark in every row; beside `i:`, which swallows them (there take `V/`); a line that holds the form.
    - **`ﾟ｡`** (`+9d` a row, seldom in the diary, common elsewhere; candidate C47) is a ring, not a dot. So it stays visible as a seam or strand inside `::::`, where the others vanish. It also fills the step between `‘,` and `` `､ `` in a bend, rounds the corner at the foot of `‘,` or `＼` before `/`, and makes beads and lace edges. On white: one at a time.
- **3. Where it turns (`도는 자리`)**
  - **A curve turns one way**: let the strokes change in order, for example `''"ﾟ~￣~ﾟ"''` → `＼` → `` `､ `` → `‘,` → `|` → `/`, one or two rows each, and do not go back to an earlier slope inside the same curve. A real S-shape goes back once.
  - **`￣＼` is a bend, not a slope (`한 선에 한 번`)**: it stands where a flat line turns down and goes on in `＼`, `|` or `‘,`. Under each other they are right only when every row begins another line, as in nested root arches or touching fingers.
  - **A curved mark only where the line curves (`휜 글자는 선이 휘는 자리에만`)**: `)` sends a line that came down as `＼` or `|` back to the left, closes a fingertip or pairs with `(`; `ノ` is the corner where an upright bends into a floor, `__ノ`. On or beside a straight `/` `／` they look tossed in, and another curved mark in their place is no repair: draw the slope the line has. `[CURVE]`.
  - **Turn a soft curve with `八` (`곡선은 八로 돌린다`)**: where `|` goes over into `/` along a leg, an arm, a waist or a lock, put one `八` in the row where the upright begins to lean. Its legs stand upright at the top and flare only at the foot; one of them carries the line and stands right under the `|`, the other is a flick on the outside. So its place depends on where the line goes: `3d` left of the `|` before `/` (then `/` `9d` further left), `8d` left before `＼` (then `＼` `17d` right); `6d` hits neither leg. `[TURN]` names such places. `八` softens any other stiff break between `/` `|` `／` `＼` too: hair splits, shoulders, cheeks.
    - Without `八`: a line that rights itself again goes straight from `/` or `√` into `|`; `|` → `/` directly is common too, above all on hard things and cloth edges; a steep `/` passes into `|` through one row of `′` (`/` → `′` → `|`, `-3d` each) or one fullwidth `ｉ`, whose loose top looks like a curve. `ﾉ` under `|` (`-4d`) ends the line in a tip to the left or sends it on into `／` (candidate C48).
  - **Flat arches and bowls, anywhere (`얕은 호와 그릇`)**: a line that goes over a top or round a bottom within one row is no flat `￣￣￣` or `＿＿＿`; crown, shoulder, hem, hip, hat or cup alike. Take the piece whose ink stands at the height of the source line inside that row; that a piece did well elsewhere is no reason to repeat it. `[ARCH]`.
    - **Over a top**, at the foot of the row `_,,..､､､､､､..,,_` (`76d`); in the middle `-‐…‐-`, `-‐━‐-` (`48d`), `-‐‥・・・‥‐-` (`88d`); at the head `''"~~"''` (`42d`), `''"ﾟ~￣~ﾟ"''` (`66d`). They get longer in the middle. With `￣` or `━` they are solid, for skin and cloth; the dotted ones are faint, for a soft or far edge. `_､ ''｀` or `／` leads up to the left end, `＼` starts at the right end.
    - **Round a bottom** `´^''冖''^｀` (`58d`), `´^''=―=''^｀` (`74d`), `´^''=‐- -‐=''^｀` (`95d`): both ends at the head of the row, the middle `5–8d` lower. `＼` above starts about `16d` left of its left end, `／` or `/` at its right end, `0–3d` back.
    - Others: `''^~￣` (`36d`) for brows, hems and folds; `｀^''冖''^´` (`58d`), `´^''冖冖''^｀` (`74d`), `｀¨´` (`24d`), ahoge `/( _-‐…‐-ミ`.
  - **No `＞` `＜` as a hair line (`머릿선에 ＞＜ 금지`)**, nor as the outer corner of a bow, a petal or a sleeve: they belong to the chin. Where the outline juts out to the left, `／` stands right above `＼`, to the right `＼` above `／`, so that the two meet; or turn with `|`, `〈` `〉`, `}` or `八`. Wide curves such as `_､＜⌒` stay.
- **4. Where one stroke hands over to the next (`이음 자리`)**
  - **Join different strokes where the diary joins them (`획 이음 자리`)**: when a line changes glyph, the next glyph has a usual X offset (tables below). `strand` plans a line through its bend points with those offsets, `strand --curve` as one soft curve; it draws the edge only, so add tips and curves by hand. `[JOIN]` names handovers `2–4d` away: fix it when the two strokes are one line, skip it when they only happen to be near each other.
  - **Two edges that run together close their tip themselves (`뾰족한 끝`, candidate C59)**, `＼／` or blunter `＼_／` in one row. No lone `V` hangs under `＼` or `／`; it is a step of a steep line, or ends a narrow strip whose sides are `V/` and `/`.
  - **Width before sides (`폭부터`, candidate C58)**: `　 ` is exactly as wide as one `￣` or `＿`. A box, band or card whose edge is whole `￣` and whose two sides are the same glyph needs no width dot inside.
  - **Halfwidth `ﾉ` joins `／`, not `/` (`ﾉ 다음은 ／`)**: put `／` about `-18d` below a `ﾉ`, or a `ﾉ` `6d` left of the `／` above it. `八` and `/` do join. This is about halfwidth `ﾉ` alone, not `ノ`.
- **5. Its length and weight (`길이와 진하기`)**
  - **Let long lines run (`긴 선은 길게`)**: pick the few lines that carry the mass (hair below the shoulders, sleeves, forearms; hair around the face is divided instead) and run them straight and parallel over `6–11` rows; do not bend every third row. `check` counts strokes over `4+` rows. Pack lines on the dark or shadowed side, leave the bright side almost blank, and stagger where lines start and stop. At the edge of the source picture just stop them.
  - **Marks of two strokes have a side stroke (`곁선`)**, `V/` `/,` `/∧`: inwards when the thing will get a dark tone; for a pretty bare leg or arm sometimes outside, so that the skin stays clean.
  - **A faint line for a soft edge (`옅은 선`)**: where skin lies on skin, or a line should step back, and it falls left by `3–6d` a row, set one mark per row in turns: `′ _ ｀ _ ｀ _ ｀`. `_` stands at the foot of its row, the `｀` of the next row about `3d` to its left, so the two meet at the border; the next `_` takes the rest of the two rows' slope. Close both ends with long solid strokes (`|`, `/`). Keep it to `5–7` rows, nine at most, or the edge is gone. A width dot shows beside so light a mark: move the mark by `1–2d` to a place that needs none.
- **6. What lies in front (`앞과 뒤`)**: what lies in front stops the line behind it. Read the hidden line on behind it first, or the edge of the front thing is taken for the edge of the one behind (hair tips for a cheek, a sleeve for an arm). The line behind runs up to the front edge and ends there; it neither crosses nor fades out before it.
- **7. What is missing (`빠뜨린 선`)**: `aa_tool.py left --file stage1.json --part <part>` numbers the long source lines that no stroke follows: draw each, or say why not with `--leave '3=>why'`. The artist leaves out lines too.

### Which Group For Which Slope (`한 줄에 몇 도트 가는 선인가`)
**A group has one step of its own**; repeated at another slope it makes stairs, even when every piece lies on the source line.

| Dots per row | Down to the left | Down to the right |
| :---: | :--- | :--- |
| `0–2` | `\|` `l` `ｉ` `{` `[` `〔` `][` `i\|` in one column | `\|` `l` `ｉ` `}` `]` `〕` `][` `i\|` in one column |
| `3–4` | `√` `_〕` | `/,` `〔_` |
| `5–6` | `_￣` | `V/` (dark edge) `/,` `￣_` `‘,` (faint) |
| `7–9` | `/` `_｀` | `/∧` `V/` `￣_` `‘i,` (faint) `ﾟ｡` (inside dots) |
| `10–14` | `_-` `` ､` `` | `-_` `` `､ `` (faint) |
| `15–16` | `_-￣` | `￣-_` |
| `17–19` | `／` `_-￣` | `＼` `￣-_` |
| `20–25` | `_ -￣` | `)>｡` `⌒>｡` |
| `26–32` | `_､ ''｀` `_､‐^` | `´'＜` (not in hair) |
| `31–40` | `_､＜⌒` `＜⌒` `､丶｀` `_ -=ﾆ￣` | `⌒＞` `⌒)iｯ｡,` `⌒〕iト` `￣ﾆ=- _` |
| `41–46` | `_ -=ﾆ￣` | `` ｀`～､、 `` `￣ﾆ=- _` `~''～ ,,` |
| `49–60` | `_ 　-=ﾆ￣` `_　　-=ﾆ￣` | `￣ﾆ=-　 _` `´"''～　,,` `~^''～　,,` |
| over `60` | `_　 -=ﾆ￣` (`63d`) `_　-=ﾆ￣￣` (`74d`) `_ -=ﾆ￣￣￣` (`84d`) `＿＿_ -=ﾆ￣￣` (`100d`) | `￣￣ﾆ=- _` (`68d`) `￣￣ﾆ=-　_` (`74d`) `￣￣￣ﾆ=-　_` (`90d`) |

- **A long shallow line takes one group from this table per row.** Bands (from `_` over `-` `=` `ﾆ` to `￣`, and back: `_-￣` and wider), `_､＜⌒` and `⌒>｡` overlap the row above by about `12d` (`띠는 12도트 겹치기`): at `[LAP]` slide the lower group until it overlaps; do not put another group in its place. The other groups start where the row above ended, within `0–5d`.
- `_､ ''｀` `_､＜⌒` `､丶｀` and `⌒＞` `⌒〕iト` `)>｡` bulge upwards, so they never close a bottom; `_ -=ﾆ￣` and `￣ﾆ=- _` are straight and swell in the middle: ribbons, limbs, hems.
- **`20–36d` a row to the right** has no group that goes on for long: draw two blocks, `＼` rows where the line is steep, one stretch of `｀`～､、` / `￣ﾆ=- _` / `￣-_` where it is shallow.
- Seldom, only when nothing else of that slope fits: `__ア` `.ｨi「⌒` `_ -ﾆ￣` `⌒)ｈ､`.
- **Not a line when repeated**: `_／`, `／￣`, `￣￣-_`, `￣-＿`, `￣＼`. Not even once: `￣─＿`, a long line led through the head, middle and foot of one row (candidate C59). Nearly level, it is one glyph from end to end, and its change of height goes behind something in front of it.

### Where The Next Stroke Goes (`이음 자리 표`)
X of the lower glyph minus X of the upper one:

| upper | lower and offset |
|---|---|
| `\|` | `八` `-8` before `＼`, `-3` before `/`; `/` `-7`, `乂` `-1` |
| `八` | `＼` `+17`, `/` `-9`, `／` `-17` |
| `人` | `＼` `+17` |
| `/` | `\|` `-1`, `／` `-17`, `′` `-3` |
| `′` | `\|` `-3` |
| `／` | `/` `-9`, `\|` `-3` |
| `ﾉ` | `／` `-18`; never `/` |
| `＼` | `\|` `+15`, `` `､ `` `+15`, `‘,` `+13` |
| `‘,` | `\|` `+8` |
| `` `､ `` | `＼` `+13`, `\|` `+10`, `‘,` `+8` |

**A level edge beside a slash (`가로와 사선이 만나는 자리`, candidate C58)**, when the two stand in neighbouring rows: with the slash at `X`, the level edge begins or ends at

| slash | `＿` in the row above | `￣` in the row below |
|---|---|---|
| `／` | `X+17` | `X-4` |
| `＼` | `X-3` | `X+18` |
| `/` | `X+8` | `X-2` |

Only where the source closes a corner there: on hair, skin and soft cloth many level ends stay open.

Gentle curves: the gap between the two groups on the side the line runs to (running left: from the right end of the lower one to the left end of the upper one), `-` = overlap.

| runs to | upper → lower and gap |
|---|---|
| lower left | `_､ ''｀` → itself `+3`, `／` `-3`; `､丶｀` → itself `-2`, `／` `-4`; `,,. 　　''^｀` → itself `-2`; `／` → `､丶｀` `0`, `__,,.､vヽ`` `-2`, `_､ ''｀` `-3` |
| lower right | `｀`～､、` → itself `0`, `＼` `+5`; `´"''～　,,` → itself `0`, `＼` `0`; `￣＼`, once at the bend, → `＼` `+1`; `⌒)iｯ｡,` → itself `-6`; `＼` → `｀`～､、` `-1` |
| bands | `_ -=ﾆ￣` → itself `-15`; `￣ﾆ=- _` → itself `-14`; `_-￣` → itself `-12`; `_､＜⌒` → itself `-11` |

`_-￣` runs only about `17d` a row, as steep as `／` but softer: lay its `-` on the source line. Beside slashes, start to start: `／` `/` above it `19d` right of its start, `／` below it `16d` left, `/` below it `9d` left.
<!-- /part -->

---

## 5. Things On The Picture

<!-- part: things -->
- **Draw things, not lines (`선이 아니라 물건`)**: there is no colour, no grey and one stroke width, and a viewer has to see at `1x` what each thing is and where it ends. Decide that before any glyph, from the colour picture. Go over the whole picture once, also its lowest edge. Eyes, nose, mouth and chin have their own steps.
- **`things`: three to six**, the hair among them, that will run into a neighbour unless something is done, or that a viewer knows by their outline alone. Do not fill the sheet. For each a `name` of one word, `at` (a point on it, row and dots), and:
  1. `names_it`: up to three ends, corners or straight runs that make a viewer say "that is a ...".
  2. `front_of`, `behind`: the one in front owns the edge they share, the line of the other stops there. Say so when it changes along the way.
  3. `weight`: `plain` (one clean outline) is the normal case; `strong` (more strokes side by side) only when an outline alone will not hold it apart; `quiet` (a lighter mark or a broken line) only when it would drown something that matters more. Dark in the source is no reason for `strong`, pale none for `quiet`. `why`: what goes wrong with `plain`.
  4. `inside`: `blank`, `dots`, `folds` (a few lines in one direction), `repeated unit` or `tone later`.
- **`narrow`: straps, belts, cords, trims**, too narrow to hold a blank, at most four. They go wrong most often, because two thin edges look like two more folds. `between`: what lies on its one side and on its other. `job`: `parts` the two, which would run together without it (`strong`); `steps back`, because it lies on one thing or runs past the eyes or the face (`quiet`); `closes` a thing as its rim (`plain`).
- **`leave_out`**: what is dropped altogether. **`hardest`**: the two things hardest to tell apart, and what will do it.
<!-- /part -->
<!-- part: hair, ear, body, ornament -->
- **Draw what the thing sheet (`things`) says (`물건 표대로`)**: the ends and corners that name a thing come first and stay when small bends go. `strong` puts one more stroke beside the outline in every row, unbroken over the whole length; `quiet` is one thin or broken line, never a blank. Two different things that touch or run side by side do not use the same mark in the same lean, or both read as one. The source line decides the glyph, the sheet only how much of it.
<!-- /part -->
<!-- part: body, bust, ornament, ear -->
- **Draw things lying on each other, not a wire frame (`물건이 맞물리는 자리`)**: where one thing meets another stands a corner or a joint (`[` `]` `┌` `┐` `L` `√` `厂` `八` `/∧`).
  - **A band has two edges and two ends** (collar, hem, strap, cuff, armlet, ribbon), parallel, about `11–20d` apart, the ends closed with a corner. One that the thing sheet calls `quiet` is one thin line.
  - **A strap or an edge that crosses the body**: `][`, `]|`, `] |`, one per row, in one column.
  - **A sleeve, a cuff or a collar that turns**: `┐` or `┘` at the end of the flat line, `√` or `厂` where an upright turns into it.
  - **Ear, earring, choker**: small uprights closed by corners. **An ornament**: all four corners closed, one or two dots of white around it, so that it cuts the line under it.
  - Pieces from the diary, to see how, not to paste:
```text
hairpin 317        hairpin 195          ear and choker 317     two edges of a sleeve 317
 ＼ __┐            ＿｢ﾆ|                :LL　 :|               ] |
＼ L ]=┐           　[ﾆﾆﾆﾆ]             厂[ | :|               ] |
 ＼　 Lへ]          　 〈ﾆ/__｢ﾆ__        ｲ :][ |:ﾉ/             ] |-|
```
  - `[JOINT]` says when a picture has fewer than nearly every diary work. **The number is no goal**: a corner where nothing meets is worse than none; look for a band drawn as one line. `[HABIT]` names a mark used far more than in the diary: usually one slope drawn the same way everywhere.
<!-- /part -->
<!-- part: jaw, body, bust, hands -->
- **Three lines have to live (`반드시 살릴 선`)**: bare skin, the jaw and the bustline run from end to end in the shape the source gives them. Folds and far edges of cloth may stop early, thin out or be left to the eye.
<!-- /part -->
<!-- part: hair, ear, body, ornament -->
- **One rule for frills, braids, fur, chains and beads (`되풀이되는 것은 크기대로`)**: count on the source how many rows one wave, lobe or tuft takes. A thing that tapers passes through all three.
  - **Large**: no pattern, its outline like any other line, each lobe as long and as wide as it is there.
  - **Middle**: the same outline with the lobes made even, or one unit that changes a little from row to row.
  - **One row and less**: one small closed unit, the same in every row at one constant step, its foot at the head of the next.
- **Fur (`털`)**, a layer of its own (`body:fur`, `ornament:fur`). **Large**: clump by clump; the closing mark changes almost every row (`乂` `)` `く` `}` `ノ`), tufts two or three rows high jut out `20–45d` and are cut back sharply: `＼＿彡`, `ー=彡`, `´^''=―`. White fur stays blank inside, with a few short curves at most. Worn over an arm it stands wider than the arm. **Middle** (candidate C29): `}(` in three rows running. **Unit**, `23–31d` wide: straight down `爻x:{` or `爻x}{` in one column; falling left `x爻Ｙ⌒` (`-11d` to `-17d`); falling right `⌒爻うぅx､` (about `+38d`). `爻` is a matter of size, not of colour.
<!-- /part -->
<!-- part: hair, ornament -->
- **A braid goes by its size (`땋은 머리는 크기대로`)**, a layer of its own (`hair:braid`). **Large from two rows a lobe**: both edges with their pinches, and the crossing line from the pinch on one side to the next one on the other; without pinches it reads as a strap. **Middle**: about one and a half rows. **Units for one row or less**: falling right `＼八┐` (`+16d`), `くリ┐` (`+17d`), `┌L]` (`+9d`); upright `}り`, `{り|`, `)}{(`; falling left `厂L/ノ` (`-11d`), `┌L[リ` (`-13d`), `fリ┘` (`-14d`); a chain is `8` in every row. The sides are slanting lines: draw their slope, no `)` or `ノ` thrown at every lobe. `/ / /` side by side still reads as a rope.
<!-- /part -->

---

## 6. Hair

<!-- part: hair -->
- **Hair is strands, not two edges (`머리는 가닥이다`)**: a mass with nothing inside its outline reads as cloth or a board. `3–5` large masses, each made of a few locks that run on as S-curves. Inside long hair run several strands beside each other in the same lean, each starting and ending in another row; on the crown they leave the parting one by one; a front lock carries one or two lines inside, unless it is too narrow for one, and ends in split tips.
  - **Tone first, then the strands inside (`톤부터 정하고 가닥`, candidate C40)**: settle before the hair whether it will be toned. Toned hair of the diary keeps about `27d` between two strokes (`15–45d`). Set each strand so that the gap to the next is a multiple of `3d`, and stays one from row to row (`／` at `-17d`, one dot less than elsewhere, beside `/` at `-8d`; `＼` at `+17d`), and carry the packet down unchanged; moving strokes for the dots afterwards spoils the look (candidate C43). A toned head that turns striped calms down when every second inner strand is left out.
  - **The outline is one arc (`바깥선은 호 하나`, candidate C49)** from the crown to the tip, with one or two bends in it, not a row of equal knees. It may break once: after two or three `＼` one or two rows of `|`, `‘,` or `}`, then `＼` again. The strands inside nest in it, and each bends in another row.
  - `done hair` waits until every long line that `left --part hair` numbers is drawn or explained (`left --leave`). Then it shows up to six places where a stroke goes another way than the source line: redraw, or `--line '1=<which source line, where it goes> => <why the stroke stays>'`, with the numbers `done` has just printed. A line kept in one column on purpose is a good reason, "it looks fine" is none.
- **Parting and crown (`가르마와 정수리`)**
  - **Close the crown with an arc** (`얕은 호와 그릇`) between the first `／` and `＼`; no gap, no flat `￣￣`. Form 4, `／￣ … ￣＼`, stays open in the middle; it also serves where the picture edge cuts the head.
  - **Each lock from its own root (candidate C26)**: where the source shows locks leaving the parting, start each with its own small arch (`／￣＼`, `￣＼`, `へ`), nested row under row, and end a lock behind at the edge of the lock in front. An arch the source does not show is clutter.
  - **Under a hat**, hair starts in the row right below the brim. The hat is drawn after the hair: leave the rows of the hat free, pick `'crown=none=>the hat covers it'`.
- **Dividing it (`머릿결 나누기`)**: around the face no line runs from the root to the tip.
  - **Stop, step aside, start again**: two to four rows, then the line forks or stops, and the next one starts **one row before it ends**, `8–16d` aside, seldom glued on as `／|`. A slight lean goes in short uprights, each two to four rows long and about `8d` beside the last; no chain of `V/` or `‘,` over ten rows. `[RUN]` names what runs through; the outline may.
  - **Crowded or wide decides (`붐비면 진하게, 넓으면 휘고 닫기`)**: ask it place by place, never of the whole head. **Crowded**, many strands beside eye and cheek: solid strokes that fork with `八` in different rows, no dotted marks, no crumbs (`∧` `ﾉ`) between them. **Wide and white**, few long strands: the line bends and comes back (`/` `′` `|` `‘,` `＼`), two edges close in a tip over the collar or shoulder.
  - **`∧` or `‘,`** for a strand that leaves to the right (candidate C48): `∧` at the root on an upright (`|∧`), close beside one other line or before tone; `‘,` alone on white. No chain of `∧` on white. `∨` and `V/` are the mirror image.
  - **A lock is a wide white area** (candidate C27): between two locks stands a close pair, `8–12d` apart for three to five rows (`| |`, `//`), and the white lies beside it.
  - **`八` is a fork, no cap**: it hangs under a line and goes on below. Along the face and at the lower rim it makes a staircase: `|`, then `八`, whose outer leg is the tip and whose inner leg runs in as `＼` or as the next lock's `|`, which forks again a few rows lower. At the last fork both legs are tips.
- **Ends (`끝단 처리`), Hair Tips**
  - **Nothing hangs (`매달지 않는다`)**: a thread that stops in the air looks like a rag tied to the head. Narrow the lock first (`/　／`, then `/／`), let one line remain, and end it on something: a second line that meets it in one point, a fork, a brow, a lash, the ear, another strand. A flick that leaves the outline is **two lines that meet outside** (`＼＿＿／`, `＼` over `／`); too small for two, leave it out. `[HANG]` names a line of two rows and more with nothing beside or under its foot.
  - Let the two edges of a lock run parallel and **meet in one sharp point**: `ﾉ|`, `/|`, `|′`, `ﾉ′`, `八`, `人`, `乂`, `＼/`, `＼` over `￣￣`, `＿_／`. Sharpest is an end where the two draw together, one stops, and the other goes on alone for one more row. Not the same `〈/` on every lock: that is a mop. `＿彡` + `｀¨7` only where a tip flicks outwards.
  - **Tips over the cheek (`볼 위의 머리끝`)**, shapes in H21; `＼_` over `￣￣`, `∧` and `八` do as well. Bend the lock a little if that makes the point sharp.
  - **What comes first**: on the outline an unbroken line before any flick; the flicks go to the lower rim, on empty ground. Neighbouring ends stand at different heights.
  - **Let them flow (`흘려 보내기`)**: a diary picture has `8–17` of `八` `人` `乂` `彡` and `6–15` gentle curves; `check` counts yours, which tells you where to look and is no goal. A curled end closes with a bowl.
- **Twin-Drills / Roll Hair** (`롤머리`, candidate C03): stack closed tiers that shrink downward instead of tracing each highlight: outer tail line → open rim (`／￣ ⌒)` over `(　ノ`) → closed cup `＼＿＿_ノ` → smaller cup `＼＿ノ` → tip `ノ` / `_／`. Mirror the order on the other side. No `＜ ＞` stacks.
<!-- /part -->

---

## 7. Body, Bust, Hands

<!-- part: body, hands -->
- **A limb keeps its shape (`팔다리는 굵기부터`)**: compare its width in three places with the source, for a leg under the knee, at the calf and at the ankle, before you look at single strokes. Two lines close side by side on one limb read as a band: leave out the far one.
<!-- /part -->
<!-- part: body, bust -->
- **Body outline (`몸 선`)**: `5–9` long lines: shoulder down the outer arm, inner arm crease, each garment edge, far shoulder, waist.
  - **No line of the body goes missing (`빠뜨린 몸 선`)**: the crease under the arm, the side of chest and waist, the front edge of a body seen from the side are faint in the colour picture and the first to be forgotten. A slender figure has no swell to build, but it still has these lines, as `body`.
  - **Folds (`옷 주름`)**: only those the source shows and that shape the garment: a fold starts where the outline has a kink (`〈`, `〉`), runs to another edge and stops there (candidate C28).
  - Keep the inside of skin white (candidate C19: a round bust or arm as two parallel bowls, the sides nearly open, only where the source shows no side line).
<!-- /part -->
<!-- part: bust -->
- **A round bust, no octagon (`직선빌런`)**: straight `／` `|` `＼` walls on a flat floor make soft volume rigid. Vary the slope of the side row by row (`／` → `ノ` → `/` → `)` or `|`): here the line really turns, so `ノ` and `)` have their place.
  - **Upper swell**: `､丶｀` (`31d`) → `_､ ''｀` (`31d`) or `_､＜⌒` (`44d`, once) → overlapping `_ -￣` (`34d`), `_ -=ﾆ￣` (`52d`) → `／` → `/`. The first three are **convex-upward (`╭`)**: upper left only.
  - **Side**: turn with `√`, `′`, `叭`, `八`, `人`, `)>｡`.
  - **Parabolic Underbust Closure (`밑가슴 포물선 원호`)**: `__,,.､vヽ``, `⌒〕Iｯ｡,,_` (`54d`), or both in one row, `⌒〕Iｯ｡,,_ __,,.､vヽ`` (`112d`). The `⌒` or `√` that leads into `〕I` stands within `1d` of the descending side curve. A lower right takes `__,,.､vヽ``, `ノ` or `／`.
  - In three-quarter view the two sides stand at different heights. Leave the skin in the middle of the chest white around the Y of the cleavage.
<!-- /part -->
<!-- part: hands -->
- **Fingers & Hands are a case of their own (`손가락은 따로 본다`)**: short lines, close together, that must read as a hand. Slope and joins of `rules line` hold here too, but the source's width, length and lean come before straightening a line, and `)` is common as the end of a finger.
- Traced literally, a small part gives cage bars (`| | |`) and loose `( )`. Decide the one shape the viewer must read at `1x`, close it, then attach the rest.
- **Gesture window first** (heart, ring, V; candidate C02): the closed blank as its own outline, symmetric lobes and one meeting point, with a `clean_zone` and nothing inside: `/⌒＼` + `／⌒＼` → cleft `∨` with `￣)` → sides `＼ … ／` stepping `±17d` → one point. Then the outer line of index finger and thumb parallel to it at about `16d`, on into the wrist.
- **Fingers: the source's proportions first, glyphs last (`손가락은 원본 비례가 먼저`)**
  - Take each finger's width, length and lean from the source, never widen, shorten or re-pose it to suit a glyph pattern: slim fingers can be 11 dots wide and five rows long. A whole hand may be enlarged slightly; keep its proportions. Straighten a bend only while the line stays within about 3 dots.
  - Choose the stroke by that finger's real lean: `|`, `/`, `＼`, or `‘,` when it leans a little to the right and stands apart. When no stroke fits most fingers, the hand is turned too far: stand it as in the source.
  - Keep the fingertips at the heights they have. Draw a second hand behind the first as a close parallel line (tips `｢｢　|` over `|　|　|`). Let one line run from the little fingertip along the palm to the wrist.
  - **Touching fingers share one solid line (`맞닿은 손가락은 진한 선 하나`)**: solid from its first glyph, `￣＼` row under row (`￣￣＼`, `￣￣￣＼`), `|` or `／`. What is closed and what stays open stands in F6.
- **Finger closing table**: two like strokes at the source's own width and length, one small corner at the tip.

    | Finger points | Sides | Tip |
    |---|---|---|
    | up | `|　|` | `┐` on the outer corner, `厂＼`, `┌r`, `｢`, `｢｢`; two fingers side by side `/^|^l` |
    | down | `|　|` | `┘`, `└`, `L`; two folded tips `じ:L` |
    | down-left | `／　／` | `〈_／`, `L／`, `└` |
    | down-right | `＼　＼` | `＼__〉`, `＼__)`, `┘` |
    | up-left | `＼　＼` | `〈￣＼` (the finger comes out about 35 dots wide), slim `〈＼` |
    | sideways, one row | none | `(￣__／`; also `につ`, `と二`, `と⌒` (candidate C13), once per hand at most |
    | thumb across the palm | `/　/` | `へ` |

  - Also closed: `乂ﾉ`, `〈〉`, `<>`, `|/`, `}`, `Lﾉ_ﾉLﾉ`, `_へ`. No perfect rectangles.
  - Knuckles of folded fingers: `へ`, `へ＼`, `⌒)`, or one `/＿＿.__ ノ` over two fingers. Leave them out where they do not read. Nails only when dark: `--` on top, `i:i:/` as fill (with the tone), `└` below. Rings replace the side line for one row: `)]`, `r㍉`, `V」`.
  - Fingers too small to draw one by one may be one lump (candidate C01), attached to the bottom line of the hand: `＼_)_)_)` or `(_ﾉ_ﾉ`. No lone `乂`, no stray `( )` on the back of the hand.
- Then measure: `aa_tool.py check --aa <aa.txt> --lineart framed/lineart.png --zone "<r0>..<r1>:<x0>..<x1>"` (`canvas export --out-aa` writes the text): `[FIT]` is the distance, `[ANGLE]` the share of strokes that cross the source line. Being closer than the artist is no goal, so judge the shape at `1x`.
<!-- /part -->

---

## 8. Ears, Ornaments, Small Things

<!-- part: ear -->
- **Ear**: a small one is only `{:`; a larger one `〈⌒‘,` + `＼:_〉` or `|rう　〉`; never stuff `ぃ` inside. Long elf ears: one closed outline, tip first, no inner detail that breaks it.
<!-- /part -->
<!-- part: ornament, ear -->
- **Ornament (`장식`)**: at source size, attached to what carries it. Draw the line under it first; then `canvas clear --part <that part> --zone` takes out the pieces that lie wholly under the ornament, so that the line stops at its edge, and that part is `done` once more. Metal, small accents and narrow dark cloth may carry `///`, `-_-_` or `|=-|=-` inside, as strokes, not as tone.
- **Hats (`모자`, candidate C21)**, `--part ornament:hat`, after the hair: a brim is two long shallow curves of tapering bands, climbing `_ -=ﾆ￣`, falling `￣ﾆ=- _`, the flat stretch as one unbroken `￣` run, with no lone `_` or `＿` standing off its end. Close the two tips with `(`, `{` or `／` `＼`; the crown rises from the brim as one arc.
- **Small Props: one readable sign, attached (candidate C17)**: traced literally, a small thing gives cage bars and loose `( )`. Decide the one shape to read and close it, at source size while it reads; turn a prop that is too small into one sign the reader knows at `1x`, and leave out what does not read. Of many small ones draw fewer and bigger. Start with what names it (candidate C34): a ribbon with its knot, a small flower with its centre (`＊` `＠` `の`), then as many loops, tails or petals as the size holds: petals above `Ｙ⌒Ｙ`, below `人`. Large ones petal by petal. In a clump of ribbons and lace close every piece, but do not keep every curve.
  - Signs: bow `((⌒]||[⌒))` over `¨¨||[¨¨`; round earring `Ｙ⌒Ｙ` over `ﾉ(り`; drop earring `∧` over `乂`, hung from an `r` hook; bracelet `乂__ )X(＿__彡` with `冖＾冖` under it; beads `8`; star `☆`; heart straw `/⌒ Ｙ` over `((⌒ }}`; thin rod `_-_ｱ` repeated at about `-11d`.
<!-- /part -->
<!-- part: ornament, ear, body -->
- **Thin Tapering Things (ears, thorn crowns, belts)**: a band whose bars change height inside the row: `_ -=ﾆ￣` rises, `￣ﾆ=-　_` falls. Falling above, rising below gives a closed pointed ear: `{￣￣ﾆ=-　_` over `乂__　_ -=ﾆ￣`. Spikes sit on the band as `￢￢`, `/|`, not beside it.
<!-- /part -->
<!-- part: ornament -->
- **Ribbon Bow (`4` rows)** (candidate C04): `／￣＼ ／￣＼` / `〈＿＿_(_)_＿＿〉` / `／ ／＼ ＼` / `＼_／ ＼_／`.
<!-- /part -->
<!-- part: ornament, body -->
- **Small angular pieces** for horn plates, ribbon knots and pleated cuffs: `_､rf〔`, `厂` `┐` `┘` `└` `く` `〉` `〈` `) (`.
- **Bead lines (`구슬 줄`, candidate C31)**: pearls, thin chains, narrow cords, the tiny white frill on dark cloth, as a layer of their own (`ornament:beads`, `ornament:chain`; there these joins need no `--new`).
  - **Every mark stands at its own height in the row** (dots from the top): `ﾟ` `2`, `'` `4.5`, `・` `6.5`, `*` `8`, `o` `10.5`, `｡` `12`, `,` `14.5`. Follow the line and take at each place the mark that stands there: falling `ﾟ'*｡,` over `ﾟ''+ ｡,,_`, rising `,,｡*''ﾟ`, hanging `ﾟ'*｡,_,,｡*'ﾟ` or `‘''・**++**・''’`. The next row begins where this one ended.
  - Steep: a short piece in each row, `｡*''"` over `,+ﾟ` over `,:ﾞ` over `,ﾟ`, or `8`. Bigger beads `｡` → `o` → `O` → `○`; higher than one row: an outline of brackets. `[BEAD]` names a row that goes up and down more than once.
- **Frills and lace (`프릴`): repeat one small closed shape, do not trace.** Look at the source for height, width and direction, then turn it off: the shape may leave it here. A layer of its own (`ornament:frill`, `body:frill`), whole edge in one patch. Its height in rows decides the way (in brackets where the next row stands):
  - `0.5` row: laid on like a tone, `rf|0|ぅ`, `い㍉`, `rf`.
  - `1` row, upright: the same unit in every row, one straight under the other, `廴|0|_ソ`, `ζ|0|ζ`, `廴｝ 　 {__｝`.
  - `1` row, along a slanting edge: one unit going on, `ノ⌒)┘` (`-11d`), left edge `廴ハ` (`+6d`, more towards the hem); or two taking turns, right edge `ア⌒ﾌ` and `ノ__..ノ` (`-9d`, then about `-16d`).
  - `1.5`–`2` rows, the hardest: one unit out of `ノ` `⌒` `乂` `ﾉ`, changed a little from row to row while the frill grows, such as `r㍉` over `/⌒)` over `ﾉ⌒〉` over `L /` (`-11d`, `-11d`, `0d`). A run of `√` may set the edge first, then the arcs.
  - `3` rows and more: keep the outline, simplified, one arc for each wave, `／⌒＼`, `ノ⌒＼`, `乂__ノ`.
  - **Closed on all four sides, and each unit touching the next (`네 면을 막고 서로 잇기`)**: arcs left open run together into a lump. So nothing like `` ｀`～､､ `` or `_､-‐-冖冖─` inside it, and no `V/`, `寸` or `(:)` at its lower right: end that side with one line. `[FRILL]`.
  - **Shallower than one row (candidate C32)**: where the cloth will get a tone, its end stands for the inner edge, so draw the outer one alone. From about `15d` on both edges, white between them. Where the waves differ in size along a steep edge, one mark per row that changes with them (`て` `弋` `〉` `廴` `(`). The joints `r～`° and `～t_`° (candidate C35) are only for a wavy edge.
  - The line inside a fold is one single line. Keep one unit as long as the size allows, and change it where a ribbon, an arm or a fold covers the place.
<!-- /part -->

---

## 9. Tone

<!-- part: tone -->
- **Tone says which object this is, not how bright it is (`구분 > 명암`)**: an AA has only a few textures and no gradient between them, so its tone tells objects apart. One object keeps one tone from edge to edge, also where the source shines. A stroke or a small ornament is never given up for a fill.
- **Shading is the exception (`shade`)**: only where a voluptuous body is shown on purpose, a few faint dots along the spine, a shoulder blade or the underside of a curve, as a line weaker than a line. Never on a face.
- **Only after the user has approved the line-art.** Copy `stage1.json` to `stage2.json` before `rules tone --file stage2.json`, then give the first patch `--part tone:<object> --approved '<what the user said>'`. The words go into the check list, so never write an approval that was not given. Eyes, jaw and mouth are locked from then on.
- **Order** (`rules tone` → `pick tone` → `gaps` → `fill` → `canvas set --part tone:<object>` → `done tone`):
  1. **List the objects first**, also the ones that stay blank: `pick tone --file stage2.json 'coat=ﾆ=>why' 'hair=i:=>why' 'face=blank=>why'`. **Decide by colour first**: dark hair and dark clothes get a fill, light ones stay blank or take the thinnest dots where they must come apart from a neighbour. Use at least two tone textures where more than one object gets a fill.

     | Name for `pick` | For |
     |---|---|
     | `blank` | face, bare skin, white cloth, narrow trims, small ornaments: always |
     | `. . .`, `: : :`, `.: .:` | light coloured hair, thin cloth |
     | `::::` (drawn also as `.:.:` or `.::.`) | coloured or dark cloth, also dark blue; the usual choice |
     | `;';'` | lace, mesh, cloth one sees through, beside a cloth of `::::` (candidate C33) |
     | `ﾆ` (`ﾆﾆ`, `ニニ`) | black or dark cloth, above all beside something in `i:` |
     | `i:` (`i:i:`) | belongs to black hair and other things that are really black: nothing leads over to it from its neighbours |
     | `shade` | the exception above |

     `///`, `-_-_`, `\|=-\|=-` are no tones: they are drawn with the ornament, in the line-art.
  2. **Black on black (`검은 것끼리 겹칠 때`)**: one the `=` family (`ﾆ`), the other `i:`.
  3. **A line stands between two objects (T2, T3)**, also between two blank ones. A change of tone alone is no border. Beside a dense tone a soft stroke vanishes: take `V/` (over several rows), `＼`, `/`, `/∧`, `|`. The `=` family needs a closed border: never end it with `=` or `=-`, cap top and bottom with `￣￣` / `＿＿`. **A dark band one row high** (candidate C50): tone in place of its lower arc, its edge one row down as `￣￣`. `[LOST]` names approved strokes the tone took: close those edges.
  4. **Find the places**: `aa_tool.py gaps --file stage2.json` lists every space between the lines with its middle `x`, its width and the colour of the source there. Go through it with the picture beside you, object by object, also the folds and strands. Where an object has no line on one side, close its outline first (`body`, `ornament`): only that line.
  5. **The tone reaches the line**: `aa_tool.py fill --file stage2.json --object coat --at '5..9:330,400;10:350' --out patch.json` cuts each stretch to the dot and names every gap that does not come out even. A row left blank tears a hole into the object. A tone may thin out for its last two or three marks (`:::. :`) where cloth fades into light.
- **Leftover dots (`ｉ → 반각 공백 → 획 1도트`)**; `fill` does this by itself: **1.** change the tone itself (`i` → `ｉ` `+1d`, `ﾆ` → `ニ` `+5d`, one more `:`); **2.** **one halfwidth blank ` ` (`5d`)** at the right end, inside only in loose dot tones; **3.** let the stroke beside it give way by `1d` (or `|` and `l` trade places); **4.** only where that stroke must stay, a blank at both ends.
  - **`i:i:`**: divide the gap by three. `1d` left: one `ｉ`, among the last three marks (`:i:i:ｉ:`). `2d` left: one blank on the right, or two `ｉ` where it must touch. Along a straight edge repeat the same make-up in every row.
  - **`.: .:`**: `.: ` is `11d`, exactly one `　`. It touches both strokes where the gap is `11n` or `11n+6` dots wide. A small remainder goes to the right end, a large one is spread as single `. `.
  - **`::::`**: `2d` left → one blank on the right; `1d` left → step 3, then 4. **`ﾆﾆ`**: `3d` left → close the right end with one `:` (`ﾆﾆﾆ:|`). **`:.:.`**: ` ` for one `:` is `+2d`, ` ` for one `:.` is `-1d`.
  - **A line that hardly leans, inside a tone** (candidate C41): move `l` by one whole `:` in every row, `-3d` or `+3d`.
- **Look at `1x` and count the objects you can tell apart** without the source. If one falls into two or two run together, change the tone of one, never the shape. Then `aa_tool.py check --aa <aa.txt> --lineart framed/lineart.png`: `0` hard errors, and no message that the approved line-art did not have.
<!-- /part -->
