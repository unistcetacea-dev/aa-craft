# AA Craft (`aa-craft`)

그림을 보고 **참치어장·2ch식 선화 아스키 아트**를 그리는 AI 스킬입니다. AA를 그리는 테라의 규칙과 작품을 바탕으로 만들었고, 누구나 쓰고 고칠 수 있는 자유 프로젝트입니다.

*An agent skill for drawing East Asian line-art ASCII art (Shift-JIS, 2ch / Yaruo / TunaGround style) from a picture. Free to use and change. The documents are mostly in Korean.*

![올려다보는 은발 엘프, 1차 선화](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Claude Opus 5.6, 노력 단계 엑스트라(xhigh)로 시도했습니다.**
> 처음 뼈대(2026-12-21)는 Antigravity에서 만들던 것이고, 그 뒤의 규칙과 도구, `cases/`의 그림은 Claude Code에서 Opus 5.6 엑스트라로 만들었습니다. 다른 모델이나 낮은 노력 단계에서 같은 수준이 나오는지는 아직 확인하지 못했습니다.

## 지금 어디까지 되나

- **1차 선화**까지 그린 그림이 여럿이고, **톤(2차)**까지 넣어 본 그림은 둘입니다. 톤은 선화를 승인했다고 적은 뒤에만, 물건마다 하나씩 정해서 넣습니다.
- 눈은 그림을 키우고 줄이고 옮겨 본 자리에만 그릴 수 있고, 다른 사람이 통과시켜야 다음으로 넘어갑니다. 턱, 머리, 가슴선, 손은 `읽기 → 까닭을 적고 고르기 → 그리기 → 답하기 → 검수`를 거치지 않으면 다음으로 넘어가지 못하고, 확인표에 미완성으로 남습니다.
- 옷과 장식은 무엇을 가를지 적는 `물건 표`를 먼저 채워야 그릴 수 있습니다. 표를 첫 획부터 써서 끝까지 그린 그림은 아직 없고, 다 그린 그림을 표에 맞춰 고친 시험은 비겼습니다. 입에는 아직 순서가 없습니다. 확정 규칙 58개 가운데 13개는 글뿐이라 건너뛸 수 있습니다.
- 규칙을 띄우면 글 사이에 읽음 표시가 흩어져 있고, 그것을 모두 돌려줘야 그 부위를 그릴 수 있습니다. 글이 끝까지 닿았는지만 확인하는 장치입니다.
- 완벽한 그림은 아직 없습니다. `cases/`에 잘 안 된 것과 버린 안도 그대로 적어 두었습니다.
- 이 저장소만 받은 쪽이 처음부터 그려 보는 시험은 한 번 했습니다. 결과는 [ROADMAP.md](ROADMAP.md)에 있습니다.

## 설치

쓰는 프로그램을 고르세요: [Claude Code](#claude-code) · [Antigravity](#antigravity) · [그 밖의 도구](#그-밖의-도구)

Python 3.9 이상과 Pillow가 필요합니다. 어느 쪽으로 깔든 이것은 직접 깔아야 합니다. 글꼴은 [HeadKasen](https://github.com/Da1eth/HeadKasen)이 들어 있어 따로 깔지 않아도 됩니다.

```bash
pip install Pillow
```

### Claude Code

대화창에 아래 한 줄을 넣으면 스킬, 검수자, 훅이 함께 깔립니다. 저장소를 따로 받지 않아도 됩니다.

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

2.1.275보다 낮은 버전에서는 `/plugin marketplace add unistcetacea-dev/aa-craft` 다음에 `/plugin install aa-craft@aa-craft`를 넣습니다. 새 버전은 터미널에서 `claude plugin update aa-craft@aa-craft`로 받습니다. 예전에 `~/.claude/skills/aa-maker`로 복사해 두었다면 지워 주세요. 그대로 두면 옛 스킬과 새 스킬이 함께 뜹니다.

### Antigravity

스킬, 검수자, 훅이 함께 깔립니다. 앱에서는 플러그인 폴더에 저장소를 받습니다. 아래 명령은 PowerShell과 macOS·Linux 터미널에서 똑같이 씁니다.

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Git이 없다면 [zip 파일](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip)을 받아 풀고, 안에 든 `aa-craft-main` 폴더를 사용자 폴더의 `.gemini/config/plugins/` 안으로 옮기면 됩니다.

새 버전은 `git -C "$HOME/.gemini/config/plugins/aa-craft" pull`로 받습니다. 왼쪽 Plugins의 Installed에 보이지 않으면 앱을 다시 켜 주세요. 끄고 지우는 것도 거기서 합니다. Antigravity CLI를 쓴다면 대신 `agy plugin install https://github.com/unistcetacea-dev/aa-craft`로 깔 수 있습니다.

데스크톱 앱에서 플러그인이 뜨고 훅과 검수자가 도는 것까지 확인했습니다(2026-12-22, Windows). 그림 한 장을 끝까지 그려 보지는 않았습니다.

### 그 밖의 도구

[Agent Skills](https://agentskills.io) 규격을 쓰는 다른 도구에서는 저장소를 받아 `skills/aa-maker` 폴더를 그 도구의 `skills/` 폴더에 넣으면 됩니다.

## 쓰기

그림을 주고 "이 그림을 어장용 AA 1차 선화로 만들어줘"라고 하면 됩니다. 완성한 AA는 HeadKasen `16px`, 줄 간격 `18px`로 봐 주세요.

완성한 AA에는 확인표(`.check.md`)가 함께 나옵니다. 확인표가 없거나 "미완성"이면 순서를 다 거치지 않은 그림입니다.

도구만 따로 쓸 수도 있습니다. 금지 문자, 공백, 글자 폭, 선의 이음을 검사하고 1배 그림을 만듭니다.

```bash
python skills/aa-maker/scripts/aa_tool.py check --aa draft.txt --out preview.png
```

## 들어 있는 것

- `skills/aa-maker/SKILL.md`: 그리는 순서와 규칙
- `skills/aa-maker/references/`: 글자와 부위 모양 사전, 작품에서 배운 것, 규칙마다 근거를 적은 장부
- `skills/aa-maker/resources/`: 부위별 번호 규칙과 고를 모양, 다이어리 조각, 글꼴
- `skills/aa-maker/scripts/aa_tool.py`: 자리 잡기, 그리기, 검사, 그림 만들기 도구
- `agents/aa-reviewer.md`, `agents-claude/aa-reviewer.md`: 그리지 않은 쪽에서 보는 검수자. 본문은 같고, 쓸 도구의 이름이 달라 Antigravity용과 Claude Code용을 나눔
- `hooks/`: Claude Code와 Antigravity에서 도는 훅. 캔버스 파일을 손으로 고치는 것을 막고, 확인표가 미완성인데 그 말을 빼고 끝내려 하면 한 번 되돌립니다
- `.claude-plugin/`, `.antigravity-plugin/`, `hooks.json`: 플러그인으로 깔 때 쓰는 정보. `hooks.json`은 Antigravity가, `hooks/hooks.json`은 Claude Code가 읽습니다
- `cases/`: 그림마다 무엇을 하고 무엇이 안 되었는지
- `tests/regress.py`: 고친 뒤 돌리는 검사 (`python tests/regress.py`)
- `tests/hair_gap.py`: 그림의 머리를 다이어리와 견주는 숫자 (`python tests/hair_gap.py 그림.txt`)
- `ROADMAP.md`: 머리를 계속 고쳐 가는 계획과 공유 시험 결과

## 라이선스와 출처

- **도구, 규칙, 문서**: [MIT](LICENSE)
- **테라의 다이어리에서 온 얼굴과 조각, `cases/`의 AA**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ko). "테라의 다이어리" 또는 이 저장소를 출처로 밝히면 자유롭게 쓸 수 있습니다.
- **글꼴 HeadKasen**: © Daleth. 출처를 밝히면 쓰고 나눌 수 있지만 글꼴 파일을 팔 수는 없습니다 ([자세히](skills/aa-maker/resources/FONT_LICENSE.md)).
- `cases/`의 AA는 다른 그림을 보고 연습한 것입니다. 원본 그림은 넣지 않았고, 그 그림과 캐릭터의 권리는 원래 주인에게 있습니다.
