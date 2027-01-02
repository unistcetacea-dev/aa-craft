# The line drawing comes first

**Always, for every picture, not only for a blurred one.** What nobody sees as a line, nobody draws; on the colour picture shading borders, shine and patterns look like edges and real edges between two alike colours are missed. Every sheet (`look`, `try`, `map`, `face`, `eyeparts`) and every check of a line lies on the line drawing. The colour picture is there for tones only: `T look --colour`.

1. **Get it.** With an image tool of your own that keeps the pose: use it. It refuses three times (no quota, 503), or you have none: `T drawing --image P --own --save D/lines.png --out D/over.png` pulls the outlines the picture itself has, to the pixel. Where they are crisp that is a full line drawing (ten of 25 pictures); solid black (thick lash, pupil) and edges without a drawn line are missing in it, the background is not. `[BROKEN]` = soft, glowing, modelled: no drawing. Then give the user the prompt below, filled in, and wait; when they do not want to make one, trace it yourself, long lines first, in the size of the source. Last way out: the lines `T frame` finds by itself; then say so when you hand over.
2. **Fit it**: `T drawing --image P --lineart L.png --save D/lines.png --out D/over.png`. Image tools give back another size and shift by some dots; the call finds size and shift, writes the drawing in the size of the source and prints what it had to do.
   **A source that is tiny or blurred** (the figure under about 300 pixels high) is restored first, by an image tool: crisp edges, same pose, no redraw, the parts listed with place, colour and shape. Lay it over the source before you believe it; where the picture cut a part off and the tool filled it in, the old pixels go back on top, and only the part beyond the edge is the tool's. Say at the hand-over what was filled in.
3. **Check it, large** (`over.png`: source pale, drawing blue): eyes, jaw, mouth, hands, long hair. Is the head the same, is nothing invented, nothing dropped? What is wrong in it you read from the colour picture and write into `D/lines.md`; a drawing with another face or pose goes back.
4. `T eyes --image P --lineart D/lines.png ..`, then `T frame .. --lineart D/lines.png`. What you read off for the eyes, both edges of the lash, you read in the drawing, which stands on that sheet under the colour picture; `--image` stays the colour picture.

## The prompt

Fill the brackets in from what you see in the picture; name each thing that is easily lost (woven strands, blades, straps, buttons). The rest stays as it is.

```
Convert the attached picture into a clean black-and-white line drawing. This is a precise tracing of the picture, not a redraw.

KEEP EXACTLY THE SAME
- Same framing, same [4:3] aspect ratio, same size and position of everything. Laid over the original, every line must fall on the matching edge.
- Keep the head tilt, the gaze [to the right], the [slightly open] mouth and the facial proportions. Do not crop, zoom, straighten, beautify or restyle.
- Whatever is cut off by the picture edge stays cut off at the same place.

LINES
- Pure black lines on a pure white background, one even thin width (about 3 px at 2000 px wide), smooth, crisp and unbroken.
- Every outline is closed. Where two things meet, draw one clear line between them.
- No fills at all: hair, ribbons and dark clothes stay white inside, only outlined.

DRAW THESE CLEARLY
- Eyes: upper and lower edge of the upper lash, the double-eyelid line, outline of the iris, lower lid line. Both eyebrows, also where the bangs cover them. A small nose mark. The outline of the mouth.
- The full jaw line from both cheeks to the chin.
- Hair: the outer silhouette, the parting, and the border of each main lock from its root to its pointed tip.
- [each braid, bow, ornament, collar, strap, hand, fold: one line each, what its outline is]

LEAVE OUT
- Background, light spots, watermark text.
- Shading, gradients, gray tones, hatching, blush.
- Hair shine and thin hair strands inside a lock, color borders that are not real edges, fabric texture and patterns.
```

When it comes back shifted: `The drawing has shifted from the original. Trace again exactly over the attached picture: same position, same scale, same head tilt, same eye shapes. Change nothing but color to line.`
