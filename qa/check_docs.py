"""
Check the documentation: every relative link and image in the Markdown files points at a file
that exists, and every #heading link points at a heading in the file it names.

    python qa/check_docs.py

Web addresses (http...) are not fetched; this only checks the project's own files.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [ROOT / "README.md", ROOT / "RELEASE_NOTES.md", ROOT / "qa" / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def anchors(path: pathlib.Path) -> set[str]:
    found = set()
    for line in path.read_text().splitlines():
        match = re.match(r"#{1,6}\s+(.*)", line)
        if match:
            slug = re.sub(r"[^\w\s-]", "", match.group(1).strip().lower())
            found.add(re.sub(r"\s", "-", slug))
    return found


problems, checked = [], 0
for doc in FILES:
    in_code = False
    for number, line in enumerate(doc.read_text().splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
        if in_code:
            continue
        for target in LINK.findall(line):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            checked += 1
            name, _, fragment = target.partition("#")
            destination = (doc.parent / name).resolve() if name else doc
            where = f"{doc.relative_to(ROOT)}:{number}"
            if not destination.exists():
                problems.append(f"{where}: {target} -- no such file")
            elif fragment and destination.suffix == ".md" and fragment not in anchors(destination):
                problems.append(f"{where}: {target} -- no such heading")

print(f"{len(FILES)} documents, {checked} local links and images checked, {len(problems)} broken")
for problem in problems:
    print("  " + problem)
sys.exit(1 if problems else 0)
