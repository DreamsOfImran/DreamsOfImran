"""Render my recent public open-source PRs as an animated `kubectl get pods` terminal SVG.

Usage: python kubectl_pods.py <github-user> <out.svg>    (GITHUB_TOKEN optional, raises rate limit)
       python kubectl_pods.py --test
"""
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from xml.sax.saxutils import escape

MAX_PODS = 8
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
CHAR_W, LINE_H, PAD = 8.4, 22, 20  # 14px monospace
COLS = [("NAME", 30), ("READY", 8), ("STATUS", 12), ("RESTARTS", 10), ("AGE", 6)]
STATUS_COLOR = {"Running": "#9ece6a", "Completed": "#7aa2f7"}


def fetch_prs(user):
    # is:public keeps private work repos out even if the token could see them
    q = f"is:pr is:public author:{user} -user:{user}"
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
        {"q": q, "sort": "created", "order": "desc", "per_page": 50})
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "kubectl-pods-card"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    with urllib.request.urlopen(req, timeout=30) as r:
        items = json.load(r)["items"]
    # closed-without-merge PRs are hidden; search can't express "open or merged" in one query
    return [pr for pr in items if pr["state"] == "open" or pr.get("pull_request", {}).get("merged_at")][:MAX_PODS]


def age(created, now):
    s = int((now - created).total_seconds())
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if s >= size:
            return f"{s // size}{unit}"
    return f"{max(s, 0)}s"


def to_pod(pr, now):
    repo = pr["repository_url"].rsplit("/", 1)[1]
    suffix = hashlib.sha1(str(pr["id"]).encode()).hexdigest()[:5]
    name = f"{repo}-{pr['number']}-{suffix}"
    if len(name) > COLS[0][1] - 2:
        name = f"{repo[:COLS[0][1] - 10 - len(str(pr['number']))]}-{pr['number']}-{suffix}"
    if pr["state"] == "open":
        status, ready = "Running", "1/1"
    else:
        status, ready = "Completed", "0/1"
    created = datetime.fromisoformat(pr["created_at"].replace("Z", "+00:00"))
    return [name, ready, status, str(pr.get("comments", 0)), age(created, now)]


def render(pods, user):
    width = PAD * 2 + CHAR_W * sum(w for _, w in COLS)
    cmd = "kubectl get pods -n open-source"
    prompt = f"{user.lower()}@github:~$ "
    rows = [[c for c, _ in COLS]] + pods if pods else None
    body_lines = len(rows) if rows else 1
    height = 40 + PAD + LINE_H * (body_lines + 2) + PAD
    type_dur = round(len(cmd) * 0.06, 2)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height}" viewBox="0 0 {width:.0f} {height}" role="img" aria-label="kubectl get pods: recent open-source pull requests">',
        f'<rect width="100%" height="100%" rx="10" fill="#1a1b27"/>',
        '<rect width="100%" height="32" rx="10" fill="#24283b"/><rect y="22" width="100%" height="10" fill="#24283b"/>',
        '<circle cx="18" cy="16" r="6" fill="#f7768e"/><circle cx="38" cy="16" r="6" fill="#e0af68"/><circle cx="58" cy="16" r="6" fill="#9ece6a"/>',
        f'<text x="50%" y="21" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#565f89">open-source — zsh</text>',
        f'<g font-family="{FONT}" font-size="14" xml:space="preserve">',
    ]
    y = 40 + PAD + 14
    prompt_w = len(prompt) * CHAR_W
    out.append(f'<text x="{PAD}" y="{y}" fill="#bb9af7">{escape(prompt)}</text>')
    # typing effect: a cover rect slides off the command
    out.append(f'<text x="{PAD + prompt_w:.1f}" y="{y}" fill="#c0caf5">{escape(cmd)}</text>')
    cover_x = PAD + prompt_w
    out.append(f'<rect x="{cover_x:.1f}" y="{y - 15}" width="{width - cover_x:.0f}" height="20" fill="#1a1b27">'
               f'<animate attributeName="x" dur="{type_dur}s" begin="0.4s" fill="freeze" calcMode="discrete" keyTimes="{";".join(f"{i / (len(cmd) + 1):.4f}" for i in range(len(cmd) + 1))}" values="{";".join(f"{cover_x + i * CHAR_W:.1f}" for i in range(len(cmd) + 1))}"/></rect>')
    start = 0.4 + type_dur + 0.4
    if rows:
        for i, row in enumerate(rows):
            y += LINE_H
            x, cells = PAD, []
            for j, ((_, w), val) in enumerate(zip(COLS, row)):
                color = "#565f89" if i == 0 else STATUS_COLOR.get(val, "#a9b1d6") if j == 2 else "#c0caf5" if j == 0 else "#a9b1d6"
                cells.append(f'<tspan x="{x:.1f}" fill="{color}">{escape(val)}</tspan>')
                x += w * CHAR_W
            out.append(f'<text y="{y}" opacity="0">{"".join(cells)}'
                       f'<animate attributeName="opacity" from="0" to="1" dur="0.15s" begin="{start + i * 0.12:.2f}s" fill="freeze"/></text>')
        start += len(rows) * 0.12
    else:
        y += LINE_H
        out.append(f'<text x="{PAD}" y="{y}" fill="#a9b1d6" opacity="0">No resources found in open-source namespace.'
                   f'<animate attributeName="opacity" from="0" to="1" dur="0.15s" begin="{start:.2f}s" fill="freeze"/></text>')
    y += LINE_H
    out.append(f'<text x="{PAD}" y="{y}" fill="#bb9af7" opacity="0">{escape(prompt)}'
               f'<animate attributeName="opacity" from="0" to="1" dur="0.1s" begin="{start + 0.2:.2f}s" fill="freeze"/></text>')
    out.append(f'<rect x="{PAD + prompt_w:.1f}" y="{y - 14}" width="{CHAR_W:.1f}" height="18" fill="#c0caf5" opacity="0">'
               f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.01;0.5;0.51" dur="1s" begin="{start + 0.2:.2f}s" repeatCount="indefinite"/></rect>')
    out.append("</g></svg>")
    return "\n".join(out)


def test():
    now = datetime(2026, 12, 22, tzinfo=timezone.utc)
    assert age(datetime(2026, 12, 21, 21, tzinfo=timezone.utc), now) == "3h"
    assert age(datetime(2026, 12, 2, tzinfo=timezone.utc), now) == "20d"
    assert age(now, now) == "0s"
    base = {"id": 1, "number": 42, "comments": 3, "created_at": "2026-12-21T00:00:00Z",
            "repository_url": "https://api.github.com/repos/o/a-very-long-repository-name-here"}
    p = to_pod({**base, "state": "open"}, now)
    assert p[1:4] == ["1/1", "Running", "3"] and len(p[0]) <= COLS[0][1] - 2, p
    assert to_pod({**base, "state": "closed", "pull_request": {"merged_at": "x"}}, now)[2] == "Completed"
    svg = render([["a<b", "1/1", "Running", "0", "1d"]], "U")
    assert "a&lt;b" in svg and "a<b" not in svg
    assert "No resources found" in render([], "U")
    print("ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    else:
        user, out_path = sys.argv[1], sys.argv[2]
        now = datetime.now(timezone.utc)
        svg = render([to_pod(pr, now) for pr in fetch_prs(user)], user)
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w") as f:
            f.write(svg)
