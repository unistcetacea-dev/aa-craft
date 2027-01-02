# AA Craft (`aa-craft`)

**한국어** · [English](README.en.md) · [日本語](README.ja.md)

그림을 보고 **참치어장·2ch식 선화 아스키 아트**를 그리는 AI 스킬입니다. AA를 그리는 테라의 규칙과 작품, 그리고 AA 장인 유리카가 허락해 준 완성작을 바탕으로 만들었고, 누구나 쓰고 고칠 수 있는 자유 프로젝트입니다.

| [주황 땋은 머리](cases/2026-12-23_orange-braids/note.md), 톤까지 | [페도라를 쓴 은발](cases/2026-12-23_silver-hair-fedora/note.md), 톤까지 |
|---|---|
| ![주황 땋은 머리, 톤까지](cases/2026-12-23_orange-braids/stage2_white1x.png) | ![페도라를 쓴 은발, 톤까지](cases/2026-12-23_silver-hair-fedora/stage2_white1x.png) |

[올려다보는 은발 엘프](cases/2026-12-22_elf-looking-up/note.md), 1차 선화:

![올려다보는 은발 엘프, 1차 선화](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Claude Opus 5.6, 노력 단계 엑스트라(xhigh)로 시도했습니다.**
> 처음 뼈대(2026-12-21)는 Antigravity에서 만들던 것이고, 그 뒤의 규칙과 도구, `cases/`의 그림은 Claude Code에서 Opus 5.6 엑스트라로 만들었습니다. 위의 그림과 `cases/`는 0.16까지의 옛 도구로 그린 것입니다. 다른 모델이나 낮은 노력 단계에서 같은 수준이 나오는지는 아직 확인하지 못했습니다.

## 지금 어디까지 되나

- **0.17.0에서 그리는 도구를 통째로 바꿨습니다.** 글자를 하나씩 캔버스에 넣는 대신, 원본에서 읽은 선을 계획(`plan.txt`)에 적으면 도구가 그 선 위에 글자를 놓습니다. 한 선은 줄마다 같은 걸음으로 가고, 글자 사이의 자리와 이음은 도구가 맞춥니다.
- **선화가 먼저, 톤은 나중입니다.** 흰 바탕에 선만으로 그림을 끝낸 다음 그 위에 톤을 넣고, 선화와 톤을 넣은 것을 둘 다 드립니다. 선화만 부탁해도 됩니다. 머리와 리본의 두 선이 한 점에서 만나면 `|/`처럼 한 줄에서 닫습니다.
- **눈이 크기를 정합니다.** 원본에서 속눈썹과 홍채를 재어 두 눈이 줄에 잘 앉는 크기, 높이, 기울기를 찾고, 그다음에 글자를 고릅니다. 턱은 선 하나로 먼저 그어 얼굴이 맞는지 본 뒤에 글자를 놓고, 코와 입은 원본의 비율로 자리를 잡습니다.
- **모르는 것은 찾아봅니다.** 손, 신발, 리본, 접힌 팔 같은 것은 완성작에서 비슷한 자리를 찾아(`find`) 획을 몇 개로 어떻게 닫았는지 보고 그립니다.
- **도구는 막지 않고 알려 줍니다.** 걸음이 어긋난 이음, 허공에 뜬 끝, 긋지 않은 긴 선, 원본과 다른 비율을 줄 번호와 함께 말합니다. 알림이 없다고 좋은 그림은 아닙니다.
- **배경과 장면도 만듭니다 (0.18.0).** 무대, 도시, 숲 같은 장소를 그리고 다 그린 인물을 그 안에 세웁니다. 색을 넣을 수 있고, 글을 그대로 옮기는 복사용 페이지도 만듭니다. 밤이나 실루엣은 어두운 한자 톤을 깔고 가장자리를 곡선으로 오려 냅니다. 한 줄보다 작은 모양과 결을 따라 눕는 머리카락은 아직 못 하고, 실제 게시판에 붙여 보는 확인은 아직 하지 못했습니다.
- **길게 눕는 선, 다 그린 글의 색, 한자 톤 짐승 (0.19.0).** 바람에 날리는 옷자락 같은 선은 높이가 되돌아가지 않는 묶음을 이어 긋습니다(`sweep`). 다 그린 글은 글자를 하나도 바꾸지 않고 색만 입힐 수 있고(`tint`), 고친 뒤에는 다른 곳이 함께 바뀌지 않았는지 견줍니다(`same`). 털과 살까지 한자의 짙고 옅음으로 그리는 법도 들어갔지만, 이것은 아직 한 장으로만 해 봤습니다.
- **살짝 기운 선을 얇은 `l`로 밀어 긋지 않습니다 (0.20.0).** `l`을 줄마다 몇 도트씩 밀면 걸음이 고르더라도 선이 얇고 삐뚤어 보입니다. 이제 `|`를 한자리에 세우고 기울기는 한 곳에서 꺾습니다. 원본의 선이 줄마다 어디를 지나는지 숫자로 적어 주는 명령(`cross`)이 생겼고, 모자, 이빨, 렌즈, 기계를 그리는 법이 들어갔습니다. 기계 부분은 아직 확인받지 않은 내용입니다.
- **아직 약한 곳**: 세 획 넘게 모이는 머리끝, 살과 옷의 끝은 저절로 닫히지 않습니다. 완만하게 오른쪽으로 떨어지는 긴 선에는 아직 점선이 많습니다. 새 도구로 그린 그림은 몇 장뿐이고, 완벽한 그림은 아직 없습니다.
- 저장소만 받은 쪽이 처음부터 그려 보는 시험은 옛 판으로 한 번 했습니다. 결과는 [ROADMAP.md](ROADMAP.md)에 있습니다. 새 도구(0.17.0부터)로는 아직 안 했습니다.
- 0.16까지 만든 캔버스(`stage1.json`)는 새 도구로 열 수 없습니다. 이어 그리려면 [옛 판](https://github.com/unistcetacea-dev/aa-craft/tree/5c72d44e6ce8adb31b4501b5e757ec5def54b792)을 받아 주세요.

## 설치

쓰는 프로그램을 고르세요: [Claude Code](#claude-code) · [Codex](#codex) · [ChatGPT](#chatgpt) · [Antigravity](#antigravity) · [그 밖의 도구](#그-밖의-도구)

Python 3.9 이상과 Pillow, numpy가 필요합니다. 어느 쪽으로 깔든 이것은 직접 깔아야 합니다. 글꼴은 [HeadKasen](https://github.com/Da1eth/HeadKasen)이 들어 있어 따로 깔지 않아도 됩니다.

```bash
pip install Pillow numpy
```

### Claude Code

대화창에 아래 한 줄을 넣으면 스킬과 검수자가 함께 깔립니다. 저장소를 따로 받지 않아도 됩니다.

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

2.1.275보다 낮은 버전에서는 `/plugin marketplace add unistcetacea-dev/aa-craft` 다음에 `/plugin install aa-craft@aa-craft`를 넣습니다. 새 버전은 터미널에서 `claude plugin update aa-craft@aa-craft`로 받습니다. 예전에 `~/.claude/skills/aa-maker`로 복사해 두었다면 지워 주세요. 그대로 두면 옛 스킬과 새 스킬이 함께 뜹니다.

### Codex

터미널에 아래 두 줄을 넣으면 스킬이 깔립니다. ChatGPT 데스크톱 앱의 Codex와 Codex CLI가 같은 설정을 쓰니, 앱을 켜 두었다면 다시 켜 주세요.

```bash
codex plugin marketplace add unistcetacea-dev/aa-craft
codex plugin add aa-craft@aa-craft
```

- **부를 때는 `$aa-craft:aa-maker`를 앞에 붙여 주세요.** 예: `$aa-craft:aa-maker 이 그림을 어장용 AA 1차 선화로 만들어줘`. 이렇게 부르면 규칙이 통째로 들어갑니다. 그냥 부탁하면 Codex가 파일을 스스로 여는데, 길어서 가운데가 잘리고 윈도우에서는 한글이 깨질 수 있습니다.
- 새 판은 `codex plugin marketplace upgrade aa-craft` 다음에 `codex plugin add aa-craft@aa-craft`로 받습니다.
- 터미널에 `codex` 명령이 없으면 Codex 대화창에 `$skill-installer https://github.com/unistcetacea-dev/aa-craft/tree/main/skills/aa-maker 를 깔아줘`라고 해도 됩니다. 이때는 이름이 `$aa-maker`가 됩니다.

Codex 0.167(Windows)에서 깔리는 것과 규칙이 다 들어가는 것을 옛 판(0.11.0)으로 확인했습니다(2026-12-23). 정해 둔 답만 하는 가짜 모델로 한 시험이고, 0.17.0으로는 다시 해 보지 않았습니다. GPT 모델이 그림을 그려 본 적은 아직 없습니다.

### ChatGPT

나만의 GPT는 2026년 12월 11일에 없어져서, ChatGPT에서도 플러그인으로 씁니다. 데스크톱 앱에서는 위의 Codex 방법을 쓰고, 웹에서는 ZIP 파일로 넣습니다.

1. **[aa-craft-chatgpt.zip 내려받기](https://github.com/unistcetacea-dev/aa-craft/raw/main/dist/aa-craft-chatgpt.zip)** (약 5MB, 압축은 풀지 않습니다)
2. ChatGPT 웹의 Plugins에서 `Add ZIP file`로 넣습니다. 이 칸이 보이는지는 요금제와 워크스페이스 설정에 따라 다릅니다.
3. 대화창에서 `@`를 눌러 AA Craft를 고르고 그림을 줍니다.

- 쉬었다 오면 작업 파일이 사라질 수 있습니다. 부위가 하나 끝날 때마다 작업 폴더를 통째로 받아 두면 이어서 그릴 수 있습니다.

ZIP의 형식은 옛 판을 Codex에 깔아 확인했지만, ChatGPT 웹에 넣어 보지는 않았습니다.

### Antigravity

스킬과 검수자가 함께 깔립니다. 앱에서는 플러그인 폴더에 저장소를 받습니다. 아래 명령은 PowerShell과 macOS·Linux 터미널에서 똑같이 씁니다.

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Git이 없다면 [zip 파일](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip)을 받아 풀고, 안에 든 `aa-craft-main` 폴더를 사용자 폴더의 `.gemini/config/plugins/` 안으로 옮기면 됩니다.

새 버전은 `git -C "$HOME/.gemini/config/plugins/aa-craft" pull`로 받습니다. 왼쪽 Plugins의 Installed에 보이지 않으면 앱을 다시 켜 주세요. 끄고 지우는 것도 거기서 합니다. Antigravity CLI를 쓴다면 대신 `agy plugin install https://github.com/unistcetacea-dev/aa-craft`로 깔 수 있습니다.

데스크톱 앱에서 플러그인이 뜨고 검수자가 도는 것까지 옛 판(0.3.0)으로 확인했습니다(2026-12-22, Windows). 그림 한 장을 끝까지 그려 보지는 않았습니다.

### 그 밖의 도구

[Agent Skills](https://agentskills.io) 규격을 쓰는 다른 도구에서는 저장소를 받아 `skills/aa-maker` 폴더를 그 도구의 `skills/` 폴더에 넣으면 됩니다.

## 쓰기

그림을 주고 "이 그림을 어장용 AA 1차 선화로 만들어줘"라고 하면 됩니다. 완성한 AA는 HeadKasen `16px`, 줄 간격 `18px`로 봐 주세요.

### 도구만 쓰기

이미 그린 AA의 걸음과 이음, 열린 끝, 쓰지 않는 글자를 봅니다. 그림을 바꾸지는 않습니다.

```bash
python -X utf8 skills/aa-maker/scripts/aa_tool.py check --text draft.txt
```

## 들어 있는 것

- `skills/aa-maker/SKILL.md`: 그리는 순서와 도구 쓰는 법
- `skills/aa-maker/references/`: 선, 글자, 얼굴, 눈, 머리, 몸, 작은 물건, 톤을 부위별로 적은 규칙, 배경과 장면과 색을 다루는 법, 스킬을 고치는 순서
- `skills/aa-maker/resources/`: 다이어리 조각, 허락받은 완성작과 그것을 선마다 풀어 쓴 글, 거기서 센 표, 글꼴. 원본 그림은 넣지 않아서 시트에는 글자만 있습니다
- `skills/aa-maker/scripts/aa_tool.py`: 눈 재기, 자리 잡기, 그리기, 찾아보기, 도트 맞추기, 톤, 검사, 복사용 페이지 도구. 장면은 `scene.py`, 어두운 면은 `dark.py`
- `agents/aa-reviewer.md`, `agents-claude/aa-reviewer.md`: 그리지 않은 쪽에서 한 부위를 보는 검수자. 본문은 같고, 쓸 도구의 이름이 달라 Antigravity용과 Claude Code용을 나눔. Codex와 ChatGPT에서는 새 도우미가 `skills/aa-maker/references/critic.md`를 읽습니다
- `.claude-plugin/`, `.codex-plugin/`, `.antigravity-plugin/`: 플러그인으로 깔 때 쓰는 정보
- `dist/aa-craft-chatgpt.zip`: ChatGPT 웹에 넣는 ZIP. `tools/chatgpt_zip.py`로 다시 만듭니다
- `cases/`: 옛 도구로 그린 그림마다 무엇을 하고 무엇이 안 되었는지
- `tests/run.py`: 고친 뒤 돌리는 검사 (`python -X utf8 tests/run.py`)
- `ROADMAP.md`: 다음에 볼 것과 0.16까지의 기록

## 라이선스와 출처

- **도구, 규칙, 문서**: [MIT](LICENSE)
- **테라의 다이어리에서 온 얼굴과 조각, `cases/`의 AA**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko). "테라의 다이어리" 또는 이 저장소를 출처로 밝히면 자유롭게 쓸 수 있습니다.
- **글꼴 HeadKasen**: © Daleth. 출처를 밝히면 쓰고 나눌 수 있지만 글꼴 파일을 팔 수는 없습니다 ([자세히](skills/aa-maker/resources/FONT_LICENSE.md)).
- **작품 `O..`, `L..`과 거기서 뽑은 자료**: © 유리카. 이 스킬에 넣어도 된다고 허락받은 것입니다. MIT도 CC BY도 아니니, 다른 곳에 쓰려면 유리카에게 물어봐 주세요 ([자세히](skills/aa-maker/resources/MASTER_LICENSE.md)).
- `cases/`의 AA는 다른 그림을 보고 연습한 것입니다. 원본 그림은 넣지 않았고, 그 그림과 캐릭터의 권리는 원래 주인에게 있습니다.
