# Growing This Skill From Finished Work

Read only when the user asks to improve the skill, together with [rule-ledger.md](rule-ledger.md), which holds every rule with its evidence.

1. **Record the picture** in `cases/<date>_<name>/` of the source repository (two folders above this skill's real path; an installed skill folder may be a link, so resolve it first; `tests/` is there too): canvas before/after, patches, and what the user approved or rejected. In a shared repository, leave out the source picture and any line-art taken from it, and write down what the user meant instead of quoting the chat.
2. **Correct without growing (`글을 늘리지 않고`)**: a rule stands in one place, `rules-by-part.md`, marked with every part it holds for. First look whether an old sentence already says it and mend that one. Evidence, counts and dates go into the ledger, not into the rule. What the tool refuses by itself needs no sentence.
3. **Change 1–3 rules at a time** and log each in the ledger. A new rule starts as a candidate; it becomes confirmed when the user says so or it holds in other pictures. Rejected ideas stay listed with the reason.
4. **Put a new rule where the next picture meets it**: a check in the tool first (`resources/steps.json`), the part's passage second. Its ledger entry must say how it is kept (`지키는 법:`).
5. **Ask the artist what a part is.** Statistics show where glyphs occur, not what they depict. When a finished work from the same source exists, compare with it first, part by part.
6. **Look before you count**: render a few works of a collection and look at them; the texts are plain, so never strip `<...>` from them. Check at what scale works were drawn before turning a pattern into a number (X08, X09).
7. **Run `tests/regress.py`** before and after the change, then commit. For a change in drawing style, show old and new results unlabeled with `tests/blind_ab.py` and keep the one the user picks.

Tools from before `frame`, for looking only: `phase` (row splits at several `--dy`), `grid` (trace grid), `trace` (ink vectors per row), all with `--eye-box "<x,y,w,h>" --eye-row 12`. Their coordinates do **not** match a canvas made by `frame`.
