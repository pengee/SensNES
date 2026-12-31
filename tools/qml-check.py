#!/usr/bin/env python3
"""Cheap sanity check on our hand-written QML: strip comments and strings, count brackets."""
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "qml/main.qml"
s = open(path, encoding="utf-8").read()
s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
s = re.sub(r"//[^\n]*", "", s)
s = re.sub(r'"(\\.|[^"\\])*"', '""', s)
s = re.sub(r"'(\\.|[^'\\])*'", "''", s)

pairs = {"{": "}", "(": ")", "[": "]"}
stack = []
ok = True
for i, ch in enumerate(s):
    if ch in pairs:
        stack.append(ch)
    elif ch in pairs.values():
        if not stack or pairs[stack.pop()] != ch:
            line = s[:i].count("\n") + 1
            print("MISMATCH near line", line, repr(ch))
            ok = False
            break
if ok and stack:
    print("UNCLOSED:", "".join(stack))
    ok = False
print("balanced" if ok else "PROBLEM", "-", path)
sys.exit(0 if ok else 1)
