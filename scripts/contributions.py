#!/usr/bin/env python3
"""Render the public GitHub contribution calendar for every account year."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SOURCE = 'https://github.com/users/Vollmond410/contributions'
ACCOUNT_CREATED = date(2020, 11, 26)
DESTINATION = Path(__file__).resolve().parents[1] / 'assets/contributions.svg'
MONTHS = ('Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн', 'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек')
COLORS = ('#252c36', '#15532e', '#217c42', '#32ab5b', '#62d986')
BANDS = ('0', '1–2', '3–5', '6–9', '10+')


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, raw_attributes):
        attributes = dict(raw_attributes)
        if tag == 'td' and {'data-date', 'data-level', 'id'} <= attributes.keys():
            self.cells[date.fromisoformat(attributes['data-date'])] = attributes['id']
        if tag == 'tool-tip':
            self.tooltip = attributes.get('for')

    def handle_data(self, text):
        if self.tooltip is None:
            return
        match = re.match(r'\s*(No|[\d,]+)\s+contributions?\b', text, re.IGNORECASE)
        if match:
            token = match.group(1).lower()
            self.counts[self.tooltip] = 0 if token == 'no' else int(token.replace(',', ''))

    def handle_endtag(self, tag):
        if tag == 'tool-tip':
            self.tooltip = None


def read_year(year, today):
    year_start, year_end = date(year, 1, 1), date(year, 12, 31)
    query = urlencode({'from': year_start.isoformat(), 'to': year_end.isoformat()})
    request = Request(f'{SOURCE}?{query}', headers={
        'User-Agent': 'Vollmond profile calendar',
        'Accept-Language': 'en-US',
    })
    with urlopen(request, timeout=25) as response:
        page = response.read(2_000_000).decode('utf-8')

    parser = CalendarParser()
    parser.feed(page)
    start, end = max(year_start, ACCOUNT_CREATED), min(year_end, today)
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    counts = {day: parser.counts.get(parser.cells.get(day)) for day in days}
    missing = [day for day, count in counts.items() if count is None]
    if missing:
        raise ValueError(f'GitHub calendar for {year} is missing counts from {missing[0]}')
    return counts


def fmt(number):
    return f'{number:,}'.replace(',', ' ')


def week_index(day, year_start):
    return ((day - year_start).days + (year_start.weekday() + 1) % 7) // 7


def draw_year(year, days, top):
    total = sum(days.values())
    first = date(year, 1, 1)
    rows = [
        f'    <path d="M28 {top}h804" stroke="#30363d"/>',
        f'    <text x="28" y="{top + 49}" fill="#e6edf3" font-size="27" font-weight="700">{year}</text>',
        f'    <text x="28" y="{top + 73}" fill="#9eacba" font-size="16">{fmt(total)}</text>',
    ]
    for month, label in enumerate(MONTHS, 1):
        x = 142 + 13 * week_index(date(year, month, 1), first)
        rows.append(f'    <text x="{x}" y="{top + 20}" fill="#9eacba" font-size="11">{label}</text>')

    paths = [[] for _ in COLORS]
    for day, count in days.items():
        level = sum(count >= limit for limit in (1, 3, 6, 10))
        x = 142 + 13 * week_index(day, first)
        y = top + 28 + 12 * ((day.weekday() + 1) % 7)
        paths[level].append(f'M{x} {y}h10v9h-10z')
    for color, path in zip(COLORS, paths):
        if path:
            rows.append(f'    <path fill="{color}" d="{"".join(path)}"/>')
    return rows


def render(history):
    end = max(history[max(history)])
    start = ACCOUNT_CREATED
    count = sum(value for days in history.values() for value in days.values())
    active = sum(value > 0 for days in history.values() for value in days.values())
    bottom = 112 + 120 * len(history)
    height = bottom + 64
    rows = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 {height}" width="860" height="{height}" role="img" aria-labelledby="title desc">
  <title id="title">Вклады Vollmond410 за всё время</title>
  <desc id="desc">{start:%d.%m.%Y}–{end:%d.%m.%Y}. Всего {fmt(count)} вкладов, {fmt(active)} активных дней. По годам: {", ".join(f"{year} — {fmt(sum(days.values()))}" for year, days in history.items())}.</desc>
  <rect x=".5" y=".5" width="859" height="{height - 1}" rx="14" fill="#0d1117" stroke="#30363d"/>
  <g font-family="Consolas,Menlo,monospace">
    <text x="28" y="45" fill="#e6edf3" font-size="27" font-weight="700">Вклады за всё время</text>
    <text x="28" y="75" fill="#9eacba" font-size="16">{start:%d.%m.%Y} — {end:%d.%m.%Y}</text>
    <text x="832" y="44" text-anchor="end" fill="#62d986" font-size="25" font-weight="700">{fmt(count)} вкладов</text>
    <text x="832" y="75" text-anchor="end" fill="#9eacba" font-size="16">{fmt(active)} активных дней</text>''']
    for index, (year, days) in enumerate(reversed(history.items())):
        rows.extend(draw_year(year, days, 112 + 120 * index))

    rows += [
        f'    <path d="M28 {bottom}h804" stroke="#30363d"/>',
        f'    <text x="28" y="{bottom + 37}" fill="#9eacba" font-size="15">Вкладов за день</text>',
    ]
    for index, (color, label) in enumerate(zip(COLORS, BANDS)):
        x = 444 + index * 80
        rows.append(f'    <rect x="{x}" y="{bottom + 23}" width="16" height="16" rx="3" fill="{color}"/>')
        rows.append(f'    <text x="{x + 23}" y="{bottom + 37}" fill="#9eacba" font-size="14">{label}</text>')
    rows += ['  </g>', '</svg>', '']
    return '\n'.join(rows)


def main():
    today = datetime.now(timezone.utc).date()
    years = range(ACCOUNT_CREATED.year, today.year + 1)
    with ThreadPoolExecutor(max_workers=4) as pool:
        history = dict(zip(years, pool.map(lambda year: read_year(year, today), years), strict=True))
    svg = render(history)
    if not DESTINATION.exists() or DESTINATION.read_text(encoding='utf-8') != svg:
        DESTINATION.write_text(svg, encoding='utf-8', newline='\n')
    print(f'Calendar rendered: {ACCOUNT_CREATED} to {max(history[today.year])}')


if __name__ == '__main__':
    main()
