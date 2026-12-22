#!/usr/bin/env python3
"""Generate a dark-themed SVG contribution activity graph for @lewynj."""

import json
import math
import os
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "lewynj")
OUT_PATH = Path(__file__).resolve().parent.parent / "assets" / "activity-graph.svg"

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


def fetch_calendar() -> dict:
    if not sys.stdin.isatty():
        raw = sys.stdin.read().strip()
        if raw:
            return json.loads(raw)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("Set GITHUB_TOKEN or pipe contribution JSON on stdin.")

    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-graph",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode())

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    return {"total": cal["totalContributions"], "recent": days[-31:]}


def fmt_date(iso_date: str) -> str:
    return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%b %d")


def smooth_path(points: list[tuple[float, float]]) -> str:
    if not points:
        return ""
    if len(points) == 1:
        x, y = points[0]
        return f"M {x:.1f} {y:.1f}"

    d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        cx = (x0 + x1) / 2.0
        d.append(f"C {cx:.1f} {y0:.1f}, {cx:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}")
    return " ".join(d)


def build_svg(cal: dict) -> str:
    days = cal["recent"]
    total_year = cal["total"]
    counts = [d["contributionCount"] for d in days]
    total_31 = sum(counts)
    peak = max(counts) if counts else 0

    # Nice ceiling for Y-axis
    if peak <= 4:
        y_max = 4
    else:
        y_max = int(math.ceil(peak / 4.0) * 4)

    width, height = 860, 260
    pad_left, pad_right = 56, 32
    pad_top, pad_bottom = 66, 46
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    n = len(days)

    points: list[tuple[float, float]] = []
    for i, d in enumerate(days):
        x = pad_left + (plot_w * i / max(1, n - 1))
        y = pad_top + plot_h * (1.0 - (d["contributionCount"] / y_max))
        points.append((x, y))

    line_d = smooth_path(points)
    base_y = pad_top + plot_h
    area_d = f"{line_d} L {points[-1][0]:.1f} {base_y:.1f} L {points[0][0]:.1f} {base_y:.1f} Z"

    # Y-axis gridlines (5 ticks: 0, 25%, 50%, 75%, 100%)
    grid_lines = []
    for step in range(5):
        val = int(round(y_max * step / 4))
        y = pad_top + plot_h * (1.0 - step / 4.0)
        dash = ' stroke-dasharray="3 4"' if step > 0 else ""
        stroke = "#21262d" if step > 0 else "#30363d"
        grid_lines.append(
            f'    <line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" '
            f'stroke="{stroke}" stroke-width="1"{dash}/>'
        )
        grid_lines.append(
            f'    <text x="{pad_left - 12}" y="{y + 4:.1f}" text-anchor="end" fill="#6e7681" '
            f'font-family="\'JetBrains Mono\', ui-monospace, SFMono-Regular, Menlo, monospace" '
            f'font-size="10.5">{val}</text>'
        )

    # X-axis labels (every 5 days + last day)
    x_labels = []
    label_indices = sorted(set(list(range(0, n, 5)) + [n - 1]))
    # Avoid crowding the last two labels
    if len(label_indices) >= 2 and label_indices[-1] - label_indices[-2] < 3:
        label_indices.pop(-2)

    for idx in label_indices:
        x = points[idx][0]
        label = fmt_date(days[idx]["date"])
        x_labels.append(
            f'    <text x="{x:.1f}" y="{base_y + 22:.1f}" text-anchor="middle" fill="#6e7681" '
            f'font-family="\'JetBrains Mono\', ui-monospace, SFMono-Regular, Menlo, monospace" '
            f'font-size="10.5">{label}</text>'
        )

    # Data point markers
    dots = []
    for i, (x, y) in enumerate(points):
        cnt = days[i]["contributionCount"]
        if cnt > 0:
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="#a78bfa" fill-opacity="0.22"/>'
            )
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#a78bfa" stroke="#0d1117" stroke-width="1.4"/>'
            )
        else:
            dots.append(
                f'    <circle cx="{x:.1f}" cy="{y:.1f}" r="1.8" fill="#38bdf8" fill-opacity="0.45"/>'
            )

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="areaFill" x1="0" y1="{pad_top}" x2="0" y2="{base_y}" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.32"/>
      <stop offset="70%" stop-color="#1f6feb" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="lineStroke" x1="{pad_left}" y1="0" x2="{width - pad_right}" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="70%" stop-color="#58a6ff"/>
      <stop offset="100%" stop-color="#a78bfa"/>
    </linearGradient>
    <clipPath id="cardClip">
      <rect width="{width}" height="{height}" rx="10"/>
    </clipPath>
  </defs>

  <g clip-path="url(#cardClip)">
    <rect width="{width}" height="{height}" fill="#0d1117"/>

    <!-- Header bar -->
    <rect width="{width}" height="40" fill="#161b22" fill-opacity="0.85"/>
    <line x1="0" y1="40" x2="{width}" y2="40" stroke="#21262d" stroke-width="1"/>
    <circle cx="20" cy="20" r="3.5" fill="#38bdf8"/>
    <text x="34" y="24" fill="#c9d1d9" font-family="'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" font-weight="600">CONTRIBUTION_GRAPH // LAST 31 DAYS</text>
    <text x="{width - 24}" y="24" text-anchor="end" fill="#8b949e" font-family="'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace" font-size="11">
      <tspan fill="#6e7681">31D: </tspan><tspan fill="#38bdf8" font-weight="600">{total_31}</tspan>
      <tspan fill="#6e7681">  ·  PEAK: </tspan><tspan fill="#a78bfa" font-weight="600">{peak}/d</tspan>
      <tspan fill="#6e7681">  ·  YEAR: </tspan><tspan fill="#3fb950" font-weight="600">{total_year}</tspan>
    </text>

    <!-- Gridlines & Y-axis labels -->
{chr(10).join(grid_lines)}

    <!-- Area & Smooth Curve -->
    <path d="{area_d}" fill="url(#areaFill)"/>
    <path d="{line_d}" fill="none" stroke="url(#lineStroke)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>

    <!-- Data points -->
{chr(10).join(dots)}

    <!-- X-axis labels -->
{chr(10).join(x_labels)}
  </g>

  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="9.5" stroke="#30363d" stroke-width="1"/>
</svg>
"""


def main() -> None:
    cal = fetch_calendar()
    svg = build_svg(cal)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
