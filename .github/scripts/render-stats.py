import json
import os
import sys
import urllib.parse
import urllib.request
from collections import Counter
from html import escape
from pathlib import Path


def request(url, data=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "pamteech-profile-stats",
        "Content-Type": "application/json",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    payload = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def main():
    user = os.environ.get("PROFILE_USER", "pamteech")
    repos = []
    page = 1
    while True:
        batch = request(
            f"https://api.github.com/users/{urllib.parse.quote(user)}/repos"
            f"?type=owner&per_page=100&page={page}"
        )
        repos.extend(r for r in batch if not r.get("private") and r.get("visibility", "public") == "public")
        if len(batch) < 100:
            break
        page += 1

    languages = Counter(r["language"] for r in repos if r.get("language") and not r.get("fork"))
    query = """
    query($login: String!, $prs: String!) {
      user(login: $login) {
        contributionsCollection {
          restrictedContributionsCount
          contributionCalendar { totalContributions }
        }
      }
      prs: search(query: $prs, type: ISSUE) { issueCount }
    }
    """
    result = request("https://api.github.com/graphql", {
        "query": query,
        "variables": {"login": user, "prs": f"author:{user} type:pr is:public"},
    })
    if result.get("errors") or not result.get("data") or not result["data"].get("user"):
        raise SystemExit("Não foi possível obter as estatísticas públicas do GitHub.")
    data = result["data"]
    contributions = data["user"]["contributionsCollection"]
    public_contributions = max(
        0,
        contributions["contributionCalendar"]["totalContributions"]
        - contributions["restrictedContributionsCount"],
    )

    stats = [
        (len(repos), "Repositórios públicos", "#A855F7"),
        (public_contributions, "Contribuições públicas", "#22D3EE"),
        (data["prs"]["issueCount"], "Pull requests públicos", "#39FF88"),
    ]

    blocks = []
    for i, (value, label, color) in enumerate(stats):
        x = [24, 175, 325][i]
        blocks.append(
            f'<text x="{x}" y="86" fill="{color}" font-size="30" font-weight="700">{value}</text>'
            f'<text x="{x}" y="108" fill="#E5E7EB" font-size="11">{escape(label)}</text>'
        )

    palette = ["#A855F7", "#22D3EE", "#39FF88", "#F472B6", "#FBBF24"]
    ordered = languages.most_common()
    total = sum(languages.values())
    bars = []
    offset = 24.0
    for i, (_, count) in enumerate(ordered):
        width = 422 * count / total
        bars.append(
            f'<rect x="{offset:.2f}" y="124" width="{width:.2f}" height="6" fill="{palette[i % len(palette)]}"/>'
        )
        offset += width

    spans = [f'<tspan fill="{palette[i % len(palette)]}">{escape(name)}</tspan>'
             for i, (name, _) in enumerate(ordered[:5])]
    legend = '<tspan fill="#8B85B8">   ·   </tspan>'.join(spans)

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="470" height="165" viewBox="0 0 470 165" '
        'role="img" aria-label="Estatísticas públicas de Pam Teech">'
        '<title>Estatísticas públicas de Pam Teech</title>'
        '<rect width="470" height="165" rx="6" fill="#0D0B1E"/>'
        '<g font-family="Segoe UI, Ubuntu, DejaVu Sans, sans-serif">'
        '<text x="24" y="34" fill="#A855F7" font-size="18" font-weight="700">Estatísticas de Pam Teech (último ano)</text>'
        + "".join(blocks)
        + "".join(bars)
        + f'<text x="24" y="150" font-size="11">{legend}</text>'
        + "</g></svg>\n"
    )
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "dist-pub/stats.svg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(svg, encoding="utf-8")
    print("Card de estatísticas gerado em", dest)


if __name__ == "__main__":
    main()
