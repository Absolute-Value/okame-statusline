#!/usr/bin/env python3
"""okame_statusline.py を ~/.claude/ にコピーし、~/.claude/settings.json に statusLine を追加する。

    uv run --no-project install.py               # インストール
    uv run --no-project install.py --uninstall   # アンインストール

既存の設定は残す。初回のみ、元の settings.json を settings.json.okame.bak に退避する。
"""
import json
import shutil
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
claude_dir = Path.home() / ".claude"
dst = claude_dir / "okame_statusline.py"
settings_path = claude_dir / "settings.json"
backup_path = claude_dir / "settings.json.okame.bak"


def load_settings():
    if not settings_path.exists():
        return {}
    try:
        return json.loads(settings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        sys.exit(f"{settings_path} が JSON として読めません。手で直してから再実行してください。")


def save_settings(settings):
    settings_path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def q(p):
    # bash / cmd / PowerShell のどれで実行されても通るよう、空白がなければ引用符を付けない
    s = Path(p).as_posix()
    return f'"{s}"' if " " in s else s


def is_ours(status_line):
    return isinstance(status_line, dict) and "okame_statusline.py" in str(status_line.get("command", ""))


def install():
    claude_dir.mkdir(exist_ok=True)
    shutil.copy(here / "okame_statusline.py", dst)

    settings = load_settings()
    if settings_path.exists() and not backup_path.exists():
        shutil.copy(settings_path, backup_path)
    old = settings.get("statusLine")
    if old and not is_ours(old):
        print(f"既存の statusLine を置き換えます（元の設定は {backup_path} にあります）")

    # uv があれば uv run で起動（Python の更新に追従できる）。なければ今動いている Python の実体パスを使う
    uv = shutil.which("uv")
    runner = f"{q(uv)} run --no-project --quiet" if uv else q(sys.executable)
    settings["statusLine"] = {
        "type": "command",
        "command": f"{runner} {q(dst)}",
        "refreshInterval": 1,
    }
    save_settings(settings)
    print(f"インストールしました: {dst}")
    print("Claude Code を再起動（または新しいセッションを開始）するとステータスラインにオカメインコが出ます。")


def uninstall():
    settings = load_settings()
    if is_ours(settings.get("statusLine")):
        del settings["statusLine"]
        save_settings(settings)
        print(f"{settings_path} から statusLine を削除しました")
    else:
        print("statusLine はオカメインコのものではないので、そのままにしました")
    if dst.exists():
        dst.unlink()
        print(f"削除しました: {dst}")
    if backup_path.exists():
        print(f"インストール前の設定は {backup_path} に残っています（不要なら削除してください）")


if __name__ == "__main__":
    uninstall() if "--uninstall" in sys.argv[1:] else install()
