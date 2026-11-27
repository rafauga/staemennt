#!/usr/bin/env python3
"""Breyta auðkennum Markdown-fyrirsagna og tilvísunum í Quarto-bók.
Keyrsla: python3 breyta_kaflaaudkennum.py [--apply]
Sjálfgefið er aðeins forskoðun. Keyrið úr rót Git-verkefnis.
"""
import argparse
import re
from pathlib import Path

HEADING = re.compile(r"^(#{1,6})[ \t]+.*?\{#([A-Za-z0-9_-]+)(?=[ \t}])[^}]*\}", re.M)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
SKIP_DIRS = {".git", ".quarto", "_book", "_bookdown_files", "docs", "_freeze", "renv", "node_modules"}
RESERVED = ("sec-", "fig-", "tbl-", "eq-", "exr-", "exm-", "thm-", "def-", "lem-", "cor-", "prp-", "cnj-", "sol-", "rem-", "lst-")

def prose_lines(text):
    inside = False
    fence_char = None
    fence_length = 0
    for line in text.splitlines(keepends=True):
        m = FENCE.match(line)
        if m:
            token = m.group(1)
            if not inside:
                inside, fence_char, fence_length = True, token[0], len(token)
            elif token[0] == fence_char and len(token) >= fence_length:
                inside = False
            yield line, False
        else:
            yield line, not inside

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Skrifa breytingar í skrár")
    args = parser.parse_args()
    files = sorted(p for p in Path(".").rglob("*") if p.is_file() and p.suffix.lower() in {".rmd", ".qmd"} and not any(part in SKIP_DIRS or part.startswith(".") for part in p.parts))
    contents = {p: p.read_text(encoding="utf-8") for p in files}
    ids = []
    for p, text in contents.items():
        for line, is_prose in prose_lines(text):
            if is_prose:
                match = HEADING.match(line)
                if match:
                    ids.append((p, match.group(2)))
    all_ids = [old for _, old in ids]
    if len(all_ids) != len(set(all_ids)):
        raise SystemExit("Tvö eða fleiri kaflaauðkenni eru eins. Lagið það áður en haldið er áfram.")
    mapping = {old: "sec-" + old.replace("_", "-") for _, old in ids if not old.startswith(RESERVED)}
    if len(set(mapping.values())) != len(mapping) or any(new in all_ids for new in mapping.values()):
        raise SystemExit("Ný auðkenni rekast á önnur auðkenni. Engu breytt.")
    # Einnig finna árekstra við auðkenni utan fyrirsagna.
    for p, text in contents.items():
        for new in mapping.values():
            if re.search(r"\{#" + re.escape(new) + r"(?=[ \t}])", text):
                raise SystemExit(f"Árekstur: {new} er þegar til í {p}. Engu breytt.")
    if not mapping:
        print("Engin kaflaauðkenni þarfnast breytingar.")
        return
    # Skipta aðeins út nákvæmum auðkennum, ekki tilfallandi texta.
    keys = "|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))
    attr = re.compile(r"(?<=\{)#(" + keys + r")(?=[ \t}])")
    links = re.compile(r"(?<=\()#(" + keys + r")(?=[) \t])")
    refs = re.compile(r"(?<![\w@])@(" + keys + r")\b")
    changed = []
    for p, text in contents.items():
        result = []
        for line, is_prose in prose_lines(text):
            if is_prose:
                line = attr.sub(lambda m: "#" + mapping[m.group(1)], line)
                line = links.sub(lambda m: "#" + mapping[m.group(1)], line)
                line = refs.sub(lambda m: "@" + mapping[m.group(1)], line)
                # Quarto/Pandoc innri tenglar með sjálfstæðu #auðkenni.
                line = re.sub(r"(?<![\w/#])#(" + keys + r")\b", lambda m: "#" + mapping[m.group(1)], line)
            result.append(line)
        new_text = "".join(result)
        if new_text != text:
            changed.append(p)
            if args.apply:
                p.write_text(new_text, encoding="utf-8")
    print(f"Auðkenni til breytingar: {len(mapping)}; skrár sem breytast: {len(changed)}")
    for old, new in mapping.items():
        print(f"  {old} -> {new}")
    if not args.apply:
        print("\nFORSKOÐUN EINGÖNGU. Keyrðu með --apply til að skrifa breytingarnar.")
    else:
        print("\nBreytingar skrifaðar. Skoðaðu git diff og keyrðu quarto render.")

if __name__ == "__main__":
    main()
