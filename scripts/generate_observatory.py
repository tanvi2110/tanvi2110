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
            <stop offset="0%" stop-color="#080B1A"/>
            <stop offset="100%" stop-color="#202447"/>
          </linearGradient>
          <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#8EDFFF"/>
            <stop offset="100%" stop-color="#B9A5FF"/>
          </linearGradient>
        </defs>
        """,
        '<rect width="100%" height="100%" rx="16" fill="url(#background)"/>',
        '<circle cx="92%" cy="0" r="100" fill="none" stroke="#8EDFFF" opacity=".07"/>',
        '<circle cx="92%" cy="0" r="76" fill="none" stroke="#B9A5FF" opacity=".08"/>',
        (
            f'<text x="25" y="34" fill="{TEXT}" font-size="17" '
            f'font-family="monospace" letter-spacing="2">'
            f'{html.escape(title)}</text>'
        ),
        (
            f'<text x="25" y="54" fill="{CYAN}" font-size="9" '
            f'font-family="monospace" letter-spacing="1.5">'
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


def draw_metric(elements, x, y, label, value, width=150):
    elements.extend([
        (
            f'<rect x="{x}" y="{y}" width="{width}" height="69" '
            f'rx="9" fill="{PANEL}" stroke="#293451" stroke-width="1"/>'
        ),
        (
            f'<text x="{x + 13}" y="{y + 25}" fill="{MUTED}" '
            f'font-family="monospace" font-size="9" letter-spacing="1">'
            f'{html.escape(label.upper())}</text>'
        ),
        (
            f'<text x="{x + 13}" y="{y + 52}" fill="{WHITE}" '
            f'font-family="monospace" font-size="21" font-weight="bold">'
            f'{value:,}</text>'
        ),
    ])


def generate_stats(metrics, repositories):
    contributions = metrics["contributionCalendar"]["totalContributions"]

    cards = [
        ("CONTRIBUTIONS", contributions),
        ("COMMITS", metrics["totalCommitContributions"]),
        ("PULL REQUESTS", metrics["totalPullRequestContributions"]),
        ("ISSUES", metrics["totalIssueContributions"]),
        ("STARS EARNED", repositories["stars"]),
        ("PUBLIC REPOS", repositories["repositories"]),
    ]

    svg = svg_start(
        520,
        245,
        "GITHUB STATISTICS",
        "ROLLING 365-DAY ACTIVITY // LIVE API DATA",
    )

    positions = [
        (25, 72), (190, 72), (355, 72),
        (25, 153), (190, 153), (355, 153),
    ]

    for (label, value), (x, y) in zip(cards, positions):
        draw_metric(svg, x, y, label, value, 140)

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
        245,
        "LANGUAGE CONSTELLATION",
        "CODE DISTRIBUTION // OWNED PUBLIC REPOSITORIES",
    )

    if not ranked or total_bytes == 0:
        svg.append(
            f'<text x="25" y="120" fill="{MUTED}" '
            f'font-family="monospace" font-size="13">'
            f'No language data available.</text>'
        )
    else:
        for index, (language, amount) in enumerate(ranked):
            y = 83 + index * 25
            percentage = amount / total_bytes * 100
            bar_width = 265 * percentage / 100
            color = LANGUAGE_COLORS.get(language, PURPLE)

            svg.extend([
                (
                    f'<text x="25" y="{y + 4}" fill="{TEXT}" '
                    f'font-family="monospace" font-size="11">'
                    f'{html.escape(language)}</text>'
                ),
                (
                    f'<rect x="165" y="{y - 7}" width="265" height="9" '
                    f'rx="4" fill="#26324F"/>'
                ),
                (
                    f'<rect x="165" y="{y - 7}" width="{bar_width:.2f}" '
                    f'height="9" rx="4" fill="{color}"/>'
                ),
                (
                    f'<text x="490" y="{y + 4}" fill="{MUTED}" '
                    f'text-anchor="end" font-family="monospace" '
                    f'font-size="10">{percentage:.1f}%</text>'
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

    today = TODAY

    if today in active_dates:
        current_date = today
    elif today - timedelta(days=1) in active_dates:
        current_date = today - timedelta(days=1)
    else:
        current_date = None

    current = 0

    while current_date and current_date in active_dates:
        current += 1
        current_date -= timedelta(days=1)

    return current, longest, len(active_dates)


def generate_streak(days, total):
    current, longest, active_days = calculate_streaks(days)

    svg = svg_start(
        900,
        185,
        "CONTRIBUTION STREAK",
        "GITHUB CONTRIBUTION CALENDAR // SAME SOURCE AS CONTRIBUTION ORBIT",
    )

    svg.extend([
        f'<rect x="25" y="72" width="850" height="91" rx="11" fill="{PANEL}" stroke="#293451"/>',
        f'<text x="48" y="101" fill="{CYAN}" font-family="monospace" font-size="10" letter-spacing="1">TOTAL CONTRIBUTIONS</text>',
        f'<text x="48" y="143" fill="{WHITE}" font-family="monospace" font-size="36" font-weight="bold">{total:,}</text>',
    ])

    streak_metrics = [
        ("CURRENT STREAK", current),
        ("LONGEST STREAK", longest),
        ("ACTIVE DAYS", active_days),
    ]

    positions = [390, 555, 720]

    for (label, value), x in zip(streak_metrics, positions):
        svg.extend([
            f'<text x="{x}" y="112" fill="{MUTED}" font-family="monospace" font-size="9">{label}</text>',
            f'<text x="{x}" y="143" fill="{PURPLE}" font-family="monospace" font-size="25" font-weight="bold">{value:,}</text>',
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
