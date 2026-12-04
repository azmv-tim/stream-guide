"""Builds the reels-style index.html (one full-screen card per idea) from doc.xml + reels.html."""
import re, html, sys, xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
root = ET.fromstring(Path(sys.argv[1]).read_text())
E = html.escape
BUDGET = 460          # characters of body text per card

def pills(s):
    return re.sub(r'\[(допущение|проверь)([^\]]*)\]',
        lambda m: f'<span class="pill pill-{"a" if m.group(1)=="допущение" else "c"}">{m.group(1)}{m.group(2)}</span>', s)

def rend(n):
    s = E(n.text or '')
    for c in n:
        inner = rend(c)
        if c.tag == 'bold': s += f'<strong>{inner}</strong>'
        elif c.tag == 'italic': s += f'<em>{inner}</em>'
        elif c.tag == 'link': s += f'<a href="{E(c.get("href"))}" target="_blank" rel="noopener">{inner}</a>'
        else: s += inner
        s += E(c.tail or '')
    return s

def inline(el): return pills(''.join(rend(t) for t in el if t.tag == 'text'))
def plain(el): return ''.join(el.itertext()).strip()
def L(s): return len(re.sub(r'\[[^\]]*\]', 'xxxxxxxx', s))

# ---------- 1. parse into sections of blocks ----------
sections = []   # {id,num,name,blocks}
intro = {'id': 'intro', 'num': '', 'name': '', 'blocks': []}
cur = intro
check_next = False
for el in root:
    if el.tag == 'paragraph':
        hd = el.get('heading')
        if el.find('date') is not None or hd == '1':
            continue
        if hd == '2':
            t = plain(el); m = re.match(r'(\d+)\.\s*(.*)', t)
            num, name = (m.group(1), m.group(2)) if m else ('', t)
            cur = {'id': f's{num or "src"}', 'num': num, 'name': name, 'blocks': []}
            sections.append(cur); continue
        if hd == '3':
            check_next = 'Чек' in plain(el)
            cur['blocks'].append(('h3', plain(el))); continue
        t = plain(el)
        if not t: continue
        if t.startswith('Перед стримом'):
            check_next = True
            cur['blocks'].append(('h3', t.rstrip(':'))); continue
        cur['blocks'].append(('p', inline(el), L(t)))
    elif el.tag == 'list':
        items = []
        for li in el:
            h = ''.join(inline(p) for p in li if p.tag == 'paragraph')
            items.append((h, L(''.join(li.itertext()))))
        cur['blocks'].append(('check' if check_next else 'list', el.get('kind'), items))
        check_next = False
    elif el.tag == 'table':
        rows = list(el)
        head = [plain(c) for c in rows[0]]
        body = []
        for r in rows[1:]:
            cells = list(r)
            body.append(([''.join(inline(p) for p in c if p.tag == 'paragraph') for c in cells], [plain(c) for c in cells]))
        cur['blocks'].append(('table', head, body))

# ---------- 2. pack blocks into cards ----------
slides = []
cl_n = 0
def card(sec, label, html_, cls=''):
    slides.append({'sec': sec, 'label': label, 'html': html_, 'cls': cls})

def pack(sec):
    global cl_n
    label = None
    parts, n = [], 0
    def flush():
        nonlocal parts, n
        if parts: card(sec, label, ''.join(parts))
        parts, n = [], 0
    for b in sec['blocks']:
        kind = b[0]
        if kind == 'h3':
            flush(); label = b[1]; continue
        if kind == 'p':
            if n and n + b[2] > BUDGET: flush()
            parts.append(f'<p>{b[1]}</p>'); n += b[2] + 40; continue
        if kind == 'check':
            flush(); cl_n += 1
            lis = ''.join(f'<li><label><input type="checkbox" data-check="cl{cl_n}-{i}"><span>{h}</span></label></li>' for i, (h, _) in enumerate(b[2]))
            card(sec, label, f'<ul class="checklist">{lis}</ul><button class="linkbtn" type="button" data-reset="cl{cl_n}">Снять все галочки</button>', 'tight')
            continue
        if kind == 'list':
            tag = 'ol' if b[1] == 'ordered' else 'ul'
            buf, start = [], 1
            for i, (h, ln) in enumerate(b[2]):
                if n and n + ln > BUDGET:
                    if buf: parts.append(f'<{tag} start="{start}">' + ''.join(buf) + f'</{tag}>')
                    flush(); buf, start = [], i + 1
                buf.append(f'<li>{h}</li>'); n += ln + 20
            if buf: parts.append(f'<{tag} start="{start}">' + ''.join(buf) + f'</{tag}>')
            continue
        if kind == 'table':
            head, body = b[1], b[2]
            if head[:2] == ['Вопрос', 'Твой ответ']:
                flush()
                for i in range(0, len(body), 3):
                    qs = ''.join(f'<div class="q"><label for="q{i+j}">{cells[0]}</label><textarea id="q{i+j}" rows="2" data-store="quiz-{i+j}" placeholder="Твой ответ…"></textarea></div>'
                                 for j, (cells, _) in enumerate(body[i:i+3]))
                    last = i + 3 >= len(body)
                    extra = '<button class="btn" type="button" data-copy-quiz="1">Скопировать ответы</button>' if last else ''
                    card(sec, f'{label} · {i//3+1}/{(len(body)+2)//3}', qs + extra, 'tight')
                continue
            if head == ['Цель', 'План', 'Факт']:
                flush()
                rows = ''.join(f'<div class="goal"><div class="g-t">{c[0]}</div><div class="g-p">план: {c[1]}</div><input type="text" data-store="goal-{i}" aria-label="Факт" placeholder="факт"></div>' for i, (c, _) in enumerate(body))
                card(sec, label, rows, 'tight'); continue
            # ordinary table: one card per row, packed by budget
            flush()
            for cells, pl in body:
                ln = sum(len(x) for x in pl) + 25 * len(pl) + 60
                title = cells[0] or cells[1]
                fields = ''.join(f'<div class="f"><span class="k">{E(head[k])}</span><span class="v">{cells[k]}</span></div>'
                                 for k in range(1, len(cells)) if pl[k] and pl[k] != '—' and k < len(head))
                html_ = f'<div class="rowcard"><div class="rc-t">{title}</div>{fields}</div>'
                if n and n + ln > BUDGET: flush()
                parts.append(html_); n += ln
            flush(); continue
    flush()

# intro cards
pack(intro)
intro_slides = slides[:]; slides.clear()
for s in sections:
    lead = s['blocks'][0] if s['blocks'] and s['blocks'][0][0] == 'p' and s['blocks'][0][2] < 260 else None
    if lead: s['blocks'] = s['blocks'][1:]
    num = f'<div class="c-num">{s["num"] or "★"}</div>'
    card(s, None, f'{num}<h2>{E(s["name"])}</h2>' + (f'<p class="c-lead">{lead[1]}</p>' if lead else ''), 'cover')
    pack(s)

# ---------- 3. render ----------
SHORT = {'1':'Стиль','2':'Платформа','3':'Деньги','4':'Первый стрим','5':'Фазы','6':'Апгрейды','7':'Рост','8':'Безопасность','9':'Шпаргалка','':'Источники'}
def render(s, idx):
    sec = s['sec']
    chip = f'<div class="chip">{(sec["num"] + " · ") if sec.get("num") else ""}{E(SHORT.get(sec.get("num",""), "")) if sec["id"]!="intro" else "Вступление"}</div>'
    lab = f'<div class="lbl">{E(s["label"])}</div>' if s['label'] else ''
    return f'<section class="slide {s["cls"]}" data-sec="{sec["id"]}" id="{sec["id"]}-{idx}"><div class="inner">{chip if s["cls"]!="cover" else ""}{lab}{s["html"]}</div></section>'

intro_html = ''.join(render(s, i) for i, s in enumerate(intro_slides))
sec_html = ''.join(render(s, i + len(intro_slides)) for i, s in enumerate(slides))
first_of = {}
for i, s in enumerate(slides):
    first_of.setdefault(s['sec']['id'], f"{s['sec']['id']}-{i + len(intro_slides)}")
toc = ''.join(f'<li><button type="button" data-go="{first_of[s["id"]]}"><span class="n">{s["num"] or "★"}</span><span>{E(s["name"])}</span></button></li>' for s in sections)
tpl = (ROOT / 'tools' / 'reels.html').read_text()
page = tpl.replace('{{INTRO}}', intro_html).replace('{{SECTIONS}}', sec_html).replace('{{TOC}}', toc)
(ROOT / 'index.html').write_text(page)
print('cards:', len(intro_slides) + len(slides) + 3)
