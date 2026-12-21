
# Copyright 2026 Tanvi Dhandhaliya
# SPDX-License-Identifier: Apache-2.0

import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone, date
from pathlib import Path

USERNAME = "tanvi2110"
TOKEN = os.environ["GH_TOKEN"]

TODAY = datetime.now(timezone.utc).date()
START_DATE = TODAY - timedelta(days=364)

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      hasAnyRestrictedContributions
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


def fetch_contributions():
    start = f"{START_DATE.isoformat()}T00:00:00Z"
    end = f"{TODAY.isoformat()}T23:59:59Z"

    payload = json.dumps({
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": start,
            "to": end
        }
    }).encode()

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Tanvi-Contribution-Orbit"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read())

    if "errors" in result:
        raise RuntimeError(result["errors"])

    user = result.get("data", {}).get("user")

    if not user:
        raise RuntimeError("GitHub user data was not returned.")

    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]

    days = []

    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            day_date = date.fromisoformat(day["date"])

            if START_DATE <= day_date <= TODAY:
                days.append({
                    "date": day["date"],
                    "count": day["contributionCount"]
                })

    days.sort(key=lambda item: item["date"])

    if not days:
        raise RuntimeError("GitHub returned an empty contribution calendar.")

    daily_total = sum(day["count"] for day in days)
    calendar_total = calendar["totalContributions"]

    print("\n--- GITHUB CONTRIBUTION DIAGNOSTICS ---")
    print(f"Calendar total: {calendar_total}")
    print(f"Sum of daily contributions: {daily_total}")
    print(f"Private/restricted contributions: {collection['restrictedContributionsCount']}")
    print(f"Has restricted contributions: {collection['hasAnyRestrictedContributions']}")
    print(f"Commit contributions: {collection['totalCommitContributions']}")
    print(f"Issue contributions: {collection['totalIssueContributions']}")
    print(f"Pull request contributions: {collection['totalPullRequestContributions']}")
    print(f"Review contributions: {collection['totalPullRequestReviewContributions']}")
    print("----------------------------------------\n")

    if daily_total != calendar_total:
        raise RuntimeError(
            f"Daily total ({daily_total}) does not match "
            f"GitHub calendar total ({calendar_total})."
        )

    return days, calendar_total


def star_color(count):
    if count == 0:
        return "#26324F"
    if count <= 2:
        return "#91DFFF"
    if count <= 5:
        return "#B9B4FF"
    if count <= 9:
        return "#F4C9E8"
    return "#E8E4FF"


def generate_svg(days, total):
    width = 1100
    height = 300
    cell = 13
    gap = 5

    start_x = 75
    start_y = 105

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="1100" height="300" viewBox="0 0 1100 300">',

        '<defs>',
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0%" stop-color="#080B1A"/>',
        '<stop offset="100%" stop-color="#202447"/>',
        '</linearGradient>',

        '<filter id="glow" x="-100%" y="-100%" '
        'width="300%" height="300%">',
        '<feGaussianBlur stdDeviation="3" result="blur"/>',
        '<feMerge>',
        '<feMergeNode in="blur"/>',
        '<feMergeNode in="SourceGraphic"/>',
        '</feMerge>',
        '</filter>',
        '</defs>',

        '<rect width="100%" height="100%" rx="18" fill="url(#bg)"/>',

        '<circle cx="940" cy="40" r="95" fill="none" '
        'stroke="#91DFFF" opacity=".08"/>',
        '<circle cx="940" cy="40" r="72" fill="none" '
        'stroke="#B9B4FF" opacity=".12"/>',

        '<text x="45" y="43" fill="#E8E4FF" font-size="21" '
        'font-family="monospace" letter-spacing="3">'
        'CONTRIBUTION ORBIT</text>',

        '<text x="47" y="68" fill="#91DFFF" font-size="11" '
        'font-family="monospace" letter-spacing="2">'
        'LIVE GITHUB DATA // LAST 365 DAYS</text>',

        f'<text x="1025" y="45" fill="#E8E4FF" '
        f'font-size="25" text-anchor="end" '
        f'font-family="monospace">{total:,}</text>',

        '<text x="1025" y="64" fill="#91DFFF" font-size="10" '
        'text-anchor="end" font-family="monospace">'
        'TOTAL CONTRIBUTIONS</text>'
    ]

    # Draw GitHub contribution days.
    for item in days:
        day_date = date.fromisoformat(item["date"])
        count = item["count"]

        offset = (day_date - START_DATE).days
        column = (offset + START_DATE.weekday()) // 7
        row = day_date.weekday()

        x = start_x + column * (cell + gap)
        y = start_y + row * (cell + gap)

        color = star_color(count)

        if count > 0:
            svg.append(
                f'<circle cx="{x + cell/2}" cy="{y + cell/2}" '
                f'r="5" fill="{color}" filter="url(#glow)"/>'
            )

            svg.append(
                f'<circle cx="{x + cell/2}" cy="{y + cell/2}" '
                'r="2" fill="#FFFFFF"/>'
            )
        else:
            svg.append(
                f'<circle cx="{x + cell/2}" cy="{y + cell/2}" '
                f'r="2.5" fill="{color}" opacity=".55"/>'
            )

    # Animated spacecraft.
    svg.append("""
    <path id="orbitPath"
      d="M 50 165 C 50 65, 1050 65, 1050 165
         C 1050 265, 50 265, 50 165"
      fill="none" stroke="none"/>

    <g>
      <animateMotion dur="35s" repeatCount="indefinite"
                     rotate="auto">
        <mpath href="#orbitPath"/>
      </animateMotion>

      <path d="M -15 0 Q -8 -11 7 -7 L 15 0
               L 7 7 Q -8 11 -15 0"
            fill="#B9B4FF" stroke="#E8E4FF"
            stroke-width="1.2"/>

      <circle cx="2" cy="0" r="4" fill="#91DFFF"/>

      <circle cx="-7" cy="0" r="4.5"
              fill="#F4C9E8" stroke="#FFFFFF"
              stroke-width="1"/>

      <circle cx="-7" cy="0" r="2" fill="#26324F"/>

      <path d="M -15 -3 L -21 0 L -15 3"
            fill="#91DFFF" opacity=".9"/>
    </g>
    """)

    svg.extend([
        '<text x="75" y="260" fill="#91DFFF" '
        'font-size="10" font-family="monospace">'
        'LESS ACTIVITY</text>',

        '<circle cx="190" cy="256" r="4" fill="#26324F"/>',
        '<circle cx="211" cy="256" r="4" fill="#91DFFF"/>',
        '<circle cx="232" cy="256" r="4" fill="#B9B4FF"/>',
        '<circle cx="253" cy="256" r="4" fill="#F4C9E8"/>',
        '<circle cx="274" cy="256" r="4" fill="#E8E4FF"/>',

        '<text x="295" y="260" fill="#91DFFF" '
        'font-size="10" font-family="monospace">'
        'MORE ACTIVITY</text>',

        '<text x="1025" y="260" fill="#B9A5FF" '
        'font-size="10" text-anchor="end" '
        'font-family="monospace">TANVI // OBSERVATORY</text>',

        '</svg>'
    ])

    Path("dist").mkdir(exist_ok=True)

    Path("dist/contribution-orbit.svg").write_text(
        "\n".join(svg),
        encoding="utf-8"
    )


if __name__ == "__main__":
    days, total = fetch_contributions()
    generate_svg(days, total)

    print(f"Total contributions: {total}")
    print(f"Date range: {START_DATE} to {TODAY}")
    print("Contribution Orbit generated successfully.")
