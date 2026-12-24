import io
import math
import random
import unicodedata
from functools import lru_cache
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .reports import spell

W, H = A4
M = 46
FONTS = Path(__file__).resolve().parent / 'fonts'
LOOKS = {
    'observatory': ('#0d1230', '#1a2250', '#eef0ff', '#a9b2dd', '#ff9d7a', '#ffc98f', '#2e3978', '#3d4fb8', '#e0663d'),
    'monsoon': ('#10252c', '#0a1a20', '#e8f5f4', '#9fc0c2', '#ffd84a', '#ffe28c', '#2f5d69', '#0f7285', '#c98a00'),
    'chalkboard': ('#1d362b', '#14271f', '#f5f7ee', '#b4cdbd', '#ffa3bb', '#ffe28a', '#3f6e59', '#2f7553', '#cf5277'),
    'gulmohar': ('#dcedf5', '#a9554a', '#14303b', '#4a6572', '#c22c12', '#ffd9a8', '#7d352d', '#c22c12', '#23764a'),
    'notebook': ('#f1f5fc', '#2b3f8f', '#16235a', '#535f8b', '#2148d8', '#ffe694', '#1c2b68', '#2148d8', '#d8354a'),
    'library': ('#1b0f13', '#12090c', '#f8ecdd', '#c9ad9f', '#f2aa44', '#ffc46b', '#4d3438', '#9a5b10', '#2f7d57'),
    'train': ('#170f33', '#0f0926', '#f3efff', '#b9aede', '#74eab5', '#ffd07a', '#403178', '#5a3fc0', '#12886a'),
    'kites': ('#fdeaf1', '#8a2f6a', '#37123a', '#75506f', '#c2126f', '#ffd257', '#5f1d48', '#c2126f', '#0a7355'),
}
INK, SOFT, RULE, PALE = '#1c1b33', '#64637c', '#dddce8', '#f4f4f9'


@lru_cache(maxsize=1)
def ready():
    for name in ('body', 'bold', 'title', 'hindi', 'brand'):
        pdfmetrics.registerFont(TTFont(name, str(FONTS / f'{name}.ttf')))
    return {n: set(pdfmetrics.getFont(n).face.charToGlyph) for n in ('body', 'bold', 'title', 'hindi')}


def runs(text, font):
    has, out = ready(), []
    for ch in unicodedata.normalize('NFC', str(text)).replace('\n', ' '):
        code = ord(ch)
        use = 'hindi' if 0x900 <= code <= 0x97f or code in (0x200c, 0x200d) else font if code in has[font] else 'hindi' if code in has['hindi'] else None
        if use is None:
            continue
        if ch == ' ' and out:
            use = out[-1][0]
        if out and out[-1][0] == use:
            out[-1][1] += ch
        else:
            out.append([use, ch])
    return out


def width(text, font, size):
    return sum(pdfmetrics.stringWidth(t, f, size) for f, t in runs(text, font))


def clip(text, font, size, room):
    text = ' '.join(str(text).split())
    if width(text, font, size) <= room:
        return text
    while text and width(text + '…', font, size) > room:
        text = text[:-1]
    return text.rstrip() + '…'


def mix(a, b, k):
    a, b = HexColor(a), HexColor(b)
    return '#' + ''.join(f'{round(255 * (x + (y - x) * k)):02x}' for x, y in zip(a.rgb(), b.rgb()))


class Sheet:
    def __init__(self, d, place):
        self.d, self.out = d, io.BytesIO()
        self.bg, self.wall, self.on, self.dim, self.glow, self.lamp, self.dark, self.main, self.other = LOOKS.get(place, LOOKS['observatory'])
        self.c = Canvas(self.out, pagesize=A4, pageCompression=1)
        self.c.setTitle(f'{d["name"]} on StudyBuddy, {d["dates"]}')
        self.c.setAuthor('StudyBuddy')
        self.c.setSubject(f'Progress report, {d["label"].lower()}')
        self.page, self.y = 1, 0

    def text(self, x, y, text, size=10, font='body', color=INK, align='left', room=None):
        if room:
            text = clip(text, font, size, room)
        if align != 'left':
            w = width(text, font, size)
            x -= w if align == 'right' else w / 2
        self.c.setFillColor(HexColor(color))
        for f, t in runs(text, font):
            self.c.setFont(f, size)
            self.c.drawString(x, H - y, t, shaping=f == 'hindi')
            x += pdfmetrics.stringWidth(t, f, size)
        return x

    def lines(self, x, y, text, room, size=10, font='body', color=INK, gap=1.5):
        row = ''
        for word in str(text).split():
            if row and width(f'{row} {word}', font, size) > room:
                self.text(x, y, row, size, font, color, room=room)
                row, y = word, y + size * gap
            else:
                row = f'{row} {word}'.strip()
        self.text(x, y, row, size, font, color, room=room)
        return y + size * gap

    def box(self, x, y, w, h, fill=None, r=0, line=None):
        if fill:
            self.c.setFillColor(HexColor(fill))
        if line:
            self.c.setStrokeColor(HexColor(line))
            self.c.setLineWidth(.8)
        r = min(r, abs(w) / 2, abs(h) / 2)
        self.c.roundRect(x, H - y - h, w, h, r, stroke=int(bool(line)), fill=int(bool(fill)))

    def rule(self, x1, y1, x2, y2, color=RULE, size=.7, dash=None):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(size)
        self.c.setDash(*(dash or ([],)))
        self.c.line(x1, H - y1, x2, H - y2)
        self.c.setDash([])

    def arch(self, x, y, w, h, fill):
        p, r = self.c.beginPath(), w / 2
        cap = min(r, h)
        base, top = H - y - h, H - y - cap
        p.moveTo(x, base)
        p.lineTo(x, top)
        p.arcTo(x, top - cap, x + w, top + cap, 180, -180)
        p.lineTo(x + w, base)
        p.close()
        self.c.setFillColor(HexColor(fill))
        self.c.drawPath(p, stroke=0, fill=1)

    def slice(self, x, y, r1, r2, a, b, fill):
        p, steps = self.c.beginPath(), max(2, int(abs(b - a) / .06))
        for n in range(steps + 1):
            t = a + (b - a) * n / steps
            (p.lineTo if n else p.moveTo)(x + math.sin(t) * r2, H - y + math.cos(t) * r2)
        for n in range(steps, -1, -1):
            t = a + (b - a) * n / steps
            p.lineTo(x + math.sin(t) * r1, H - y + math.cos(t) * r1)
        p.close()
        self.c.setFillColor(HexColor(fill))
        self.c.drawPath(p, stroke=0, fill=1)

    def logo(self, x, y, s, body):
        k = s / 40
        self.arch(x + 5 * k, y + 4 * k, 30 * k, 32 * k, body)
        self.box(x + 1 * k, y + 35 * k, 38 * k, 3.6 * k, body, 1.8 * k)
        for a, eye in ((10, 14.8), (21.4, 25.2)):
            self.arch(x + a * k, y + 14.2 * k, 8.6 * k, 12.8 * k, '#ffd257')
            self.c.setFillColor(HexColor('#1b1445'))
            self.c.circle(x + eye * k, H - y - 20.6 * k, 2.3 * k, stroke=0, fill=1)
        p = self.c.beginPath()
        p.moveTo(x + 15.5 * k, H - y - 31.3 * k)
        p.curveTo(x + 18.5 * k, H - y - 33 * k, x + 21.5 * k, H - y - 33 * k, x + 24.5 * k, H - y - 31.3 * k)
        self.c.setStrokeColor(HexColor('#ffd257'))
        self.c.setLineWidth(1.7 * k)
        self.c.setLineCap(1)
        self.c.drawPath(p, stroke=1, fill=0)
        self.c.setLineCap(0)

    def brand(self, x, y, s, body, color):
        self.logo(x, y, s, body)
        self.c.setFillColor(HexColor(color))
        self.c.setFont('brand', s * .62)
        self.c.drawString(x + s * 1.14, H - y - s * .72, 'StudyBuddy')

    def cover(self):
        d, c = self.d, self.c
        self.box(0, 0, W, H, self.bg)
        dice = random.Random(d['first'] + d['last'])
        for _ in range(70):
            c.setFillColor(HexColor(mix(self.bg, self.on, dice.uniform(.08, .38))))
            c.circle(dice.uniform(0, W), H - dice.uniform(90, 470), dice.uniform(.4, 1.3), stroke=0, fill=1)
        self.brand(M, 42, 38, '#7566ee', self.on)
        self.text(W - M, 66, d['label'], 12, 'bold', self.glow, 'right')
        self.text(M, 146, f'{d["name"]}’s progress', 33, 'title', self.on, room=W - 2 * M)
        self.text(M, 168, d['dates'], 12.5, 'body', self.dim)
        self.text(M - 3, 258, spell(d['minutes']), 82, 'title', self.glow, room=W - 2 * M)
        line = 'of study'
        if d['before']:
            gap = d['minutes'] - d['before']
            line += f', {spell(abs(gap))} {"more" if gap > 0 else "less"} than the time before' if gap else ', exactly as much as the time before'
        self.text(M, 284, line, 14, 'body', self.on)

        rows, size = d['windows']['rows'], d['windows']['size']
        n = len(rows)
        cols = n if n <= 7 else 10 if n <= 30 else 14 if n <= 98 else 15
        deep = -(-n // cols)
        left, right, base = M + 26, W - M - 26, 678
        room = right - left - 36
        tall = 2.5 if deep == 1 else 1.36
        cell = min(room / cols, 236 / deep / tall, 62)
        bw, bh = max(cell * cols + 44, 220), cell * tall * deep + 40
        bx, by = (W - bw) / 2, base - bh
        self.arch(W / 2 - 25, by - 62, 50, 70, self.wall)
        c.setFillColor(HexColor(self.lamp))
        c.circle(W / 2, H - by + 32, 13, stroke=0, fill=1)
        c.setStrokeColor(HexColor(self.wall))
        c.setLineWidth(2)
        c.lines([(W / 2, H - by + 32, W / 2, H - by + 41), (W / 2, H - by + 32, W / 2 + 6, H - by + 29)])
        self.box(bx - 12, by - 9, bw + 24, 11, self.wall, 3)
        self.box(bx, by, bw, bh, self.wall)
        self.box(bx - 22, base, bw + 44, 9, self.wall, 3)
        start = (W - cell * cols) / 2
        for i, step in enumerate(rows):
            x, y = start + i % cols * cell, by + 20 + i // cols * cell * tall
            w, h = cell * .7, cell * (tall - .28)
            self.arch(x + (cell - w) / 2, y + cell * .14, w, h, mix(self.dark, self.lamp, (0, .34, .58, .8, 1)[step]))
        unit = 'day' if size == 1 else 'week' if size == 7 else f'{size // 7} weeks' if size % 7 == 0 else f'{size} days'
        self.text(W / 2, base + 28, f'Each window is one {unit}. The brighter it glows, the more you studied.' if ' ' not in unit else f'Each window is {unit}. The brighter it glows, the more you studied.', 10, 'body', self.dim, 'center')

        facts = [(str(d['active']), 'day studied' if d['active'] == 1 else 'days studied'), (str(d['streak']), 'day streak now'), (str(d['sessions']), 'focus block' if d['sessions'] == 1 else 'focus blocks'), (str(d['cards']), 'card reviewed' if d['cards'] == 1 else 'cards reviewed')]
        step = (W - 2 * M) / 4
        for i, (big, small) in enumerate(facts):
            self.text(M + i * step, 768, big, 27, 'title', self.on)
            self.text(M + i * step, 785, small, 10.5, 'body', self.dim)
        self.text(M, 816, f'Level {d["level"]["level"]}, {d["level"]["name"]}', 10, 'bold', self.glow)
        self.text(W - M, 816, 'studybuddy-theta-seven.vercel.app', 9, 'body', self.dim, 'right')

    def turn(self, title):
        self.c.showPage()
        self.page += 1
        self.brand(M, 28, 24, self.main, INK)
        self.text(W - M, 45, f'{self.d["name"]}, {self.d["dates"]}', 9, 'body', SOFT, 'right', room=300)
        self.text(M, 94, title, 25, 'title', INK)
        self.text(W - M, H - 24, str(self.page), 9, 'bold', SOFT, 'right')
        self.y = 118

    def head(self, x, y, title, note='', room=None):
        self.text(x, y, title, 13.5, 'title', INK)
        if note:
            self.lines(x, y + 15, note, room or 230, 9, 'body', SOFT, 1.35)

    def strip(self, y, cells):
        step = (W - 2 * M) / len(cells)
        self.box(M, y, W - 2 * M, 62, PALE, 14)
        for i, (big, small) in enumerate(cells):
            self.text(M + 16 + i * step, y + 29, big, 18, 'title', self.main, room=step - 20)
            self.text(M + 16 + i * step, y + 46, small, 9, 'body', SOFT, room=step - 20)

    def nothing(self, x, y, text, room):
        self.lines(x, y, text, room, 10, 'body', SOFT)

    def bars(self, x, y, w, h, rows, unit):
        top = max((r['minutes'] for r in rows), default=0)
        if not top:
            return self.nothing(x, y + 30, 'Nothing was timed in this period. Use the focus timer and this chart fills in.', w)
        step = next((s for s in (5, 10, 15, 30, 60, 120, 180, 300, 600, 1200, 3000, 6000, 12000, 30000) if top / s <= 4), 60000)
        peak = step * math.ceil(top / step)
        for n in range(peak // step + 1):
            gy = y + h - h * n * step / peak
            self.rule(x + 34, gy, x + w, gy)
            self.text(x + 28, gy + 3, spell(n * step) if n else '0', 8, 'body', SOFT, 'right')
        gap = (w - 34) / len(rows)
        every = max(1, math.ceil(len(rows) * 34 / (w - 34))) if unit != 'hour' else 3
        for i, r in enumerate(rows):
            bx, bw, tall = x + 34 + i * gap, min(gap * .68, 40), h * r['minutes'] / peak
            if tall:
                self.arch(bx + (gap - bw) / 2, y + h - max(tall, 1.5), bw, max(tall, 1.5), self.other if r['minutes'] == top else self.main)
            if i % every == 0:
                self.text(bx + gap / 2, y + h + 13, r.get('short', r['label']), 8, 'body', SOFT, 'center')

    def time_page(self):
        d = self.d
        self.turn('Where the time went')
        self.strip(self.y, [(spell(d['average']), 'on a day you studied'), (spell(d['typical']), 'usual block'), (spell(d['longest']), 'longest block'), (f'{d["goal_percent"]}%' if d['goal_percent'] is not None else spell(d['goal']), 'of your goal' if d['goal_percent'] is not None else 'weekly goal')])
        what = {'hour': 'hour by hour', 'day': 'day by day', 'week': 'week by week', 'month': 'month by month', 'year': 'year by year'}[d['unit']]
        self.head(M, 212, f'Study time, {what}', f'The tallest bar is {spell(max(r["minutes"] for r in d["trend"]))}.' if d['minutes'] and max(r['minutes'] for r in d['trend']) else '')
        self.bars(M, 240, W - 2 * M, 132, d['trend'], d['unit'])

        self.head(M, 426, 'By subject')
        shades = [self.main, self.other, mix(self.main, '#ffffff', .38), mix(self.other, '#ffffff', .38), mix(self.main, '#ffffff', .66), '#b9b8c9']
        shown = d['subjects'][:5]
        rest = sum(s['minutes'] for s in d['subjects'][5:])
        if rest:
            shown = shown + [{'name': f'{len(d["subjects"]) - 5} more', 'minutes': rest, 'percent': round(rest / d['minutes'] * 100)}]
        if shown:
            at = 0
            for s, shade in zip(shown, shades):
                turn = s['minutes'] / d['minutes'] * math.tau
                self.slice(M + 70, 512, 42, 70, at, at + turn, shade)
                if len(shown) > 1:
                    self.rule(M + 70 + math.sin(at) * 41, 512 - math.cos(at) * 41, M + 70 + math.sin(at) * 71, 512 - math.cos(at) * 71, '#ffffff', 2)
                at += turn
            self.text(M + 70, 511, spell(d['minutes']), 15, 'title', INK, 'center', room=80)
            self.text(M + 70, 525, 'in total', 8.5, 'body', SOFT, 'center')
            for i, (s, shade) in enumerate(zip(shown, shades)):
                y = 452 + i * 25
                self.box(M + 162, y - 8, 9, 11, shade, 3)
                self.text(M + 178, y, s['name'], 10.5, 'bold', INK, room=190)
                self.text(W - M - 60, y, spell(s['minutes']), 10.5, 'body', INK, 'right')
                self.text(W - M, y, f'{s["percent"]}%', 10.5, 'body', SOFT, 'right')
        else:
            self.nothing(M, 452, 'No subjects yet.', 300)

        self.head(M, 634, 'Your day', f'{d["best_part"]} is when you study most: {d["best_share"]}% of timed minutes.' if d['best_part'] else 'Timed blocks fill this clock.', 120)
        cx, cy, peak = M + 192, 712, max(d['hours']) or 1
        self.c.setStrokeColor(HexColor(RULE))
        self.c.setLineWidth(.7)
        for r in (22, 62):
            self.c.circle(cx, H - cy, r, stroke=1, fill=0)
        for h, m in enumerate(d['hours']):
            if m:
                self.slice(cx, cy, 23, 23 + 39 * m / peak, h / 24 * math.tau + .02, (h + 1) / 24 * math.tau - .02, self.other if m == peak else self.main)
        for h, name in ((0, '12am'), (6, '6am'), (12, '12pm'), (18, '6pm')):
            a = h / 24 * math.tau
            self.text(cx + math.sin(a) * 78, cy - math.cos(a) * 73 + 3, name, 8, 'body', SOFT, 'center')

        x, top = M + 306, max(r['minutes'] for r in d['weekday']) or 1
        self.head(x, 634, 'Your week')
        for i, r in enumerate(d['weekday']):
            y = 659 + i * 18
            self.text(x, y, r['name'], 9.5, 'body', INK)
            self.box(x + 62, y - 7, 86, 8, PALE, 4)
            if r['minutes']:
                self.box(x + 62, y - 7, max(8, 86 * r['minutes'] / top), 8, self.other if r['minutes'] == top else self.main, 4)
            self.text(W - M, y, spell(r['minutes']), 9.5, 'body', SOFT, 'right')

    def ring(self, x, y, percent, big, small):
        self.slice(x, y, 30, 42, 0, math.tau, '#e6e6ef')
        if percent:
            self.slice(x, y, 30, 42, 0, math.tau * min(100, percent) / 100, self.main)
        self.text(x, y + 6, big, 16, 'title', INK, 'center')
        self.text(x, y + 60, small, 9.5, 'body', SOFT, 'center')

    def wins_page(self):
        d = self.d
        self.turn('What stuck and what got done')
        self.head(M, 136, 'What stands out')
        y = 160
        for t in d['notes']:
            self.arch(M, y - 8, 7, 10, self.other)
            y = self.lines(M + 17, y, t, W - 2 * M - 20, 11, 'body', INK, 1.45) + 5
        y += 18
        for x, args in zip((M + 60, W / 2, W - M - 60), (
                (d['recall'] or 0, f'{d["recall"]}%' if d['recall'] is not None else 'None', 'flashcards remembered' if d['recall'] is not None else 'no flashcards reviewed'),
                (d['kept_percent'] or 0, f'{d["kept"]} of {d["planned"]}' if d['planned'] else 'None', 'plans finished' if d['planned'] else 'no plans in this time'),
                (d['level']['percent'], f'Lv {d["level"]["level"]}', f'{d["level"]["to_next"]} XP to level {d["level"]["level"] + 1}'))):
            self.ring(x, y + 42, *args)
        y += 142
        half = (W - 2 * M - 30) / 2
        self.head(M, y, 'Flashcard decks')
        if d['decks']:
            for i, k in enumerate(d['decks'][:6]):
                r = y + 24 + i * 27
                self.text(M, r, k['name'], 10, 'bold', INK, room=half - 92)
                self.text(M + half, r, f'{k["cards"]} answers, {k["recall"]}%', 9, 'body', SOFT, 'right')
                self.box(M, r + 6, half, 5, PALE, 2.5)
                if k['recall']:
                    self.box(M, r + 6, max(5, half * k['recall'] / 100), 5, self.main, 2.5)
        else:
            self.nothing(M, y + 24, 'Review a few cards and your decks appear here.', half)
        x = M + half + 30
        self.head(x, y, 'Wins')
        wins = [('Exam bosses beaten', d['bosses']), ('Duels won', d['duels']), ('Vaults cracked', d['heists']), ('Best run in this time', f'{d["run"]} day{"" if d["run"] == 1 else "s"}'), ('Longest streak ever', f'{d["best_streak"]} day{"" if d["best_streak"] == 1 else "s"}'), ('Biggest day', spell(d['top_day']['minutes']) if d['top_day'] else 'None yet')]
        for i, (name, value) in enumerate(wins):
            r = y + 24 + i * 27
            self.text(x, r, name, 10, 'body', INK)
            self.text(W - M, r, str(value), 11, 'bold', self.main, 'right')
            if i < 5:
                self.rule(x, r + 10, W - M, r + 10)
        y += 204
        self.head(M, y, 'Badges', f'{sum(b["earned"] for b in d["badges"])} of {len(d["badges"])} earned so far.')
        step = (W - 2 * M) / 5
        for i, b in enumerate(d['badges'][:10]):
            bx, r = M + i % 5 * step, y + 34 + i // 5 * 62
            self.arch(bx, r, 24, 31, self.main if b['earned'] else '#e6e6ef')
            if b['earned']:
                self.c.setStrokeColor(HexColor('#ffffff'))
                self.c.setLineWidth(2.2)
                self.c.lines([(bx + 7, H - r - 18, bx + 11, H - r - 22), (bx + 11, H - r - 22, bx + 17.5, H - r - 13)])
            else:
                self.text(bx + 12, r + 21, f'{b["percent"]}%', 7.5, 'bold', SOFT, 'center')
            self.lines(bx + 30, r + 13, b['name'], step - 36, 9, 'bold', INK if b['earned'] else SOFT, 1.25)
        if d['exams']:
            r = y + 172
            self.text(M, r, 'Coming up: ' + '; '.join(f'{e["subject"]} exam {"today" if not e["left"] else "in " + str(e["left"]) + (" day" if e["left"] == 1 else " days")}' for e in d['exams'][:3]), 10, 'bold', self.main, room=W - 2 * M)

    def table(self, cells, heads, rows, title, note=''):
        self.turn(title)
        if note:
            self.text(M, self.y, note, 10, 'body', SOFT, room=W - 2 * M)
            self.y += 16

        def top():
            self.box(M, self.y, W - 2 * M, 22, self.main, 7)
            for (x, room, align), h in zip(cells, heads):
                self.text(x, self.y + 14.5, h, 9.5, 'bold', '#ffffff', align)
            self.y += 22
        top()
        for i, row in enumerate(rows):
            if self.y > H - 70:
                self.turn(title)
                top()
            if i % 2:
                self.box(M, self.y, W - 2 * M, 21, PALE, 5)
            for (x, room, align), v in zip(cells, row):
                self.text(x, self.y + 14, v, 9.5, 'body', INK, align, room)
            self.y += 21

    def tables(self):
        d = self.d
        if len(d['subjects']) > 5:
            self.table([(M + 10, 230, 'left'), (M + 330, 80, 'right'), (M + 410, 60, 'right'), (W - M - 10, 60, 'right')], ['Subject', 'Time', 'Share', 'Days'],
                       [(s['name'], spell(s['minutes']), f'{s["percent"]}%', s['days']) for s in d['subjects'][:80]], 'Every subject')
        if d['log']:
            n = len(d['log'])
            self.table([(M + 10, 66, 'left'), (M + 80, 60, 'left'), (M + 144, 128, 'left'), (M + 280, 150, 'left'), (W - M - 10, 60, 'right')], ['Day', 'Started', 'Subject', 'Plan', 'Time'],
                       [(r['day'], r['time'], r['subject'], r['title'] or 'Focus block', spell(r['minutes'])) for r in d['log']], 'Every session', f'Newest first. These are the latest {n}; {d["more"]} older ones are counted in the charts.' if d['more'] else 'Newest first.')


def draw(d, place='observatory'):
    ready()
    s = Sheet(d, place)
    s.cover()
    s.time_page()
    s.wins_page()
    s.tables()
    s.c.save()
    return s.out.getvalue()
