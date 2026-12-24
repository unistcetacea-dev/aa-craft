# Widths Of Single Glyphs (`글자 폭`)

Read once, before the eyes. Advance widths at `16px` / `18px`, the same in `HeadKasen` and `MS PGothic`. How a part is drawn stands in [rules-by-part.md](rules-by-part.md) (`aa_tool.py rules <part>`).

---

## 1. Widths

| Dots | Glyphs | Worth knowing |
| :---: | :--- | :--- |
| **3** | `.` `,` `:` `;` `'` `i` `l` | width dots `.` `:`; `l` is a `|` with a little white above and below |
| **4** | `|` `!` `ｉ` (fullwidth) `{` `}` | `i` → `ｉ` is exactly `+1d`, `|` → `l` `-1d`; `ｉ` also leads from `/` into `|`; no `{{{` stacked without a `|` between |
| **5** | ` ` (halfwidth blank) `(` `)` `[` `]` `_` | |
| **6** | `r` | starts a curve on the left (`r㍉`, `r⌒`); never the open end of a finger, nor is `f` |
| **7** | `` ` `` `^` `~` `｣` `｡` | |
| **8** | `/` `"` `´` `¨` `-` `‐` `=` `<` `>` `〈` `〉` `〔` `〕` `「` `」` `‘` `’` `ﾉ` `ﾘ` `ﾋ` `v` `o` | |
| **9** | `L` `ｿ` `ｲ` | |
| **10** | `ﾆ` `ﾊ` `V` `ぅ` `ﾂ` `Ｙ` (fullwidth) | `V/` = `18d` |
| **11** | `　` (fullwidth blank) `ノ` `ミ` `う` | `‘,` and `/,` too (`8+3`) |
| **12** | `り` | |
| **13** | `ソ` | |
| **14** | `ツ` | `‘i,` too (`8+3+3`) |
| **15** | `ニ` `そ` | `ﾆ` → `ニ` is exactly `+5d` |
| **16** | `／` `＼` `￣` `＿` `―` `…` `冖` `宀` `八` `人` `乂` `∧` `∨` `⌒` `彡` `㍉` `二` `′` `丶` `丿` `√` | and nearly every kanji |

## 2. Left Margin (`왼쪽 여백`)

A row starts with `　` or with a single `.` at column 0, never with a halfwidth blank. That reaches these widths: `3d` = `.` | `8d` = `. ` | `11d` = `　` | `14d` = `.　` | `16d` = `　 ` | `19d` = `.　 ` | `22d` = `　　` | `24d` = `. 　 ` | `25d` = `.　　` | `27d` = `　　 ` | `30d` = `.　　 ` | `32d` = `　 　 ` | `33d` = `　　　` | `35d` = `.　 　 ` | `36d` = `.　　　` | `38d` = `　　　 `. The widths between them (`12 13 15 17 18 20 21 23 26 28 29 31 34 37 …`) do not exist: be `1d` off, or swap `|`↔`l` or `i`↔`ｉ`. `aa_tool.py pad --dots N` prints the choices for one width.

## 3. More Marks That Are No Lines (`선으로 쓰면 안 되는 글자`)

Beside those that `rules` names in every part. The tool does not catch most of these. Collections of slanting lines list every character that can be lined up; most of them ruin line-art. A whole group that `rules` names (`__ア`, `ア⌒ﾌ`) may hold one of them.

- **Read as letters**: `ャ` `仏` `寸L` `ﾔ` `ｬ` `ﾏ` `ﾑ` `マ` `ア` `_ｱ` `_ｧ`, unless fused into a prop, where `た` `や` `キ` `∠` may stand too. `ヽ` only as the end of `⌒ヽ`. Heavy serifs: `Ⅳ` `Ⅵ` `Ⅶ` `Ⅷ`.
- **Mechanical teeth**: `_」「`, `_｣｢`, `~'マ[__`, `~'≪[__`, `_《`, `》_`, `≪⌒`, `⌒≫`.
- **Old bubble ornaments**: `,.｡o:Sﾟ⌒`, `⌒うぅo｡`, `⌒≧s｡`, `｡o≦⌒`, `_,,..　-‐ '' ”⌒`.
- **No lone `V` or `∨`** on an outer curve. `ﾄ` pokes out a stray bar; `ｨ` `厶` `ぃ` `ゝ` connect nothing; a lone `'` looks like dirt, except as the nose.
- **Never dots, kanji and straight bars in one stretch**: `_,,,,,,,､--―''''''"ﾞﾞ＾`, `／ヽ---‐‐‐==￢`, `^'T''─-`.
