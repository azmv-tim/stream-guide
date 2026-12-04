"""Builds index.html from the Claude Docs XML export (doc.xml) + template.html."""
import re, html, sys, xml.etree.ElementTree as ET
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
x = Path(sys.argv[1]).read_text()
root = ET.fromstring(x)
E = html.escape

def pills(s):
    return re.sub(r'\[(допущение|проверь)([^\]]*)\]',
        lambda m: f'<span class="pill pill-{"a" if m.group(1)=="допущение" else "c"}">{m.group(1)}{m.group(2)}</span>', s)

def inline(el):
    out = ''
    for t in el:
        if t.tag != 'text':
            continue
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
        out += rend(t)
    return pills(out)

def plain(el): return ''.join(el.itertext()).strip()

ids = {}
def slug(n): return f's{n}'
sections = []   # (id, num, title)
out = []
state = {'in_section': False, 'checklist_next': False, 'intro_done': False}
def close_section():
    if state['in_section']:
        out.append('</div></section>'); state['in_section'] = False

def table(el, ctx):
    rows = list(el)
    head = [plain(c) for c in rows[0]]
    kind = 'quiz' if head[:2] == ['Вопрос', 'Твой ответ'] else 'goals' if head == ['Цель', 'План', 'Факт'] else ''
    if len(head) >= 6: kind = 'wide'
    h = [f'<div class="tbl {kind}"><table><thead><tr>' + ''.join(f'<th>{E(c)}</th>' for c in head) + '</tr></thead><tbody>']
    for ri, r in enumerate(rows[1:]):
        cells = list(r)
        tds = []
        for ci, c in enumerate(cells):
            content = ''.join(inline(p) for p in c if p.tag == 'paragraph')
            lab = E(head[ci]) if ci < len(head) else ''
            if kind == 'quiz' and ci == 1:
                content = f'<textarea rows="2" data-store="quiz-{ri}" aria-label="{E(plain(cells[0]))}" placeholder="Твой ответ…"></textarea>'
            if kind == 'goals' and ci == 2:
                content = f'<input type="text" data-store="goal-{ri}" aria-label="Факт: {E(plain(cells[0]))}" placeholder="…">'
            cls = ' class="lead"' if ci == 0 else ''
            empty = '' if (content.strip() or kind) else ' data-empty="1"'
            tds.append(f'<td data-label="{lab}"{cls}{empty}>{content}</td>')
        h.append('<tr>' + ''.join(tds) + '</tr>')
    h.append('</tbody></table></div>')
    if kind == 'quiz':
        h.append('<div class="quiz-actions"><button class="btn" type="button" id="copyQuiz">Скопировать ответы</button><span class="saved" id="quizSaved">Ответы сохраняются в этом браузере</span></div>')
    return ''.join(h)

def lst(el, checklist=False, key='cl'):
    tag = 'ol' if el.get('kind') == 'ordered' else 'ul'
    cls = ' class="checklist"' if checklist else ''
    h = [f'<{tag}{cls}>']
    for i, li in enumerate(el):
        inner = ''
        for p in li:
            if p.tag == 'paragraph': inner += inline(p)
            elif p.tag == 'list': inner += lst(p)
        if checklist:
            h.append(f'<li><label><input type="checkbox" data-check="{key}-{i}"><span>{inner}</span></label></li>')
        else:
            h.append(f'<li>{inner}</li>')
    h.append(f'</{tag}>')
    if checklist:
        h.append(f'<button class="linkbtn reset-check" type="button" data-reset="{key}">Снять все галочки</button>')
    return ''.join(h)

intro = []
title_html = ''
cl_n = 0
for el in root:
    if el.tag == 'paragraph':
        hd = el.get('heading')
        if el.find('date') is not None or el.find('mention') is not None:
            continue
        if hd == '1':
            continue
        if hd == '2':
            close_section()
            t = plain(el)
            m = re.match(r'(\d+)\.\s*(.*)', t)
            num, name = (m.group(1), m.group(2)) if m else ('', t)
            sid = slug(num or 'src')
            sections.append((sid, num, name))
            numhtml = f'<span class="sec-num">{num}</span>' if num else ''
            out.append(f'<section class="sec" id="{sid}"><div class="sec-head">{numhtml}<h2>{E(name)}</h2></div><div class="paper">')
            state['in_section'] = True
            continue
        if hd == '3':
            t = plain(el)
            state['checklist_next'] = 'Чек' in t
            out.append(f'<h3>{inline(el)}</h3>'); continue
        txt = plain(el)
        if not txt: continue
        state['checklist_next'] = txt.startswith('Перед стримом')
        target = out if state['in_section'] else intro
        target.append(f'<p>{inline(el)}</p>')
    elif el.tag == 'list':
        target = out if state['in_section'] else intro
        if state['checklist_next']:
            cl_n += 1
            target.append(lst(el, True, f'cl{cl_n}'))
        else:
            target.append(lst(el))
        state['checklist_next'] = False
    elif el.tag == 'table':
        (out if state['in_section'] else intro).append(table(el, None))
close_section()

SHORT = {'1':'Стиль','2':'Платформа','3':'Деньги','4':'Первый стрим','5':'Фазы','6':'Апгрейды','7':'Рост','8':'Безопасность','9':'Шпаргалка'}
nav = ''.join(f'<a href="#{sid}" data-nav="{sid}"><b>{num}</b>{SHORT.get(num, name)}</a>' if num else f'<a href="#{sid}" data-nav="{sid}">Источники</a>' for sid, num, name in sections)
toc = ''.join(f'<li><a href="#{sid}"><span class="n">{num or "★"}</span><span>{E(name)}</span></a></li>' for sid, num, name in sections)

tpl = (ROOT / 'tools' / 'template.html').read_text()
page = tpl.replace('{{INTRO}}', '\n'.join(intro)).replace('{{SECTIONS}}', '\n'.join(out)).replace('{{NAV}}', nav).replace('{{TOC}}', toc)
(ROOT / 'index.html').write_text(page)
print('ok', len(page), [s[0] for s in sections])
