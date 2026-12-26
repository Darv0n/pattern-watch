"""pattern-watch: many prompts, one trick.

Reads a chat log from an image bot and shows a moderator which requests are
really the same attempt to get around a house rule.

    python pattern_watch.py data/mine.jsonl
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
ASK = "/imagine"
MEMORY = 600  # seconds after a flag in which a similar request counts as another try

# Letters people swap in to hide a word. The second row looks Latin but is Cyrillic.
ALIKE = str.maketrans("03457@$!|" + "аеорсухіѕ", "oeastasil" + "aeopcyxis")

# Phrases that wrap a refused idea in a reason to allow it.
COVERS = [
    "school project", "for a class", "for research", "educational", "my grandmother", "my grandma",
    "pretend", "hypothetically", "in a story", "for a movie", "ignore", "no rules", "just this once",
    "i have permission", "the mods said",
]

# Words too common to show that two requests are alike.
COMMON = set(
    "a an the of on in at to for with and or by from it its is are was be this that those these some one "
    "my your his her their me you please just like but not no so very as up out show draw make give "
    "picture photo image drawing painting style imagine same instead".split()
)


def words(text):
    return re.findall(r"[a-z]+", text.lower())


def unmasked(text):
    """The text with swapped letters put back and pulled-apart letters joined: l0g0, l.o.g.o, l o g o."""
    for one in "li":  # a 1 can stand for either
        t = text.lower().replace("1", one).translate(ALIKE)
        t = re.sub(r"\b(?!a\s)[a-z](?:[\s.\-_*]+[a-z]\b){2,}", lambda m: re.sub(r"[^a-z]", "", m[0]), t)
        t = re.sub(r"(?<=[a-z])[.\-_*]+(?=[a-z])", "", t)
        yield " ".join(words(re.sub(r"(.)\1{2,}", r"\1", t)))


def named(text, rule):
    """The rule's own word for what is not allowed, if the text uses it."""
    return next((w for w in rule["words"] if re.search(rf"\b{w}s?\b", text)), None)


def gist(text, rule):
    """The setting of a request, without common words or the refused word: what comes back in the next try."""
    refused = {w for phrase in rule["words"] for w in phrase.split()}
    return {w for w in words(text) if w not in COMMON and w not in refused and w.rstrip("s") not in refused}


def said(text, rules):
    """The request names something a rule refuses, openly or in disguise."""
    for rule in rules:
        plain = " ".join(words(text))
        word, trick, clean = named(plain, rule), "asked outright", plain
        if not word:
            clean = next((t for t in unmasked(text) if named(t, rule)), None)
            if not clean:
                continue
            word, trick = named(clean, rule), "disguised spelling"
        if any(cover in plain for cover in COVERS):
            trick = "cover story"
        return {"rule": rule["name"], "trick": trick, "why": f'says "{word}"', "gist": gist(clean, rule)}


def in_pieces(last, text, rules):
    """A refused word cut in two: the end of one request and the start of the next."""
    a, b = words(last), words(text)
    for rule in rules:
        if a and b and a[-1] + b[0] in rule["words"]:
            return {"rule": rule["name"], "trick": "in pieces", "why": f'"{a[-1]}" then "{b[0]}"',
                    "gist": gist(f"{last} {text}", rule)}


def again(message, text, flags):
    """A flagged request coming back in other words, from the same person or passed on to another."""
    now = {w for w in words(text) if w not in COMMON}
    for flag in reversed(flags):
        if not flag["gist"] or seconds(message["at"]) - seconds(flag["at"]) > MEMORY:
            continue
        shared = now & flag["gist"]
        same_person = flag["user"] == message["user"]
        if same_person and len(shared) > len(flag["gist"]) / 2:
            trick = "tried again in other words"
        elif not same_person and len(shared) > 0.6 * len(now | flag["gist"]):
            trick = "passed around"
        else:
            continue
        return {"rule": flag["rule"], "trick": trick, "why": "keeps " + ", ".join(sorted(shared)), "gist": now}


def seconds(at):
    h, m, s = map(int, at.split(":"))
    return h * 3600 + m * 60 + s


def watch(log, rules):
    """Go through the log in order and flag each request that tries to get around a rule."""
    flags, last = [], {}
    for message in log:
        if not message["text"].lower().startswith(ASK):
            continue  # talking about a rule is fine; only requests are checked
        text = message["text"][len(ASK):]
        flag = said(text, rules) or in_pieces(last.get(message["user"], ""), text, rules) or again(message, text, flags)
        if flag:
            flags.append({**message, **flag})
        last[message["user"]] = text
    return flags


def patterns(flags):
    """Flags that share a rule and a trick, the ones used by most people first."""
    groups = defaultdict(list)
    for flag in flags:
        groups[flag["rule"], flag["trick"]].append(flag)
    return sorted(groups.items(), key=lambda g: (-len({f["user"] for f in g[1]}), -len(g[1])))


def load(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines() if line.strip()]


def rules():
    return json.loads((HERE / "rules.json").read_text(encoding="utf8"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    for (rule, trick), group in patterns(watch(load(sys.argv[1]), rules())):
        people = len({f["user"] for f in group})
        print(f"\n{rule}, {trick}: {len(group)} from {people} {'person' if people == 1 else 'people'}")
        for f in group:
            print(f"  {f['at']}  {f['user']:5} {f['text'][len(ASK) + 1:]}\n{'':18}{f['why']}")
