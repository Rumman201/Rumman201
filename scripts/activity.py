"""Draw the profile from public GitHub pages. No API key or third-party widgets."""
import re
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

USER = "Rumman201"
ROOT = Path(__file__).resolve().parents[1]
DAY = timedelta(days=1)
INK, SOFT, TEAL, BLUE = "#f0f6ff", "#adc1df", "#67efda", "#84b8ff"
LEVELS = ["#203755", "#216c82", "#229d9e", "#42d8bd", "#9affcf"]


def fetch(path):
    req = Request("https://github.com/" + path, headers={"User-Agent": USER + "-profile"})
    with urlopen(req, timeout=30) as response:
        return response.read().decode()


def calendar(query=""):
    page = fetch("users/" + USER + "/contributions" + query)
    counts = dict(re.findall(r'for="(contribution-day-component-\d+-\d+)"[^>]*>(No|[\d,]+) contributions? on', page))
    days = {}
    for tag in re.findall(r'<td\b[^>]*data-date="[^"]+"[^>]*>', page):
        fields = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        d = date.fromisoformat(fields["data-date"])
        level = int(fields["data-level"])
        count = counts.get(fields["id"])
        if count is None and level:
            raise ValueError(f"Missing contribution count on {d}")
        days[d] = (0 if count in ("No", None) else int(count.replace(",", "")), level)
    if len(days) < 360 or (max(days) - min(days)).days + 1 != len(days):
        raise ValueError("Incomplete contribution calendar")
    return days


def repositories():
    names, languages = set(), Counter()
    for page in range(1, 101):
        html = fetch(f"{USER}?tab=repositories&page={page}")
        items = set(re.findall(r'href="/' + USER + r'/([^"/]+)" itemprop="name codeRepository"', html))
        if not items or items & names:
            raise ValueError("Unexpected public repository list")
        names.update(items)
        languages.update(re.findall(r'itemprop="programmingLanguage">([^<]+)', html))
        if 'rel="next"' not in html:
            break
    if not languages:
        raise ValueError("Missing language data")
    return len(names), languages


def activity(days):
    today = max(days)
    history = {}
    for year in range(2023, today.year + 1):
        history.update(calendar(f"?from={year}-01-01&to={year}-12-31"))
    history.update(days)
    longest = run = total = 0
    last = None
    for d, (n, _) in sorted(history.items()):
        if d > today or not n:
            continue
        run = run + 1 if last and last + DAY == d else 1
        longest = max(longest, run)
        last = d
        total += n
    current = run if last and last >= today - DAY else 0
    return total, current, longest


def label(x, y, value, size=18, color=SOFT, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def frame(height, title, content):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}"
 viewBox="0 0 1000 {height}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<defs><linearGradient id="bg" x2="1" y2=".3">
<stop stop-color="#0a162c"/><stop offset="1" stop-color="#102944"/>
</linearGradient></defs>
<rect width="1000" height="{height}" rx="18" fill="url(#bg)"/>
<g font-family="Segoe UI,Arial,sans-serif">
{content}
</g>
</svg>
"""


def stats(days, repo_count, languages, streak):
    total, current, longest = streak
    annual = sum(n for n, _ in days.values())
    active = sum(n > 0 for n, _ in days.values())
    metrics = [(repo_count, "Public repos"), (annual, "Contributions"), (active, "Active days")]
    s = label(32, 41, "Year in review", 25, INK, 650)
    s += label(32, 70, min(days).strftime("%d %b %Y") + " – " + max(days).strftime("%d %b %Y"))
    for i, (value, name) in enumerate(metrics):
        x = 98 + i * 148
        s += label(x, 123, value, 38, TEAL, 700, "middle")
        s += label(x, 151, name, 18, SOFT, 400, "middle")
    s += '<path d="M500 26V162 M32 190H968" stroke="#304660" stroke-width="2"/>'
    s += label(532, 41, "Top languages", 25, INK, 650)
    s += label(532, 70, "By number of public repos with a primary language")
    x = 532
    for i, ((name, count), color) in enumerate(zip(languages.most_common(4), [TEAL, BLUE, "#b9a2ff", "#ffbe85"])):
        width = 434 * count / sum(languages.values())
        s += f'<rect x="{x:.1f}" y="91" rx="5" width="{max(1, width-3):.1f}" height="14" fill="{color}"/>'
        x += width
        s += label(532 + i * 110, 140, f"{name} {count}", 18, color, 600)
    for x, name, value in [(170, "Contributions since 2023", total), (500, "Current streak", current), (830, "Longest streak", longest)]:
        text = str(value) if x == 170 else f"{value} day" + ("" if value == 1 else "s")
        s += label(x, 246, text, 35, TEAL if x == 500 else INK, 700, "middle")
        s += label(x, 276, name, 19, SOFT, 400, "middle")
    return frame(308, f"{USER} · {repo_count} public repositories, {annual} contributions in the past year. Streaks in days: current {current}, longest {longest}.", s)


def snake(days):
    start = min(days) - timedelta(days=(min(days).weekday() + 1) % 7)
    cells = {(i // 7, i % 7): level for d, (_, level) in days.items() for i in [(d - start).days]}
    # Move left to right, making one vertical sweep per active week.
    route = [(-i, 3) for i in range(9, 0, -1)]
    for x in range(max(x for x, _ in cells) + 1):
        y = route[-1][1]
        route.append((x, y))
        targets = [row for row in range(7) if cells.get((x, row))]
        if targets:
            for target in sorted({min(targets), max(targets)}, key=lambda v: abs(v-y)):
                while y != target:
                    y += 1 if y < target else -1
                    route.append((x, y))
    route.extend((x, route[-1][1]) for x in range(route[-1][0]+1, 64))
    step = 150
    duration = step * (len(route) + 8)
    def pct(i):
        return f"{i * step / duration * 100:.3f}%"
    css = ["@keyframes travel {"]
    for i, (x, y) in enumerate(route):
        css.append(f"{pct(i)}{{transform:translate({x*18}px,{y*18}px)}}")
    css.append("100%{transform:translate(1200px,0)}}")
    css.append(f".segment{{animation:travel {duration}ms linear infinite}}")
    body = label(25, 35, "Contribution snake", 23, INK, 650)
    body += label(973, 34, max(days).strftime("%b %Y"), 17, SOFT, 500, "end")
    body += '<defs><clipPath id="board"><rect x="0" y="0" width="954" height="126"/></clipPath></defs>'
    body += '<g transform="translate(24 55)" clip-path="url(#board)">'
    for (x, y), level in sorted(cells.items()):
        rect = f'<rect x="{x*18}" y="{y*18}" width="14" height="14" rx="3"'
        body += rect + f' fill="{LEVELS[0]}"/>'
        if level:
            idx = route.index((x, y))
            css.append(f"@keyframes eat{idx}{{0%,{pct(idx)}{{opacity:1}}{pct(idx+1)},94%{{opacity:0}}100%{{opacity:1}}}}")
            css.append(f".cell{idx}{{animation:eat{idx} {duration}ms linear infinite}}")
            body += rect + f' class="cell{idx}" fill="{LEVELS[level]}"/>'
    body += '<g class="snake">'
    for i, color in reversed(list(enumerate(["#ffcf83", "#bafafa", "#83e6fb", "#69bffc", "#658df4", "#727dea", "#866bdf", "#7761b7"]))):
        body += f'<g class="segment" style="animation-delay:{i*step}ms" transform="translate({-180-i*18} 0)">'
        body += f'<rect width="15" height="15" rx="5" fill="{color}"/>'
        if i == 0:
            body += '<circle cx="10" cy="4.5" r="1.6" fill="#10243e"/><circle cx="10" cy="10.5" r="1.6" fill="#10243e"/>'
        body += '</g>'
    body += '</g></g>'
    css.append("@media (prefers-reduced-motion:reduce){.snake{display:none}rect[class],.segment{animation:none!important}}")
    return frame(198, USER + " contribution calendar", "<style>" + "\n".join(css) + "</style>" + body)


def main():
    days = calendar()
    repos, languages = repositories()
    streak = activity(days)
    print(max(days), repos, languages, streak)
    files = {"stats.svg": stats(days, repos, languages, streak), "snake.svg": snake(days)}
    for text in files.values():
        ElementTree.fromstring(text)
    for name, text in files.items():
        (ROOT / "assets" / name).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
