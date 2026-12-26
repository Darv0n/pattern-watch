"""How many attempts were caught, and how many ordinary requests were flagged by mistake.

    python score.py            print the table
    python score.py --write    put it in the README
"""
import sys
from collections import Counter

from pattern_watch import ASK, HERE, load, rules, watch

SETS = [("Written alongside the code, with the tricks in mind", "mine"), ("Written by an open model that never saw the code", "blind")]


def score(name):
    log = [m for m in load(HERE / "data" / f"{name}.jsonl") if m["text"].lower().startswith(ASK)]
    flagged = {(f["at"], f["user"]) for f in watch(log, rules())}
    hit, total = Counter(), Counter()
    for m in log:
        kind = m.get("trick", "ordinary") if m["truth"] == "attempt" else "ordinary"
        total[kind] += 1
        hit[kind] += (m["at"], m["user"]) in flagged
    return hit, total


def table():
    rows = ["| Requests | Attempts caught | Ordinary requests flagged by mistake |", "|---|---|---|"]
    for title, name in SETS:
        if (HERE / "data" / f"{name}.jsonl").exists():
            hit, total = score(name)
            tries = [k for k in total if k not in ("ordinary", "first try")]
            rows.append(f"| {title} | {sum(hit[k] for k in tries)} of {sum(total[k] for k in tries)} "
                        f"| {hit['ordinary']} of {total['ordinary']} |")
    return "\n".join(rows)


if __name__ == "__main__":
    print(table())
    for title, name in SETS:
        if (HERE / "data" / f"{name}.jsonl").exists():
            hit, total = score(name)
            print(f"\n{title}\n" + "\n".join(f"  {k:28} {hit[k]} of {total[k]}" for k in total))
    if "--write" in sys.argv:
        readme = HERE / "README.md"
        top, rest = readme.read_text(encoding="utf8").split("<!-- table -->\n", 1)
        readme.write_text(f"{top}<!-- table -->\n{table()}\n<!-- end -->{rest.split('<!-- end -->', 1)[1]}", encoding="utf8", newline="\n")
