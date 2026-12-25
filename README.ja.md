# AA Craft (`aa-craft`)

[한국어](README.md) · [English](README.en.md) · **日本語**

絵を見て、**2ちゃんねるや韓国の掲示板TunaGround(참치어장)で使われる線画のアスキーアート(AA)** を描くAI用のスキルです。やる夫スレでおなじみの、線で描くAAです。AA作者テラの描き方の規則と作品をもとに作りました。誰でも使えて、誰でも直せるフリーのプロジェクトです。

明るさに合わせて`@#%*`で塗りつぶす欧米式のアスキーアートではありません。幅の違う文字で線を描くので、HeadKasenフォントで見ないと形が崩れます([使い方](#使い方))。

| [オレンジの三つ編み](cases/2026-12-23_orange-braids/note.md)、トーンあり | [フェドーラ帽の銀髪](cases/2026-12-23_silver-hair-fedora/note.md)、トーンあり |
|---|---|
| ![オレンジの三つ編み、トーンあり](cases/2026-12-23_orange-braids/stage2_white1x.png) | ![フェドーラ帽の銀髪、トーンあり](cases/2026-12-23_silver-hair-fedora/stage2_white1x.png) |

[見上げる銀髪のエルフ](cases/2026-12-22_elf-looking-up/note.md)、線画のみ:

![見上げる銀髪のエルフ、線画のみ](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Claude Opus 5.6、effort(努力レベル)はExtra(xhigh)で試しました。**
> 最初の骨組み(2026-12-21)はAntigravityで作ったもので、その後の規則とツール、`cases/`の絵は、Claude CodeのOpus 5.6 Extraで作りました。ほかのモデルや低いeffortでも同じ水準になるかどうかは、まだ確かめていません。

**言語について:** 主な規則は英語で書かれていて、韓国語の用語が混ざっています。`cases/`のメモ、チェックリスト、`ROADMAP.md`は韓国語です。これまで韓国語でしか使っておらず、日本語で頼んで一枚を最後まで描いたことはまだありません。

## いまできること

- **線画**(第1段階)まで描いた絵は何枚もあります。**トーン**(第2段階)まで入れた絵は少なくとも10枚で、そのうち2枚が`cases/`にあります。トーンは、線画に承認をもらってから、物ごとに一つずつ決めて入れます。
- 最初に描くのは目です。どんな目かを答え(`eyetype`)、絵を拡大・縮小したり動かしたりして両目がうまく収まる位置を探し(`eyespot`)、文字を一つずつ選んで(`eyeparts`)描きます。描き終えた目は、描いていない側の確認を受けてから次へ進みます。顎、髪、胸の線、手は`読む → 理由を書いて選ぶ → 描く → 質問に答える → レビュー`の順で進めます。飛ばした段階があると、チェックリストに未完成として残ります。鼻と口、服、飾りには選ぶ段階がなく、質問とレビューだけです。
- 服と飾りは、線で何を描き分けるのかを書く`物の表`を埋めてからでないと描けません。先に表を書いてトーンまで進めた絵は少なくとも8枚あります。描き終えた絵を表に合わせて直す試験では、引き分けでした。確定した規則91件のうち9件は文章だけなので、飛ばされることがあります。
- 線は、どの部位でも傾きから決めます。1行で何ドット動く線かを測ると、その傾きに合う文字の組が出ます。傾きの違う組をつないで階段状になると、保存できません。組ごとの動く幅は、テラのダイアリーの作品300点から測りました。
- 元の絵にあるのに描いていない長い線は、ツールが番号を付けて見せます(`left`)。描くか、省いた理由を書くまでは、チェックリストに未完成として残ります。元の絵がぼやけていると毛束やしわを見落としやすいので、位置を決めるときに`[SOFT]`で先に知らせます。
- 規則を表示すると、文章のあちこちに「読んだ印」が入っていて、それをすべて返さないとその部位を描けません。文章が最後まで届いたかどうかだけを確かめる仕組みです。
- 完璧な絵はまだありません。うまくいかなかったことや捨てた案も、`cases/`にそのまま書いてあります。
- このリポジトリだけを渡して最初から描かせる試験は、一度だけ行いました。結果は[ROADMAP.md](ROADMAP.md)にあります。

## インストール

使うプログラムを選んでください: [Claude Code](#claude-code) · [Codex](#codex) · [ChatGPT](#chatgpt) · [Antigravity](#antigravity) · [その他のツール](#その他のツール)

Python 3.9以上とPillowが必要です。どの方法でも、この二つはご自身で入れてください。フォントの[HeadKasen](https://github.com/Da1eth/HeadKasen)は同梱しているので、別に入れる必要はありません。

```bash
pip install Pillow
```

### Claude Code

チャット欄に次の1行を入れると、スキル、レビュー役、フックがまとめて入ります。リポジトリを別にダウンロードする必要はありません。

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

2.1.275より古い版では、`/plugin marketplace add unistcetacea-dev/aa-craft`のあとに`/plugin install aa-craft@aa-craft`を入れます。新しい版は、ターミナルで`claude plugin update aa-craft@aa-craft`を実行すると入ります。以前`~/.claude/skills/aa-maker`にコピーしていた場合は、そのコピーを消してください。残しておくと、古いスキルと新しいスキルが両方出てきます。

### Codex

ターミナルに次の2行を入れると、スキルとフックがまとめて入ります。ChatGPTデスクトップアプリのCodexとCodex CLIは同じ設定を使うので、アプリを開いていた場合は開き直してください。

```bash
codex plugin marketplace add unistcetacea-dev/aa-craft
codex plugin add aa-craft@aa-craft
```

- **頼むときは、先頭に`$aa-craft:aa-maker`を付けてください。** 例: `$aa-craft:aa-maker この絵を線画AA(第1段階)にして`。こう呼ぶと、規則が丸ごと入ります。付けずに頼むとCodexが自分でファイルを開きますが、長いので途中が切れ、Windowsでは韓国語が文字化けすることがあります。
- **フックは、一度許可しないと動きません。** CLIでは`/hooks`、アプリでは設定のHooksで内容を確かめて許可してください。新しい版を入れると、もう一度聞かれます。
- 新しい版は、`codex plugin marketplace upgrade aa-craft`のあとに`codex plugin add aa-craft@aa-craft`を実行すると入ります。
- ターミナルに`codex`コマンドがない場合は、Codexのチャット欄に`$skill-installer https://github.com/unistcetacea-dev/aa-craft/tree/main/skills/aa-maker をインストールして`と入れることもできます。この場合はフックが入らず、名前は`$aa-maker`になります。

Codex 0.167(Windows)で、インストールできること、規則が丸ごと入ること、二つのフックが止めたり差し戻したりすることまで確かめました(2026-12-23)。この試験では、決まった答えだけを返す代役のモデルを使いました。GPTのモデルで絵を描いたことはまだありません。

### ChatGPT

カスタムGPTは2026年12月11日に廃止されたので、ChatGPTでもプラグインとして使います。デスクトップアプリでは上のCodexの方法を使い、ウェブではZIPファイルで入れます。

1. **[aa-craft-chatgpt.zipをダウンロード](https://github.com/unistcetacea-dev/aa-craft/raw/main/dist/aa-craft-chatgpt.zip)**(約2MB。解凍はしません)
2. ChatGPTのウェブのPluginsで、`Add ZIP file`から入れます。このボタンが出るかどうかは、プランとワークスペースの設定によって変わります。
3. チャット欄で`@`を押してAA Craftを選び、絵を渡します。

- ウェブにはフックがありません。チェックリスト(`.check.md`)が一緒に出ているか、`미완성`(未完成)と書かれていないかを、ご自身で確かめてください。
- 時間を空けると、作業ファイルが消えることがあります。部位が一つ終わるたびにキャンバス(`stage1.json`)と`framed`フォルダを保存しておけば、続きから描けます。

ZIPの形式はCodexに入れて確かめましたが、ChatGPTのウェブで試したことはまだありません。

### Antigravity

スキル、レビュー役、フックがまとめて入ります。アプリでは、プラグインのフォルダにリポジトリを取り込みます。コマンドは、PowerShellでもmacOSやLinuxのターミナルでも同じです。

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Gitがない場合は、[zipファイル](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip)をダウンロードして解凍し、中の`aa-craft-main`フォルダを、ユーザーフォルダの`.gemini/config/plugins/`に移してください。

新しい版は`git -C "$HOME/.gemini/config/plugins/aa-craft" pull`で入ります。左のPluginsのInstalledに出てこないときは、アプリを開き直してください。オフにしたり消したりするのも、そこでできます。Antigravity CLIなら、代わりに`agy plugin install https://github.com/unistcetacea-dev/aa-craft`で入れられます。

デスクトップアプリで、プラグインが表示され、フックとレビュー役が動くことまで確かめました(2026-12-22、Windows)。絵を一枚最後まで描いたことはまだありません。

### その他のツール

[Agent Skills](https://agentskills.io)の形式を使うほかのツールでは、リポジトリをダウンロードして、`skills/aa-maker`フォルダをそのツールの`skills/`フォルダに入れてください。

## 使い方

絵を渡して、「この絵を線画AA(第1段階)にして」と頼んでください。できあがったAAは、HeadKasenの`16px`、行の高さ`18px`で見てください。ほかのフォントでは線がずれます。

できあがったAAには、韓国語のチェックリスト(`.check.md`)が付きます。チェックリストがない絵や、1行目に`미완성`(未完成)とある絵は、手順をすべて踏んでいない絵です。

### 部位ごとに新しい助手が描く(ワークフロー、頼んだときだけ)

ふだんは一つの会話で最後まで描き、部位ごとに、描いていない側がレビューします。「ワークフローで描いて」と頼むと、会話で描くのは目までで、顎から飾りまでは部位ごとに新しい助手が同じ規則で描きます。「顔まで」と言えば、そこで止まるので途中で見られます。プラグインで入れると、`aa-craft:aa-by-parts`という名前で一緒に入ります。Codex、ChatGPT、Antigravityでは、いつも一つの会話で描きます。

かなりのトークンを使います。このワークフローの最初の版を一度動かしたときは、助手12人が1時間43分で271万トークンを使いました。同じ絵を一つの会話で描いたときは、49分で67万トークンでした。三つ編みと口は、会話で描いたほうがよくできました。今の版にはそこで学んだことを入れてありますが、最後まで描いたことはまだありません。0.8.2と0.8.3に入っている版は始めてすぐエラーで止まるので、0.9.0以降を使ってください。

ツールだけを使うこともできます。使えない文字、空白、文字の幅、線のつながりを調べて、実寸の画像を作ります。

```bash
python skills/aa-maker/scripts/aa_tool.py check --aa draft.txt --out preview.png
```

## 入っているもの

- `skills/aa-maker/SKILL.md`: 描く順番とツールの使い方
- `skills/aa-maker/references/rules-by-part.md`: 描き方の規則。どの規則も一度だけ書いてあり、`aa_tool.py rules <部位>`がその部位に関わるものだけを見せます
- `skills/aa-maker/references/`のほかのファイル: 文字の幅と幅合わせの点、作品から学んだこと、規則ごとの根拠を書いた台帳、スキルを直す手順
- `skills/aa-maker/resources/`: 部位ごとの番号付きの規則と選ぶ形、ダイアリーから取った部品、フォント
- `skills/aa-maker/scripts/aa_tool.py`: 位置決め、描画、検査、画像作りのツール
- `agents/aa-reviewer.md`、`agents-claude/aa-reviewer.md`: 描いていない側から見るレビュー役。本文は同じですが、使うツールの名前が違うので、Antigravity用とClaude Code用に分けています。CodexとChatGPTのプラグインにはレビュー役を入れる場所がないので、同じ文章を`skills/aa-maker/references/reviewer.md`に置き、新しい助手に読ませます
- `workflows/aa-by-parts.js`: 部位ごとに新しい助手が描くワークフロー(Claude Code)
- `hooks/`: Claude Code、Codex、Antigravityで動くフック。キャンバスのファイルを手で直すのを止めます。また、チェックリストが未完成なのに、それを言わずに終わろうとすると一度差し戻します
- `.claude-plugin/`、`.codex-plugin/`、`.antigravity-plugin/`、`hooks.json`: プラグインとして入れるときに使う情報。`hooks.json`はAntigravity、`hooks/hooks.json`はClaude Code、`hooks/codex.json`はCodexが読みます
- `dist/aa-craft-chatgpt.zip`: ChatGPTのウェブに入れるZIP。`tools/chatgpt_zip.py`で作り直します
- `cases/`: 絵ごとに、何をして何がうまくいかなかったか
- `tests/regress.py`: 直したあとに動かす検査(`python tests/regress.py`)
- `tests/hair_gap.py`: 絵の髪をダイアリーと比べる数字(`python tests/hair_gap.py 絵.txt`)
- `ROADMAP.md`: 髪を直していく計画と、共有したときの試験の結果

## ライセンスと出典

- **ツール、規則、文書**: [MIT](LICENSE)
- **テラのダイアリーから取った顔と部品、`cases/`のAA**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)。「テラ(테라의 다이어리)」かこのリポジトリを出典として示せば、自由に使えます。
- **HeadKasenフォント**: © Daleth。出典を示せば使ったり配ったりできますが、フォントファイルを売ることはできません([詳しく](skills/aa-maker/resources/FONT_LICENSE.md))。
- `cases/`のAAは、ほかの絵を見て練習したものです。元の絵は入れておらず、その絵とキャラクターの権利は元の持ち主にあります。
