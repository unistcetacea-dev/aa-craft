# AA Craft (`aa-craft`)

[한국어](README.md) · **English** · [日本語](README.ja.md)

An AI skill that looks at a picture and draws it as **line-art ASCII art (AA) in the style of 2ch and TunaGround** (Shift-JIS art, the kind used in Yaruo threads). It is built on the rules and works of Tera, who draws AA, and on finished works of the AA artist Yurika (유리카), who allowed their use. It is a free project: anyone may use it and change it.

This is not the Western kind that fills a picture with `@#%*` by brightness. The lines are drawn with characters of different widths, so the art only looks right in the HeadKasen font (see [Using it](#using-it)).

| [Orange braids](cases/2026-12-23_orange-braids/note.md), with tone | [Silver hair and fedora](cases/2026-12-23_silver-hair-fedora/note.md), with tone |
|---|---|
| ![Orange braids, with tone](cases/2026-12-23_orange-braids/stage2_white1x.png) | ![Silver hair and fedora, with tone](cases/2026-12-23_silver-hair-fedora/stage2_white1x.png) |

[Silver-haired elf looking up](cases/2026-12-22_elf-looking-up/note.md), line-art only:

![Silver-haired elf looking up, line-art only](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Tried with Claude Opus 5.6 at effort level Extra (xhigh).**
> The first skeleton (2026-12-21) was made in Antigravity. The rules and tools added since then, and the pictures in `cases/`, were made in Claude Code with Opus 5.6 at Extra. The pictures above and in `cases/` were drawn with the old tool, up to 0.16. Whether other models or lower effort levels reach the same quality has not been checked yet.

**About the language:** the rules and the tool speak English, while the notes in `cases/` and `ROADMAP.md` are in Korean. So far the skill has only been used in Korean. Nobody has tried a whole picture with requests in English yet.

## What works so far

- **0.17.0 has a new drawing tool.** Characters are no longer put on a canvas one by one: the lines read off the source are written into a plan (`plan.txt`), and the tool lays characters on them. A line keeps the same step from row to row, and the tool works out the places and joins between the characters.
- **Lines first, tone later.** The lines are finished alone on white, then tone goes on them, and you get both versions. You can also ask for the lines only. Where two edges of hair or ribbon run into one point, they are closed in a single row, for example with `|/`.
- **The eyes decide the size.** Lash and iris are measured in the source to find the size, height and turn at which both eyes sit well on the rows; only then are characters chosen. The jaw is first drawn as one line, to see whether the face is right, before any character goes on it. Nose and mouth are placed by the proportions of the source.
- **What is not known is looked up.** For hands, shoes, bows or folded arms the tool finds similar places in finished works (`find`), to see how many strokes were used and how the form was closed.
- **The tool tells, it does not block.** It names joins that are off their step, ends that hang in the air, long lines that nobody drew and proportions that differ from the source, each with its row. No notice does not mean a good picture.
- **Backgrounds and scenes (0.18.0).** It draws places such as a stage, a city or a forest and sets a finished figure in them. It can add colour, and it makes a page that copies the text to the letter. For a night or a silhouette it lays a dark tone of kanji and cuts its edges into curves. Shapes smaller than one row and hair whose kanji lean with the flow are still beyond it, and pasting on a real board has not been checked yet.
- **Long shallow lines, colour on a finished text, a beast in kanji tone (0.19.0).** Edges such as cloth in the wind are laid as a chain of groups whose height never turns back (`sweep`). A finished text can be coloured without changing one character (`tint`), and after a repair the tool compares whether anything else changed (`same`). There is also a way to draw fur and skin out of darker and paler kanji, tried on one picture so far.
- **No more gentle lines out of thin, sliding `l` (0.20.0).** An `l` pushed aside by a few dots in every row looks thin and crooked even when each step is the same. Now `|` stands in one place and the lean goes into one turn. A new command (`cross`) lists where each line of the source crosses every row, and there are notes on hats, teeth, lenses and machines. The part on machines has not been confirmed yet.
- **Still weak**: tips where more than three strokes meet, and the ends of skin and clothes, do not close by themselves. Long lines that fall gently to the right still come out dotted too often. Only a few pictures have been drawn with the new tool, and there is no perfect one yet.
- Drawing from scratch with nothing but this repository was tested once, with an old version. The result is in [ROADMAP.md](ROADMAP.md). It has not been tested with the new tool (0.17.0 and later).
- Canvases made with versions up to 0.16 (`stage1.json`) cannot be opened with the new tool. To go on with one, take the [old version](https://github.com/unistcetacea-dev/aa-craft/tree/5c72d44e6ce8adb31b4501b5e757ec5def54b792).

## Installing

Pick your program: [Claude Code](#claude-code) · [Codex](#codex) · [ChatGPT](#chatgpt) · [Antigravity](#antigravity) · [Other tools](#other-tools)

You need Python 3.9 or later, Pillow and numpy. Whichever way you install the skill, you have to install these yourself. The font, [HeadKasen](https://github.com/Da1eth/HeadKasen), is included.

```bash
pip install Pillow numpy
```

### Claude Code

Type this line into the chat. It installs the skill and the reviewer together; you do not have to download the repository.

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

On versions below 2.1.275, enter `/plugin marketplace add unistcetacea-dev/aa-craft` and then `/plugin install aa-craft@aa-craft`. To get a new version, run `claude plugin update aa-craft@aa-craft` in a terminal. If you once copied the skill to `~/.claude/skills/aa-maker`, please delete that copy, or the old and the new skill will both show up.

### Codex

These two lines in a terminal install the skill. Codex in the ChatGPT desktop app and the Codex CLI share the same settings, so restart the app if it is open.

```bash
codex plugin marketplace add unistcetacea-dev/aa-craft
codex plugin add aa-craft@aa-craft
```

- **Put `$aa-craft:aa-maker` in front of your request.** Example: `$aa-craft:aa-maker Turn this picture into line-art AA, stage 1`. Called this way, the rules arrive whole. If you just ask, Codex opens the file by itself; the file is long, so its middle gets cut, and on Windows the Korean text may break.
- To get a new version, run `codex plugin marketplace upgrade aa-craft` and then `codex plugin add aa-craft@aa-craft`.
- If your terminal has no `codex` command, you can tell Codex in the chat: `$skill-installer install https://github.com/unistcetacea-dev/aa-craft/tree/main/skills/aa-maker`. The skill is then called `$aa-maker`.

Checked in Codex 0.167 on Windows with an old version, 0.11.0 (2026-12-23): it installs and the rules arrive whole. That test used a stand-in model that only gives fixed answers, and it has not been repeated with 0.17.0. No GPT model has drawn a picture with it yet.

### ChatGPT

Custom GPTs were retired on December 11, 2026, so in ChatGPT this is a plugin too. In the desktop app, use the Codex way above. On the web, add it as a ZIP file.

1. **[Download aa-craft-chatgpt.zip](https://github.com/unistcetacea-dev/aa-craft/raw/main/dist/aa-craft-chatgpt.zip)** (about 5 MB; do not unpack it)
2. Add it under Plugins on ChatGPT's website with `Add ZIP file`. Whether you see that button depends on your plan and workspace settings.
3. Type `@` in the chat, choose AA Craft and give it a picture.

- The work files may be gone after a break. If you save the whole work folder each time a part is finished, you can go on from there.

The format of the ZIP was checked by installing an old version in Codex. It has not been tried on ChatGPT's website.

### Antigravity

The skill and the reviewer are installed together. For the app, clone the repository into the plugin folder. The command is the same in PowerShell and in macOS and Linux terminals.

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Without Git, download the [zip file](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip), unpack it, and move the `aa-craft-main` folder inside it into `.gemini/config/plugins/` in your user folder.

To get a new version, run `git -C "$HOME/.gemini/config/plugins/aa-craft" pull`. If the plugin does not appear under Installed in Plugins on the left, restart the app. You can also turn it off or remove it there. With the Antigravity CLI you can use `agy plugin install https://github.com/unistcetacea-dev/aa-craft` instead.

Checked in the desktop app with an old version, 0.3.0 (2026-12-22, Windows): the plugin appears and the reviewer works. No picture has been drawn there from start to finish.

### Other tools

For other tools that follow the [Agent Skills](https://agentskills.io) format, download the repository and put the `skills/aa-maker` folder into that tool's `skills/` folder.

## Using it

Give the AI a picture and say "Turn this picture into line-art AA, stage 1". View the finished AA in HeadKasen at `16px` with a line height of `18px`. In another font the lines shift and break.

### Using the tool alone

It looks at the steps, joins and open ends of an AA that is already drawn, and at characters that should not be used. It changes nothing.

```bash
python -X utf8 skills/aa-maker/scripts/aa_tool.py check --text draft.txt
```

## What is inside

- `skills/aa-maker/SKILL.md`: the order of work and how to use the tool
- `skills/aa-maker/references/`: the rules for lines, characters, face, eyes, hair, body, small things and tone, part by part, how to make backgrounds, scenes and colour, and how to improve the skill
- `skills/aa-maker/resources/`: pieces from the diary, the finished works that may be used and texts that take them apart line by line, tables counted from them, the font. The source pictures are not included, so the sheets show the text alone
- `skills/aa-maker/scripts/aa_tool.py`: the tool for measuring eyes, placing, drawing, looking things up, aligning dots, tone, checking and a page to copy from; `scene.py` is for scenes, `dark.py` for dark planes
- `agents/aa-reviewer.md`, `agents-claude/aa-reviewer.md`: the reviewer, who looks at one part that somebody else drew. The text is the same; there is one file for Antigravity and one for Claude Code because their tools have different names. In Codex and ChatGPT a new helper reads `skills/aa-maker/references/critic.md`
- `.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`: what the programs read when installing the plugin
- `dist/aa-craft-chatgpt.zip`: the ZIP for ChatGPT on the web, made again with `tools/chatgpt_zip.py`
- `cases/`: for each picture drawn with the old tool, what was done and what did not work
- `tests/run.py`: the checks to run after a change (`python -X utf8 tests/run.py`)
- `ROADMAP.md`: what comes next, and the record up to 0.16

## Licences and sources

- **Tool, rules and documents**: [MIT](LICENSE)
- **Faces and pieces from Tera's diary, and the AA in `cases/`**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You may use them freely if you name "Tera (테라의 다이어리)" or this repository as the source.
- **The HeadKasen font**: © Daleth. You may use and share it if you name the source, but you may not sell the font file ([details](skills/aa-maker/resources/FONT_LICENSE.md)).
- **The works `O..` and `L..` and the material taken from them**: © Yurika (유리카), who has allowed this skill to contain them. They are neither MIT nor CC BY; to use them anywhere else, ask Yurika ([details](skills/aa-maker/resources/MASTER_LICENSE.md)).
- The AA in `cases/` were drawn as practice from existing pictures. The original pictures are not included, and the rights to them and to the characters stay with their owners.
