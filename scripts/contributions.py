#!/usr/bin/env python3
"""Render only the calendar an anonymous viewer can see on GitHub."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen


SOURCE = 'https://github.com/users/Vollmond410/contributions'
DESTINATION = Path(__file__).resolve().parents[1] / 'assets/contributions.svg'
MONTHS = ('Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн', 'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек')
COLORS = ('#243047', '#25565e', '#307f82', '#4eb0aa', '#a0e6d6')


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tooltip = None

    def handle_starttag(self, tag, raw_attributes):
        attributes = dict(raw_attributes)
        if tag == 'td' and {'data-date', 'data-level', 'id'} <= attributes.keys():
            self.cells[attributes['id']] = (date.fromisoformat(attributes['data-date']), int(attributes['data-level']))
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


def read_days(page, today):
    parser = CalendarParser()
    parser.feed(page)
    available = {day: (level, parser.counts.get(identifier))
                 for identifier, (day, level) in parser.cells.items() if day <= today}
    if not available:
        raise ValueError('GitHub did not return a contribution calendar')
    end = max(available)
    if (today - end).days > 2:
        raise ValueError('GitHub returned an outdated calendar')
    start = end - timedelta(days=364)
    days = [(start + timedelta(days=offset)) for offset in range(365)]
    if any(day not in available or available[day][1] is None or not 0 <= available[day][0] < len(COLORS)
           for day in days):
        raise ValueError('The visible contribution calendar is incomplete')
    return [(day, *available[day]) for day in days]


def render(days):
    start, end = days[0][0], days[-1][0]
    first_sunday = start - timedelta(days=(start.weekday() + 1) % 7)
    total = sum(count for _, _, count in days)
    active = sum(count > 0 for _, _, count in days)

    def fmt(number):
        return f'{number:,}'.replace(',', ' ')

    rows = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="300" viewBox="0 0 960 300" role="img" aria-labelledby="title desc">
  <title id="title">Активность Vollmond за год</title>
  <desc id="desc">Календарь GitHub · число вкладов {fmt(total)}, активных дней {active}. {start:%d.%m.%Y} — {end:%d.%m.%Y}. Ячейки сгруппированы по неделям, с воскресенья по субботу.</desc>
  <rect x="1" y="1" width="958" height="298" rx="19" fill="#131d2f" stroke="#445471"/>
  <g font-family="Segoe UI,Arial,sans-serif">
    <text x="29" y="42" fill="#f1f5fc" font-size="25" font-weight="700">Активность на GitHub</text>
    <text x="30" y="68" fill="#b6c7df" font-size="16">{start:%d.%m.%Y} — {end:%d.%m.%Y} · 365 дней</text>
    <text x="930" y="38" fill="#a1e8d9" text-anchor="end" font-size="23" font-weight="700">Вкладов · {fmt(total)}</text>
    <text x="930" y="64" fill="#b6c7df" text-anchor="end" font-size="16">Активных дней · {active}</text>
    <path d="M29 86h902M29 246h902" stroke="#35435d"/>
    <g fill="#b6c7df" font-size="13">''']
    for weekday, label in ((1, 'Пн'), (3, 'Ср'), (5, 'Пт')):
        rows.append(f'      <text x="29" y="{128 + weekday * 16}">{label}</text>')
    last_month_x = -100
    for day, _, _ in days:
        if day != start and day.day != 1:
            continue
        x = 63 + 16 * ((day - first_sunday).days // 7)
        if x - last_month_x >= 29 and x <= 910:
            rows.append(f'      <text x="{x}" y="107">{MONTHS[day.month - 1]}</text>')
            last_month_x = x
    rows.append('    </g>')
    for day, level, _ in days:
        week, weekday = divmod((day - first_sunday).days, 7)
        x, y = 63 + 16 * week, 118 + 16 * weekday
        rows.append(f'    <rect x="{x}" y="{y}" width="12" height="12" rx="2.5" fill="{COLORS[level]}"/>')
    rows += [
        '    <text x="29" y="275" fill="#b6c7df" font-size="14">Данные видимого календаря GitHub</text>',
        '    <text x="716" y="275" fill="#b6c7df" font-size="14">Меньше</text>',
    ]
    for i, color in enumerate(COLORS):
        rows.append(f'    <rect x="{776 + i * 16}" y="263" width="12" height="12" rx="2.5" fill="{color}"/>')
    rows += ['    <text x="863" y="275" fill="#b6c7df" font-size="14">Больше</text>', '  </g>', '</svg>', '']
    return '\n'.join(rows)


def main():
    request = Request(SOURCE, headers={'User-Agent': 'Vollmond profile calendar', 'Accept-Language': 'en-US'})
    with urlopen(request, timeout=25) as response:
        page = response.read(2_000_000).decode('utf-8')
    calendar = read_days(page, datetime.now(timezone.utc).date())
    svg = render(calendar)
    if not DESTINATION.exists() or DESTINATION.read_text(encoding='utf-8') != svg:
        DESTINATION.write_text(svg, encoding='utf-8', newline='\n')
    print(f'Calendar rendered: {calendar[0][0]} to {calendar[-1][0]}')


if __name__ == '__main__':
    main()
