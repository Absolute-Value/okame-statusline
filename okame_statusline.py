#!/usr/bin/env python3
"""Claude Code ステータスラインに常駐するミニオカメインコ

Claude Code から stdin で JSON を受け取り、4行のドット絵＋情報を出力する。
refreshInterval で毎秒呼ばれる想定。時刻からコマを決めるので状態ファイル不要。
"""
import json
import os
import random
import subprocess
import sys
import time

# Windows の既定エンコーディング (cp932) だとブロック文字や JSON 内の日本語で落ちるので UTF-8 に固定
for _s in (sys.stdin, sys.stdout):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ---- オカメインコ ----
OKAME_PALETTE = {
    "y": (250, 214, 60), "Y": (255, 232, 120), "O": (246, 132, 52),
    "K": (34, 30, 30), "k": (200, 170, 80), "b": (214, 190, 178),
    "G": (156, 156, 162), "g": (112, 112, 122), "W": (244, 244, 244),
    "P": (232, 166, 166),
}
# 8x8 ピクセル → 4行。冠羽 2 行 + 頭 3 行 + 体 3 行 (セキセイインコと同じ頭身に冠羽を足す)
OKAME_BODY = [
    "...y....",   # 冠羽の根元
    "..YyYY..",
    ".YKYYKY.",
    ".OYbbYO.",
    "gGYYYYGg",   # 黄色い顔が喉まで続き、横に翼 (縦2マス)
    "gWGGGGWg",   # 翼の白い模様
    "..P..P..",
]
# 冠羽の先だけを揺らす (根元とは斜めにつながる位置だけ)
OKAME_CREST_TIPS = ["....yy..", "....yy..", "...yy...", "....yy.."]


def okame_frame(tick, sleepy, full, blink):
    # まばたきは 1 ドットだと「半分黄色い目」に見えるのでしない
    tip = OKAME_CREST_TIPS[tick % len(OKAME_CREST_TIPS)] if not (sleepy or full) else "...yy..."
    rows = [tip] + list(OKAME_BODY)
    if sleepy:
        # おやすみモードは目をつぶる。1 ドットだと「半分黄色い目」に見えるので 2 マスの横線にする
        rows[3] = ".kkYYkk."   # k: くすんだ黄色の横線
    return rows


LINES_NORMAL = ["ピィ！", "がんばって〜", "ぴよぴよ", "カキカキ", "なでて", "ピュイ〜♪", "いいかんじ！"]
LINES_FULL = ["おなかいっぱい…", "そろそろ /compact ？", "あたまパンパン"]
LINES_SLEEPY = ["zzz…", "ねむい…"]


def px(c):
    return OKAME_PALETTE.get(c)


def render(rows):
    out = []
    for y in range(0, len(rows), 2):
        top, bot = rows[y], rows[y + 1]
        s = []
        for a, b in zip(top, bot):
            t, u = px(a), px(b)
            if t and u:
                s.append(f"\x1b[38;2;{t[0]};{t[1]};{t[2]}m\x1b[48;2;{u[0]};{u[1]};{u[2]}m▀\x1b[0m")
            elif t:
                s.append(f"\x1b[38;2;{t[0]};{t[1]};{t[2]}m▀\x1b[0m")
            elif u:
                s.append(f"\x1b[38;2;{u[0]};{u[1]};{u[2]}m▄\x1b[0m")
            else:
                # 普通の空白だとステータスライン側で行頭が詰められ、行がずれる。
                # 削られない空白文字 (点字の空白 U+2800) で埋める
                s.append("⠀")
        out.append("".join(s))
    return out


def git_branch(cwd):
    try:
        kw = {}
        if sys.platform == "win32":
            kw["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        r = subprocess.run(["git", "-C", cwd, "branch", "--show-current"],
                           capture_output=True, text=True, timeout=1, **kw)
        return r.stdout.strip()
    except Exception:
        return ""


def context_pct(data):
    cw = data.get("context_window") or {}
    for key in ("used_percentage", "usedPercentage"):
        if isinstance(cw.get(key), (int, float)):
            return float(cw[key])
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}

    now = time.time()
    tick = int(now)
    model = (data.get("model") or {}).get("display_name", "Claude")
    cwd = (data.get("workspace") or {}).get("current_dir") or data.get("cwd") or os.getcwd()
    pct = context_pct(data)
    hour = time.localtime(now).tm_hour

    # 状態: 深夜は寝る、コンテキストが多いとぐったり
    sleepy = 1 <= hour < 6
    full = pct is not None and pct >= 80

    blink = sleepy or (tick % 7 == 0)  # まばたき / 寝てる
    rows = okame_frame(tick, sleepy, full, blink)

    # セリフは10秒ごとに変わる
    rnd = random.Random(tick // 10)
    if sleepy:
        say = rnd.choice(LINES_SLEEPY)
    elif full:
        say = rnd.choice(LINES_FULL)
    else:
        say = rnd.choice(LINES_NORMAL)

    bird = render(rows)
    dim, bold, rst = "\x1b[2m", "\x1b[1m", "\x1b[0m"
    yellow = "\x1b[38;2;255;220;100m"

    branch = git_branch(cwd)
    loc = os.path.basename(cwd.rstrip("/\\")) or cwd
    if branch:
        loc += f" {dim}({branch}){rst}"

    if pct is None:
        ctx = ""
    else:
        n = max(0, min(10, round(pct / 10)))
        color = "\x1b[32m" if pct < 50 else "\x1b[33m" if pct < 80 else "\x1b[31m"
        ctx = f"{color}{'█' * n}{dim}{'░' * (10 - n)}{rst} {pct:.0f}%"

    info = [
        f"{bold}{yellow}{say}{rst}",
        f"{bold}{model}{rst}  {loc}",
        ctx,
    ]
    # 鳥は 4 行なので、情報を下 3 行に寄せる (セリフが顔の横に来る)
    info = [""] * (len(bird) - len(info)) + info
    for b, i in zip(bird, info):
        print(f"{b}  {i}".rstrip())


if __name__ == "__main__":
    main()
