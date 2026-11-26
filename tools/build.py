#!/usr/bin/env python3
"""Build dist/expense-tracker.zip and dist/expense-tracker.skill from expense-tracker/.

Usage: python3 tools/build.py          # rebuild
       python3 tools/build.py --check  # fail if VERSION, SKILL.md and dist disagree (for CI)

The zip holds the expense-tracker/ folder (what Claude.ai's Customize > Skills upload wants).
The .skill file is the same zip under the name Claude's skill installer expects.
Builds are reproducible: fixed timestamps and sorted entries, so --check compares bytes.
"""
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "expense-tracker"
SRC = os.path.join(ROOT, NAME)
DIST = os.path.join(ROOT, "dist")
SKIP = re.compile(r"(__pycache__|\.pyc$|\.DS_Store$)")


def files():
    out = []
    for d, dirs, fs in os.walk(SRC):
        dirs[:] = sorted(x for x in dirs if not SKIP.search(x))
        out += [os.path.join(d, f) for f in sorted(fs) if not SKIP.search(f)]
    return sorted(out)


def build_bytes():
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files():
            arc = os.path.join(NAME, os.path.relpath(p, SRC)).replace(os.sep, "/")
            info = zipfile.ZipInfo(arc, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o755 if p.endswith(".py") else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, open(p, "rb").read())
    return buf.getvalue()


def versions():
    v = open(os.path.join(SRC, "VERSION")).read().strip()
    m = re.search(r"^Version: (\S+)", open(os.path.join(SRC, "SKILL.md")).read(), re.M)
    return v, m and m.group(1)


def main():
    v, sv = versions()
    if v != sv:
        sys.exit(f"VERSION says {v} but SKILL.md says {sv}")
    if not re.search(rf"^## {re.escape(v)} ", open(os.path.join(ROOT, "CHANGELOG.md")).read(), re.M):
        sys.exit(f"CHANGELOG.md has no '## {v}' entry")
    data = build_bytes()
    targets = [os.path.join(DIST, f"{NAME}.zip"), os.path.join(DIST, f"{NAME}.skill")]
    if "--check" in sys.argv:
        stale = [t for t in targets if not os.path.exists(t) or open(t, "rb").read() != data]
        if stale:
            sys.exit("dist is out of date, run python3 tools/build.py: " + ", ".join(os.path.relpath(t, ROOT) for t in stale))
        print(f"dist matches {NAME}/ (v{v})")
        return
    os.makedirs(DIST, exist_ok=True)
    for t in targets:
        open(t, "wb").write(data)
    print(f"built v{v}: {len(files())} files, {len(data) // 1024} KB")


if __name__ == "__main__":
    main()
