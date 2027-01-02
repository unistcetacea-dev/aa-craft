# AA Craft (`aa-craft`)

[한국어](README.md) · [English](README.en.md) · **日本語**

絵を見て、**2ちゃんねるや韓国の掲示板TunaGround(참치어장)で使われる線画のアスキーアート(AA)** を描くAI用のスキルです。やる夫スレでおなじみの、線で描くAAです。AA作者テラの描き方の規則と作品、そしてAA職人ユリカ(유리카)が許可してくれた完成作をもとに作りました。誰でも使えて、誰でも直せるフリーのプロジェクトです。

明るさに合わせて`@#%*`で塗りつぶす欧米式のアスキーアートではありません。幅の違う文字で線を描くので、HeadKasenフォントで見ないと形が崩れます([使い方](#使い方))。

| [オレンジの三つ編み](cases/2026-12-23_orange-braids/note.md)、トーンあり | [フェドーラ帽の銀髪](cases/2026-12-23_silver-hair-fedora/note.md)、トーンあり |
|---|---|
| ![オレンジの三つ編み、トーンあり](cases/2026-12-23_orange-braids/stage2_white1x.png) | ![フェドーラ帽の銀髪、トーンあり](cases/2026-12-23_silver-hair-fedora/stage2_white1x.png) |

[見上げる銀髪のエルフ](cases/2026-12-22_elf-looking-up/note.md)、線画のみ:

![見上げる銀髪のエルフ、線画のみ](cases/2026-12-22_elf-looking-up/stage1_white1x.png)

> **Claude Opus 5.6、effort(努力レベル)はExtra(xhigh)で試しました。**
> 最初の骨組み(2026-12-21)はAntigravityで作ったもので、その後の規則とツール、`cases/`の絵は、Claude CodeのOpus 5.6 Extraで作りました。上の絵と`cases/`は、0.16までの古いツールで描いたものです。ほかのモデルや低いeffortでも同じ水準になるかどうかは、まだ確かめていません。

**言語について:** 規則とツールの表示は英語です。`cases/`のメモと`ROADMAP.md`は韓国語です。これまで韓国語でしか使っておらず、日本語で頼んで一枚を最後まで描いたことはまだありません。

## いまできること

- **0.17.0で、描くツールを丸ごと入れ替えました。** 文字を一つずつキャンバスに置くのではなく、元の絵から読んだ線を計画(`plan.txt`)に書くと、ツールがその線の上に文字を置きます。一本の線は行ごとに同じ幅で進み、文字どうしの位置とつながりはツールが合わせます。
- **線画が先、トーンは後です。** 白地に線だけで絵を仕上げてからトーンを入れ、線画とトーン入りの両方をお渡しします。線画だけ頼むこともできます。髪やリボンの二本の線が一点で出会うところは、`|/`のように1行で閉じます。
- **目が大きさを決めます。** 元の絵でまつ毛と虹彩を測り、両目が行にうまく収まる大きさ、高さ、傾きを探してから文字を選びます。顎は、まず一本の線で引いて顔が合っているかを見てから文字を置き、鼻と口は元の絵の比率で位置を決めます。
- **分からないものは調べます。** 手、靴、リボン、組んだ腕などは、完成作から似た場所を探し(`find`)、何本の線でどう閉じているかを見てから描きます。
- **ツールは止めずに知らせます。** 幅がずれたつながり、宙に浮いた線の端、描いていない長い線、元の絵と違う比率を、行の番号と一緒に知らせます。知らせがないからといって、よい絵とは限りません。
- **背景と場面も作ります (0.18.0)。** ステージ、街、森のような場所を描き、仕上げた人物をその中に立たせます。色も付けられ、テキストをそのまま写すコピー用ページも作ります。夜やシルエットは、濃い漢字トーンを敷いて縁を曲線に切り抜きます。一行より小さい形と、流れに沿って寝る髪はまだできません。実際の掲示板に貼る確認もまだです。
- **長くなだらかな線、仕上げた文字への色付け、漢字トーンの獣 (0.19.0)。** 風になびく布のような線は、高さが戻らない組をつないで引きます(`sweep`)。仕上げた文字は一字も変えずに色だけを付けられ(`tint`)、直したあとはほかの場所まで変わっていないかを比べます(`same`)。毛並みや肌まで漢字の濃淡で描く方法も入りましたが、まだ一枚でしか試していません。
- **わずかに傾いた線を細い `l` でずらして引くのをやめました (0.20.0)。** `l` を一行ごとに数ドットずつずらすと、歩幅がそろっていても線が細く、曲がって見えます。今は `|` を同じ位置に立て、傾きは一か所で折ります。原画の線が各行のどこを通るかを数字で出すコマンド(`cross`)と、帽子、歯、レンズ、機械の描き方が加わりました。機械の部分はまだ確認を受けていません。
- **まだ弱いところ**: 四本以上の線が集まる毛先と、肌や服の端は、自動では閉じません。ゆるやかに右へ落ちる長い線は、まだ点線になりがちです。新しいツールで描いた絵は数枚だけで、完璧な絵はまだありません。
- このリポジトリだけを渡して最初から描かせる試験は、古い版で一度だけ行いました。結果は[ROADMAP.md](ROADMAP.md)にあります。新しいツール(0.17.0以降)ではまだ行っていません。
- 0.16までのキャンバス(`stage1.json`)は、新しいツールでは開けません。続きを描くときは[古い版](https://github.com/unistcetacea-dev/aa-craft/tree/5c72d44e6ce8adb31b4501b5e757ec5def54b792)を使ってください。

## インストール

使うプログラムを選んでください: [Claude Code](#claude-code) · [Codex](#codex) · [ChatGPT](#chatgpt) · [Antigravity](#antigravity) · [その他のツール](#その他のツール)

Python 3.9以上とPillow、numpyが必要です。どの方法でも、これらはご自身で入れてください。フォントの[HeadKasen](https://github.com/Da1eth/HeadKasen)は同梱しているので、別に入れる必要はありません。

```bash
pip install Pillow numpy
```

### Claude Code

チャット欄に次の1行を入れると、スキルとレビュー役がまとめて入ります。リポジトリを別にダウンロードする必要はありません。

```text
/plugin install aa-craft --marketplace unistcetacea-dev/aa-craft
```

2.1.275より古い版では、`/plugin marketplace add unistcetacea-dev/aa-craft`のあとに`/plugin install aa-craft@aa-craft`を入れます。新しい版は、ターミナルで`claude plugin update aa-craft@aa-craft`を実行すると入ります。以前`~/.claude/skills/aa-maker`にコピーしていた場合は、そのコピーを消してください。残しておくと、古いスキルと新しいスキルが両方出てきます。

### Codex

ターミナルに次の2行を入れると、スキルが入ります。ChatGPTデスクトップアプリのCodexとCodex CLIは同じ設定を使うので、アプリを開いていた場合は開き直してください。

```bash
codex plugin marketplace add unistcetacea-dev/aa-craft
codex plugin add aa-craft@aa-craft
```

- **頼むときは、先頭に`$aa-craft:aa-maker`を付けてください。** 例: `$aa-craft:aa-maker この絵を線画AA(第1段階)にして`。こう呼ぶと、規則が丸ごと入ります。付けずに頼むとCodexが自分でファイルを開きますが、長いので途中が切れ、Windowsでは韓国語が文字化けすることがあります。
- 新しい版は、`codex plugin marketplace upgrade aa-craft`のあとに`codex plugin add aa-craft@aa-craft`を実行すると入ります。
- ターミナルに`codex`コマンドがない場合は、Codexのチャット欄に`$skill-installer https://github.com/unistcetacea-dev/aa-craft/tree/main/skills/aa-maker をインストールして`と入れることもできます。この場合、名前は`$aa-maker`になります。

Codex 0.167(Windows)で、インストールできることと規則が丸ごと入ることを、古い版(0.11.0)で確かめました(2026-12-23)。決まった答えだけを返す代役のモデルを使った試験で、0.17.0ではまだ試していません。GPTのモデルで絵を描いたことはまだありません。

### ChatGPT

カスタムGPTは2026年12月11日に廃止されたので、ChatGPTでもプラグインとして使います。デスクトップアプリでは上のCodexの方法を使い、ウェブではZIPファイルで入れます。

1. **[aa-craft-chatgpt.zipをダウンロード](https://github.com/unistcetacea-dev/aa-craft/raw/main/dist/aa-craft-chatgpt.zip)**(約5MB。解凍はしません)
2. ChatGPTのウェブのPluginsで、`Add ZIP file`から入れます。このボタンが出るかどうかは、プランとワークスペースの設定によって変わります。
3. チャット欄で`@`を押してAA Craftを選び、絵を渡します。

- 時間を空けると、作業ファイルが消えることがあります。部位が一つ終わるたびに作業フォルダを丸ごと保存しておけば、続きから描けます。

ZIPの形式は古い版をCodexに入れて確かめましたが、ChatGPTのウェブで試したことはまだありません。

### Antigravity

スキルとレビュー役がまとめて入ります。アプリでは、プラグインのフォルダにリポジトリを取り込みます。コマンドは、PowerShellでもmacOSやLinuxのターミナルでも同じです。

```bash
git clone https://github.com/unistcetacea-dev/aa-craft.git "$HOME/.gemini/config/plugins/aa-craft"
```

Gitがない場合は、[zipファイル](https://github.com/unistcetacea-dev/aa-craft/archive/refs/heads/main.zip)をダウンロードして解凍し、中の`aa-craft-main`フォルダを、ユーザーフォルダの`.gemini/config/plugins/`に移してください。

新しい版は`git -C "$HOME/.gemini/config/plugins/aa-craft" pull`で入ります。左のPluginsのInstalledに出てこないときは、アプリを開き直してください。オフにしたり消したりするのも、そこでできます。Antigravity CLIなら、代わりに`agy plugin install https://github.com/unistcetacea-dev/aa-craft`で入れられます。

デスクトップアプリで、プラグインが表示され、レビュー役が動くことまで、古い版(0.3.0)で確かめました(2026-12-22、Windows)。絵を一枚最後まで描いたことはまだありません。

### その他のツール

[Agent Skills](https://agentskills.io)の形式を使うほかのツールでは、リポジトリをダウンロードして、`skills/aa-maker`フォルダをそのツールの`skills/`フォルダに入れてください。

## 使い方

絵を渡して、「この絵を線画AA(第1段階)にして」と頼んでください。できあがったAAは、HeadKasenの`16px`、行の高さ`18px`で見てください。ほかのフォントでは線がずれます。

### ツールだけを使う

すでに描いたAAについて、線の進み幅とつながり、開いたままの端、使わない文字を調べます。絵は変えません。

```bash
python -X utf8 skills/aa-maker/scripts/aa_tool.py check --text draft.txt
```

## 入っているもの

- `skills/aa-maker/SKILL.md`: 描く順番とツールの使い方
- `skills/aa-maker/references/`: 線、文字、顔、目、髪、体、小さな物、トーンを部位ごとに書いた規則、背景と場面と色の扱い方、スキルを直す手順
- `skills/aa-maker/resources/`: ダイアリーから取った部品、許可をもらった完成作とそれを線ごとに読み解いた文章、そこから数えた表、フォント。元の絵は入れていないので、シートには文字だけがあります
- `skills/aa-maker/scripts/aa_tool.py`: 目の計測、位置決め、描画、調べもの、ドット合わせ、トーン、検査、コピー用ページのツール。場面は`scene.py`、暗い面は`dark.py`
- `agents/aa-reviewer.md`、`agents-claude/aa-reviewer.md`: 描いていない側から一つの部位を見るレビュー役。本文は同じですが、使うツールの名前が違うので、Antigravity用とClaude Code用に分けています。CodexとChatGPTでは、新しい助手が`skills/aa-maker/references/critic.md`を読みます
- `.claude-plugin/`、`.codex-plugin/`、`.antigravity-plugin/`: プラグインとして入れるときに使う情報
- `dist/aa-craft-chatgpt.zip`: ChatGPTのウェブに入れるZIP。`tools/chatgpt_zip.py`で作り直します
- `cases/`: 古いツールで描いた絵ごとに、何をして何がうまくいかなかったか
- `tests/run.py`: 直したあとに動かす検査(`python -X utf8 tests/run.py`)
- `ROADMAP.md`: 次に見ることと、0.16までの記録

## ライセンスと出典

- **ツール、規則、文書**: [MIT](LICENSE)
- **テラのダイアリーから取った顔と部品、`cases/`のAA**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja)。「テラ(테라의 다이어리)」かこのリポジトリを出典として示せば、自由に使えます。
- **HeadKasenフォント**: © Daleth。出典を示せば使ったり配ったりできますが、フォントファイルを売ることはできません([詳しく](skills/aa-maker/resources/FONT_LICENSE.md))。
- **作品`O..`、`L..`と、そこから取った資料**: © ユリカ(유리카)。このスキルに入れる許可をもらっています。MITでもCC BYでもないので、ほかの場所で使うときはユリカに聞いてください([詳しく](skills/aa-maker/resources/MASTER_LICENSE.md))。
- `cases/`のAAは、ほかの絵を見て練習したものです。元の絵は入れておらず、その絵とキャラクターの権利は元の持ち主にあります。
