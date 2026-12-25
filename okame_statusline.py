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
    "g": (112, 112, 122), "W": (244, 244, 244), "P": (232, 166, 166),
    "c": (247, 240, 220), "t": (239, 229, 168),
    "n": (140, 200, 255),
}
# 高さ 8 ピクセル → 4行。体は 8 マス幅で描き、翼や音符のために左右を空けて全コマを
# WIDTH マスにそろえる (幅が変わると、動きが切り替わるたびに横の文字がずれる)
WIDTH = 12
# 冠羽は根元を固定し、先だけを揺らす
_FRONT = [
    "...y....",   # 冠羽の根元
    "..YyYY..",
    ".YKYYKY.",
    ".OYbbYO.",
    "gcYYYYcg",   # 黄色い顔が喉まで続き、横に翼 (縦2マス)
    "gWccccWg",   # クリーム色の胸と、翼の白い模様
]
_FEET = "..P..P.."
_SIDE = [         # 右向き (セリフの側を向く)
    "....y...",
    "...YyYY.",
    "..cYYKY.",
    "..cOOYYb",
    ".gggcYY.",
    "tggWccc.",   # t: しっぽ
    "...P.P..",
]


def _mirror(rows):
    return [r[::-1] for r in rows]


def _pad(rows, left=2):
    return [("." * left + r).ljust(WIDTH, ".") for r in rows]


def _puff(eyes):
    return ["........", "...yy...", ".YYyYYY.", eyes,
            "YOYbbYOY", "gYYYYYYg", "gWccccWg", ".cPccPc."]


FRONT = ["....yy.."] + _FRONT + [_FEET]
FRONT_SWAY = ["...yy..."] + _FRONT + [_FEET]
SIDE = ["..yy...."] + _SIDE
SIDE_SWAY = ["...yy..."] + _SIDE
SIDE_LEFT = _mirror(SIDE)
BACK = ["....yy..", "...y....", "..YyYY..", ".YYYYYY.",
        ".YYYYYY.", "gcWttWcg", "gWcttcWg", "..PttP.."]
STEP_LEFT = ["....yy.."] + _FRONT + ["..P....."]
STEP_RIGHT = ["...yy..."] + _FRONT + [".....P.."]
CROUCH = ["........", "....yy..", "...y....", "..YyYY..",
          ".YKYYKY.", "gOYbbYOg", "gWYYYYWg", _FEET]
PUFF = _puff("YYKYYKYY")
# 目をつぶるコマ。1 ドットだと「半分黄色い目」に見えるので 2 マスの横線 (k) にする
PUFF_SLEEP = _puff("YkkYYkkY")
# 毛づくろい: うしろを振り向いて目を閉じ、翼をはむはむする
PREEN = ["......yy", ".....y..", "...YYyY.", "...kkYYc",
         "..bYYOOc", ".gggYYc.", "tggWccc.", "...P.P.."]
PREEN_NIBBLE = ["........", "......yy", ".....y..", "...YYyY.",
                "...kkYYc", ".gbYYOOc", "tggWYYc.", "...P.P.."]
# 羽ばたき: 翼を振り下ろすコマでは体が 1 マス浮く
FLAP_SIDE_UP = ["ggg.........", ".gggg.yy....", "..ggggyYYY..", "..WgggYYKY..",
                "...WWgOOYYb.", "....cccccY..", "..ttccccc...", ".....P.P...."]
FLAP_SIDE_DOWN = ["......yy....", "......YyYY..", ".....cYYKY..", "....ccOOYYb.",
                  "..ttggggYY..", "....ggggcc..", "...gggWW....", "..ggWW......"]
FLAP_UP = ["g.....yy...g", "gg...y....gg", "ggg.YyYY.ggg", ".ggYKYYKYgg.",
           ".WgOYbbYOgW.", "..WcYYYYcW..", "...cccccc...", "....P..P...."]
FLAP_DOWN = [".....yy.....", "....YyYY....", "...YKYYKY...", "...OYbbYO...",
             "..gcYYYYcg..", ".ggccccccgg.", "ggW.P..P.Wgg", "gW........Wg"]
# うたう: 頭だけを左右に揺らす。音符 (n) は揺れたのと反対側に出す
SING_LEFT = [".....yy...nn", "....y.....n.", "...YyYY..nn.", "..YKYYKY.nn.",
             "..OYbbYO....", "..gcYYYYcg..", "..gWccccWg..", "....P..P...."]
SING_RIGHT = [".nn...yy....", ".n....y.....", "nn...YyYY...", "nn..YKYYKY..",
              "....OYbbYO..", "..gcYYYYcg..", "..gWccccWg..", "....P..P...."]

# 動きとセリフは組にして SCENE_SEC 秒ごとに切り替える。コマは毎秒 1 つ進み、繰り返す
SCENE_SEC = 10
SWAY = [FRONT, FRONT, FRONT_SWAY, FRONT]
SIDE_LOOK = [SIDE, SIDE, SIDE_SWAY, SIDE]
DANCE = [STEP_LEFT, CROUCH, STEP_RIGHT, CROUCH]
FLUFF = [PUFF, PUFF_SLEEP, PUFF_SLEEP, PUFF_SLEEP]
SPIN = [FRONT, SIDE, BACK, SIDE_LEFT]
PREENING = [SIDE, PREEN, PREEN_NIBBLE, PREEN, PREEN_NIBBLE, PREEN]
FLAP_SIDE = [FLAP_SIDE_UP, FLAP_SIDE_DOWN]
FLAP = [FLAP_UP, FLAP_DOWN]
SING = [SING_LEFT, FRONT, SING_RIGHT, FRONT]

# (出やすさ, コマの並び, セリフ)
SCENES_NORMAL = [
    (4, SWAY, ["ピィ！", "がんばって〜", "ぴよぴよ", "カキカキ", "いいかんじ！"]),
    (2, SIDE_LOOK, ["なでて", "なぁに？"]),
    (2, DANCE, ["ノリノリ♪"]),
    (1, FLUFF, ["ぬくぬく"]),
    (2, SPIN, ["くるっ"]),
    (2, SING, ["ピュイ〜♪"]),
    (2, PREENING, ["おていれ中"]),
    (1, FLAP_SIDE, ["ばさばさっ"]),
    (1, FLAP, ["ばさばさっ"]),
]
SCENES_FULL = [(1, [FRONT_SWAY], ["おなかいっぱい…", "そろそろ /compact ？", "あたまパンパン"])]
SCENES_SLEEPY = [(1, [PUFF_SLEEP], ["zzz…", "ねむい…"])]


def pick_scene(tick, sleepy, full):
    """時刻から (コマ, セリフ) を決める"""
    scenes = SCENES_SLEEPY if sleepy else SCENES_FULL if full else SCENES_NORMAL
    rnd = random.Random(tick // SCENE_SEC)
    _, frames, lines = rnd.choices(scenes, weights=[s[0] for s in scenes])[0]
    rows = frames[tick % SCENE_SEC % len(frames)]
    if len(rows[0]) < WIDTH:
        rows = _pad(rows)
    return rows, rnd.choice(lines)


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

    # 状態: 深夜は丸くなって寝る、コンテキストが多いとぐったり
    sleepy = 1 <= hour < 6
    full = pct is not None and pct >= 80

    rows, say = pick_scene(tick, sleepy, full)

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
