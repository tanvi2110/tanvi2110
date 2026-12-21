# Copyright 2026 Tanvi Dhandhaliya
# SPDX-License-Identifier: Apache-2.0

import json
import os
import urllib.request
import html
from pathlib import Path
from datetime import date, timedelta, datetime, timezone

# Reuse the exact same contribution calculation as Contribution Orbit.
from generate_contribution_orbit import (
    USERNAME,
    TOKEN,
    TODAY,
    START_DATE,
    fetch_contributions,
)

OUTPUT = Path("assets/observatory")
OUTPUT.mkdir(parents=True, exist_ok=True)

BG = "#080B1A"
PANEL = "#10162B"
PURPLE = "#B9A5FF"
CYAN = "#8EDFFF"
TEXT = "#DDE7FF"
MUTED = "#8495B5"
WHITE = "#FFFFFF"

LANGUAGE_COLORS = {
    "Python": "#8EDFFF",
    "Java": "#B9A5FF",
    "JavaScript": "#F4D47C",
    "TypeScript": "#7CAEFF",
    "HTML": "#F49B83",
    "CSS": "#B9A5FF",
    "C": "#A8C7FF",
    "C++": "#E69BCE",
    "C#": "#B9A5FF",
    "Go": "#8EDFFF",
    "Rust": "#E6A078",
    "PHP": "#A99BFF",
    "Shell": "#9DDBB0",
    "Jupyter Notebook": "#E6A078",
    "Kotlin": "#C5A5FF",
    "Dart": "#8EDFFF",
}


def api_request(url, graphql=False, payload=None):
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "Tanvi-Observatory",
    }

    if graphql:
        headers["Content-Type"] = "application/json"

    data = json.dumps(payload).encode() if payload else None

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
    )

    with urllib.request.urlopen(request, timeout=40) as response:
        return json.loads(response.read())


def fetch_activity_metrics():
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalIssueContributions
          totalPullRequestContributions
          totalPullRequestReviewContributions
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """

    payload = {
        "query": query,
        "variables": {
            "login": USERNAME,
            "from": f"{START_DATE.isoformat()}T00:00:00Z",
            "to": f"{TODAY.isoformat()}T23:59:59Z",
        },
    }

    result = api_request(
        "https://api.github.com/graphql",
        graphql=True,
        payload=payload,
    )

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    user = result.get("data", {}).get("user")
    if not user:
        raise RuntimeError("GitHub did not return user activity data.")

    return user["contributionsCollection"]


def fetch_repositories():
    repositories = []
    page = 1

    while True:
        url = (
            f"https://api.github.com/users/{USERNAME}/repos"
            f"?type=owner&per_page=100&page={page}&sort=updated"
        )

        batch = api_request(url)
        if not batch:
            break

        repositories.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    return repositories


def fetch_repository_data():
    repositories = fetch_repositories()

    # Exclude forks from the owned-project statistics.
    owned = [repo for repo in repositories if not repo.get("fork")]

    stars = sum(repo.get("stargazers_count", 0) for repo in owned)

    language_totals = {}

    for repo in owned:
        if repo.get("size", 0) == 0:
            continue

        languages_url = repo.get("languages_url")
        if not languages_url:
            continue

        languages = api_request(languages_url)

        for language, byte_count in languages.items():
            language_totals[language] = (
                language_totals.get(language, 0) + byte_count
            )

    return {
        "repositories": len(owned),
        "stars": stars,
        "languages": language_totals,
    }



def svg_start(width, height, title, subtitle):
    return [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
        ),
        """
        <defs>
          <linearGradient id="background" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#0D1117"/>
            <stop offset="100%" stop-color="#161B2D"/>
          </linearGradient>
          <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#8EDFFF"/>
            <stop offset="100%" stop-color="#B9A5FF"/>
          </linearGradient>
        </defs>
        """,
        '<rect width="100%" height="100%" rx="12" fill="url(#background)" stroke="#30363D"/>',
        (
            f'<text x="25" y="34" fill="#E6EDF3" font-size="17" '
            f'font-family="Arial, sans-serif" font-weight="600">'
            f'{html.escape(title)}</text>'
        ),
        (
            f'<text x="25" y="55" fill="#8B949E" font-size="10" '
            f'font-family="Arial, sans-serif">'
            f'{html.escape(subtitle)}</text>'
        ),
    ]

def svg_end(elements):
    elements.append("</svg>")
    return "\n".join(elements)


def write_svg(filename, elements):
    path = OUTPUT / filename
    path.write_text(svg_end(elements), encoding="utf-8")
    print(f"Generated {path}")


def generate_stats(metrics, repositories):
    contributions = metrics["contributionCalendar"]["totalContributions"]

    cards = [
        ("Total Contributions", contributions),
        ("Commits", metrics["totalCommitContributions"]),
        ("Pull Requests", metrics["totalPullRequestContributions"]),
        ("Issues", metrics["totalIssueContributions"]),
        ("Stars Earned", repositories["stars"]),
        ("Public Repositories", repositories["repositories"]),
    ]

    svg = svg_start(
        520,
        220,
        "Tanvi's GitHub Stats",
        "GitHub activity // Rolling 365 days",
    )

    positions = [
        (25, 85), (190, 85), (355, 85),
        (25, 155), (190, 155), (355, 155),
    ]

    for (label, value), (x, y) in zip(cards, positions):
        svg.extend([
            (
                f'<circle cx="{x + 5}" cy="{y - 5}" r="3" '
                f'fill="#8EDFFF"/>'
            ),
            (
                f'<text x="{x + 16}" y="{y}" fill="#8B949E" '
                f'font-family="Arial, sans-serif" font-size="10">'
                f'{html.escape(label)}</text>'
            ),
            (
                f'<text x="{x}" y="{y + 29}" fill="#B9A5FF" '
                f'font-family="Arial, sans-serif" font-size="23" '
                f'font-weight="600">{value:,}</text>'
            ),
        ])

    write_svg("stats.svg", svg)


def generate_languages(repositories):
    languages = repositories["languages"]
    total_bytes = sum(languages.values())

    ranked = sorted(
        languages.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:6]

    svg = svg_start(
        520,
        220,
        "Most Used Languages",
        "Language distribution // Owned public repositories",
    )

    if not ranked or total_bytes == 0:
        svg.append(
            '<text x="25" y="120" fill="#8B949E" '
            'font-family="Arial, sans-serif" font-size="13">'
            'No language data available.</text>'
        )
    else:
        # Stacked language bar.
        bar_x = 25
        bar_y = 76
        bar_width = 470
        bar_height = 10
        current_x = bar_x

        for language, amount in ranked:
            percentage = amount / total_bytes
            segment_width = bar_width * percentage
            color = LANGUAGE_COLORS.get(language, "#B9A5FF")

            svg.append(
                f'<rect x="{current_x:.2f}" y="{bar_y}" '
                f'width="{segment_width:.2f}" height="{bar_height}" '
                f'fill="{color}"/>'
            )

            current_x += segment_width

        # Language legend in two columns.
        positions = [
            (25, 115), (270, 115),
            (25, 155), (270, 155),
            (25, 195), (270, 195),
        ]

        for (language, amount), (x, y) in zip(ranked, positions):
            percentage = amount / total_bytes * 100
            color = LANGUAGE_COLORS.get(language, "#B9A5FF")

            svg.extend([
                (
                    f'<circle cx="{x + 5}" cy="{y - 4}" r="4" '
                    f'fill="{color}"/>'
                ),
                (
                    f'<text x="{x + 17}" y="{y}" fill="#E6EDF3" '
                    f'font-family="Arial, sans-serif" font-size="11">'
                    f'{html.escape(language)}</text>'
                ),
                (
                    f'<text x="{x + 220}" y="{y}" fill="#8B949E" '
                    f'text-anchor="end" '
                    f'font-family="Arial, sans-serif" font-size="10">'
                    f'{percentage:.1f}%</text>'
                ),
            ])

    write_svg("top-langs.svg", svg)


def calculate_streaks(days):
    active_dates = {
        date.fromisoformat(day["date"])
        for day in days
        if day["count"] > 0
    }

    longest = 0
    current_run = 0
    previous = None

    for active_day in sorted(active_dates):
        if previous and active_day == previous + timedelta(days=1):
            current_run += 1
        else:
            current_run = 1

        longest = max(longest, current_run)
        previous = active_day

    current_date = None

    if TODAY in active_dates:
        current_date = TODAY
    elif TODAY - timedelta(days=1) in active_dates:
        current_date = TODAY - timedelta(days=1)

    current = 0

    while current_date and current_date in active_dates:
        current += 1
        current_date -= timedelta(days=1)

    return current, longest


def generate_streak(days, total):
    current, longest = calculate_streaks(days)

    svg = svg_start(
        900,
        190,
        "GitHub Streak",
        "Contribution activity // Rolling 365 days",
    )

    svg.append(
        '<rect x="20" y="75" width="860" height="90" '
        'rx="10" fill="#161B2D" stroke="#30363D"/>'
    )

    metrics = [
        ("CURRENT STREAK", current),
        ("LONGEST STREAK", longest),
        ("TOTAL CONTRIBUTIONS", total),
    ]

    positions = [165, 450, 735]

    for (label, value), x in zip(metrics, positions):
        svg.extend([
            (
                f'<text x="{x}" y="112" fill="#8B949E" '
                f'text-anchor="middle" font-family="Arial, sans-serif" '
                f'font-size="11">{label}</text>'
            ),
            (
                f'<text x="{x}" y="145" fill="#B9A5FF" '
                f'text-anchor="middle" font-family="Arial, sans-serif" '
                f'font-size="27" font-weight="600">{value:,}</text>'
            ),
        ])

    write_svg("streak.svg", svg)

def main():
    print("Fetching GitHub contribution calendar...")
    days, total = fetch_contributions()

    print("Fetching contribution categories...")
    metrics = fetch_activity_metrics()

    # Protect against accidental differences between the two queries.
    api_total = metrics["contributionCalendar"]["totalContributions"]

    if total != api_total:
        raise RuntimeError(
            f"Contribution totals do not match: "
            f"calendar={total}, metrics={api_total}"
        )

    print("Fetching public repository and language data...")
    repositories = fetch_repository_data()

    generate_stats(metrics, repositories)
    generate_languages(repositories)
    generate_streak(days, total)

    print(f"Verified contribution total: {total}")
    print(f"Date range: {START_DATE} to {TODAY}")
    print("All three Observatory cards generated successfully.")


if __name__ == "__main__":
    main()
