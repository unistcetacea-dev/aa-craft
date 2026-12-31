# Dark planes: night, silhouettes, black against white

Read this when a picture lives from **large black surfaces**: a night with a moon, a silhouette, a wave, a beast that is all shadow, an effect in white on black. (A beast or a face whose fur and skin are kanji too, pale and dark: section 4.) The black is made of kanji there, and its edges run smooth. It is a manner of its own, for a whole picture or a whole plane of it. Black cloth, black hair and shoes on a figure keep their tones (choose.md 2), a room keeps `三` and `二` (scene.md 3).
Measured on 72 finished works with such planes (3,144 rows of edge). Three pictures made with the tool (a figure before a moon, hills, a whale's tail) were accepted by the user (Tera); what section 2 says it cannot do stays open.

## 1. How it is done

**The tone lies there first, whole and even; the shape is cut out of it, and only the sign at the rim is another one.** Nobody chooses kanji along an edge: they stand in rows of 16 dots like a sheet of paper, and the last piece of each row draws the slope by its own form.

- **The mixed tone** is every kanji once, in the order of the character set, very pale and very black ones left out: even grey, and no pattern shows. One sign repeated (`鑾鑾鑾`) is denser or paler on purpose and shows its rows: for the thing that has to stand out from the mixed ground.
- **How dark** (share of ink): `鬱` 39, `鑾` 36, `欒` 34, `攣` 32, `戀` 29, `綴` and the mixed tone 28, `秘` 25, `圭` 23, `州` 19, `爻` 16, `江` 15, `三` 14. Even `鑾` on the mixed tone is not told apart from far away: the white between them does it.
- **Dark against dark: a white band between them**, 22 dots wide in most works, hardly ever under 11. Both rims are cut in the same way. That band is the drawing: the edge of a wing, a fold, the back of a wave.
- **What is left over at the end of a row** (3-13 dots) goes into one thin sign between two kanji somewhere in the row, `i` 3 or `}` `{` 4, each row at another place; never `|||` at the rim, never one under the other.

## 2. With the tool

`scripts/dark.py`, on the scene of `scripts/scene.py` (its first lines show the calls):

1. **The shape** as fine as the dots: `plane(W, R, (dot, row), .., (dot, row, 1))` = a round line through the points, `1` = a sharp corner; `ring` a disc; `stroke(W, R, wide, ..)` a line that swells and ends sharp. Points from the source, measured (scene.md 1); few of them, where the line turns.
2. **What stands in front goes into the scene first** (`S.put(figure, .., halo=12, whole=True)`, `S.body`); the dark gives way to it by itself.
3. **The white bands**: `night & ~grow(tail, 14)`. `[NARROW]` = a band drowns. A white fold, foam, a cut inside a plane = `plane & ~stroke(..)`, 14 or more at its widest.
4. **The height**: a nearly level edge looks well only where it falls right between the rows. `n = raise_by(night | tail)` tries all heights, then `down(mask, n)` for every mask.
5. **All dark planes in one call**: `dark(S, {"night": (mask, None), "tail": (mask, "鑾")})`, `None` = the mixed tone. Planes that touch without a band run over into each other (a fade: `鬱`, `秘`, `州`). Lighter tone after that, with `S.tone(.., coarse(mask), "三")`.
6. `S.save(..)`, look at `.board.png` at real size and from far away: is the form there without the letters? About 2,500 characters for 700 dots x 42 rows.

**What it cannot do**: a form smaller than one row (a tip, an eye, a finger) crumbles: larger, or drawn as a line in front. Hair and cloth whose kanji lean with the flow (`爻 沁 泌 縦 淺 州`) are not learnt yet: say so instead of trying them unasked. A whole animal or face: section 4.

## 3. The ends, for mending by hand

Dots a row going down; `ends("left", -8)` prints more. Left end = the dark begins here.

| the dark | 3-5 | 6-9 | 11-15 | 16-21 | 23-28 | 30 and more |
|---|---|---|---|---|---|---|
| begins further left each row `／` | `驫` | `,蠱` `,;疊` | `.,g纜` | `.,;g纜` | `,.g$嚠` | `_..｡:；毯` |
| begins further right `＼` | `Ⅷ` `Ⅶ` | `'萄` | `ﾟ$` `‘萄` | `` `寸 `` | `“'喝` | `｀“'罨` |
| ends further right `＼` | `釟` | `穐` `亀` | `℡` | `℡､` `玲ｋ,` | `℡｡` | `&｡.` |
| ends further left `／` | `攀` | `ﾀ` | `$ﾟ` | `㌣` | `ｧ''´` | `㍗'~` `㌍*･'”` |

- **A curve = another piece in every row**, one step on in the table: at a radius under 180 dots nearly always, from 900 dots on the same piece stays for three or four rows.
- **Nearly level**: a ladder of heights, rising `_ , . ｡ x ｧ`, hanging `㌍ * ･ ' ” ~`. The same sign twice at most, else it is a row of dots.

## 4. A whole figure out of kanji, light and dark

For a beast or a face that is to be all kanji tone, its fur and its skin too. The user (Tera) led one such picture here step by step; the last version has no verdict yet.

- **One surface, no white between its parts.** `skin(S, name, mask, grey, wanted="闇牙")`: the mask is the whole figure, `grey` the share of ink at every dot; under each place the kanji is taken whose ink lies like that grey, so ear, cheek and neck part by a step of ink. The white bands of section 1 are for two dark **things**; inside one body they are cracks the source does not have.
- **Shares that parted well**: teeth .05, pale face .095, fur .125-.17, darker towards the shade (`soft(shade, 18)` added), blood .33, shade .44, a line of the same 11 dots wide behind an ear (`stroke`). `grey` runs through `soft(grey, 1.2)` last.
- **One manner for all of it.** A box of strokes round the eye, a lone dot as pupil look like parts of another picture. The eye is a white hole in a dense mask, 3-4 rows high, slanting down to the nose and pointed there, the dark one row thick below it and two above. Nothing else stays white.
- **Small parts of the source stay as many and as large as they are, or the tone runs over them.** Never fewer, larger ones of your own: teeth simplified to four fangs were sent back. Under two and a half rows they crumble as white holes; then the palest kanji cover them.
- A tuft on the outline is at least 20 dots wide in its first row, else it is a crumb. What had to be changed is said at the hand-over, each thing.
