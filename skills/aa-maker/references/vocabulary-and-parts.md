# Widths Of Single Glyphs (`글자 폭`)

Advance widths at `16px` / `18px`, the same in `HeadKasen` and `MS PGothic`. How a part is drawn stands in [rules-by-part.md](rules-by-part.md) (`aa_tool.py rules <part>`).

---

## 1. Widths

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

## 2. Left Margin (`왼쪽 여백`)

A row starts with `　` or with a single `.` at column 0, never with a halfwidth blank. That reaches these widths: `3d` = `.` | `8d` = `. ` | `11d` = `　` | `14d` = `.　` | `16d` = `　 ` | `19d` = `.　 ` | `22d` = `　　` | `24d` = `. 　 ` | `25d` = `.　　` | `27d` = `　　 ` | `30d` = `.　　 ` | `32d` = `　 　 ` | `33d` = `　　　` | `35d` = `.　 　 ` | `36d` = `.　　　` | `38d` = `　　　 `. The widths between them (`12 13 15 17 18 20 21 23 26 28 29 31 34 37 …`) do not exist: be `1d` off, swap `|`↔`l` or `i`↔`ｉ`, or shift the whole picture right by `33d`. `aa_tool.py pad --dots N` prints the choices for one width.

## 3. Not As Lines (`선으로 쓰면 안 되는 글자`)

The tool does not catch most of these. Collections of slanting lines list every character that can be lined up; most of them ruin line-art.

- **Read as letters**: `た` `ャ` `や` `仏` `寸L` `ﾔ` `ｬ` `ﾏ` `ﾑ` `キ` `マ` `ア` `_ｱ` `_ｧ` `∠`, unless fused into a prop.
- **Heavy serifs**: `ⅰ`–`ⅷ`, `Ⅳ`, `Ⅵ`, `Ⅶ`, `Ⅷ`.
- **Mechanical teeth**: `_」「`, `_｣｢`, `~'マ[__`, `~'≪[__`, `_《`, `》_`, `≪⌒`, `⌒≫`.
- **Old bubble ornaments**: `,.｡o:Sﾟ⌒`, `⌒うぅo｡`, `⌒≧s｡`, `｡o≦⌒`, `_,,..　-‐ '' ”⌒`.
- **Lines with gaps inside**: `_　-　￣`, `￣　-　_`, `,,　　''^~`: the outline vanishes. Exceptions: the faint line for a soft edge and a line of beads.
- **`ヽ`** only as the end of `⌒ヽ`, never repeated down a slope. No lone `V` or `∨` on an outer curve. `ﾄ` pokes out a stray bar; `ｨ` `厶` `ぃ` `ゝ` connect nothing; a lone `'` looks like dirt.
- **Never dots, kanji and straight bars in one stretch**: `_,,,,,,,､--―''''''"ﾞﾞ＾`, `／ヽ---‐‐‐==￢`, `^'T''─-`.
