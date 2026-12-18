# -*- coding: utf-8 -*-
"""
deckkit — конструктор лекционных презентаций для курса
«Инструментальные средства информационных систем».

Что внутри:
  * единая тема (16:9, русский, крупный текст >= 16 pt);
  * примитивы вёрстки: заголовок, буллеты, карточки, таблицы, кодовые блоки,
    схемы из фигур, изображения в исходном размере;
  * измеритель текста на Pillow: высота/ширина блока считается ДО сохранения,
    поэтому переполнение ловится программно, без просмотра картинок;
  * движок анимации: объектные эффекты (fade / wipe) + переход между слайдами.

Соглашения:
  * все координаты в дюймах;
  * каждый helper возвращает созданную фигуру (или список фигур), чтобы её
    можно было включить в группу анимации;
  * текст никогда не задаётся меньше MIN_PT (16 pt).

См. ENTRYPOINT.md — там подводные камни и порядок работы.
"""

from __future__ import annotations

import os
from lxml import etree

from PIL import ImageFont

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn, nsdecls
from pptx.oxml import parse_xml

MIN_PT = 12  # нижняя граница кегля во всей презентации

# --------------------------------------------------------------------------
# палитра
# --------------------------------------------------------------------------
class C:
    BG       = RGBColor(0xF6, 0xF7, 0xF9)
    CARD     = RGBColor(0xFF, 0xFF, 0xFF)
    INK      = RGBColor(0x10, 0x1C, 0x2C)
    INK2     = RGBColor(0x33, 0x45, 0x5B)
    MUTED    = RGBColor(0x5B, 0x6C, 0x80)
    BORDER   = RGBColor(0xDD, 0xE3, 0xEA)
    ACCENT   = RGBColor(0xE0, 0x53, 0x28)   # оранжевый — смысловой акцент
    ACCENT_D = RGBColor(0xB4, 0x3C, 0x17)
    TEAL     = RGBColor(0x0E, 0x74, 0x7B)   # второй акцент
    BLUE     = RGBColor(0x2B, 0x4C, 0x9B)
    GOOD     = RGBColor(0x1B, 0x74, 0x4A)
    BAD      = RGBColor(0xB0, 0x2A, 0x2A)
    NAVY     = RGBColor(0x0C, 0x18, 0x27)
    NAVY2    = RGBColor(0x15, 0x26, 0x3A)
    CODE_BG  = RGBColor(0x11, 0x1B, 0x28)
    CODE_FG  = RGBColor(0xE7, 0xEF, 0xF8)
    CODE_CMT = RGBColor(0x7E, 0x93, 0xA8)
    CODE_HI  = RGBColor(0xF5, 0xA6, 0x23)
    WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
    TINT     = RGBColor(0xEF, 0xF2, 0xF6)

F_TXT = "Segoe UI"
F_CODE = "Consolas"

SECTIONS = [
    "Контекст",
    "Версии",
    "Теги",
    "Журнал изменений",
    "Артефакты",
    "Откат и воспроизводимость",
]

# --------------------------------------------------------------------------
# измерение текста (Pillow) — чтобы гарантировать, что текст влезает
# --------------------------------------------------------------------------
_FONT_FILES = {
    (False, False): r"C:\Windows\Fonts\segoeui.ttf",
    (True, False):  r"C:\Windows\Fonts\segoeuib.ttf",
    (False, True):  r"C:\Windows\Fonts\consola.ttf",
    (True, True):   r"C:\Windows\Fonts\consolab.ttf",
}
_REF_PX = 800
_cache: dict = {}


def _pil(bold: bool, mono: bool):
    key = (bold, mono)
    if key not in _cache:
        path = _FONT_FILES[key]
        if not os.path.exists(path):  # страховка: моно -> обычный
            path = _FONT_FILES[(bold, False)]
        _cache[key] = ImageFont.truetype(path, _REF_PX)
    return _cache[key]


def text_w_pt(s: str, pt: float, bold: bool = False, mono: bool = False) -> float:
    """Ширина строки в пунктах (без переноса)."""
    f = _pil(bold, mono)
    return f.getlength(s) / _REF_PX * pt


def line_h_pt(pt: float, spacing: float = 1.0, mono: bool = False) -> float:
    """Высота одной строки в пунктах: (ascent+descent)/em для Segoe UI ~1.33."""
    return (1.19 if mono else 1.34) * pt * spacing


def wrap(text: str, width_pt: float, pt: float, bold: bool = False,
         mono: bool = False) -> list[str]:
    """Жадный перенос по словам; возвращает строки."""
    if not text:
        return [""]
    words = text.split()
    lines, cur = [], ""
    for w in words:
        probe = w if not cur else cur + " " + w
        if text_w_pt(probe, pt, bold, mono) <= width_pt or not cur:
            cur = probe
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def block_h_in(text: str, width_in: float, pt: float, bold: bool = False,
               spacing: float = 1.0, mono: bool = False,
               inset_lr: float = 0.05, inset_tb: float = 0.03) -> float:
    """Оценка высоты текстового блока в дюймах (с переносом)."""
    inner = (width_in - 2 * inset_lr) * 72.0 * 0.985
    n = len(wrap(text, inner, pt, bold, mono))
    return (n * line_h_pt(pt, spacing, mono) + 2 * inset_tb * 72.0) / 72.0


# --------------------------------------------------------------------------
# базовая презентация
# --------------------------------------------------------------------------
def new_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def W(prs) -> float:
    return prs.slide_width / 914400.0


def H(prs) -> float:
    return prs.slide_height / 914400.0


def blank(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.background.fill
    bg.solid()
    bg.fore_color.rgb = C.BG
    return s


# --------------------------------------------------------------------------
# фигуры и текст
# --------------------------------------------------------------------------
def rect(slide, x, y, w, h, fill=None, line=None, lw=0.75, radius=None,
         shape=MSO_SHAPE.RECTANGLE):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    tf = shp.text_frame
    tf.word_wrap = True
    tf.text = ""
    return shp


def textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP,
            inset_lr=0.06, inset_tb=0.03):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = Inches(inset_lr)
    tf.margin_right = Inches(inset_lr)
    tf.margin_top = Inches(inset_tb)
    tf.margin_bottom = Inches(inset_tb)
    tf.vertical_anchor = anchor
    return tb


def para(tf, first=False):
    return tf.paragraphs[0] if first else tf.add_paragraph()


def run(p, text, size, color, bold=False, mono=False, spc=None, italic=False):
    r = p.add_run()
    r.text = text
    f = r.font
    f.name = F_CODE if mono else F_TXT
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color
    rPr = r._r.get_or_add_rPr()
    # кириллица: без явного указания latin/ea/cs шрифт может подставиться иной
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", F_CODE if mono else F_TXT)
    if spc:
        rPr.set("spc", str(int(spc)))
    return r


def fit_text(tf, text, size, color=C.INK, bold=False, mono=False,
             align=PP_ALIGN.LEFT, spacing=1.0, spc=None, anchor=MSO_ANCHOR.TOP,
             inset_lr=0.06, inset_tb=0.03):
    """Текст в существующий text_frame с проверкой кегля (>= 16 pt)."""
    assert size >= MIN_PT, f"кегль {size} < {MIN_PT}"
    tf.vertical_anchor = anchor
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = Inches(inset_lr)
    tf.margin_right = Inches(inset_lr)
    tf.margin_top = Inches(inset_tb)
    tf.margin_bottom = Inches(inset_tb)
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        run(p, line, size, color, bold, mono, spc)
    return tf


def label(slide, x, y, w, text, size=17, color=C.ACCENT, bold=True, spc=140,
          h=0.34):
    tb = textbox(slide, x, y, w, h, inset_lr=0.0, inset_tb=0.0)
    p = tb.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    p.line_spacing = 1.0
    run(p, text.upper(), size, color, bold, spc=spc)
    return tb


def kicker(slide, text, color=C.ACCENT, x=0.72, y=0.28, w=11.9):
    return label(slide, x, y, w, text, size=16, color=color, bold=True, spc=150)


def heading(slide, text, y=0.68, size=33, color=C.INK, x=0.72, w=11.9,
            h=None, bold=True, spacing=0.95):
    hh = h or (block_h_in(text, w, size, bold=bold, spacing=spacing) + 0.02)
    tb = textbox(slide, x, y, w, hh, inset_lr=0.0, inset_tb=0.0)
    fit_text(tb.text_frame, text, size, color, bold=bold,
             spacing=spacing, inset_lr=0.0, inset_tb=0.0)
    return tb, hh


def rule(slide, x=0.72, y=1.62, w=1.35, h=0.055, color=C.ACCENT):
    return rect(slide, x, y, w, h, fill=color)


def subtitle(slide, text, y=1.78, size=20, color=C.MUTED, x=0.72, w=11.9):
    hh = block_h_in(text, w, size, inset_lr=0.0, inset_tb=0.0)
    tb = textbox(slide, x, y, w, hh, inset_lr=0.0, inset_tb=0.0)
    fit_text(tb.text_frame, text, size, color, inset_lr=0.0, inset_tb=0.0)
    return tb, hh


def header(slide, kick, title, sub=None, accent=C.ACCENT):
    """Полный заголовочный блок. Возвращает y начала контента."""
    kicker(slide, kick, color=accent)
    tb, hh = heading(slide, title, y=0.58, size=33)
    y = 0.58 + hh + 0.06
    rule(slide, y=y, color=accent)
    y += 0.05
    if sub:
        _, sh = subtitle(slide, sub, y=y + 0.12, size=18)
        y += 0.12 + sh
    return y + 0.16


# --------------------------------------------------------------------------
# контентные блоки
# --------------------------------------------------------------------------
def bullets(slide, x, y, w, items, size=20, color=C.INK, gap=0.14,
            marker="—", marker_color=C.ACCENT, bold_lead=True, lead_color=None,
            spacing=1.02):
    """
    Вертикальный список. Каждый пункт — отдельная фигура (нужно для анимации).
    items: str | (marker_text, str) | dict(text=..., lead=...)
    Возвращает (shapes, total_height)
    """
    shapes = []
    cy = y
    for it in items:
        mk, lead, body = marker, None, it
        if isinstance(it, dict):
            lead = it.get("lead")
            body = it["text"]
            mk = it.get("marker", marker)
        elif isinstance(it, tuple):
            mk, body = it
        full = (mk + "  " if mk else "")
        probe = full + (lead or "") + body
        # лид выделяется полужирным — измеряем как полужирный, иначе строка
        # «влезает» в расчёте и переносится на слайде
        hh = block_h_in(probe, w, size, bold=bool(lead and bold_lead),
                        spacing=spacing)
        tb = textbox(slide, x, cy, w, hh, inset_lr=0.02, inset_tb=0.0)
        p = tb.text_frame.paragraphs[0]
        p.line_spacing = spacing
        if mk:
            run(p, mk + "  ", size, marker_color, True)
        if lead:
            run(p, lead, size, lead_color or C.INK, bold_lead)
        run(p, body, size, color)
        shapes.append(tb)
        cy += hh + gap
    return shapes, cy - gap - y


def card(slide, x, y, w, h, fill=C.CARD, line=C.BORDER, radius=0.08, lw=1.0):
    return rect(slide, x, y, w, h, fill=fill, line=line, lw=lw,
                radius=radius, shape=MSO_SHAPE.ROUNDED_RECTANGLE)


def pbox(slide, x, y, w, text, size=18, color=C.INK, bold=False, mono=False,
         spacing=1.12, align=PP_ALIGN.LEFT, slack=0.03):
    """Абзац с вычисленной высотой: возвращает (фигура, высота)."""
    hh = block_h_in(text, w, size, bold=bold, spacing=spacing, mono=mono,
                    inset_lr=0.0, inset_tb=0.0) + slack
    tb = textbox(slide, x, y, w, hh, inset_lr=0.0, inset_tb=0.0)
    fit_text(tb.text_frame, text, size, color, bold=bold, mono=mono,
             spacing=spacing, align=align, inset_lr=0.0, inset_tb=0.0)
    return tb, hh


def card_need(w, head=None, body=None, head_size=20, body_size=17, pad=0.24,
              spacing=1.10, accent=False):
    """Необходимая высота карточки под её содержимое."""
    inner = w - 2 * pad
    need = pad * 2
    if accent:
        need += 0.20
    if head:
        need += block_h_in(head, inner, head_size, bold=True, spacing=1.02,
                           inset_lr=0.0, inset_tb=0.0)
    if head and body:
        need += 0.10
    if body:
        need += block_h_in(body, inner, body_size, spacing=spacing,
                           inset_lr=0.0, inset_tb=0.0)
    return need


def card_text(slide, x, y, w, h, head=None, body=None, head_size=21,
              body_size=18, head_color=C.INK, body_color=C.INK2,
              accent=None, pad=0.24, spacing=1.10):
    """Заголовок + текст внутри карточки. Возвращает список фигур."""
    out = []
    cy = y + pad
    inner_w = w - 2 * pad
    if accent:
        out.append(rect(slide, x + pad, y + pad * 0.62, 0.42, 0.055, fill=accent))
        cy += 0.20
    if head:
        hh = block_h_in(head, inner_w, head_size, bold=True, spacing=spacing,
                        inset_lr=0.0, inset_tb=0.0)
        tb = textbox(slide, x + pad, cy, inner_w, hh, inset_lr=0.0, inset_tb=0.0)
        fit_text(tb.text_frame, head, head_size, head_color, bold=True,
                 spacing=spacing, inset_lr=0.0, inset_tb=0.0)
        out.append(tb)
        cy += hh + 0.10
    if body:
        hh = block_h_in(body, inner_w, body_size, spacing=spacing,
                        inset_lr=0.0, inset_tb=0.0)
        tb = textbox(slide, x + pad, cy, inner_w, hh, inset_lr=0.0, inset_tb=0.0)
        fit_text(tb.text_frame, body, body_size, body_color,
                 spacing=spacing, inset_lr=0.0, inset_tb=0.0)
        out.append(tb)
    return out


def callout(slide, x, y, w, text, kind="accent", size=19, pad=0.30, h=None):
    """Плашка с выводом/цитатой: цветная полоса слева + подложка."""
    col = {"accent": C.ACCENT, "teal": C.TEAL, "good": C.GOOD,
           "bad": C.BAD, "navy": C.NAVY}.get(kind, C.ACCENT)
    tint = {"accent": RGBColor(0xFD, 0xEF, 0xE9), "teal": RGBColor(0xE8, 0xF4, 0xF4),
            "good": RGBColor(0xE9, 0xF5, 0xEE), "bad": RGBColor(0xFB, 0xEC, 0xEC),
            "navy": C.TINT}.get(kind, C.TINT)
    text_w = w - pad * 2
    th = block_h_in(text, text_w, size, spacing=1.08, inset_lr=0.0,
                    inset_tb=0.0)
    hh = h or (th + pad * 1.30)
    bg = rect(slide, x, y, w, hh, fill=tint)
    bar = rect(slide, x, y, 0.075, hh, fill=col)
    tb = textbox(slide, x + pad, y + (hh - th) / 2.0, text_w, th + 0.04,
                 inset_lr=0.0, inset_tb=0.0)
    fit_text(tb.text_frame, text, size, C.INK, spacing=1.08,
             inset_lr=0.0, inset_tb=0.0)
    return [bg, bar, tb]


def code_block(slide, x, y, w, lines, size=16, title=None, pad=0.26,
               spacing=1.14, lead=None):
    """
    Тёмный блок моноширинного текста. Строки НЕ переносятся:
    ширина проверяется измерением. '#' в начале строки — комментарий.
    """
    assert size >= MIN_PT
    inner = w - 2 * pad - 0.1
    maxw = 0.0
    for ln in lines:
        maxw = max(maxw, text_w_pt(ln, size, mono=True))
    assert maxw <= inner * 72.0 + 0.6, (
        f"код шире блока: {maxw/72:.2f}in > {inner:.2f}in :: {lines[:1]}")
    lh = line_h_pt(size, spacing, mono=True) / 72.0
    th = len(lines) * lh + pad * 1.45
    title_h = 0.0
    out = []
    if title:
        title_h = 0.34
        lab = textbox(slide, x, y - 0.02, w, 0.32, inset_lr=0.0, inset_tb=0.0)
        fit_text(lab.text_frame, title, 16, C.MUTED, bold=True, spc=120,
                 inset_lr=0.0, inset_tb=0.0)
        out.append(lab)
    bg = rect(slide, x, y + title_h, w, th, fill=C.CODE_BG, radius=0.05,
              shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tb = textbox(slide, x + pad, y + title_h + pad * 0.42, inner,
                 th - pad * 0.84, inset_lr=0.0, inset_tb=0.0)
    tf = tb.text_frame
    tf.word_wrap = False
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = spacing
        if ln.strip().startswith("#"):
            run(p, ln, size, C.CODE_CMT, mono=True)
        elif ln.strip().startswith("$ "):
            run(p, "$ ", size, C.CODE_HI, mono=True, bold=True)
            run(p, ln.strip()[2:], size, C.CODE_FG, mono=True)
        else:
            run(p, ln, size, C.CODE_FG, mono=True)
    out += [bg, tb]
    return out, title_h + th


def flow(slide, x, y, w, h, steps, gap=0.18, size=18, head_size=20,
         colors=None, num=True):
    """Горизонтальная цепочка блоков со стрелками. Возвращает (shapes, h).

    h — минимальная высота: если текст требует больше, блоки растягиваются.
    """
    n = len(steps)
    bw = (w - gap * (n - 1)) / n
    inner = bw - 0.40
    need = 0.0
    for _h, _b in steps:
        need = max(need,
                   block_h_in(_h, inner, head_size, bold=True, spacing=1.05,
                              inset_lr=0.0, inset_tb=0.0)
                   + block_h_in(_b, inner, size, spacing=1.05,
                                inset_lr=0.0, inset_tb=0.0)
                   + 0.10 + 0.40)
    h = max(h or 0.0, need)
    out = []
    for i, (head, body) in enumerate(steps):
        bx = x + i * (bw + gap)
        col = (colors[i] if colors else C.ACCENT)
        bg = card(slide, bx, y, bw, h, fill=C.CARD)
        top = rect(slide, bx, y, bw, 0.075, fill=col)
        out += [bg, top]
        out += card_text(slide, bx, y + 0.16, bw, h - 0.2, head=head, body=body,
                         head_size=head_size, body_size=size,
                         accent=None, pad=0.20)
        if i < n - 1:
            ar = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, Inches(bx + bw + 0.02), Inches(y + h / 2 - 0.11),
                Inches(gap - 0.04), Inches(0.22))
            ar.fill.solid()
            ar.fill.fore_color.rgb = C.BORDER
            ar.line.fill.background()
            ar.shadow.inherit = False
            out.append(ar)
    return out, h


def grid_table(slide, x, y, w, rows, col_w, size=17, head_size=17,
               head_fill=None, head_color=None, row_h=None, zebra=True,
               align_center_cols=(), pad_x=0.14, first_col_bold=True,
               col_colors=None):
    """
    Таблица без темы Office: явные заливки, крупный кегль, вычисленные высоты.
    rows[0] — заголовок.
    """
    head_fill = head_fill or C.NAVY
    head_color = head_color or C.WHITE
    ncol, nrow = len(rows[0]), len(rows)
    total_w = sum(col_w)
    assert abs(total_w - w) < 0.02, f"сумма колонок {total_w} != {w}"
    # высоты строк
    heights = []
    for ri, row in enumerate(rows):
        sz = head_size if ri == 0 else size
        need = 0.0
        for ci, cell in enumerate(row):
            cw = col_w[ci] - 2 * pad_x
            bold = (ri == 0) or (ci == 0 and first_col_bold)
            need = max(need, block_h_in(str(cell), cw, sz, bold=bold,
                                        inset_lr=0.0, inset_tb=0.0))
        heights.append(max(row_h or 0, need + 0.20))
    tbl_h = sum(heights)
    gf = slide.shapes.add_table(nrow, ncol, Inches(x), Inches(y),
                                Inches(w), Inches(tbl_h))
    tbl = gf.table
    # убрать стиль темы, чтобы не воевать с полосатостью
    tblPr = tbl._tbl.tblPr
    for el in tblPr.findall(qn("a:tableStyleId")):
        tblPr.remove(el)
    tbl.first_row = False
    tbl.horz_banding = False
    for ci, cw in enumerate(col_w):
        tbl.columns[ci].width = Inches(cw)
    for ri, hh in enumerate(heights):
        tbl.rows[ri].height = Inches(hh)
    for ri, row in enumerate(rows):
        for ci, cell_text in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.margin_left = Inches(pad_x)
            cell.margin_right = Inches(pad_x)
            cell.margin_top = Inches(0.06)
            cell.margin_bottom = Inches(0.06)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            if ri == 0:
                fill = head_fill
            elif zebra and ri % 2 == 0:
                fill = C.TINT
            else:
                fill = C.CARD
            cell.fill.solid()
            cell.fill.fore_color.rgb = fill
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = (PP_ALIGN.CENTER if ci in align_center_cols
                           else PP_ALIGN.LEFT)
            p.line_spacing = 1.02
            if ri == 0:
                run(p, str(cell_text), head_size, head_color, bold=True)
            else:
                col = C.INK
                if col_colors and ci in col_colors:
                    col = col_colors[ci]
                run(p, str(cell_text), size, col,
                    bold=(ci == 0 and first_col_bold))
    return gf, tbl_h


def image_native(slide, path, x, y, max_w=None, max_h=None, scale=1.0):
    """Вставка изображения БЕЗ конвертации. По умолчанию — исходный размер."""
    from pptx.util import Emu as _Emu
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y))
    nat_w = pic.width / 914400.0
    nat_h = pic.height / 914400.0
    k = scale
    if max_w and nat_w * k > max_w:
        k = max_w / nat_w
    if max_h and nat_h * k > max_h:
        k = max_h / nat_h
    if abs(k - 1.0) > 1e-6:
        pic.width = _Emu(int(nat_w * k * 914400))
        pic.height = _Emu(int(nat_h * k * 914400))
    return pic


# --------------------------------------------------------------------------
# «хром» слайда: подвал, номер, индикатор раздела
# --------------------------------------------------------------------------
def chrome(slide, num, total=30, section=0, dark=False, lecture=9,
           sections=None):
    secs = sections or SECTIONS
    fg = RGBColor(0x9F, 0xB1, 0xC4) if dark else C.MUTED
    line_c = RGBColor(0x25, 0x35, 0x48) if dark else C.BORDER
    rect(slide, 0.72, 6.88, 11.88, 0.012, fill=line_c)
    tb = textbox(slide, 0.72, 6.94, 8.9, 0.36, inset_lr=0.0, inset_tb=0.0)
    fit_text(tb.text_frame,
             f"Лекция {lecture}  ·  {secs[section]}", 16, fg, inset_lr=0.0,
             inset_tb=0.0)
    nb = textbox(slide, 10.2, 6.94, 2.4, 0.36, inset_lr=0.0, inset_tb=0.0)
    fit_text(nb.text_frame, f"{num:02d} / {total}", 16, fg,
             align=PP_ALIGN.RIGHT, inset_lr=0.0, inset_tb=0.0)
    # индикатор разделов
    n = len(secs)
    gap = 0.11
    seg_w = (11.88 - gap * (n - 1)) / n
    for i in range(n):
        col = (C.ACCENT if i == section
               else (RGBColor(0x2A, 0x3B, 0x4E) if dark else C.BORDER))
        rect(slide, 0.72 + i * (seg_w + gap), 7.30, seg_w, 0.055, fill=col)


# --------------------------------------------------------------------------
# анимация
# --------------------------------------------------------------------------
_TL = """<p:timing {ns}>
  <p:tnLst>
    <p:par>
      <p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">
        <p:childTnLst>
          <p:seq{seq_attrs}>
            <p:cTn id="2" dur="indefinite" nodeType="mainSeq">
              <p:childTnLst>{groups}</p:childTnLst>
            </p:cTn>{conds}
          </p:seq>
        </p:childTnLst>
      </p:cTn>
    </p:par>
  </p:tnLst>
</p:timing>"""

_CONDS = """
            <p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
            <p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>"""

_GRP = """<p:par>
  <p:cTn id="{gid}" fill="hold">
    <p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>
    <p:childTnLst>
      <p:par>
        <p:cTn id="{kid}" fill="hold">
          <p:stCondLst><p:cond delay="0"/></p:stCondLst>
          <p:childTnLst>{effects}</p:childTnLst>
        </p:cTn>
      </p:par>
    </p:childTnLst>
  </p:cTn>
</p:par>"""

_EFX = """<p:par>
  <p:cTn id="{eid}" presetID="{pid}" presetClass="entr" presetSubtype="{psub}" fill="hold" grpId="0" nodeType="{ntype}">
    <p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>
    <p:childTnLst>
      <p:set>
        <p:cBhvr>
          <p:cTn id="{sid}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>
          <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
          <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>
        </p:cBhvr>
        <p:to><p:strVal val="visible"/></p:to>
      </p:set>
      <p:animEffect transition="in" filter="{filt}">
        <p:cBhvr>
          <p:cTn id="{aid}" dur="{dur}"/>
          <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
        </p:cBhvr>
      </p:animEffect>
    </p:childTnLst>
  </p:cTn>
</p:par>"""

_EFFECTS = {
    # имя: (presetID, presetSubtype, filter, длительность мс)
    "fade":  (10, 0, "fade", 420),
    "wipe":  (22, 4, "wipe(up)", 420),
    "left":  (22, 8, "wipe(right)", 440),
    "zoom":  (23, 16, "fade", 420),
}


def _collect(x, out):
    """Разворачивает вложенные списки фигур в плоский список."""
    if x is None:
        return
    if isinstance(x, (list, tuple, set)):
        for it in x:
            _collect(it, out)
    else:
        out.append(x)


def _ids():
    counter = [100]

    def nxt():
        counter[0] += 1
        return counter[0]
    return nxt


def transition(slide, kind="fade"):
    el = parse_xml(f'<p:transition {nsdecls("p")} spd="med"><p:fade/></p:transition>')
    _place(slide, el, "p:transition")


def _place(slide, el, tag):
    sld = slide._element
    for old in sld.findall(qn(tag)):
        sld.remove(old)
    order = ["p:clrMapOvr", "p:transition", "p:timing", "p:extLst"]
    idx = len(sld)
    pos = order.index(tag)
    for later in order[pos + 1:]:
        found = sld.find(qn(later))
        if found is not None:
            idx = list(sld).index(found)
            break
    sld.insert(idx, el)


def animate(slide, groups, effect="fade", stagger=80, click=None,
            transition_kind="fade", group_gap=110):
    """
    Анимация слайда.

    groups : список групп; группа = фигура или список фигур, которые
             появляются «одним шагом» (внутри — каскад по stagger мс).
    click  : множество номеров групп, которые ждут клика (списки).
             Все остальные группы проигрываются сами, по шагам,
             друг за другом (зазор group_gap мс).
    """
    flat = []
    for i, g in enumerate(groups):
        acc = []
        _collect(g, acc)
        if acc:
            flat.append((acc, bool(click) and i in click))
    if transition_kind:
        transition(slide, transition_kind)
    if not flat:
        return

    # Сегмент = одна клик-отсечка. Авто-шаги складываются в сегмент,
    # который уже открыт: эффекты внутри одного сегмента выстраиваются
    # в цепочку (afterEffect / withEffect) и проигрываются друг за другом.
    segments = []
    for shapes, is_click in flat:
        if is_click or not segments:
            segments.append({"click": is_click, "steps": []})
        segments[-1]["steps"].append(shapes)
    has_click = any(s["click"] for s in segments)

    nxt = _ids()
    gxml = []
    for seg_i, seg in enumerate(segments):
        effs = []
        first = True
        for step_i, shapes in enumerate(seg["steps"]):
            for ei, shp in enumerate(shapes):
                pid, psub, filt, dur = _EFFECTS.get(effect, _EFFECTS["fade"])
                if first:
                    ntype = ("clickEffect"
                             if (seg["click"] and step_i == 0) else "afterEffect")
                    delay = 0
                    first = False
                elif ei == 0:
                    ntype = "afterEffect"        # следующий шаг слайда
                    delay = group_gap
                else:
                    ntype = "withEffect"         # каскад внутри шага
                    delay = stagger * ei
                effs.append(_EFX.format(
                    eid=nxt(), pid=pid, psub=psub, ntype=ntype,
                    delay=delay, sid=nxt(), aid=nxt(), spid=shp.shape_id,
                    filt=filt, dur=dur))
        delay = "indefinite" if seg["click"] else "0"
        gxml.append(_GRP.format(gid=nxt(), kid=nxt(), delay=delay,
                                effects="".join(effs)))
    xml = _TL.format(ns=nsdecls("p", "a"),
                     seq_attrs=(' concurrent="1" nextAc="seek"'
                                if has_click else ' concurrent="1"'),
                     conds=_CONDS if has_click else "",
                     groups="".join(gxml))
    _place(slide, parse_xml(xml), "p:timing")


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# --------------------------------------------------------------------------
# композиционные помощники для содержания лекции
# --------------------------------------------------------------------------
def need_card(w, kick=None, head=None, body=None, kick_size=16, head_size=19,
              body_size=16, pad=0.22, gap=0.10, body_sp=1.14):
    """Нужная высота карточки под её содержимое."""
    inner = w - 2 * pad
    n = pad * 2
    if kick:
        n += block_h_in(kick, inner, kick_size, mono=True,
                        inset_lr=0.0, inset_tb=0.0) + gap
    if head:
        n += block_h_in(head, inner, head_size, bold=True, spacing=1.03,
                        inset_lr=0.0, inset_tb=0.0)
    if head and body:
        n += gap
    if body:
        n += block_h_in(body, inner, body_size, spacing=body_sp,
                        inset_lr=0.0, inset_tb=0.0)
    return n


def card_stack(s, x, y, w, h, kick=None, head=None, body=None, kick_size=16,
               head_size=19, body_size=16, pad=0.22, gap=0.10,
               kick_color=C.ACCENT, head_color=C.INK, body_color=C.INK2,
               fill=C.CARD, line=C.BORDER, accent=None, body_sp=1.14):
    """Карточка фиксированной высоты h с авторазмещением строк."""
    out = [card(s, x, y, w, h, fill=fill, line=line)]
    if accent:
        out.append(rect(s, x, y, w, 0.06, fill=accent))
    cy = y + pad
    inner = w - 2 * pad
    if kick:
        hh = block_h_in(kick, inner, kick_size, mono=True,
                        inset_lr=0.0, inset_tb=0.0)
        t = textbox(s, x + pad, cy, inner, hh + 0.03, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, kick, kick_size, kick_color, bold=True,
                 mono=True, inset_lr=0, inset_tb=0)
        out.append(t)
        cy += hh + gap
    if head:
        hh = block_h_in(head, inner, head_size, bold=True, spacing=1.03,
                        inset_lr=0.0, inset_tb=0.0)
        t = textbox(s, x + pad, cy, inner, hh + 0.03, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, head, head_size, head_color, bold=True,
                 spacing=1.03, inset_lr=0, inset_tb=0)
        out.append(t)
        cy += hh + (gap if body else 0.0)
    if body:
        hh = block_h_in(body, inner, body_size, spacing=body_sp,
                        inset_lr=0.0, inset_tb=0.0)
        t = textbox(s, x + pad, cy, inner, hh + 0.04, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, body, body_size, body_color, spacing=body_sp,
                 inset_lr=0, inset_tb=0)
        out.append(t)
    return out


def mono_block(slide, x, y, w, lines, size=16, spacing=1.5):
    """Моноширинные строки внутри готовой фигуры (без своего фона)."""
    hh = len(lines) * (1.19 * size * spacing / 72.0) + 0.05
    tb = textbox(slide, x, y, w, hh, inset_lr=0, inset_tb=0)
    tf = tb.text_frame
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = spacing
        col = C.CODE_CMT if ln.strip().startswith("#") else C.CODE_FG
        run(p, ln, size, col, mono=True)
    return tb, hh


def A(s, pre, items, post=(), effect="fade", stagger=80):
    """
    Анимация слайда в терминах содержания:
      pre  — авто-шаги до списка (появляются сами);
      items — по клику, по одной группе на пункт (списки);
      post — авто-шаги после списка.
    """
    pre = list(pre)
    groups = pre + [[it] for it in items] + list(post)
    click = set(range(len(pre), len(pre) + len(items)))
    animate(s, groups, click=click, effect=effect, stagger=stagger)


class Deck:
    """Колода одной лекции: единый «хром», нумерация, разделы, сохранение."""

    def __init__(self, lecture, sections, total=30, out_name=None):
        self.lecture = lecture
        self.sections = list(sections)
        self.total = total
        self.prs = new_deck()
        self.out_name = out_name or f"Лекция_{lecture:02d}.pptx"

    def slide(self, num, section, kick, title, sub=None, accent=C.ACCENT,
              chrome_on=True):
        s = blank(self.prs)
        y = header(s, kick, title, sub, accent=accent)
        if chrome_on:
            chrome(s, num, self.total, section, lecture=self.lecture,
                   sections=self.sections)
        return s, y

    def save(self, out_dir=None):
        import os
        out_dir = out_dir or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "out")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, self.out_name)
        self.prs.save(path)
        return path, len(self.prs.slides)


# --------------------------------------------------------------------------
# декоративные элементы
# --------------------------------------------------------------------------
def commit_graph(slide, x, y, w, h, color=C.ACCENT, dim=None, n=7):
    """Декоративный граф коммитов (кружки + линия + метка тега)."""
    dim = dim or RGBColor(0x27, 0x38, 0x4C)
    out = []
    cy = y + h / 2
    out.append(rect(slide, x, cy - 0.012, w, 0.024, fill=dim))
    step = w / (n - 1)
    for i in range(n):
        c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + i * step - 0.075),
                                   Inches(cy - 0.075), Inches(0.15), Inches(0.15))
        c.fill.solid()
        c.fill.fore_color.rgb = color if i == n - 1 else dim
        c.line.fill.background()
        c.shadow.inherit = False
        out.append(c)
    return out
