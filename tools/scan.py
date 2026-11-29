#!/usr/bin/env python3
"""Scan every .lean file under a Lean `src` directory and write one JSON row per file.

Usage: python3 -I tools/scan.py <lean-src-dir> <out-dir>

Writes <out-dir>/files.jsonl (one row per file) and <out-dir>/groups.json
(identifier and tactic counts per directory group, used to label areas of mathematics).
Reads files as data only. Nothing in the tree is executed.
"""
import hashlib
import json
import os
import re
import sys
import zlib
from collections import Counter, defaultdict
from multiprocessing import Pool

GROUP_DEPTH = 3  # directory components that identify a group, e.g. Development/WeilBound/Proofs

DECL_RE = re.compile(
    r"^[ \t]*(?:@\[[^\]\n]*\][ \t\n]*)*"
    r"(?:(?:private|public|meta|protected|noncomputable|nonrec|unsafe|partial|scoped|local)[ \t]+)*"
    r"(theorem|lemma|def|instance|abbrev|structure|class|inductive|example|opaque|axiom)\b"
    r"[ \t]*([^\s:({\[⦃]*)",
    re.M,
)
# Lean's module system (used by the community cleanup) writes "public import X" and "meta import X".
IMPORT_RE = re.compile(r"^(?:(?:public|private|meta)[ \t]+)*import[ \t]+(?:all[ \t]+)?(\S+)", re.M)
# File headers of the module system that are not mathematics: "module", "public section", "@[expose] public section".
HEADER_RE = re.compile(r"^(?:module|(?:@\[expose\][ \t]*)?public[ \t]+section)[ \t]*$", re.M)
NAMESPACE_RE = re.compile(r"^namespace[ \t]+(\S+)", re.M)
OPEN_RE = re.compile(r"^open[ \t]+(.+)$", re.M)
HEARTBEAT_RE = re.compile(r"set_option[ \t]+maxHeartbeats[ \t]+(\d+)")
IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_'!?₀-₉]*(?:\.[A-Za-z_][A-Za-z0-9_'!?₀-₉]*)*")
CAP_IDENT_RE = re.compile(r"(?<![A-Za-z0-9_.'])[A-Z][A-Za-z0-9]{3,}(?:\.[A-Za-z][A-Za-z0-9_']*)*")
NUM_RE = re.compile(r"\d+")
# Commands that define new syntax. NOTATION_RE captures "local" so that file-local notations can be counted apart.
NOTATION_RE = re.compile(r"^[ \t]*(?:(local|scoped)[ \t]+)?(?:notation3?|infix[lr]?|prefix|postfix)\b", re.M)
MACRO_RE = re.compile(r"^[ \t]*(?:(?:local|scoped)[ \t]+)?(?:macro|macro_rules|syntax|elab|elab_rules)\b", re.M)
# Records that the cleanup's scripts/clump.py writes into a module it made by joining smaller modules.
CLUMP_RE = re.compile(r"^-- (?:clump-header:|Members:|===== clump member:|This file was produced by scripts/clump\.py)[^\n]*", re.M)

WS_RE = re.compile(r"\s+")
SET_OPTION_RE = re.compile(r"set_option[ \t]+\S+[ \t]+\S+")
LONGNUM_RE = re.compile(r"\d{7,}")
# A numeric literal: a run of digits (optionally with a decimal part) that is not part of a
# name such as h1, x₂ or foo.2
LITERAL_RE = re.compile(r"(?<![A-Za-z_\d.'₀-₉!?])\d+(?:\.\d+)?(?![A-Za-z_\d'])")
BLOCK_COMMENT_RE = re.compile(r"/-.*?-/", re.S)
LINE_COMMENT_RE = re.compile(r"--[^\n]*")
MODULE_DOC_RE = re.compile(r"/-!(.*?)-/", re.S)  # the module's own comment, which says what the file is for
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(`])")
SHIM_RE = re.compile(r":=\s*by\s*\n?\s*first\s*\|\s*exact\b")
NONASCII_RE = re.compile(r"[^\x00-\x7f]")
TACTICS = [
    "simp", "simpa", "rw", "exact", "apply", "refine", "have", "obtain", "rcases", "intro",
    "omega", "linarith", "nlinarith", "norm_num", "ring", "ring_nf", "field_simp", "positivity",
    "gcongr", "calc", "induction", "cases", "ext", "funext", "congr", "aesop", "decide",
    "native_decide", "norm_cast", "push_cast", "unfold", "show", "constructor", "use",
    "by_contra", "by_cases", "classical", "infer_instance", "rfl", "trivial", "tauto",
    "fun_prop", "measurability", "continuity", "grind", "exact_mod_cast", "convert", "sorry",
]
# The search terms and the identifier patterns that indicate a field of mathematics are
# kept in patterns.json so they can be edited without touching this script.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "patterns.json"), encoding="utf-8") as _fh:
    _patterns = json.load(_fh)
TERMS = [tuple(t) for t in _patterns["terms"]]
TERM_RES = [re.compile(pattern) for _label, pattern in TERMS]
FIELD_PATTERNS = _patterns["fields"]
FIELD_RES = [(name, re.compile(pat)) for name, pat in FIELD_PATTERNS.items()]
TACTIC_RE = re.compile(r"(?<![A-Za-z0-9_.'])(" + "|".join(TACTICS) + r")(?![A-Za-z0-9_.'])")


def scan_file(root, rel, prev_raw=b""):
    with open(os.path.join(root, rel), "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8", errors="replace")
    lines = text.count("\n") + (0 if text.endswith("\n") or not text else 1)
    imports = IMPORT_RE.findall(text)
    body = HEADER_RE.sub("", IMPORT_RE.sub("", text))
    comment_bytes = sum(len(m) for m in BLOCK_COMMENT_RE.findall(body))
    nocomment = BLOCK_COMMENT_RE.sub("", body)
    comment_bytes += sum(len(m) for m in LINE_COMMENT_RE.findall(nocomment))
    nocomment = LINE_COMMENT_RE.sub("", nocomment)

    decls = Counter()
    names = []
    for m in DECL_RE.finditer(nocomment):
        decls[m.group(1)] += 1
        if m.group(2) and len(names) < 6:
            names.append(m.group(2))
    heartbeats = [int(x) for x in HEARTBEAT_RE.findall(nocomment)]
    tactics = Counter(TACTIC_RE.findall(nocomment))

    # Shape: the file with every identifier and number replaced by a placeholder.
    # Two files with the same shape differ only in the names and constants they use.
    shape = NUM_RE.sub("0", IDENT_RE.sub("x", nocomment))
    shape = re.sub(r"\s+", " ", shape).strip()
    shape_hash = hashlib.blake2b(shape.encode(), digest_size=6).hexdigest()

    # lines that hold code: not blank, and not only a comment (block comments keep their line breaks)
    code = BLOCK_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    code_lines = sum(1 for s in LINE_COMMENT_RE.sub("", code).split("\n") if s.strip())
    # what the module's own comment says it is: its Markdown heading if it starts with one, otherwise
    # the first sentence of its first paragraph, with line breaks turned into spaces and Markdown marks dropped
    # (The compact edition starts with shared "Part of: ..." paragraphs and describes the file itself in a
    # paragraph that starts "This file:", which is used when present.)
    doc = MODULE_DOC_RE.search(text)
    doc = doc.group(1).strip() if doc else ""
    own = re.search(r"(?:^|\n\s*\n)\s*This file:\s*(.*?)(?:\n\s*\n|$)", doc, re.S)
    if own:
        doc = SENTENCE_END_RE.split(" ".join(own.group(1).split()), 1)[0]
    elif doc.startswith("#"):
        doc = doc.split("\n", 1)[0].lstrip("#").strip()
    elif doc:
        doc = SENTENCE_END_RE.split(" ".join(doc.split("\n\n", 1)[0].split()), 1)[0]
    doc = re.sub(r"^Part of:\s*", "", doc)
    doc = re.sub(r"\s*\((?:known result|textbook)[^)]*\)\.?$", "", doc)
    doc = doc.replace("`", "").replace("**", "")[:240]

    stripped = nocomment.strip()
    if not stripped:
        kind = "imports"  # nothing but import lines: gathers other modules
    elif SHIM_RE.search(nocomment) and sum(decls.values()) == 1:
        kind = "restate"  # one theorem whose proof is `first | exact <existing lemma>`
    elif sum(decls.values()) == 0:
        kind = "setup"  # options, notation, attributes, no declarations
    else:
        kind = "math"

    # numbers in `set_option` lines are settings, not mathematics, so they are left out of the counts
    maths = SET_OPTION_RE.sub("", nocomment)
    digits = sum(len(x) for x in NUM_RE.findall(maths))
    # ---- how the file would print: lines after wrapping at 80 and at 65 characters, counted for
    # the whole file ("all") and again without blank lines and import lines ("code")
    wrap = {"a80": 0, "a65": 0, "c80": 0, "c65": 0, "n80": 0, "m65": 0}
    for line in text.split("\n")[:lines]:
        size = len(line.rstrip())
        n80, n65 = max(1, -(-size // 80)), max(1, -(-size // 65))
        wrap["a80"] += n80
        wrap["a65"] += n65
        if size and not IMPORT_RE.match(line) and not HEADER_RE.match(line):
            wrap["c80"] += n80
            wrap["c65"] += n65
    # The same with comments removed: "n80" is "a80" and "m65" is "c65" without the comments. A line that
    # held only a comment is left out; a line with code and a comment keeps its code. \x00 marks where a
    # comment was, so that a line emptied by removing a comment can be told from a blank line.
    marked = BLOCK_COMMENT_RE.sub(lambda m: "\x00" + "\n\x00" * m.group(0).count("\n"), text)
    marked = LINE_COMMENT_RE.sub("\x00", marked)
    for line in marked.split("\n")[:lines]:
        kept = line.replace("\x00", "").rstrip()
        if not kept and "\x00" in line:
            continue
        size = len(kept)
        wrap["n80"] += max(1, -(-size // 80))
        if size and not IMPORT_RE.match(kept) and not HEADER_RE.match(kept):
            wrap["m65"] += max(1, -(-size // 65))
    row = {
        "p": rel,
        "wr": wrap,
        "ch": len(WS_RE.sub(" ", text)),  # characters when every run of spaces and line breaks is one space
        "chn": len(WS_RE.sub(" ", marked.replace("\x00", ""))),  # the same with comments removed
        "b": len(raw),
        "l": lines,
        "z": len(zlib.compress(raw, 6)),
        "zd": compress_after(raw, prev_raw),
        "ml": max((len(s) for s in text.split("\n")), default=0),
        "dg": digits,
        "ln": len(LONGNUM_RE.findall(maths)),
        # the longest run of digits in a numeric literal (digits in names such as h123 are left out, and
        # 3.25 is the two runs 3 and 25); of several with that many digits, the largest
        "mx": max((run for lit in LITERAL_RE.findall(maths) for run in lit.split(".")), key=lambda x: (len(x), x), default=""),
        "nl": len(LITERAL_RE.findall(maths)),
        # the decimal literal (one with a point, such as 3.25) with the most digits; of several, the largest
        "mxd": max((lit for lit in LITERAL_RE.findall(maths) if "." in lit), key=lambda x: (len(x) - 1, float(x)), default=""),
        "nt": len(NOTATION_RE.findall(nocomment)),
        "ntl": NOTATION_RE.findall(nocomment).count("local"),
        "mc": len(MACRO_RE.findall(nocomment)),
        "nb": len(set(LITERAL_RE.findall(maths)) - {"0", "1", "2"}),  # distinct literals other than 0, 1 and 2
        "na": len(NONASCII_RE.findall(nocomment)),
        "cb": comment_bytes,
        "lc": code_lines,
        "doc": doc,
        "cl": sum(len(m.encode()) for m in CLUMP_RE.findall(text)),  # bytes of merge records
        "d": dict(decls),
        "n": names,
        "hb": max(heartbeats, default=0),
        "hbn": len(heartbeats),
        "i": imports,
        "ns": NAMESPACE_RE.findall(nocomment)[:4],
        "t": dict(tactics),
        "sh": shape_hash,
        "fc": [len(rx.findall(nocomment)) for _name, rx in FIELD_RES],
        "tm": sum(1 << t for t, rx in enumerate(TERM_RES) if rx.search(nocomment)),
        "k": kind,
        # most frequent capitalised identifiers, used as features by the field classifier
        "tk": Counter(CAP_IDENT_RE.findall(nocomment)).most_common(40),
    }
    opens = Counter()
    for line in OPEN_RE.findall(nocomment):
        for tok in line.split():
            if tok in ("in", "scoped", "hiding", "renaming"):
                break
            if tok[0].isalpha():
                opens[tok] += 1
    idents = Counter(CAP_IDENT_RE.findall(nocomment))
    return row, opens, idents, raw


def compress_after(raw, prev_raw):
    """Compressed size of `raw` when the compressor has already seen the previous
    file in the same directory. Much smaller than the plain compressed size means
    the file mostly repeats its neighbour."""
    if not prev_raw:
        return -1
    comp = zlib.compressobj(6, zlib.DEFLATED, 15, zdict=prev_raw[-32768:])
    return len(comp.compress(raw) + comp.flush())


def scan_group(args):
    root, group, rels = args
    rows = []
    opens, idents, namespaces = Counter(), Counter(), Counter()
    prev_dir, prev_raw = None, b""
    for rel in rels:
        if os.path.dirname(rel) != prev_dir:
            prev_dir, prev_raw = os.path.dirname(rel), b""
        row, o, i, prev_raw = scan_file(root, rel, prev_raw)
        rows.append(row)
        opens.update(o)
        idents.update(i)
        namespaces.update(row["ns"])
    summary = {
        "opens": opens.most_common(40),
        "idents": idents.most_common(150),
        "namespaces": namespaces.most_common(25),
    }
    return group, rows, summary


def main():
    root, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    groups = defaultdict(list)
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name.endswith(".lean"):
                rel = os.path.relpath(os.path.join(dirpath, name), root)
                parts = rel.split(os.sep)
                groups["/".join(parts[:-1][:GROUP_DEPTH])].append(rel)
    tasks = []
    for group, rels in groups.items():
        rels.sort()
        for start in range(0, len(rels), 2000):
            tasks.append((root, group, rels[start:start + 2000]))
    summaries = defaultdict(lambda: {"opens": Counter(), "idents": Counter(), "namespaces": Counter()})
    count = 0
    # half the cores by default, so the machine stays usable; SCAN_WORKERS overrides it
    workers = int(os.environ.get("SCAN_WORKERS") or max(1, (os.cpu_count() or 2) // 2))
    with Pool(workers) as pool, open(os.path.join(out, "files.jsonl"), "w") as fh:
        for group, rows, summary in pool.imap_unordered(scan_group, tasks):
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
            count += len(rows)
            for key in ("opens", "idents", "namespaces"):
                summaries[group][key].update(dict(summary[key]))
    merged = {
        group: {
            "opens": s["opens"].most_common(40),
            "idents": s["idents"].most_common(150),
            "namespaces": s["namespaces"].most_common(25),
        }
        for group, s in summaries.items()
    }
    with open(os.path.join(out, "groups.json"), "w") as fh:
        json.dump(merged, fh, ensure_ascii=False)
    print(f"scanned {count} files in {len(groups)} groups")


if __name__ == "__main__":
    main()
