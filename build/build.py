#!/usr/bin/env python3
"""Build index.html from a Notion snapshot.

Notion is the source of truth. This script never edits content by hand: it takes
the Path Profiles and Questions rows saved in build/notion/*.json and fills them
into build/template.html, then writes index.html at the repo root.

Refresh the snapshot from live Notion first (see README), then run:
    python3 build/build.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"

NUMBER_WORDS = {
    20: "Twenty", 21: "Twenty-one", 22: "Twenty-two", 23: "Twenty-three",
    24: "Twenty-four", 25: "Twenty-five", 26: "Twenty-six",
}


def fail(msg):
    sys.exit(f"build failed: {msg}")


def load(name):
    return json.loads((BUILD / "notion" / name).read_text(encoding="utf-8"))


def js(value):
    return json.dumps(value, ensure_ascii=False)


def display_question(text):
    """Turn a Notion question title into the on-page heading."""
    t = re.sub(r"^Forced choice:\s*", "", text)
    t = t.replace(", OR ", " — or ")
    # Q2 carries its instruction after an em dash; the hint shows it instead.
    t = re.sub(r"\s+—\s+tap your top.*$", "", t)
    # Q13 / Q16 list their options inline after the ellipsis; the options are rendered as buttons.
    if "…" in t and not t.endswith("…"):
        t = t[: t.index("…") + 1]
    t = t[0].upper() + t[1:]
    if "`" in t or "${" in t or "<" in t:
        fail(f"question text would break the template: {text!r}")
    return t


def axis_lists(note, door_names):
    """Q6.1 / Q6.2 notes name their two door groups in parentheses."""
    groups = re.findall(r"\(([^)]*)\)", note)
    groups = [g for g in groups if "," in g]
    if len(groups) != 2:
        fail(f"expected two door lists in note: {note!r}")
    out = []
    for g in groups:
        names = []
        for short in (x.strip() for x in g.split(",")):
            match = [n for n in door_names if n == f"The {short}" or n.startswith(f"The {short} /") or n.endswith(f"/ {short}")]
            if len(match) != 1:
                fail(f"axis door {short!r} matches {match}")
            names.append(match[0])
        out.append(names)
    return out


SECTIONS = {
    "day": "A day in it",
    "watch": "One honest watch-out",
    "exp": "Experiments to test it",
    "give": "What it asks you to give up",
    "not": "Who this isn't for",
}


def clean_inline(text, where):
    """Keep Notion italics, escape everything else, so page text is safe inside innerHTML."""
    t = text.strip()
    t = t.replace("&", "&amp;").replace("<i>", "\x00").replace("</i>", "\x01")
    t = t.replace("<", "&lt;").replace(">", "&gt;")
    t = t.replace("\x00", "<i>").replace("\x01", "</i>")
    if "`" in t or "${" in t:
        fail(f"page text would break the template in {where}: {text!r}")
    return t


def page_prose(url, name):
    """Read the saved body of one Path Profiles page and pull out its prose sections."""
    page_id = url.rstrip("/").split("/")[-1].split("?")[0].replace("-", "")
    f = BUILD / "notion" / "path-pages" / f"{page_id}.md"
    if not f.exists():
        fail(f"no saved page body for {name} ({f.name})")
    body = f.read_text(encoding="utf-8")
    parts = re.split(r"^<b>(.+?)</b>\s*$", body, flags=re.M)
    found = {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts) - 1, 2)}
    out = {}
    for key, heading in SECTIONS.items():
        text = found.get(heading)
        if not text:
            fail(f"{name} page has no '{heading}' section")
        if key == "exp":
            items = [re.sub(r"^- \[[ x]\]\s*", "", ln).strip() for ln in text.splitlines() if ln.startswith("- ")]
            if not items:
                fail(f"{name} page lists no experiments")
            out[key] = [clean_inline(x, name) for x in items]
        else:
            out[key] = clean_inline(" ".join(text.split()), name)
    return out


def main():
    paths = load("path-profiles.json")
    questions = load("questions.json")

    doors = []
    for r in sorted(paths["rows"], key=lambda r: r["Path"]):
        doors.append({
            "p": r["Path"],
            "m": r["Primary Mode"],
            "v": json.loads(r["Value Signature"]),
            "c": json.loads(r["Conditions"]),
            "e": r["Essence"],
            **page_prose(r["url"], r["Path"]),
        })
    for d in doors:
        if not (d["m"] and d["v"] and d["e"]):
            fail(f"incomplete path profile: {d['p']}")
    names = [d["p"] for d in doors]

    q = {}
    for r in questions["rows"]:
        key = ("%g" % r["Order"])
        q[key] = r
    if "Not used" not in q["3"]["Notes"]:
        fail("Q3 no longer says 'Not used' — the template needs updating to include it")

    specialist, generalist = axis_lists(q["6.1"]["Notes"], names)
    intimate, systemic = axis_lists(q["6.2"]["Notes"], names)

    doors_js = (
        f"/* ============ DOORS — from Notion Path Profiles, snapshot {paths['captured']} ============ */\n"
        "const DOORS=[\n" + ",\n".join(js(d) for d in doors) + "];\n\n"
        "/* axis tags — parsed from the Questions DB notes (Q6.1 / Q6.2) */\n"
        f"const SPECIALIST={js(specialist)};\n"
        f"const GENERALIST={js(generalist)};\n"
        f"const INTIMATE={js(intimate)};\n"
        f"const SYSTEMIC={js(systemic)};\n"
    )

    html = (BUILD / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*@@DOORS@@*/", doors_js)

    used = set()

    def sub_q(m):
        key = m.group(1)
        if key not in q:
            fail(f"template asks for Q{key}, not in Notion")
        used.add(key)
        return display_question(q[key]["Question"])

    html = re.sub(r"\{\{Q:([\d.]+)\}\}", sub_q, html)
    missing = set(q) - used - {"3"}
    if missing:
        fail(f"Notion questions not on the page: {sorted(missing)}")

    count = len(used)
    html = html.replace("{{QCOUNT_WORD}}", NUMBER_WORDS.get(count, str(count)))
    html = html.replace("{{BUILD_DATE}}", paths["captured"])
    if "{{" in html or "@@" in html:
        fail("unfilled placeholder left in output")
    if "googleapis" in html or "http://" in html or re.search(r"https://(?!jakers19)", html):
        fail("output makes a network call")

    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print(f"index.html: {len(doors)} doors, {count} questions, snapshot {paths['captured']}")


if __name__ == "__main__":
    main()
