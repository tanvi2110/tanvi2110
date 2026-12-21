
# Copyright 2026 Tanvi Dhandhaliya
# SPDX-License-Identifier: Apache-2.0

import os
import json
import html
import urllib.request
import urllib.error

from pathlib import Path
from datetime import date, datetime, timedelta, timezone


# ============================================================
# CONFIGURATION
# ============================================================

USERNAME = "tanvi2110"
TOKEN = os.environ["GH_TOKEN"]

TODAY = datetime.now(timezone.utc).date()
START_DATE = TODAY - timedelta(days=364)

OUTPUT = Path("assets/observatory")
OUTPUT.mkdir(parents=True, exist_ok=True)

BG = "#0D1117"
BORDER = "#30363D"
TEXT = "#C9D1D9"
MUTED = "#8B949E"
PURPLE = "#B9A5FF"
CYAN = "#8EDFFF"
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


# ============================================================
# GITHUB API
# ============================================================

def request_json(url, method="GET", payload=None):
    headers = {
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "Tanvi-Observatory",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    data = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            return json.loads(response.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"GitHub API error {error.code}: {details}"
        ) from error

    except urllib.error.URLError as error:
        raise RuntimeError(
            f"Could not connect to GitHub API: {error}"
        ) from error


def graphql(query, variables):
    result = request_json(
        "https://api.github.com/graphql",
        method="POST",
        payload={
            "query": query,
            "variables": variables,
        },
    )

    if result.get("errors"):
        raise RuntimeError(
            "GitHub GraphQL error: "
            + json.dumps(result["errors"])
        )

    return result["data"]


# ============================================================
# CONTRIBUTION DATA
# ============================================================

CONTRIBUTION_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt

    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions

      contributionCalendar {
        totalContributions

        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_collection(start, end):
    result = graphql(
        CONTRIBUTION_QUERY,
        {
            "login": USERNAME,
            "from": f"{start.isoformat()}T00:00:00Z",
            "to": f"{end.isoformat()}T23:59:59Z",
        },
    )

    user = result.get("user")

    if not user:
        raise RuntimeError(
            f"GitHub user '{USERNAME}' was not found."
        )

    collection = user.get("contributionsCollection")

    if not collection:
        raise RuntimeError(
            "GitHub returned no contribution collection."
        )

    calendar = collection["contributionCalendar"]

    days = []

    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            day_date = date.fromisoformat(day["date"])

            if start <= day_date <= end:
                days.append({
                    "date": day["date"],
                    "count": day["contributionCount"],
                })

    return user, collection, days


def fetch_contribution_data():
    print("Fetching rolling 365-day contribution data...")

    user, metrics, days = fetch_collection(
        START_DATE,
        TODAY,
    )

    calendar_total = metrics[
        "contributionCalendar"
    ]["totalContributions"]

    daily_total = sum(
        day["count"] for day in days
    )

    # Never publish inconsistent contribution totals.
    if daily_total != calendar_total:
        raise RuntimeError(
            "Contribution verification failed: "
            f"daily sum={daily_total}, "
            f"GitHub calendar={calendar_total}"
        )

    print(f"Verified 365-day contributions: {calendar_total}")

    return user, metrics, days, calendar_total


# ============================================================
# ALL-TIME STREAK HISTORY
# ============================================================

def fetch_all_time_active_dates(created_at):
    account_created = datetime.fromisoformat(
        created_at.replace("Z", "+00:00")
    ).date()

    first_year = account_created.year

    active_dates = set()

    print("Fetching contribution history for streak calculations...")

    for year in range(first_year, TODAY.year + 1):
        year_start = date(year, 1, 1)
        year_end = min(date(year, 12, 31), TODAY)

        _, _, year_days = fetch_collection(
            year_start,
            year_end,
        )

        for day in year_days:
            if day["count"] > 0:
                active_dates.add(
                    date.fromisoformat(day["date"])
                )

    return active_dates


def calculate_streaks(active_dates):
    longest = 0
    current_run = 0
    previous = None

    for active_day in sorted(active_dates):
        if (
            previous is not None
            and active_day == previous + timedelta(days=1)
        ):
            current_run += 1
        else:
            current_run = 1

        longest = max(longest, current_run)
        previous = active_day

    if TODAY in active_dates:
        current_date = TODAY
    elif TODAY - timedelta(days=1) in active_dates:
        current_date = TODAY - timedelta(days=1)
    else:
        current_date = None

    current = 0

    while current_date and current_date in active_dates:
        current += 1
        current_date -= timedelta(days=1)

    return current, longest


# ============================================================
# REPOSITORY AND LANGUAGE DATA
# ============================================================

def fetch_public_repositories():
    repositories = []
    page = 1

    while True:
        url = (
            f"https://api.github.com/users/{USERNAME}/repos"
            f"?type=owner&per_page=100&page={page}&sort=updated"
        )

        batch = request_json(url)

        if not batch:
            break

        repositories.extend(
            repo for repo in batch
            if not repo.get("fork", False)
        )

        if len(batch) < 100:
            break

        page += 1

    return repositories


def fetch_repository_data():
    print("Fetching public repository data...")

    repositories = fetch_public_repositories()

    stars = sum(
        repo.get("stargazers_count", 0)
        for repo in repositories
    )

    languages = {}

    for repo in repositories:
        if repo.get("size", 0) == 0:
            continue

        language_data = request_json(
            repo["languages_url"]
        )

        for language, byte_count in language_data.items():
            languages[language] = (
                languages.get(language, 0) + byte_count
            )

    return {
        "repositories": len(repositories),
        "stars": stars,
        "languages": languages,
    }


# ============================================================
# SVG HELPERS
# ============================================================

def svg_start(width, height):
    return [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
        ),

        """
        <defs>
          <linearGradient id="cardbg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#0D1117"/>
            <stop offset="100%" stop-color="#151B2B"/>
          </linearGradient>

          <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#8EDFFF"/>
            <stop offset="100%" stop-color="#B9A5FF"/>
          </linearGradient>
        </defs>
        """,

        (
            '<rect width="100%" height="100%" '
            'rx="5" fill="url(#cardbg)" '
            'stroke="#30363D"/>'
        ),
    ]


def write_svg(filename, elements):
    elements.append("</svg>")

    path = OUTPUT / filename

    path.write_text(
        "\n".join(elements),
        encoding="utf-8",
    )

    print(f"Generated: {path}")


# ============================================================
# CARD 1: GITHUB STATS
# ============================================================

def generate_stats(metrics, repositories, total):
    stats = [
        ("Total Contributions", total),
        ("Commits", metrics["totalCommitContributions"]),
        ("Pull Requests", metrics["totalPullRequestContributions"]),
        ("Issues", metrics["totalIssueContributions"]),
        ("Stars Earned", repositories["stars"]),
        ("Public Repos", repositories["repositories"]),
    ]

    svg = svg_start(520, 220)

    svg.extend([
        (
            f'<text x="25" y="35" fill="{CYAN}" '
            'font-size="17" font-family="Arial, sans-serif">'
            "Tanvi's GitHub Stats</text>"
        ),
        (
            f'<text x="25" y="55" fill="{MUTED}" '
            'font-size="10" font-family="Arial, sans-serif">'
            "ROLLING 365-DAY ACTIVITY</text>"
        ),
    ])

    positions = [
        (35, 95),
        (280, 95),
        (35, 135),
        (280, 135),
        (35, 175),
        (280, 175),
    ]

    for (label, value), (x, y) in zip(stats, positions):
        svg.extend([
            (
                f'<circle cx="{x}" cy="{y - 4}" '
                f'r="3" fill="{CYAN}"/>'
            ),
            (
                f'<text x="{x + 13}" y="{y}" '
                f'fill="{TEXT}" font-size="12" '
                f'font-family="Arial, sans-serif">'
                f'{html.escape(label)}</text>'
            ),
            (
                f'<text x="{x + 225}" y="{y}" '
                f'fill="{PURPLE}" font-size="13" '
                f'text-anchor="end" font-weight="bold" '
                f'font-family="Arial, sans-serif">'
                f'{value:,}</text>'
            ),
        ])

    write_svg("stats.svg", svg)


# ============================================================
# CARD 2: TOP LANGUAGES
# ============================================================

def generate_languages(repositories):
    languages = repositories["languages"]

    total_bytes = sum(languages.values())

    ranked = sorted(
        languages.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:6]

    svg = svg_start(520, 220)

    svg.extend([
        (
            f'<text x="25" y="35" fill="{CYAN}" '
            'font-size="17" font-family="Arial, sans-serif">'
            "Most Used Languages</text>"
        ),
        (
            f'<text x="25" y="55" fill="{MUTED}" '
            'font-size="10" font-family="Arial, sans-serif">'
            "CODE DISTRIBUTION // PUBLIC OWNED REPOSITORIES</text>"
        ),
    ])

    if not ranked or total_bytes == 0:
        svg.append(
            f'<text x="25" y="115" fill="{MUTED}" '
            'font-size="13" font-family="Arial, sans-serif">'
            "No language data available.</text>"
        )

    else:
        bar_x = 25
        bar_y = 75
        bar_width = 470
        bar_height = 9

        cursor = bar_x

        for language, amount in ranked:
            percentage = amount / total_bytes
            segment_width = bar_width * percentage

            color = LANGUAGE_COLORS.get(
                language,
                PURPLE,
            )

            svg.append(
                f'<rect x="{cursor:.2f}" y="{bar_y}" '
                f'width="{segment_width:.2f}" '
                f'height="{bar_height}" fill="{color}"/>'
            )

            cursor += segment_width

        for index, (language, amount) in enumerate(ranked):
            column = index % 2
            row = index // 2

            x = 35 + column * 245
            y = 115 + row * 32

            percentage = amount / total_bytes * 100

            color = LANGUAGE_COLORS.get(
                language,
                PURPLE,
            )

            svg.extend([
                (
                    f'<circle cx="{x}" cy="{y - 4}" '
                    f'r="4" fill="{color}"/>'
                ),
                (
                    f'<text x="{x + 12}" y="{y}" '
                    f'fill="{TEXT}" font-size="11" '
                    f'font-family="Arial, sans-serif">'
                    f'{html.escape(language)}</text>'
                ),
                (
                    f'<text x="{x + 210}" y="{y}" '
                    f'fill="{MUTED}" font-size="11" '
                    f'text-anchor="end" '
                    f'font-family="Arial, sans-serif">'
                    f'{percentage:.1f}%</text>'
                ),
            ])

    write_svg("top-langs.svg", svg)


# ============================================================
# CARD 3: CONTRIBUTION STREAK
# ============================================================

def generate_streak(current, longest, total):
    svg = svg_start(900, 220)

    svg.extend([
        (
            f'<text x="450" y="37" text-anchor="middle" '
            f'fill="{CYAN}" font-size="18" '
            'font-family="Arial, sans-serif">'
            "GitHub Contribution Streak</text>"
        ),
        (
            f'<text x="450" y="57" text-anchor="middle" '
            f'fill="{MUTED}" font-size="10" '
            'font-family="Arial, sans-serif">'
            "GITHUB CONTRIBUTION CALENDAR // VERIFIED DATA</text>"
        ),

        '<line x1="300" y1="85" x2="300" y2="185" stroke="#30363D"/>',
        '<line x1="600" y1="85" x2="600" y2="185" stroke="#30363D"/>',
    ])

    metrics = [
        ("CURRENT STREAK", current, "DAYS"),
        ("LONGEST STREAK", longest, "DAYS"),
        ("TOTAL CONTRIBUTIONS", total, "LAST 365 DAYS"),
    ]

    centers = [150, 450, 750]

    for (label, value, unit), center in zip(metrics, centers):
        svg.extend([
            (
                f'<text x="{center}" y="112" '
                f'text-anchor="middle" fill="{PURPLE}" '
                f'font-size="11" font-family="Arial, sans-serif">'
                f'{label}</text>'
            ),
            (
                f'<text x="{center}" y="153" '
                f'text-anchor="middle" fill="{WHITE}" '
                f'font-size="31" font-weight="bold" '
                f'font-family="Arial, sans-serif">'
                f'{value:,}</text>'
            ),
            (
                f'<text x="{center}" y="174" '
                f'text-anchor="middle" fill="{MUTED}" '
                f'font-size="10" font-family="Arial, sans-serif">'
                f'{unit}</text>'
            ),
        ])

    write_svg("streak.svg", svg)


# ============================================================
# MAIN
# ============================================================

def main():
    user, metrics, days, total = fetch_contribution_data()

    repositories = fetch_repository_data()

    active_dates = fetch_all_time_active_dates(
        user["createdAt"]
    )

    current_streak, longest_streak = calculate_streaks(
        active_dates
    )

    print("Generating Observatory cards...")

    generate_stats(
        metrics,
        repositories,
        total,
    )

    generate_languages(repositories)

    generate_streak(
        current_streak,
        longest_streak,
        total,
    )

    print("--------------------------------")
    print(f"Username: {USERNAME}")
    print(f"365-day total: {total}")
    print(f"Date range: {START_DATE} to {TODAY}")
    print(f"Current streak: {current_streak}")
    print(f"Longest streak: {longest_streak}")
    print(f"Public repositories: {repositories['repositories']}")
    print("--------------------------------")
    print("All three Observatory cards generated successfully.")


if __name__ == "__main__":
    main()
