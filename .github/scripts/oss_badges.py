"""Rewrite the Open Source Contributions badges from the owner's merged public PRs."""
import json, os, re, sys, urllib.parse, urllib.request

MIN_STARS = 500  # hides old practice/Hacktoberfest repos
EXCLUDE = {"firstcontributions/first-contributions"}  # tutorial repo, not a real contribution
# hand-picked look for known repos; others get the GitHub logo
STYLE = {
    "kubernetes-sigs/kind": ("326CE5", "kubernetes"),
    "derailed/k9s": ("00ADD8", "kubernetes"),
    "OpenWhispr/openwhispr": ("7C3AED", "electron"),
    "meshery/meshery": ("00B39F", "meshery"),
    "tofuutils/tenv": ("844FBA", "opentofu"),
}
START, END = "<!-- OSS-CONTRIB:START -->", "<!-- OSS-CONTRIB:END -->"


def api(path, token):
    req = urllib.request.Request("https://api.github.com/" + path, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def repos(user, token):
    """External public repos with a merged PR, oldest first, filtered by stars."""
    q = urllib.parse.quote(f"is:pr is:merged is:public author:{user} -user:{user}")
    items = api(f"search/issues?q={q}&sort=created&order=asc&per_page=100", token)["items"]
    names = list(dict.fromkeys(i["repository_url"].split("/repos/", 1)[1] for i in items))
    return [n for n in names if n not in EXCLUDE
            and api(f"repos/{n}", token)["stargazers_count"] >= MIN_STARS]


def esc(s):  # shields static-badge escaping
    return urllib.parse.quote(s.replace("-", "--").replace("_", "__"))


def badge(name):
    owner, repo = name.split("/")
    color, logo = STYLE.get(name, ("24292F", "github"))
    return (f'  <a href="https://github.com/{name}"><img src="https://img.shields.io/badge/'
            f'{esc(owner)}-{esc(repo)}-{color}?style=for-the-badge&logo={logo}&logoColor=white" '
            f'alt="{name}" title="{name}" /></a>')


def update(readme, names):
    block = "\n".join([START, "<p>", *map(badge, names), "</p>", END])
    new, n = re.subn(re.escape(START) + ".*?" + re.escape(END), lambda _: block, readme, flags=re.S)
    if n != 1:
        raise ValueError("OSS-CONTRIB markers not found")
    return new


if __name__ == "__main__":
    names = repos(os.environ["GITHUB_REPOSITORY_OWNER"], os.environ["GITHUB_TOKEN"])
    if not names:
        sys.exit("no repos found; refusing to empty the section")
    with open("README.md") as f:
        text = f.read()
    with open("README.md", "w") as f:
        f.write(update(text, names))
    print("\n".join(names))
