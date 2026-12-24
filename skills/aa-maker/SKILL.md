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

East Asian AA (2ch / Yaruo / 어장식 아스키 아트) is **variable-width vector-like line art** at `16px` (`12pt`) and `18px` line height in **`HeadKasen`**. The font comes with this skill (`resources/HeadKasen-Web.ttf`); everything is drawn and measured with it, no other is needed. Tell the user to view the AA in it at `16px` / `18px` ([github.com/Da1eth/HeadKasen](https://github.com/Da1eth/HeadKasen)). Never produce Western density-shaded ASCII (`@#%*+-:.`) or monospace-aligned blocks.

**This file cut in the middle, or its Korean broken?** Read it again in pieces, as UTF-8.

**This file says how the work goes. How each part is drawn stands in `aa_tool.py rules <part>`**, and only there.

---

## 0. Order Of Work (`작업 순서`)

**After a summary of the conversation, trust this section**; the rest of this file is gone or old. Run `aa_tool.py steps --file stage1.json`, which names the next step, and `aa_tool.py rules <part> --file stage1.json --full`, which prints the current rules. Framing, eyes, parts and reasons live in the canvas file, not in the conversation.

1. **Line-art**: a clean black-and-white line drawing in the exact pose of the source (§2 Step 0). None at hand: `frame` draws one out of the colour picture; open it, and when `frame` prints `[SOFT]` get a clean one first. What the line-art does not show, nobody draws.
2. **Eyes, which decide the size**: `eyetype` (look, say what is there) → `eyespot` → `eyespot --move N` → `frame --spot` → `eyeparts` → `rules eyes` (`--marks`, see 3) → `canvas set --part eyes` → `face --eye-l --eye-r` → `done eyes` → `review eyes` by the user or someone who did not draw them. Other canvases refuse eyes.
3. **Every other part, one at a time**: once before the first of hair, ear, ornament, body, bust and hands `rules line --file` (how any line is drawn, everywhere); then for each part `rules <part> --file` → the same with `--marks '<the read marks from the printed text>'`, which opens the part → `pick <part>` (jaw, hair, bust, hands) → `strand "x,row x,row" --part <part>` for each long line: what has its slope → `canvas zoom --try` → `canvas set --part <part>` → `done` and `review` (every part but the ear). Order: jaw (`face --jaw` first) → nose and mouth → `things` (what the lines have to tell apart; `body` and `ornament` wait for it) → hair → ear, body → bust → hands → ornament.
4. **`x0,x1,lower_row` of an eye** (`face`, `parts`): where its lash string starts and ends in dots, without the outer corner `込､` / `ﾉ`, and the row of its iris.
5. **What goes under which name**: brows `eyes:brow` (before `done eyes`), nose and mouth together `mouth`, neck, shoulders, arms and clothes `body`, hat, horns, ribbon and jewellery `ornament:<name>`, hair in layers `hair:crown`, `hair:bangs`, `hair:side`, `hair:long`, shading `tone`.
6. **Closing sweep and hand-over**: `left` (long lines of the source that nobody drew: draw them or say why not), `check`, the sweep (§2 Step 3), then `canvas export`: no review of the finished whole, the user judges that. Give the user the AA together with `<name>.check.md`. While that list says `미완성`, say that the AA is not finished and what is missing.
7. **Tone only after the user has approved the line-art**: until then `canvas set` refuses it. Hand the line-art over with one line that says which areas would get which tone, and ask whether to go on. Then `rules tone` → `pick tone` → `gaps` → `fill` → `canvas set --part tone:<object>` → `done tone` → `review tone`.

**Another size or height means a new canvas**: `frame` again with a new `--file` and a new `--out-dir`.

**One hand draws, somebody else looks (`그리는 손 하나, 보는 눈 따로`)**: draw the whole picture in this conversation; each part goes to a reviewer who did not draw it once it is `done`. One reviewer may take what belongs together: jaw with nose and mouth; clothes, bustline and hands; the ornaments. **One look, one repair**, then go on; name the weak places at hand-over, the user judges how it reads. Keep notes beside the canvas (what lies in front, long lines and their bends). Only when the user asks for the workflow (`워크플로`, Claude Code) call the Workflow tool with `name: "aa-craft:aa-by-parts"` and `args: {tool, dir, source, canvas, python}` after step 2; it is far slower.

When the tool refuses, do what it asks or tell the user; never edit the canvas `.json`, write a script that places the whole picture, or draw a part from memory. Widths of single glyphs, and marks that are no lines (read once, before the first part): [references/vocabulary-and-parts.md](references/vocabulary-and-parts.md). What makes a finished work read well: [references/aesthetics-and-examples.md](references/aesthetics-and-examples.md).

---

## 1. Dots (`도트`)

`rules` prints what holds in every part: blanks, even steps, glyphs that are no lines. Beyond that:

1. **Why some glyphs are out**: old boards show the AA in `MS PGothic`, so only glyphs of the same width there are used; the tool knows the list. For `Y` take `Ｙ` (`10d`) or `Υ` (`16d`). The backslash turns into a Yen sign. No Unicode thin spaces, no circled letters.
2. **Width dots**: `　` and ` ` alone cannot make every width, so one `:` or `.` beside a stroke is normal, also in line-art. `:` melts into an upright, `.` hides before `/` `／` `√` and after `＼`; before `＼` `‘i,` `‘,` `￣` it shows as a speck, so be `1d` off there instead. The solver does this by itself.
3. **One-Dot Line (`1도트 라인`)**: steps from row to row differ by `1d` at most; `2d` is the limit. Every `rules` printout opens with how a line keeps even.
   - **Repair in this order**: move the token; swap `|`↔`l` or `i`↔`ｉ`, one dot each; move its left neighbour; only then a width dot. `canvas spots --file stage1.json --row R --x X` lists the places around one glyph with the dots each needs.
   - **When to spend a dot (`점을 쓰는 기준`)**: on a vertical already at `1d` off, on a diagonal at `2d`. Aim every row at the ideal straight line, not at the row above. Leave `1d` alone when the repair would put a dot on skin or white hair; `/∧` next to a tone may be off by `1–2d`.
   - **Place first, dots second (`자리가 먼저, 맞춤 점은 그다음`)**: never leave a stroke `1–2d` off to save a dot.
   - `canvas tidy --file stage1.json --part hair --out sheet.png` (candidate C24), before `done`, moves strokes by `1d` and chains of diagonals by up to `2d` to places that need no dot: compare before and after at `1x`, then `--save`.
   - **Only the dots, not the shape (`도트만 맞추기`)**: for a finished AA whose lines jitter, `aa_tool.py align --aa in.txt --lineart lines.png --width <dots> --keep "15..17:395..645" --clean "17..24:435..620" --out out.txt` slides glyph runs by at most `3d` and changes no glyph. `--keep` the eyes, mouth and ornaments of two rows, `--clean` the skin. See that no `:` multiplied beside uprights. Keep the original unless someone who did not draw it picks the aligned one, both unlabeled at `1x`; so far nobody did.
4. **Left margin**: the blanks at the start of a row cannot make every width below `54d`, so when the left outline starts there, shift the whole picture right by `33d` before the first glyph.
5. **Read before you draw (`그리기 전에 규칙부터`)**: single words, `[read mark 2 of 5: tulan]`, stand scattered through what `rules` prints, the last one at its end. A print that was thrown away, cut off by the shell or filtered lacks some of them and does not count as read. A passage that several parts share is printed once per canvas and later only named; `--full` prints everything again: use it after a summary of the conversation and in every fresh helper. `canvas set --part <part>` refuses the patch when the marks were not handed in, when the rules changed since, or after two hours. Never search the output for the marks alone.
6. **The artist's vocabulary**: `canvas set` refuses a cluster that joins two glyphs the artist never put side by side. Look for the form in `rules`, `parts` or `suggest` first; a shape that is really needed passes with `--new 'cluster=>reason'`, and the user hears about it.
7. **The canvas carries a seal**: once it was changed outside the tool, every command refuses it. Put the last good copy back, or run `canvas adopt --why 'reason'`, which clears all answers and reviews and names the change in the check list. If the tool is in the way, say so instead of going around it.

---

## 2. The Steps In Detail

Run [scripts/aa_tool.py](scripts/aa_tool.py) (`python` / `py -3`) relative to this skill folder. In Antigravity a conversation without a project may only `write_file` into its own artifact folder: keep canvas, patches and exports together there. In ChatGPT on the web the work folder may be gone after a pause: after each part give the user the canvas and the framed pictures, and go on from those.

### Step 0: Line-Art (`나노바나나 단순화 흑백 선화 추출`)
A line drawing in the size of the source, checked by laying it over the source. With an image tool that keeps the pose (Nano Banana, the `image-generator` agent of Antigravity), use it. Without one, write the prompt from the four points below and ask the user to run it and send the result back; or trace a lines-only picture yourself, long lines first, which also makes you see the picture. Lines that `frame` draws out of a clean, flat-coloured picture will do; smeared ones will not.
1. **The same pose and place to the pixel**: no re-posing, no re-cropping, no levelled head.
2. **Black outlines of about `2px` on white**, dark parts (gloves, choker, bows, dark hair) left white inside.
3. **No edges that are none**: no hair shine, shading borders, blush, soft wrinkles or background.
4. **Important openings clear**: nothing inside a hand-heart or a ring, no loose single hairs.

### Step 1: Eye Type (`eyetype`), Eye Spot (`eyespot`) & Framing (`frame`)
First `eyetype`: a box around each eye, open the sheet, answer what it asks. Then enlarge each eye with a pixel grid and read off, left to right: the upper lid along the **middle** of the dark lash band (6–10 points; its upper edge would push every lash too high) and the edge of the iris (6–8 points, from the upper left round the floor to the upper right). Then:
```bash
python "<skill_dir>/scripts/aa_tool.py" eyetype --image "<picture>" --box-l "x0,y0,x1,y1" --box-r "x0,y0,x1,y1" --save "<scratch>/spots.json"
python "<skill_dir>/scripts/aa_tool.py" eyetype --save "<scratch>/spots.json" --mood "<who this is, what the look says>" --is-l "open=.. corner=.. gaze=.. lean=.. lash=.. under=.. iris=.. shine=.. rows=.. job=.. => ..." --is-r "..."
python "<skill_dir>/scripts/aa_tool.py" eyespot --image "<picture>" --lid-l "x:y,x:y,..." --iris-l "x:y,x:y,..." --lid-r "x:y,..." --iris-r "x:y,..." --save "<scratch>/spots.json" --out "<scratch>/sizes.png"
python "<skill_dir>/scripts/aa_tool.py" eyespot --move <N> --save "<scratch>/spots.json" --out "<scratch>/moves.png"
python "<skill_dir>/scripts/aa_tool.py" frame --spot "<scratch>/spots.json" --take <N> --why "<what you saw>" [--eye-row <R>] [--lineart "<line-art>"] --dx <DX> --cols <W> --rows <H> --out-dir "<scratch>/framed" --file "<scratch>/stage1.json"
python "<skill_dir>/scripts/aa_tool.py" eyeparts --file "<scratch>/stage1.json"
```
- **The size comes from the eyes (`눈 자리 먼저`)**, never from arms, width or row count that should also fit, and never from an earlier attempt. One eye of two rows is about `42–55d` wide, one of three rows about `80d` (`--scales low,high,step` makes `eyespot` look there). A standing picture cropped at the waist then comes out at about `500–590d` and `32–36` rows, a landscape cut at the chest wider and lower. If the body runs out of the canvas, enlarge the canvas or crop the body.
- **Open `sizes.png`, then move two or three promising sizes and open those sheets too.** A few dots up or down decide whether the row split falls between lash and iris on both eyes; the two eyes may sit on different rows. The numbers only sort: compare the eyes at real size, and see that the mouth can sit inside one row and the chin closes on its row. `[EDGE]` means the best size lies at the end of the range: go on in that direction. Start unturned; `--turns=-6,-3` only when nothing fits (candidate C16: a turn moves every other line; `aa_tool.py tilt --lineart ... --box hair:... hand:...` shows how much of each part stays on strong strokes).
- `frame` writes `color.png`, `lineart.png` and `grid.png` with **two pixels per dot** (halve an X that you read off the picture; `grid.png` has dots and rows written on it), starts the canvas on them, and prints where the eyes now lie. Use those rows, not the ones on the `eyespot` sheets; `--eye-row` moves the lash row, `--dx` chooses which part of the picture shows. `[SOFT]`: the picture itself is soft or glowing, strands and folds are easily overlooked, so get a clean line drawing first, or go through `lineart.png` piece by piece.
- **`[SIZE]`**: two-row eyes on a very tall canvas leave most of it blank. Crop the body, or decide now what fills the wide places, and tell the user (candidate C25). The eyes stay as they are.
- **What the eye steps cannot measure (`도구가 못 재는 눈`)**: at three rows and more judge the lash on the overlay. One visible eye, a profile or closed eyes: `frame --scale`, answer `eyetype --file` (it also shows how a closed eye is built), then draw with `--break 'E1=>only one eye shows'`. Hidden eyes: `skip eyes --why`. Tell the user that these parts were not measured.
- Single lashes: `aa_tool.py lash <strings...> --line "x:y,..." --row <N> --out sheet.png` prints the angles and the distance from the lid.
- For looking only: `phase` (row splits at several `--dy`), `grid` (trace grid), `trace` (ink vectors per row), all with `--eye-box "<x,y,w,h>" --eye-row 12`. Their coordinates do **not** match a canvas made by `frame`.

### Step 1b: Measure Areas & Look Up The Artist's Own Parts (`region`, `parts`)
```bash
python "<skill_dir>/scripts/aa_tool.py" region --image "<scratch>/framed/color.png" --rows <H> --seeds "<x,y;x,y>" --out "<scratch>/region.png"
python "<skill_dir>/scripts/aa_tool.py" parts --eye-l <x0,x1,lower_row> --eye-r <x0,x1,lower_row> --rows 1..5 --zone le,mid,re --sheet "<scratch>/faces_like.png"
```
- **After `frame`, give every command the pictures it wrote** (`framed/color.png`, `framed/lineart.png`), without `--eye-box` or `--dy`: they are framed already. `region` and `suggest --lineart` also take `--rows <H>`, the row count of the canvas; `check --lineart` takes `--total-rows <H>`, needed only for a picture that `frame` did not write.
- `region` prints, per row, the X span of one flat-coloured area (skin, hair, cloth), so cheek, jaw and hair borders are read off instead of guessed. Open the overlay first: gradients and blush can cut the area short.
- `parts` shows what the artist's own finished faces put at each row beside and below the eyes, and renders the four most similar ones. It only proposes: **never paste a found face**.

### Step 2: Part By Part On The Canvas
- **Steps nobody can skip (`건너뛸 수 없는 순서`)**: every part but the ear has numbered rules; jaw, hair, bustline and hands also a list of forms. Nose and mouth, clothes and ornaments have no forms: leave out `--sheet` and step 2.
  1. `rules jaw --file stage1.json --sheet forms.png`: read the numbers, **open the sheet** (diary pieces at real size), then hand in the read marks: `rules jaw --file stage1.json --marks '...'`.
  2. `pick jaw --file stage1.json 'chin=4=>what the source line does there' 'left=1=>...' 'right=2=>...'`: choose before drawing. Outside the list: `'chin=<shape>=>reason'`; not visible in the picture: `'under=none=>reason'`.
  3. `canvas set --part jaw --patch-json p.json`: the whole part in one patch (both eyes, both hands, the whole hair). Refused when a chosen form is missing or a numbered rule is broken.
  4. `done jaw`: the first call makes a picture to look at and asks; the second takes `--answer 'J9=R17 ＞　 __ 　＜ => what you see'`. The shape must stand in that row. Shapes with `'` or a backtick: answers one per line in a UTF-8 file, `--from <file>` (also for `review`).
  5. `review jaw --by ...`: the first call draws the picture and asks, the second takes `--verdict 'J9=fix R17 ＜ => what is wrong'`. Tell the reviewer the full path of `aa_tool.py`, the canvas and the framed pictures. It is somebody who did not draw it: agent `aa-reviewer`, which the Claude Code plugin calls `aa-craft:aa-reviewer`; in Codex and ChatGPT a sub-agent spawned with `fork_turns: "none"` (by default it takes over this conversation and is no outsider) that reads [references/reviewer.md](references/reviewer.md) first; another chat; a person. Never review your own part.
- The next part stays shut until `done` (the jaw until the eyes are also reviewed), and shuts again when a reviewer says `fix`; `steps` shows where you are.
- **Eyes** are refused when the lash leaves the lid by more than about `4d` or the iris ends more than `5d` off the drawn one: go back to size and height; `--break` with a reason is the last way out.
- **Hair** is one part with layers. Plan the edges with `strand --out-patch`, add crown and tips to the same file. Later corrections go layer by layer: `--part hair:bangs` with only the new strokes takes over those they lie on; a second `--part hair` patch replaces everything unlayered in the rows it names.
- **A part the picture does not have**: `skip bust --at 'r0..r1:x0..x1' --why` (a slender body or clothes that hide it: do not invent a bustline), `skip hands` likewise, `skip ornament --why`. The first call shows which lines the source has in that place, the second one skips; side of the body and crease under the arm are then drawn as `body`.
- Breaking a rule (`--break`), drawing out of order (`--early`) and skipping need a reason, which `canvas export` writes into `<name>.check.md`. That list says that rules and reviews were kept; `통과` never means that the picture is beautiful.
- **One part at a time (`부위마다 따로`)**: a patch replaces only what its own part drew in the rows it names. It refuses to land on another part's ink; move yours, or `canvas clear --part hair:bangs` / `--zone` first. `canvas show` prints the whole picture as it stands.
- **See it on the source (`원본에 겹쳐 보기`)**: `canvas zoom --rows r0,r1 --x x0,x1 --base color|lineart` shows source under AA, AA alone, and `1x` side by side. `--try variants.json` (`{"name": {"15": [[x, "tok"], ...]}}`) draws variants below each other without saving: choose at `1x`. A patch file works too; with `--part` it stands in place of what that part has now.
- **Save what you looked at (`본 것을 그대로 저장`)**: `canvas set --patch-json variants.json --take <name>` saves that variant unchanged. Every `canvas set` writes `<canvas>.change.png` with the source, the state before and the state now: open it, and when the whole looks worse, go back to `<canvas>.before.json` instead of patching on.
- **After the face show it to the user.** `canvas lock --zones "<r0>..<r1>:<x0>..<x1>" [--from-aa approved.txt]` pins only what the user has approved, also the blanks in it; `canvas lock --clear` opens all locks.
- **Seldom needed**: `canvas audit` (joints against the line-art; corners show up there too), `fit-curve` (one long curve over several rows), `pad` (blanks for one width), `line` (diary pieces for a long source line: single places at most).

### Step 3: Closing Sweep (`마무리 훑기`)
Before showing anything, look at the picture alone on white (`canvas export --out-white`) and walk the outline once, right edge first: close broken strokes, missing parts and unfilled tone, delete leftover specks. `[EDGE]` in `check` names rows that end far short of both neighbours: close each or leave it on purpose. A row patch can silently drop a neighbouring stroke (candidate C14), so compare with the render before it.

---

## 3. Growing This Skill From Finished Work

Patterns marked `candidate C##` rest on one picture or on statistics alone: offer them as options, never enforce them. Only when the user asks to improve this skill, read [references/rule-ledger.md](references/rule-ledger.md) and:

1. **Record the picture** in `cases/<date>_<name>/` of the source repository (two folders above this skill's real path; an installed skill folder may be a link, so resolve it first; `tests/` is there too): canvas before/after, patches, and what the user approved or rejected. In a shared repository, leave out the source picture and any line-art taken from it, and write down what the user meant instead of quoting the chat.
2. **Correct without growing (`글을 늘리지 않고`)**: a rule stands in one place, `references/rules-by-part.md`, marked with every part it holds for. First look whether an old sentence already says it and mend that one. Evidence, counts and dates go into the ledger, not into the rule. What the tool refuses by itself needs no sentence.
3. **Change 1–3 rules at a time** and log each in the ledger. A new rule starts as a candidate; it becomes confirmed when the user says so or it holds in other pictures. Rejected ideas stay listed with the reason.
4. **Put a new rule where the next picture meets it**: a check in the tool first (`resources/steps.json`), the part's passage second. Its ledger entry must say how it is kept (`지키는 법:`).
5. **Ask the artist what a part is.** Statistics show where glyphs occur, not what they depict. When a finished work from the same source exists, compare with it first, part by part.
6. **Look before you count**: render a few works of a collection and look at them; the texts are plain, so never strip `<...>` from them. Check at what scale works were drawn before turning a pattern into a number (X08, X09).
7. **Run `tests/regress.py`** before and after the change, then commit. For a change in drawing style, show old and new results unlabeled with `tests/blind_ab.py` and keep the one the user picks.
