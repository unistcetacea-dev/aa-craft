#!/usr/bin/env python3
"""스킬이나 도구를 고친 뒤 예전에 되던 것이 그대로 되는지 확인한다.

  py -3 tests/regress.py            모두 검사 (실패가 있으면 종료 코드 1)
  py -3 tests/regress.py --update   작가 작품 기준값을 새로 저장 (왜 바뀌었는지 커밋에 적는다)

작가 작품은 저장소에 넣지 않는다. tests/local.example.json 을 tests/local.json 으로 복사해 경로를 적으면
작품 검사까지 돌고, 없으면 그 항목은 "건너뜀"으로 표시한다.
"""
import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "aa-maker"
TOOL = SKILL / "scripts" / "aa_tool.py"
sys.path.insert(0, str(TOOL.parent))
from PIL import Image, ImageDraw  # noqa: E402
import aa_tool as T  # noqa: E402

BASELINE = ROOT / "tests" / "baseline.json"
LOCAL = ROOT / "tests" / "local.json"
DOCS = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")), ROOT / "agents" / "aa-reviewer.md"]
LEDGER = SKILL / "references" / "rule-ledger.md"
WORD = os.environ["AA_SHEET_WORD"] = "tulan"  # 그림 밑에 적히는 낱말: 시험은 그림을 볼 수 없어 정해 둔다
STEPS = {"|": 0, "√": -4, "‘,": 6, "V/": 6, "/": -8, "‘i,": 8, "`､": 11, "＼": 17, "／": -18}
PER_SOURCE = 24
KEPT_BY = {"막음", "고르기", "답하기", "경고", "도구", "글뿐"}


def opened(cmd, call=subprocess.run, **k):
    """그림을 보고 답하는 명령에 낱말을 붙인다. 낱말 없이는 막히는지는 test_sheet_words가 따로 본다"""
    a = list(cmd[4:]) if str(TOOL) in cmd else []
    if a and a[0] in ("pick", "done", "review", "skip", "left", "eyetype") and "--seen" not in a and "--help" not in a:
        if a[0] == "pick" and a[1] != "tone" and (cv := Path(a[a.index("--file") + 1])).exists():
            state = json.loads(cv.read_text(encoding="utf-8"))
            if a[1] in state.get("rules_read", {}) and f"forms {a[1]}" not in state.get("sheet_words", {}):
                call([*cmd[:4], "rules", a[1], "--file", str(cv), "--sheet", str(cv.with_suffix(".forms.png"))], capture_output=True)
        cmd = [*cmd, "--seen", WORD]
    return call(cmd, **k)


subprocess.run = opened


def code_spans(line):
    """마크다운 코드 표시를 순서대로 [(시작, 끝, 내용)]"""
    out, i = [], 0
    while True:
        m = re.compile(r"`+").search(line, i)
        if not m:
            return out
        n = len(m.group())
        e = re.compile(r"(?<!`)`{%d}(?!`)" % n).search(line, m.end())
        if not e:
            i = m.end()
            continue
        s = line[m.end():e.start()]
        if s.startswith(" ") and s.endswith(" ") and s.strip(" "):
            s = s[1:-1]
        out.append((m.start(), e.end(), s.replace("\\|", "|")))
        i = e.end()


def test_docs():
    """문서에 적은 도트 폭과 획 걸음이 실제 글꼴과 맞는가"""
    f, _ = T.load_fonts()
    bad, n = [], 0
    for p in DOCS:
        for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            sp = code_spans(line)
            for (a0, a1, tok), (b0, _, val) in zip(sp, sp[1:]):
                gap = line[a1:b0]
                w = re.fullmatch(r"(\d+)d", val)
                if w and re.fullmatch(r"\*{0,2} \((?:Fullwidth\) \()?", gap):
                    n += 1
                    real = T.str_width(f, tok)
                    if real != int(w.group(1)):
                        bad.append(f"{p.name}:{ln} {tok} 문서 {w.group(1)}d, 실제 {real}d")
                s = re.fullmatch(r"([+-]?\d+)d", val)
                if s and tok in STEPS and gap == " " and re.search(r"(?i)row step|per row", line):
                    n += 1
                    if int(s.group(1)) != STEPS[tok]:
                        bad.append(f"{p.name}:{ln} {tok} 걸음 문서 {val}, 실측 {STEPS[tok]:+d}d")
    for tok, st in T.IDIOM_ROW_STEP.items():
        if tok in STEPS:
            n += 1
            if st != STEPS[tok]:
                bad.append(f"aa_tool.py IDIOM_ROW_STEP {tok} {st}, 실측 {STEPS[tok]}")
    return n, bad


def read_rules(run, *args):
    """`rules`를 띄우고, 글 사이의 읽음 표시를 모아 돌려준다. 실제로 읽는 쪽이 하는 두 번의 부름"""
    if args[1] in T.LINE_PARTS:  # 모든 선이 함께 쓰는 장을 먼저 읽는다
        read_rules(run, args[0], "line", *args[2:])
    r = run(*args)
    marks = re.findall(r"\[read mark \d+ of \d+: ([a-z]+)\]", r.stdout)
    back = run(*args, "--marks", " ".join(marks)) if marks else r
    return r if back.returncode == 0 else back


def test_docs_work():
    """문서가 시키는 대로 하면 되는가: 있는 명령만 적고, 순서가 앞에 있고, 부위마다 필요한 규칙이 잘리지 않고 나오는가"""
    bad, n = [], 0
    text = {p.name: p.read_text(encoding="utf-8") for p in [*DOCS, ROOT / "agents-claude" / "aa-reviewer.md"]}
    shown = "\n".join(t for name, t in text.items() if name != LEDGER.name)
    tool = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "--help"], capture_output=True, encoding="utf-8").stdout
    cmds = set(re.search(r"\{([^}]+)\}", tool)[1].split(","))
    for c in sorted(set(re.findall(r'aa_tool\.py"? ([a-z][a-z-]+)', shown)) - cmds):
        bad.append(f"없는 명령을 적음: {c}")
    for c in sorted(c for c in cmds if not re.search(rf"`[^`\n]*(?<![\w-]){c}(?![\w-])", shown)):
        bad.append(f"어느 문서에도 없는 명령: {c}")
    n += 2 * len(cmds)
    skill = text["SKILL.md"]
    n += 1
    if not 0 < skill.find("## 0. Order Of Work") < skill.find("## 1.") < 9000:  # 요약 뒤에 남는 앞부분은 5,000토큰
        bad.append("작업 순서가 SKILL.md 앞부분에 없음")
    for m in re.finditer(r"<!-- part: ([a-z, ]+) -->", shown):
        n += 1
        if set(re.split(r", *", m[1])) - {*T.PARTS, "all", "every", "things", "line"}:
            bad.append(f"없는 부위 표시: {m[0]}")
    n += 1
    if len(re.findall(r"<!-- part: [a-z, ]+ -->", shown)) != shown.count("<!-- /part -->"):
        bad.append("부위 표시를 열고 닫은 수가 다름")
    must = {"mouth": "Nose to mouth", "ear": "Ear", "hair": "Twin-Drills", "tone": "tells objects apart", "bust": "convex-upward", "eyes": "eyes:brow"}
    with ThreadPoolExecutor(5) as pool:
        said = dict(zip(T.PARTS, pool.map(lambda p: subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "rules", p], capture_output=True, encoding="utf-8").stdout, T.PARTS)))
    for p, s in said.items():
        n += 3
        if "Even steps" not in s:
            bad.append(f"{p}: 모든 부위에 걸리는 규칙이 안 나옴")
        if must.get(p, "") not in s:
            bad.append(f"{p}: `{must[p]}` 가 안 나옴")
        if len(s) > 29000 or len(s.encode()) > 37000:  # 셸 출력은 Claude Code에서 30,000자, Codex에서 10,000토큰(네 바이트를 한 토큰으로 셈)에서 잘린다
            bad.append(f"{p}: 규칙이 {len(s)}자, {len(s.encode())}바이트라 잘릴 수 있음")
    n += 2
    read = len(skill) + sum(map(len, said.values()))
    if len(skill) > 24000 or read > 128000:  # R89: 글은 저절로 늘어난다(선 긋기 문장을 되돌리며 125000에서, 한 줄 눈의 자리로 126000에서 올림). 그 밖의 새 규칙은 옛 글을 고치거나 빼서 자리를 만든다
        bad.append(f"읽을 글이 다시 늘어남: SKILL.md {len(skill)}자, 규칙까지 {read}자")
    f, _ = T.load_fonts()
    for name, t in text.items():  # `24d` = `. 　 ` 처럼 적은 왼쪽 여백
        for w, s in re.findall(r"`(\d+)d` = `([ 　.]+)`", t):
            n += 1
            if T.str_width(f, s) != int(w) or s.startswith(" ") or "  " in s:
                bad.append(f"{name}: {w}d 여백 {s!r} 는 폭이 다르거나 금지된 빈칸")
    return n, bad


def test_tone():
    """승인받기 전에는 명암이 막히고, 승인 뒤에는 끝낸 부위를 건드리지 않는가. 눈썹과 일부러 둔 입도 함께 본다"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용", "jaw": "시험용", "hair": "시험용", "bust": "시험용"}})
        fill = {"8": [[110, ":i:i:i:i"]]}
        plan = ("pick", "tone", "hair=i:=>시험용 검은 머리", "coat=ﾆ=>시험용 검은 외투", "face=blank=>시험용 얼굴은 비움")
        tool("rules", "tone"), tool("rules", "body")
        expect("승인 전 명암", put("tone", fill), False, "approved")
        expect("다른 부위 이름으로 넣는 명암", put("body", fill), False, "approved")
        expect("승인 전에 단계만 바꾸기", put("tone", {"8": []}), False, "approved")
        expect("선화의 띠", put("body", {"9": [[110, "_ -=ﾆ￣"]]}), True)
        out[0] += 1
        if "## 톤" in tool("report").stdout:
            out[1].append("승인 전인데 확인표가 톤을 물음")
        expect("톤을 안 정하고 칠하기", put("tone:hair", fill, "--approved", "시험용 승인"), False, "list the objects first")
        for name, item in (("없는 톤", "hair=회색=>시험용 검은 머리"), ("까닭 없는 톤", "hair=i:=>음")):
            expect(name, tool("pick", "tone", item), False)
        expect("톤 정하기", tool(*plan), True)
        expect("이름 없는 톤", put("tone", fill, "--approved", "시험용 승인"), False, "T1")
        expect("승인 뒤 명암", put("tone:hair", fill, "--approved", "시험용 승인"), True)
        expect("확인표에 남은 승인", tool("report"), False, "시험용 승인")  # 톤을 아직 끝내지 않음
        f, _ = T.load_fonts()
        st = json.loads(cv.read_text(encoding="utf-8"))
        out[0] += 1
        if "9" not in st["owner"] or T.part_sha(st, "body") != T.part_sha({**st, "owner": {r: v for r, v in st["owner"].items() if r != "8"}}, "body"):
            out[1].append("명암이 다른 부위를 바꿈")
        # 눈썹은 속눈썹으로 재지 않는다
        lid, iris = [(100 + 5 * i, 100) for i in range(11)], [(110, 112), (125, 124), (140, 112)]
        eye = [{"lid": lid, "iris": iris}, {"lid": [(x + 110, y) for x, y in lid], "iris": [(x + 110, y) for x, y in iris]}]
        own = {"5": [[100, "jI斗劣ミ", "eyes"], [210, "jI斗劣ミ", "eyes"]], "6": [[112, "Vじｿ", "eyes"], [222, "Vじｿ", "eyes"]]}
        keep, T.spot_points = T.spot_points, lambda s: eye
        try:
            a = T.eye_measures(f, {"owner": own})
            b = T.eye_measures(f, {"owner": {**own, "3": [[104, "_,..､､､", "eyes:brow"], [214, "､..,,_", "eyes:brow"]]}})
        finally:
            T.spot_points = keep
        out[0] += 1
        if not all(a) or a != b:
            out[1].append(f"눈썹을 그리면 눈을 재는 값이 달라짐: {a} -> {b}")
    return out


def test_tone_steps():
    """톤의 막는 규칙 T1~T5와 `fill`: 물건마다 톤 하나, 검은 것끼리는 `ﾆ`와 `i:`, 사이의 선, 선에 닿기, 얼굴 고정, 남는 도트"""
    f, _ = T.load_fonts()
    out = [0, []]
    for tone in ("i:", "::::", ";';'", "ﾆ", ": : :", ". . .", ".: .:"):
        for w in range(18, 160):
            t = T.tone_fill(w, tone)
            out[0] += 1
            if t and (T.str_width(f, t) != w or "  " in t or (w > 24 and T.tone_kind(t) != tone)) or not t and tone in ("i:", "::::", ";';'", ".: .:"):
                out[1].append(f"`{tone}` {w}도트를 {t!r} 로 채움")
    out[0] += 1
    if [T.tone_fill(w, "i:") for w in (30, 31, 32)] != ["i:i:i:i:i:", "i:i:i:i:ｉ:", "i:i:i:i:i "]:
        out[1].append("`i:` 톤의 남는 1도트는 `ｉ`, 2도트는 오른쪽 빈칸이어야 함")
    out[0] += 1
    if [T.tone_fill(w, ".: .:") for w in (17, 22, 25, 23)] != [".: .:", ".: .: ", ".: .: .", ".: .:.:"]:
        out[1].append("`.: .:` 톤의 남는 도트가 오른쪽 끝에 모이지 않음")
    out[0] += 1
    if [T.tone_fill(w, ".: .:") for w in (32, 43, 54)] != [" .: . . ", " .: . .: . ", " .: . .: .: . "] or any(".:.:.:." in T.tone_fill(w, ".: .:") for w in range(32, 160)):
        out[1].append("`.: .:` 톤에서 많이 남는 도트가 한쪽 끝에 뭉침")
    out[0] += 1
    if [T.tone_fill(w, "ﾆ") for w in (40, 43, 45, 42)] != ["ﾆﾆﾆﾆ", "ﾆﾆﾆﾆ:", "ﾆﾆﾆニ", ""] or [T.tone_fill(w, "i:") for w in (6, 7, 8)] != ["i:", "ｉ:", "i "]:
        out[1].append("`ﾆ` 톤이나 좁은 `i:` 톤을 다이어리와 다르게 채움")
    with tempfile.TemporaryDirectory() as td:
        # 가운데 선을 두고 맞닿은 두 물건, 왼쪽에 끝낸 입
        rows = {str(r): [[0, "|"], [60, "|"], [124, "|"], [185, "|"]] for r in range(3, 9)}
        own = {r: [[x, t, "body"] for x, t in v] for r, v in rows.items()}
        rows["10"], own["10"] = [[30, "､ 　 ′"], [90, "|"]], [[30, "､ 　 ′", "mouth"], [90, "|", "body"]]
        cv, tool, put, expect, more = steps_bench(td, {"skipped": {p: "시험용" for p in ("eyes", "jaw", "mouth", "hair", "ornament", "body", "bust", "hands")}, "row_items": rows, "owner": own,
                                                       "pure_lineart_stage": False, "approved": "시험용 승인"})
        tool("rules", "tone")
        spans = {"hair": 30, "coat": 90, "cape": 150}

        def paint(name, extra=()):
            pj = Path(td) / "fill.json"
            r = tool("fill", "--object", name, "--at", f"3..8:{spans[name]}", "--out", str(pj))
            return put(f"tone:{name}", json.loads(pj.read_text(encoding="utf-8"))["rows"], *extra) if r.returncode == 0 else (False, r.stdout + r.stderr)

        expect("검은 것 둘에 같은 톤 정하기", tool("pick", "tone", "hair=i:=>시험용 검은 머리", "coat=i:=>시험용 검은 외투", "cape=::::=>시험용 남색 망토", "face=blank=>시험용 얼굴은 비움"), True)
        expect("검은 머리", paint("hair"), True)
        expect("검은 것끼리 같은 톤", paint("coat"), False, "T2", "`ﾆ`")
        expect("까닭을 적고 같은 톤", (tool("fill", "--object", "coat", "--at", "3..8:90", "--out", str(Path(td) / "x.json"))), True, "stretches of `i:`")
        expect("외투를 `=`계로", tool("pick", "tone", "coat=ﾆ=>검은 머리와 가르려고"), True)
        expect("검은 외투", paint("coat"), True)
        T.Image.new("RGB", (300, 252), (20, 20, 90)).save(Path(td) / "그림.png")
        withpic = {k: v for k, v in json.loads(cv.read_text(encoding="utf-8")).items() if k != "seal"} | {"image": "그림.png"}
        (Path(td) / "pic.json").write_text(json.dumps(withpic, ensure_ascii=False), encoding="utf-8")
        expect("칠할 자리 찾기", subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "gaps", "--file", str(Path(td) / "pic.json"), "--rows", "3..4"], capture_output=True, encoding="utf-8"),
               True, "A #14145a (6)", "R03 32(56)A=hair  94(60)A=coat  156(57)A")
        expect("한 물건에 두 톤", put("tone:cape", {str(r): [[128, "::::::::: "[:9]], [160, "i:i:i:"]] for r in range(3, 9)}), False, "T1")
        expect("선에서 떨어진 톤", put("tone:cape", {str(r): [[140, "::::::::::"]] for r in range(3, 9)}), False, "T4")
        expect("망토", paint("cape"), True)
        state = json.loads(cv.read_text(encoding="utf-8"))
        line = T.assemble_canvas_rows(f, T.load_fonts()[1], state)[0][5]
        out[0] += 1
        if line != "|i:i:i:i:i:i:i:i:i |ﾆﾆﾆﾆﾆﾆ|:::::::::::::::::::|":
            out[1].append(f"채운 줄이 다름: {line}")
        bare = json.loads(json.dumps(state))
        for r in range(3, 9):
            bare["row_items"][str(r)] = [i for i in bare["row_items"][str(r)] if i[0] != 60]
            bare["owner"][str(r)] = [i for i in bare["owner"][str(r)] if i[0] != 60]
        moved = json.loads(json.dumps(state))
        moved["row_items"]["10"][0][0], moved["owner"]["10"][0][0], moved["locked_zones"] = 38, 38, {}
        for name, st, check, want in (("선이 있음", state, "fenced", False), ("선이 없음", bare, "fenced", True), ("입이 그대로", state, "face_still", False), ("입이 밀림", moved, "face_still", True)):
            out[0] += 1
            if bool(T.tone_fault(f, st, check)) != want:
                out[1].append(f"{name}: {T.tone_fault(f, st, check)!r}")
        odd = json.loads(json.dumps(state))  # 두 선 사이가 62도트: `ﾆ`로는 안 떨어지니 `|`를 `l`로 바꿔 채운다
        odd["row_items"]["4"] = [[0, "|"], [60, "|"], [126, "|"], [185, "|"]]
        odd["owner"]["4"] = [[x, t, "body"] for x, t in odd["row_items"]["4"]]
        for k in ("locked_zones", "locked_pins", "seal"):
            odd.pop(k, None)
        (Path(td) / "odd.json").write_text(json.dumps({**odd, "locked_zones": {}}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "fill", "--file", str(Path(td) / "odd.json"), "--object", "coat", "--at", "4:90", "--out", str(Path(td) / "odd.p.json")], capture_output=True, encoding="utf-8")
        expect("폭이 안 떨어지는 자리", r, True, "1 gaps do not come out even", "R04 x=64")
        out[0] += 1
        if json.loads((Path(td) / "odd.p.json").read_text(encoding="utf-8"))["rows"] != {"4": [[63, "ﾆﾆﾆﾆﾆﾆ:"]]}:
            out[1].append("안 떨어지는 자리를 `|`와 `l`로 풀지 않음")
        # 톤이 획에 닿게: 왼쪽 `|`는 `l`로, 오른쪽은 사선일 때만 비킨다. 오른쪽 세로획과 얼굴은 제자리
        near = json.loads(json.dumps(odd))
        near["picks"]["tone"]["cape"] = ".: .:"
        for r, x, right, who in (("4", 46, "|", "body"), ("5", 46, "／", "body"), ("6", 46, "|", "jaw"), ("7", 46, "|", "body")):
            left = "|" if r in "46" else "/"
            near["row_items"][r] = [[14 - T.str_width(f, left), left], [x, right]]
            near["owner"][r] = [[a, b, who] for a, b in near["row_items"][r]]
        (Path(td) / "near.json").write_text(json.dumps({**near, "locked_zones": {}}, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "fill", "--file", str(Path(td) / "near.json"), "--object", "cape", "--at", "4..7:30", "--out", str(Path(td) / "near.p.json")], capture_output=True, encoding="utf-8")
        expect("톤이 획에 닿게", r, True)
        out[0] += 1
        got = json.loads((Path(td) / "near.p.json").read_text(encoding="utf-8"))["rows"] if r.returncode == 0 else {}
        loose = T.tone_fill(32, ".: .:")
        want = {"4": [[13, ".: .: .: "]], "5": [[14, ".: .: .: "]], "6": [[14, loose]], "7": [[14, loose]]}
        if {k: [[x, t.strip(" ")] for x, t in v] for k, v in got.items()} != {k: [[x + 5 * t.startswith(" "), t.strip(" ")] for x, t in v] for k, v in want.items()}:
            out[1].append(f"획에 닿게 채우지 않음: {got}")
        expect("끝내기 전에 묻기", tool("done", "tone"), True, "T6=", "T7=", "T8=")
        expect("답을 적고 끝내기", tool("done", "tone", *(w for i in ("T6", "T7", "T8") for w in ("--answer", f"{i}=R05 i |ﾆﾆﾆ => 머리는 검게, 외투는 줄무늬로 갈라져 보임"))), True)
        out[0] += 1
        if "review tone" in (told := tool("steps").stdout) or "tone: finished" not in told:
            out[1].append(f"끝낸 톤에 검수를 더 부름: {told[-200:]}")
        expect("톤은 사용자가 본다", tool("review", "tone", "--by", "시험용 검수자"), False, "the user judges it")
        expect("사용자가 보여 달라고 한 톤", tool("review", "tone", "--by", "시험용 검수자", "--again", "한 번 더 봐 달라고 함"), True, "judge for yourself")
    out[0], out[1] = out[0] + more[0], out[1] + more[1]
    return out


def test_dead_ends():
    """2026-12-22 점검에서 막다른 길이던 곳: 가린 눈, 한쪽 눈, 머리 층, 다시 앉히기, 줄 수, 따옴표, 한글 윈도우, 세로 획"""
    f, _ = T.load_fonts()
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {}})
        d = Path(td)

        def run(*a, **k):
            r = subprocess.run([sys.executable, *a], capture_output=True, encoding="utf-8", errors="replace", **k)
            return r.returncode == 0, r.stdout + r.stderr

        def jaw(name):
            tool("rules", "jaw"), tool("pick", "jaw", "chin=2=>시험용으로 고른 모양", "left=none=>시험용 조각", "right=none=>시험용 조각")
            expect(name, put("jaw", {"10": [[126, "＞＜"]]}), True)

        blank = cv.read_bytes()
        expect("눈이 가려진 그림", tool("skip", "eyes", "--why", "모자에 가려 안 보임"), True)
        jaw("눈 없이 턱")
        expect("눈 없이 턱 끝내기", tool("done", "jaw"), True, "Look at")
        cv.write_bytes(blank)
        tool("rules", "eyes")
        one = {"5": [[60, "jI斗劣ミ"]], "6": [[72, "Vじｿ"]]}
        expect("까닭 없는 한쪽 눈", put("eyes", one), False, "E1")
        expect("한쪽 눈만 보이는 그림", put("eyes", one, "--break", "E1=>옆얼굴이라 한쪽 눈만 보임"), True)
        expect("한쪽 눈 끝내기", tool("done", "eyes"), True, "Look at")
        cv.write_bytes(blank)
        # 머리를 층 없이 그린 뒤에 앞머리만 고치기
        st = json.loads(cv.read_text(encoding="utf-8"))
        st.update(row_items={"3": [[60, "/"], [200, "＼"]]}, owner={"3": [[60, "/", "hair"], [200, "＼", "hair"]]}, skipped={"eyes": "시험용", "jaw": "시험용"},
                  picks={"hair": {s: {"none": "시험용 조각"} for s in T.steps()["parts"]["hair"]["slots"]}})
        cv.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        tool("rules", "hair")
        breaks = [w for r in T.steps()["parts"]["hair"]["rules"] for w in ("--break", f"{r['id']}=>시험용 조각")]
        expect("머리 위에 앞머리 층", put("hair:bangs", {"3": [[58, "／"]]}, *breaks), True, "is replaced")
        out[0] += 1
        if json.loads(cv.read_text(encoding="utf-8"))["row_items"]["3"] != [[58, "／"], [200, "＼"]]:
            out[1].append("앞머리 층이 다른 머리 획까지 지움")
        # 다시 앉히기, 그림이 아는 줄 수
        T.Image.new("RGB", (300, 540), "white").save(d / "원본.png")
        again = ("-X", "utf8", str(TOOL), "frame", "--image", str(d / "원본.png"), "--scale", "0.5", "--rows", "15", "--out-dir", str(d / "틀"), "--file", str(d / "새.json"))
        expect("처음 앉히기", run(*again), True, "New canvas")
        was = (d / "틀" / "color.png").stat().st_mtime_ns
        expect("같은 캔버스에 다시 앉히기", run(*again), False, "new --out-dir")
        out[0] += 1
        if (d / "틀" / "color.png").stat().st_mtime_ns != was:
            out[1].append("캔버스는 두고 그림만 바꿔 버림")
        ok, text = run("-X", "utf8", str(TOOL), "region", "--image", str(d / "틀" / "color.png"), "--seeds", "50,50", "--out", str(d / "면.png"))
        expect("앉힌 그림은 15줄", (ok and "R14:" in text and "R15:" not in text, text), True)
        # 셸이 먹는 글자, 한글 윈도우
        (d / "말.txt").write_text("crown=''\"~~\"''=>모자 아래로 보이는 정수리\n", encoding="utf-8")
        expect("파일로 넘기는 따옴표", tool("pick", "hair", f"@{d / '말.txt'}"), True, "''\"~~\"''")
        expect("한글 윈도우의 출력", run(str(TOOL), "rules", "eyes", env={**os.environ, "PYTHONIOENCODING": "cp949", "PYTHONUTF8": "0"}), True, "込､")
    out[0] += 1
    xs = [x for _, x, t in T.plan_strand(f, [(190, 6), (160, 10), (150, 20)]) if t == "|"]
    if len(xs) < 4 or len(set(xs)) > 3:
        out[1].append(f"가닥이 세로획을 줄마다 밀어 씀: {xs}")
    return out


def parse_ledger():
    rules, cur, state = [], None, ""
    for line in LEDGER.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            state, cur = line[3:].strip(), None
        elif line.startswith("### "):
            m = re.match(r"### ([RCX]\d\d) · (.+)", line)
            cur = {"id": m.group(1) if m else line, "state": state, "need": [], "ban": [], "why": False, "keep": ""}
            rules.append(cur)
        elif cur and line.startswith("- 확인: "):
            cur["need"].append(line[6:].strip())
        elif cur and line.startswith("- 금지: "):
            cur["ban"].append(line[6:].strip())
        elif cur and line.startswith("- 지키는 법: "):
            cur["keep"] = line[9:].strip()
        elif cur and re.match(r"- (근거|이유): \S", line):
            cur["why"] = True
    return rules


def test_ledger():
    """장부와 문서가 서로 맞는가 (확정 규칙은 있고, 기각한 표현은 없고, 후보는 표시되어 있는가)"""
    text = {p.name: p.read_text(encoding="utf-8") for p in [*DOCS, SKILL / "resources" / "steps.json"] if p != LEDGER}  # 기각한 글자는 고르는 목록에도 다시 들어오지 못한다
    rules, bad, n = parse_ledger(), [], 0
    kind, words_only = {"확정": "R", "후보": "C", "기각": "X"}, 0
    ids = [r["id"] for r in rules]
    for i in sorted(set(ids)):
        if ids.count(i) > 1:
            bad.append(f"{i}: 번호가 겹침")
    for r in rules:
        n += 1
        if kind.get(r["state"]) != r["id"][:1]:
            bad.append(f"{r['id']}: 번호와 상태({r['state']})가 다름")
        if not r["why"]:
            bad.append(f"{r['id']}: 근거나 이유가 없음")
        kinds = [k.split(" · ")[0].strip() for k in r["keep"].split(" / ")]
        if r["state"] == "확정" and not set(kinds) <= KEPT_BY:
            bad.append(f"{r['id']}: `지키는 법:`이 없음 (막음, 고르기, 답하기, 경고, 도구, 글뿐 가운데 정해서 적을 것)")
        words_only += r["state"] == "확정" and kinds == ["글뿐"]
        for s in r["need"]:
            n += 1
            if not any(s in t for t in text.values()):
                bad.append(f"{r['id']}: 문서에 `{s}` 가 없음")
        for s in r["ban"]:
            for name, t in text.items():
                n += 1
                m = re.search(s, t)
                if m:
                    bad.append(f"{r['id']}: 기각한 표현이 {name} 에 다시 들어옴: {m.group()}")
    for name, t in text.items():
        for c in set(re.findall(r"candidate (C\d\d)", t)):
            n += 1
            if c not in ids:
                bad.append(f"{name}: candidate {c} 가 장부에 없음")
    return n, bad, f"확정 {sum(r['state'] == '확정' for r in rules)}개 중 {words_only}개는 아직 글뿐"


GOOD = ["　　　／￣￣＼", ".　 　 |　 /", "　　＼＿_ノ", "　　/ . . . . . ＼", "　　| : . : . : |", "　　＼___／", "　　　　　　__,,.､vヽ`", "　　　__,,.､vヽ`"]
BAD = [("역슬래시", "　　\\　|"), ("연속 반각공백", "　　|  |"), ("CP932 밖 글자", "　　—♡"), ("글꼴마다 폭이 다른 T", "　　T　|"),
       ("줄 맨 앞 반각공백", " 　|　|"), ("공백 사이 뜬 점", "　　| . |"), ("점 두 개", "　　| .. |"), ("앞이 빈 〕I", "　　|　〕Iｯ｡")]


def test_format():
    """형식 검사가 나쁜 줄을 잡고 좋은 줄은 그냥 두는가"""
    bad = []
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "a.txt"
        p.write_text("\n".join(GOOD + [b for _, b in BAD]) + "\n", encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "check", "--aa", str(p)], capture_output=True, encoding="utf-8")
    flagged = {int(m) for m in re.findall(r"\[(?:ERROR|HABIT|FORM)\] R(\d\d)", r.stdout)}
    for i, g in enumerate(GOOD):
        if i in flagged:
            bad.append(f"정상 줄을 오류로 봄: {g}")
    for i, (name, _) in enumerate(BAD, len(GOOD)):
        if i not in flagged:
            bad.append(f"못 잡음: {name}")
    f, _ = T.load_fonts()
    hole = ["　　　　　　　　　　|", "　　　　　　　　　　|", "　　　/", "　　　　　　　　　　|", "　　　　　　　　　　|"]
    if [r for r, *_ in T.open_right_edges(f, hole)] != [2]:
        bad.append("끊긴 오른쪽 바깥선을 못 짚음")
    if T.open_right_edges(f, hole[:2] + hole[3:]):
        bad.append("이어진 바깥선을 끊겼다고 함")
    return len(GOOD) + len(BAD) + 2, bad


def zone_ink(font, line, x0, x1):
    im = T.Image.new("L", (x1 + 40, 18), 255)
    T.ImageDraw.Draw(im).text((0, 1), line, fill=0, font=font)
    return im.crop((x0, 0, x1, 18)).tobytes()


def test_cases():
    """기록해 둔 작품이 같은 글자로 다시 조립되고, 잠근 얼굴이 그대로인가"""
    f, m = T.load_fonts()
    bad, n = [], 0
    for cj in sorted((ROOT / "cases").glob("*/case.json")):
        c, d = json.loads(cj.read_text(encoding="utf-8")), cj.parent
        state = json.loads((d / c["canvas"]).read_text(encoding="utf-8"))
        want = (d / c["expected"]).read_text(encoding="utf-8").splitlines()
        got, shifts = T.assemble_canvas_rows(f, m, state)
        n += 1
        diff = [r for r in range(max(len(want), len(got))) if (want[r:r + 1] or [""]) != (got[r:r + 1] or [""])]
        if diff:
            bad.append(f"{d.name}: 다시 조립하니 R{diff[:8]} 줄이 달라짐")
        # 톤이 선에 딱 붙으면 1도트씩은 밀린다(OVERLAP -1d). 잠근 글자는 1도트도 안 된다
        far = [s for s in shifts if "OVERLAP" not in s or abs(int(re.search(r"([+-]\d+)d\b", s)[1])) >= 2]
        if far:
            bad.append(f"{d.name}: 2도트 이상 밀린 글자 {len(far)}개: {far[:3]}")
        if "locked" not in c:
            continue
        ref = (d / c["locked_reference"]).read_text(encoding="utf-8").splitlines()
        (r0, r1), (x0, x1) = c["locked"]["rows"], c["locked"]["x"]
        for r in range(r0, r1 + 1):
            n += 1
            if zone_ink(f, got[r], x0, x1) != zone_ink(f, ref[r], x0, x1):
                bad.append(f"{d.name}: 잠근 얼굴 R{r} 이 승인본과 다름")
        # 실제 명령으로: 잠근 글자는 고칠 수 없고, 옆을 고쳐도 잠근 자리는 그대로여야 한다
        with tempfile.TemporaryDirectory() as td:
            cv, pj = Path(td) / "c.json", Path(td) / "p.json"

            def run(rows):
                state["rules_read"], state["skipped"] = {p: T.rules_stamp(p) for p in ("line", "body")}, {"jaw": "옛 기록", "hair": "옛 기록"}
                state["new_shapes"] = {t: "옛 기록" for its in state["row_items"].values() for _, t in its if T.unknown_pairs(t)}
                cv.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                pj.write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
                before = cv.read_bytes()
                r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "canvas", "set", "--part", "body", "--whole-row", "--file", str(cv), "--patch-json", str(pj)],
                                   capture_output=True, encoding="utf-8")
                return r.returncode, cv.read_bytes() == before

            row = str((r0 + r1) // 2)
            items = state["row_items"][row]
            inside = [i for i, (x, t) in enumerate(items) if x >= x0 and x + T.str_width(f, t) <= x1]
            outside = [i for i, (x, t) in enumerate(items) if x + T.str_width(f, t) <= x0 or x >= x1]
            n += 2
            moved = [[x + (4 if i == inside[0] else 0), t] for i, (x, t) in enumerate(items)]
            code, same = run({row: moved})
            if code == 0 or not same:
                bad.append(f"{d.name}: 잠근 글자를 고치는 패치가 막히지 않음")
            code, _ = run({row: [it for i, it in enumerate(items) if i != outside[0]]})
            after, _ = T.assemble_canvas_rows(f, m, json.loads(cv.read_text(encoding="utf-8")))
            if code or zone_ink(f, after[int(row)], x0, x1) != zone_ink(f, ref[int(row)], x0, x1):
                bad.append(f"{d.name}: 옆을 고치자 잠근 자리가 움직임")
    return n, bad


LASH = [("ｨf芥㍉", "높이 올라감"), ("jI抖羔丐", "낮게 살짝 오름"), (",ｨfぞ灯", "오른쪽으로 오름"), ("ｨfそミ､", "올랐다 내려감"),
        ("抖宍ミ", "오른쪽으로 내려감"), ("jI斗劣ミ", "낮은 아치")]


def lash_shape(f, t):
    h = list(T.lash_heights(T.lash_line(f, t)).values())
    a, top, b = h[0], min(h), h[-1]
    return {"높이 올라감": top <= 3 and b - top >= 4, "낮게 살짝 오름": min(h[len(h) // 2:]) >= 8 and b < a,
            "오른쪽으로 오름": b <= 3 and b == top, "올랐다 내려감": a - top >= 4 and b - top >= 4 and top <= 7,
            "오른쪽으로 내려감": b >= 13 and b > a, "낮은 아치": top >= 9 and a > top < b}


def test_lash():
    """눈썹 선이 이어진 획을 따라가고, 강의에서 말한 각도와 맞는가"""
    f, _ = T.load_fonts()
    bad = [f"{t}: '{want}'이 아님" for t, want in LASH if not lash_shape(f, t)[want]]
    ang = {p["ch"]: round(p["angle"]) for t in ("jI斗羔尖ミ", "xfぞ㍉") for p in T.lash_pieces(f, t)}
    for ch, lo, hi in (("斗", 11, 17), ("羔", 0, 0), ("尖", 0, 0), ("ミ", -23, -17), ("x", 40, 50), ("ぞ", 3, 9)):
        if not lo <= ang[ch] <= hi:
            bad.append(f"{ch}: {ang[ch]}도 (문서 {lo}~{hi})")
    for ch, y in {"尖": 10, "羔": 10, "劣": 10, "芹": 9, "妥": 8, "宍": 8, "笊": 7, "抒": 7, "芥": 2, "尤": 4, "灯": 2, "芯": 3}.items():
        if T.lid_bar(f, ch)[1] != y:
            bad.append(f"{ch}: 눈꺼풀 획 높이가 {y}이 아님")
    for t, y in (("芯㍉", 3), ("芥妥妥㍉", 2), ("笊㍉", 7)):
        if T.lash_line(f, t)[0][1] != y:
            bad.append(f"{t}: 선이 눈꺼풀 획이 아니라 다리에서 시작함")
    lid = [(x + 100, y + 36) for x, y in T.lash_heights(T.lash_line(f, "抖尖ミ")).items()]
    if T.fit_lash(f, "抖尖ミ", lid, 2) != (0, 100):
        bad.append("자기 선에 맞춘 거리가 0이 아님")
    if T.fit_lash(f, "灯抒尖ミ", lid, 2)[0] < 1:
        bad.append("다른 각도의 눈썹을 구별하지 못함")
    k = [p for p in T.lash_pieces(f, "ｨfぞぅk") if p["ch"] == "k"][0]
    if k["angle"] >= 0 or k["out"] < 13:
        bad.append(f"k: 눈꼬리에서 내려와야 하는데 {k}")
    return len(LASH) + 24, bad


def test_one_dot():
    """1도트 검사가 튄 줄은 짚고, 곧은 선과 한쪽으로 굽는 선은 그냥 두는가"""
    f, _ = T.load_fonts()

    def line(xs, ch="|"):
        out = []
        for x in xs:
            n = x // 11
            while (x - 11 * n) % 3:
                n -= 1
            out.append("　" * n + "." * ((x - 11 * n) // 3) + ch)
        return out

    bad = []
    for name, xs, ch, want in (("곧은 선", [110] * 6, "|", []), ("일정하게 1도트씩 기운 선", list(range(110, 117)), "|", []),
                               ("한쪽으로 굽는 선", [160, 152, 143, 133, 122], "/", []), ("1도트 튄 줄", [110, 110, 111, 110, 110], "|", []),
                               ("2도트 튄 줄", [110, 110, 112, 110, 110], "|", [(2, 112, 110)]),
                               ("사선에서 튄 줄", [160, 152, 147, 136, 128], "/", [(2, 147, 144)])):
        got = T.one_dot_report(f, line(xs, ch))["wobbles"]
        if got != want:
            bad.append(f"{name}: {got} (바라는 값 {want})")
    return 6, bad


def test_strand():
    """획 이음표가 실측 걸음과 맞고, 꺾을 점으로 짠 머리 가닥이 선을 따라가며, 이음 검사가 어긋난 곳만 짚는가"""
    f, _ = T.load_fonts()
    bad, n = [], 0
    for tok, st in STEPS.items():
        if (tok, tok) in T.STROKE_NEXT:
            n += 1
            if T.STROKE_NEXT[tok, tok][0] != st:
                bad.append(f"이음표 {tok} {T.STROKE_NEXT[tok, tok][0]}, 실측 {st}")
    for name, pts, must in (("곧은 사선", [(408, 15), (459, 18)], "＼＼＼"), ("세로", [(143, 6), (143, 10)], "||||"),
                            ("갈라지며 꺾임", [(300, 2), (292, 5), (292, 8), (326, 10)], "八")):
        n += 1
        plan = T.plan_strand(f, pts)
        if must not in "".join(t for *_, t in plan):
            bad.append(f"{name}: {plan} 에 {must} 가 없음")
        for (r0, x0, a), (r1, x1, b) in zip(plan, plan[1:]):
            if r1 != r0 + 1 or abs(x1 - x0 - {**T.STROKE_NEXT, **T.STROKE_TURN, **T.STROKE_PLAN}[a, b][0]) > 1:
                bad.append(f"{name}: R{r1} {a}→{b} 가 이음표에서 벗어남")
    for name, pts, curve, side in (("왼쪽으로 눕는 흐름", [(330, 0), (290, 5), (200, 9), (60, 12)], False, T.FLOW_LEFT), ("오른쪽으로 눕는 곡선", [(340, 0), (345, 5), (420, 9), (560, 12)], True, T.FLOW_RIGHT)):
        n += 2
        plan = T.plan_strand(f, pts, curve=curve)
        if [r for r, *_ in plan] != list(range(12)) or not any(t in side for *_, t in plan):
            bad.append(f"{name}: 줄이 비었거나 완만한 묶음이 없음 {plan}")
        joints = {**T.STROKE_NEXT, **T.STROKE_TURN, **T.STROKE_PLAN, **T.flow_steps(f)}
        for (_, x0, a), (r1, x1, b) in zip(plan, plan[1:]):
            if abs(x1 - x0 - joints[a, b][0]) > 3:
                bad.append(f"{name}: R{r1} {a}→{b} 가 흐름표에서 벗어남")
    n += 2
    if any(T.seldom_in(t) for t in T.FLOW_LEFT + T.FLOW_RIGHT):
        bad.append("되도록 안 쓰는 모양을 고름")
    for pts in ([(100, 0), (228, 4)], [(100, 0), (275, 7)], [(192, 29.8), (240, 32.4), (280, 34), (310, 34.7)]):
        n += 1
        said = [t for *_, t in T.plan_strand(f, pts)]
        if "￣＼" in said or len([1 for a, b in zip(said, said[1:]) if (a in T.FLOW_RIGHT) != (b in T.FLOW_RIGHT)]) > 2:
            bad.append(f"오른쪽 아래로 완만한 선을 ￣＼로 쌓거나, 가파름과 완만함을 번갈아 씀: {said}")
    soft = T.smooth_points([(0, 0), (10, 4), (90, 8), (80, 12)])
    if min(x for x, _ in soft) < 0 or max(x for x, _ in soft) > 90.01 or soft[-1] != (80, 12):
        bad.append(f"부드러운 선이 꺾을 점 밖으로 나감: {soft}")
    for name, state, want in (("새 캔버스의 세로획 앞", {"soft_dots": True}, ":|"), ("옛 캔버스", {}, ".|")):
        n += 1
        row = T.assemble_canvas_rows(f, T.load_fonts()[1], {"rows_count": 1, "row_items": {"0": [[20, "/"], [52, "|"]]}, **state})[0][0]
        if want not in row or T.str_width(f, row) != T.str_width(f, row.replace(":", ".")):
            bad.append(f"{name}: {row!r} 에 {want} 가 없음")
    try:
        T.plan_strand(f, [(100, 5), (120, 5)])
        bad.append("눕은 선을 거절하지 않음")
    except ValueError:
        pass
    good, off = ["　　　　　|", "　　　　.八", "　　　　　 .＼"], ["　　　　　|", "　　　　 八", "　　　　　　＼"]  # 八 47, 49 (바른 자리 47)
    for name, art, want in (("맞는 이음", good, 0), ("어긋난 이음", off, 1)):
        n += 1
        rep = T.joint_report(f, art)
        if len(rep["off"]) != want or rep["joints"] != 2:
            bad.append(f"{name}: {rep}")
    def two(*at):
        return T.assemble_canvas_rows(f, T.load_fonts()[1], {"rows_count": len(at), "row_items": {str(r): [list(i) for i in items] for r, items in enumerate(at)}})[0]

    for name, art, want in (("ﾉ 아래 /", two([(60, "ﾉ")], [(52, "/")]), [(1, 52, "ﾉ", "/", 42)]), ("/ 아래 ﾉ", two([(60, "/")], [(55, "ﾉ")]), [(1, 55, "/", "ﾉ", 61)]),
                            ("ﾉ 아래 ／", two([(60, "ﾉ")], [(42, "／")]), []), ("／ 아래 ﾉ", two([(60, "／")], [(54, "ﾉ")]), []), ("八 아래 /", two([(60, "八")], [(51, "/")]), []),
                            ("/ 아래 八", two([(60, "/")], [(52, "八")]), []), ("전각 ノ 아래 /", two([(60, "ノ")], [(52, "/")]), []), ("멀리 떨어진 둘", two([(60, "ﾉ")], [(80, "/")]), []),
                            ("저마다 이어지는 두 선", two([(68, "/"), (78, "ﾉ")], [(60, "/"), (76, "|")]), []), ("엉성하게 이어진 네 줄", two([(65, "|")], [(60, "ﾉ")], [(49, "/")], [(41, "/")]), [(2, 49, "ﾉ", "/", 42)]),
                            ("엉성한 두 줄", two([(60, "ﾉ")], [(49, "/")]), []), ("그릇을 닫는 _ﾉ", two([(48, "乂_ﾉ")], [(61, "/")]), [])):
        n += 1
        if T.broken_joins(f, art) != want:
            bad.append(f"{name}: {T.broken_joins(f, art)} (바라는 값 {want}) {art}")
    n += 3
    tables = {**T.STROKE_NEXT, **T.STROKE_TURN, **T.flow_steps(f)}
    if set(T.NO_JOIN) & set(tables) or ("八", "/") not in tables:
        bad.append("이음표에 ﾉ와 /의 이음이 있거나 八와 /의 이음이 없음")
    for name, pts in (("ﾉ를 쓰는 가닥", [(100, 0), (76, 3)]), ("ﾉ를 쓰는 긴 가닥", [(200, 0), (140, 8)])):
        try:
            plan = T.plan_strand(f, pts, strokes=("ﾉ", "/", "／", "|"))
        except ValueError:
            plan = []
        if any((a, b) in T.NO_JOIN for (_, _, a), (_, _, b) in zip(plan, plan[1:])):
            bad.append(f"{name}: {plan}")
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        T.print_one_dot(f, two([(60, "ﾉ")], [(52, "/")]))
    if "[JOIN]" not in said.getvalue() or "its partner is `／`" not in said.getvalue():
        bad.append(f"ﾉ와 /를 알리지 않음: {said.getvalue()[-300:]}")
    n += 2
    if T.joint_report(f, ["　／￣￣＼"])["joints"]:
        bad.append("한 줄짜리에서 이음을 셈")
    return n, bad


def test_tilt():
    """그림을 돌렸을 때 진한 획으로 그을 수 있는지를 아는 선으로 확인"""
    bad = []
    for name, ends, turn, want in (("세로선", (180, 20, 180, 340), 0, 0), ("세로선을 반시계 18도", (180, 20, 180, 340), -18, 1),
                                   ("세로선을 시계 24도", (180, 20, 180, 340), 24, 0), ("＼ 45도", (40, 40, 320, 320), 0, 0),
                                   ("＼ 45도를 반시계 20도", (40, 40, 320, 320), -20, 2)):
        im = T.Image.new("L", (360, 360), 255)
        T.ImageDraw.Draw(im).line(ends, fill=0, width=3)
        got = T.tilt_shares(T.line_angles(im), turn)
        if got[want] < 0.8:
            bad.append(f"{name}: {[round(v, 2) for v in got]}")
    if [round(T.faint_share(s), 2) for s in (["| ‘,"], ["V/ ‘i, `､"], ["　"])] != [0.5, 0.5, 0.0]:
        bad.append("흐린 획 비율이 아는 답과 다름")
    f, _ = T.load_fonts()
    if T.dotted_pairs(f, {3: [(100, "‘,"), (130, "`､")], 4: [(100, "‘,"), (160, "‘,")]}) != [(3, 100, 130)]:
        bad.append("나란한 점 글자를 잘못 셈")
    far = {r: [(60 + 90 * i, "|") for i in range(8)] for r in range(9)}  # 여덟이어도 떨어져 서면 걸리지 않는다 (R90)
    for name, rows, want in (("떨어진 세로획 여덟", far, 1), ("나란한 세로획 넷", {r: [(60 + 30 * i, "|") for i in range(4)] for r in range(7)}, 4), ("다섯 줄 세로획", {r: [(60 + 30 * i, "|") for i in range(4)] for r in range(5)}, 0),
                             ("나란한 사선 넷", {r: [(200 + 40 * i - 8 * r, "/") for i in range(4)] for r in range(8)}, 4), ("한쪽이 꺾인 사선", {r: [(200 + 40 * i - 8 * r, "/") if i % 2 or r != 4 else (168 + 40 * i, "|") for i in range(4)] for r in range(8)}, 2)):
        if len(T.rails(f, rows)) != want:
            bad.append(f"{name}: 나란한 획을 {len(T.rails(f, rows))}개로 셈, {want}개여야 함")
    text = lambda off: "　" * 9 + off + "‘,"
    lean = [text(b) for b in ("", " ", "　", "　 ", "　　", "　　 ")]
    if T.one_dot_report(f, lean)["wobbles"] or [w[0] for w in T.one_dot_report(f, lean[:2] + ["　" * 10 + ".‘,"] + lean[3:])["wobbles"]] != [2]:
        bad.append("점줄에서 튀는 줄을 못 찾거나 고른 점줄을 나무람")
    # 부위 이탈: 선 위에 놓은 `|` 은 0, 옆으로 12도트 민 `|` 은 모두 8도트 밖
    f, _ = T.load_fonts()
    im = T.Image.new("L", (200, 72), 255)
    T.ImageDraw.Draw(im).line((56, 0, 56, 71), fill=0, width=2)
    on, off = T.zone_fit(f, ["　　　　　|"] * 4, im, "0..3:40..90"), T.zone_fit(f, ["　　　　　　 |"] * 4, im, "0..3:40..90")
    if not (on[0] <= 1 and on[1] == 1 and on[2] == 0 and off[2] == 1):
        bad.append(f"부위 이탈이 아는 답과 다름: {on} {off}")
    # 획 각도: 세로선 위의 `|` 은 0도, `/` 는 24도. `/` 와 나란한 빗선 위의 `/` 는 0도
    up = T.zone_angles(f, ["　　　　　|"] * 4, im, "0..3:40..90")
    cross = T.zone_angles(f, ["　　　　　/"] * 4, im, "0..3:40..90")
    lean = T.Image.new("L", (200, 72), 255)
    T.ImageDraw.Draw(lean).line((61, 0, 29, 71), fill=0, width=2)
    along = T.zone_angles(f, ["　　　　　/", "　　　　 ./", "　　　 /", "　　　/"], lean, "0..3:20..90")
    if not (up[0] == 4 and up[1] < 3 and cross[0] == 4 and 20 < cross[1] < 28 and cross[2] == 1 and along[1] < 6 and along[2] == 0):
        bad.append(f"획 각도가 아는 답과 다름: {up} {cross} {along}")
    return 8, bad


def test_lookup():
    """파츠 찾기가 같은 얼굴을 1등으로 찾고, 영역 재기가 아는 도형의 경계를 맞히는가"""
    f, _ = T.load_fonts()
    faces, bad, n = T.load_faces(), [], 0
    for q in faces[::7]:
        n += 1
        d, best = T.rank_faces(q, faces)[0]
        if d != 0 or (best["gap"], best["span"]) != (q["gap"], q["span"]):
            bad.append(f"얼굴 #{q['id']} 을 찾았는데 #{best['id']} 가 나옴")
    n += 1
    hits = T.collect_parts(f, [x for x in faces if x["span"] >= 130])[(4, "le")]
    if len(hits.get("＞", [])) != 5:
        bad.append(f"눈 아래 4줄의 `＞` 개수가 5가 아님: {len(hits.get('＞', []))}")
    im = T.Image.new("RGB", (200, 90), (120, 80, 160))
    d = T.ImageDraw.Draw(im)
    d.rectangle((40, 18, 139, 53), fill=(250, 220, 210))
    d.rectangle((160, 18, 190, 53), fill=(250, 220, 210))  # 떨어져 있어 포함되면 안 됨
    want = [[], [(40, 140)], [(40, 140)], [], []]
    n += 1
    got = T.region_rows(T.flood_region(im, [(80, 30)], 60))
    if got != want:
        bad.append(f"영역 경계가 다름: {got}")
    return n, bad


FACE = {8: [[95, "xfぞ㍉"], [200, "xfぞ㍉"]], 9: [[92, "込､"], [116, "Vじｿ"], [204, "Vじｿ"], [240, "ﾉ"]]}


def test_gate():
    """규칙을 읽지 않은 부위와 작가가 쓴 적 없는 이음은 저장되지 않는가"""
    bad, n = [], 0
    for p in T.PARTS:
        n += 1
        if len(T.part_rules(p)) < 200:
            bad.append(f"{p}: SKILL.md 에서 꺼낼 규칙이 없음")
    for t, want in [("｀丶､", True), (",.ｨ'´", True), ("｀`～､", False), ("＞　 __ 　＜", False), ("_ -=ﾆ￣", False), ("V心", False), (": : : :", False),
                    *((c, False) for c in ("ζ|0|ζ", "rf|0|ぅ", "廴|0|_ソ", "廴｝ 　 {__｝", "い㍉", "ﾉ(り", "jI斗--ミ", "jI斗弃ミ", "Y⌒Y", "_-_ｱ", "{り|"))]:  # 문서가 권하는 무늬
        n += 1
        if bool(T.unknown_pairs(t)) != want:
            bad.append(f"{t}: 없는 이음 판정이 {not want}")
    with tempfile.TemporaryDirectory() as td:
        cv, pj = Path(td) / "c.json", Path(td) / "p.json"
        base = {"rows_count": 16, "row_items": {}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True, "skipped": {"eyes": "시험용", "jaw": "시험용", "hair": "시험용"}}

        def tool(*a):
            return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *a], capture_output=True, encoding="utf-8")

        def put(rows, part, *extra):
            pj.write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
            was = cv.read_bytes()
            r = tool("canvas", "set", "--file", str(cv), "--patch-json", str(pj), "--part", part, *extra)
            return r.returncode == 0, cv.read_bytes() != was, r.stdout + r.stderr

        cv.write_text(json.dumps(base), encoding="utf-8")
        good, odd, rare = {"3": [[30, "＼"]]}, {"3": [[30, "｀丶､"]]}, {"3": [[30, "~''＜_"]]}
        steps = [("안 읽고 그리기", good, "ornament", [], False), ("읽고 그리기", good, "ornament", [], True), ("없는 이음", odd, "ornament", [], False),
                 ("이유 있는 새 모양", odd, "ornament", ["--new", "｀丶､=>시험"], True), ("되도록 안 쓰는 모양", rare, "ornament", [], False),
                 ("딴 글자와 붙인 되도록 안 쓰는 모양", {"3": [[30, "~''＜_＿彡"]]}, "ornament", [], False), ("이유 있는 되도록 안 쓰는 모양", rare, "ornament", ["--new", "~''＜_=>시험"], True), ("눈 없이 턱", good, "jaw", [], False)]
        for name, rows, part, extra, want in steps:
            if name != "안 읽고 그리기":
                read_rules(tool, "rules", part, "--file", str(cv))
            n += 1
            ok, saved, _ = put(rows, part, *extra)
            if ok != want or saved != want:
                bad.append(f"{name}: {'막힘' if want else '저장됨'}")
        n += 1
        said = put({"3": [[30, "｀丶､"]], "4": [[30, "~''＜_"]], "5": [[30, "丶〆"]]}, "ornament")[2]
        if not all(w in said for w in ("R03", "R04", "R05")):  # 한 줄씩 알려 주면 그만큼 다시 불러야 한다
            bad.append(f"막는 까닭을 한 번에 다 말하지 않음: {said[-300:]}")
        n += 1
        ask, row = [{"id": "K1", "say": "", "beside": True}, {"id": "K2", "say": ""}], {3: "＼"}
        took = T.parse_answers(["K1=R3 ＼ | => 소매와 옆의 깃이 붙어 보임"], ask, row, {3: "＼ |"})
        try:
            T.parse_answers(["K2=R3 ＼ | => 소매와 옆의 깃이 붙어 보임"], ask, row, {3: "＼ |"})
            bad.append("제 부위를 묻는 물음에 옆 글자를 받음")
        except SystemExit:
            if "K1" not in took:
                bad.append("옆 물건을 묻는 물음에 옆 글자를 안 받음")
        n += 9  # 어휘 문서에만 적힌 부위 규칙도 같이 나와야 함 (가시관 띠를 놓친 까닭)
        for part, must in (("eyes", "What line each lash piece draws"), ("line", "Which Group For Which Slope"), ("line", "Where The Next Stroke Goes"), ("hair", "A braid goes by its size"), ("body", "Fur (`털`)"), ("ornament", "Thin Tapering"), ("ornament", "Small Props"), ("hands", "Fingers & Hands"), ("hair", "Hair Tips")):
            if must not in T.part_rules(part):
                bad.append(f"rules {part}에 '{must}' 없음")
        for doc in (T.RULES_DOC,):
            n, text = n + 1, doc.read_text(encoding="utf-8")
            if len(re.findall(r"^<!-- part: ", text, re.M)) != len(re.findall(r"^<!-- /part -->", text, re.M)):
                bad.append(f"{doc.name}: 부위 표시가 닫히지 않음")
        n += 2
        tool("face", "--file", str(cv), "--eye-l", "95,143,1", "--eye-r", "200,246,1")
        tool("pick", "jaw", "--file", str(cv), "chin=4=>시험용으로 고른 모양", "left=none=>시험용 조각", "right=none=>시험용 조각")
        if put({"5": [[140, "_,. イ"]]}, "jaw")[0]:
            bad.append("턱 밑의 부스러기가 저장됨")
        if not put({"5": [[134, "＞　 __ 　＜"]]}, "jaw")[0]:
            bad.append("제대로 닫은 턱이 막힘")
        for name, stamp in [("고쳐진 규칙", {"sha": "0", "at": T.rules_stamp("ornament")["at"]}), ("오래전에 읽은 규칙", {**T.rules_stamp("ornament"), "at": 0})]:
            n += 1
            cv.write_text(json.dumps({**base, "rules_read": {"line": T.rules_stamp("line"), "ornament": stamp}}), encoding="utf-8")
            if put(good, "ornament")[0]:
                bad.append(f"{name}: 다시 읽지 않아도 저장됨")
    return n, bad


def test_face():
    """코와 입의 자리를 눈과 턱에 맞춰 바르게 짚는가"""
    f, m = T.load_fonts()
    bad, n = [], 0
    eyes = T.parse_eyes("95,143,9", "200,246,9")
    cases = [("고른 얼굴", {11: [[166, "'"]], 12: [[158, "､"], [184, ","]], 14: [[134, "＞　 __ 　＜"]]}, []),
             ("코가 높아 인중이 김", {10: [[186, "'"]], 12: [[158, "､"], [184, ","]], 14: [[134, "＞　 __ 　＜"]]}, ["too high"]),
             ("낮은 입", {11: [[166, "'"]], 13: [[158, "‘"], [184, "’"]], 14: [[134, "＞　 __ 　＜"]]}, ["mouth", "too low"]),
             ("쭉 그은 입", {11: [[166, "'"]], 12: [[160, "‐-‐"]], 14: [[134, "＞　 __ 　＜"]]}, ["closed line"]),
             ("턱끝 윗줄의 열린 `＞ … イ`", {11: [[166, "'"]], 12: [[158, "､"], [184, ","]], 13: [[108, "＞"], [226, "イ"]], 14: [[134, "＞　 __ 　＜"]]}, []),
             ("옆으로 간 입", {11: [[166, "'"]], 12: [[176, "､"], [202, ","]], 14: [[134, "＞　 __ 　＜"]]}, ["off the middle"]),
             ("안 닫힌 턱", {11: [[166, "'"]], 12: [[158, "､"], [184, ","]], 14: [[150, "＞ ／"]]}, ["not closed"])]
    for name, rows, want in cases:
        n += 1
        st = {"rows_count": 16, "row_items": {str(r): v for r, v in {**FACE, **rows}.items()}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            T.print_face(f, T.assemble_canvas_rows(f, m, st)[0], eyes)
        said = [ln for ln in buf.getvalue().splitlines() if ln.startswith("  [FACE]")]
        if len(said) < len(want) or (not want and said) or any(not any(w in ln for ln in said) for w in want):
            bad.append(f"{name}: {said or '아무 말 없음'}")
    # 턱끝으로 읽는 줄: 벌어진 `＞ ＜` 바로 아래에 `＞＜`가 있으면 그쪽
    for name, rows, want in [("아랫줄의 진짜 턱끝", {13: [[134, "＞"], [194, "＜"]], 14: [[156, "＞＜"]]}, 14), ("벌어진 채 끝난 턱", {13: [[134, "＞"], [194, "＜"]]}, 13),
                             ("`__`로 닫힌 턱 아래의 깃", {13: [[134, "＞　 __ 　＜"]], 14: [[156, "＞＜"]]}, 13)]:
        n += 1
        st = {"rows_count": 16, "row_items": {str(r): v for r, v in {**FACE, **rows}.items()}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True}
        got = T.measure_face(f, T.assemble_canvas_rows(f, m, st)[0], eyes)["chin"]
        if not got or got["row"] != want:
            bad.append(f"{name}: {got}")
    # 원본 얼굴에서 잰 비율을 주면 다이어리 보통값 대신 그 자리를 짚고, 몇 도트 어긋났는지 말한다
    face = {"chin": {"row": 16, "y": 296, "closed": True}, "eye_y": 213, "mid": 340.5, "span": 161, "nose": {"y": 231}}
    mark = lambda y: [{"x0": 328, "x1": 330, "y": y, "t": "‘"}, {"x0": 352, "x1": 354, "y": y, "t": "’"}]  # noqa: E731
    # 두 눈 사이로 들어온 아랫눈썹 `´´`를 코로 읽지 않는다
    n += 1
    got = T.measure_face(f, ["", "", "", "", "　　　　　　　　　´´　,", "", "　　　　　　　　　　‘ ’", "　　　　　　　　　＼__　 ＜"], {"row": 3, "le": (50, 108), "re": (150, 210), "span": 160})
    if not got["nose"] or got["nose"]["t"] != ",":
        bad.append(f"아랫눈썹 옆의 코: {got['nose']}")
    # 코는 `,`나 `'`, 애매할 때만 `;`. 기운 `､`는 들창코로 보일 수 있다 (R87). 낮은 코 자리에 `､`를 권하지도 않는다
    for tick, want in (("､", True), (",", False), (";", False), ("'", False)):
        n += 1
        if any("turned-up" in t for t in T.face_faults({**face, "nose": {"y": 231, "t": tick}, "mouth": mark(256)}, (.24, .52))) != want:
            bad.append(f"코 {tick}: 잘못 지적하거나 놓침")
    n += 1
    if any(t.startswith("nose") for t in T.face_faults({**face, "nose": {"y": 238, "t": ","}, "mouth": mark(256)}, (.24, .52))):
        bad.append("6도트 낮은 코 `,`를 지적함")
    n += 1
    if [T.row_at(18 * 13 + d, True)[-2] for d in (3, 8, 10, 15)] != ["'", "'", ",", ","]:  # `;`는 높이로 고르는 글자가 아니다
        bad.append("코의 높이마다 권하는 글자가 다름")
    # 작가의 턱끝은 닫힌 턱으로 읽고, 누운 띠는 턱선으로 받지 않는다 (R88)
    for row, closed, band in (("＼__　 ＜", True, False), ("＞　 __ 　＜", True, False), ("＞　_　 -=ﾆ⌒", True, True), ("＼___-=ﾆ￣", False, True), ("＞-=ﾆ￣", False, True), ("＞　-く", True, False), ("＞　 -＜", True, False), ("＞.　_／", True, False)):
        n += 1
        if (bool(T.CHIN_CLOSED.search(row)), bool(T.JAW_BAND.search(row))) != (closed, band):
            bad.append(f"턱끝 {row}: 닫힘이나 띠를 잘못 읽음")
    # 닫힌 선 입은 작은 얼굴(두줄눈)에서만 지적하고, 세 줄이 넘는 큰 눈에서는 그대로 둔다
    for name, wide, want in [("작은 얼굴의 닫힌 입", 46, True), ("큰 얼굴의 닫힌 입", 82, False)]:
        n += 1
        said = T.face_faults({**face, "eye_w": wide, "mouth": [{"x0": 326, "x1": 355, "y": 256, "t": "'ー-‐'"}]}, (.24, .52))
        if any("closed line" in t for t in said) != want:
            bad.append(f"{name}: {said or '아무 말 없음'}")
    for name, y, shares, want in [("원본보다 10도트 낮은 입", 266, (.24, .52), True), ("원본 자리", 256, (.24, .52), False), ("원본을 안 쟀을 때", 266, None, True)]:
        n += 1
        said = T.face_faults({**face, "mouth": mark(y)}, shares)
        if any("too low" in t and t.startswith("mouth") for t in said) != want:
            bad.append(f"{name}: {said or '아무 말 없음'}")
    return n, bad


def test_align():
    """글자는 그대로 두고 자리만 옮기는가"""
    f, m = T.load_fonts()
    bad, n = [], 0
    draw = lambda xs, t: [T.solve_shiftjis_blank(x)[0] + t for x in xs]  # noqa: E731
    crooked = draw([106, 95, 90, 79, 74, 63], "/") + ["", "　　　" + "│　　　│", "　　　" + "│　　　│"]
    new, moves = T.align_rows(f, crooked)
    checks = [("고른 걸음", T.one_dot_report(f, new)["within1"] > T.one_dot_report(f, crooked)["within1"]),
              ("글자 보존", ["".join(ch for ch in ln if ch not in " 　.:") for ln in new] == ["".join(ch for ch in ln if ch not in " 　.:").replace("│", "|") for ln in crooked]),
              ("3도트 안", all(abs(b - a) <= 3 for *_, a, b in moves)), ("움직임이 있음", bool(moves)),
              ("늘 같은 결과", T.align_rows(f, crooked)[0] == new),
              ("고정한 곳", not any(r in (1, 2) for r, *_ in T.align_rows(f, crooked, keep={1: [(0, 300)], 2: [(0, 300)]})[1])),
              ("연속 빈칸 없음", not any("  " in ln or ln.startswith(" ") or ln != ln.rstrip(" 　") for ln in new))]
    for name, ok in checks:
        n += 1
        if not ok:
            bad.append(f"{name}: {new}")
    return n, bad


def test_strands():
    """실처럼 매달린 끝과 끊기지 않고 가는 선을 세고, 나뉜 머리와 두 선이 만난 끝에는 조용한가"""
    bad, n, f = [], 0, T.load_fonts()[0]

    def draw(rows):
        out = [""] * 16
        for r, items in rows.items():
            for x, t in sorted(items):
                w = T.str_width(f, out[r])
                out[r] += "　" * ((x - w) // 11) + t
        return out
    fence = {r: [(33 + 44 * i, "|") for i in range(6)] for r in range(1, 13)}
    parted = {r: [(33 + 44 * i, "|") for i in range(6) if r not in (4, 5, 9)] + [(55 + 44 * i, "|") for i in range(6) if r in (4, 5, 9)] for r in range(1, 13)}
    threads = {r: [(33 + 66 * i, "|") for i in range(5)] for r in range(4, 7)}
    closed = {**threads, 7: [(22 + 66 * i, "＼／") for i in range(5)]}
    for name, rows, many, loose in (("울타리", fence, 6, 0), ("나뉜 머리", parted, 0, None), ("실 다섯", threads, 0, 5), ("닫힌 끝", closed, 0, 0)):
        long, hang = T.head_strands(f, draw(rows), 12)
        n += 1
        if len(long) != many or loose is not None and len(hang) != loose:
            bad.append(f"{name}: 긴 선 {long}, 매달린 끝 {hang}")
    return n, bad


def test_tidy():
    """점이 필요 없는 자리로 옮길 때 글자, 고른 걸음, 눈과 잠근 자리를 지키고, 몇 번 돌려도 더 밀려가지 않는가"""
    bad, n = [], 0
    rows = {str(r): [[37, "|"], [78, "|"], [150 - 8 * r, "/"], [203, "‘i,"] if r == 3 else [230, "|"], [300, "Vじｿ"] if r == 4 else [301, "|"]] for r in range(8)}
    own = {r: [[x, t, "eyes" if t == "Vじｿ" else "ornament" if x == 230 else "hair"] for x, t in v] for r, v in rows.items()}
    base = {"rows_count": 8, "row_items": rows, "owner": own, "clean_zones": {}, "locked_zones": {"2": [[60, 100]]}, "pure_lineart_stage": True, "soft_dots": True}
    with tempfile.TemporaryDirectory() as td:
        cv, pj = Path(td) / "c.json", Path(td) / "p.json"
        cv.write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")

        def tool(*a):
            return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "canvas", *a, "--file", str(cv)], capture_output=True, encoding="utf-8")

        def places():
            return {r: [x for x, _ in v] for r, v in json.loads(cv.read_text(encoding="utf-8"))["row_items"].items()}

        def dots(r):
            m = re.search(r"all width dots (\d+) -> (\d+)", r.stdout)
            return (int(m.group(1)), int(m.group(2))) if m else (0, 0)

        was = cv.read_bytes()
        look = tool("tidy", "--part", "hair", "--out", str(Path(td) / "s.png"))
        checks = [("보기만 하면 저장하지 않음", cv.read_bytes() == was and (Path(td) / "s.after.png").exists()), ("점이 줄어듦", dots(look)[1] < dots(look)[0]),
                  ("턱은 옮기지 않음", tool("tidy", "--part", "jaw").returncode != 0)]
        tool("tidy", "--part", "hair", "--save")
        now, st = places(), json.loads(cv.read_text(encoding="utf-8"))
        checks += [("글자 보존", [[t for _, t in st["row_items"][r]] for r in rows] == [[t for _, t in rows[r]] for r in rows]),
                   ("2도트 안", all(abs(a - b[0]) <= 2 for r in rows for a, b in zip(now[r], rows[r]))),
                   ("세로선은 한 자리", len({now[r][0] for r in rows}) == 1), ("눈은 그대로", now["4"][4] == 300), ("잠근 자리", now["2"][1] == 78),
                   ("다른 부위는 그대로", all(now[r][3] == 230 for r in rows if r != "3")),
                   ("부위 표시도 함께 옮김", all(sorted([x, t] for x, t, _ in st["owner"][r]) == sorted(st["row_items"][r]) for r in rows))]
        checks.append(("드러나는 점이 더 비쌈", T.speck_cost("‘,") > T.speck_cost("|") > T.speck_cost("/") and T.shown_specks("　:|　./　:‘,") == 1))
        for _ in range(3):
            tool("tidy", "--part", "hair", "--save")
        checks.append(("여러 번 돌려도 2도트 안", all(abs(a - b[0]) <= 2 for r in rows for a, b in zip(places()[r], rows[r]))))
        pj.write_text(json.dumps({"rows": {"5": [[60, "／"], [226, "＼"]]}}, ensure_ascii=False), encoding="utf-8")
        T.Image.new("RGB", (600, 144), "white").save(Path(td) / "선화.png")
        cv.write_text(json.dumps({**base, "lineart": str(Path(td) / "선화.png")}, ensure_ascii=False), encoding="utf-8")
        was, seen = cv.read_bytes(), tool("zoom", "--rows", "0,7", "--x", "0,340", "--try", str(pj), "--part", "hair", "--out", str(Path(td) / "z.png"))
        checks.append(("패치 미리 보기", seen.returncode == 0 and seen.stdout.count("[OVERLAP]") == 1 and "`ornament`" in seen.stdout and cv.read_bytes() == was))
        st = json.loads(cv.read_text(encoding="utf-8"))
        pj.write_text(json.dumps({"same": {"5": [[x, k] for x, k, p in st["owner"]["5"] if p == "hair"]}}, ensure_ascii=False), encoding="utf-8")
        tool("zoom", "--rows", "0,7", "--x", "0,340", "--try", str(pj), "--part", "hair", "--out", str(Path(td) / "v.png"))
        im = T.Image.open(Path(td) / "v.png")
        half = im.height // 2
        checks.append(("변형 미리 보기에 다른 부위가 남음", im.crop((0, 20, im.width, half)).tobytes() == im.crop((0, half + 20, im.width, im.height)).tobytes()))
    for name, ok in checks:
        n += 1
        if not ok:
            bad.append(name)
    return n, bad


def test_moved_aside():
    """맞춤 점 때문에 1~2도트 비킨 부위는 끝난 채로 남고, 눈과 턱, 글자가 바뀐 부위, 고치라고 한 자리는 그렇지 않은가. 승인받은 선화에서 달라진 선을 세는가"""
    out = [0, []]

    def state(part, row):
        return {"eyes": ["10,50,1", "90,130,1"], "owner": {"3": [[x, t, part] for x, t in row]}, "row_items": {"3": [list(i) for i in row]}, "done": {}, "reviews": {}}

    row = [(40, "|"), (90, "/"), (150, "＼")]
    for name, part, now, want in (("그대로", "hair", row, ""), ("세로 1, 사선 2", "hair", [(41, "|"), (88, "/"), (152, "＼")], ""), ("세로 2", "hair", [(42, "|"), *row[1:]], "changed after `done`"),
                                  ("사선 3", "hair", [row[0], (93, "/"), row[2]], "changed after `done`"), ("다른 글자", "hair", [(40, "l"), *row[1:]], "changed after `done`"),
                                  ("획 하나 없어짐", "body", row[:2], "changed after `done`"), ("턱은 1도트도", "jaw", [(41, "|"), *row[1:]], "changed after `done`"), ("입도", "mouth", [(41, "|"), *row[1:]], "changed after `done`")):
        st = state(part, row)
        done = T.snapshot(st, part) | {"after": 0, "eyes": T.eye_tokens(st)}
        moved = state(part, now) | {"done": {part: done}}
        out[0] += 1
        if (got := T.part_open(moved, part)) != want:
            out[1].append(f"{name}: {got!r}")
    for name, ok, now, after, want in (("통과한 뒤 비킴", True, 41, 0, ""), ("고치라고 한 그대로", False, 40, 0, "sent back by the reviewer"), ("고치라고 했는데 비키기만", False, 41, 0, "sent back by the reviewer"),
                                       ("고쳐서 다시 끝냄", False, 41, 1, "")):  # 1도트만 옮겨 고친 자리가 영영 `고칠 것`으로 남던 것
        st, new = state("hair", row), state("hair", [(now, "|"), *row[1:]])
        look = T.snapshot(st, "hair") | {"verdicts": {"H1": {"ok": ok}}}
        new |= {"reviews": {"hair": [look]}, "done": {"hair": T.snapshot(new, "hair") | {"after": after}}}
        out[0] += 1
        if (got := T.part_open(new, "hair")) != want:
            out[1].append(f"{name}: {got!r}")
    # 전에 한 번 옮긴 획도 `tidy`가 검수받은 자리에서 한도 넘게 옮기지 않는다 (처음 그린 자리만 세면 2~3도트가 되어 다시 닫혔음)
    font, msp = T.load_fonts()
    for x0 in range(36, 47):
        rows = {str(r): [[x0, "|"], [x0 + 61, "‘i,"], [x0 + 120, "|"]] for r in range(5)}
        st = {"rows_count": 5, "row_items": rows, "owner": {r: [[x, t, "hair"] for x, t in v] for r, v in rows.items()}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True, "soft_dots": True, "reviews": {},
              "drawn_at": {r: [[x, t, x + 1] for x, t in v] for r, v in rows.items()}}
        st["done"] = {"hair": T.snapshot(st, "hair") | {"after": 0}}
        out[0] += 1
        if T.part_open(T.tidy_canvas(font, msp, json.loads(json.dumps(st)), {"hair"})[0], "hair"):
            out[1].append(f"점을 줄이니 끝낸 머리가 다시 열림 (x={x0})")
    then = {"3": [[40, "|", "hair"], [90, "￣￣", "ornament:band"], [150, "＼", "hair"]]}
    now = {"approved_ink": then, "owner": {"3": [[41, "l", "hair"], [90, "i:i:", "tone:band"], [150, "＼", "hair"]], "4": [[90, "￣￣", "ornament:band"]]}}
    out[0] += 1
    if (got := T.since_approval(now)) != {"gone": [(3, 90, "￣￣", "ornament:band")], "new": [(4, 90, "￣￣", "ornament:band")], "moves": [1]}:
        out[1].append(f"승인 뒤 달라진 선: {got}")
    f = T.load_fonts()[0]
    for name, hair, eyes, want in (("양쪽에 세로선", [[4, "|"], [132, "|"]], ["10,50,3", "90,130,3"], True), ("한쪽만", [[4, "|"], [150, "|"]], ["10,50,3", "90,130,3"], False), ("큰 눈", [[4, "|"], [192, "|"]], ["10,90,3", "110,190,3"], False)):
        out[0] += 1
        if bool(T.boxed_eyes(f, {"eyes": eyes, "owner": {"3": [[x, t, "hair"] for x, t in hair]}})) != want:
            out[1].append(f"눈을 가둔 머리, {name}: 잘못 읽음")
    return out


def test_measured_nose():
    """원본에서 읽은 코와 입의 자리를 턱을 그리기 전에 말하고, 재지 않으면 입을 막고, 턱끝을 원본 옆의 획에서 찾는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"image": "color.png", "skipped": {"jaw": "시험용"}})
        T.Image.new("RGB", (640, 640), "white").save(Path(td) / "color.png")
        tool("rules", "mouth"), tool("face", "--eye-l", "97,143,3", "--eye-r", "200,247,3")
        lips = {"7": [[158, "‘　 ’"]]}
        expect("재지 않은 입", put("mouth", lips), False, "nobody has measured", "--nose x,row")
        expect("까닭을 적고 재지 않은 입", put("mouth", lips, "--early", "시험용으로 그냥 놓음"), True)
        put("mouth", {"7": []}, "--early", "시험용으로 그냥 놓음")
        expect("자리 읽기", tool("face", "--nose", "168,5.6", "--mouth", "171"), False, "--mouth takes 'x,row'")
        expect("코와 입만", tool("face", "--nose", "168,5.6", "--mouth", "171,7.2"), True)
        expect("턱선까지", tool("face", "--jaw", "98,3.5 112,7 135,8.8 168,9.8 | 246,3.5 235,7 205,8.8 168,9.8"), True, "places of the source: nose R05", "mouth R07")
        expect("거꾸로 읽은 자리", tool("face", "--nose", "168,8.6"), False, "from top to bottom")
        expect("잰 뒤의 입", put("mouth", lips), True)
        st = json.loads(cv.read_text(encoding="utf-8"))
        out[0] += 1
        if not st.get("face_shares") or not 0 < st["face_shares"][0] < st["face_shares"][1] < 1:
            out[1].append(f"비율을 셈하지 않음: {st.get('face_shares')}")
        f = T.load_fonts()[0]
        for name, x, want in (("원본의 턱끝 옆", 164, True), ("멀리 있는 획", 60, False)):  # 기운 얼굴에서 맨 아랫줄의 다른 획을 턱끝으로 읽던 것
            tip = T.drawn_tip(f, {**st, "owner": {"9": [[20, "／", "jaw"], [x, "＞", "jaw"]]}})
            out[0] += 1
            if bool(tip) != want or tip and abs(tip["x"] - x) > 12:
                out[1].append(f"{name}: {tip}")
        st["done"] = {"eyes": T.snapshot(st, "eyes") | {"after": 0}}
        st.pop("seal", None)
        cv.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        expect("끝낸 눈의 자리 바꾸기", tool("face", "--eye-l", "95,143,3", "--eye-r", "200,247,3"), False, "--again")
        expect("같은 자리로 재기", tool("face", "--eye-l", "97,143,3", "--eye-r", "200,247,3"), True)
    return out


def test_marks():
    """모서리·이음 글자, 버릇 글자, 눈에 견줘 너무 큰 캔버스를 알아채는가"""
    bad = []
    wire = ["　　　/　　　|　　　＼　　　|　　　/　　　|"] * 20
    joined = ["　　　/　　┌|　　　＼　　|　　　/　　　|]"] * 20
    habit = ["　　　‘i,　　|　　　/　　八　　　|　　]|"] * 20
    text = lambda rows: " ".join(T.mark_hints(rows))
    f = T.load_fonts()[0]
    thrown = lambda rows: [c for *_, c in T.thrown_curves([T.placed_glyphs(f, i) for i in rows])]
    slant = lambda c, *more: [[(100 - 18 * r, "／" + c if r % 2 else "／")] for r in range(6)]
    for name, rows, want in (("기운 선 곁의 `)`", slant(")"), 3), ("기운 선 곁의 `ノ`", slant("ノ"), 3), ("`＼`가 도는 `)`", [[(50, "＼")], [(64, ")")], [(50, "／")]], 0),
                             ("바닥선의 `ノ`", [[(50, "/")], [(24, "＼__ノ")]], 0), ("세로선 아래 `ノ`", [[(59, "|")], [(50, "ノ")]], 0), ("손끝 `)>｡`", [[(50, "/")], [(48, ")>｡")]], 0),
                             ("짝 `( )`", [[(50, "( )")]], 0), ("왼쪽으로 불룩한 `(`", [[(50, "／")], [(46, "(")], [(48, "＼")]], 0), ("곧은 선 속의 `(`", [[(50, "／")], [(46, "(")], [(36, "／")]], 1),
                             ("작은 땋은 머리 단위", [[(100 - 11 * r, "厂L/ノ")] for r in range(5)], 0)):
        if len(thrown(rows)) != want:
            bad.append(f"{name}: 던진 휜 글자를 {len(thrown(rows))}곳으로 봄 ({want}곳이어야 함)")
    if "[CURVE]" not in text(["　　　　　　　　　　／", "　　　　　　　　　 ／)", "　　　　　　　　／)", "　　　　　　 ／)", "　　　　　／)"]):
        bad.append("던진 휜 글자가 많아도 `[CURVE]`가 안 뜸")
    if [T.seldom_in(t) for t in ("_,,..-‐''´", "_-￣", "_､ ''｀", "´^''=‐- -‐=''^｀", "'ー-‐'")] != [["-‐''"], [], [], [], []]:
        bad.append("`-‐''`를 못 알아보거나 다른 조각까지 잡음")
    frame = lambda cols, rows: {"rows_count": rows, "spot": {"size": [400, 400], "points": [{"lid": [[100, 90], [140, 90]], "iris": [[110, 100]] * 3}, {"lid": [[210, 90], [250, 90]], "iris": [[220, 100]] * 3}]},
                                "framing": {"turn": 0, "scale": 1, "dx": 0, "dy": 0, "cols": cols}}
    small, big = T.eye_room(frame(500, 34)), T.eye_room(frame(980, 70))
    low = T.diary_marks()
    rules = [T.part_rules(p) for p in ("body", "ornament", "ear", "bust")]
    checks = (("선뿐인 그림", "[JOINT]" in text(wire)), ("이음이 있는 그림", "[JOINT]" not in text(joined)), ("짧은 조각은 안 봄", not T.mark_hints(wire[:3])),
              ("버릇 글자", "[HABIT]" in text(habit) and "‘i," in text(habit)), ("톤은 안 셈", T.mark_report(["　:i:i:i:i:i:i|"])["marks"] == 1),
              ("보통 크기", abs(small[0] - .3) < .01 and small[1] < 36), ("너무 큰 크기", big[0] < .2 and big[1] > 36), ("자리를 안 찾은 캔버스", T.eye_room({}) == (0.0, 0.0)),
              ("다이어리에서 센 값", 3 < low["joint"]["5"] < low["joint"]["50"] < 20 and low["works"] > 300), ("이음 규칙이 부위마다 나옴", all("Where Things Meet" in r or "맞물리는 자리" in r for r in rules)),
              ("도구가 넣은 l은 |로 셈", "'l'" not in text(["　　　l　　/　　　l　　＼　　l　　/　　＼"] * 20)),
              ("가닥에 ‘i,를 안 씀", "‘i," not in str(T.plan_strand(T.load_fonts()[0], [(100, 2), (180, 12)]))))
    return len(checks) + 12, bad + [name for name, ok in checks if not ok]


def test_told_and_taken():
    """규칙이 권하는 모양을 도구가 거절하지 않는가. 까닭을 대야 하는 모양에는 `°`가 붙어 있고, 붙은 것은 정말 거절되는가"""
    warned = {"~''＜_", "-‐''", "_､-‐-冖冖─", "￣─＿"}  # 쓰지 말라고 적어 둔 모양
    n, bad = 0, []
    text = re.sub(r"```.*?```", "", T.RULES_DOC.read_text(encoding="utf-8"), flags=re.S)
    for tick, shape, mark in re.findall(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)(°?)", text):
        shape = shape.strip(" ") if len(tick) > 1 else shape
        if shape.isascii() or re.search(r"[가-힣→±]|\d–|[A-Za-z]{3}", shape) or shape in warned:
            continue
        n += 1
        odd = T.seldom_in(shape) + [q for q in T.unknown_pairs(shape) if not set(q) <= set(T.BEADS)]
        if bool(odd) != bool(mark):
            bad.append(f"{shape}: 도구가 {'거절함' if odd else '받음'} {odd}, 규칙에는 °가 {'있음' if mark else '없음'}")
    return n, bad if n > 400 else bad + [f"모양을 {n}개밖에 못 찾음"]


def test_frill():
    """프릴: 강의의 단위 무늬를 그대로 받고, 되풀이를 탓하지 않고, 프릴을 끊는 글자는 프릴 층에서만 알려 주는가"""
    units = re.findall(r"`([^`]+)`", T.part_rules("ornament").split("Its height in rows decides")[1].split("Closed on all four sides")[0])
    units = [u for u in units if len(u) > 1 and not re.search(r"\dd|^[\d.]+$", u)]
    own = lambda part, t: {"owner": {"3": [[30, t, part]]}}
    stack = ["　" * (8 - i) + "ノ⌒)┘" for i in range(6)]
    checks = [(f"{u}: 작가가 안 쓰는 이음 {T.unknown_pairs(u)}", not T.unknown_pairs(u)) for u in units]
    checks += [("단위를 문서에서 찾음", len(units) >= 14), ("되풀이한 고리", not [w for w in T.analyze_form_quality(T.load_fonts()[0], stack) if "stacked" in w]),
               ("몸 규칙에도 나옴", "`[FRILL]`" in T.part_rules("body")), ("다른 층의 V/", not T.frill_hints(own("body", "V/"))), ("막힌 단위", not T.frill_hints(own("ornament:frill", "ノ⌒)┘")))]
    checks += [(f"프릴 층의 {t}", len(T.frill_hints(own("body:frill", t))) == 1) for t in ("V/", "寸", "｀`～､､", "_､-‐-冖冖─")]
    return len(checks), [name for name, ok in checks if not ok]


def test_shut_eyes():
    """감은 눈: 보여 주는 모양이 말한 쪽으로 휘고, 다이어리의 것은 이음도 맞고, 한자를 세는가"""
    f_hk, f_msp = T.load_fonts()
    rows = lambda form: {i: [(0, r)] for i, r in enumerate(form)}
    checks = []
    for c in T.steps()["parts"]["eyes"]["closed"]:
        for lash in ("light", "thick"):
            for form in c[lash]:
                b = T.line_bend(f_hk, rows(form))
                checks += [(f"{form}: {c['bend']}인데 {b:.1f}", {"up": b > 1, "down": b < -1}.get(c["bend"], True)), (f"{form}: 글자 폭", all(T.is_cp932_and_crossfont_safe(f_hk, f_msp, r) for r in form)),
                           (f"{form}: 한자 수", not T.shut_note(f_hk, {"bend": "slant", "lash": "thick" if lash == "thick" else "thin"}, rows(form)))]
                if c["bend"] == "down":  # 다이어리와 강의에 있는 모양
                    checks.append((f"{form}: 작가가 안 쓰는 이음", not any(T.unknown_pairs(r) for r in form)))
    checks += [("한자 셋", "half open" in T.shut_note(f_hk, {"bend": "down", "lash": "thick"}, rows(["叱辷匕"]))), ("거꾸로 휨", "bends up" in T.shut_note(f_hk, {"bend": "down", "lash": "thin"}, rows(["/ｨ冖''ﾐix,,"])))]
    return len(checks), [name for name, ok in checks if not ok]


def test_beads():
    """구슬 줄: 문서와 도구의 높이가 글꼴과 맞고, 다이어리의 줄은 탓하지 않고, 오르내리는 줄과 다른 층을 가리는가"""
    f_hk, checks = T.load_fonts()[0], []
    for c, h in T.BEADS.items():
        im = Image.new("L", (24, 18), 255)
        ImageDraw.Draw(im).text((2, 0), c, fill=0, font=f_hk)
        ys = [y for y in range(18) for x in range(24) if im.getpixel((x, y)) < 128]
        checks.append((f"{c}: 적힌 높이 {h}, 글꼴 {sum(ys) / len(ys) + .5:.1f}", abs(sum(ys) / len(ys) + .5 - h) <= 1))
    said = re.search(r"dots from the top\): (.*?)\. Follow", T.part_rules("ornament")).group(1)
    checks += [(f"문서의 {c}", T.BEADS.get(c) == float(h)) for c, h in re.findall("`([^`]+)` `([\\d.]+)`", said)]
    own = lambda part, t: {"owner": {"3": [[30, t, part]]}}
    checks += [(f"다이어리의 {t}", not T.bead_hints(own("ornament:beads", t))) for t in ("ﾟ'*。,_,,。*'ﾟ", "'* 。,,_", "+**・''’", "‘''・**++**・''’", "ﾟ''+ ｡,,_", "｡*''\"~")]
    checks += [("오르내리는 줄", len(T.bead_hints(own("ornament:beads", "ﾟ,ﾟ,ﾟ,"))) == 1), ("다른 층", not T.bead_hints(own("hair", "ﾟ,ﾟ,ﾟ,"))),
               ("물결 이음의 조건", all(T.WAVE_JOINT.search(t) for t in ("r～", "⌒～t_", "r-t_", "r ～")) and not T.WAVE_JOINT.search("｀`～､､"))]
    return len(checks), [name for name, ok in checks if not ok]


def test_place():
    """그림을 앉히는 자리와 눈 자리 찾기가 아는 답과 맞고, 부위별 패치가 남의 부위를 건드리지 않는가"""
    f, m = T.load_fonts()
    bad, n = [], 0
    # 점 하나를 찍은 그림을 돌리고 줄여서, 계산한 자리에 실제로 오는가
    for turn, scale, dx, dy in ((0, 0.5, 0, 0), (-6, 0.96, -40, 22), (12, 0.7, 30, -9)):
        n += 1
        im, fr = T.Image.new("RGB", (400, 300), "white"), {"turn": turn, "scale": scale, "dx": dx, "dy": dy}
        T.ImageDraw.Draw(im).ellipse((236, 146, 244, 154), fill="black")
        x, y = T.frame_point(240, 150, im.size, fr)
        out = T.apply_frame(im, im.size, fr, 420, 20).convert("L").point(lambda v: 255 - v).getbbox()
        if abs((out[0] + out[2]) / 4 - x) > 1 or abs((out[1] + out[3]) / 4 - y) > 1:
            bad.append(f"틀 {turn}도 {scale}배: 계산 {x:.1f},{y:.1f} 실제 {out}")
    # 눈썹 글자가 그리는 선을 그대로 눈꺼풀로 주면 한 글자씩 놓아도 1도트 안으로 따라가는가
    for text in ("抖尖ミ", "jI斗劣ミ", "xfぞ㍉"):
        n += 1
        hs = sorted(T.lash_heights(T.lash_line(f, text)).items())
        got = T.fit_lid(f, [(100 + x, 18 * 11 + y) for x, y in hs[::4] + hs[-1:]], 0)
        if got["off"] > 1.2 or got["row"] != 11:
            bad.append(f"눈 자리 {text}: {got}")
    # 윗획이 납작한 글자가 나란하면 지붕이라 알리고, 하나만 꼭대기에 두거나 꺼풀이 평평하면 조용한가. `ﾐ`의 윗획과 `x`의 내려가는 팔도 꺼풀로 보는가
    n += 4
    arch = [(0, 10), (30, 2), (45, 2), (70, 14)]
    pair = [{"lid": arch, "iris": [(30, 14), (45, 30), (60, 14)]}, {"lid": [(x + 300, y) for x, y in arch], "iris": [(330, 14), (345, 30), (360, 14)]}]
    level = [{**e, "lid": [(x, 3) for x, _ in e["lid"]]} for e in pair]
    roof = {0: [(14, "ぞ"), (29, "芥"), (45, "示"), (61, "ミ")]}
    if len(T.roofs(f, roof, pair)) != 1 or T.roofs(f, roof, level):
        bad.append("나란한 납작 윗획을 아치에서만 알리지 않음")
    if T.roofs(f, {0: [(0, ",x"), (13, "劣"), (30, "芥"), (47, "ﾐ"), (56, "x")]}, pair):
        bad.append("꼭대기에 하나만 선 납작 윗획을 지붕이라 함")
    if [q["ch"] for q in T.lash_off(f, {0: [(47, "ﾐ"), (56, "x")]}, pair) if abs(q["off"]) > 3]:
        bad.append("내려가는 꺼풀 위의 `ﾐ` 윗획이나 `x`의 팔을 벗어났다고 함")
    if not {"ﾐ", "x"} <= {g for p in ({"x": (47, 57), "y": (3, 7), "at": "mid"}, {"x": (57, 68), "y": (7, 13), "at": "last"}) for g, _, _ in T.reach(f, p)}:
        bad.append("내려가는 자리에 `ﾐ`와 `x`를 보여 주지 않음")
    # 자리마다 몇 개만: 고른 눈의 글자가 앞에 남고, 가운데에 끝 글자가 오지 않으며, 가파른 끝자리도 비지 않는가 (C55)
    n += 4
    lash = T.eye_places(pair[0])[0]
    for i, p in enumerate(lash):
        p["at"] = "first" if i == 0 else "last" if i == len(lash) - 1 else "mid"
    few = [[g for g, _, _ in got] for got, _ in T.lash_offers(f, lash)]
    if max(map(len, few)) > T.LASH_OFFERS or not all(few):
        bad.append(f"속눈썹 자리에 내놓는 글자가 너무 많거나 없음: {few}")
    if "x" not in "".join(few[0]) or not {"ミ", "ﾐ"} & set(few[-1]):
        bad.append(f"속눈썹 양끝에 끝 글자가 없음: {few}")
    steep = [{"x": (0, 8), "y": (8, -5), "at": "first", "row": 1, "over": "white"}, {"x": (8, 24), "y": (10, 10), "at": "mid", "row": 0, "over": "iris"}, {"x": (24, 35), "y": (10, 14), "at": "last", "row": 0, "over": "white"}]
    got = T.lash_offers(f, steep)
    if T.reach(f, steep[0]) or not got[0][0]:
        bad.append("가파른 끝자리에 내놓는 글자가 없음")
    if not {"劣", "尖", "羔"} <= {g for g, _, _ in got[1][0]} or "ミ" in [g for g, _, _ in got[1][0]] or got[1][1] < 5:
        bad.append(f"평평한 가운데 자리: {got[1]}")
    # 세 줄 눈의 아랫줄: 가운데 줄보다 좁게 시작하거나 속이 비면 알리고, 폭을 이어받아 닫으면 조용한가
    n += 2
    tall = [{"lid": [(k, 6), (k + 70, 6)], "iris": [(k + 32, 20), (k + 34, 40), (k + 52, 47), (k + 68, 34), (k + 69, 20)]} for k in (0, 200)]
    mid_row = [(30, "んう沁"), (230, "んう沁")]
    said = T.floor_fit(f, {0: [(20, "劣"), (220, "劣")], 1: mid_row, 2: [(32, "Vじノ"), (228, "乂;;　ソ")]}, tall)
    if len(said) != 2 or "on its right" not in said[0] or "stand open" not in said[1]:
        bad.append(f"좁거나 빈 홍채 아랫줄을 알리지 않음: {said}")
    if T.floor_fit(f, {0: [(20, "劣"), (220, "劣")], 1: mid_row, 2: [(28, "乂;;ノツ"), (227, "乂;;ノツ")]}, tall):
        bad.append("폭을 이어받아 닫은 아랫줄을 탓함")
    # 굵은 속눈썹은 한자의 맨 아래 획이 띠 가운데보다 낮아도 2도트까지 봐주는가. 위로 벗어난 것은 그대로 잡는가
    n += 2
    q = {"rows": 1, "lid": 5.5, "ends": [5, 6], "floor": 0}
    if not T.eye_fault("left", {**q, "room": 0}, "lid") or T.eye_fault("left", {**q, "room": 2}, "lid"):
        bad.append("굵은 속눈썹에 더 주는 2도트가 듣지 않음")
    if [T.thick_room({"eye_types": {"left": {"lash": k}}}, "left") for k in ("thick", "usual")] != [2, 0]:
        bad.append("속눈썹 굵기의 답을 읽지 않음")
    # 속눈썹의 윗선은 외곽점이 잇는다: 높이를 재고, 획이 꺼풀보다 낮은 글자의 외곽점이 꺼풀 위에 있으면 그렇다고 말하는가. 외곽점도 벗어났으면 말하지 않는가
    n += 4
    if [T.outer_heights(f, c) for c in "尖ぞ斗"] != [(4, 1, 3), (7, 1, 1), (6, 1, 9)]:
        bad.append(f"외곽점 높이가 다름: {[T.outer_heights(f, c) for c in '尖ぞ斗']}")
    edge = T.lash_upper(f, "尖")
    if max(abs(a - b) for a, b in zip(list(edge.values()), list(edge.values())[1:])) > 1.6 or min(edge.values()) < 1:
        bad.append("외곽점을 이은 선이 끊기거나 잉크보다 위로 뜸")
    low = [T.lash_off(f, {0: [(0, "笊"), (200, "笊")]}, [{"lid": [(k - 4, y), (k + 20, y)], "iris": []} for k in (0, 200)])[0] for y in (1, -6)]
    if abs(low[0]["edge"]) > 2.5 or low[0]["off"] < 3:
        bad.append(f"꺼풀 위에 놓인 외곽점을 알아보지 못함: {low[0]}")
    if low[1]["edge"] <= 2.5:
        bad.append(f"외곽점까지 낮은 글자를 괜찮다고 함: {low[1]}")
    # 기운 얼굴의 입은 두 눈 가운데와 턱끝을 잇는 줄에서 잰다
    n += 1
    face = {"mid": 300, "span": 150, "eye_w": 48, "eye_y": 200, "chin": {"row": 16, "y": 300, "x": 250, "closed": True}, "nose": None, "mouth": [{"row": 14, "x0": x, "x1": x + 3, "y": 257, "t": c} for x, c in ((262, "‘"), (279, "’"))]}
    if T.face_faults({**face, "tilt": True}) or not any("off the middle" in s for s in T.face_faults({**face, "tilt": False})):
        bad.append("기운 얼굴의 입을 두 눈 가운데에 맞추라고 함")
    # 양쪽이 조금씩 좁아지면 그릇 두 개로 보인다. 꺼풀이 아직 지나가는 줄을 `沁`으로 닫으면 알리고, 꺼풀로 끝내면 조용한가
    n += 3
    if not any("on its left" in s and "on its right" in s for s in T.floor_fit(f, {0: [(20, "劣"), (220, "劣")], 1: [(30, "ん;;;;;)")], 2: [(32, "乂ツ")]}, tall)):
        bad.append("양쪽이 조금씩 좁아진 아랫줄을 알리지 않음")
    fall = [{"lid": [(k, 8), (k + 30, 6), (k + 52, 16), (k + 66, 36)], "iris": [(k + 28, 14), (k + 27, 26), (k + 34, 44), (k + 48, 50), (k + 62, 42), (k + 64, 34), (k + 60, 24)]} for k in (0, 200)]
    lash = {0: [(0, "x芹劣ミ､"), (200, "x芹劣ミ､")], 2: [(25, "乂;;;ソ"), (225, "乂;;;ソ")]}
    if not all("one row too early" in s for s in (T.floor_fit(f, {**lash, 1: [(27, "ん;;;沁"), (227, "ん;;;ミx")]}, fall) or [""])[:1]):
        bad.append("꺼풀이 지나가는 줄을 `沁`으로 닫아도 알리지 않음")
    if [s for s in T.floor_fit(f, {**lash, 1: [(27, "ん;;;ミx"), (227, "ん;;;ミx")]}, fall) if "[EYE LID]" in s] or [p["lash"] for p in T.eye_places(fall[0])[1]] != [True, False, False][-len(T.eye_places(fall[0])[1]):]:
        bad.append("꺼풀로 끝낸 가운데 줄을 탓하거나 속눈썹 줄로 앎")
    # 홍채 테두리: 세 점이면 타원, 다섯 점부터는 읽은 그대로. 윗절반과 아랫절반을 따로 재는가
    n += 2
    lid = [(0, 100), (20, 96), (40, 98), (56, 112)]
    edge = [(14, 104), (10, 112), (10, 124), (18, 140), (36, 138), (47, 124), (50, 117), (48, 109), (44, 104)]
    rows = {p["row"]: p for p in T.eye_places({"lid": lid, "iris": edge})[1]}
    a, half, b = rows[6]["R"]
    if not (a < half and b < half) or T.iris_sides(edge)["L"][0] != (104, 14):
        bad.append(f"둥근 홍채 테두리가 나갔다 들어오지 않음: {rows}")
    a, half, b = T.eye_places({"lid": lid, "iris": [(10, 118), (28, 140), (50, 118)]})[1][-1]["R"]
    if not a > half > b:
        bad.append("세 점으로 읽은 홍채의 아랫줄이 안으로 닫히지 않음")
    # 기운 홍채의 마지막 줄은 왼쪽 옆선이 왼쪽으로 나가고, 곧게 선 홍채는 아닌가
    n += 1
    leaned = [(24, 104), (16, 114), (10, 126), (8, 132), (12, 139), (28, 142), (40, 134), (50, 122), (54, 112), (48, 104)]
    if not T.leans_out(T.eye_places({"lid": lid, "iris": leaned})[1]) or T.leans_out(T.eye_places({"lid": lid, "iris": [(10, 118), (28, 140), (50, 118)]})[1]):
        bad.append("기운 홍채와 곧은 홍채의 왼쪽 옆선을 가르지 못함")
    # 색 그림에서 선 뽑기: 색 경계에 선이 생기고 고른 면은 비는가
    n += 1
    im = T.Image.new("RGB", (200, 200), (250, 220, 200))
    T.ImageDraw.Draw(im).rectangle((100, 0, 200, 200), fill=(120, 90, 160))
    px = T.extract_lines(im, 1).convert("L")
    if min(px.getpixel((x, 300)) for x in range(294, 307)) > 120 or px.getpixel((120, 300)) < 240 or px.getpixel((480, 300)) < 240:
        bad.append("색 그림에서 뽑은 선이 경계에 없음")
    # 원본이 몇 배로 놓이든 같은 굵기로 뽑히는가 (배율을 거꾸로 곱하면 큰 원본에서 선이 사라진다)
    for scale in (1, .5, .25):
        n += 1
        im = T.Image.new("RGB", (round(200 / scale),) * 2, (240, 210, 190))
        T.ImageDraw.Draw(im).line((60 / scale, 20 / scale, 100 / scale, 180 / scale), fill=(222, 190, 168), width=round(2 / scale))
        px = T.extract_lines(im, scale).convert("L")
        paths = [p for p in T.ink_paths(T.thin_ink({(x, y) for y in range(px.height) for x in range(px.width) if px.getpixel((x, y)) < 150})) if len(p) > 100]
        if px.size != (600, 600) or len(paths) != 1 or max(abs(x - (180 + (y - 60) / 4)) for x, y in paths[0]) > 6:
            bad.append(f"{scale}배로 놓은 흐린 선 하나: {px.size}, 뽑힌 선 {len(paths)}개")
    with tempfile.TemporaryDirectory() as td:
        cv, pj = Path(td) / "c.json", Path(td) / "p.json"
        stamp = {p: T.rules_stamp(p) for p in ("line", "ornament", "ear")}
        cv.write_text(json.dumps({"rows_count": 8, "row_items": {}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True, "rules_read": stamp, "skipped": {"jaw": "시험용", "hair": "시험용"}}), encoding="utf-8")

        said = ""

        def tool(*a):
            nonlocal said
            p = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "canvas", *a, "--file", str(cv)], capture_output=True, encoding="utf-8")
            said = p.stdout + p.stderr
            return p.returncode == 0

        def put(part, items, *extra):
            pj.write_text(json.dumps({"rows": {"3": items}}, ensure_ascii=False), encoding="utf-8")
            return tool("set", "--patch-json", str(pj), "--part", part, *extra)

        def row():
            return [t for _, t in json.loads(cv.read_text(encoding="utf-8"))["row_items"]["3"]]

        steps = [("앞머리", lambda: put("ornament:bangs", [[60, "／"]]), True, ["／"]), ("옆머리가 앞머리를 지우지 않음", lambda: put("ornament:side", [[120, "|"]]), True, ["／", "|"]),
                 ("남의 부위 위에 얹기", lambda: put("ear", [[64, "＼"]]), False, ["／", "|"]), ("제 부위 다시 그리기", lambda: put("ornament:bangs", [[62, "/"]]), True, ["/", "|"]),
                 ("이유를 댄 새 모양", lambda: put("ornament:side", [[120, "｀丶､"]], "--new", "｀丶､=>시험"), True, ["/", "｀丶､"]),
                 ("옛 이유로 다른 자리에", lambda: put("ornament:long", [[200, "｀丶､"]]), False, ["/", "｀丶､"]),
                 ("한 겹 지우기", lambda: tool("clear", "--part", "ornament:side"), True, ["/"]), ("부위 통째로 지우기", lambda: tool("clear", "--part", "ornament"), True, [])]
        for name, run, ok, want in steps:
            n += 1
            if run() != ok or row() != want:
                bad.append(f"{name}: {row()}")
        # 층 이름에 달린 알림은 저장하는 명령에서 실제로 나와야 한다 (`[FRILL]`이 오래 나오지 않았음)
        for name, part, text, ok, word in (("구슬 층에서만 되는 이음", "ornament:beads", ",,｡o*'ﾟ", True, ""), ("보통 장식에서는 안 되는 이음", "ornament:hat", ",,｡o*'ﾟ", False, "never joined"),
                                           ("오르내리는 구슬", "ornament:beads", "ﾟ,ﾟ,ﾟ,", True, "[BEAD]"), ("프릴을 끊는 글자", "ornament:frill", "V/", True, "[FRILL]")):
            n += 1
            tool("clear", "--part", "ornament")
            if put(part, [[60, text]]) != ok or word not in said or not word and "[BEAD]" in said:
                bad.append(f"{name}: {said[-300:]}")
    # MS PGothic 이 없는 컴퓨터에서도 폭이 다른 글자를 막는가
    n += 1
    if any(T.is_cp932_and_crossfont_safe(f, None, c) for c in "TYyｷｼﾜ") or not T.is_cp932_and_crossfont_safe(f, None, "込､"):
        bad.append("글꼴이 하나뿐일 때 폭이 다른 글자를 못 막음")
    if m and any(round(f.getlength(chr(o))) != round(m.getlength(chr(o))) and chr(o) not in T.WIDTH_DIFFERS
                 for o in list(range(0x20, 0x7F)) + list(range(0x2000, 0xE000)) + list(range(0xF900, 0xFFF0)) if len(chr(o).encode("cp932", "ignore"))):
        bad.append("폭이 다른 글자 목록에 빠진 것이 있음")
    return n, bad


def test_rules_file():
    """부위마다 번호 붙인 규칙, 고를 모양과 다이어리 조각, 장부가 서로 맞는가"""
    bad, n = [], 0
    ledger, seen = {r["id"]: r for r in parse_ledger()}, set()
    for part, me in {"어느 부위든": {**T.steps()["lines"], "slots": {}}, **T.steps()["parts"]}.items():
        for r in me["rules"]:
            n += 1
            if r["id"] in seen or r["id"] not in ledger.get(r["ledger"], {}).get("keep", ""):
                bad.append(f"{r['id']}: 번호가 겹치거나 장부 {r['ledger']} 의 `지키는 법:`에 없음")
            seen.add(r["id"])
        n += 1
        if sorted(r["slot"] for r in me["rules"] if r["kept"] == "pick") != sorted(me["slots"]):
            bad.append(f"{part}: 고르는 칸과 규칙이 짝이 안 맞음")
        for job in me.get("jobs", []):
            for p in job["pieces"]:
                n += 1
                if not any(job["n"] in T.eye_jobs(r, i + 1 < len(p["rows"]) and job["n"] != 4) for i, r in enumerate(p["rows"])):
                    bad.append(f"{part} 갈래 {job['n']}: 다이어리 {p['work']}번 조각에 그 일을 하는 글자가 없음")
        for slot, forms in me["slots"].items():
            for form in forms:
                for p in form["pieces"]:
                    n += 1
                    if T.find_form(dict(enumerate(p["rows"])), form["match"]) is None:
                        bad.append(f"{part} {slot} {form['show']}: 다이어리 {p['work']}번 조각에 그 모양이 없음")
    for i in [i for r in ledger.values() for i in re.findall(r"\b[A-Z]\d+\b", r["keep"])]:
        n += 1
        if i not in seen:
            bad.append(f"장부의 {i} 가 steps.json 에 없음")
    return n, bad


def steps_bench(td, start=None):
    """부위 순서를 시험할 캔버스와 도구: tool, put, expect 와 결과 [개수, 어긋남]. `start`가 없으면 턱을 이미 끝낸 셈 친다"""
    out = [0, []]
    cv, pj = Path(td) / "c.json", Path(td) / "p.json"

    def run(*a):
        return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *a, "--file", str(cv)], capture_output=True, encoding="utf-8")

    def tool(*a):
        return read_rules(run, *a) if a[0] == "rules" and "--marks" not in a else run(*a)

    def put(part, rows, *extra):
        pj.write_text(json.dumps({"rows": rows}, ensure_ascii=False), encoding="utf-8")
        was, r = cv.read_bytes(), tool("canvas", "set", "--part", part, "--patch-json", str(pj), *extra)
        return r.returncode == 0 and cv.read_bytes() != was, r.stdout + r.stderr

    def expect(name, got, want, *words):
        out[0] += 1
        ok, text = got if isinstance(got, tuple) else (got.returncode == 0, got.stdout + got.stderr)
        if ok != want or not all(w in text for w in words):
            out[1].append(f"{name}: {'통과함' if ok else '막힘'} {text.strip()[-160:]}")

    state = {"rows_count": 14, "row_items": {}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True, "skipped": {"jaw": "시험용"}}
    cv.write_text(json.dumps(state if start is None else {**state, **start}, ensure_ascii=False), encoding="utf-8")
    return cv, tool, put, expect, out


def test_sheet_words():
    """그림을 열지 않고 답할 수 있는가: 낱말은 글로 나오지 않고, 없거나 틀리면 막히고, 새 그림은 새 낱말을 바란다 (2026-12-24: 326번 중 212번을 안 열고 답함)"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용"}})
        tool("face", "--eye-l", "97,143,1", "--eye-r", "200,247,1")
        picks = ("pick", "jaw", "chin=4=>시험용으로 고른 모양", "left=1=>시험용으로 고른 모양", "right=1=>시험용으로 고른 모양")
        tool("rules", "jaw")
        expect("모양 모음이 저절로 나옴", ((Path(td) / "c.forms.jaw.png").exists(), ""), True)
        expect("저절로 나온 모음도 열지 않고는 못 고름", tool(*picks, "--seen", ""), False, "c.forms.jaw.png")
        state = json.loads(cv.read_text(encoding="utf-8"))
        cv.write_text(json.dumps({k: v for k, v in state.items() if k not in ("sheet_words", "seal")}, ensure_ascii=False), encoding="utf-8")
        expect("모양 모음을 띄우지 않고 고르기", tool(*picks, "--seen", ""), False, "--sheet c.forms.jaw.png")
        shown = tool("rules", "jaw", "--sheet", str(Path(td) / "f.png"))
        tall = Image.open(Path(td) / "f.png").height
        expect("모음의 낱말 없이 고르기", tool(*picks, "--seen", "bemor"), False, "f.png", "missing or wrong")
        expect("낱말은 글로 나오지 않음", (WORD not in shown.stdout + tool(*picks, "--seen", "").stderr, ""), True)
        expect("낱말도 캔버스에 없음", (WORD not in cv.read_text(encoding="utf-8"), ""), True)
        expect("낱말을 대고 고르기", tool(*picks, "--seen", WORD), True)
        put("jaw", {"4": [[104, "込､"], [222, ".ｲ"]], "5": [[128, ")>｡"], [200, "イ"]], "6": [[144, "＞　 __ 　＜"]]})
        said = [w for i in ("J9",) for w in ("--answer", f"{i}=R6 ＞　 __ 　＜ => 두 볼이 턱끝으로 고르게 모임")]
        r = tool("done", "jaw", "--seen", "")
        if r.returncode == 0:  # 시험 턱이 규칙에 걸리지 않을 때만 뒤를 본다
            expect("그림을 안 열고 답하기", tool("done", "jaw", *said, "--seen", ""), False, "c.jaw.png", "--seen")
            expect("틀린 낱말", tool("done", "jaw", *said, "--seen", "bemor"), False, "missing or wrong")
            expect("맞는 낱말", tool("done", "jaw", *said, "--seen", WORD), True, "finished")
            tool("review", "jaw", "--by", "시험", "--seen", "")
            expect("안 열고 검수", tool("review", "jaw", "--by", "시험", "--verdict", "J9=ok R6 ＞　 __ 　＜ => 두 볼이 턱끝으로 고르게 모이고 끊기지 않음", "--seen", ""), False, "missing or wrong")
            expect("열고 검수", tool("review", "jaw", "--by", "시험", "--verdict", "J9=ok R6 ＞　 __ 　＜ => 두 볼이 턱끝으로 고르게 모이고 끊기지 않음", "--seen", WORD), True, "J9 ok")
        else:
            expect("시험 턱 끝내기", r, True)
        state, pic = {}, Path(td) / "w.png"  # 낱말은 그림 아래에 덧붙고, 부를 때마다 다르다
        Image.new("RGB", (300, 60), "white").save(pic)
        del os.environ["AA_SHEET_WORD"]
        try:
            T.ask_to_open(state, "a", str(pic))
            one = state["sheet_words"]["a"]["word"]
            T.ask_to_open(state, "a", str(pic))
        finally:
            os.environ["AA_SHEET_WORD"] = WORD
        expect("그림은 그대로, 밑에 낱말", (Image.open(pic).height > 60 and tall > 60 and one != state["sheet_words"]["a"]["word"], ""), True)
    return out


def test_steps():
    """고르고, 그리고, 답하고, 검수받지 않으면 다음으로 못 가는가. 읽고도 버릇대로 그린 2026-12-22의 첫 턱이 막히는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용"}})
        tool("face", "--eye-l", "97,143,1", "--eye-r", "200,247,1")
        good = {"4": [[95, "込､"], [233, ".ｲ"]], "5": [[120, ")>｡"], [211, "イ"]], "6": [[144, "＞　 __ 　＜"]]}
        first = {"4": [[104, "＼"], [222, "／"]], "5": [[124, "｀丶､"], [206, "／"]], "6": [[148, "｀丶＞"], [190, "／"]]}
        habit = ["--new", "｀丶､=>턱선을 잇는다", "--new", "｀丶＞=>턱끝"]
        expect("읽지 않고 고르기", tool("pick", "jaw", "chin=4", "left=1", "right=1"), False, "not read")
        expect("순위가 아니라고 알리는 목록", tool("rules", "jaw"), True, "추천 순위가 아니다", "＞＜")
        expect("고르지 않고 그리기", put("jaw", good), False, "choose the forms first")
        expect("목록에 없는 번호", tool("pick", "jaw", "chin=9"), False)
        expect("까닭 없이 번호만 고르기", tool("pick", "jaw", "chin=1"), False, "no ranking")
        expect("번호에 이유를 붙여 고르기", tool("pick", "jaw", "chin=4=>이유를 붙인 번호"), True, "＞　 __ 　＜")
        expect("목록에 없는 번호에 이유 붙이기", tool("pick", "jaw", "chin=9=>이유를 붙인 번호"), False, "takes 1..")
        expect("고르기", tool("pick", "jaw", "chin=4=>시험용으로 고른 모양", "left=1=>시험용으로 고른 모양", "right=1=>시험용으로 고른 모양"), True)
        expect("첫 턱 (이유까지 댄 버릇)", put("jaw", first, *habit), False, "J5", "J6", "J7")
        expect("볼 중간에 홀로 선 ＞", put("jaw", {**good, "4": [[95, "込､"], [140, "＞"], [233, ".ｲ"]]}), False, "J3")
        expect("내려올수록 넓어지는 턱", put("jaw", {**good, "5": [[70, ")>｡"], [260, "イ"]]}), False, "J4")
        expect("고른 대로 그린 턱", put("jaw", good), True)
        tool("rules", "mouth")
        mouth = {"4": [[156, "､"], [185, ","]]}
        expect("턱을 끝내기 전에 입", put("mouth", mouth), False, "comes after `jaw`")
        a9 = "J9=R5 )>｡ => 두 볼이 줄마다 고르게 들어와 턱끝에 닿음"
        expect("그림을 보기 전에 답하기", tool("done", "jaw", "--answer", a9), True, "Look at")
        expect("없는 줄을 대는 답", tool("done", "jaw", "--answer", a9.replace("R5", "R6")), False, "does not hold")
        expect("다 답하기", tool("done", "jaw", "--answer", a9), True, "finished")
        expect("그다음 입", put("mouth", mouth), True)
        expect("검수 전 확인표", tool("report"), False, "미완성", "검수가 없음", "고른 까닭: 시험용으로 고른 모양")
        v9 = "J9=ok R5 イ => 끊긴 곳 없이 이어져 보임"
        expect("검수할 차례 알림", tool("steps"), True, "NOT REVIEWED", "Next: review jaw")
        expect("그림을 보기 전에 검수", tool("review", "jaw", "--by", "시험", "--verdict", v9), True, "Look at", "NO SOURCE")
        said = Path(td) / "said.txt"
        said.write_text(f"{v9}\n", encoding="utf-8")
        kept = cv.read_bytes()
        expect("파일로 주는 검수", tool("review", "jaw", "--by", "시험", "--from", str(said)), True, "J9 ok")
        cv.write_bytes(kept)
        T.Image.new("RGB", (600, 504), "white").save(Path(td) / "선화.png")
        cv.write_text(json.dumps({**json.loads(kept), "lineart": "다른 곳/선화.png", "review_looked": {}, "seal": None}, ensure_ascii=False).replace('"seal": null', '"봉인 없음": 1'), encoding="utf-8")
        seen = tool("review", "jaw", "--by", "시험")
        expect("캔버스 옆의 원본 찾기", (seen.returncode == 0 and "NO SOURCE" not in seen.stdout, seen.stdout + seen.stderr), True, "Look at")
        cv.write_bytes(kept)
        some = tool("strand", "100,1 100,4", "100,1 900,3", "--out-patch", str(Path(td) / "가닥.json"))
        expect("한 가닥만 못 이음", (some.returncode == 1 and (Path(td) / "가닥.json").exists(), some.stdout + some.stderr), True, "NO PLAN", "without the 1")
        expect("없는 줄을 대는 검수", tool("review", "jaw", "--by", "시험", "--verdict", v9.replace("R5", "R6")), False, "does not hold")
        expect("고치라는 검수", tool("review", "jaw", "--by", "시험", "--verdict", "J9=fix R5 イ => 오른볼이 꺾여 보이니 왼쪽으로"), True)
        expect("고치라는데 다음으로", put("mouth", mouth), False, "sent back by the reviewer")
        expect("고치라는 확인표", tool("report"), False, "검수자가 고치라고 함", "오른볼이 꺾여")
        # 한 부위는 한 번 보이고 한 번 고친다 (C45): 두 번째 검수는 사용자가 바랄 때만
        expect("두 번째 검수", tool("review", "jaw", "--by", "시험"), False, "already looked at once", "--again")
        sent = cv.read_bytes()
        put("jaw", {**good, "5": [[121, ")>｡"], [211, "イ"]]})
        tool("done", "jaw")
        b9 = "J9=R5 )>｡ => 두 볼이 줄마다 고르게 들어와 턱끝에 닿음"
        expect("고친 뒤 끝내기", tool("done", "jaw", "--answer", b9), True, "finished")
        expect("고친 뒤에는 검수를 다시 부르지 않음", tool("steps"), True, "jaw: finished, corrected after its review")
        now = tool("report").stdout
        out[0] += 1
        if not all(w in now for w in ("검수 뒤에 고친 부위: 턱", "그 뒤에 고쳤고 다시 보지 않음")) or "턱: 그리지 않은 사람의 검수가 없음" in now:
            out[1].append("검수 뒤에 고친 부위를 확인표가 바로 말하지 않음")
        cv.write_bytes(sent)
        tool("review", "jaw", "--by", "시험", "--again", "사용자가 한 번 더 보자고 함")
        expect("사용자가 바란 두 번째 검수", tool("review", "jaw", "--by", "시험", "--again", "사용자가 한 번 더 보자고 함", "--verdict", v9), True)
        expect("가슴선을 끝내기 전에 손", (tool("rules", "hands"), put("hands", {"9": [[60, "／"]]}))[1], False, "comes after `bust`")
        kept = cv.read_bytes()
        expect("없는 부위 건너뛰기", tool("skip", "bust", "--why", "어깨에서 잘린 그림"), True)
        tool("skip", "hair", "--why", "두건으로 다 가린 머리")
        expect("손을 묻는 확인표", tool("report"), False, "손: 아직 안 그림")
        tool("skip", "hands", "--why", "손이 안 보이는 그림")
        expect("옷과 장식을 묻는 확인표", tool("report"), False, "몸과 옷: 아직 안 그림", "장식: 아직 안 그림", "코와 입: 그렸지만 확인을 안 끝냄")
        for p in ("body", "ornament"):
            tool("skip", p, "--why", "얼굴만 있는 그림")
        m2 = "R4 , => 턱까지가 코까지보다 길고 자리가 가운데임"
        expect("입을 보여 주고 묻기", tool("done", "mouth"), True, "Look at", "M2")
        expect("입에 답하기", tool("done", "mouth", "--answer", f"M2={m2}"), True, "finished")
        expect("입 검수 전 확인표", tool("report"), False, "코와 입: 그리지 않은 사람의 검수가 없음")
        tool("review", "mouth", "--by", "시험")
        expect("입 검수", tool("review", "mouth", "--by", "시험", "--verdict", f"M2=ok {m2}"), True, "M2 ok")
        expect("다 거친 확인표", tool("report"), True, "확인표: 통과 (턱, 코와 입만)", "어깨에서 잘린 그림", "다시 그린 뒤 검수 통과")
        kept = cv.read_bytes()
        put("mouth", {"4": [[163, "､"], [192, ","]]})
        expect("옆으로 간 입은 확인표에 남음", tool("report"), False, "코와 입: 자리나 모양이 어긋남", "off the middle")
        cv.write_bytes(kept)
        tool("rules", "eyes")
        put("eyes", {"1": [[97, "込､"], [204, "Vじｿ"]]}, "--break", "E1=>시험용 눈")
        expect("눈을 고친 뒤의 확인표", tool("report"), False, "확인한 뒤에 바뀜")
        cv.write_bytes(kept)
        put("jaw", {**good, "5": [[121, ")>｡"], [211, "イ"]]})
        expect("고친 뒤의 확인표", tool("report"), False, "확인한 뒤에 바뀜")
        expect("이유를 대고 어기기", put("jaw", {**good, "5": [[70, ")>｡"], [260, "イ"]]}, "--break", "J4=>볼이 부푼 캐릭터"), True)
    return out


def test_eye_steps():
    """눈 자리를 찾지 않으면 눈을 못 그리고, 눈이 통과하기 전에는 턱을 못 그리는가. 2026-12-22의 여우 귀 그림이 거친 길을 그대로 밟는다"""
    f, _ = T.load_fonts()
    with tempfile.TemporaryDirectory() as td:
        # 0.5배, 윗줄 5에 앉히면 `jI斗劣ミ`와 `Vじｿ`가 꼭 맞는 눈 둘을 원본 좌표로 만든다
        heights = T.lash_heights(T.lash_line(f, "jI斗劣ミ"))
        first, hs = min(heights), [heights[x] for x in range(min(heights), max(heights) + 1) if x in heights]
        a, b, _, low = T.ink_box(f, "Vじｿ")
        args, at = [], (60, 170)
        for x, side in zip(at, "lr"):
            lid = [(x + first + i, 90 + hs[i]) for i in [*range(0, len(hs) - 1, 6), len(hs) - 1]]
            iris = [(x + 12 + a, 108 + 4), (x + 12 + (a + b) / 2, 108 + low), (x + 12 + b, 108 + 4)]
            for name, pts in (("lid", lid), ("iris", iris)):
                args += [f"--{name}-{side}", ",".join(f"{2 * u:g}:{2 * v:g}" for u, v in pts)]
        pic, spots, png = Path(td) / "원본.png", Path(td) / "spots.json", str(Path(td) / "표.png")
        T.Image.new("RGB", (560, 520), "white").save(pic)
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {}})

        def run(*a):
            r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *a], capture_output=True, encoding="utf-8")
            return r.returncode == 0, r.stdout + r.stderr

        def look(*a):
            return run("eyespot", "--save", str(spots), "--out", png, *a)

        def frame(n, why="꺼풀과 눈동자가 함께 맞고, 위나 아래로 옮기면 벌어짐"):
            cv.unlink(missing_ok=True)
            return run("frame", "--spot", str(spots), "--take", str(n), "--why", why, "--eye-row", "5", "--cols", "280", "--rows", "14", "--out-dir", str(Path(td) / "틀"), "--file", str(cv))

        def kind(*a):
            return run("eyetype", "--save", str(spots), *a)

        good = {"5": [[60, "jI斗劣ミ"], [170, "jI斗劣ミ"]], "6": [[72, "Vじｿ"], [182, "Vじｿ"]]}
        mood = ("--mood", "차분하고 또렷한 사람. 이쪽을 똑바로 봄")
        eye = "open=usual corner=up gaze=middle lean=round lash=thick under=dark iris=dark shine=none rows=2 job=2 => 속눈썹 바로 아래가 어두운 보통 눈이라 윗줄이 홍채 윗부분까지 맡음"
        tool("rules", "eyes")
        expect("눈 유형을 적지 않고 자리 찾기", look("--image", str(pic), *args), False, "eyetype")
        expect("눈을 보기 전에 답하기", kind("--image", str(pic), "--is-l", eye), False, "not looked at yet")
        expect("보면서 곧바로 답하기", kind("--image", str(pic), "--box-l", "100,160,240,260", "--is-l", eye), False, "second call")
        expect("눈만 크게 보기", kind("--image", str(pic), "--box-l", "100,160,240,260", "--box-r", "320,160,460,260"), True, "eyetype.png")
        expect("모르는 낱말과 빠진 답", kind("--is-l", "open=big lash=thick job=7 => 큼"), False, "open=big", "corner is missing", "job=7", "after `=>`")
        expect("분위기를 적지 않은 답", kind("--is-l", eye), False, "--mood")
        expect("한 눈만 답하기", kind(*mood, "--is-l", eye), True, "Still to answer: right")
        expect("한 눈만 답하고 자리 찾기", look("--image", str(pic), *args), False, "eyetype")
        expect("본 것과 어긋나는 일, 서로 다른 두 눈", kind("--is-r", eye.replace("job=2", "job=3")), True, "mostly goes with job 2", "The two eyes differ")
        expect("두 눈 답하기", kind("--is-r", eye), True, "eyejobs.png")
        expect("자리를 찾지 않은 캔버스에 눈", put("eyes", good), False, "E1", "eyespot")
        look("--image", str(pic), *args, "--scales", "0.5,0.5,1")
        expect("크기 하나만 보고 앉히기", frame(1), False, "5 are the least")
        expect("여러 크기 보기", look("--image", str(pic), *args, "--scales", "0.4,0.6,0.02"), True, "Saved")
        log = json.loads(spots.read_text(encoding="utf-8"))
        best = min(range(len(log["places"])), key=lambda i: log["places"][i]["score"])
        out[0] += 1
        if not any(abs(p["scale"] - 0.5) < 0.001 and all(q["off"] < 1.2 and abs(q["drop"]) <= 3 for q in p["eyes"]) for p in log["places"]):
            out[1].append(f"꼭 맞는 크기 0.5에서 눈이 맞지 않음: {log['places']}")
        expect("옮겨 보지 않고 앉히기", frame(best + 1), False, "never moved up and down")
        n = len(log["places"])
        expect("위아래로 옮겨 보기", look("--move", str(next(i for i, p in enumerate(log["places"]) if abs(p["scale"] - 0.5) < 0.001) + 1)), True, "Saved")
        log = json.loads(spots.read_text(encoding="utf-8"))
        best = min(range(n, len(log["places"])), key=lambda i: abs((log["places"][i]["dy"] + 9) % 18 - 9))  # 한 줄(18도트)을 통째로 옮긴 높이는 같은 자리
        expect("까닭 없이 앉히기", frame(best + 1, "좋음"), False, "--why")
        expect("찾은 자리에 앉히기", frame(best + 1), True, "New canvas")
        st = json.loads(cv.read_text(encoding="utf-8"))
        out[0] += 1
        if st["framing"]["dy"] != 0 or st["framing"]["scale"] != 0.5:
            out[1].append(f"꼭 맞는 높이가 0인데 {st['framing']}")
        expect("규칙과 함께 눈 유형을 보여 줌", (True, tool("rules", "eyes").stdout), True, "왼눈: 보통으로 뜬 눈", "2번 속눈썹과 홍채 윗부분")
        expect("자리마다 보지 않고 눈", put("eyes", good), False, "E8", "eyeparts --file")
        expect("자리마다 보기", tool("eyeparts"), True, "차분하고 또렷한", "upper half", "eyeparts.png", "white:")
        expect("볼로 내려간 눈동자", put("eyes", {**good, "6": [], "7": [[72, "Vじｿ"], [182, "Vじｿ"]]}), False, "E3", "below")
        expect("꺼풀에서 뜬 속눈썹", put("eyes", {"4": good["5"], "5": [], "6": good["6"]}), False, "E2", "from the lid")
        done, text = put("eyes", {**good, "5": [[60, "jI斗劣ミ"], [174, "xfぞ㍉"]]}, "--break", "E2=>다른 일을 하는 글자를 넣어 보는 시험")
        expect("고른 일과 다른 글자, 꺼풀에서 뜬 한 글자를 알림", (done, text), True, "[EYE TYPE]", "job 3", "[EYE GLYPH] R05", "`ぞ` (right)")
        done, text = put("eyes", good)
        expect("맞는 자리에 맞는 눈", (done and "[EYE TYPE]" not in text and "[EYE GLYPH]" not in text, text), True)
        expect("자리를 등록하지 않고 끝내기", tool("done", "eyes"), False, "register")
        tool("face", "--eye-l", "60,111,6", "--eye-r", "170,221,6")
        tool("rules", "jaw"), tool("pick", "jaw", "chin=2=>시험용으로 고른 모양", "left=none=>시험용 조각", "right=none=>시험용 조각")
        jaw = {"10": [[126, "＞＜"]]}
        expect("눈을 끝내기 전에 턱", put("jaw", jaw), False, "comes after `eyes`")
        expect("그림을 보게 함", tool("done", "eyes"), True, "Look at", "iris floor")
        say = [f"E{i}=R5 jI斗劣ミ => 꺼풀 위에 놓이고 크게 벌어진 데가 없음" for i in (4, 5)]
        expect("눈 끝내기", tool("done", "eyes", *[w for v in say for w in ("--answer", v)]), True, "finished")
        expect("검수받기 전에 턱", put("jaw", jaw), False, "nobody else has looked")
        run("canvas", "export", "--file", str(cv), "--out-aa", str(Path(td) / "눈.txt"))
        expect("확인표에 눈 유형", (True, (Path(td) / "눈.check.md").read_text(encoding="utf-8")), True, "E8", "왼눈: 보통으로 뜬 눈", "분위기: 차분하고")
        ok = [v.replace("=R5", "=ok R5") for v in say]
        tool("review", "eyes", "--by", "시험")
        expect("눈 돌려보내기", tool("review", "eyes", "--by", "시험", *[w for v in [ok[0].replace("=ok", "=fix")] + ok[1:] for w in ("--verdict", v)]), True, "E4 fix")
        expect("돌려보낸 눈으로 턱", put("jaw", jaw), False, "sent back")
        twice = {**json.loads(cv.read_text(encoding="utf-8")), "eyes": None}
        old = [{**r, "sha": "앞 모양"} for r in twice["reviews"]["eyes"]] * 2
        expect("한 번 보고 고친 눈은 다시 보임", (not T.looked_at({**twice, "reviews": {"eyes": old[:1]}}, "eyes"), ""), True)
        expect("두 번 보고 고친 눈은 턱을 엶", (T.looked_at({**twice, "reviews": {"eyes": old}}, "eyes"), ""), True)
        expect("눈 통과", tool("review", "eyes", "--by", "시험", *[w for v in ok for w in ("--verdict", v)]), True, "E4 ok")
        expect("가려진 턱선을 읽지 않고 턱", put("jaw", jaw), False, "J10", "face --jaw")
        expect("볼 아래에서 시작한 턱선", tool("face", "--jaw", "80,9 90,9.5 110,10 140,10.5 | 200,9 190,9.5 170,10 140,10.5"), False, "Go on upwards")
        expect("눈 옆에서 턱끝까지 읽은 턱선", tool("face", "--jaw", "90,6h 95,7.3h 102,8.4 113,9.4 128,10.1 140,10.5 | 190,6h 185,7.3h 178,8.4 167,9.4 152,10.1 140,10.5"), True, "jawline.png")
        expect("통과한 뒤의 턱", put("jaw", jaw), True)
        expect("같은 빗금 두 줄로 턱끝에 들어간 볼", put("jaw", {"8": [[92, "＼"], [177, "／"]], "9": [[109, "＼"], [159, "／"]], **jaw}), False, "J11", "straight edges on both sides")
        fine = {"한 번 더 눕는 큰 볼 (186번)": {5: [[163, "＼"]], 6: [[181, "＼"], [346, "イ"]], 7: [[201, "＞"], [325, "＜"]], 8: [[237, "＞"]]},
                "곧장 닿는 왼볼 (323번)": {5: [[368, "＼"]], 6: [[386, "＼"], [457, "イ"]], 7: [[401, "＞─"]]}}
        for (name, rows), tip in zip(fine.items(), (260, 430)):
            expect(name, (not T.straight_cheeks(T.load_fonts()[0], rows), ""), True)
            state = {"jaw_line": {"left": [[tip, 8]]}, "owner": {str(r): [[x, g, "jaw"] for x, g in v] for r, v in rows.items()}}
            expect(name + "의 이음", ({(5, "left"), (6, "left")} <= T.jaw_joins(T.load_fonts()[0], state)[1], ""), True)
        expect("줄마다 더 눕는 볼", put("jaw", {"8": [[92, "∧"]], "9": [[106, "＼"]], **jaw}), True)

        # 한쪽 눈, 감은 눈: 자리 찾기 없이 앉힌 캔버스에서도 유형부터 적는다
        cv.unlink()
        run("frame", "--image", str(pic), "--scale", "0.5", "--cols", "280", "--rows", "14", "--out-dir", str(Path(td) / "틀2"), "--file", str(cv))
        tool("rules", "eyes")
        one, why = {"5": good["5"][:1], "6": good["6"][:1]}, ("--break", "E1=>한쪽 눈만 보임")
        expect("유형을 적지 않은 한쪽 눈", put("eyes", one, *why), False, "E8", "eyetype --file")
        tool("eyetype", "--box-l", "50,80,120,130")
        expect("휘는 쪽을 적지 않은 감은 눈", tool("eyetype", *mood, "--is-l", "open=closed corner=down => 편안히 감은 눈이라 가벼운 선이면 됨"), False, "bend is missing", "lash is missing")
        expect("감은 눈의 모양을 보여 줌", tool("eyetype", *mood, "--is-l", "open=closed corner=down bend=down lash=thin => 편안히 감은 눈이라 가벼운 선이면 됨"), True, "아래로 처진 선", "⌒^冖''＾｀｀")
        expect("감은 눈에 한자", put("eyes", one, *why), True, "look half open")
        expect("거꾸로 휜 감은 눈", put("eyes", {"5": [], "6": [[60, "/ｨ冖''ﾐix,,"]]}, *why, "--new", "/ｨ冖''ﾐix,,=>시험용"), True, "it bends up")
        done, text = put("eyes", {"6": [[60, "´^''冖''^｀"]]}, *why)
        expect("맞게 휜 감은 눈", (done and "[EYE TYPE]" not in text, text), True)
        tool("eyetype", "--is-l", eye)
        expect("유형을 고쳐 적은 한쪽 눈", (put("eyes", {"5": one["5"], "6": [[73, "Vじｿ"]]}, *why)[0], tool("rules", "eyes").stdout), True, "왼눈: 보통으로 뜬 눈")
        # 두 눈을 다 감으면 `eyespot`이 없으니 상자로 왼쪽과 오른쪽을 가른다. 묶어서 재면 거꾸로 휜 눈이 숨는다
        tool("eyetype", "--box-l", "50,80,120,130", "--box-r", "160,80,230,130")
        tool("eyetype", *mood, "--is-l", "open=closed corner=down bend=down lash=thin => 편안히 감은 눈이라 가벼운 선이면 됨", "--is-r", "open=closed corner=down bend=up lash=thin => 이쪽만 눈웃음이라 위로 볼록한 선")
        done, text = put("eyes", {"5": [], "6": [[60, "´^''冖''^｀"], [170, "´^''冖''^｀"]]}, *why)
        expect("한쪽만 거꾸로 휜 두 눈", (done and "closed eye (right): it bends down" in text and "(left)" not in text, text), True)
    for text, below, want in (("xf劣ミ", True, {2}), ("笊抒ミ", True, {3}), ("jI斗f‐-ミ", True, {1}), ("jI斗-ミ", True, {1}), ("芯㍉", False, {4}), ("叱辷辷匕", True, {4}), ("jI斗笊ミ", True, set())):
        out[0] += 1
        if T.eye_jobs(text, below) != want:
            out[1].append(f"{text}: {T.eye_jobs(text, below)}, {want}이어야 함")
    # 글자가 곧 홍채인 눈은 한 줄로 끝나도 잰다
    f_hk, two = T.load_fonts()[0], [{"lid": [(60.0, 90.0), (100.0, 90.0)], "iris": [(70.0, 95.0), (80.0, 106.0), (92.0, 95.0)]}, {"lid": [(170.0, 90.0), (210.0, 90.0)], "iris": [(180.0, 95.0), (190.0, 106.0), (202.0, 95.0)]}]
    strip = {5: [(66, "芯㍉"), (176, "芯㍉")]}
    for jobs, want in (((4, 4), 2), ((2, 2), 0), ((4, 2), 1)):
        out[0] += 1
        if sum(bool(q) for q in T.drawn_eyes(f_hk, strip, two, jobs)) != want:
            out[1].append(f"한 줄 눈, 고른 일 {jobs}: {T.drawn_eyes(f_hk, strip, two, jobs)}")
    return out


def test_one_row_eyes():
    """한 줄 눈: 한 글자가 다 맡는다고 답하게 하고, 글자마다 홍채를 원본 홍채 위에 놓고, 두 줄 눈의 말을 하지 않는가 (C56)"""
    out, f = [0, []], T.load_fonts()[0]

    def expect(name, ok, what=""):
        out[0] += 1
        if not ok:
            out[1].append(f"한 줄 눈, {name}: {what}")
    look = "open=half corner=up gaze=middle lean=round lash=thick under=dark iris=dark shine=none rows={} job={} => 작은 얼굴이라 한 글자가 다 맡는 눈"
    for rows, job, ok in ((1, 4, True), (1, 2, False), (2, 2, True), (2, 4, True)):
        try:
            T.read_type(look.format(rows, job))
            took = True
        except SystemExit:
            took = False
        expect(f"{rows}줄에 {job}번 일", took == ok, took)
    one, pairs = T.one_row(), T.known_pairs()
    for k in one["kanji"]:
        for g in k["glyphs"] + k["list"]:
            a, b, lid = T.iris_box(f, g)
            expect(f"{g}의 홍채", 8 <= b - a <= 15 and lid <= 8, (a, b, lid))
    for side in T.EYE_SIDES:
        for m in one["before"][side] + one["after"][side]:
            expect(f"표식 {m}", len(m) == 1 or all(y in pairs.get(x, ()) for x, y in zip(m, m[1:])), "다이어리에 없는 이음")
    # 꺼풀은 줄의 위쪽, 바닥은 14도트 언저리인 눈. 글자는 그 줄에 서고 홍채의 가운데가 맞는다
    eye = {"lid": [(60.0, 95.0), (100.0, 95.0)], "iris": [(74.0, 97.0), (82.0, 105.0), (90.0, 97.0)]}
    expect("눈이 놓이는 줄", (T.fit_eye(f, eye["lid"], eye["iris"], 0, 4, 1)["row"], T.fit_eye(f, eye["lid"], eye["iris"], 0, 4, 2)["row"]) == (5, 4), "한 줄이면 그 줄, 두 줄이면 윗줄부터")
    for r, x, g in T.one_row_parts(f, "left", eye)[1]:
        a, b, _ = T.iris_box(f, g)
        expect(f"{g}의 자리", r == 5 and abs(x + (a + b) / 2 - 82) <= 1, (r, x))
    other = {k: [(x + 110, y) for x, y in v] for k, v in eye.items()}
    q = T.drawn_eyes(f, {5: [(58, "弌"), (75, "芯"), (180, "f"), (185, "笏"), (201, "㍉")]}, [eye, other], (4, 4))
    expect("옆의 표식은 홍채로 재지 않음", all(q) and max(abs(v["side"]) for v in q) <= 2 and max(abs(v["floor"]) for v in q) <= 3, q)
    kinds = {s: T.read_type(look.format(1, 4)) for s in T.EYE_SIDES}
    with tempfile.TemporaryDirectory() as td:
        for rows, want in ((1, True), (2, False)):
            cv = Path(td) / f"{rows}.json"
            cv.write_text(json.dumps({"rows_count": 9, "width": 200, "row_items": {}, "eye_types": {s: {**k, "rows": str(rows)} for s, k in kinds.items()}}, ensure_ascii=False), encoding="utf-8")
            said = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "rules", "eyes", "--file", str(cv)], capture_output=True, encoding="utf-8")
            expect(f"{rows}줄 눈의 규칙", ("바닥이 닫힌 홍채" in said.stdout) == want and said.returncode == 0, said.stderr[-200:])
            expect(f"{rows}줄 눈의 규칙이 잘리지 않음", len(said.stdout) <= 29000 and len(said.stdout.encode()) <= 37000, len(said.stdout.encode()))
    return out


JAWS_ON_SOURCE = {  # 다이어리 세 얼굴을 원본에 얹고 읽은 턱선(도트, 줄)과 그 자리 글자. 도구가 작가의 턱을 막으면 기준이 틀린 것
    482: ("290,16.3 300,17.2 310,17.76 322.5,18.25 340,18.9 355,19.36 370,19.7 378.7,19.85 | 430,15.05 427,16.0 422,17.0 412,17.76 400,18.5 390,19.2 378.7,19.85",
          {17: [(293, "込､")], 18: [(317, ")>｡"), (405, "ｲ")], 19: [(346, "＞"), (376, "_／")]}),
    422: ("190,11.2 192.5,11.86 196,12.56 205,13.67 211,14.36 217.5,14.85 224,14.99 | 317.5,13.46 312,13.67 300,14.1 280,14.43 260,14.7 240,14.96 230,15.0 224,14.99",
          {13: [(189, "∧")], 14: [(195, "∧")]}),
    398: ("250,18.15 260,18.43 277.5,18.78 297.5,19.05 312.5,19.19 325,19.26 340,19.33 | 403.7,14.9 401,15.7 393.7,16.76 387.5,17.4 377.5,18.15 368.7,18.8 362.5,19.1 355,19.3 340,19.33",
          {16: [(393, "/")], 17: [(384, "/")], 18: [(240, "＞"), (375, "ｲ")]}),
    "작가가 고른 기운 턱": ("379.5,20.3h 384.2,20.69 392.7,21.53 399.7,22.26 405,22.67 412,22.97 421.3,23.22 436.8,23.59 446.9,23.82 460.6,24.1 471.6,24.39 475,24.43 | 529.7,19.69 530.2,20.23 526,21 521.2,21.67 515.8,22.09 505.6,22.8 497.9,23.32 490.3,23.82 484.3,24.15 479.2,24.34 475,24.43",
          {20: [(527, "|")], 21: [(381, "∧"), (519, "/")], 22: [(397, "＼"), (510, "/")], 23: [(411, ")>｡"), (500, "ｲ")], 24: [(440, "＞.　_／")]}),
}
TILTED_JAW = "249,15h 254,16h 265,17.1h 278,17.75h 289,18.1 300,18.55 312,18.9 325,19.2 335,19.4 342,19.48 | 400,13.6h 399,14.6h 396,15.6h 391,16.6 384,17.2 376,17.8 367,18.4 358,18.95 350,19.3 342,19.48"


def test_jaw_follows_source():
    """턱 글자가 그어 둔 원본의 턱선을 따라가는가 (J12). 잘 이어지기만 하는 볼은 막고, 작가의 턱은 막지 않는다"""
    out, font = [0, []], T.load_fonts()[0]
    def look(line, rows):
        sides = [[[float(n) for n in p.rstrip("h").split(",")] + [p.endswith("h")] for p in half.split()] for half in line.split("|")]
        return T.jaw_off_line(font, {"jaw_line": dict(zip(("left", "right"), sides)), "owner": {str(r): [[x, k, "jaw"] for x, k in v] for r, v in rows.items()}})
    cases = [(f"작가의 턱 {k}", *v, "") for k, v in JAWS_ON_SOURCE.items()] + [
        ("기운 볼에 가파른 빗금", TILTED_JAW, {17: [(378, "/")], 18: [(296, "＼"), (361, "／")], 19: [(317, "＞"), (344, "＜")]}, "R18 `＼` (left)"),
        ("턱끝이 줄 가운데인데 바닥에 놓은 턱끝", TILTED_JAW, {17: [(378, "/")], 18: [(287, ")>｡"), (361, "／")], 19: [(309, "＞"), (336, "_／")]}, "R19 `＞` (left) lies 4 dots outside"),
        ("선 위에 놓은 턱", TILTED_JAW, {17: [(378, "/")], 18: [(287, ")>｡"), (358, "／")], 19: [(321, "＞"), (342, "＜")]}, "")]
    for name, line, rows, want in cases:
        out[0] += 1
        got = look(line, rows)
        if (want not in got) if want else got:
            out[1].append(f"{name}: {got or '통과'}")
    # `＼__`와 `__／`는 한 덩어리: `[CHIN]`이 권하는 모양을 J12가 거절하지 않고, 밑줄 없는 `＼`는 그대로 막는가 (C54)
    for flat in (40, 44, 48):
        level = f"180,8 186,9 194,10 202,11 {202 + flat},12 {204 + flat},12.2 | 330,8 322,9 310,10 290,11 {218 + flat},12 {204 + flat},12.2"
        turned = " | ".join(" ".join(f"{1000 - float(p.split(',')[0]):g},{p.split(',')[1]}" for p in half.split()) for half in reversed(level.split("|")))
        for name, line, x, mark, ok in ((f"{flat}도트 누운 밑선의 `＼__`", level, 202, "＼__", True), (f"{flat}도트 누운 밑선의 `＼`", level, 202, "＼", False), (f"뒤집은 {flat}도트 밑선의 `__／`", turned, 772, "__／", True)):
            out[0] += 1
            if bool(look(line, {11: [(x, mark)]})) == ok:
                out[1].append(f"{name}: {look(line, {11: [(x, mark)]}) or '통과'}")
    # 턱선을 읽자마자 내놓는 글자: 작가가 고른 턱은 거의 다 들어 있고, 줄마다 몇 개뿐이며, 고른 턱끝도 놓인다 (C54)
    line, rows = JAWS_ON_SOURCE["작가가 고른 기운 턱"]
    sides = [[[float(n) for n in p.rstrip("h").split(",")] + [p.endswith("h")] for p in half.split()] for half in line.split("|")]
    state = {"jaw_line": dict(zip(("left", "right"), sides))}
    fits = {(q["row"], q["side"]): q["marks"] for q in T.jaw_fits(font, state)}
    kept = [(21, "left", "∧", 381), (22, "left", "＼", 397), (21, "right", "/", 519), (22, "right", "/", 510), (23, "right", "ｲ", 500)]
    out[0] += 3
    gone = [k for k in kept if not any(m["mark"] == k[2] and abs(m["x"] - k[3]) <= 6 for m in fits.get(k[:2], []))]
    if gone:
        out[1].append(f"작가가 둔 글자를 내놓지 않음: {gone}")
    if max(map(len, fits.values())) > 11 or any(m["mark"] == "＞" for m in fits[21, "left"]) or any(m["mark"] == "|" for m in fits[23, "right"]):
        out[1].append("선 위에 놓일 수 없는 글자까지 내놓음")
    if 5 not in T.chins_here(font, state) or "Draw ONE jaw" not in T.jaw_offer(font, state):
        out[1].append("그 턱선에 놓이는 턱끝을 말하지 않음")
    for name, right, want in (("거의 누운 밑선", [[400, 15, False], [360, 17.6, False], [345, 18, False], [300, 19, False], [286, 19.3, False]], True),
                              ("보통 턱", [[400, 15, False], [380, 17, False], [350, 18, False], [320, 19, False], [300, 19.6, False]], False)):  # C44
        out[0] += 1
        if bool(T.jaw_flat_side({"jaw_line": {"left": [[230, 17, False], [250, 18, False], [right[-1][0], right[-1][1], False]], "right": right}})) != want:
            out[1].append(f"{name}: 기운 턱을 잘못 읽음")
    return out


def test_small_jaw():
    """작은 얼굴의 턱 (C57): 볼이 갑자기 눕는 줄과 거기 설 글자를 말하고, 살짝 걸린 턱끝에도 글자를 내놓고, 한 줄 눈의 곧은 빗금뿐인 턱만 막는가"""
    out, f = [0, []], T.load_fonts()[0]

    def expect(name, ok, what=""):
        out[0] += 1
        if not ok:
            out[1].append(f"작은 턱, {name}: {what}")
    left, right = [(77, 6.2), (82, 7), (86, 7.8), (93, 8.3), (103, 8.7), (115, 9.05), (128, 9.18)], [(174, 5.6), (172, 6.6), (168, 7.5), (163, 8.1), (153, 8.5), (140, 8.95), (128, 9.18)]
    look = "open=half corner=up gaze=middle lean=round lash=thick under=dark iris=dark shine=none rows={} job=4 => 작은 얼굴이라 한 글자가 다 맡는 눈"
    def state(rows, down=0.0, jaw=None):
        return {"rows_count": 14, "width": 240, "row_items": {}, "eyes": ["72,112,6", "140,180,6"], "eye_types": {s: T.read_type(look.format(rows)) for s in T.EYE_SIDES},
                "jaw_line": {"left": [[x, y + down, False] for x, y in left], "right": [[x, y + down, False] for x, y in right]},
                "owner": {str(r): [[x, t, "jaw"] for x, t in v] for r, v in (jaw or {}).items()}}
    for deep in (0, 2, 3, 4, 6, 9, 14):  # 턱끝이 줄 안으로 들어온 도트
        st = state(1, 9 + (deep + .5) / 18 - 9.18)
        low, said = 9 if deep >= 3 else 8, T.jaw_offer(f, st)
        fits = {(q["row"], q["side"]): [m["mark"] for m in q["marks"]] for q in T.jaw_fits(f, st)}
        expect(f"{deep}도트 걸린 턱끝", fits.get((low, "left")) and fits.get((low, "right")), fits)
        expect(f"{deep}도트 걸린 턱끝의 말", ("lower than the source" in said) == (0 < deep < 7), said[-600:])
    said = T.jaw_offer(f, state(1))
    expect("볼이 눕는 줄", "left cheek: 6 dots in R07, 23 in R08" in said and "right cheek: 6 dots in R07" in said, said[-900:])
    far = state(2)
    far["eyes"] = ["72,112,3", "140,180,3"]
    expect("큰 얼굴에는 말하지 않음", "Small face" not in T.jaw_offer(f, far))
    bare = {7: [(82, "‘,"), (168, "/")], 8: [(88, "＼"), (157, "／")], 9: [(108, "＞"), (130, "＜")]}
    bent = {7: [(75, "∧"), (165, "/")], 8: [(83, "込､"), (152, "イ")], 9: [(112, "＞"), (129, "＜")]}
    for name, rows, jaw, stop in (("곧은 빗금뿐인 한 줄 눈의 턱", 1, bare, True), ("꺾인 글자가 있는 턱", 1, bent, False), ("두 줄 눈의 턱", 2, bare, False), ("머리에 가려 턱끝만 있는 턱", 1, {9: [(112, "＞＜")]}, False)):
        st = state(rows, jaw=jaw)
        fault = T.rule_fault(f, st, "jaw", {"kept": "tool", "check": "diamond"})
        expect(name, bool(fault) == stop, fault or "통과")
    st = state(1, jaw=bent)
    expect("꺾인 턱은 선에도 놓이고 이어짐", not T.jaw_off_line(f, st) and not T.jaw_joins(f, st)[0], (T.jaw_off_line(f, st), T.jaw_joins(f, st)[0]))
    small = T.steps()["parts"]["jaw"]["small"]
    for p in small["pieces"]:  # 작가의 조각은 이 규칙을 지키고, 이음은 표 안에 있다
        jaw = {r: [(T.str_width(f, s[:m.start()]), m.group()) for m in re.finditer("[^ 　]+", s)] for r, s in enumerate(p["rows"]) if r > p["rows"].index("")}
        st = state(1, jaw={r: v for r, v in jaw.items() if v})
        expect(f"다이어리 {p['work']}번", set("".join(p["rows"])) & T.JAW_BENT and not T.bare_cheeks(st, T.part_tokens(st, "jaw")), p["rows"])
    with tempfile.TemporaryDirectory() as td:
        for rows, st in ((1, state(1)), (2, far)):
            cv = Path(td) / f"{rows}.json"
            cv.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
            said = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "rules", "jaw", "--file", str(cv)], capture_output=True, encoding="utf-8")
            expect(f"{rows}줄 눈의 턱 규칙", (small["say"][:20] in said.stdout) == (rows == 1) and said.returncode == 0, said.stderr[-200:])
            expect(f"{rows}줄 눈의 턱 규칙이 잘리지 않음", len(said.stdout) <= 29000 and len(said.stdout.encode()) <= 37000, len(said.stdout.encode()))
    return out


def test_jaw_joins():
    """턱 글자가 위아래 글자와 이어지는가. 작가의 턱에는 할 말이 없고, 어긋난 글자 하나는 이름과 맞는 자리를 말한다. 규칙 글과 도구의 표는 같은 수"""
    out, font = [0, []], T.load_fonts()[0]
    def say(line, rows):
        sides = [[[float(n) for n in p.rstrip("h").split(",")] + [p.endswith("h")] for p in half.split()] for half in line.split("|")]
        return T.jaw_joins(font, {"jaw_line": dict(zip(("left", "right"), sides)), "owner": {str(r): [[x, k, "jaw"] for x, k in v] for r, v in rows.items()}})[0]
    line, rows = JAWS_ON_SOURCE["작가가 고른 기운 턱"]
    for name, got, want in [(f"작가의 턱 {k}", say(*v), 0) for k, v in JAWS_ON_SOURCE.items()] + [
            ("`イ` 하나가 어긋난 턱", say(line, {**rows, 23: [(411, ")>｡"), (488, "イ")]}), 1)]:
        out[0] += 1
        if len(got) != want or want and "`ｲ` x=499..501" not in got[-1]:
            out[1].append(f"{name}: {got or '말이 없음'}")
    text = (T.SKILL_DIR / "references" / "rules-by-part.md").read_text(encoding="utf-8").partition("턱 글자 이음 자리")[2].partition("`[JOIN]`")[0]
    told = {(m[1], b, int(n)) for m in re.finditer(r"`([^`]+)` → ((?:`[^`]+` `[+-]\d+`(?:, )?)+)", text) for b, n in re.findall(r"`([^`]+)` `([+-]\d+)`", m[2])}
    know = {(a, b, w[0]) for t in T.JAW_JOINS.values() for (a, b), w in t.items()}
    out[0] += 1
    if not told or told - know:
        out[1].append(f"규칙 글의 이음 자리가 도구와 다름: {told - know or '못 읽음'}")
    return out


def test_hair_steps():
    """머리의 막는 규칙과 고르는 칸이 하나씩 제대로 걸리는가"""
    with tempfile.TemporaryDirectory() as td:
        _, tool, put, expect, out = steps_bench(td)
        def head(change=(), base=()):  # 세로 세 줄에 정수리, 가르마, 두 끝
            rows = {r: {110: "|", 126: "|", 280: "|"} for r in range(1, 11)} if not base else dict(base)
            for r, more in {0: {140: "''\"~~\"''"}, 2: {160: "八"}, 3: {152: "／", 177: "＼"}, 10: {280: "人"}, 11: {102: "八"}, **dict(change)}.items():
                rows[r] = {x: t for x, t in {**rows.get(r, {}), **more}.items() if t}
            return {str(r): [[x, t] for x, t in sorted(v.items())] for r, v in rows.items()}
        tool("face", "--eye-l", "95,143,12", "--eye-r", "200,246,12")  # 앞머리 끝은 눈 가까운 줄에서만 셈
        tool("rules", "hair")
        expect("모양을 고르지 않은 머리", put("hair", head()), False, "choose the forms first")
        tool("pick", "hair", "crown=1=>시험용으로 고른 모양", "part=1=>시험용으로 고른 모양", "bangs=1=>시험용으로 고른 모양", "side=2=>시험용으로 고른 모양", "long=none=>짧은 머리", "flow=none=>곧은 머리")
        expect("고른 대로 그린 머리", put("hair", head()), True)
        for name, change, want in [("뭉툭한 끝", {11: {102: "八", 140: "{_／"}}, "H1"), ("한 줄만 튀어나온 선", {6: {110: "", 113: "|"}}, "H2"),
                                   ("흐린 선만 길게", {r: {300 + 6 * r: "‘,"} for r in range(2, 13)}, "H4"),
                                   ("정수리가 열림", {0: {140: "／"}}, "H5"), ("가르마가 막힘", {3: {152: "／"}}, "H6"),
                                   ("앞머리 끝이 눈에서 멂", {11: {102: "|"}, 5: {110: "|", 140: "八"}}, "H7"), ("八 하나로 두 자리", {11: {102: "|"}}, "H7"), ("옆머리 끝이 빠짐", {10: {280: "|"}}, "H8"),
                                   ("앞머리 끝을 옆머리에서 셈", {11: {102: "|", 320: "八"}}, "H7"), ("옆머리 끝을 앞머리에서 셈", {10: {280: "|", 200: "人"}}, "H8"),
                                   ("흐린 선이 많은 머리", {r: {320 + 6 * (r % 3): "‘,", 350 + 6 * (r % 3): "‘,"} for r in range(1, 8)}, "H15"),
                                   ("나란한 점줄", {r: {330 + 6 * (r % 2): "‘,", 352 + 6 * (r % 2): "‘,", 400: "|", 416: "|", 432: "|", 448: "|", 464: "|", 480: "|", 496: "|", 512: "|", 528: "|"} for r in range(1, 5)}, "side by side"),
                                   ("뭉텅이 세로획", {r: {330 + 16 * i: "|" for i in range(8)} for r in range(1, 8)}, "H22"), ("나란한 사선 울타리", {r: {400 + 40 * i - 8 * r: "/" for i in range(4)} for r in range(1, 9)}, "H22"),
                                   ("`＞`로 꺾은 머릿선", {5: {126: "＞"}}, "H18"), ("반각 `<`로 꺾은 머릿선", {5: {126: "<"}}, "H18"),
                                   ("기운 선에 던진 `ノ`", {r: {400 - 18 * r: "／ノ" if r % 2 else "／"} for r in range(1, 8)}, "H19")]:
            expect(name, put("hair", head(change)), False, want)
        out[0] += 1
        if [T.bare_angles(s) for s in ("_､＜⌒", "⌒＞", "＜⌒|", "＜_/", "/ ＞")] != ["", "", "", "＜", "＞"]:
            out[1].append("넓은 곡선 묶음과 홀로 선 `＞` `＜`를 가르지 못함")
        chop = {r: {110 + 7 * (r % 2): "|/"[r % 2], 280 - 7 * (r % 2): "|/"[r % 2]} for r in range(1, 11)}
        expect("닫은 끝이 모자란 머리", put("hair", head({11: {102: "|"}, 2: {160: "八"}, 10: {280: "|"}})), False, "H13")
        out[0] += 5  # 볼 위로 넘어온 끝: 붓(`＿彡`)과 그릇(`乂__ノ`)은 막고, 한 점에서 만나면 통과
        f, eyes = T.load_fonts()[0], {"le": (95, 143), "re": (200, 246), "row": 5}
        point = {6: [[90, "＼"]], 7: [[107, "＼_"]], 8: [[102, "￣￣"]], 9: [[215, "＿_／"]]}
        if [len(T.blunt_cheeks(f, eyes, k)) for k in ({7: [[107, "＼＿彡"]]}, {7: [[215, "乂__ノ"]], 8: [[207, "乂__ノ"]]}, {7: [[20, "＿彡"]]}, point)] != [1, 2, 0, 0]:
            out[1].append("볼 위의 뭉툭한 끝을 가려내지 못함")
        if T.sharp_points(f, point) != 1:
            out[1].append("한 점에서 만난 끝을 세지 못함")
        rule = next(r for r in T.steps()["parts"]["hair"]["rules"] if r["id"] == "H21")
        if [bool(T.rule_fault(f, {"rows_count": 12, "eyes": ["95,143,5", "200,246,5"], "row_items": {str(r): v for r, v in k.items()}, "owner": {str(r): [[x, s, "hair"] for x, s in v] for r, v in k.items()}}, "hair", rule)) for k in ({7: [[107, "＼＿彡"]]}, point)] != [True, False]:
            out[1].append("H21이 `＿彡`를 막지 못하거나 뾰족한 끝을 막음")
        faces = json.loads((T.SKILL_DIR / "resources" / "diary_faces.json").read_text(encoding="utf-8"))["faces"]
        off = sum(len(b) > 1 or any(s == "left" and "彡" in c for _, _, c, s in b) for b in (T.blunt_cheeks(f, {"le": q["le"], "re": q["re"], "row": 20}, {r["dr"] + 20: [c[:2] for c in r["cl"]] for r in q["rows"]}) for q in faces))
        if off > 3:
            out[1].append(f"작가의 얼굴 {len(faces)}개 가운데 {off}개를 H21이 막음")
        expect("흐름을 고르고 안 그린 머리", (tool("pick", "hair", "crown=1=>시험용으로 고른 모양", "part=1=>시험용으로 고른 모양", "bangs=1=>시험용으로 고른 모양", "side=2=>시험용으로 고른 모양", "long=none=>짧은 머리", "flow=2=>시험용으로 고른 모양"), put("hair", head()))[1], False, "H14")
        expect("고른 흐름을 그린 머리", put("hair", head({12: {330: "_､ ''｀"}, 13: {296: "_､ ''｀"}})), True)
        tool("pick", "hair", "crown=1=>시험용으로 고른 모양", "part=1=>시험용으로 고른 모양", "bangs=1=>시험용으로 고른 모양", "side=2=>시험용으로 고른 모양", "long=none=>짧은 머리", "flow=none=>곧은 머리")
        expect("토막 난 머리", put("hair", head(base=chop)), False, "H3")
        tool("rules", "ornament")
        expect("머리를 끝내기 전에 장식", put("ornament", {"1": [[300, "＜"]]}), False, "comes after `hair`")
    with tempfile.TemporaryDirectory() as td:
        _, tool, put, expect, more = steps_bench(td, {"skipped": {p: "시험용" for p in ("eyes", "jaw", "hair", "bust", "hands")}, "row_items": {"3": [[200, "|"]]}, "owner": {"3": [[200, "|", "body"]]}})
        tool("rules", "ornament")
        expect("`＜`로 꺾은 리본 바깥선", put("ornament:bow", {"3": [[100, "＜"]]}), False, "turns an outline")
        expect("안쪽에 놓인 `＜`", put("ornament:bow", {"3": [[100, "／"], [150, "＜"]]}), True)
        out[0] += more[0]
        out[1] += more[1]
    return out


def test_line_places():
    """원본 선과 다른 쪽으로 가는 머리 획을 찾아 묻고, 답하기 전에는 머리를 끝내지 않는가"""
    bad, n = [], 0
    with tempfile.TemporaryDirectory() as td:
        def source(*segments):
            im = Image.new("RGB", (900, 14 * 36), "white")
            for (x0, y0), (x1, y1) in segments:
                ImageDraw.Draw(im).line((x0 * 2, y0 * 2, x1 * 2, y1 * 2), fill=0, width=3)
            im.save(Path(td) / "lineart.png")
            return str(Path(td) / "lineart.png")
        f = T.load_fonts()[0]
        def places(rows, *segments):
            return T.line_places(f, {"rows_count": 14, "lineart": source(*segments), "row_items": {str(r): v for r, v in rows.items()}, "owner": {str(r): [[*i, "hair"] for i in v] for r, v in rows.items()}})
        upright, slant = ((101, 0), (101, 252)), ((140, 0), (14, 126))
        for name, got, want in (("선을 따라간 세로획", places({r: [[100, "|"]] for r in range(1, 6)}, upright), []),
                                ("세로선 위의 `＼`", places({3: [[93, "＼"]]}, upright), ["＼"]),
                                ("기운 선 위의 `|`", places({3: [[76, "|"]]}, slant), ["|"]),
                                ("기운 선을 따라간 `／`", places({3: [[70, "／"]]}, slant), []),
                                ("원본에 선이 없는 자리", places({3: [[300, "＼"]]}, upright), []),
                                ("던진 `)`는 각도와 상관없이", places({r: [[100 - 18 * r, "／)" if r == 3 else "／"]] for r in range(1, 6)}, slant), [")"]),
                                ("선화가 없는 캔버스", T.line_places(f, {"rows_count": 14, "row_items": {"3": [[93, "＼"]]}, "owner": {"3": [[93, "＼", "hair"]]}}), [])):
            n += 1
            if [q["ch"] for q in got] != want:
                bad.append(f"{name}: {[(q['row'], q['ch'], round(q['off'])) for q in got]} ({want} 이어야 함)")
        two = [{"row": 1, "ch": ")"}, {"row": 2, "ch": "("}]
        good = ["1=right edge, 8 dots to the left => kept in one column with the row above", "2=left edge, goes straight down => the lock turns under the bow here"]
        for name, given, ok in (("다 답함", good, True), ("하나 빠짐", good[:1], False), ("한 마디로 때움", [good[0], "2=edge => fine"], False), ("같은 말 두 번", [good[0], "2" + good[0][1:]], False)):
            n += 1
            try:
                T.line_answers(given, two)
                passed = True
            except SystemExit:
                passed = False
            if passed != ok:
                bad.append(f"{name}: {'통과함' if passed else '막힘'}")
        cv, tool, put, expect, more = steps_bench(td, {"skipped": {"jaw": "시험용", "eyes": "시험용"}, "lineart": source(((272, 90), (292, 108)))})
        tool("rules", "hair")
        why = "=>시험용으로 고른 모양"
        tool("pick", "hair", *(p + why for p in ("crown=1", "part=1", "bangs=1", "side=2", "long=none", "flow=none")))
        rows = {r: {110: "|", 126: "|", 280: "|"} for r in range(1, 11)}
        for r, extra in {0: {140: "''\"~~\"''"}, 2: {160: "八"}, 3: {152: "／", 177: "＼"}, 10: {280: "人"}, 11: {102: "八"}}.items():
            rows[r] = {**rows.get(r, {}), **extra}
        expect("선화가 있는 머리", put("hair", {str(r): [[x, t] for x, t in sorted(v.items())] for r, v in rows.items()}), True)
        ids = [r["id"] for r in T.steps()["parts"]["hair"]["rules"] if r["kept"] == "answer"]
        said = [a for i in ids for a in ("--answer", f"{i}=R05 | => the edge runs straight down here")]
        expect("다른 쪽으로 가는 획을 보여 줌", tool("done", "hair"), True, "--line '1=", "R05 x=280 |", "+")
        expect("답 없이 끝내기", tool("done", "hair", *said), False, "place 1")
        expect("답하고 끝내기", tool("done", "hair", *said, "--line", "1=side lock, 20 dots to the right => straightened over ten rows"), True, "is finished")
        report = tool("report")
        expect("확인표에 남음", (True, report.stdout), True, "방향이 다른 획 1곳", "straightened over ten rows")
    return n + more[0], bad + more[1]


def test_bust_steps():
    """가슴선의 막는 규칙과 고르는 칸이 하나씩 제대로 걸리는가"""
    with tempfile.TemporaryDirectory() as td:
        _, tool, put, expect, out = steps_bench(td)
        tool("face", "--eye-l", "97,143,1", "--eye-r", "200,247,1")
        tool("rules", "bust")
        tool("pick", "bust", "top=1=>시험용으로 고른 모양", "side=1=>시험용으로 고른 모양", "under=1=>시험용으로 고른 모양")
        dome, under = "''\"ﾟ~￣~ﾟ\"''", "⌒〕Iｯ｡,,_ __,,.､vヽ`"
        bust = {"7": [[100, dome]], "8": [[84, "／"], [206, "√"]], "9": [[80, "/"], [204, ":|"]], "10": [[80, "|"], [204, ":|"]], "11": [[82, "八"], [200, "/:"]], "12": [[94, under]]}
        for name, change, want in [("평평한 바닥", {"12": [[94, "＼＿＿＿＿"]]}, "B1"), ("뒤집힌 곡선", {"11": [[82, "八"], [180, "､丶｀"]]}, "B2"),
                                   ("허공의 〕I", {"11": [[60, "〕Iｯ｡"], [200, "/:"]]}, "B3"), ("급히 꺾인 옆선", {"11": [[80, "＼"], [200, "/:"]]}, "B5"),
                                   ("계단", {str(r): [[60 + 9 * r, "_ -￣"]] for r in (8, 9, 10)}, "B4"), ("고른 밑선이 빠짐", {"12": [[94, "＼_ノ"]]}, "B8")]:
            expect(name, put("bust", {**bust, **change}), False, want)
        expect("고른 대로 그린 가슴선", put("bust", bust), True)
    return out


def test_change():
    """본 안을 이름으로 저장하고, 저장할 때마다 전후 비교판을 남기고, 몸에서 `|`가 `/`로 바로 꺾이면 알리는가"""
    bad, n, f = [], 0, T.load_fonts()[0]
    up, down = [[[100, "|"]]] * 5, lambda x: [[[x - 8 * i, "/"]] for i in range(5)]
    for name, rows, want in (("바로 꺾임", up + down(92), [(5, 92, 5)]), ("八로 돌림", up + [[[94, "八"]]] + down(86), []), ("짧은 선", up[:2] + down(92), []), ("다른 선", up + down(60), [])):
        n += 1
        lines, _ = T.assemble_canvas_rows(f, T.load_fonts()[1], {"rows_count": len(rows), "row_items": {str(i): r for i, r in enumerate(rows)}, "clean_zones": {}})
        got = T.hard_turns(f, lines)
        if len(got) != len(want) or any(abs(a[1] - b[1]) > 1 or (a[0], a[2]) != (b[0], b[2]) for a, b in zip(got, want)):
            bad.append(f"{name}: {got} ({want} 이어야 함)")
    with tempfile.TemporaryDirectory() as td:
        im = Image.new("RGB", (900, 14 * 36), "white")
        d = ImageDraw.Draw(im)
        bow = lambda x0, x1, y, sag: [(2 * x, 2 * (y + sag * (1 - ((2 * x - x0 - x1) / (x1 - x0)) ** 2))) for x in range(x0, x1 + 1)]
        for line in (bow(90, 170, 3 * 18 + 3, 8), bow(190, 270, 5 * 18 + 8, -6), bow(290, 370, 7 * 18 + 2, 0)):
            d.line(line, fill=0, width=3)
        im.save(Path(td) / "lineart.png")
        for piece, want in (("_,,..､､､､､､..,,_", [(5, "head")]), ("-‐━‐-", [])):
            n += 1
            low = {"5": [[200 if len(piece) > 9 else 206, piece, "body"]]}
            got = T.flat_curves(f, {"rows_count": 14, "lineart": str(Path(td) / "lineart.png"), "owner": low, "row_items": {r: [i[:2] for i in v] for r, v in low.items()}}, "body")
            if [(q["row"], q["kind"]) for q in got] != want:
                bad.append(f"호의 높이 {piece}: {[(q['row'], q['kind'], q['low']) for q in got]} ({want} 이어야 함)")
        rows = {"3": [[98, "￣￣￣￣", "body"]], "5": [[198, "＿＿＿＿", "body"]], "7": [[298, "￣￣￣￣", "body"]]}
        got = T.flat_curves(f, {"rows_count": 14, "lineart": str(Path(td) / "lineart.png"), "owner": rows, "row_items": {r: [i[:2] for i in v] for r, v in rows.items()}}, "body")
        n += 1
        if [(q["row"], q["kind"]) for q in got] != [(3, "hangs"), (5, "head")]:
            bad.append(f"휜 선 위의 평평한 획: {[(q['row'], q['kind'], q['sag']) for q in got]} (3행은 처짐, 5행은 솟음, 7행은 평평함)")
    for kind, pieces in T.ARCHES.items():
        for piece, width in pieces:
            n += 1
            if T.str_width(f, piece) != width or f"`{piece}`" not in T.RULES_DOC.read_text(encoding="utf-8"):
                bad.append(f"{kind} {piece}: 폭 {T.str_width(f, piece)} (적힌 값 {width}) 또는 스킬 본문에 없음")
    for lap, up in ((26, False), (12, True), (-1, False)):
        n += 2
        blank = lambda n: next("　" * i + " " * ((n - 11 * i) // 5) for i in range(5) if (n - 11 * i) % 5 == 0)
        rise, fall = ((blank(100) + band, blank(152 - lap) + band) for band in ("_ -=ﾆ￣", "￣ﾆ=- _"))
        for name, ls in (("오르는", [rise[1], rise[0]]), ("내려가는", list(fall))):
            if (not T.laps_report(f, ls)) != up:
                bad.append(f"{name} 띠가 {lap}도트 겹침: {T.laps_report(f, ls)}")
    for step, piece in ((-96, "＿＿_ -=ﾆ￣￣"), (-50, "_ -=ﾆ￣"), (70, "￣￣ﾆ=- _")):
        n += 1
        if f": {piece} (" not in T.slope_words(step) or any(T.str_width(f, t) != w for t, w in T.LONG_BANDS[-1 if step < 0 else 1]):
            bad.append(f"한 줄에 {step}도트 가는 선: {T.slope_words(step)}")
    for step, want in ((-4, True), (-8, False), (4, False)):
        n += 1
        if ("in turns" in T.slope_words(step)) != want:
            bad.append(f"줄마다 {step}도트에서 옅은 선: {T.slope_words(step)}")
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, more = steps_bench(td, {"skipped": {p: "시험용" for p in ("eyes", "jaw", "hair")}})
        tool("rules", "body")
        expect("처음 그림", put("body", {str(r): [[100, "|"]] for r in range(3, 8)}, "--early", "시험"), True, ".change.png")
        was, pj = cv.read_bytes(), Path(td) / "안.json"
        pj.write_text(json.dumps({"a": {str(r): [[120, "|"]] for r in range(3, 8)}, "b": {str(r): [[140, "|"]] for r in range(3, 8)}}, ensure_ascii=False), encoding="utf-8")
        save = lambda *more: tool("canvas", "set", "--part", "body", "--patch-json", str(pj), "--early", "시험", *more)
        expect("이름 없이 저장", save(), False, "a, b")
        expect("없는 이름", save("--take", "c"), False, "a, b")
        expect("그대로 있음", (cv.read_bytes() == was, ""), True)
        expect("이름으로 저장", save("--take", "b"), True, "source, before, now")
        expect("본 안이 저장됨", (json.loads(cv.read_text(encoding="utf-8"))["row_items"]["4"] == [[140, "|"]], cv.read_text(encoding="utf-8")), True)
        expect("전 판이 남음", (cv.with_suffix(".before.json").read_bytes() == was and cv.with_suffix(".change.png").exists(), ""), True)
    return n + more[0], bad + more[1]


def test_tone_notices():
    """톤을 넣다가 드러난 다섯 가지 (2026-12-25): 밀린 획, 톤까지 센 길이, 톤 검수를 부르는 안내, 뭉친 나머지 점, 1도트 겹침의 되풀이. 그리고 톤 사이에 묻힌 긴 점선"""
    f, g = T.load_fonts()
    out = [0, []]

    def same(name, got, want):
        out[0] += 1
        if got != want:
            out[1].append(f"{name}: {got!r}")

    def canvas(rows, **more):  # 줄 -> [자리, 글자, 부위]
        own = {str(r): [list(o) for o in v] for r, v in rows.items()}
        return {"rows_count": max(map(int, own)) + 1, "owner": own, "row_items": {r: [o[:2] for o in v] for r, v in own.items()}, "clean_zones": {}, "locked_zones": {}, "pure_lineart_stage": True} | more

    draw = lambda st: T.assemble_canvas_rows(f, g, st)[0]
    # 1. 한 획을 더하자 손대지 않은 두 획이 2도트 밀림 (표시한 자리의 1도트 왼쪽에서 1도트 오른쪽으로)
    row = [[38, "／", "hair"], [88, "／", "hair"], [115, "/", "hair"]]
    was, now = canvas({0: row}), canvas({0: [*row, [148, "／", "hair"]]})
    same("밀린 획", [q[:4] for q in T.strokes_slid(f, was["owner"], draw(was), now, draw(now))], [(0, "／", 87, 89), (0, "/", 114, 116)])
    same("그대로인 줄", T.strokes_slid(f, was["owner"], draw(was), was, draw(was), 1), [])
    same("승인한 줄이 없는 옛 캔버스", T.since_then(f, now | {"approved_ink": was["owner"]}, draw(now)), [])
    same("승인한 그림과 견줌", len(T.since_then(f, now | {"approved_ink": was["owner"], "approved_lines": draw(was)}, draw(now))), 2)
    # 5. `fill`이 일부러 비키게 한 1도트는 톤 단계에서 말하지 않는다. 2도트, 선끼리, 고정한 획은 말한다
    for name, rows, more, want in (("톤에 비킨 1도트", [[40, "|", "body"], [44, "::::::", "tone:coat"], [61, "/", "body"]], {"pure_lineart_stage": False}, 0), ("선화 단계", [[40, "|", "body"], [44, "::::::", "tone:coat"], [61, "/", "body"]], {}, 1),
                                   ("2도트", [[36, "/", "body"], [44, ":::::::", "tone:coat"], [62, "/", "body"]], {"pure_lineart_stage": False}, 1), ("선과 선", [[40, "￣￣", "body"], [71, "/", "body"]], {"pure_lineart_stage": False}, 1),
                                   ("고정한 획", [[36, "/", "body"], [44, "::::::", "tone:coat"], [61, "/", "jaw"]], {"pure_lineart_stage": False, "locked_pins": {"0": [[36, "/", 36, "/"], [61, "/", 61, "/"]]}}, 1)):
        same(f"겹침 알림, {name}", len(T.assemble_canvas_rows(f, g, canvas({0: rows}, **more))[1]), want)
    # 4. 나머지 점이 오른쪽 끝에 뭉치는 폭
    same("뭉친 끝", [w for w in range(12, 80) if T.clots(T.tone_fill(w, ".: .:"))], [w for w in range(12, 80) if re.search(r"\.: .*[.:]{4,}$", T.tone_fill(w, ".: .:"))])
    same("뭉친 끝의 보기", [T.clots(T.tone_fill(w, ".: .:")) for w in (36, 37, 44)], [False, True, False])
    # 6. 촘촘한 톤 사이의 긴 점선
    band = lambda mark, n, r0=0: {r: [[40 + 6 * r, ":::::", "tone:coat"], [56 + 6 * r, mark, "body"], [56 + 6 * r + T.str_width(f, mark) + 1, ":::::", "tone:coat"]] for r in range(r0, n)}
    for name, rows, want in (("여섯 줄의 점선", band("‘,", 6), 1), ("네 줄은 작가도 씀", band("‘,", 4), 0), ("진한 획", band("/∧", 6), 0), ("가운데 줄만 옆이 빔", band("‘,", 6) | {2: [[68, "‘,", "body"]]}, 1)):
        same(name, len(T.sunk_lines(f, canvas(rows))), want)
    # 7. 읽은 지 오래된 규칙은 한 번에 다 말한다
    told = T.rules_shut({}, "body", "c.json")
    same("규칙 둘을 한 번에", ("rules line --file" in told, "rules body --file" in told, T.rules_shut({}, "tone", "c.json").count("Run:")), (True, True, 1))
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        # 2. 톤은 원본의 선을 따라 그린 길이가 아니다
        art = T.Image.new("RGB", (600, 14 * T.LINE_HEIGHT * 2), "white")
        T.ImageDraw.Draw(art).line((200, 72, 200, 396), fill="black", width=4)
        art.save(d / "lineart.png")
        rows = {str(r): [[60, "|", "body"], [140, "|", "body"]] for r in range(2, 11)}
        cv, tool, put, expect, more = steps_bench(td, {"lineart": "lineart.png", "skipped": {p: "시험용" for p in ("eyes", "jaw", "mouth", "hair", "ornament", "body", "bust", "hands")},
                                                       "owner": rows, "row_items": {r: [o[:2] for o in v] for r, v in rows.items()}})
        T.CANVAS_DIR = d
        toned = json.loads(cv.read_text(encoding="utf-8"))
        for r in rows:
            toned["owner"][r].append([64, ":" * 25, "tone:coat"]), toned["row_items"][r].append([64, ":" * 25])
        same("톤은 따라 그린 길이가 아님", [round(T.left_out(f, g, st)[1], 2) for st in (json.loads(cv.read_text(encoding="utf-8")), toned)], [0.0, 0.0])
        # 1, 3. 도구에서: 승인한 줄이 남고, 톤을 다시 손대도 검수를 부르지 않는다
        tool("rules", "tone"), tool("pick", "tone", "coat=.: .:=>시험용 옅은 천", "face=blank=>시험용 얼굴은 비움")
        expect("승인받고 톤", put("tone:coat", {"4": [[64, ".: .: .: .: ."]]}, "--approved", "시험용 승인"), True)
        same("승인한 줄이 남음", json.loads(cv.read_text(encoding="utf-8")).get("approved_lines", [])[:3], draw(canvas({int(r): v for r, v in rows.items()}))[:3])
        told = tool("steps").stdout
        same("톤의 다음 할 일", ("-> done tone" in told, "review tone" in told), (True, False))
    return [out[0] + more[0], out[1] + more[1]]


def test_left_out():
    """원본에 있는데 긋지 않은 긴 선을 짚고, 까닭을 받고, 확인표와 `skip`이 그것을 보는가"""
    with tempfile.TemporaryDirectory() as td:
        im = T.Image.new("RGB", (600, 504), (245, 235, 225))
        d = T.ImageDraw.Draw(im)
        for line in ((120, 60, 120, 440), (300, 60, 300, 300), (420, 100, 560, 400)):  # 한 도트가 두 점: x 60, 150, 210~280
            d.line(line, fill=(90, 60, 50), width=4)
        im.save(Path(td) / "color.png")
        T.Image.new("RGB", im.size, "white").save(Path(td) / "lineart.png")
        cv, tool, put, expect, out = steps_bench(td, {"image": "color.png", "lineart": "lineart.png", "skipped": dict.fromkeys(("jaw", "eyes", "hair"), "시험용")})
        tool("rules", "body")
        expect("선 하나만 그은 몸", put("body", {str(r): [[58, "|"]] for r in range(1, 13)}, "--early", "시험"), True)
        expect("긋지 않은 선 둘", tool("left"), True, "2 stretches", "strand \"150,", "strand \"21", ".left.png")
        expect("확인표에 남음", (True, tool("report").stdout), True, "긴 선 2곳을 긋지도")
        expect("짧은 까닭", tool("left", "--leave", "1=>배경이라"), False, "reason the user can check")
        expect("번호로 뺀 선", tool("left", "--leave", "1=>뒤에 있는 기둥이라 긋지 않음"), True, "1 stretches")
        expect("지난 목록의 번호", tool("left", "--leave", "5=>뒤에 있는 기둥이라 긋지 않음"), False, "neither a number")
        expect("가까운 부위로 고르기", tool("left", "--part", "hair"), True, "0 stretches")
        expect("자리째로 뺀 선", tool("left", "--leave", "0..13:140..300=>배경의 무늬라 긋지 않음"), True, "0 stretches")
        expect("뺀 까닭이 확인표에", (True, tool("report").stdout), True, "일부러 뺀 곳: 뒤에 있는 기둥이라")
        expect("자리를 안 댄 건너뛰기", tool("skip", "bust", "--why", "가려서 안 보임"), False, "--at")
        expect("처음에는 원본의 선부터", tool("skip", "bust", "--why", "가려서 안 보임", "--at", "3..12:130..200"), False, "has 1 line(s) there", "side of the body")
        expect("보고 나서 건너뛰기", tool("skip", "bust", "--why", "가려서 안 보임", "--at", "3..12:130..200"), True, "counts as absent")
    return out


def test_trial_faults():
    """처음부터 그려 본 그림에서 드러난 결함(2026-12-25): 홍채 가장자리 목록, 머리로 세던 옷 선, 저장을 지나가던 글자, 한꺼번에 쓰는 명령, 변형 파일의 꼴"""
    f, _ = T.load_fonts()
    # 실제 그림 셋의 홍채(도트): 오른쪽 아래로 기운 것, 작고 곧은 것, 꺼풀이 오른끝에서 떨어지는 것
    lean = [(452, 233), (456, 242), (461, 247), (466, 248), (471, 247), (475, 243), (475, 238)]
    small = [(531, 229), (532, 236), (535, 242), (541, 243), (547, 242), (551, 238), (554, 230)]
    n, bad = 0, []
    for name, iris, side, first, want in (("기운 홍채의 왼쪽", lean, "L", [], "V乂"), ("기운 홍채의 오른쪽", lean, "R", ["沁", "心"], "沁心リ"), ("작은 홍채의 왼쪽", small, "L", [], "V"), ("작은 홍채의 오른쪽", small, "R", [], "ｿノ")):
        row = {"row": 13, "y": (0 if iris is lean else 1, min(17, max(y for _, y in iris) - 13 * 18 - 1))}
        got, more = T.iris_offers(f, iris, row, side, first)
        n += 1
        if len(got) != 6 or not set(want) <= set(got) or got[:len(first)] != first or more < 1:
            bad.append(f"{name}: {' '.join(got)} (+{more}), 있어야 할 것 {want}")
    for g, v in T.IRIS_EDGES.items():
        n += 1
        if len(v) != 6 or not T.is_cp932_and_crossfont_safe(f, T.load_fonts()[1], g):
            bad.append(f"홍채 글자 {g}: 칸 수나 폭이 다름")
    # 금발 옆에 붉은 옷: 두 머리 획 사이의 금빛 선만 머리의 선이다
    with tempfile.TemporaryDirectory() as td:
        im = T.Image.new("RGB", (600, 504), "white")
        d = T.ImageDraw.Draw(im)
        d.rectangle((80, 0, 260, 504), fill=(240, 215, 120))
        d.rectangle((262, 0, 460, 504), fill=(150, 40, 50))
        for x, colour in ((80, (120, 90, 30)), (170, (150, 115, 40)), (260, (120, 90, 30)), (300, (70, 10, 20))):
            d.line((x, 40, x, 460), fill=colour, width=4)
        im.save(Path(td) / "color.png")
        T.Image.new("RGB", im.size, "white").save(Path(td) / "lineart.png")
        cv, tool, put, expect, out = steps_bench(td, {"image": "color.png", "lineart": "lineart.png", "skipped": dict.fromkeys(("jaw", "eyes", "mouth", "bust", "hands"), "시험용"),
                                                      "owner": {str(r): [[38, "|", "hair"], [128, "|", "hair"]] for r in range(1, 13)}, "row_items": {str(r): [[38, "|"], [128, "|"]] for r in range(1, 13)}})
        expect("머리의 빈 곳은 가운데 가닥 하나", tool("left", "--part", "hair"), True, "1 stretches", 'strand "8')
        expect("옷의 두 선은 부위 없이 남음", tool("left"), True, "3 stretches", 'none   strand "227,', 'none   strand "150,')
        expect("나중 부위로 넘기기", tool("left", "--leave", "1=>body", "--leave", "0..13:140..160=>body"), True, "1 stretches")
        expect("넘긴 선은 아직 안 그은 선", (True, tool("report").stdout), True, "긴 선 3곳")
        tool("rules", "body")
        expect("몸의 선 하나만 그림", put("body", {str(r): [[148, "|"]] for r in range(1, 13)}, "--early", "시험"), True)
        expect("그 부위를 그리면 다시 물음", tool("left"), True, "2 stretches")
        expect("이미 그린 부위로는 못 넘김", tool("left", "--leave", "1=>body"), False, "drawn already")
        pj = Path(td) / "안.json"
        for name, tries in (("줄만 든 파일", {"9": [[60, "|"]]}), ("rows로 감싼 변형 스물", {f"안{i}": {"rows": {"9": [[70 + i, "|"]]}} for i in range(20)})):
            pj.write_text(json.dumps(tries, ensure_ascii=False), encoding="utf-8")
            expect(name + " 보기", tool("canvas", "zoom", "--rows", "8,10", "--x", "40,140", "--try", str(pj), "--out", str(Path(td) / "z.png")), True, "Saved", *(["z_2.png"] if len(tries) > 1 else []))
        # 번진 색 그림과 또렷한 선화: 알림은 넘겨받은 선화를 잰다
        art = T.Image.new("RGB", (400, 400), "white")
        for x in range(20, 390, 30):
            T.ImageDraw.Draw(art).line((x, 10, x + 8, 390), fill="black", width=2)
        art.save(Path(td) / "선.png")
        art.filter(T.ImageFilter.GaussianBlur(5)).save(Path(td) / "번짐.png")
        for name, more, soft in (("선화 없이", (), True), ("선화를 넘기고", ("--lineart", str(Path(td) / "선.png")), False)):
            r = subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "frame", "--image", str(Path(td) / "번짐.png"), "--scale", ".5", "--out-dir", str(Path(td) / name), *more], capture_output=True, encoding="utf-8")
            expect(f"번진 그림을 {name} 앉히기", (("[SOFT]" in r.stdout) == soft and r.returncode == 0, r.stdout + r.stderr), True)
        n, bad = n + out[0], bad + out[1]
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": dict.fromkeys(("jaw", "eyes", "mouth", "hair", "bust", "body"), "시험용")})
        tool("rules", "ornament")
        expect("작품에 없는 글자", put("ornament", {"3": [[30, "∠"]]}), False, "none of 309", "∠")
        expect("까닭을 댄 글자", put("ornament", {"3": [[30, "∠"]]}, "--new", "∠=>꽃잎 끝이 다른 글자로는 뭉개짐"), True)
        expect("이음만 적으라고 알림", put("ornament", {"5": [[30, "_､-‐￣ニつ"]]}), False, "--new 'ニつ=>reason'")
        expect("이음만 적은 까닭", put("ornament", {"5": [[30, "_､-‐￣ニつ"]]}, "--new", "ニつ=>옆으로 누운 둥근 끝"), True)
        r = put("ornament", {"7": [[30, "尖"], [46, "ﾐ"]]})
        expect("따로 저장한 두 글자가 만난 이음", r, True, "[NEW] R07", "尖ﾐ")
        pj = Path(td) / "안.json"
        for name, text, more, words in (("줄만 든 파일", {"9": [[60, "|"]]}, (), "[9]"), ("rows로 감싼 변형", {"a": {"rows": {"9": [[70, "|"]]}}}, ("--take", "a"), "[9]")):
            pj.write_text(json.dumps(text, ensure_ascii=False), encoding="utf-8")
            expect(name + " 저장", tool("canvas", "set", "--part", "ornament", "--patch-json", str(pj), *more), True, words)
        tool("rules", "hands")
        tool("pick", "hands", "tip=ニ⊃=>옆으로 누운 손가락")
        expect("나란한 두 선은 톤이 아님", put("hands", {"11": [[60, "ニニ"], [84, "ニ"], [97, "⊃"]]}, "--early", "시험"), True)
        expect("다른 부위에서는 톤", put("ornament", {"12": [[60, "ニニニ"]]}), False, "still line-art")
        # 두 명령이 함께 쓰면 하나씩 기다린다
        parts, both = ("one", "two", "three", "four"), []
        for i, p in enumerate(parts):
            (Path(td) / f"{p}.json").write_text(json.dumps({"rows": {"1": [[20 + 30 * i, "|"]]}}), encoding="utf-8")
        with ThreadPoolExecutor(4) as pool:
            both = list(pool.map(lambda p: tool("canvas", "set", "--part", f"ornament:{p}", "--patch-json", str(Path(td) / f"{p}.json")), parts))
        kept = {o[2] for o in json.loads(cv.read_text(encoding="utf-8"))["owner"]["1"]}
        expect("함께 저장한 네 층이 모두 남음", (all(r.returncode == 0 for r in both) and len(kept) == 4, f"{kept} {[r.stderr[-80:] for r in both]}"), True)
        expect("잠금 파일을 남기지 않음", (not list(Path(td).glob("*.lock")), ""), True)
        n, bad = n + out[0], bad + out[1]
    lock = Path(tempfile.gettempdir()) / f"aa_turn_{os.getpid()}.json.lock"
    lock.write_text("", encoding="utf-8")
    try:
        with T.canvas_turn(str(lock)[:-5], wait=.3):
            bad.append("다른 명령이 쓰는 캔버스를 같이 씀")
    except SystemExit:
        pass
    os.utime(lock, (0, 0))
    with T.canvas_turn(str(lock)[:-5], wait=1):  # 멈춘 명령이 남긴 것
        pass
    form = T.picked_form("hair", "part", {"new": "／￣ヽ", "why": "시험"})
    for text, want in (("／ .￣ヽ", True), ("／￣.ヽ", True), ("／　￣ヽ", False), ("／ヽ", False)):
        n += 1
        if bool(T.form_places({3: text}, form["match"])) != want:
            bad.append(f"고른 모양 {text!r}: {'못 찾음' if want else '없는데 찾음'}")
    joints, said = ["　＼　　＼　　＼", "　　　|　　　|　　　|"], io.StringIO()
    with contextlib.redirect_stdout(said):
        T.print_one_dot(f, joints, [0, 1])
    n += 3
    if said.getvalue().count("[JOIN]") > 1:
        bad.append(f"같은 짝의 이음을 한 줄로 묶지 않음: {said.getvalue()}")
    return n, bad


def test_slopes():
    """묶음의 걸음이 자료, 문서의 표, 선 긋기에서 같고, 제 걸음이 아닌 되풀이(계단)를 어느 부위에서나 막는가"""
    f, m = T.load_fonts()
    data, bad, n = T.slope_groups(), [], 0
    for tok, (near, far, works, again, longest) in data.items():
        n += 1
        if near * far < 0 or not works >= again >= 1 or longest < 2:
            bad.append(f"{tok}: 자료가 이상함 {data[tok]}")
    for tok in {t for t in T.STRAND_STROKES + T.FLOW_LEFT + T.FLOW_RIGHT if t in data}:
        n += 1
        step = {**T.STROKE_NEXT, **T.STROKE_PLAN, **T.flow_steps(f)}[tok, tok][0]
        if not min(data[tok][:2]) - 2 <= step <= max(data[tok][:2]) + 2:
            bad.append(f"{tok}: 선 긋기는 {step:+}, 다이어리는 {data[tok][:2]}")
    table = T.RULES_DOC.read_text(encoding="utf-8").split("### Which Group For Which Slope")[1].split("### Where The Next Stroke Goes")[0]
    for lo, hi, left, right in re.findall(r"^\| `(\d+)–(\d+)` \| (.+?) \| (.+?) \|$", table.replace("\\|", "¦"), re.M):
        for side, cell in ((-1, left), (1, right)):
            for tok in [a or b for a, b in re.findall(r"`` (.+?) ``|`([^`]+)`", cell)]:
                if int(hi) <= 2:
                    continue
                n += 1
                near, far = sorted(side * d for d in data.get(tok, (0, 0))[:2])
                if tok not in data or far < int(lo) or near > int(hi):
                    bad.append(f"기울기 표의 {tok}: {lo}~{hi}도트 줄에 있으나 다이어리는 {near}~{far}")

    def chain(tok, step, rows=4, x=300):
        return T.assemble_canvas_rows(f, m, {"rows_count": rows, "row_items": {str(r): [[x + r * step, tok]] for r in range(rows)}})[0]
    for tok, step, rows, want in (("_／", -21, 4, 1), ("_／", -21, 2, 0), ("_-￣", -28, 3, 1), ("_-￣", -16, 6, 0), ("￣￣-_", 42, 3, 1), ("￣-_", 15, 6, 0), ("_ -=ﾆ￣", -40, 5, 0),
                                  ("_ -=ﾆ￣", -22, 4, 1), ("￣ﾆ=- _", 41, 4, 0), ("｀`～､、", 41, 4, 0), ("､丶｀", -35, 4, 0), ("／", -18, 6, 0), ("|", 0, 6, 0)):
        n += 1
        got = T.stairs_report(f, chain(tok, step, rows))
        if len(got) != want:
            bad.append(f"{tok} {step:+}도트 {rows}줄: 계단 {got} ({want}곳이어야 함)")
    def falls(*toks, x=200):  # 앞 조각이 끝난 자리에서 다음 줄이 이어지는 선
        items = {}
        for r, tok in enumerate(toks):
            items[str(r)], x = [[x, tok]], x + T.str_width(f, tok) + 1
        return T.knees_report(f, T.assemble_canvas_rows(f, m, {"rows_count": len(toks), "row_items": items})[0])
    for toks, want in ((("￣＼", "＼", "＼", "＼"), 0), (("＼", "＼", "￣＼", "￣＼", "￣＼"), 3), (("＼", "￣＼", "￣＼", "＼"), 2), (("￣＼", "＼", "＼", "￣＼"), 2),
                       (("＼", "＼", "＼", "｀`～､、", "｀`～､、"), 0)):
        n += 1
        got = falls(*toks)
        if [hit[2] for hit in got] != [want] * bool(want):
            bad.append(f"{' '.join(toks)}: 꺾임 {got} ({want}번이어야 함)")
    for slope, want, no in ((-28, "_､ ''｀", "_-￣"), (42, "￣ﾆ=- _", "￣-_"), (-16, "_-￣", "､丶｀"), (6, "V/", "＼")):
        n += 1
        fit = [t for t, _ in T.groups_for(slope)]
        if want not in fit or no in fit:
            bad.append(f"한 줄에 {slope:+}도트: {fit}")
    def mixed(*blocks):  # 한 선을 덩이로: (글자, 줄 수, 한 줄에 가는 도트)
        items, r, x = {}, 0, 200
        for tok, rows, step in blocks:
            for _ in range(rows):
                items[str(r)] = [[x, tok]]
                r, x = r + 1, x + step
        return T.assemble_canvas_rows(f, m, {"rows_count": r, "row_items": items})[0]
    for name, blocks, want in (("섰다 누웠다 두 번", (("|", 6, 0), ("/", 3, -8), ("|", 3, 0), ("/", 5, -8)), 1), ("한 번 꺾음", (("/", 5, -8), ("|", 6, 0)), 0),
                               ("누웠다 서고 다시 누움", (("/", 3, -8), ("|", 4, 0), ("/", 3, -8)), 0),
                               ("한 줄짜리가 낀 다섯 덩이", (("V/", 3, 6), ("|", 3, 0), ("‘,", 1, 6), ("|", 4, 0), ("‘,", 2, 6)), 1), ("짙은 선이 한 번 서고 다시 기욺", (("V/", 4, 6), ("|", 4, 0), ("V/", 5, 6)), 0), ("끝까지 √", (("√", 10, -4),), 0)):
        n += 1
        got = T.tread_report(f, mixed(*blocks))
        if len(got) != want:
            bad.append(f"{name}: {got} ({want}곳이어야 함)")
    for step in (-6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 8, 12):  # 선 긋기가 스스로 계단을 권하지 않는가
        n += 1
        plan = T.plan_strand(f, [(300, 0), (300 + 14 * step, 14)])
        if T.tread_of(plan) or len(plan) != 14 or max(abs(x - 300 - r * step) for r, x, _ in plan) > 30:
            bad.append(f"한 줄에 {step:+}도트 가는 선의 계획: {' '.join(t for _, _, t in plan)}")
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, more = steps_bench(td, {"skipped": dict.fromkeys(("jaw", "eyes", "hair"), "시험용")})
        expect("몸의 규칙에도 번호가 있음", tool("rules", "body"), True, "L1 [", "L5 [", "제 걸음")
        shin = {str(r): [[x, t]] for r, (x, t) in enumerate([(200, "|")] * 3 + [(191, "/"), (183, "/"), (175, "/")] + [(176, "|")] * 3 + [(167, "/"), (159, "/"), (151, "/")])}
        expect("섰다 누웠다 하는 정강이", put("body", shin), False, "L5", "reads as stairs")
        stairs = {str(r): [[300 - 21 * i, "_／"]] for i, r in enumerate(range(2, 7))}
        expect("몸에 놓은 계단", put("body", stairs), False, "L1", "_／", "goes -21 dots a row", "_ -￣")
        expect("제 걸음으로 그은 몸", put("body", {str(r): [[300 - 16 * i, "_-￣"]] for i, r in enumerate(range(2, 7))}), True)
        lapel = {str(r): [[x, t]] for r, (x, t) in enumerate([(200, "＼"), (217, "￣＼"), (250, "￣＼"), (283, "￣＼")])}
        expect("한 선에 세 번 꺾인 ￣＼", put("body", lapel), False, "L1", "goes flat and steep 3 times", "Look at the source line again")
        expect("까닭을 대고 놓은 계단", put("body", stairs, "--break", "L1=>정말 계단인 물건"), True)
        expect("기울기부터 말하는 선 긋기", tool("strand", "300,2 90,7", "--part", "body"), True, "-42 dots a row over 5 rows", "_ -=ﾆ￣ (band)")
        expect("짙은 바깥선", tool("strand", "100,2 148,10", "--part", "body", "--dark"), True, "V/@")
        tail = {r: v for r, v in shin.items() if int(r) < 6}  # 위 절반은 머리의 선: 몸의 선은 한 번만 꺾임
        cv.write_text(json.dumps({**json.loads(cv.read_text(encoding="utf-8")), "row_items": tail, "owner": {r: [[x, t, "hair"] for x, t in v] for r, v in tail.items()}, "seal": None}, ensure_ascii=False).replace('"seal": null', '"봉인 없음": 1'), encoding="utf-8")
        expect("머리끝에서 이어 시작한 몸의 선", put("body", {r: v for r, v in shin.items() if r not in tail}), True)
    for name, spec in json.loads(LOCAL.read_text(encoding="utf-8")).items() if LOCAL.exists() else ():
        works = load_works(spec)
        n, off = n + 1, sum(bool(T.stairs_report(f, w)) for w in works)
        if off > .1 * len(works):
            bad.append(f"{name}: 작가 작품 {len(works)}점 가운데 {off}점을 계단이라고 함")
        n, off = n + 1, sum(len(k) > T.KNEE_LINES or any(hit[2] > 2 for hit in k) for k in (T.knees_report(f, w) for w in works))
        if off > .1 * len(works):
            bad.append(f"{name}: 작가 작품 {len(works)}점 가운데 {off}점을 ￣＼로 쌓은 계단이라고 막음")
        n, off = n + 1, sum(bool(T.tread_report(f, w)) for w in works)
        if off > .1 * len(works):
            bad.append(f"{name}: 작가 작품 {len(works)}점 가운데 {off}점을 섰다 누웠다 한다고 함")
    return n + more[0], bad + more[1]


def test_told_once():
    """여러 부위에 걸리는 대목은 캔버스마다 한 번만 찍고, 표시를 돌려주지 않았거나 다시 읽을 때와 --full에는 다 찍는가"""
    with tempfile.TemporaryDirectory() as td:
        cv = steps_bench(td)[0]
        ask = lambda part, *more: subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "rules", part, "--file", str(cv), *more], capture_output=True, encoding="utf-8").stdout
        marks = lambda out: " ".join(re.findall(r"read mark \d+ of \d+: (\w+)", out))
        size = "draw what is there; leaving things out now reads as missing"
        first, unread = ask("jaw"), ask("mouth")
        ask("mouth", "--marks", marks(unread))
        second, full = ask("jaw"), ask("jaw", "--full")
        ask("jaw", "--marks", marks(full))
        again = ask("jaw")
        checks = (("처음에는 다", size in first and "**Blanks**" in first), ("고르게 긋는 규칙은 부위마다 다시", all("Even steps" in t for t in (first, unread, second, again))), ("표시를 안 돌려주면 안 읽은 것", size in unread), ("두 번째 부위는 제목만", size not in second and "read with `mouth`" in second and "**Blanks**" not in second),
                  ("제 규칙은 그대로", "lies flatter in every row" in second), ("--full은 다", size in full and "**Blanks**" in full), ("같은 부위를 다시 물으면 다", size in again))
    return len(checks), [name for name, ok in checks if not ok]


def test_read_marks():
    """출력을 버리거나 잘라 읽으면 부위가 열리지 않고, 읽음 표시를 모두 돌려줘야 열리는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용", "jaw": "시험용", "hair": "시험용"}})
        stroke = {"3": [[30, "＼"]]}

        def run(*a):
            return subprocess.run([sys.executable, "-X", "utf8", str(TOOL), *a, "--file", str(cv)], capture_output=True, encoding="utf-8")

        def marks(text):
            return re.findall(r"\[read mark \d+ of \d+: ([a-z]+)\]", text)

        shut = put("ornament", stroke)
        expect("공통 장을 읽기 전", shut, False, "rules line")
        read_rules(run, "rules", "line")
        expect("띄우지 않고 표시부터", run("rules", "ornament", "--marks", "tulan bemor"), False, "were not printed")
        first = run("rules", "ornament")  # 출력을 버린 것과 같다
        said = marks(first.stdout)
        expect("띄우기만 하고 그리기", put("ornament", stroke), False, "read marks", "--marks")
        plain = "\n".join(ln for ln in first.stdout.rstrip().splitlines()[:-1] if not ln.startswith("[read mark"))  # 표시와 끝의 안내를 뺀 글
        for name, ok in (("표시가 셋 넘게 흩어짐", len(said) >= 4 and len(said) == -(-len(plain) // T.READ_STRETCH)), ("마지막 표시는 글의 맨 끝", first.stdout.rstrip().splitlines()[-2].startswith(f"[read mark {len(said)} of")),
                         ("캔버스에 낱말이 없음", not any(m in cv.read_text(encoding="utf-8") for m in said)), ("규칙은 그대로", "\n".join(ln for ln in first.stdout.splitlines() if not ln.startswith("[read mark"))[:9000] in subprocess.run(
                             [sys.executable, "-X", "utf8", str(TOOL), "rules", "ornament"], capture_output=True, encoding="utf-8").stdout),
                         ("캔버스 없이 띄우면 표시 없음", not marks(subprocess.run([sys.executable, "-X", "utf8", str(TOOL), "rules", "hands"], capture_output=True, encoding="utf-8").stdout))):
            out[0] += 1
            if not ok:
                out[1].append(name)
        expect("뒤가 잘린 글의 표시", run("rules", "ornament", "--marks", " ".join(said[:-1])), False, f"read mark {len(said)} of {len(said)} is missing")
        expect("앞이 잘린 글의 표시", run("rules", "ornament", "--marks", " ".join(said[2:])), False, "read mark 1, 2 of")
        again = marks(run("rules", "ornament").stdout)
        expect("두 번에서 섞은 표시", run("rules", "ornament", "--marks", " ".join(said[:2] + again[2:])), False, "come from one print")
        keep = cv.read_bytes()
        expect("다시 띄워도 앞에서 읽은 것은 읽은 것", run("rules", "ornament", "--marks", " ".join(said)), True, "may be drawn")
        cv.write_bytes(keep)
        expect("모두 돌려준 표시", run("rules", "ornament", "--marks", " ".join(again)), True, "may be drawn")
        expect("읽고 그리기", put("ornament", stroke), True)
        expect("다른 부위는 아직", put("ear", {"5": [[30, "＼"]]}), False, "were not read")
    return out


def test_hand_steps():
    """손의 규칙 F1~F5: 맞닿은 손가락 사이의 흐린 선, 열린 손끝, 나란한 V, 1도트, 고른 손끝. 고치기 전의 손은 막히고 작가가 나아졌다고 한 손은 지나가는가"""
    # 여우 귀 그림의 왼손을 위로 40줄, 왼쪽으로 290도트 옮긴 것
    old = {"3": [[80, "_,.-‐''￣"], [129, "｀`～､"]], "4": [[48, "_,.-‐''"], [98, "-‐''￣￣"], [159, "＼"]], "5": [[14, "_,.-‐''"], [114, "-‐''￣￣"], [170, "＼"]],
           "6": [[129, "-‐''￣"], [167, "＼__〉"]], "7": [[106, ",.-‐''￣￣"], [166, "＼"], [182, "＼"]], "8": [[56, "__,,.. -‐''"], [182, "￣"]]}
    new = {"3": [[80, "_,.-‐''￣"], [129, "￣-_"]], "4": [[48, "_,.-‐''"], [118, "￣￣＼"]], "5": [[14, "_,.-‐''"], [119, "￣￣￣＼"]],
           "6": [[135, "￣￣＼__〉"]], "7": [[106, ",.-‐''￣￣"], [166, "＼_〉"]], "8": [[56, "__,,.. -‐''"]]}
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {p: "시험용" for p in ("eyes", "jaw", "mouth", "hair", "ornament", "body", "bust")}})
        expect("손 규칙 띄우기", tool("rules", "hands"), True, "F1 [", "F7 [", "Touching fingers share one solid line")
        expect("손끝을 고르지 않은 손", put("hands", new), False, "choose the forms first")
        expect("손끝 고르기", tool("pick", "hands", "tip=1=>손가락이 오른쪽 아래로 뻗음"), True, "＼__〉")
        expect("흐리게 시작하는 손가락 사이", put("hands", old), False, "F1", "R05", "R06")
        for name, change, want in (("열린 손끝", {"9": [[60, "/"], [80, "r"]]}, "F2"), ("나란한 V 둘", {"9": [[60, "V/"], [80, "V/"]], "10": [[66, "V/"], [86, "V/"]]}, "F3"),
                                   ("튀어나온 한 줄", {str(r): [[60 + 3 * (r == 11), "|"]] for r in range(9, 14)}, "F4"), ("고른 손끝이 빠짐", {"6": [[135, "￣￣＼"]], "7": [[106, ",.-‐''￣￣"], [166, "＼"]]}, "F5")):
            expect(name, put("hands", {**new, **change}), False, want)
        expect("고친 손과 닫힌 ┌r, 홑줄 V", put("hands", {**new, "9": [[60, "┌r"]], "10": [[66, "V/"]], "11": [[72, "V/"]]}), True)
        expect("비운 줄", put("hands", {"9": [], "10": [], "11": []}), True)
        T.Image.new("RGB", (300, 252), "white").save(Path(td) / "선화.png")
        with_art = {k: v for k, v in json.loads(cv.read_text(encoding="utf-8")).items() if k != "seal"} | {"lineart": "선화.png"}
        f, m = T.load_fonts()
        im = T.Image.new("L", (300, 252), 255)
        for r, line in enumerate(T.assemble_canvas_rows(f, m, with_art)[0]):
            T.ImageDraw.Draw(im).text((0, r * 18 + 1), line, fill=0, font=f)
        im.save(Path(td) / "선화.png")
        cv.write_text(json.dumps(with_art, ensure_ascii=False), encoding="utf-8")
        expect("끝내기 전에 원본과의 거리", tool("done", "hands"), True, "100% within 3 dots", "F6=", "F7=")
        say = {"F6": "R5 ￣￣￣＼ => 손가락 사이에 선이 하나씩이고 손등 쪽은 열려 있음", "F7": "R6 ￣￣＼__〉 => 폭과 기울기가 원본 선 위에 있음"}
        expect("하나만 답하기", tool("done", "hands", "--answer", f"F6={say['F6']}"), False, "F7")
        expect("손 끝내기", tool("done", "hands", *(w for i, v in say.items() for w in ("--answer", f"{i}={v}"))), True, "finished")
        tool("review", "hands", "--by", "시험")
        expect("손 검수", tool("review", "hands", "--by", "시험", *(w for i, v in say.items() for w in ("--verdict", f"{i}=ok {v}"))), True, "F6 ok")
        expect("손까지 본 확인표", tool("report"), True, "확인표: 통과 (손만)", "## 손")
    return out


def test_same_answers():
    """고친 뒤에 `done --same`이 모양이 남은 답만 이어 쓰는가. 옆 물건을 묻는 물음(D1)에는 옆 글자로, `l`로 바뀐 획은 `|`로도 답하는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용", "jaw": "시험용", "hair": "시험용"}})
        tool("rules", "line")
        tool("rules", "ornament")
        tool("rules", "body")
        put("ornament:pin", {"4": [[30, "|"], [58, "|"]], "5": [[30, "|＿_|"]]})
        put("body:strap", {"4": [[90, "|"]], "5": [[90, "|"]]})
        tool("done", "ornament")
        said = ("--answer", "D1=R4 | | | => 핀의 오른쪽 옆선과 끈이 가장 가까움", "--answer", "D2=R5 |＿_| => 핀의 아랫변이 두 옆선에 닿음")
        expect("옆 글자로 답함", tool("done", "ornament", *said, "--seen", WORD), True, "finished")
        put("ornament:pin", {"4": [[30, "|"], [59, "|"]], "5": [[30, "|＿_|"]]})
        expect("고친 뒤에는 새 그림부터", tool("done", "ornament", "--same", "--seen", WORD), True, "NOT taken", "--same")
        expect("모양이 남은 답은 이어 씀", tool("done", "ornament", "--same", "--seen", WORD), True, "finished")
        put("ornament:pin", {"5": [[30, "|＿＿|"]]})
        tool("done", "ornament")
        expect("모양이 없어진 답은 새로", tool("done", "ornament", "--same", "--seen", WORD), False, "D2", "not in its row any more")
        expect("하나만 새로 답함", tool("done", "ornament", "--same", "--answer", "D2=R5 |＿＿| => 아랫변이 두 옆선에 닿음", "--seen", WORD), True, "finished")
        kept = json.loads(cv.read_text(encoding="utf-8"))["done"]["ornament"]["answers"]
        expect("두 답이 남음", ([kept[k]["shape"] for k in ("D1", "D2")] == ["| | |", "|＿＿|"], str(kept)), True)
    return out


def test_seal():
    """도구 밖에서 고친 캔버스를 알아채고, 까닭을 남기면 답과 검수를 비운 채 다시 쓰는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"skipped": {"eyes": "시험용", "jaw": "시험용", "hair": "시험용"}})
        expect("봉인이 없는 옛 캔버스", tool("rules", "ornament"), True)
        expect("도구로 그리기", put("ornament", {"3": [[30, "＼"]]}), True)
        good = cv.read_text(encoding="utf-8")
        cv.write_text(json.dumps({**{k: v for k, v in json.loads(good).items() if k != "seal"}, "kind": "machine"}, ensure_ascii=False), encoding="utf-8")
        expect("로봇 캔버스", tool("steps"), False, "aa-mecha", "mecha_tool.py")
        cv.write_text(good, encoding="utf-8")
        state = json.loads(good)
        cv.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        expect("띄어쓰기만 다른 같은 캔버스", tool("steps"), True)
        for name, change in (("글자를 손으로 고침", {"row_items": {"3": [[31, "＼"]]}}), ("검수를 손으로 적음", {"reviews": {"jaw": [{"sha": "0", "by": "나", "verdicts": {}}]}})):
            cv.write_text(json.dumps({**state, **change}, ensure_ascii=False), encoding="utf-8")
            expect(name, tool("steps"), False, "changed outside this tool", "adopt")
            expect(name + " 뒤에 그리기", put("ornament", {"3": [[40, "＼"]]}), False, "changed outside this tool")
        expect("까닭 없이 받아들이기", tool("canvas", "adopt", "--why", "음"), False)
        expect("까닭을 남기고 받아들이기", tool("canvas", "adopt", "--why", "시험으로 고침"), True)
        expect("확인표에 남음", tool("report"), False, "손으로 고친 적이 있음: 시험으로 고침")
        out[0] += 1
        if json.loads(cv.read_text(encoding="utf-8")).get("reviews"):
            out[1].append("손으로 적은 검수가 남아 있음")
        cv.write_text(good, encoding="utf-8")
        expect("좋은 판을 되돌려 놓기", tool("steps"), True)
    return out


def test_plugin():
    """플러그인 파일이 서로 맞고, 훅이 손수정과 말없이 끝내기만 막는가"""
    bad, n = [], 0
    claude, market, agy, hooks = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in
                                  (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".antigravity-plugin/plugin.json", "hooks/hooks.json"))
    for name, ok in (("이름", claude["name"] == agy["name"] == market["plugins"][0]["name"]), ("버전", claude["version"] == agy["version"]),
                     ("출처", market["plugins"][0]["source"] == "./"), ("줄바꿈", b"\r" not in (ROOT / "hooks" / "run.sh").read_bytes())):
        n += 1
        if not ok:
            bad.append(f"{name}이 서로 다름")
    for h in [h for groups in hooks["hooks"].values() for g in groups for h in g["hooks"]]:
        for p in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", h["command"]):
            n += 1
            if not (ROOT / p).exists():
                bad.append(f"훅이 없는 파일을 부름: {p}")

    def guard(event):
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "hooks" / "guard.py")], input=json.dumps(event, ensure_ascii=False), capture_output=True, encoding="utf-8")
        return r.stdout.strip() if r.returncode == 0 else "훅이 멈춤: " + r.stderr[-200:]

    with tempfile.TemporaryDirectory() as td:
        canvas, other, log = Path(td) / "그림.json", Path(td) / "p.json", Path(td) / "t.jsonl"
        text = json.dumps({"rows_count": 3, "row_items": {}}, indent=2)
        canvas.write_text(text, encoding="utf-8")
        other.write_text('{"rows": {}}', encoding="utf-8")
        for name, where, content, want in (("캔버스 고치기", str(canvas), None, True), ("상대 경로", canvas.name, None, True), ("새 캔버스를 손으로 쓰기", str(Path(td) / "n.json"), text, True),
                                           ("패치 쓰기", str(other), '{"rows": {}}', False), ("없는 파일", str(Path(td) / "m.json"), "{}", False), ("다른 파일", str(Path(td) / "a.py"), text, False),
                                           ("로봇 캔버스", str(Path(td) / "r.json"), json.dumps({"kind": "machine", **json.loads(text)}), "mecha_tool.py"), ("사람 캔버스", str(canvas), None, "aa_tool.py")):
            n += 1
            got = guard({"hook_event_name": "PreToolUse", "cwd": td, "tool_name": "Write", "tool_input": {"file_path": where, **({"content": content} if content else {})}})
            if ('"deny"' in got) != bool(want) or got.startswith("훅이 멈춤") or isinstance(want, str) and f"through {want} of the skill" not in got:
                bad.append(f"{name}: {got or '지나감'}")

        def said(*entries):
            log.write_text("잘린 줄\n" + "\n".join(json.dumps(e, ensure_ascii=False) for e in entries), encoding="utf-8")

        ask = {"type": "user", "message": {"content": "그려 줘"}}
        tool_said = lambda t: {"type": "user", "message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": t}]}]}}  # noqa: E731
        no, yes = tool_said("Check list -> C:/x/a b.check.md: NOT FINISHED, say so to the user\n  턱"), tool_said("Check list -> a.check.md: complete for jaw only")
        for name, entries, message, again, want in (("미완성을 숨김", (ask, no), "다 그렸어요!", False, True), ("미완성이라고 말함", (ask, no), "아직 미완성이고 검수가 남았어요.", False, False),
                                                    ("이미 한 번 되돌림", (ask, no), "다 그렸어요!", True, False), ("나중에 다 끝냄", (ask, no, yes), "다 그렸어요!", False, False),
                                                    ("지난번 그림", (ask, no, ask), "안녕하세요", False, False), ("그림이 없는 대화", (ask,), "안녕하세요", False, False),
                                                    ("읽은 파일 속의 같은 말", (ask, tool_said('12:  log = "Check list -> x.check.md: NOT FINISHED"')), "다 고쳤어요!", False, False)):
            n += 1
            said(*entries)
            got = guard({"hook_event_name": "Stop", "transcript_path": str(log), "stop_hook_active": again, "last_assistant_message": message})
            if ('"block"' in got) != want or got.startswith("훅이 멈춤"):
                bad.append(f"{name}: {got or '지나감'}")
    return n, bad


# 도우미 대신 틀에 맞는 빈 답을 돌려주며 워크플로를 끝까지 돌려 본다. 검수는 늘 고칠 곳을 하나 준다
WORKFLOW_RUN = """
const fs = require('fs'), src = fs.readFileSync(process.argv[2], 'utf8').replace(/export const meta = [^]*?[}]\s*(?=[/]{2}|const )/, '') // 진짜 실행에서는 본문이 meta를 못 읽음
const fake = s => s.type === 'object' ? Object.fromEntries(Object.entries(s.properties).map(([k, v]) => [k, fake(v)])) : s.type === 'array' ? [fake(s.items)] : s.type === 'boolean' ? true : s.enum ? s.enum[0] : 'x'
const Body = Object.getPrototypeOf(async function () {}).constructor, seen = [], said = [], phases = []
const agent = async (prompt, o) => { seen.push({ prompt, label: o.label, phase: o.phase, agentType: o.agentType || '' }); return fake(o.schema) }
const go = args => new Body('args', 'agent', 'log', 'phase', 'budget', src)(args, agent, m => said.push(m), p => phases.push(p), { spent: () => 0 })
go(JSON.parse(process.argv[3])).then(r => console.log(JSON.stringify({ r, seen, said, phases })))
"""


def test_workflow():
    """부위마다 새 도우미가 그리는 워크플로가 끝까지 돌고, 있는 명령과 부위와 검수자만 부르며, 개인 정보가 없는가"""
    bad, n, node = [], 0, shutil.which("node")
    tool = TOOL.read_text(encoding="utf-8")
    known = {c for pair in re.findall(r'add_parser\("([\w-]+)"|\("([a-z-]+)", cmd_', tool) for c in pair}
    for path in sorted((ROOT / "workflows").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        name = re.search(r"^  name: '([a-z0-9-]+)',$", text, re.M)
        for what, ok in (("첫 줄", text.startswith("export const meta = {\n")), ("이름", name and name.group(1) == path.stem), ("개인 경로", not re.search(r"[A-Z]:[/\\]|/Users/|/home/", text)),
                         ("정해지지 않는 값", not re.search(r"Date\.now|Math\.random|new Date\(\)|require\(|import ", text)), ("SKILL.md와 README의 안내", all(path.stem in (ROOT / d).read_text(encoding="utf-8") for d in ("README.md", "skills/aa-maker/SKILL.md")))):
            n += 1
            if not ok:
                bad.append(f"{path.name}: {what}")
        if not node:
            continue

        def go(args):
            with tempfile.TemporaryDirectory() as td:
                js = Path(td) / "run.cjs"
                js.write_text(WORKFLOW_RUN, encoding="utf-8")
                r = subprocess.run([node, str(js), str(path), json.dumps(args, ensure_ascii=False)], capture_output=True, encoding="utf-8")
                return json.loads(r.stdout) if r.returncode == 0 else {"r": {"stopped": r.stderr[-300:]}, "seen": [], "phases": []}
        base = {"tool": "/x/aa_tool.py", "dir": "/x/그림"}
        whole, face, rest, empty = go(base), go({**base, "until": "얼굴"}), go({**base, "from": "머리", "notes": ["앞에서 넘겨받은 말"]}), go({})
        titles = re.findall(r"^    \{ title: '([^']+)'", text, re.M)
        said = "\n".join(a["prompt"] for a in whole["seen"])
        for what, ok in (("끝까지 감", "stopped" not in whole["r"]), ("단계를 차례로", whole["phases"] == titles), ("단계 이름", {a["phase"] for a in whole["seen"]} <= set(titles)), ("도우미 수", 8 <= len(whole["seen"]) <= 16),
                         ("부위마다 검수 한 번, 다 그린 뒤에는 없음", [a["phase"] for a in whole["seen"] if a["agentType"]] == titles[1:]),
                         ("값이 빠진 글", not re.search(r"undefined|\[object|NaN", said)), ("없는 명령", not {c for c in re.findall(r"`([a-z-]+) --file", said)} - known), ("얼굴에서 멈춤", face["phases"] == titles[:2]),
                         ("없는 부위", not {q for q in re.findall(r"part `([a-z]+)`", said)} - set(T.PARTS)), ("이어서 함", rest["phases"] == titles[2:] and "앞에서 넘겨받은 말" in rest["seen"][0]["prompt"]),
                         ("빈손으로 부르면 멈춤", empty["r"].get("stopped") == "args" and not empty["seen"]), ("검수자", {a["agentType"] for a in whole["seen"]} == {"", "aa-craft:aa-reviewer"}), ("그리는 쪽은 선부터", said.count("strand \"x,row") >= 5), ("새 도우미는 겹치는 대목까지 다 읽음", said.count("rules <part> --full") >= 5 and said.count("rules line --full") >= 5)):
            n += 1
            if not ok:
                bad.append(f"{path.name}: {what} {whole['r'].get('stopped', '')} {whole['phases']} {len(whole['seen'])}")
    return n, bad, "" if node else "node가 없어 글만 봄"


# https://antigravity.google/schemas/v1/plugin.json (2026-12-22). 여기 없는 이름은 Antigravity가 버림
AGY_KEYS = {"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts", "skills", "author", "homepage", "repository", "license", "keywords", "extensions"}


def test_antigravity():
    """Antigravity 플러그인의 파일이 그쪽 형식에 맞고, 훅이 그쪽이 부르는 방법으로도 같은 것만 막는가"""
    bad, n = [], 0
    agy, hooks = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in (".antigravity-plugin/plugin.json", "hooks.json"))
    claude = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    ours, theirs = ((ROOT / d / "aa-reviewer.md").read_text(encoding="utf-8").split("\n---\n", 1) for d in ("agents", "agents-claude"))
    commands = {}
    for hook in hooks.values():
        for event, entries in hook.items():
            for e in entries:  # 도구 앞뒤의 훅만 matcher로 한 번 더 묶음
                commands[event] = e["hooks"][0]["command"] if "matcher" in e else e["command"]
    for name, ok in (("모르는 이름", not set(agy) - AGY_KEYS), ("이름 모양", re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", agy["name"])), ("그림", (ROOT / agy["logo"]).exists()),
                     ("설명 길이", 60 <= len(agy["description"]) <= 160), ("첫 질문은 셋", len(agy["suggestedPrompts"]) == 3), ("훅 둘", set(commands) == {"PreToolUse", "Stop"}),
                     ("바로 안에 든 plugin.json 없음", not (ROOT / "plugin.json").exists()),
                     # 도구를 안 적으면 명령을 못 돌리고, 그쪽이 모르는 이름이 섞이면 검수자가 멈출 수 있음 (2026-12-22에 앱에서 봄)
                     ("검수자의 도구", re.findall(r"^  - (\w+)$", ours[0], re.M) == ["read_file", "run_command"]), ("두 검수자의 본문", ours[1] == theirs[1]),
                     ("Claude Code 검수자에 그쪽 도구 이름 없음", "tools:" not in theirs[0]), ("Claude Code가 읽는 검수자", claude["agents"] == ["./agents-claude/aa-reviewer.md"])):
        n += 1
        if not ok:
            bad.append(f"plugin.json이나 hooks.json이 안 맞음: {name}")
    for p in re.findall(r"hooks/[\w.]+", " ".join(commands.values())):
        n += 1
        if not (ROOT / p).exists():
            bad.append(f"훅이 없는 파일을 부름: {p}")

    def ask(event):  # 윈도우는 cmd /c, 다른 곳은 sh -c로, 플러그인 폴더에서 부름
        shell = ["cmd", "/c"] if sys.platform == "win32" else ["sh", "-c"]
        r = subprocess.run([*shell, commands[event["hookEventName"]]], input=json.dumps(event, ensure_ascii=False), capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT)
        try:
            return json.loads(r.stdout).get("decision", "") if r.returncode == 0 else f"끝 번호 {r.returncode}: {r.stderr[-200:]}"
        except ValueError:
            return f"JSON이 아님: {r.stdout[:200]!r}"

    with tempfile.TemporaryDirectory() as td:
        canvas, other = Path(td) / "그림.json", Path(td) / "p.json"
        text = json.dumps({"rows_count": 3, "row_items": {}}, indent=2)
        canvas.write_text(text, encoding="utf-8")
        other.write_text('{"rows": {}}', encoding="utf-8")
        events = []
        for name, tool, args, want in (("캔버스 고치기", "edit_file", {"Path": str(canvas), "Target": "3", "Replacement": "4"}, "deny"), ("상대 경로", "edit_file", {"Path": canvas.name, "Target": "3", "Replacement": "4"}, "deny"),
                                       ("새 캔버스를 손으로 쓰기", "write_file", {"Path": str(Path(td) / "n.json"), "Content": text}, "deny"),
                                       ("패치 쓰기", "write_file", {"Path": str(other), "Content": '{"rows": {}}'}, ""), ("다른 파일", "write_file", {"Path": str(Path(td) / "a.py"), "Content": "x"}, "")):
            events.append((name, {"hookEventName": "PreToolUse", "cwd": td, "toolCall": {"id": "1", "name": tool, "args": args}, "stepIdx": 1}, want))
        user, no, yes = {"type": "USER_INPUT", "source": "USER_EXPLICIT", "content": "그려 줘"}, *({"type": "GENERIC", "source": "MODEL", "exit_code": 0, "content": f"Command output:\nCheck list -> a b.check.md: {s}\n  턱"} for s in ("NOT FINISHED, say so to the user", "complete"))
        says = lambda s: {"type": "PLANNER_RESPONSE", "source": "MODEL", "content": s}  # noqa: E731
        call = {"type": "PLANNER_RESPONSE", "source": "MODEL", "tool_calls": [{"name": "run_command"}]}
        for i, (name, entries, more, want) in enumerate((("미완성을 숨김", (user, call, no, says("다 그렸어요!")), {}, "continue"), ("미완성이라고 말함", (user, call, no, says("아직 미완성이고 검수가 남았어요.")), {}, ""),
                                                        ("이미 한 번 되돌림", (user, no, says("다 그렸어요!")), {"continuationActive": True}, ""), ("사용자가 멈춤", (user, no), {"terminationReason": "USER_CANCELED"}, ""),
                                                        ("나중에 다 끝냄", (user, no, call, yes, says("다 그렸어요!")), {}, ""), ("지난번 그림", (user, no, user, says("안녕하세요")), {}, ""), ("기록이 없음", None, {}, ""))):
            log = Path(td) / str(i) / "transcript.jsonl"
            log.parent.mkdir()
            if entries:
                (log if i % 2 else log.with_name("transcript_full.jsonl")).write_text("잘린 줄\n" + "\n".join(json.dumps(e, ensure_ascii=False) for e in entries), encoding="utf-8")
            events.append((name, {"hookEventName": "Stop", "cwd": td, "transcriptPath": str(log), "terminationReason": "NO_TOOL_CALL", **more}, want))
        with ThreadPoolExecutor() as pool:
            for (name, _, want), got in zip(events, pool.map(lambda e: ask(e[1]), events)):
                n += 1
                if got != want:
                    bad.append(f"{name}: {got or '지나감'}")
    return n, bad


def test_codex():
    """Codex와 ChatGPT 플러그인의 파일이 그쪽 형식에 맞고, 훅이 apply_patch와 그쪽 대화 기록에서도 같은 것만 막으며, ZIP에 필요한 것만 드는가"""
    bad, n = [], 0
    codex, hooks, claude = (json.loads((ROOT / p).read_text(encoding="utf-8")) for p in (".codex-plugin/plugin.json", "hooks/codex.json", ".claude-plugin/plugin.json"))
    face, body = codex["interface"], (ROOT / "agents" / "aa-reviewer.md").read_text(encoding="utf-8").split("\n---\n", 1)[1].lstrip("\n")
    calls = [h for groups in hooks["hooks"].values() for g in groups for h in g["hooks"]]
    for name, ok in (("이름과 판", all(codex[k] == claude[k] for k in ("name", "version", "license", "repository"))), ("스킬 자리", codex["skills"] == "./skills/"),
                     ("제 훅을 가리킴", codex["hooks"] == "./hooks/codex.json"),  # 안 적으면 Claude Code용 hooks/hooks.json을 읽음
                     # https://developers.openai.com/plugins/deploy/submission (2026-12-23)의 길이
                     ("보이는 이름", len(face["displayName"]) <= 30 and len(face["shortDescription"]) <= 30), ("첫 질문", len(face["defaultPrompt"]) <= 3 and all(len(q) <= 128 for q in face["defaultPrompt"])),
                     ("그림", all((ROOT / face[k]).exists() for k in ("logo", "composerIcon"))), ("훅 둘", set(hooks["hooks"]) == {"PreToolUse", "Stop"}),
                     # 윈도우의 Codex는 훅을 PowerShell로 부름: %이름%도 ||도 안 통하고, ${PLUGIN_ROOT}는 Codex가 스스로 바꿔 넣음 (2026-12-23에 돌려 봄)
                     ("윈도우 명령", all("${PLUGIN_ROOT}/" in h[k] and "%" not in h[k] and "||" not in h[k] for h in calls for k in ("command", "commandWindows"))),
                     ("검수자의 본문", (SKILL / "references" / "reviewer.md").read_text(encoding="utf-8") == body)):
        n += 1
        if not ok:
            bad.append(f"Codex 쪽 파일이 안 맞음: {name}")
    for f in {f for h in calls for k in ("command", "commandWindows") for f in re.findall(r"PLUGIN_ROOT\}/([\w./-]+)", h[k])}:
        n += 1
        if not (ROOT / f).exists():
            bad.append(f"훅이 없는 파일을 부름: {f}")

    def guard(event):
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "hooks" / "guard.py")], input=json.dumps({"turn_id": "1", **event}, ensure_ascii=False), capture_output=True, encoding="utf-8")
        return r.stdout.strip() if r.returncode == 0 else "훅이 멈춤: " + r.stderr[-200:]

    with tempfile.TemporaryDirectory() as td:
        text = json.dumps({"rows_count": 3, "row_items": {}}, indent=2)
        (Path(td) / "그림.json").write_text(text, encoding="utf-8")
        (Path(td) / "p.json").write_text('{"rows": {}}', encoding="utf-8")
        change, plus = "@@\n-3\n+4\n", "\n".join("+" + ln for ln in text.splitlines()) + "\n"
        for name, files, want in (("캔버스 고치기", f"*** Update File: 그림.json\n{change}", True), ("절대 경로", f"*** Update File: {Path(td) / '그림.json'}\n{change}", True), ("새 캔버스를 손으로 쓰기", f"*** Add File: n.json\n{plus}", True),
                                  ("둘째 파일이 캔버스", f"*** Update File: p.json\n{change}*** Update File: 그림.json\n{change}", True), ("캔버스로 옮기기", f"*** Update File: p.json\n*** Move to: 그림.json\n{change}", True),
                                  ("패치 쓰기", f"*** Update File: p.json\n{change}", False), ("다른 파일", "*** Add File: a.py\n+x\n", False)):
            n += 1
            got = guard({"hook_event_name": "PreToolUse", "cwd": td, "tool_name": "apply_patch", "tool_input": {"command": f"*** Begin Patch\n{files}*** End Patch\n"}})
            if ('"deny"' in got) != want or got.startswith("훅이 멈춤"):
                bad.append(f"{name}: {got or '지나감'}")
        user = {"type": "event_msg", "payload": {"type": "user_message", "message": "그려 줘"}}
        no, yes = (f"Check list -> a b.check.md: {s}\n  턱" for s in ("NOT FINISHED, say so to the user", "complete"))
        plain = lambda s: {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "1", "output": s}}  # noqa: E731
        listed = lambda s: {"type": "response_item", "payload": {"type": "custom_tool_call_output", "call_id": "1", "output": [{"type": "input_text", "text": "Script completed"}, {"type": "input_text", "text": s}]}}  # noqa: E731
        for name, entries, message, want in (("미완성을 숨김", (user, plain(no)), "다 그렸어요!", True), ("묶어 부른 도구", (user, listed(no)), "다 그렸어요!", True), ("미완성이라고 말함", (user, plain(no)), "아직 미완성이에요.", False),
                                             ("나중에 다 끝냄", (user, plain(no), listed(yes)), "다 그렸어요!", False), ("지난번 그림", (user, plain(no), user), "안녕하세요", False)):
            n += 1
            log = Path(td) / "t.jsonl"
            log.write_text("잘린 줄\n" + "\n".join(json.dumps(e, ensure_ascii=False) for e in entries), encoding="utf-8")
            got = guard({"hook_event_name": "Stop", "transcript_path": str(log), "stop_hook_active": False, "last_assistant_message": message})
            if ('"block"' in got) != want or got.startswith("훅이 멈춤"):
                bad.append(f"{name}: {got or '지나감'}")
        out = Path(td) / "z.zip"
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools" / "chatgpt_zip.py"), str(out)], capture_output=True, check=True)
        with zipfile.ZipFile(out) as z:
            names, manifest = z.namelist(), json.loads(z.read(".codex-plugin/plugin.json"))
            fresh = {f: z.read(f).replace(b"\r\n", b"\n") for f in names}
        with zipfile.ZipFile(ROOT / "dist" / "aa-craft-chatgpt.zip") as z:
            given = {f: z.read(f).replace(b"\r\n", b"\n") for f in z.namelist()}
        for name, ok in (("dist의 ZIP이 옛것 (tools/chatgpt_zip.py로 다시 만들기)", given == fresh), ("훅 없음", "hooks" not in manifest and not any(f.startswith("hooks") for f in names)), ("스킬", all(f"skills/aa-maker/{f}" in names for f in ("SKILL.md", "scripts/aa_tool.py", "references/reviewer.md", "resources/HeadKasen-Web.ttf"))),
                         ("그 밖의 것 없음", {f.split("/")[0] for f in names} == {".codex-plugin", "LICENSE", "assets", "skills"}), ("크기", out.stat().st_size < 25e6 and len(names) < 500)):
            n += 1
            if not ok:
                bad.append(f"ChatGPT용 ZIP: {name}")
    return n, bad


def test_readmes():
    """세 언어의 README가 같은 것을 말하는가: 명령, 링크, 그림, 규칙 수가 같고 안쪽 링크가 살아 있는가"""
    bad, n, first = [], 0, None
    rules = [r for r in parse_ledger() if r["state"] == "확정"]
    count = [str(len(rules)), str(sum([k.split(" · ")[0].strip() for k in r["keep"].split(" / ")] == ["글뿐"] for r in rules))]
    names = {"README.md": r"확정 규칙 (\d+)개 가운데 (\d+)개", "README.en.md": r"Of the (\d+) confirmed rules, (\d+) exist", "README.ja.md": r"確定した規則(\d+)件のうち(\d+)件"}
    for name, said in names.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)\s]+)\)", text)
        heads = [re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", re.sub(r"```.*?```", "", text, flags=re.S), re.M)]
        same = {"명령": re.findall(r"```\w*\n.*?```", text, re.S), "제목의 단계": re.findall(r"^#+(?= )", re.sub(r"```.*?```", "", text, flags=re.S), re.M),
                "링크": sorted(re.sub(r"(/by/4\.0/).*", r"\1", x) for x in links if x[0] != "#" and x not in names)}
        first = first or same
        for what, got in same.items():
            n += 1
            if got != first[what]:
                bad.append(f"{name}: {what}이 README.md와 다름")
        for ok, what in ((sorted(x for x in links if x in names) == sorted(set(names) - {name}), "다른 두 언어로 가는 링크가 없음"), (re.findall(said, text) == [tuple(count)], f"규칙 수가 장부({count[0]}개 중 {count[1]}개)와 다름"),
                         (all(x[1:] in heads for x in links if x[0] == "#"), "없는 제목으로 가는 링크"), (all((ROOT / x).exists() for x in links if not re.match(r"#|https?:", x)), "없는 파일로 가는 링크"),
                         ({"claude-code", "codex", "chatgpt", "antigravity"} <= set(heads), "나눠 준 링크의 제목이 없음")):
            n += 1
            if not ok:
                bad.append(f"{name}: {what}")
    return n, bad


def test_share():
    """통째로 실은 작품은 모두 다이어리 번호가 있고, 글꼴이 함께 들어 있는가"""
    bad, n = [], 1
    if not T.BUNDLED_FONT.exists():
        bad.append("HeadKasen 글꼴이 스킬 폴더에 없음")
    for p in [*DOCS, *ROOT.glob("README*.md")]:
        text = p.read_text(encoding="utf-8")
        for m in re.finditer(r"```text\n(.*?)\n```", text, re.S):
            if m.group(1).count("\n") >= 15:
                n += 1
                title = re.findall(r"^#+ .*", text[:m.start()], re.M)[-1]
                if not re.search(r"`#\d+`", title):
                    bad.append(f"{p.name}: 다이어리 번호가 없는 통째 작품: {title}")
    return n, bad


def load_works(spec, rows=(25, 45), wide=900):
    """{"kind": "thread", "path", "user"} 또는 {"kind": "mlt", "paths"} -> 고르게 뽑은 작품 PER_SOURCE 점"""
    works = []
    if spec["kind"] == "thread":
        for y in json.loads(Path(spec["path"]).read_text(encoding="utf-8")):
            if y["username"].startswith(spec["user"]):
                works += re.findall(r"\[aa\]\r?\n?(.*?)(?:\[/aa\]|$)", y["content"], re.S)
    else:
        for p in spec["paths"]:
            b = Path(p).read_bytes()
            for enc in ("utf-8-sig", "cp932", "euc-kr"):
                try:
                    works += b.decode(enc).split("[SPLIT]")
                    break
                except UnicodeDecodeError:
                    pass
    f, _ = T.load_fonts()
    out = []
    for w in works:
        ls = [l.rstrip() for l in w.strip("\r\n").splitlines() if not re.search("[가-힣]", l)]
        if rows[0] <= len(ls) <= rows[1] and max(T.str_width(f, l) for l in ls) < wide:
            out.append(ls)
    return out[:: max(1, len(out) // PER_SOURCE)][:PER_SOURCE]


def measure_source(item):
    name, spec = item
    f, _ = T.load_fonts()
    works = load_works(spec)
    err, form, even, pairs = [], 0, 0, 0
    for w in works:
        links, _ = T.analyze_bitmap_continuity(f, w)
        err += [k["abs_err"] for k in links]
        form += len(T.analyze_form_quality(f, w))
        rep = T.one_dot_report(f, w)
        pairs += rep["pairs"]
        even += rep["pairs"] * rep["within1"] / 100
    return name, {"works": len(works), "links": len(err), "within3": round(100 * sum(e < 3 for e in err) / max(1, len(err)), 2),
                  "within1": round(100 * even / max(1, pairs), 2), "form_flags_per_work": round(form / max(1, len(works)), 2)}


def test_works(update, pool):
    """작가 작품을 여전히 좋은 이음새로 보는가 (도구가 엄격해지거나 느슨해지면 여기서 드러난다)"""
    if not LOCAL.exists():
        return 0, [], "건너뜀: tests/local.json 이 없음"
    src = json.loads(LOCAL.read_text(encoding="utf-8"))
    now = dict(pool.map(measure_source, src.items()))
    if update:
        BASELINE.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        return len(now), [], "기준값 저장: " + ", ".join(f"{k} {v['within3']}%" for k, v in now.items())
    base = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else {}
    bad = []
    for k, v in now.items():
        b = base.get(k)
        if not b:
            bad.append(f"{k}: 기준값이 없음 (--update)")
            continue
        if (v["works"], v["links"]) != (b["works"], b["links"]) and v["works"] != b["works"]:
            bad.append(f"{k}: 작품 수가 {b['works']} -> {v['works']} 로 달라져 비교할 수 없음")
        for key, tol, unit in (("within3", 0.5, "%"), ("within1", 0.5, "%"), ("form_flags_per_work", 0.3, "개")):
            if key not in b:
                bad.append(f"{k}: {key} 기준값이 없음 (--update)")
            elif abs(v[key] - b[key]) > tol:
                bad.append(f"{k}: {key} {b[key]}{unit} -> {v[key]}{unit}")
    return len(now) * 3, bad, ", ".join(f"{k} {v['within3']}%" for k, v in now.items())


def test_things():
    """물건 표 없이는 옷과 장식을 못 그리고, 다 그린 뒤에 낯선 눈을 따로 부르지 않는가"""
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, out = steps_bench(td, {"image": "color.png", "skipped": {p: "시험용" for p in ("eyes", "jaw", "hair")}})
        tool("rules", "body"), tool("rules", "ornament")
        sheet = {"things": [{"name": "coat", "at": [3, 40], "names_it": "straight hem with one corner at the left", "weight": "plain", "inside": "blank"},
                            {"name": "scarf", "at": [1, 90], "names_it": "one pointed end hanging down", "front_of": "coat", "weight": "plain", "inside": "folds, falling left"}],
                 "narrow": [{"name": "belt", "at": [5, 60], "between": "coat | skirt", "job": "parts"}], "leave_out": "", "hardest": "coat and skirt: the belt"}

        def give(change=None):
            f = Path(td) / "s.json"
            f.write_text(json.dumps({**sheet, **(change or {})}, ensure_ascii=False), encoding="utf-8")
            return tool("things", "--set", str(f))

        stroke, thing = {"3": [[30, "|"]]}, sheet["things"][0]
        expect("표 없이 옷", put("body", stroke), False, "waits for the thing sheet")
        expect("표 없이 장식", put("ornament:pin", stroke), False, "waits for the thing sheet")
        expect("물음 보기", tool("things"), True, "names_it", "narrow", "--set")
        expect("너무 많은 물건", give({"things": [{**thing, "name": f"n{i}"} for i in range(7)]}), False, "two to six")
        expect("까닭 없는 진한 선", give({"things": [{**thing, "weight": "strong"}, sheet["things"][1]]}), False, "why")
        expect("모양을 안 적은 물건", give({"things": [{**thing, "names_it": ""}, sheet["things"][1]]}), False, "names_it")
        expect("모르는 안쪽", give({"things": [{**thing, "inside": "grey"}, sheet["things"][1]]}), False, "inside")
        expect("할 일을 안 적은 띠", give({"narrow": [{"name": "belt", "at": [5, 60], "between": "coat | skirt"}]}), False, "job")
        expect("같은 이름 둘", give({"narrow": [{**sheet["narrow"][0], "name": "coat"}]}), False, "named twice")
        expect("그림 밖의 자리", give({"things": [{**thing, "at": [99, 40]}, sheet["things"][1]]}), False, "at")
        expect("바른 표", give(), True, "belt", "parts -> strong")
        expect("규칙 끝에 표가 붙음", tool("rules", "body"), True)
        expect("표를 쓰고 옷", put("body", {"3": [[30, "|"]], "4": [[30, "|"]]}), True)
        # 예전 캔버스에는 낯선 눈의 기록이 남아 있을 수 있음 (X21): 확인표가 그것을 묻지도 옮기지도 않음
        old = json.loads(cv.read_text(encoding="utf-8"))
        report = tool("report").stdout
        for name, ok in (("표가 확인표에", "물건 표" in report and "- coat: 세기" in report), ("낯선 눈을 묻지 않음", "모르는 사람" not in report and "이름을 모르고" not in report), ("캔버스에 자취 없음", "things_seen" not in old)):
            out[0] += 1
            if not ok:
                out[1].append(name)
        expect("다시 보면 표가 나옴", tool("things"), True, "hardest to tell apart")
        expect("다 그린 뒤의 낯선 눈은 없음", tool("things", "--blind"), False, "unrecognized arguments")
    with tempfile.TemporaryDirectory() as td:
        cv, tool, put, expect, more = steps_bench(td, {"image": "color.png", "skipped": {p: "시험용" for p in ("eyes", "jaw", "hair")}})
        tool("rules", "body")
        expect("까닭을 대고 표 없이", put("body", {"3": [[30, "|"]]}, "--early", "시험"), True)
        expect("그 까닭이 확인표에", (True, tool("report").stdout), True, "순서를 앞당김")
    return [out[0] + more[0], out[1] + more[1]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true")
    a = ap.parse_args()
    failed = 0
    with ProcessPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
        jobs = [("문서의 폭·걸음", pool.submit(test_docs)), ("문서대로 되는가", pool.submit(test_docs_work)), ("명암·눈썹", pool.submit(test_tone)), ("톤 순서", pool.submit(test_tone_steps)), ("막다른 길", pool.submit(test_dead_ends)), ("규칙 장부", pool.submit(test_ledger)),
                ("형식 검사", pool.submit(test_format)), ("작품 기록·얼굴 잠금", pool.submit(test_cases)),
                ("파츠 찾기·영역 재기", pool.submit(test_lookup)), ("눈썹 각도", pool.submit(test_lash)), ("1도트 라인", pool.submit(test_one_dot)),
                ("머리 가닥·획 이음", pool.submit(test_strand)), ("기울기", pool.submit(test_tilt)),
                ("규칙 먼저·없는 이음", pool.submit(test_gate)), ("코·입 자리", pool.submit(test_face)), ("도트만 맞추기", pool.submit(test_align)), ("맞춤 점 줄이기", pool.submit(test_tidy)), ("비켜선 획·승인 뒤 달라진 선", pool.submit(test_moved_aside)), ("재서 놓는 코와 입", pool.submit(test_measured_nose)), ("머릿결과 끝단", pool.submit(test_strands)),
                ("모서리·버릇·크기", pool.submit(test_marks)), ("프릴", pool.submit(test_frill)), ("권하는 모양과 거절", pool.submit(test_told_and_taken)), ("한 줄 눈", pool.submit(test_one_row_eyes)), ("작은 얼굴의 턱", pool.submit(test_small_jaw)), ("감은 눈", pool.submit(test_shut_eyes)), ("구슬 줄", pool.submit(test_beads)), ("자리 잡기·부위별 그리기", pool.submit(test_place)), ("부위별 규칙표", pool.submit(test_rules_file)),
                ("건너뛸 수 없는 순서", pool.submit(test_steps)), ("그림 밑의 낱말", pool.submit(test_sheet_words)), ("눈 순서", pool.submit(test_eye_steps)), ("턱은 원본의 선 위에", pool.submit(test_jaw_follows_source)), ("턱 글자의 이음", pool.submit(test_jaw_joins)), ("머리 순서", pool.submit(test_hair_steps)), ("가슴선 순서", pool.submit(test_bust_steps)), ("읽음 표시", pool.submit(test_read_marks)), ("겹치는 대목은 한 번만", pool.submit(test_told_once)), ("손 순서", pool.submit(test_hand_steps)), ("선은 기울기부터", pool.submit(test_slopes)),
                ("물건 표", pool.submit(test_things)), ("획의 방향 묻기", pool.submit(test_line_places)), ("긋지 않은 선", pool.submit(test_left_out)), ("톤 단계의 알림", pool.submit(test_tone_notices)), ("본 안 그대로 저장", pool.submit(test_change)), ("같은 답 이어 쓰기", pool.submit(test_same_answers)), ("손수정 알아채기", pool.submit(test_seal)), ("플러그인·훅", pool.submit(test_plugin)), ("안티그래비티 플러그인", pool.submit(test_antigravity)), ("Codex·ChatGPT 플러그인", pool.submit(test_codex)), ("워크플로", pool.submit(test_workflow)), ("공유하는 예시", pool.submit(test_share)), ("세 언어의 설명", pool.submit(test_readmes))]
        results = []
        for name, call in [("작가 작품 이음새", lambda: test_works(a.update, pool))] + [(k, j.result) for k, j in jobs]:
            try:
                n, bad, *note = call()
                results.append((name, n, bad, note[0] if note else ""))
            except Exception as e:  # 도구가 멈춰도 나머지 검사는 끝까지 보여 준다
                results.append((name, 1, [f"도중에 멈춤: {type(e).__name__}: {e}"], ""))
    for name, n, bad, note in results:
        mark = "실패" if bad else ("건너뜀" if n == 0 else "통과")
        print(f"[{mark}] {name} ({n}개 확인){' · ' + note if note else ''}")
        for b in bad:
            print(f"    - {b}")
        failed += bool(bad)
    print("모두 통과" if not failed else f"실패한 항목 {failed}개")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
