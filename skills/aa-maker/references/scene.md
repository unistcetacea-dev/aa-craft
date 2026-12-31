# Backgrounds, whole scenes, colour

Read this only when the picture **is** a place (stage, city, forest, room), when a figure stands in one on purpose, or when the user asks for colour or for a text to paste on a board. A drawing of a person stays without scenery (choose.md 1, item 4).
"(Tera)" = said by the user or accepted; everything else comes out of some twenty scenes and has no verdict yet.

A scene is not made with `plan.txt` but with a small program of its own on `scripts/scene.py` (its first lines show the calls). The figure in it is made as always, or it is a finished text. For the place itself this chapter is enough: no line drawing, no eyes, none of the chapters on figures.

## 1. Before the first line

1. **Two ways, and the user says which**: *composed* (finished AA that the user names or gives, cut into parts, `load` `crop` `move`; then the background is made of parts too, not only the figure (Tera)) or *drawn* (own planes and lines after a picture). Composed gives rich texture, drawn keeps the light and the places of the picture. The works in `resources/` are there to learn from, not to be cut up.
2. **When the user points at a part or a picture, that very thing goes in, corner for corner, stroke for stroke** (Tera), not an idea of your own about it.
3. **A real picture first**, one with depth: a point everything runs to, something large and near that is cut by the edge, something small and far. Seen straight from the front a stage is flat whatever is added to it. Without a picture choose the view by what the parts can show.
4. **Measure, do not guess.** `T frame --scene --image P --scale S --cols C --rows R --dir D`, then `T look --dir D --rows 0,16 --x 0,400 --zoom 3 --out D/w1.png`: read every corner and the x of every long edge at two rows. Slopes felt by eye came out twice too flat and made towers into tents. One scale for the whole picture; go over it in windows at three times and write down every thing in it: stones, lamps, a second cloud were missing until somebody looked there.
5. **Every draft keeps a file of its own** (`save` refuses to write over one): the user may want an earlier one (Tera chose the second of five; the later "improvements" were not wanted). New conditions = a new beginning, not a patched draft (Tera).

## 2. Edges in perspective

- **One edge, one mark, one step** (`edges`). Corners stand on whole rows. A mark covers these slopes, in dots a row: `|` 0 (what leans by one or two gets one x), `〵` 3-8 to the right, `〳` 3-6 and `/` 7-9 to the left, `＼` `／` 16-18, from 20 on one band a row that laps the next by 12 dots (`_ -=ﾆ￣`), from 60 on, where a band is a smear, three clean heights (`＿＿──￣￣`). For the others `[SLOPE]` names the corner to move and by how much: a few dots in the source are seen by nobody, a step in every row by everybody.
- `〵` and `〳` are the only clean solid marks for 3-8 dots a row; a chain of `∧` or of `V/` along a straight wall reads as teeth. They hold twice the ink of `/`: in one thing the edges are either all of them or none, a single one jumps out. And they are not in Shift-JIS: for a board, not for an old editor.
- Edges that run into the depth all go to one point. A house, a cube = one step for the whole of it, then its windows stand under each other by themselves; panes are counted from the leaning edge.
- **Two sloping lines from one top read as a tent.** One line for the corner; the rest is told by the faces: the dark one toned from edge to edge, the lit one white.
- **A closed thing with straight edges is a `body`**: edges, then its tone, then its paper is its own. That is the order for everything, also by hand; a thing that never owned its paper gets the tone of the wall in its rests. A thing of two rows has its level edges in the rows outside, else no row is left for its tone (`body` does it, `[EMPTY]` says it).
- Round things from a radius of about 33 dots on: `round` with `oval`, then `own(disc(..))`. Smaller ones: `body(*eight(..))`, eight sides with step 17, or a character (`◯ ◎ ( )`).

## 3. Planes: what makes a place

**The form comes from planes of different tone, not from outlines.** A stroke stands only where two planes meet hard; fog has no line at all, its dots grow thinner. On the first draft of a trunk all 21 lines were drawn: a tent. With a third of them it was a body. (This is for places. A figure keeps its own law, also inside a scene: one thing, one tone, no shading, and no stroke because a spot looks bare.)

- **How dark a unit is** (share of ink): `爻` 16, `三` 14, `二` `ﾆﾆ` `±` 9, `─` `￣` 5.6, `::` 3.7, `.:` `‥` 2.8, `: ` 1.4, `. : ` 1.0, `. ` 0.7. A ladder is made of neighbours: `三 二 ─ ‥` (air, water, metal: lines) or `:: .: ". : " ". "` (haze, stone: dots). `─` between uprights reads as a ladder or a pipe.
- **No black surfaces and no square shading `░▒▓█`** (Tera): a whole plane of `三` is already very dark; the darkest thing of a room is `三`, the room itself `二`. When all of it is written in black with a black glow, begin one step lighter still. A picture that lives from its black (night and moon, a silhouette, white on black) is another manner with its own tool, planes of kanji with cut edges: [dark.md](dark.md); not for single dark things in a scene.
- **In a scene nothing is left empty by accident** (Tera): the sky goes into every notch between the roofs, a floor gets its tone, the tone goes right up to the edge (`tone` does that). White is for what is lit: a beam of light is paper with tone on both sides; a white cloud, a white bird needs the dark right up to its rim, little inside, and no `i` or `v` on it.
- `planes` gives the tone of each place after the light of the source: `L = light(image, W, R)`, `S.planes("tone", mask, np.digitize(L, np.percentile(L, [12, 35, 62, 85])), ["二", "::", ".:", ". ", ""])`. Look at it before any line is drawn: the great forms are there already, the lines have only to say what the tones do not. A photograph full of small things falls into blots that way: soften it more (`light(.., over=70, rows=1.6)`) and take two or three levels; the things in it get their own even tone. Shorter than 40 dots no level runs, else it falls into scraps.
- Depth: near = larger units and hard edges, far = one thin tone, no line. In a wide view one bright gap towards which everything grows smaller; the top closed (roof, leaves), the middle clear (the forest Tera accepted).

## 4. Lines of form

`line` writes a root, a ridge, a hanging cloth as a few runs of one mark, each on one step. **Give it the flow, not every bump**: three to five points. A root begins as an upright at the very top and bends outwards in one sense, each in another row; between two of them the hollow is dark, the root itself light. Straight diagonals from the middle of a trunk make a mountain of it.

## 5. What fills a place

- **Leaves, grass, rubble**: `mixed`, five or six units of the same darkness, shuffled anew in every row. One unit repeated reads as knitting, the same kanji under itself as a pillar. Towards the light the units change to lighter ones; single `w` `v` on a meadow read as letters.
- **People from behind**: no outline, soft bands. Head `-=ﾆニﾆ=-` over `{ﾆニニﾆ}` over `∨ﾆﾆ/`, shoulders `_-=ﾆﾆ=-_`, each head another hair; the row behind smaller and paler. `／￣＼` over `| |` is a tombstone. The farther rows are lights only: `/ : .:` leaning one way, last `∴ ‥`.
- **Lamps** carry a stage and are small: a large one is three rows (`／￣＼` over `|　　|` over `＼＿／`, or `eight`) with a disc of the darkest level in its own colour round it; a small one is one `◯` that takes its own row only. White air round every one of forty lamps cuts the ceiling into stumps. Without colour a lone `◯` is a bead: give it its housing or its beam.
- **A thing that is meant to shine**: its line keeps the step, only the weight swells and thins again (`shine=(where, rows)`), `|` to `┃` and back; `star` on a corner that is lit, few of them.
- Repeated small things (plates, windows, lamps) are there whole or not at all: half a one behind an edge is rubbish. Uprights at equal distance in a beam of light are a harp.
- Writing and frames of light: `╔ ═ ╗ ║` (11 dots wide) read as neon at once, letters laid with `round` do not.

## 6. A figure in the scene

`put(..., "figure", halo=10 to 12, whole=True)` first: nothing shines through the body, and white air stands round it. **Its strokes are never changed**; the background gives way. Behind the head something large and calm (a moon, a dark opening), no corner, no line that seems to grow out of it. What lies in front of it (rail, hands of the crowd) hides the place where the figure is cut, below the hem and never across the hands. White figure: the tone right up to its halo. Coloured scene: the figure in one dark colour of its own.

## 7. Colour and the board

- **One post holds 20,000 characters** (TunaGround), tags and line ends counted. A colour place costs 21 with a glow, 16 without. Plan first: a picture of 8,000 to 9,000 characters leaves about 500 places. `二` is 16 dots for one character, `:` 3.
- **The way to colour (Tera)**: every colour twice, as itself and as its own glow, `[clr #f2c #f2c]`, and one `[bld]` round the whole. `save(colours, base)` writes it. The glow turns `二` into a tinted surface and an edge into neon. Three-digit colours; no near-black, no very pale ones.
- **One base colour round everything** (or a few by rows, for a sky), then only what differs; a hue for each thing, a whole head in one colour, far lights in runs of six to eight. Colours that cost most: single small things strewn about.
- A dim picture without hues: everything in one `[clr black black]`, `save(base="black", bold=False)`.
- **A finished figure is coloured as it stands**, no character changed: `T tint --text F --areas A --out NAME`, a line for each thing, `cape #a70 | 100,3 200,4 180,20`, later ones win, `only=二三` for a sky. What helped in one picture (not confirmed): a hue for each of two things that lie over each other, which parts tangled rings of cloth better than any line; the sky darker in steps away from the light; fire as a dark orange letter with a yellow glow (`#e40 #f90`), since pale yellow letters vanish; olive and brown a step warmer than in the source.

## 8. Look, and hand over

Look at real size after every change (`.board.png`), then ask of each thing with the rest covered: what is this? A lamp that is an eye, a cable that is a crack, a box on three plates that is a truck: out. **`T board --text F --page P.html`**, for a scene and for every other finished text: length, tags, characters that slide, and a page whose button copies the text to the letter. **`T plain --text F`, only when the user asks for it**: ordinary blanks and a few dots instead of the thin ones (`--calm "12-18 x 330-480"` keeps dots out of a face or a hand); it writes a new file, whose frames and long edges you look at beside the old one, for some of them stand a dot aside afterwards. Never type a large AA into the chat: characters and blanks come out changed. Say what is weak, what of the source is missing, and that nobody has pasted it on the real board when that is so.
