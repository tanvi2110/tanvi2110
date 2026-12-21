# Copyright 2026 Tanvi Dhandhaliya
# SPDX-License-Identifier: Apache-2.0
import os
import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USERNAME = "tanvi2110"
TOKEN = os.environ["GH_TOKEN"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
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
    payload = json.dumps({
        "query": QUERY,
        "variables": {"login": USERNAME}
    }).encode()

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json"
        }
    )

    with urllib.request.urlopen(request) as response:
        result = json.loads(response.read())

    if "errors" in result:
        raise RuntimeError(result["errors"])

    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return calendar["weeks"], calendar["totalContributions"]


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


def generate_svg(weeks, total):
    width = 1100
    height = 300
    cell = 13
    gap = 5
    start_x = 75
    start_y = 105

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs>',
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">',
        '<stop offset="0%" stop-color="#111A35"/>',
        '<stop offset="100%" stop-color="#202447"/>',
        '</linearGradient>',
        '<filter id="glow" x="-100%" y="-100%" width="300%" height="300%">',
        '<feGaussianBlur stdDeviation="3" result="blur"/>',
        '<feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>',
        '</filter>',
        '</defs>',
        '<rect width="100%" height="100%" rx="18" fill="url(#bg)"/>',
        '<circle cx="940" cy="40" r="95" fill="none" stroke="#91DFFF" opacity=".08"/>',
        '<circle cx="940" cy="40" r="72" fill="none" stroke="#B9B4FF" opacity=".12"/>',
        '<text x="45" y="43" fill="#E8E4FF" font-size="21" font-family="monospace" letter-spacing="3">CONTRIBUTION ORBIT</text>',
        '<text x="47" y="68" fill="#91DFFF" font-size="11" font-family="monospace" letter-spacing="2">CELESTIAL ACTIVITY MAP // LAST 365 DAYS</text>',
        f'<text x="1025" y="45" fill="#E8E4FF" font-size="25" text-anchor="end" font-family="monospace">{total:,}</text>',
        '<text x="1025" y="64" fill="#91DFFF" font-size="10" text-anchor="end" font-family="monospace">TOTAL CONTRIBUTIONS</text>',
    ]

    for week_index, week in enumerate(weeks):
        for day_index, day in enumerate(week["contributionDays"]):
            count = day["contributionCount"]
            x = start_x + week_index * (cell + gap)
            y = start_y + day_index * (cell + gap)
            color = star_color(count)

            if count > 0:
                svg.append(
                    f'<circle cx="{x + cell/2}" cy="{y + cell/2}" r="5" '
                    f'fill="{color}" filter="url(#glow)"/>'
                )
                svg.append(
                    f'<circle cx="{x + cell/2}" cy="{y + cell/2}" r="2" fill="#FFFFFF"/>'
                )
            else:
                svg.append(
                    f'<circle cx="{x + cell/2}" cy="{y + cell/2}" r="2.5" fill="{color}" opacity=".55"/>'
                )
    # Animated astronaut travelling around the contribution orbit
    svg.append("""
        <path id="astronaut-orbit"
              d="M 75 165 C 75 85, 1025 85, 1025 165
                 C 1025 245, 75 245, 75 165"
              fill="none" stroke="none"/>

        <g>
            <animateMotion
                dur="24s"
                repeatCount="indefinite"
                rotate="auto">
                <mpath href="#astronaut-orbit"/>
            </animateMotion>

            <!-- Spaceship -->
            <path d="M -15 0 Q -8 -11 7 -7
                     L 15 0 L 7 7 Q -8 11 -15 0"
                  fill="#B9B4FF"
                  stroke="#E8E4FF"
                  stroke-width="1.2"/>

            <!-- Cockpit -->
            <circle cx="2" cy="0" r="4"
                    fill="#91DFFF"/>

            <!-- Astronaut helmet -->
            <circle cx="-7" cy="0" r="4.5"
                    fill="#F4C9E8"
                    stroke="#FFFFFF"
                    stroke-width="1"/>

            <circle cx="-7" cy="0" r="2"
                    fill="#26324F"/>

            <!-- Engine glow -->
            <path d="M -15 -3 L -21 0 L -15 3"
                  fill="#91DFFF"
                  opacity=".9"/>
        </g>
    """)

  
    svg.extend([
        '<text x="75" y="260" fill="#91DFFF" font-size="10" font-family="monospace">LESS ACTIVITY</text>',
        '<circle cx="190" cy="256" r="4" fill="#26324F"/>',
        '<circle cx="211" cy="256" r="4" fill="#91DFFF"/>',
        '<circle cx="232" cy="256" r="4" fill="#B9B4FF"/>',
        '<circle cx="253" cy="256" r="4" fill="#F4C9E8"/>',
        '<circle cx="274" cy="256" r="4" fill="#E8E4FF"/>',
        '<text x="295" y="260" fill="#91DFFF" font-size="10" font-family="monospace">MORE ACTIVITY</text>',
        '<text x="1025" y="260" fill="#B9B4FF" font-size="10" text-anchor="end" font-family="monospace">TANVI // OBSERVATORY</text>',
        '</svg>'
    ])

    Path("dist").mkdir(exist_ok=True)
    Path("dist/contribution-orbit.svg").write_text("\n".join(svg), encoding="utf-8")


if __name__ == "__main__":
    weeks, total = fetch_contributions()
    generate_svg(weeks, total)
    print(f"Contribution Orbit generated: {total} contributions")
