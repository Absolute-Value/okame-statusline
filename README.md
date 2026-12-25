# okame-statusline

Claude Code のステータスラインに、ドット絵のオカメインコを常駐させます。

![preview](preview.png)

- 10 秒ごとに、動きとセリフが組で変わります
  - ゆらゆら（正面・横向き）、ダンス、ふくふく、くるり、うたう、毛づくろい、羽ばたき（正面・横向き）
- 深夜 1〜6 時は丸くなって眠ります（`zzz…`）
- コンテキスト使用率が 80% を超えると「そろそろ /compact ？」と言います
- 横にモデル名・フォルダ名・git ブランチ・コンテキスト使用率を表示します

## 必要なもの

- [Claude Code](https://code.claude.com/)
- [uv](https://docs.astral.sh/uv/)（おすすめ）または Python 3.8 以上
- 24bit カラー（truecolor）に対応したターミナル
  （Windows Terminal、iTerm2、VS Code のターミナルなど）

外部ライブラリは使いません。

## インストール

```sh
git clone https://github.com/Absolute-Value/okame-statusline.git
cd okame-statusline
```

uv がある場合（Windows など）:

```sh
uv run --no-project install.py
```

uv がない場合（Ubuntu など、Python が入っている環境）:

```sh
python3 install.py      # Windows では python install.py
```

uv で実行すると、ステータスラインも uv 経由で起動するように設定されます。
python3 で実行すると、そのとき使った Python で起動するように設定されます。

Claude Code を再起動（または新しいセッションを開始）すると、ステータスラインにオカメインコが出ます。

インストーラーは次のことをします。

- `okame_statusline.py` を `~/.claude/` にコピー
- `~/.claude/settings.json` に `statusLine` を追加（ほかの設定はそのまま）
- 初回のみ、元の `settings.json` を `~/.claude/settings.json.okame.bak` に保存

すでに別の `statusLine` を設定している場合は置き換わります。元の設定はバックアップに残ります。

## アンインストール

```sh
uv run --no-project install.py --uninstall      # または: python3 install.py --uninstall
```

`settings.json` から `statusLine` を削除し、`~/.claude/okame_statusline.py` を削除します。

## 手動で設定する場合

`~/.claude/settings.json` に次を追加します（パスは環境に合わせてください）。

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 /path/to/okame_statusline.py",
    "refreshInterval": 1
  }
}
```

## ライセンス

[CC BY-ND 4.0](LICENSE)（クリエイティブ・コモンズ 表示-改変禁止 4.0 国際）

- 改変していないものは、作者表示（Absolute-Value）を残せば自由に共有できます（商用利用も可）
- 自分の環境で色やセリフなどを改造して使うのは自由です
- 改造したものを公開・配布することはできません
