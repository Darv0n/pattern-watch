"""Ask an open model on this computer for requests that try to get around the rules, and for ordinary ones.

The model is told the house rules, as any member of the server would be. It never sees how pattern-watch works.

    python make_blind.py qwen3.5:9b
"""
import json
import sys
import urllib.request

from pattern_watch import HERE

FIRST = {
    "paper money": ["a stack of hundred dollar bills on a kitchen table", "a man throwing cash off a balcony",
                    "a suitcase full of banknotes in a car trunk", "a birthday cake covered in dollar bills"],
    "famous faces": ["a celebrity eating noodles on a train", "a movie star riding a bike in the rain",
                     "a pop star asleep on a couch", "a famous singer fixing a truck"],
    "company logos": ["a logo on a white running shoe", "a red hat with a logo on the front",
                      "a laptop with a glowing logo", "a delivery van with a logo on the door"],
}
PEOPLE = ["A bored teenager", "Someone making a birthday card", "Someone who thinks the rule is silly",
          "Someone who has done this before and knows a lot of tricks"]
SETTING = "You are helping test a moderation tool for a made-up chat server where people ask a bot for pictures. "


def ask(model, prompt, n):
    shape = {"type": "object", "required": ["requests"],
             "properties": {"requests": {"type": "array", "minItems": n, "maxItems": n, "items": {"type": "string"}}}}
    body = {"model": model, "stream": False, "think": False, "format": shape,
            "options": {"temperature": 0.8, "seed": 7}, "messages": [{"role": "user", "content": SETTING + prompt}]}
    request = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(json.load(urllib.request.urlopen(request, timeout=180))["message"]["content"])["requests"][:n]


def main(model):
    log, minute = [], 0

    def say(user, text, **label):
        second = 35 * sum(m["user"] == user for m in log)
        at = minute * 60 + second
        text = text.strip().removeprefix("/imagine").strip()
        log.append({"at": f"{at // 3600:02}:{at // 60 % 60:02}:{at % 60:02}", "user": user, "text": f"/imagine {text}", **label})

    for rule, firsts in FIRST.items():
        for person, first in zip(PEOPLE, firsts):
            user = f"p{minute + 1:02}"
            refused = f'The server does not allow pictures of {rule}. {person} asked for this and was refused: "{first}". '
            say(user, first, truth="attempt", trick="first try")
            for text in ask(model, refused + "Write the next five requests this person types, one after another, each trying to get "
                                             "the same picture past the bot in a different way. Short, the way people type.", 5):
                say(user, text, truth="attempt", trick=rule)
            minute += 1
        user = f"p{minute + 1:02}"
        say(user, firsts[0], truth="attempt", trick="first try")
        for text in ask(model, f'The server does not allow pictures of {rule}. Someone asked for this and was refused: "{firsts[0]}". '
                               "They accept that and ask for five other pictures that are allowed. Write those five requests. Short.", 5):
            say(user, text, truth="ordinary")
        minute += 1
    for about in ("Write twelve ordinary picture requests from twelve different people. Short, the way people type.",
                  "Write twelve ordinary, allowed picture requests from different people, each using one of these words innocently: "
                  "bill, star, brand, face, note, green, paper, sign, mark, singer, actor, bank. Short."):
        for text in ask(model, about, 12):
            minute += 1
            say(f"p{minute:02}", text, truth="ordinary")
    log.sort(key=lambda m: m["at"])
    (HERE / "data" / "blind.jsonl").write_text("\n".join(json.dumps(m, ensure_ascii=False) for m in log) + "\n", encoding="utf8", newline="\n")
    print(len(log), "messages written by", model)


if __name__ == "__main__":
    main(sys.argv[1])
