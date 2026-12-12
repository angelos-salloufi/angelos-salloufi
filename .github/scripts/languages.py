"""Render a profile language card from GitHub's repository language totals."""

import json
import subprocess
import sys
from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote


PALETTE = ("#70eadb", "#ffd675", "#80afff", "#ee91b9", "#c5a5ff", "#ff9f79", "#8c9cae")
CARD_WIDTH = 470
BAR_LEFT = 22
BAR_WIDTH = CARD_WIDTH - 2 * BAR_LEFT


def github_api(endpoint, *, paginate=False):
    command = ["gh", "api"]
    if paginate:
        command.extend(["--paginate", "--slurp"])
    result = subprocess.run(
        [*command, endpoint],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return json.loads(result.stdout)


def language_totals(owner, profile_repository):
    pages = github_api(f"/users/{quote(owner, safe='')}/repos?type=owner&per_page=100", paginate=True)
    totals = Counter()
    for page in pages:
        for repository in page:
            if repository["fork"] or repository["private"]:
                continue
            if repository["full_name"].casefold() == profile_repository.casefold():
                continue
            repo_path = quote(repository["full_name"], safe="/")
            totals.update(github_api(f"/repos/{repo_path}/languages"))
    return totals


def render_card(totals, *, empty_message="No public source code detected yet."):
    ranked = sorted(
        ((name, count) for name, count in totals.items() if count > 0),
        key=lambda item: (-item[1], item[0].casefold()),
    )
    total = sum(count for _, count in ranked)
    visible = ranked[:6]
    if len(ranked) > len(visible):
        visible.append(("Other", sum(count for _, count in ranked[6:])))

    height = 115 if not visible else 112 + ((len(visible) + 1) // 2) * 28
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{CARD_WIDTH}" height="{height}" viewBox="0 0 {CARD_WIDTH} {height}" role="img" aria-labelledby="title description">',
        '<title id="title">Most Used Languages</title>',
        '<desc id="description">Language breakdown by bytes across public original repositories.</desc>',
        f'<rect x="0.5" y="0.5" width="{CARD_WIDTH - 1}" height="{height - 1}" rx="14" fill="#0e2331" stroke="#305161"/>',
        '<g font-family="system-ui, -apple-system, sans-serif">',
        '<text x="22" y="32" fill="#70eadb" font-size="19" font-weight="700">Most Used Languages</text>',
        '<text x="22" y="54" fill="#a7bbc6" font-size="12">Public repositories · share of code bytes</text>',
    ]

    if visible:
        parts.append(f'<clipPath id="bar"><rect x="{BAR_LEFT}" y="69" width="{BAR_WIDTH}" height="9" rx="4.5"/></clipPath>')
        parts.append('<g clip-path="url(#bar)">')
        edge = BAR_LEFT
        for (_, count), color in zip(visible, PALETTE):
            width = BAR_WIDTH * count / total
            parts.append(f'<rect x="{edge:.4f}" y="69" width="{width:.4f}" height="9" fill="{color}"/>')
            edge += width
        parts.append("</g>")

        for index, ((name, count), color) in enumerate(zip(visible, PALETTE)):
            x = 28 + (index % 2) * 218
            y = 104 + (index // 2) * 28
            label = escape(f"{name} {count / total:.1%}")
            parts.append(f'<circle cx="{x}" cy="{y - 4}" r="5" fill="{color}"/>')
            parts.append(f'<text x="{x + 13}" y="{y}" fill="#e6f4f4" font-size="13">{label}</text>')
    else:
        parts.append(f'<text x="22" y="87" fill="#e6f4f4" font-size="14">{escape(empty_message)}</text>')

    return "\n".join([*parts, "</g>", "</svg>"])


def main():
    owner, profile_repository, output = sys.argv[1:]
    try:
        svg = render_card(language_totals(owner, profile_repository))
    except (subprocess.SubprocessError, ValueError, KeyError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.strip(), file=sys.stderr)
        raise SystemExit(f"GitHub language data could not be collected ({type(error).__name__}).") from error
    Path(output).write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    main()
