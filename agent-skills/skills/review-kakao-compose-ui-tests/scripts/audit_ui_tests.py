#!/usr/bin/env python3
"""Report common problems in Kakao Compose UI tests. Reads .kt files only; changes nothing.

Usage: audit_ui_tests.py [PATH ...]     (default: current directory)
Exit codes: 0 no findings, 1 findings, 2 bad usage.
"""
import functools
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {"build", ".git", ".gradle", ".idea", "node_modules"}
IGNORE = "ui-test-audit: ignore"
TOKEN = re.compile(r'"""[\s\S]*?(?:"""|\Z)|"(?:\\.|[^"\\\n])*"?|' + r"'(?:\\.[^'\n]*|[^'\\\n])'|//[^\n]*|/\*")
COMMENT_EDGE = re.compile(r"/\*|\*/")
TEST_SOURCE_SET = re.compile(r"(test|.*Test)([A-Z].*)?")
TEST_IMPORT = re.compile(r"^import (io\.github\.kakaocup\.compose|androidx\.compose\.ui\.test)\b", re.M)
IMPORT_LINE = re.compile(r"^import [^\n]*", re.M)
CONTENT_FINDER = re.compile(r"\b(on(?:All)?Nodes?With(?:Text|ContentDescription))\s*\(")
CONTENT_MATCHER = re.compile(r"\b(has(?:Text|ContentDescription)(?:Exactly)?)\s*\(")
MATCHER_ASSERT = re.compile(r"\bassert(?:Any|All)?\s*\(")
LITERAL_TAG = re.compile(r'\b(?:(?:hasTestTag|withTestTag|testTag|on(?:All)?Nodes?WithTag)\s*\(\s*|testTag\s*=\s*)"')
SLEEP = re.compile(r"\b(?:Thread|SystemClock)\.sleep\s*\(")
ASSERT = re.compile(r"\bassert\w*\s*\(")
CLASS = re.compile(r"\bclass\s+\w+\s*")
SCREEN_SUPERTYPE = re.compile(r"\s*:\s*(?:\w+\.)*ComposeScreen\s*<[^(){}]*>\s*(?=\()")
NEXT_SUPERTYPE = re.compile(r"\s*,\s*[\w.]+(?:\s*<[^(){}]*>)?\s*")
BODY = re.compile(r"\s*\{")
TAG_OBJECT = re.compile(r"\bobject\s+(\w*Tags?)\b[^{}\n]*\{")
TAG_MEMBER = re.compile(r"\b(?:val|fun)\s+(\w+)")


def blank(text):
    """Replace everything but newlines with spaces, so offsets and line numbers stay valid."""
    return re.sub(r"[^\n]", " ", text)


def clean(source):
    """Return the source without comments, and the same text with string and character contents blanked too."""
    code, bare, pos = [], [], 0
    while token := TOKEN.search(source, pos):
        start, end = token.span()
        code.append(source[pos:start])
        bare.append(source[pos:start])
        text = token[0]
        if text == "/*":  # Kotlin block comments nest
            depth = 1
            while depth and (edge := COMMENT_EDGE.search(source, end)):
                depth += 1 if edge[0] == "/*" else -1
                end = edge.end()
            end = len(source) if depth else end
        if text.startswith("/"):
            code.append(blank(source[start:end]))
            bare.append(code[-1])
        else:
            code.append(text)
            bare.append(text[0] + blank(text[1:-1]) + text[-1])
        pos = end
    return "".join(code) + source[pos:], "".join(bare) + source[pos:]


@functools.lru_cache(maxsize=4)
def bracket_ends(code, pair):
    """Map the offset of each opening bracket to the offset just past its closing one."""
    ends, stack = {}, []
    for m in re.finditer("[" + re.escape(pair) + "]", code):
        if m[0] == pair[0]:
            stack.append(m.start())
        elif stack:
            ends[stack.pop()] = m.end()
    return ends


def closing(code, start, pair):
    """Offset just past the bracket that closes the one at `start`, or the end of the file."""
    return bracket_ends(code, pair).get(start, len(code))


def spans(code, pattern, pair):
    """(start, end) of each bracketed block that opens right at the end of a match."""
    return [(m.end() - 1, closing(code, m.end() - 1, pair)) for m in pattern.finditer(code)]


def screen_bodies(code):
    """(start, end) of the body of each class that directly extends ComposeScreen."""
    for match in CLASS.finditer(code):
        pos = match.end()
        if code[pos:pos + 1] == "(":
            pos = closing(code, pos, "()")
        supertype = SCREEN_SUPERTYPE.match(code, pos)
        if not supertype:
            continue
        pos = closing(code, supertype.end(), "()")
        while other := NEXT_SUPERTYPE.match(code, pos):
            pos = other.end()
            if code[pos:pos + 1] == "(":
                pos = closing(code, pos, "()")
        if body := BODY.match(code, pos):
            yield body.end() - 1, closing(code, body.end() - 1, "{}")


def is_test(path, code):
    folders = path.parts[:-1]
    if "src" in folders:
        source_set = folders[len(folders) - folders[::-1].index("src"):][:1]
        if source_set and TEST_SOURCE_SET.fullmatch(source_set[0]):
            return True
    return bool(TEST_IMPORT.search(code))


def uses(files, owner, member):
    """True if any of the files uses the tag: qualified, or unqualified after a star import or in with(owner)."""
    chain = re.compile(rf"\b{owner}((?:\s*\.\s*\w+)+)")
    opened = re.compile(rf"^import [\w.]*\b{owner}\.(?:\w+\.)*(?:\*|{member}\b)|\bwith\s*\(\s*{owner}\b", re.M)
    unqualified = re.compile(rf"\b{member}\b")
    for bare in files:
        body = IMPORT_LINE.sub("", bare)
        qualified = any(member in re.findall(r"\w+", m[1]) for m in chain.finditer(body))
        if qualified or opened.search(bare) and unqualified.search(body):
            return True
    return False


def kotlin_files(roots):
    for root in roots:
        if root.is_file():
            yield root
        for folder, dirs, names in os.walk(root):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            paths = (Path(folder, n) for n in sorted(names) if n.endswith(".kt"))
            yield from (p for p in paths if p.is_file() and not p.is_symlink())


def audit(roots):
    files, findings = {}, []
    for path in kotlin_files(roots):
        raw = path.read_text(encoding="utf-8", errors="replace")
        code, bare = clean(raw)
        files[path] = (raw.split("\n"), code, bare, is_test(path.resolve(), code))

    def report(path, offset, rule, message):
        lines, code = files[path][:2]
        line = code.count("\n", 0, offset) + 1
        if IGNORE not in lines[line - 1]:
            findings.append((str(path), line, rule, message))

    for path, (_, code, bare, test) in files.items():
        for m in LITERAL_TAG.finditer(code):
            report(path, m.start(), "literal-tag", "test tag is a string literal; use a shared constant")
        if not test:
            continue
        asserted = spans(bare, MATCHER_ASSERT, "()")
        content = [m for m in CONTENT_MATCHER.finditer(bare) if not any(a <= m.start() < b for a, b in asserted)]
        for m in content + list(CONTENT_FINDER.finditer(bare)):
            report(path, m.start(), "content-locator", f"{m[1]} finds a node by content; use a test tag")
        for m in SLEEP.finditer(bare):
            report(path, m.start(), "sleep", "waits for time; wait for a condition")
        for start, end in screen_bodies(bare):
            for m in ASSERT.finditer(bare, start, end):
                report(path, m.start(), "assert-in-screen", "assertion inside a screen; move it to the test")

    production = [bare for _, _, bare, test in files.values() if not test]
    tests = [bare for _, _, bare, test in files.values() if test]
    for path, (_, _, bare, test) in files.items():
        for owner in () if test else TAG_OBJECT.finditer(bare):
            end = closing(bare, owner.end() - 1, "{}")
            for m in TAG_MEMBER.finditer(bare, owner.end(), end):
                if uses(tests, owner[1], m[1]) and not uses(production, owner[1], m[1]):
                    report(path, m.start(), "unapplied-tag",
                           f"{owner[1]}.{m[1]} is used by tests, but no use was found in production code")
    return sorted(set(findings))


def main(argv):
    if any(a.startswith("-") for a in argv):
        print(__doc__.strip())
        return 0 if set(argv) <= {"-h", "--help"} else 2
    roots = [Path(a) for a in argv] or [Path(".")]
    missing = [str(r) for r in roots if not r.exists()]
    if missing:
        print("No such path: " + ", ".join(missing), file=sys.stderr)
        return 2
    findings = audit(roots)
    for path, line, rule, message in findings:
        print(f"{path}:{line}: {rule} {message}")
    print(f"{len(findings)} finding(s)", file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
