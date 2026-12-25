# AA Craft (`aa-craft`)

[한국어](README.md) · **English** · [日本語](README.ja.md)

An AI skill that looks at a picture and draws it as **line-art ASCII art (AA) in the style of 2ch and TunaGround** (Shift-JIS art, the kind used in Yaruo threads). It is built on the rules and works of Tera, who draws AA. It is a free project: anyone may use it and change it.

This is not the Western kind that fills a picture with `@#%*` by brightness. The lines are drawn with characters of different widths, so the art only looks right in the HeadKasen font (see [Using it](#using-it)).

| [Orange braids](cases/2026-12-23_orange-braids/note.md), with tone | [Silver hair and fedora](cases/2026-12-23_silver-hair-fedora/note.md), with tone |
|---|---|
| ![Orange braids, with tone](cases/2026-12-23_orange-braids/stage2_white1x.png) | ![Silver hair and fedora, with tone](cases/2026-12-23_silver-hair-fedora/stage2_white1x.png) |

[Silver-haired elf looking up](cases/2026-12-22_elf-looking-up/note.md), line-art only:

![Silver-haired elf looking up, line-art only](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Tried with Claude Opus 5.6 at effort level Extra (xhigh).**
> The first skeleton (2026-12-21) was made in Antigravity. The rules and tools added since then, and the pictures in `cases/`, were made in Claude Code with Opus 5.6 at Extra. Whether other models or lower effort levels reach the same quality has not been checked yet.

**About the language:** the main rules are written in English with Korean terms mixed in, while the notes in `cases/`, the check lists and `ROADMAP.md` are in Korean. So far the skill has only been used in Korean. Nobody has tried a whole picture with requests in English yet.

## What works so far

- Several pictures have been drawn up to the **line-art** (stage 1). At least ten have gone on to **tone** (stage 2), and two of those are in `cases/`. Tone goes in only after you have approved the line-art, and it is decided once for each object.
- Eyes come first. The AI has to say what kind of eye it is (`eyetype`), scale and move the picture until both eyes fall on a good spot (`eyespot`), and choose the characters one by one (`eyeparts`). Somebody who did not draw the eyes has to look at them before the work goes on. Jaw, hair, bustline and hands go through `read → choose with a reason → draw → answer questions → review`; whatever skips a step stays marked as unfinished in the check list. Nose and mouth, clothes and ornaments have the questions and the review, without the choosing step.
- Clothes and ornaments can be drawn only after filling in a `table of things`, which says what the lines have to tell apart. At least eight pictures were drawn with that table from the start and carried on to tone. In a test where a finished picture was reworked to fit the table, the result was a tie. Of the 91 confirmed rules, 9 exist only as text, so they can be skipped.
- Every line, in any part, starts from its slope. The tool measures how many dots the line moves per row and names the character groups that have that slope. Joining groups of other slopes into a staircase is refused. The step of each group was measured on 300 works from Tera's diary.
- Long lines that are in the source but were not drawn are shown with numbers (`left`). Until each one is drawn or left out with a reason, the check list says unfinished. In a soft, blurry source, strands and folds are easily missed, so `[SOFT]` warns about it at the start.
- When the rules are printed, read marks stand scattered through the text, and all of them have to be handed back before that part can be drawn. This only checks that the text arrived whole.
- There is no perfect picture yet. `cases/` also records what went wrong and which versions were thrown away.
- One test has been made of drawing from scratch with nothing but this repository. The result is in [ROADMAP.md](ROADMAP.md).

## Installing

Pick your program: [Claude Code](#claude-code) · [Codex](#codex) · [ChatGPT](#chatgpt) · [Antigravity](#antigravity) · [Other tools](#other-tools)

You need Python 3.9 or later and Pillow. Whichever way you install the skill, you have to install these yourself. The font, [HeadKasen](https://github.com/Da1eth/HeadKasen), is included.

```bash
pip install Pillow
```

### Claude Code

Type this line into the chat. It installs the skill, the reviewer and the hooks together; you do not have to download the repository.

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

On versions below 2.1.275, enter `/plugin marketplace add unistcetacea-dev/aa-craft` and then `/plugin install aa-craft@aa-craft`. To get a new version, run `claude plugin update aa-craft@aa-craft` in a terminal. If you once copied the skill to `~/.claude/skills/aa-maker`, please delete that copy, or the old and the new skill will both show up.

### Codex

These two lines in a terminal install the skill and the hooks. Codex in the ChatGPT desktop app and the Codex CLI share the same settings, so restart the app if it is open.

```bash
codex plugin marketplace add unistcetacea-dev/aa-craft
codex plugin add aa-craft@aa-craft
```

- **Put `$aa-craft:aa-maker` in front of your request.** Example: `$aa-craft:aa-maker Turn this picture into line-art AA, stage 1`. Called this way, the rules arrive whole. If you just ask, Codex opens the file by itself; the file is long, so its middle gets cut, and on Windows the Korean text may break.
- **The hooks run only after you have allowed them once.** Check and allow them with `/hooks` in the CLI, or under Hooks in the app's Settings. After an update you will be asked again.
- To get a new version, run `codex plugin marketplace upgrade aa-craft` and then `codex plugin add aa-craft@aa-craft`.
- If your terminal has no `codex` command, you can tell Codex in the chat: `$skill-installer install https://github.com/unistcetacea-dev/aa-craft/tree/main/skills/aa-maker`. The hooks are missing then, and the skill is called `$aa-maker`.

Checked in Codex 0.167 on Windows (2026-12-23): it installs, the rules arrive whole, and both hooks block and send back as they should. That test used a stand-in model that only gives fixed answers. No GPT model has drawn a picture with it yet.

### ChatGPT

Custom GPTs were retired on December 11, 2026, so in ChatGPT this is a plugin too. In the desktop app, use the Codex way above. On the web, add it as a ZIP file.

1. **[Download aa-craft-chatgpt.zip](https://github.com/unistcetacea-dev/aa-craft/raw/main/dist/aa-craft-chatgpt.zip)** (about 2 MB; do not unpack it)
2. Add it under Plugins on ChatGPT's website with `Add ZIP file`. Whether you see that button depends on your plan and workspace settings.
3. Type `@` in the chat, choose AA Craft and give it a picture.

- There are no hooks on the web. Please check for yourself that a check list (`.check.md`) came with the AA and that it does not say `미완성` (unfinished).
- The work files may be gone after a break. If you save the canvas (`stage1.json`) and the `framed` folder each time a part is finished, you can go on from there.

The format of the ZIP was checked by installing it in Codex. It has not been tried on ChatGPT's website.

### Antigravity

The skill, the reviewer and the hooks are installed together. For the app, clone the repository into the plugin folder. The command is the same in PowerShell and in macOS and Linux terminals.

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Without Git, download the [zip file](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip), unpack it, and move the `aa-craft-main` folder inside it into `.gemini/config/plugins/` in your user folder.

To get a new version, run `git -C "$HOME/.gemini/config/plugins/aa-craft" pull`. If the plugin does not appear under Installed in Plugins on the left, restart the app. You can also turn it off or remove it there. With the Antigravity CLI you can use `agy plugin install https://github.com/unistcetacea-dev/aa-craft` instead.

Checked in the desktop app (2026-12-22, Windows): the plugin appears, and the hooks and the reviewer work. No picture has been drawn there from start to finish.

### Other tools

For other tools that follow the [Agent Skills](https://agentskills.io) format, download the repository and put the `skills/aa-maker` folder into that tool's `skills/` folder.

## Using it

Give the AI a picture and say "Turn this picture into line-art AA, stage 1". View the finished AA in HeadKasen at `16px` with a line height of `18px`. In another font the lines shift and break.

Every finished AA comes with a check list (`.check.md`), written in Korean. If there is no list, or its first line says `미완성` (unfinished), the picture did not go through all the steps.

### A new helper for each part (workflow, only when you ask)

Normally one conversation draws the whole picture, and each part is reviewed by somebody who did not draw it. If you say "draw it with the workflow", only the eyes are drawn in the conversation, and from the jaw to the ornaments a new helper draws each part by the same rules. Say "only up to the face" and it stops there so that you can look. The plugin installs it under the name `aa-craft:aa-by-parts`. In Codex, ChatGPT and Antigravity one conversation always draws everything.

It costs a lot. The first version of this workflow was run once: 12 helpers used 2.71 million tokens in 1 hour 43 minutes, while the same picture drawn in one conversation took 670,000 tokens and 49 minutes. The braids and the mouth came out better in the conversation. The present version includes what was learned there, but it has not yet drawn a picture to the end. The versions in 0.8.2 and 0.8.3 stop with an error as soon as they start, so use 0.9.0 or later.

You can also use the tool alone. It checks forbidden characters, blanks, character widths and how the lines join, and makes a picture at real size.

```bash
python skills/aa-maker/scripts/aa_tool.py check --aa draft.txt --out preview.png
```

## What is inside

- `skills/aa-maker/SKILL.md`: the order of work and how to use the tool
- `skills/aa-maker/references/rules-by-part.md`: the drawing rules. Each rule stands there once, and `aa_tool.py rules <part>` shows only those that concern that part
- the rest of `skills/aa-maker/references/`: character widths and width dots, what was learned from the works, a ledger with the evidence for each rule, and how to improve the skill
- `skills/aa-maker/resources/`: numbered rules and shapes to choose from for each part, pieces from the diary, the font
- `skills/aa-maker/scripts/aa_tool.py`: the tool for placing, drawing, checking and rendering
- `agents/aa-reviewer.md`, `agents-claude/aa-reviewer.md`: the reviewer, who looks at what somebody else drew. The text is the same; there is one file for Antigravity and one for Claude Code because their tools have different names. Codex and ChatGPT plugins have no place for a reviewer, so the same text is in `skills/aa-maker/references/reviewer.md`, where a new helper reads it
- `workflows/aa-by-parts.js`: the workflow in which a new helper draws each part (Claude Code)
- `hooks/`: hooks for Claude Code, Codex and Antigravity. They block editing the canvas file by hand, and when the check list says unfinished but the AI tries to stop without saying so, they send it back once
- `.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`, `hooks.json`: what the programs read when installing the plugin. Antigravity reads `hooks.json`, Claude Code reads `hooks/hooks.json`, and Codex reads `hooks/codex.json`
- `dist/aa-craft-chatgpt.zip`: the ZIP for ChatGPT on the web, made again with `tools/chatgpt_zip.py`
- `cases/`: for each picture, what was done and what did not work
- `tests/regress.py`: the checks to run after a change (`python tests/regress.py`)
- `tests/hair_gap.py`: numbers that compare the hair of a picture with the diary (`python tests/hair_gap.py picture.txt`)
- `ROADMAP.md`: the plan for improving the hair, and the results of the sharing test

## Licences and sources

- **Tool, rules and documents**: [MIT](LICENSE)
- **Faces and pieces from Tera's diary, and the AA in `cases/`**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may use them freely if you name "Tera (테라의 다이어리)" or this repository as the source.
- **The HeadKasen font**: © Daleth. You may use and share it if you name the source, but you may not sell the font file ([details](skills/aa-maker/resources/FONT_LICENSE.md)).
- The AA in `cases/` were drawn as practice from existing pictures. The original pictures are not included, and the rights to them and to the characters stay with their owners.
