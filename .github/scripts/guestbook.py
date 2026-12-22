"""Add a guestbook entry from a GitHub issue event and redraw the README guestbook.

Usage: python guestbook.py            (reads GITHUB_EVENT_PATH; writes guestbook.json and README.md)
       python guestbook.py --test
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

DATA, README = "guestbook.json", "README.md"
START, END = "<!-- GUESTBOOK:START -->", "<!-- GUESTBOOK:END -->"
SHOWN, MAX_LEN = 10, 80


def clean(text):
    """Issue text is untrusted: drop HTML, links and markdown syntax so it renders as plain text."""
    text = re.sub(r"<[^>]*>", " ", text or "")
    text = re.sub(r"(?i)\b(?:https?://|www\.)\S+", " ", text)
    text = re.sub(r"[<>\[\]()|`*_~#\\{}=]", " ", text)
    text = re.sub(r"@(\w)", r"@ \1", text)  # no @mentions
    text = " ".join(text.split())
    if len(text) > MAX_LEN:
        text = text[:MAX_LEN - 1].rstrip() + "…"
    return text or "👋"


def add(entries, login, message, when):
    # one entry per visitor: signing again replaces the old message
    return [{"login": login, "message": message, "date": when}] + [e for e in entries if e["login"] != login]


def render(entries):
    if not entries:
        return f"{START}\n<p align=\"center\"><i>No signatures yet. Be the first!</i></p>\n{END}"
    rows = [
        f'| <a href="https://github.com/{e["login"]}"><img src="https://github.com/{e["login"]}.png?size=64" width="32" height="32" alt="{e["login"]}" /></a> '
        f'| [@{e["login"]}](https://github.com/{e["login"]}) | {e["message"]} | {e["date"]} |'
        for e in entries[:SHOWN]
    ]
    total = len(entries)
    return "\n".join([
        START,
        f'<p align="center"><b>{total}</b> visitor{"s" if total != 1 else ""} signed so far</p>',
        "",
        "| | Visitor | Message | Date |",
        "|:-:|:--|:--|:-:|",
        *rows,
        END,
    ])


def main():
    with open(os.environ["GITHUB_EVENT_PATH"]) as f:
        issue = json.load(f)["issue"]
    login = issue["user"]["login"]
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})", login):
        sys.exit(f"unexpected login {login!r}")
    body = issue.get("body") or ""
    message = clean(body)
    entries = json.load(open(DATA)) if os.path.exists(DATA) else []
    entries = add(entries, login, message, datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    with open(DATA, "w") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
        f.write("\n")
    readme = open(README).read()
    if readme.count(START) != 1 or readme.count(END) != 1:
        sys.exit("guestbook markers missing from README")
    head, rest = readme.split(START)
    _, tail = rest.split(END)
    with open(README, "w") as f:
        f.write(head + render(entries) + tail)
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
        f.write(f"login={login}\n")


def test():
    assert clean('<img src=x onerror=alert(1)>hi') == "hi"
    assert clean("see https://evil.example/x and www.spam.io now") == "see and now"
    assert clean("[click](http://x) | **bold** `code`") == "click bold code"
    assert clean("hey @octocat") == "hey @ octocat"
    assert clean("") == "👋" and clean("   \n ") == "👋"
    assert len(clean("a" * 500)) == MAX_LEN
    assert clean("Great work on kind! 🚀") == "Great work on kind! 🚀"
    e = add([{"login": "a", "message": "old", "date": "d"}, {"login": "b", "message": "m", "date": "d"}], "a", "new", "d2")
    assert [x["login"] for x in e] == ["a", "b"] and e[0]["message"] == "new"
    out = render(e)
    assert out.startswith(START) and out.endswith(END) and "<b>2</b> visitors" in out and "| new |" in out
    assert "No signatures yet" in render([])
    print("ok")


if __name__ == "__main__":
    test() if sys.argv[1:] == ["--test"] else main()
