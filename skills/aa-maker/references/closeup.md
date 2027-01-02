# Small things: read at ten times, set character by character

Long lines are paths, and the engine writes them. **Hand, cuff, the lobe of a frill, bow, clasp, crown, jewel, foot, the tip of a lock, and every place where three edges meet are yours**, one character after the other: read each **alone, every row to the dot, and choose the character by where its ink runs**.

**An edge that runs on through four rows and more is a `line`, also in a window at ten times.** Ten times enlarged you see one row at once and set each stroke on its edge; nobody sees any more that six of them are one line. Five pictures were drawn that way from head to foot, 890 single pieces and hardly a `line`: every stroke lay on the source, and at real size the figures had fallen to pieces, the dotted lines first. The same pictures had stood before, with 30 to 65 lines. So the reading at ten times gives you **points for a path** wherever an edge runs on, and characters only where something closes, turns, meets or ends within one to three rows. `[STACK]` in the notes of `make` names edges that were written piece by piece.

## 1. The way

**Window by window.** When the long lines stand, cover the whole figure once with windows of at most 150 dots x 6 rows, from the head downwards. In a window where nothing small lies, say so and go on.

1. **Open it**: `T look --dir D --rows 17,22 --x 130,280 --out D/w1.png`. Without `--zoom` the tool enlarges as far as one sheet allows, 10-12 times for such a window; `[SMALL]` means the window is too large, and names the sizes that are large enough: `try` and `look --aa` show the part three times, so their windows are narrower (84 dots by 14 rows) or lower (260 by 4). Look at the picture first, then at the ruler. Name what is there, from front to back.
2. **Read every row before you choose anything**, and write it down (`D/lines.md`): which edge passes, at which dot it **enters** the row at the top and at which it **leaves** at the bottom; which edge ends, turns or closes in this row, and in which part of it (top, middle, bottom); where a flat edge lies.
3. **Decide what goes**: one mark for each thing (what it has to do: glyphs.md 3). An edge that a neighbour already draws is not drawn again. Two edges less than 5 dots apart are one.
4. **Ask for the group first, then for single characters.** Where a stroke bends, closes or meets another within one row: `T corner --dir D --strokes "x,row x,row x,row; ..." --out D/c1.png` with the points you read in 2. It lists the groups of finished works (diary and master) that lie on these strokes, with the number of works; take the one that draws every edge that is there and none that is not. **In these hands a small round thing is a corner and a stroke, not a curl**: an underside `＼＿ノ` `＼＿／` `＼__/` `＼_/` `L／`, a cap `/￣＼` `／￣＼` `／⌒＼` `-‐━‐-`, a round corner `⌒＼` `￣＼__`, a line that runs out flat `＼__`.
   **The old manner of the boards comes out of memory and out of no work**: `,.-` `,-､` `｀ー-` `ー-､` `''ー` `ヽ､_` `ゝ_` `{ー` `‐'´` stand in none of 400, and in half of the small pieces of four of our pictures. A piece with one of them is not drawn, nor are more than four small groups that no work has; the message names what finished works have with ink in the same place. That is a hint, no choice: they drew another line. Read yours again, then ask `T corner`. Cutting the curl into two `put`s side by side makes the same curl (`[HABIT]` reads the finished text).
   **A single stroke: the character whose ink runs there.** `T ink '{ ﾉ 厂 〈'` (in Git Bash with `MSYS_NO_PATHCONV=1` before the command when a `/` is among them) prints where the ink of a character runs inside its cell, `T ink` alone lists the master's edge characters by what they do, `resources/examples/ink.png` shows them enlarged. x of the character = dot of the edge minus dot of the ink. Two or three edges within 16 dots: **one** character that lies on all of them, or a tight group.
   **A stretch that lies nearly level for 15 dots and more is not spelled this way.** Mark by mark by the ink, or a rising group mirrored for a falling line, gives strings that nobody writes, though each stroke lies on the source: `｀''‐-､_`, `~''‐-`, `｀''‐---''´`, `-‐''´`. It is **one group that finished works have**: `T flat "x,row x,row"` lists those that lie on it, with the number of works; choose there. None fits: two groups end to end, cut where the line bends. A piece with such a string is left out.
5. **Lay it over the source**: what runs on goes into the plan as `line`; write the pieces as `put` into a file and `T try --dir D --aa D/aa.txt --puts D/w1.txt --out D/w1t.png` shows source | characters on it | alone. Move by dots until every stroke lies on its edge, or stands beside it on purpose. Then the `put`s go into the plan (`~0` = stays; only a mark that stands under itself still follows the step of its line).
6. **Down the rows**: the stroke of a row begins where the one above ended, 0-4 dots further on in its own direction. **The same mark under itself takes its step, not the dot of the source**: `| 0`, `√ -3`, `,ﾞ -5`, `/ -8`, `／ -17`, `ﾔ +3`, `‘, +6`, `∧ ∨ +7`, `ﾟ｡ +8`, `｀､ +11`, `＼ +17`. The source gives way by a dot or two, the step never.
7. **Blanks that can be written** without a dot in white: `T try --aa` says beside which piece of a candidate a dot would stand and which x needs none, `T widths 19 85` answers for single widths (at the start of a row too). Two pieces may also touch (0).
8. **At real size**, everything else covered: can it be named? If not, the reading was wrong, not the character: back to 2. Then the text before this window and the text with it, side by side at real size: **not plainly better = the old one stays.** A window is a patch on a picture that stands, never a reason to draw its long lines again.

An example, a lobe of cloth sewn to a seam:

    R20  seam upright at 172 · the lobe's top edge flat, 173-186, at the very top · its right side 186→184
         厂 at 172 (ink 14,1 > 2,1 > 0,15: seam and top edge in one), ) at 188
    R21  seam 171 · right side comes in, 183→178 · floor 172-179 at the bottom: the lobe closes here
         | at 170, _ at 175, ﾉ at 180 (ink 5,2 > 4,9 > 0,14)

**No trying out.** One reading, one drawing, corrected by dots. Several candidates (`= name` lines in the file) only where the source itself can be read in two ways, for one single character of an eye (eyes.md 4), and for the jaw, whose versions stay on one sheet (face.md 7.7). Three versions of a hand of which "the best" is taken are three hands that nobody read.

**Which enlargement for what**: what is this and what is left out: 2-3 times. How does a long line flow: 4-6. Where does a character stand: 10-12. Is it good: real size.

## 2. Hand

First `T find hand ...` with the pose, three or four of the master's. Then the window. **Then measure, before any character**: for each finger its width, length, lean, the height of its tip, where it bends; and in one word what the hand does, for that must be read at real size. The character has to fit the finger, never the finger the character. Then in this order: the outer line from the little finger along the palm into the wrist, the thumb, the fingers (each free one as a pair, 13; between touching ones the gap, 3), the tips. A hand behind another is a close second line with tips.

1. **Rows and finger width decide the way.**

   | size | way |
   |---|---|
   | 2-3 rows, or fingers under 9 dots | one row of tops, one row that closes; one character for each finger or gap, no stroke through both rows: `rrrv` over `}} }` over `＼_／` [O01], `r<<` over `人__` [O12], `r{ｱ〉` over `└{ {` [L12]. The hand that tells the story of a whole figure may be 1.2-1.4 times as large about its wrist, the arm stays; two or three ways beside each other at real size, the one that reads is taken (not confirmed) |
   | 4-6 rows, fingers 8-16 | outer contour, one mark for each gap in one or two rows, tips; inner lines only where the fingers really part [L04 O20] |
   | 8 rows and more | creases of the palm as single characters; both edges of a finger when it stands free (13), has tone or a dark wedge lies beside it [L17] |
2. **Which finger has an end of its own in the outline?** Only that one gets a tip. Fingers that end between two others share one under edge; fingers of 8-9 dots that touch and point the same way are one form [L22 O07 O19]; a finger that falls into the row of another, or lies behind, is left out [L05 L15]. Spread fingers and fingers that stand on something are all there [L17 L18 O03 O15].
3. **Where fingers touch, draw the gap, not the finger**: one line for each gap, right edge of one and left edge of the next at once. A narrow empty strip: one line in its middle, closed by a corner at the root, open at the tip [L18]. A hole gets an angle of its own: `〈´` under a pinching index, `く` between bent finger and palm [L05]. Tone from behind does not go into narrow gaps [O03 O13].
4. **A tip is one cornered character that carries both edges of the finger**: up `r ┌ 「} 〈ヽ _┐ Υ`; right `ﾌ ┐ > ┘ 〕 ⊃`; left `< └ 人 ┌ ⊂ 〔`; down `L_/ {__/ ＼_〉 Ll ﾉ ┘ └`. Free fingers: every tip another one, each at its own height (`┌ 人 ┌- 〕iト ┌―` [O3]). Fingers that stand on a floor or an arm or hang level: the **same** mark in **one** row, `┘┘┘` [O15], `LL` [O20], `LLﾉ` [L09]. A claw or a thin finger that points down ends in `ﾚ`, whose upright goes on with the edge of the finger; no `V` under it (Tera).
5. **The mark of an edge changes in the row where the finger bends, nowhere else**; fingers that lie over each other change together in that row, out `ヽヽ`, point `〉〉`, back `ﾉ /`. Straight fingers keep one mark and one step [L03 L04 O20]. Uprights side by side say "sticks", because nothing bends.
6. **Folded fingers are a stair**: one crease and one closer each, each finger in its own row, closed as a form of its own; where two dividers stand over each other, the upper ends where the lower begins. A pale fist round something reads by the dark notches between its fingers and by a tone on **all** its sides, white paper on one side opens it again (not confirmed): `乂__／` / `＼__厂` / `≧=-＜⌒` [L20]; creases `ヽ ヽ ヽ` with closers `Υ` `〉` `┘` [O06].
7. **The thumb leaves the hand in one angle and has a tip**: `＜` in the palm, `Υ` [O15 L05], `V` [L22], `}く` [L13], `/〉` [O19]. Its inner edge runs on as the crease of the palm. Hidden: left out, not hinted at.
8. **What a neighbour closes stays open**: the jaw is the upper edge of a hand at the cheek; the end of a tone is the edge of a finger [O03 O08 L11]. Open is the middle of an edge, never a tip. The back of the hand is empty. Knuckles only in a small fist, where they are often all there is [L20 L22 O01]; nails and folds of the palm no.
9. **Glove.** White, or black among other black cloth: like a bare hand. The one dark thing in a pale picture: fingers of 18 dots and more get 1-2 units `:i:i`, which stop before the tip; fingers under 10 dots stay blank, the tone is in the palm alone; creases and roots of fingers are **breaks in the tone**, one character each, none like the other (`ヽ`, `-─-`, `r`, `ﾔ`; in a big fist flat pieces with two different ends, `_､-―…￢`, `､_,,､-─---‐`), never rulers `＿＿＿`.
10. **Wrist**: both edges run on into the arm, and one corner says where hand and cuff meet: `_厂` [L18], `ﾞ厂` [L22], `丁` [L09], `込` [L05], `人` [L17 O18].
11. **When it does not read, compare your measures with the source again**, also whether each finger starts at the right place of the palm. Mostly one of these is off, and no character mends that. Only when they are right and it still does not read, change the hand: thumb or outer edge 8-10 dots further out [L15 L18], tips pulled into one row, shortened [O15], the whole hand left out and the arm closed as a point [O12].

12. **A gesture that encloses a blank** (heart, ring, frame of fingers): the blank is the gesture. Draw it first as one closed form with nothing inside, symmetric lobes and one meeting point (`/⌒＼ ／⌒＼`, cleft `∨`, sides `＼ … ／` by 17 a row); the outer line of finger and thumb follows it at about 16 dots into the wrist.
13. **A free finger is one strip: write both sides together, never edge by edge.** First its direction as a whole, as one line of this table; a finger that leans only a little stands upright. Then the **same mark on both sides, at one width and one step in every row** down to the tip (where it bends, both sides change their mark in that same row, 5; it is as wide and as long as in the source, but it does not grow thin: whoever follows its two outlines gets `| /` or `＼ |` and a wedge over `∨`, `[FINGER SIDES]`). Then one corner that carries both edges. One `put` a finger, not one an edge. The fan comes from the next finger having another direction, `／ ／  / /  | |  ＼ ＼`; the gap then opens by itself. The line of a pattern or hem behind stops where a finger lies over it, no `)(`. (The user's own redrawing of a spread, hanging hand; #368 has the same.)

    | points | sides | tip |
    |---|---|---|
    | up | `|　|` | `┐` on the outer corner, `厂＼`, `┌r`, `｢`, `｢｢`; two side by side `/^|^l` |
    | down | `|　|` | `┘ └ L`; two folded tips `じ:L` |
    | down-left | `／　／` | `〈_／`, `L／`, `└` |
    | down-right | `＼　＼` | `＼__〉`, `＼__)`, `┘` |
    | up-left | `＼　＼` | `〈￣＼`, slim `〈＼` |
    | sideways, one row | none | `(￣__／`; once a hand at most `につ` `と二` `と⌒` |
    | thumb across the palm | `/　/` | `へ` |

    **Touching fingers share one solid line**, solid from its first glyph: `￣＼` row under row (`￣￣＼`, `￣￣￣＼`), `|` or `／`. Knuckles of folded fingers `へ`, `へ＼`, `⌒)`, or one `/＿＿.__ ノ` over two; left out where they do not read. A ring takes the place of the side line for one row: `)]`, `r㍉`, `V」`. Nails only when dark. Fingers too small to draw one by one may be one lump on the lower line of the hand: `＼_)_)_)`, `(_ﾉ_ﾉ`. No lone `乂`, no stray `( )` on the back of the hand.

Last look: can the fingers be counted? Is the angle of the thumb there? An upright of five rows on something that bends? A palm like a box? The jaw drawn right across the hand?

```
clasped, in gloves, near  O4 R32: ／/´} ┐ ⏎-2 {　{　{　:{ ⏎+0 {　{　{　:{ ⏎-9 / ､ ＼.　, ⏎-2 {.　 ＼__/
clasped, small            O10 R22: _､-―- ､ ⏎-7 〈 ／　　　｀丶 ⏎-6 └{. / / ﾉ_ ⏎+26 L.{__>
fist, raised              O18 R13: Υr/ ｀丶 ⏎+6 「〈 / / ‘, ⏎-4 人└:L> ‘,
over the mouth            O5 R15: r　r ､ ⏎-5 〈＼＼ヽ ｧ┐ ⏎+0 〈｀､｀､ '，'，{ ⏎+6 ‘, ヽ ヽ'， ‘,
in the hair, small        O16 R4: --ミiト､ ⏎+10 ＼ >┘ ⏎-10 ＼:┘ ⏎+9 ┘
on a wall                 O3 R26: -=ﾆ三┌―｀丶、 ⏎+11 -=ﾆ三￣｀丶、 ⏎+19 -=ﾆ三三| ｀ ⏎+7 -=ﾆ三从 ⏎+17 -=ﾆ三＼
on a thigh or an arm      O20 R13: __r ､ ⏎-22 r｢/ /_/｀ ⏎-30 _､ ''~LL/´
on the floor              O21 R41: |. {|. |'，|〉 ⏎+0 |. {|. | } |∧_} ⏎-6 └''L｣. ┘
hanging                   L9 R30: 丁￣~丁￣, ⏎+6 |　　　{. ⏎-7 〈:. | l: l V〉 ⏎+12 ､LLﾉ'く
```

## 3. Frill, cuff, big ruffle, bow

The way by size, and other units than the master's `辷`: kinds.md 1, 5.

**A frill is a seam and a wavy edge. Measure one wave first**: as high as a row and more, it is drawn as its own outline (7 below, kinds.md 1); lower, its character is `辷`. The master sets it row under row, 3 to 8 rows long, up to twenty times in one picture; nobody reads so small a frill out of `( |`, `{ r`, `|V|`. **The unit stays, and what it is fastened to changes**: one stamp at one x with the same neighbours in every row is wallpaper, no unit at all is rubble. Seven columns of the master's, x and neighbours row by row:

    142 142 142 139 137        　辷}  　辷}  　辷}  /辷}  :辷}
    184 182 180 179 179 179    厂辷}  　辷}  :辷}  　辷}  　辷}  　辷}
    152 151 152 155 154 154    r辷厂  　辷{  　辷{  V辷.  }辷}  }辷}
    269 250 239 235 233 217    ､辷iト  　辷´  　辷ﾞ  　辷  _辷  ､辷／
    181 188 194 197 204        {辷辷}  ‘,辷辷}  ‘,辷辷}  ‘,辷辷}  √辷辷|

1. **The column goes with the seam**, row by row, as the body under it swells and draws in: 0-3 dots a row where it hangs, 6-7 where it leans, up to 20 where it swings over the breast.
2. **In two rows of three something beside the unit changes**: the seam (`} { ) | 厂 >`), what comes before it (`r V ﾊ / _ : i ‘,`), or what hangs on it: that is where the lobe of the source is read. The right side of a strap often has the lobe itself instead, `_)` where it hangs, `ノ` `ﾉ` where it leans, `厂` where one begins, `_ﾉ` where it closes. Seen from the front both sides have `辷}`; a wide ruffle is `辷辷}`.
3. **A real ruffle is often only 5-9 dots wide; the master widens it outwards**, by 5-12 dots, until the character fits. The seam does not move for that.
4. **The character of the seam changes with its slope in that row**: `}` bows to the right, `{` to the left, `|` stands, `/` `／` leans, `厂` at the top of a piece; nothing at all where only the end of the bars shows it.
5. **Where a piece of the ruffle ends, folds under or a new one begins, the unit stops for that row or two and then goes on**: `ゝ`, `ヽ`, `∨{　{ノ`, `､vﾊ`. Without that two pieces become one long ribbon.
6. **First and last row have forms of their own.** First: a rim or a crest, `__`, `辷>`, `iト`, `r 厂`. Last: the lobe as one shape, then only the contour, then a point: `∨`, `{_/`, `〈/`. A column that simply stops is a ladder.
7. **Flatter than about 45 degrees, or a lobe as high as a row: `辷` is over**; each row is one lobe with its own outline, `{_／`, `√￣_／`, `|_／`.
8. From the side, or small and crumpled: pointed shapes, another one in each row, on the line of the edge: `<>` `<_>` `〈〉_>` `>`.
9. On toned ground the end of the tone is the outer edge. On white ground the outer edge is always drawn.

**Cuff or gathered cloth, one row high**: arcs and one deep valley, another end left and right, two folds at most: `┌く⌒V⌒>`, `〈⌒{　｀>`. Not `⌒V⌒V⌒`: equal waves are a pattern. **Frill under a waist or hem** `∧~~∧~~∧`, one row (once: L29). **Pleated hem**: a pleat that stands out by more than half a row ends in its own row with a corner (`ト-` `」` `L` `人` `∧`), between two corners an arc or `￣`, smaller feet vanish [O01 O12 O18 O20]. **Teeth, rags, lace**: a tooth higher than a row has its two sides [L17 L19]; half a row and less is dropped, or one or two corners stand for all [L15 L20]. Lace holes never.

**Big ruffle**: outline, corner, the rim goes back, the next tier begins at that corner, one row each or two: `〉Υ`, `／＼_|`, `￢一ﾉ>`, `┌＜` over `|＼_}`; another corner each time, no extra dark in the mouth. Without the rim that goes back it is a zigzag border [O12 L26].

**Bow**: count its rows first. One row, or two when it is not important: `〔＞＜〕`, level even when it is tilted, blank on tone, no tails or one stub [O07 O08 L26]. Three and more: the knot is one row with two ends (`〈__〉` `<_>` `X`), two loops of **different** form, each with one fold out of the knot, tails a row apart, every ribbon end closed for itself in its own row with another corner (`＼__>` `ﾊ__>` `＼__/V`, small ones `L{` `∠` `⊂ニ`); the corner of a sash that turns over is `{_〉`. The bow keeps some white between itself and a hair line beside it (9 dots [L27]): two uprights side by side there are neither.

## 4. Crown, pin, flower, clasp, collar

1. **An ornament is one net that hooks on to what is under it.** Prongs, stems and holes share their strokes; the lowest row belongs to the ornament and to the outline of the head at once: foot, head, foot in one phrase, `ア''^~￣￣~"'く{_／` [L27], `V~~"''＜{__` [L26]. Every spike is another pair, and in the tall middle one every row (`A` `/∧` `V /` `}{` `v` [L29]); left and right are **not** mirrored, even when the source is; a tip that the picture cuts off is finished one or two rows above the cut, with few marks. A crown in which every tooth is closed for itself is three crumbs in the air. No tone, except in a real dark hole [L17-L21 L26-L29].
2. **No kanji as a stamp on white.** `匂 必 迄 癶 沁` are gold flowers **inside black cloth** [O]; on white they are the darkest spot in the picture and have no edge to the shoulder. There a small flower is two or three corners that share an edge with their neighbour (`__／ﾊ}` over `_､辷>`). `公 介 仝 沁 八 人 乂` stand where edges meet, and those are everywhere.
3. **Chin, shade under it and collar are one closed row**, `≧=≦` `≧≦` `＞-=≦` with collar edges and neck tone left and right of it: `|:._､}≧≦{〈:i:i:`, `┌=≧≦:/` [L17-L22 O01 O07 O12]. With a collar right under the chin never a chin line of its own with white under it. (Over a bare neck the tip is a gap: face.md 7.4.)
4. **Nothing is closed below by a bowl** (`｀ー-‐'´`, `､__ﾉ`): a corner, a slant and a flat piece, a point, or the neighbour's edge, `{__/`, `＼_〉`, `＼___`, `八`. (`乂__ノ` only as the lower half of a ring; the sole of a shoe is one very flat bowl in one row, body.md 4.)
5. **Several clasps, straps, stones one under the other**: the source is read for each, so each differs a little (`<＼{__ﾉ､`, `＼(__)<＼` [L20]). What really repeats are the links of a braid. Two clips that are mirrored in the source are mirrored [L18]; a crown is not (1).
6. **A small check on a thing that touches the figure is `X`** (`|XXxXi`), one character a field. Floating cards, sparks, captions: not drawn.
7. **Discs and drums on the head**: a tilted disc is two rows, `／…` over `…／`, shifted along its slope, round only at the two ends; a drum is a flat top in one phrase with a corner (`＿,,.､-┐`), two of its four or five ribs, a floor (`¨` `__ノ` `└ー`) [L17-L23].
8. **A crease inside a tone is a light chain in the middle of the row**, tone left and right of it: `:i:i-─-:i:i`, `_､-―…`, never `＿＿＿` with a blank above it, which reads as an open drawer [O03 O07 O10 L08 L11].

9. **Beads and thin chains** follow their line by the height at which each mark stands in the row: `ﾟ` 2, `'` 4, `・` 6, `o` 10, `｡` 12, `,` 14 dots from the top. A hanging string goes down once and up once. `o o o` at one height reads as a row of letters; few beads on a clear line say more than all of them.

10. **A thing in the hand** (cup, hilt, book, staff): what names it, handle and rim, blade and guard, neck and body? That is drawn closed and in front of the fingers; its long edges are `line … straight`. Too small to be named at real size: a little larger, or one sign, or out. Of many small ones fewer and bigger.

## 5. Where a thing ends: corner, tip, lower edge

A form holds only when its ends are closed: blades, ribbon tails, clasps, and the hair over the forehead. Read every end at ten times **before** its long edges are laid, and count: one corner (a point) or two (a cut end)?

1. **A level edge stands at one of three heights of its row**: `￣` at the top, `─ -` in the middle, `＿ _` at the bottom. First read the height, the corner follows from it. At the top or the bottom the upright beside it meets the edge by itself: `|￣`, `＿|`. **An edge in the middle of the row needs `┌ ┐ └ ┘`**: half a row of side and half a row of edge in one mark, which nothing else gives. Its two arms say where it belongs:

| | the side stands | right and left of it | in the master's works |
|---|---|---|---|
| `┌` | below: `| ∧ ∨ ＼` | `┌─-` `┌{` `┌く` | upper left corner of a clasp, cuff, collar, shoe |
| `┐` | below: `／ / |` | `､-┐` `__┐` `_／┐` | blunt end of what comes from the left: strap, leaf, finger, disc |
| `└` | above: `| / { ∨` | `└──` `└-=` `└く` `└ﾊ` | a side turns into its floor |
| `┘` | above: `＼ | ﾊ` | `──┘` `＼┘` `∨_┘` `>┘` | a right side turns back to the left; under it mostly nothing |

   **A cap stands on its uprights** (Tera): the ink of `⌒` lies at the head of its row, so over two uprights of the next row 14 dots stay open. There `r‐` (rim of 13-16 dots) or `┌┐`, whose stems reach the floor of the row; `⌒` closes only what stands in its own row.
   One to three of each in a picture, up to fifteen of the four together where much is made (straps, buckles, tassels) [diary]; always at a real corner of the source, never as an ornament. Ours had none in most pictures. A box out of all four is no form of the master's.
2. **`〈` `〉` are points halfway down the row**, for an edge that turns there from outward to inward: `〈／` `〈_／` `〈＼`, `／〉` `_〉`. `|〉` over `|∧` is the master's in 14 of 38 works: a second edge leaves the upright (a lock or a ribbon that swells). A point lower or higher in the row is another mark: `∠` `＜` `＞`.
3. **Tips.** Down: both edges meet in one row, `＼／` `＼_／` `＼〉` `〈i／`; a lone `V` under two edges that stand further apart hangs in the air. Up: `∧` on its form (`〈{_}〉`), `/∧`, or a lid `_`; a spike at the side has its outer edge upright, `|＼ … ／|`. To the lower left: `∠-／`, `∠:::`. Sideways: `＜=` … `=＞`. A cut end shows both corners: `/┐／`, `＼_/`; a tassel opens as `八`, leans, and is cut `└‐┘`. Two blades that part: the notch between them is a mark of its own (`V` where their edges meet). The notch of a lapel is one corner, `〈` or `7`, its lower edge the level stroke of the next row (`￣/`, `＿＿_/`). The tail of a ribbon is a strip of two edges, `/ ∧`, `/  ∧`, closed in one row by `L/` (133 works) or `└`.
4. **The hair has a lower edge over the forehead.** Tone that simply stops over white is a hole in the head, and the form is gone. In the head rows of 38 works only three such places are wider than 26 dots. What stands there: the foot of the fringe as `/ V ＼_` for its points and `￣` between them, the roof `／￣` `￣＼` over the gap, a flat piece `､-''^` `~￣` under a braid or a pin. The outer ends of that edge meet the uprights of the locks beside the face. `[ROOF]` names the places; the foot of the fringe beside the eye is closed the same way.

## 6. What goes wrong here

- The window was opened, but the character came from memory. Each `put` has its dots written beside it in `D/lines.md`; no dots, no `put`.
- Every edge of the source was drawn: five fingers with ten edges in 40 dots. First 3, then 4.
- The reading is right and the thing hangs in the air: its lowest row does not share a stroke with what is under it, its border column leaves a blank beside the long line. Read the long lines of the window again as well, and move the thing onto them, not beside them.
- The same character in three rows running although the edge moves; and the other way round, a form that repeats in the source (frill, braid, links) without its repeated character.
- Long edges laid with care, ends left open or closed with whatever was at hand (`〈_,,-/` for a cut blade): the blade is no blade any more. Section 5 before the edges, not after them.
- Everything lies on the source and nothing holds together: edges were set mark by mark. Make them lines (section 1).
