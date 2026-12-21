
import os
import html
from datetime import date, timedelta

# Keep your existing imports and API/helper functions from your file.
# The following assumes these are already defined:
# OUTPUT, TODAY, START_DATE, LANGUAGE_COLORS
# api_request(), fetch_contributions()
# fetch_activity_metrics(), fetch_repository_data()

SPACE_COLORS = {
    "background": "#070B1F",
    "background_end": "#111A35",
    "panel": "#101A36",
    "border": "#263455",
    "title": "#EAF2FF",
    "text": "#DCE8FF",
    "muted": "#9AAACB",
    "cyan": "#67D5FF",
    "lavender": "#A78BFA",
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
            <stop offset="0%" stop-color="#070B1F"/>
            <stop offset="100%" stop-color="#111A35"/>
          </linearGradient>
          <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stop-color="#67D5FF"/>
            <stop offset="100%" stop-color="#A78BFA"/>
          </linearGradient>
        </defs>
        """,
        '<rect width="100%" height="100%" rx="12" fill="url(#background)" stroke="#263455"/>',
        (
            f'<text x="25" y="34" fill="#EAF2FF" font-size="17" '
            f'font-family="Arial, sans-serif" font-weight="600">'
            f'{html.escape(title)}</text>'
        ),
        (
            f'<text x="25" y="55" fill="#9AAACB" font-size="10" '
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
                f'fill="#67D5FF"/>'
            ),
            (
                f'<text x="{x + 16}" y="{y}" fill="#9AAACB" '
                f'font-family="Arial, sans-serif" font-size="10">'
                f'{html.escape(label)}</text>'
            ),
            (
                f'<text x="{x}" y="{y + 29}" fill="#A78BFA" '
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
            '<text x="25" y="120" fill="#9AAACB" '
            'font-family="Arial, sans-serif" font-size="13">'
            'No language data available.</text>'
        )
    else:
        bar_x = 25
        bar_y = 76
        bar_width = 470
        bar_height = 10
        current_x = bar_x

        for language, amount in ranked:
            percentage = amount / total_bytes
            segment_width = bar_width * percentage
            color = LANGUAGE_COLORS.get(language, "#A78BFA")

            svg.append(
                f'<rect x="{current_x:.2f}" y="{bar_y}" '
                f'width="{segment_width:.2f}" height="{bar_height}" '
                f'fill="{color}"/>'
            )

            current_x += segment_width

        positions = [
            (25, 115), (270, 115),
            (25, 155), (270, 155),
            (25, 195), (270, 195),
        ]

        for (language, amount), (x, y) in zip(ranked, positions):
            percentage = amount / total_bytes * 100
            color = LANGUAGE_COLORS.get(language, "#A78BFA")

            svg.extend([
                (
                    f'<circle cx="{x + 5}" cy="{y - 4}" r="4" '
                    f'fill="{color}"/>'
                ),
                (
                    f'<text x="{x + 17}" y="{y}" fill="#DCE8FF" '
                    f'font-family="Arial, sans-serif" font-size="11">'
                    f'{html.escape(language)}</text>'
                ),
                (
                    f'<text x="{x + 220}" y="{y}" fill="#9AAACB" '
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
        'rx="10" fill="#101A36" stroke="#263455"/>'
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
                f'<text x="{x}" y="112" fill="#9AAACB" '
                f'text-anchor="middle" font-family="Arial, sans-serif" '
                f'font-size="11">{label}</text>'
            ),
            (
                f'<text x="{x}" y="145" fill="#A78BFA" '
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
