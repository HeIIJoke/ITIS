# -*- coding: utf-8 -*-
"""
Презентация курсового проекта «Сайт кафедры ВТИСиТ».

Сборка:   python build.py
Выход:    out/Курсовой_проект_Сайт_кафедры.pptx

Основа: deckkit (вёрстка) + pro_anim (расширенная анимация: 20 видов входов,
акценты, движение по путям, разные переходы между слайдами).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lxml import etree
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

import deckkit as dk
from deckkit import (C, blank, rect, textbox, fit_text, run, pbox, bullets,
                     card, card_stack, need_card, callout, code_block, flow,
                     grid_table, notes, text_w_pt, block_h_in)
from pro_anim import Timeline

# ---------------------------------------------------------------------------
# палитра сайта кафедры
# ---------------------------------------------------------------------------
C.BG = RGBColor(0xF2, 0xF6, 0xFB)
C.CARD = RGBColor(0xFF, 0xFF, 0xFF)
C.INK = RGBColor(0x0F, 0x21, 0x38)
C.INK2 = RGBColor(0x28, 0x40, 0x5C)
C.MUTED = RGBColor(0x5E, 0x78, 0x96)
C.BORDER = RGBColor(0xD8, 0xE5, 0xF2)
C.ACCENT = RGBColor(0x2C, 0x5A, 0xA0)     # основной синий сайта
C.ACCENT_D = RGBColor(0x1B, 0x3F, 0x78)
C.TEAL = RGBColor(0x2A, 0xB0, 0xC2)        # бирюзовый акцент
C.BLUE = RGBColor(0x4D, 0x8F, 0xE0)
C.GOOD = RGBColor(0x1E, 0x8E, 0x5A)
C.BAD = RGBColor(0xC0, 0x39, 0x2B)
C.NAVY = RGBColor(0x0B, 0x1A, 0x2E)
C.NAVY2 = RGBColor(0x14, 0x2A, 0x46)
C.CODE_BG = RGBColor(0x0D, 0x1D, 0x33)
C.CODE_FG = RGBColor(0xE7, 0xEF, 0xF8)
C.CODE_CMT = RGBColor(0x7E, 0x93, 0xA8)
C.CODE_HI = RGBColor(0xF5, 0xA6, 0x23)
C.TINT = RGBColor(0xE8, 0xF0, 0xFA)
C.WHITE = RGBColor(0xFF, 0xFF, 0xFF)

AMBER = RGBColor(0xF2, 0xA0, 0x3D)
AMBER_BG = RGBColor(0xFD, 0xF1, 0xDF)
RED_BG = RGBColor(0xFB, 0xE9, 0xE7)
GREEN_BG = RGBColor(0xE6, 0xF4, 0xEC)
LIGHT = RGBColor(0x9F, 0xC3, 0xEC)
C.LIGHT = LIGHT
C.AMBER = RGBColor(0xF2, 0xA0, 0x3D)

X0, W = 0.72, 11.88
RIGHT = 12.6
TOTAL = 21
HERE = os.path.dirname(os.path.abspath(__file__))

prs = dk.new_deck()


# ---------------------------------------------------------------------------
# помощники
# ---------------------------------------------------------------------------
def alpha_fill(shp, alpha):
    sf = shp._element.spPr.find(qn("a:solidFill"))
    if sf is None:
        return
    srgb = sf.find(qn("a:srgbClr"))
    if srgb is None:
        return
    a = OxmlElement("a:alpha")
    a.set("val", str(int(alpha * 100000)))
    srgb.append(a)
    return shp


def light_bg(s, dark=False):
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = C.NAVY if dark else C.BG


def decor(s, dark=False):
    """Фоновые пятна отключены: проверка вёрстки считает любую фигуру
    карточкой и ругается на текст рядом с декором. Оставляем чистый фон."""
    return []


def arrow(s, x1, y1, x2, y2, color=None, width=2.2):
    color = color or C.ACCENT
    conn = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1),
                                  Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    ln = conn.line._get_or_add_ln()
    tail = OxmlElement("a:tailEnd")
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    ln.append(tail)
    conn.shadow.inherit = False
    return conn


def chip(s, x, y, text, *, size=14, fg=None, bg=None, pad=0.22, h=0.34):
    fg = fg or C.ACCENT
    bg = bg or C.TINT
    tw = text_w_pt(text.upper(), size, bold=True) / 72.0
    w = tw + pad * 2
    box = rect(s, x, y, w, h, fill=bg, radius=0.5,
               shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tb = textbox(s, x, y + (h - 0.24) / 2 - 0.01, w, 0.26, inset_lr=0, inset_tb=0)
    fit_text(tb.text_frame, text.upper(), size, fg, bold=True, spc=80,
             align=PP_ALIGN.CENTER, inset_lr=0, inset_tb=0)
    return [box, tb]


def head(s, num, kick, title, sub=None, dark=False):
    accent = C.TEAL if dark else C.ACCENT
    chip_fg = C.TEAL if dark else C.ACCENT
    chip_bg = C.NAVY2 if dark else C.TINT
    tcol = C.WHITE if dark else C.INK
    scol = C.LIGHT if dark else C.MUTED
    chp = chip(s, X0, 0.38, kick, fg=chip_fg, bg=chip_bg)
    tb, hh = dk.heading(s, title, y=0.80, size=32, color=tcol)
    y = 0.80 + hh + 0.06
    line = rect(s, X0, y, W, 0.012, fill=C.NAVY2 if dark else C.BORDER)
    seg = rect(s, X0, y - 0.012, 1.15, 0.045, fill=accent)
    groups = [chp, [tb, line, seg]]
    y += 0.14
    if sub:
        sb, sh = dk.subtitle(s, sub, y=y, size=17, color=scol, w=W)
        groups.append([sb])
        y += sh
    return y + 0.18, groups


def foot(s, num, dark=False):
    col = RGBColor(0x7E, 0x93, 0xA8) if dark else C.MUTED
    line = rect(s, X0, 6.86, W, 0.012, fill=C.NAVY2 if dark else C.BORDER)
    lt = textbox(s, X0, 6.92, 8.6, 0.30, inset_lr=0, inset_tb=0)
    fit_text(lt.text_frame, "Курсовой проект · Сайт кафедры ВТИСиТ", 12, col,
             inset_lr=0, inset_tb=0)
    rt = textbox(s, 10.0, 6.92, 2.6, 0.30, inset_lr=0, inset_tb=0)
    fit_text(rt.text_frame, f"{num:02d} / {TOTAL:02d}", 12, col,
             align=PP_ALIGN.RIGHT, inset_lr=0, inset_tb=0)
    track = rect(s, X0, 7.30, W, 0.045, fill=C.NAVY2 if dark else C.BORDER)
    bar = rect(s, X0, 7.30, W * num / TOTAL, 0.045, fill=C.TEAL if dark else C.ACCENT)
    return [line, lt, rt, track], bar


def slide(num, kick, title, sub=None, dark=False):
    s = blank(prs)
    light_bg(s, dark)
    dec = decor(s, dark)
    y, hg = head(s, num, kick, title, sub, dark)
    fl, bar = foot(s, num, dark)
    return s, y, hg, fl, bar


def tile(s, x, y, w, h, kick, head_, body, accent=C.ACCENT, dark=False,
         fill=None, head_size=18, body_size=14, kick_size=13, kick_w=None):
    fill = fill or C.CARD
    out = [card(s, x, y, w, h, fill=fill,
                line=C.NAVY2 if dark else C.BORDER)]
    out.append(rect(s, x, y, w, 0.06, fill=accent))
    cy = y + 0.17
    inner = w - 0.36
    if kick:
        kw = kick_w if kick_w else inner
        kh = block_h_in(kick, kw, kick_size, bold=True, mono=True, inset_lr=0, inset_tb=0)
        t = textbox(s, x + 0.18, cy, kw, kh + 0.02, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, kick, kick_size, accent, bold=True, mono=True,
                 inset_lr=0, inset_tb=0)
        out.append(t)
        cy += kh + 0.05
    if head_:
        hh = block_h_in(head_, inner, head_size, bold=True, spacing=1.0, inset_lr=0, inset_tb=0)
        t = textbox(s, x + 0.18, cy, inner, hh + 0.02, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, head_, head_size, C.WHITE if dark else C.INK,
                 bold=True, spacing=1.0, inset_lr=0, inset_tb=0)
        out.append(t)
        cy += hh + 0.06
    if body:
        bh = block_h_in(body, inner, body_size, spacing=1.08, inset_lr=0, inset_tb=0)
        t = textbox(s, x + 0.18, cy, inner, bh + 0.03, inset_lr=0, inset_tb=0)
        fit_text(t.text_frame, body, body_size, C.LIGHT if dark else C.INK2,
                 spacing=1.08, inset_lr=0, inset_tb=0)
        out.append(t)
    return out


def bullets_small(s, x, y, w, items, size=15, gap=0.10, dark=False,
                  marker_color=None, color=None):
    return bullets(s, x, y, w, items, size=size, gap=gap,
                   color=color or (C.LIGHT if dark else C.INK2),
                   marker_color=marker_color or (C.TEAL if dark else C.ACCENT))


# ===========================================================================
# 01 — обложка
# ===========================================================================
s = blank(prs)
light_bg(s, True)
pic = s.shapes.add_picture(os.path.join(HERE, "campus_real.png"), 0, 0,
                           width=prs.slide_width, height=prs.slide_height)
ov1 = alpha_fill(rect(s, 0, 0, 13.333, 7.5, fill=C.NAVY), 0.84)
ov2 = alpha_fill(rect(s, 0, 0, 8.6, 7.5, fill=C.NAVY), 0.45)
line1 = rect(s, X0, 5.62, 7.4, 0.012, fill=C.TEAL)

kt = textbox(s, X0, 1.02, 8.0, 0.34, inset_lr=0, inset_tb=0)
fit_text(kt.text_frame, "УГТУ · КАФЕДРА ВТИСиТ", 15, C.TEAL, bold=True,
         spc=150, inset_lr=0, inset_tb=0)

tt = textbox(s, X0, 1.55, 7.6, 2.10, inset_lr=0, inset_tb=0)
fit_text(tt.text_frame, "Сайт кафедры\nВТИСиТ", 54, C.WHITE, bold=True,
         spacing=1.0, inset_lr=0, inset_tb=0)

st = textbox(s, X0, 3.62, 7.4, 1.0, inset_lr=0, inset_tb=0)
fit_text(st.text_frame,
         "Информационная система кафедры: расписание,\n"
         "новости, учебные материалы и преподаватели",
         19, C.LIGHT, spacing=1.25, inset_lr=0, inset_tb=0)

techs = ["FastAPI", "PostgreSQL", "Docker", "JWT"]
chips = []
cx = X0
for i, t in enumerate(techs):
    w = text_w_pt(t, 14, True) / 72 + 0.5
    box = rect(s, cx, 4.98, w, 0.42, fill=C.NAVY2, line=C.TEAL, lw=0.9,
               radius=0.5, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tb = textbox(s, cx, 5.04, w, 0.30, inset_lr=0, inset_tb=0)
    fit_text(tb.text_frame, t, 14, C.WHITE, bold=True, align=PP_ALIGN.CENTER,
             inset_lr=0, inset_tb=0)
    chips.append([box, tb])
    cx += w + 0.16

bot = textbox(s, X0, 5.85, 7.4, 0.34, inset_lr=0, inset_tb=0)
fit_text(bot.text_frame, "Курсовой проект · Ухта · 2026", 15, C.MUTED,
         bold=True, spc=80, inset_lr=0, inset_tb=0)

# правая карточка со статистикой
card_s = alpha_fill(rect(s, 9.05, 1.62, 3.55, 4.35, fill=C.NAVY2, line=C.TEAL, lw=1.0,
                         radius=0.10, shape=MSO_SHAPE.ROUNDED_RECTANGLE), 0.86)
card_f = rect(s, 9.30, 1.62, 1.25, 0.06, fill=C.ACCENT)
st_title = textbox(s, 9.30, 1.82, 3.0, 0.30, inset_lr=0, inset_tb=0)
fit_text(st_title.text_frame, "ПРОЕКТ В ЦИФРАХ", 13, C.TEAL, bold=True,
         spc=120, inset_lr=0, inset_tb=0)
nums = [("19", "таблиц в PostgreSQL"), ("4", "роли доступа"),
        ("8", "разделов сайта"), ("18", "автотестов pytest")]
stat_groups = []
cy = 2.30
for big, cap in nums:
    num = textbox(s, 9.30, cy, 1.05, 0.62, inset_lr=0, inset_tb=0)
    fit_text(num.text_frame, big, 34, C.BLUE, bold=True, inset_lr=0, inset_tb=0)
    cap_t = textbox(s, 10.32, cy + 0.14, 2.1, 0.46, inset_lr=0, inset_tb=0)
    fit_text(cap_t.text_frame, cap, 14, C.LIGHT, inset_lr=0, inset_tb=0)
    stat_groups.append([num, cap_t])
    cy += 0.88

tl = Timeline(s, transition="fade")
tl.add(pic, "zoom_out", trigger="auto", dur=1800)
tl.add([ov1, ov2], "fade", trigger="auto", dur=900)
tl.add([kt, tt], "rise", trigger="auto", delay=150, dur=650, stagger=90)
tl.add(st, "fade", trigger="auto", delay=200, dur=500)
tl.add(chips, "zoom", trigger="auto", delay=100, dur=480, stagger=90)
tl.add([line1, bot], "fade", trigger="auto", delay=120, dur=500)
tl.add([card_s, card_f, st_title], "right", trigger="auto", delay=200, dur=520)
tl.add(stat_groups, "rise", trigger="auto", delay=120, dur=450, stagger=90)
tl.emph(stat_groups[0][0], "pulse", repeat="indefinite", dur=1800, delay=1200)
tl.apply()
notes(s, "Титульный слайд: сайт кафедры ВТИСиТ — курсовой проект. "
         "В правой карточке ключевые цифры: 19 таблиц, 4 роли, 8 разделов, "
         "18 автотестов.")

# ===========================================================================
# 02 — проблема и решение
# ===========================================================================
s, y, hg, fl, bar = slide(2, "Проблема", "Зачем кафедре единая платформа",
                          "Информация разбросана по файлам, чатам и личным архивам")
cy0 = y + 0.08
cw2, gap2 = 5.45, 0.98
ch = 3.30
left_items = ["Расписание — в файлах", "Новости — в чатах",
              "Материалы — в папках", "Преподаватели — в таблицах"]
right_items = ["Расписание по группам", "Новости с категориями",
               "Материалы с проверкой", "Карточки преподавателей"]

l_bg = card(s, X0, cy0, cw2, ch, fill=RED_BG, line=RGBColor(0xF0, 0xC9, 0xC3))
r_bg = card(s, X0 + cw2 + gap2, cy0, cw2, ch, fill=GREEN_BG,
            line=RGBColor(0xBF, 0xE0, 0xCC))
l_k, l_h, l_b = chip(s, X0 + 0.34, cy0 + 0.28, "Как было", fg=C.BAD, bg=C.WHITE), \
    textbox(s, X0 + 0.34, cy0 + 0.74, 4.8, 0.42, inset_lr=0, inset_tb=0), \
    None
fit_text(l_h.text_frame, "Разрозненные данные", 23, C.INK, bold=True,
         inset_lr=0, inset_tb=0)
r_x = X0 + cw2 + gap2
r_k, r_h, r_b = chip(s, r_x + 0.34, cy0 + 0.28, "Что даёт сайт", fg=C.GOOD, bg=C.WHITE), \
    textbox(s, r_x + 0.34, cy0 + 0.74, 4.8, 0.42, inset_lr=0, inset_tb=0), \
    None
fit_text(r_h.text_frame, "Единая точка входа", 23, C.INK, bold=True,
         inset_lr=0, inset_tb=0)
l_list, _ = bullets_small(s, X0 + 0.34, cy0 + 1.32, 4.9, left_items, size=16, gap=0.14,
                          marker_color=C.BAD)
r_list, _ = bullets_small(s, r_x + 0.34, cy0 + 1.32, 4.9, right_items, size=16, gap=0.14,
                          marker_color=C.GOOD)
ar = arrow(s, X0 + cw2 + 0.20, cy0 + ch / 2, X0 + cw2 + gap2 - 0.20, cy0 + ch / 2,
           color=C.ACCENT, width=3)
call = callout(s, X0, cy0 + ch + 0.28, W,
               "Студент, преподаватель и администратор работают с одними "
               "данными, но разными правами.",
               kind="navy", size=17, pad=0.24)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add([l_bg, l_k, l_h], "left", trigger="auto", delay=80, dur=480)
tl.add(l_list, "fade", trigger="auto", delay=60, dur=380, stagger=80)
tl.add(ar, "wipe_left", trigger="auto", delay=100, dur=350)
tl.add([r_bg, r_k, r_h], "right", trigger="auto", delay=80, dur=480)
tl.add(r_list, "fade", trigger="auto", delay=60, dur=380, stagger=80)
tl.add(call, "rise", trigger="auto", delay=120, dur=440)
tl.emph(l_k[0], "pulse", repeat=2, dur=420, trigger="auto", delay=400)
tl.apply()
notes(s, "Слева — как информация о кафедре разрознена, справа — что даёт "
         "единый сайт с разграничением прав.")

# ===========================================================================
# 03 — цель и задачи
# ===========================================================================
s, y, hg, fl, bar = slide(3, "Цель", "Цель и задачи проекта",
                          "Спроектировать и реализовать веб-приложение кафедры")
goal_bg = card(s, X0, y, W, 1.30, fill=C.TINT, line=RGBColor(0xC3, 0xD6, 0xEE))
goal_lbl = textbox(s, X0 + 0.32, y + 0.14, 2.0, 0.28, inset_lr=0, inset_tb=0)
fit_text(goal_lbl.text_frame, "ЦЕЛЬ", 14, C.ACCENT, bold=True, spc=140,
         inset_lr=0, inset_tb=0)
goal_tx = textbox(s, X0 + 0.32, y + 0.46, W - 0.64, 0.80, inset_lr=0, inset_tb=0)
fit_text(goal_tx.text_frame,
         "Единое веб-приложение с разграничением ролей: расписание, новости, "
         "учебные материалы, преподаватели и администрирование",
         18, C.INK, bold=True, spacing=1.08, inset_lr=0, inset_tb=0)
tasks = [
    ("01", "Предметная", "Роли и страницы кафедры, границы системы"),
    ("02", "Данные", "19 таблиц PostgreSQL и схема API"),
    ("03", "Интерфейс", "SPA-роутер, расписание по неделям"),
    ("04", "Безопасность", "JWT, Argon2, роли, отключение регистрации"),
    ("05", "Запуск и CI", "Docker Compose, pytest, CI, деплой"),
]
tw5 = (W - 4 * 0.16) / 5
need = max(need_card(tw5, kick=t[0], head=t[1], body=t[2], kick_size=13,
                     head_size=18, body_size=14, pad=0.20) for t in tasks)
y2 = y + 1.30 + 0.26
task_groups = []
for i, (n, hd, bd) in enumerate(tasks):
    cx = X0 + i * (tw5 + 0.16)
    acc = [C.ACCENT, C.TEAL, C.BAD, C.AMBER, C.GOOD][i]
    task_groups.append(tile(s, cx, y2, tw5, max(need, 2.05), n, hd, bd, accent=acc,
                            head_size=18, body_size=15, kick_size=13))
tl = Timeline(s, transition="cover", direction="u")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add([goal_bg, goal_lbl, goal_tx], "zoom", trigger="auto", delay=80, dur=480)
tl.add(task_groups, "rise", trigger="auto", delay=120, dur=420, stagger=110)
tl.emph(task_groups[0][0], "pulse", repeat=2, dur=400, trigger="with", delay=500)
tl.apply()
notes(s, "Цель одна, задач пять: от изучения ролей до инфраструктуры и "
         "автоматизации.")

# ===========================================================================
# 04 — роли
# ===========================================================================
s, y, hg, fl, bar = slide(4, "Роли", "Четыре роли и их права",
                          "Публичная регистрация отключена: аккаунты создаёт администратор")
roles = [
    ("Гость", "публичный доступ", C.MUTED,
     "Главная, о кафедре, новости, преподаватели",
     "Расписание — после входа",
     "Без регистрации"),
    ("Студент", "расписание и материалы", C.ACCENT,
     "Расписание своей группы",
     "Личный кабинет",
     "Загрузка учебных материалов"),
    ("Преподаватель", "расписание и материалы", C.TEAL,
     "Просмотр расписания",
     "Доступ к материалам",
     "Личный кабинет"),
    ("Администратор", "управление сайтом", C.BAD,
     "Панель /admin: пользователи, роли",
     "Новости, преподаватели, расписание",
     "Проверка материалов"),
]
rw = (W - 3 * 0.16) / 4
rgroups = []
for i, (name, tag, col, *items_) in enumerate(roles):
    cx = X0 + i * (rw + 0.16)
    g = [card(s, cx, y, rw, 3.55, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, rw, 0.07, fill=col)]
    t = textbox(s, cx + 0.22, y + 0.25, rw - 0.44, 0.42, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, name, 21, C.INK, bold=True, inset_lr=0, inset_tb=0)
    tag_t = textbox(s, cx + 0.22, y + 0.72, rw - 0.44, 0.30, inset_lr=0, inset_tb=0)
    fit_text(tag_t.text_frame, tag, 13, col, bold=True, spc=40, inset_lr=0, inset_tb=0)
    bl, _ = bullets_small(s, cx + 0.22, y + 1.12, rw - 0.40, items_, size=14, gap=0.12,
                          marker_color=col)
    g += [t, tag_t] + bl
    rgroups.append(g)
note = callout(s, X0, y + 3.55 + 0.26, W,
               "Роль администратора назначается только локальной командой "
               "manage_auth: повышенных прав через интерфейс не выдают.",
               kind="teal", size=16, pad=0.22)
tl = Timeline(s, transition="wipe", direction="d")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(rgroups, "left", trigger="auto", delay=100, dur=480, stagger=130)
tl.add(note, "fade", trigger="auto", delay=100, dur=420)
tl.emph(rgroups[3][0], "pulse", repeat=2, dur=420, trigger="with", delay=600)
tl.apply()
notes(s, "Четыре роли: гость, студент, преподаватель, администратор. "
         "Регистрация закрыта, администратор создаётся командой manage_auth.")

# ===========================================================================
# 05 — архитектура
# ===========================================================================
s, y, hg, fl, bar = slide(5, "Архитектура", "Как устроено решение",
                          "Один FastAPI-сервис отдаёт статику и API, данные — в PostgreSQL")
ay = y + 0.10
ah = 1.72
boxes = [
    ("Браузер", "SPA: router.js, страницы\nи fetch-запросы", 2.95, C.BLUE),
    ("FastAPI", "API /api/*, статика frontend/,\nфайлы /uploads", 4.10, C.ACCENT),
    ("PostgreSQL 17", "19 таблиц, SQLAlchemy,\nмиграции при старте", 3.35, C.TEAL),
]
bw_sum = sum(b[2] for b in boxes)
gapx = (W - bw_sum - 0.20) / 2
cx = X0
bgroups = []
arrows = []
for i, (hd, bd, bw, col) in enumerate(boxes):
    g = [card(s, cx, ay, bw, ah, fill=C.CARD, line=C.BORDER),
         rect(s, cx, ay, bw, 0.06, fill=col)]
    t = textbox(s, cx + 0.22, ay + 0.22, bw - 0.44, 0.40, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 20, C.INK, bold=True, inset_lr=0, inset_tb=0)
    b = textbox(s, cx + 0.22, ay + 0.72, bw - 0.44, 0.80, inset_lr=0, inset_tb=0)
    fit_text(b.text_frame, bd, 14, C.INK2, spacing=1.12, inset_lr=0, inset_tb=0)
    g += [t, b]
    bgroups.append(g)
    if i < 2:
        x1 = cx + bw + 0.06
        x2 = cx + bw + gapx - 0.06
        arrows.append(arrow(s, x1, ay + ah / 2, x2, ay + ah / 2, color=C.MUTED, width=2.2))
        arrows.append(textbox(s, x1, ay + ah / 2 - 0.44, x2 - x1, 0.28, inset_lr=0, inset_tb=0))
        fit_text(arrows[-1].text_frame, "HTTPS" if i == 0 else "SQL",
                 12, C.MUTED, align=PP_ALIGN.CENTER, inset_lr=0, inset_tb=0)
    cx += bw + gapx

# панель Docker Compose
py = ay + ah + 0.34
pbg = alpha_fill(rect(s, X0, py, W, 1.62, fill=C.TINT, line=RGBColor(0xC3, 0xD6, 0xEE),
                     lw=1.0, radius=0.08, shape=MSO_SHAPE.ROUNDED_RECTANGLE), 1.0)
pl = textbox(s, X0 + 0.26, py + 0.14, 4.0, 0.28, inset_lr=0, inset_tb=0)
fit_text(pl.text_frame, "DOCKER COMPOSE", 13, C.ACCENT, bold=True, spc=140,
         inset_lr=0, inset_tb=0)
chips_d = []
cd = [("app", "uvicorn · порт 8080"), ("db", "postgres:17 · health"),
      ("pgdata", "volume · данные БД"), ("uploads", "volume · файлы"),
      ("network itis", "bridge-сеть")]
cxx = X0 + 0.26
for nm, ds in cd:
    wv = 2.12 if nm != "network itis" else 1.62
    ch_bg = alpha_fill(rect(s, cxx, py + 0.52, wv, 0.86, fill=C.WHITE,
                            line=C.BORDER, lw=0.75, radius=0.08,
                            shape=MSO_SHAPE.ROUNDED_RECTANGLE), 1.0)
    ct1 = textbox(s, cxx + 0.14, py + 0.60, wv - 0.28, 0.28, inset_lr=0, inset_tb=0)
    fit_text(ct1.text_frame, nm, 14, C.INK, bold=True, mono=True, inset_lr=0, inset_tb=0)
    ct2 = textbox(s, cxx + 0.14, py + 0.92, wv - 0.28, 0.40, inset_lr=0, inset_tb=0)
    fit_text(ct2.text_frame, ds, 12, C.MUTED, spacing=1.05, inset_lr=0, inset_tb=0)
    chips_d.append([ch_bg, ct1, ct2])
    cxx += wv + 0.14

call = callout(s, X0, py + 1.62 + 0.20, W,
               "Сборка и доставка: GitHub Actions проверяет коммит и "
               "отправляет webhook на сервер после слияния в main.",
               kind="navy", size=15, pad=0.20)
tl = Timeline(s, transition="fade")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(bgroups[0], "zoom", trigger="auto", delay=80, dur=480)
tl.add(arrows[:2], "wipe_left", trigger="auto", delay=60, dur=320, stagger=0)
tl.add(bgroups[1], "zoom", trigger="auto", delay=60, dur=480)
tl.add(arrows[2:], "wipe_left", trigger="auto", delay=60, dur=320)
tl.add(bgroups[2], "zoom", trigger="auto", delay=60, dur=480)
tl.add([pbg, pl], "wipe", trigger="auto", delay=120, dur=420)
tl.add(chips_d, "rise", trigger="auto", delay=80, dur=380, stagger=90)
tl.add(call, "fade", trigger="auto", delay=120, dur=420)
tl.emph(chips_d[1][0], "pulse", repeat=2, dur=420, trigger="with", delay=600)
tl.apply()
notes(s, "Архитектура: SPA-фронтенд ходит в FastAPI, FastAPI — в PostgreSQL; "
         "всё поднимается в Docker Compose.")

# ===========================================================================
# 06 — стек
# ===========================================================================
s, y, hg, fl, bar = slide(6, "Стек", "Технологии проекта",
                          "Минимум зависимостей: сервер, БД, фронтенд без сборки, Docker и CI")
stack = [
    ("FastAPI", "веб-фреймворк и API", C.ACCENT),
    ("SQLAlchemy", "ORM и запросы", C.TEAL),
    ("PostgreSQL 17", "база данных", C.BLUE),
    ("PyJWT + pwdlib", "JWT и Argon2", C.BAD),
    ("Vanilla JS", "SPA-роутер без сборки", C.AMBER),
    ("Docker", "multi-stage образ", C.ACCENT2 if hasattr(C, "ACCENT2") else C.ACCENT),
    ("GitHub Actions", "CI и webhook", C.GOOD),
    ("pytest", "18 автотестов", C.MUTED),
]
sw = (W - 3 * 0.16) / 4
sh = 1.72
sg = []
for i, (nm, ds, col) in enumerate(stack):
    cx = X0 + (i % 4) * (sw + 0.16)
    cy = y + (i // 4) * (sh + 0.18)
    sg.append(tile(s, cx, cy, sw, sh, None, nm, ds, accent=col, head_size=20,
                   body_size=15, kick_size=13))
call6 = callout(s, X0, y + 2 * sh + 0.18 + 0.26, W,
                "Один сервис без отдельной сборки фронтенда: проект просто "
                "запускать, проверять и защищать.",
                kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="u")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(sg, "left", trigger="auto", delay=100, dur=420, stagger=70)
tl.add(call6, "fade", trigger="auto", delay=100, dur=380)
tl.emph(sg[0][0], "pulse", repeat=2, dur=380, trigger="with", delay=500)
tl.apply()
notes(s, "Стек: FastAPI, SQLAlchemy, PostgreSQL 17, PyJWT и pwdlib, "
         "чистый JavaScript без сборки, Docker и GitHub Actions.")

# ===========================================================================
# 07 — карта сайта
# ===========================================================================
s, y, hg, fl, bar = slide(7, "Разделы", "Карта сайта: восемь разделов",
                          "Публичные страницы и разделы, доступные после входа")
pages = [
    ("/", "Главная", "открыто", "баннер, блоки, новости", C.ACCENT),
    ("/about", "О кафедре", "открыто", "история, программы, контакты", C.TEAL),
    ("/schedule", "Расписание", "вход", "группы, недели, пары", C.BLUE),
    ("/news", "Новости", "открыто", "список и подробности", C.AMBER),
    ("/materials", "Материалы", "студент", "загрузка и каталог", C.GOOD),
    ("/teachers", "Преподаватели", "открыто", "список и профили", C.ACCENT),
    ("/faq", "FAQ", "открыто", "частые вопросы", C.MUTED),
    ("/admin", "Панель", "админ", "пользователи, роли, контент", C.BAD),
]
pg = []
for i, (route, nm, acc, desc, col) in enumerate(pages):
    cx = X0 + (i % 4) * (sw + 0.16)
    cy = y + (i // 4) * (sh + 0.18)
    tw = text_w_pt(acc.upper(), 12, True) / 72 + 0.28
    g = tile(s, cx, cy, sw, sh, route, nm, desc, accent=col, head_size=19,
             body_size=14, kick_size=14, kick_w=sw - 0.18 - tw - 0.36)
    # чип доступа
    ch = chip(s, cx + sw - 0.14 - tw, cy + 0.14, acc, size=12,
              fg=col, bg=C.BG if acc != "публично" else C.TINT,
              pad=0.14, h=0.26)
    pg.append(g + ch)
call7 = callout(s, X0, y + 2 * sh + 0.18 + 0.26, W,
                "Публичные разделы открыты всем; расписание — после входа, "
                "интерфейс администратора — только для роли admin.",
                kind="accent", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(pg[0], "left", trigger="auto", delay=80, dur=420)
tl.add(pg[1], "rise", trigger="auto", delay=40, dur=420)
tl.add(pg[2], "zoom", trigger="auto", delay=40, dur=420)
tl.add(pg[3], "right", trigger="auto", delay=40, dur=420)
tl.add(pg[4], "fall", trigger="auto", delay=40, dur=420)
tl.add(pg[5], "wheel", trigger="auto", delay=40, dur=420)
tl.add(pg[6], "dissolve", trigger="auto", delay=40, dur=420)
tl.add(pg[7], "diamond", trigger="auto", delay=40, dur=420)
tl.add(call7, "fade", trigger="auto", delay=80, dur=380)
tl.emph(pg[7][0], "pulse", repeat=2, dur=420, trigger="with", delay=400)
tl.apply()
notes(s, "Восемь разделов: публичные страницы и закрытые разделы для "
         "студента и администратора.")

# ===========================================================================
# 08 — путь запроса
# ===========================================================================
s, y, hg, fl, bar = slide(8, "Поток", "Как проходит запрос",
                          "SPA подменяет шаблон без перезагрузки, данные приходят из API")
steps8 = [
    ("Браузер", "SPA-страница"),
    ("router.js", "маршрут по URL"),
    ("fetch /api", "HTTP-запрос"),
    ("FastAPI", "роутер и права"),
    ("SQLAlchemy", "ORM и SQL"),
    ("PostgreSQL", "данные"),
]
bw8 = (W - 5 * 0.22) / 6
bh8 = 1.18
sg8 = []
for i, (hd, ds) in enumerate(steps8):
    cx = X0 + i * (bw8 + 0.22)
    col = [C.BLUE, C.TEAL, C.AMBER, C.ACCENT, C.TEAL, C.GOOD][i]
    g = [card(s, cx, y, bw8, bh8, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, bw8, 0.05, fill=col)]
    t = textbox(s, cx + 0.12, y + 0.16, bw8 - 0.24, 0.30, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 14, C.INK, bold=True, mono=(i in (1, 2)),
             inset_lr=0, inset_tb=0)
    d = textbox(s, cx + 0.12, y + 0.50, bw8 - 0.24, 0.55, inset_lr=0, inset_tb=0)
    fit_text(d.text_frame, ds, 13, C.MUTED, spacing=1.05, inset_lr=0, inset_tb=0)
    g += [t, d]
    sg8.append(g)
arrs8 = []
for i in range(5):
    x1 = X0 + i * (bw8 + 0.22) + bw8 + 0.03
    arrs8.append(arrow(s, x1, y + bh8 / 2, x1 + 0.16, y + bh8 / 2,
                       color=C.MUTED, width=1.8))

y2 = y + bh8 + 0.30
code8, chh8 = code_block(s, X0, y2, 6.55, [
    "// страница: запрос к API",
    "const r = await fetch('/api/schedule?week=12');",
    "if (!r.ok) return showError(r);",
    "render(await r.json());",
], size=15, title="ФРОНТЕНД")
bl8, bh8_ = bullets_small(s, 7.55, y2, 5.05, [
    "Роутер подменяет шаблон по URL",
    "API отвечает JSON, ошибки — полем detail",
    "Права проверяет сервер, а не интерфейс",
], size=15, gap=0.12)
call = callout(s, X0, y2 + max(chh8, bh8_) + 0.16, W,
               "Один origin: статика и API отдаются одним FastAPI-приложением, "
               "отдельного веб-сервера нет.",
               kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="wipe", direction="d")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
for i in range(6):
    tl.add(sg8[i], "wipe_left", trigger="auto", delay=60, dur=360)
    if i < 5:
        tl.add(arrs8[i], "fade", trigger="auto", delay=20, dur=200)
tl.add(code8, "rise", trigger="auto", delay=120, dur=420)
tl.add(bl8, "fade", trigger="auto", delay=80, dur=360, stagger=80)
tl.add(call, "fade", trigger="auto", delay=100, dur=380)
tl.emph(sg8[3][0], "pulse", repeat=2, dur=420, trigger="with", delay=400)
tl.apply()
notes(s, "Путь запроса: браузер, роутер, fetch, FastAPI, SQLAlchemy, "
         "PostgreSQL и обратно JSON.")

# ===========================================================================
# 09 — преподаватели
# ===========================================================================
s, y, hg, fl, bar = slide(9, "Преподаватели", "Модуль «Преподаватели»",
                          "Публичные карточки и управление из панели администратора")
cw9 = (W - 0.24) / 2
ch9 = 2.10
def card_block(s, x, cy, w, h, kick_txt, head_txt, items, col):
    bg = card(s, x, cy, w, h, fill=C.CARD, line=C.BORDER)
    g = [bg, rect(s, x, cy, w, 0.06, fill=col)]
    k = textbox(s, x + 0.26, cy + 0.18, w - 0.52, 0.26, inset_lr=0, inset_tb=0)
    fit_text(k.text_frame, kick_txt, 13, col, bold=True, spc=120,
             inset_lr=0, inset_tb=0)
    hd = textbox(s, x + 0.26, cy + 0.48, w - 0.52, 0.36, inset_lr=0, inset_tb=0)
    fit_text(hd.text_frame, head_txt, 20, C.INK, bold=True, inset_lr=0, inset_tb=0)
    bl_, _ = bullets_small(s, x + 0.26, cy + 0.96, w - 0.50, items, size=15,
                           gap=0.10, marker_color=col)
    return g + [k, hd] + bl_


g9a = card_block(s, X0, y, cw9, 2.35, "ПУБЛИЧНО", "Карточки кафедры",
                 ["Список с должностями и званиями",
                  "Профиль: биография, контакты, фото"], C.ACCENT)
g9b = card_block(s, X0 + cw9 + 0.24, y, cw9, 2.35, "ТОЛЬКО ADMIN", "Управление",
                 ["Создание, правка и удаление",
                  "Должности, степени, звания и фото"], C.BAD)
ty9 = y + 2.35 + 0.28
rows9 = [["Метод", "Путь", "Доступ"],
         ["GET", "/api/teachers/public", "публично"],
         ["GET", "/api/teachers", "admin"],
         ["POST / PATCH / DELETE", "/api/teachers/{id}", "admin"]]
gf9, th9 = grid_table(s, X0, ty9, W, rows9, [3.10, 5.60, 3.18], size=15,
                      head_size=15, col_colors={0: C.ACCENT})
tl = Timeline(s, transition="dissolve")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(g9a, "left", trigger="auto", delay=100, dur=460, stagger=70)
tl.add(g9b, "right", trigger="auto", delay=100, dur=460, stagger=70)
tl.add([gf9], "wipe", trigger="auto", delay=120, dur=420)
tl.emph(g9b[0], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Преподаватели: публичный список и профили, управление только "
         "администратором.")

# ===========================================================================
# 10 — расписание
# ===========================================================================
s, y, hg, fl, bar = slide(10, "Расписание", "Модуль «Расписание»",
                          "Группы, пары и недели: просмотр для ролей, правка для администратора")
days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб"]
gx, gy = X0, y + 0.10
gw, gh_ = 0.92, 0.52
g_grid = []
for i, d in enumerate(days):
    t = textbox(s, gx + i * (gw + 0.08), gy, gw, 0.28, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, d, 13, C.MUTED, bold=True, align=PP_ALIGN.CENTER,
             inset_lr=0, inset_tb=0)
    g_grid.append(t)
plan_demo = {
    (0, 0): ("Мат", C.TINT, C.ACCENT), (0, 1): ("ОС", C.TINT, C.ACCENT),
    (1, 0): ("БД", C.TINT, C.TEAL), (1, 2): ("Сети", C.TINT, C.TEAL),
    (2, 1): ("ООП", C.TINT, C.ACCENT), (2, 2): ("БД", C.TINT, C.ACCENT),
    (3, 0): ("Web", C.TINT, C.BAD), (3, 1): ("ООП", C.TINT, C.BAD),
    (4, 0): ("Сети", C.TINT, C.AMBER), (4, 1): ("Web", C.TINT, C.AMBER),
    (5, 0): ("Кур", C.TINT, C.GOOD),
}
cells = []
for r in range(4):
    for c in range(6):
        cell_bg = rect(s, gx + c * (gw + 0.08), gy + 0.34 + r * (gh_ + 0.08), gw, gh_,
                       fill=C.WHITE, line=C.BORDER, lw=0.75, radius=0.10,
                       shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        cell = [cell_bg]
        if (c, r) in plan_demo:
            nm, bgc, col = plan_demo[(c, r)]
            cell_bg.fill.solid()
            cell_bg.fill.fore_color.rgb = bgc
            cell_bg.line.color.rgb = col
            ct = textbox(s, gx + c * (gw + 0.08) + 0.06, gy + 0.34 + r * (gh_ + 0.08) + 0.12,
                         gw - 0.12, 0.28, inset_lr=0, inset_tb=0)
            fit_text(ct.text_frame, nm, 12, col, bold=True, align=PP_ALIGN.CENTER,
                     inset_lr=0, inset_tb=0)
            cell.append(ct)
        cells.append(cell)
rx = X0 + 6 * (gw + 0.08) + 0.35
rb, _ = bullets_small(s, rx, y, RIGHT - rx, [
    "Просмотр по группам и переключение недель",
    "Доступ: студент, преподаватель, администратор",
    "Правка /schedule/edit — только admin",
    "Таблицы: schedules, class_times, subjects, schedule_changes",
], size=14, gap=0.12)
call10 = callout(s, X0, gy + 0.34 + 4 * (gh_ + 0.08) + 0.18, W,
                 "Сохранение расписания заменяет занятия группы на выбранную "
                 "неделю; связанные замены удаляются каскадом.",
                 kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(g_grid, "fade", trigger="auto", delay=80, dur=300, stagger=40)
tl.add(cells, "zoom", trigger="auto", delay=60, dur=340, stagger=25)
tl.add(rb, "rise", trigger="auto", delay=100, dur=380, stagger=80)
tl.add(call10, "fade", trigger="auto", delay=100, dur=400)
hl = cells[2 * 6 + 1]
tl.emph(hl[0], "pulse_big", repeat=3, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Расписание: сетка по группам и неделям, правка только "
         "администратором, каскадное удаление замен.")

# ===========================================================================
# 11 — новости
# ===========================================================================
s, y, hg, fl, bar = slide(11, "Новости", "Модуль «Новости»",
                          "Лента объявлений с категориями и изображениями")
news = [
    ("Учёба", "Расписание на весенний семестр", "10 декабря 2026"),
    ("Мероприятия", "День открытых дверей кафедры", "4 декабря 2026"),
    ("Наука", "Итоги студенческой конференции", "22 ноября 2026"),
]
ngroups = []
ny = y + 0.05
for cat, ttl, dt in news:
    bg = card(s, X0, ny, 6.55, 1.02, fill=C.CARD, line=C.BORDER)
    col = C.ACCENT if cat == "Учёба" else (C.BAD if cat == "Мероприятия" else C.TEAL)
    tw = text_w_pt(cat.upper(), 12, True) / 72 + 0.28
    chp = chip(s, X0 + 0.22, ny + 0.18, cat, size=12, fg=col, bg=C.TINT,
               pad=0.14, h=0.26)
    tx = X0 + 0.22 + tw + 0.16
    tt1 = textbox(s, tx, ny + 0.16, X0 + 6.55 - tx - 0.10, 0.32, inset_lr=0, inset_tb=0)
    fit_text(tt1.text_frame, ttl, 16, C.INK, bold=True, inset_lr=0, inset_tb=0)
    tt2 = textbox(s, X0 + 0.22, ny + 0.60, 6.1, 0.28, inset_lr=0, inset_tb=0)
    fit_text(tt2.text_frame, dt, 13, C.MUTED, inset_lr=0, inset_tb=0)
    ngroups.append([bg] + chp + [tt1, tt2])
    ny += 1.16
rb11, _ = bullets_small(s, X0 + 6.95, y + 0.05, RIGHT - X0 - 6.95, [
    "GET /api/news — публично",
    "GET /api/news/{id} — подробности",
    "Создание и правка — только admin",
    "Изображения загружаются в /uploads",
    "Категории: «Учёба», «Мероприятия», «Наука»",
], size=14, gap=0.12)
call11 = callout(s, X0, ny + 0.12, W,
                 "Новость — не просто текст: категория, дата, изображение и "
                 "флаг «Мероприятие».",
                 kind="accent", size=15, pad=0.20)
tl = Timeline(s, transition="cover", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(ngroups, "left", trigger="auto", delay=100, dur=420, stagger=120)
tl.add(rb11, "rise", trigger="auto", delay=100, dur=380, stagger=80)
tl.add(call11, "fade", trigger="auto", delay=100, dur=380)
tl.emph(ngroups[0][1], "pulse", repeat=2, dur=380, trigger="with", delay=500)
tl.apply()
notes(s, "Новости: лента с категориями, управление — из панели "
         "администратора.")

# ===========================================================================
# 12 — учебные материалы
# ===========================================================================
s, y, hg, fl, bar = slide(12, "Материалы", "Модуль «Учебные материалы»",
                          "Загрузка студентом, проверка администратором, публичный каталог")
st12 = [
    ("Студент", "загружает файл", C.ACCENT),
    ("pending", "ждёт проверки", C.AMBER),
    ("Администратор", "проверяет", C.BAD),
    ("approved", "публичный каталог", C.GOOD),
]
sw12 = (W - 3 * 0.30) / 4
sg12 = []
for i, (hd, ds, col) in enumerate(st12):
    cx = X0 + i * (sw12 + 0.30)
    g = [card(s, cx, y, sw12, 1.18, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, sw12, 0.06, fill=col)]
    t = textbox(s, cx + 0.18, y + 0.20, sw12 - 0.36, 0.34, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 17, C.INK, bold=True, inset_lr=0, inset_tb=0)
    d = textbox(s, cx + 0.18, y + 0.60, sw12 - 0.36, 0.42, inset_lr=0, inset_tb=0)
    fit_text(d.text_frame, ds, 13, C.MUTED, inset_lr=0, inset_tb=0)
    sg12.append(g + [t, d])
    if i < 3:
        arr = arrow(s, cx + sw12 + 0.04, y + 0.59, cx + sw12 + 0.26, y + 0.59,
                    color=C.MUTED, width=1.8)
        sg12[-1].append(arr)
y2 = y + 1.18 + 0.30
bl12, bh12 = bullets_small(s, X0, y2, 6.55, [
    "POST /api/materials — только студент (require_student)",
    "Метаданные: предмет, тип работы, описание",
    "Фильтры по предмету и типу, пагинация по 8",
    "Файлы хранятся в uploads/materials",
], size=15, gap=0.12)
code12, chh12 = code_block(s, 7.35, y2, 5.25, [
    "POST /api/materials",
    "  subject_id: 3",
    "  work_type: 'курсовая'",
    "  file: report.pdf",
], size=14, title="ЗАГРУЗКА")
call12 = callout(s, X0, y2 + max(bh12, chh12) + 0.20, W,
                 "Статус меняется только проверкой: загруженный файл не "
                 "виден в каталоге до одобрения.",
                 kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="wipe", direction="u")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(sg12, "wipe_left", trigger="auto", delay=80, dur=360, stagger=90)
tl.add(bl12, "fade", trigger="auto", delay=100, dur=360, stagger=70)
tl.add(code12, "rise", trigger="auto", delay=80, dur=420)
tl.add(call12, "fade", trigger="auto", delay=100, dur=380)
tl.emph(sg12[1][0], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Учебные материалы: lifecycle pending → approved, загрузка "
         "студентом, проверка администратором.")

# ===========================================================================
# 13 — авторизация
# ===========================================================================
s, y, hg, fl, bar = slide(13, "Вход", "Авторизация и сессии",
                          "Короткоживущий JWT и refresh-cookie с хешем в базе")
st13 = [
    ("Вход", "логин и пароль"),
    ("/api/auth/login", "проверка Argon2"),
    ("access JWT", "15 минут"),
    ("refresh-cookie", "7 дней, HttpOnly"),
    ("auth_sessions", "хеш refresh в БД"),
]
sw13 = (W - 4 * 0.24) / 5
sg13 = []
for i, (hd, ds) in enumerate(st13):
    cx = X0 + i * (sw13 + 0.24)
    col = [C.ACCENT, C.TEAL, C.AMBER, C.BLUE, C.GOOD][i]
    g = [card(s, cx, y, sw13, 1.30, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, sw13, 0.06, fill=col)]
    t = textbox(s, cx + 0.14, y + 0.18, sw13 - 0.28, 0.44, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 15, C.INK, bold=True, mono=(i == 1 or i == 4),
             inset_lr=0, inset_tb=0)
    d = textbox(s, cx + 0.14, y + 0.70, sw13 - 0.28, 0.42, inset_lr=0, inset_tb=0)
    fit_text(d.text_frame, ds, 12, C.MUTED, inset_lr=0, inset_tb=0)
    sg13.append(g + [t, d])
    if i < 4:
        arr = arrow(s, cx + sw13 + 0.03, y + 0.65, cx + sw13 + 0.21, y + 0.65,
                    color=C.MUTED, width=1.8)
        sg13[-1].append(arr)
y2 = y + 1.30 + 0.30
bl13, bh13 = bullets_small(s, X0, y2, 6.55, [
    "Публичной регистрации нет",
    "Аккаунты создаёт администратор",
    "Повышение до admin — только через manage_auth",
    "Отключение пользователя завершает сеансы",
], size=15, gap=0.12)
code13, chh13 = code_block(s, 7.35, y2, 5.25, [
    "POST /api/auth/login",
    "{ \"access\": \"...\" }",
    "Cookie: itis_refresh=...",
    "GET /api/auth/me",
], size=14, title="ПОТОК ВХОДА")
call13 = callout(s, X0, y2 + max(bh13, chh13) + 0.20, W,
                 "Секрет HS256 не короче 32 байт: без него приложение не стартует.",
                 kind="navy", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(sg13, "wipe_left", trigger="auto", delay=80, dur=360, stagger=100)
tl.add(bl13, "fade", trigger="auto", delay=100, dur=360, stagger=80)
tl.add(code13, "rise", trigger="auto", delay=80, dur=420)
tl.add(call13, "fade", trigger="auto", delay=100, dur=380)
tl.emph(sg13[2][0], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Авторизация: JWT 15 минут, refresh-cookie 7 дней, сессии в "
         "auth_sessions.")

# ===========================================================================
# 14 — безопасность
# ===========================================================================
s, y, hg, fl, bar = slide(14, "Безопасность", "Что защищает систему",
                          "Пароли, токены, сессии, права и файлы")
sec = [
    ("Argon2", "Пароли — только хеш (pwdlib)", C.ACCENT),
    ("JWT HS256", "Секрет ≥ 32 байт, access 15 минут", C.TEAL),
    ("Refresh-cookie", "HttpOnly, хеш в auth_sessions, 7 дней", C.BLUE),
    ("Same-origin", "Проверка Origin на запросах входа", C.BAD),
    ("RBAC", "require_admin и require_student на роутах", C.AMBER),
    ("Uploads", "Файлы отдельно, доступ через /uploads", C.GOOD),
]
sw14 = (W - 2 * 0.18) / 3
sh14 = 1.95
sg14 = []
for i, (hd, ds, col) in enumerate(sec):
    cx = X0 + (i % 3) * (sw14 + 0.18)
    cy = y + (i // 3) * (sh14 + 0.18)
    sg14.append(tile(s, cx, cy, sw14, sh14, None, hd, ds, accent=col,
                     head_size=19, body_size=14, kick_size=13))
tl = Timeline(s, transition="fade")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(sg14, "zoom", trigger="auto", delay=100, dur=400, stagger=90)
tl.emph(sg14[3][0], "pulse", repeat=2, dur=400, trigger="with", delay=400)
tl.apply()
notes(s, "Безопасность: Argon2, JWT, refresh-cookie, same-origin, права "
         "на роутах, отдельный каталог файлов.")

# ===========================================================================
# 15 — данные
# ===========================================================================
s, y, hg, fl, bar = slide(15, "Данные", "Модель данных: 19 таблиц",
                          "PostgreSQL 17, SQLAlchemy и SQL-схема при первом запуске")
clusters = [
    ("Доступ", "users · roles · auth_sessions", C.ACCENT),
    ("Кафедра", "teachers · teacher_positions · education_levels\ndepartments · majors", C.TEAL),
    ("Учёба", "students · student_groups · subjects\nteacher_subjects · schedules\n"
              "class_times · schedule_changes", C.BLUE),
    ("Контент", "news · news_categories · study_materials\nsupport_tickets", C.AMBER),
]
cw15 = (W - 0.20) / 2
ch15 = 1.86
cg = []
for i, (hd, tabs, col) in enumerate(clusters):
    cx = X0 + (i % 2) * (cw15 + 0.20)
    cy = y + (i // 2) * (ch15 + 0.18)
    g = [card(s, cx, cy, cw15, ch15, fill=C.CARD, line=C.BORDER),
         rect(s, cx, cy, cw15, 0.06, fill=col)]
    t = textbox(s, cx + 0.24, cy + 0.18, cw15 - 0.48, 0.34, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 18, C.INK, bold=True, inset_lr=0, inset_tb=0)
    tb = textbox(s, cx + 0.24, cy + 0.62, cw15 - 0.48, 1.05, inset_lr=0, inset_tb=0)
    fit_text(tb.text_frame, tabs, 14, C.INK2, mono=True, spacing=1.25,
             inset_lr=0, inset_tb=0)
    cg.append(g + [t, tb])
call15 = callout(s, X0, y + 2 * ch15 + 0.18 + 0.16, W,
                 "Схема sql_v2.sql и миграция 001_auth.sql подключаются "
                 "при первом старте контейнера базы.",
                 kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="u")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(cg, "zoom", trigger="auto", delay=100, dur=420, stagger=120)
tl.add(call15, "fade", trigger="auto", delay=100, dur=400)
tl.emph(cg[0][0], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Данные: 19 таблиц, сгруппированных по доступу, кафедре, учёбе и "
         "контенту.")

# ===========================================================================
# 16 — Docker
# ===========================================================================
s, y, hg, fl, bar = slide(16, "Контейнеры", "Образ и Docker Compose",
                          "Multi-stage сборка и два сервиса с проверкой здоровья")
lw16 = (W - 0.24) / 2
lg16 = card_block(s, X0, y, lw16, 2.25, "DOCKERFILE", "Два этапа",
                  ["builder: python 3.14-slim, gcc, venv",
                   "runtime: venv, non-root, HEALTHCHECK",
                   "порт 8080, uvicorn api.app.main:app"], C.ACCENT)
rg16 = card_block(s, X0 + lw16 + 0.24, y, lw16, 2.25, "COMPOSE", "Два сервиса",
                  ["db: postgres:17-alpine, healthcheck",
                   "app: depends_on service_healthy",
                   "volumes: pgdata, uploads · network itis"], C.TEAL)
# стрелка внутри левой карточки
y2 = y + 2.25 + 0.24
code16, chh16 = code_block(s, X0, y2, 7.55, [
    "services:",
    "  db:   postgres:17-alpine   # healthcheck pg_isready",
    "  app:  build: .             # depends_on: db healthy",
], size=14, title="DOCKER-COMPOSE.YML")
bl16, bh16 = bullets_small(s, 8.45, y2, RIGHT - 8.45, [
    "Одна команда поднимает стенд",
    "Данные и файлы — в томах",
    "Образ меньше: без компилятора",
], size=14, gap=0.10)
call16 = callout(s, X0, y2 + max(chh16, bh16) + 0.18, W,
                 "Приложение не стартует, пока база не пройдёт healthcheck.",
                 kind="accent", size=15, pad=0.20)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(lg16, "left", trigger="auto", delay=100, dur=450, stagger=50)
tl.add(rg16, "right", trigger="auto", delay=100, dur=450, stagger=50)
tl.add(code16, "rise", trigger="auto", delay=100, dur=420)
tl.add(bl16, "fade", trigger="auto", delay=60, dur=360, stagger=80)
tl.add(call16, "fade", trigger="auto", delay=100, dur=380)
tl.emph(rg16[0], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Docker: multi-stage образ без компилятора, compose с healthcheck "
         "базы и томами.")

# ===========================================================================
# 17 — CI/CD
# ===========================================================================
s, y, hg, fl, bar = slide(17, "Автоматизация", "CI/CD и тесты",
                          "Каждый push проходит проверки, слияние в main запускает деплой")
st17 = [
    ("push / PR", "main, Info"),
    ("checkout@v6", "код"),
    ("setup-python@v7", "3.12, cache pip"),
    ("compileall", "синтаксис"),
    ("pytest", "tests/"),
    ("webhook", "деплой на сервер"),
]
sw17 = (W - 5 * 0.20) / 6
sg17 = []
for i, (hd, ds) in enumerate(st17):
    cx = X0 + i * (sw17 + 0.20)
    col = C.GOOD if i == 5 else C.ACCENT
    g = [card(s, cx, y, sw17, 1.16, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, sw17, 0.05, fill=col)]
    t = textbox(s, cx + 0.10, y + 0.14, sw17 - 0.20, 0.44, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 13, C.INK, bold=True, mono=(i in (1, 2, 3)),
             inset_lr=0, inset_tb=0)
    d = textbox(s, cx + 0.10, y + 0.62, sw17 - 0.20, 0.42, inset_lr=0, inset_tb=0)
    fit_text(d.text_frame, ds, 12, C.MUTED, inset_lr=0, inset_tb=0)
    sg17.append(g + [t, d])
    if i < 5:
        arr = arrow(s, cx + sw17 + 0.02, y + 0.58, cx + sw17 + 0.18, y + 0.58,
                    color=C.MUTED, width=1.8)
        sg17[-1].append(arr)
y2 = y + 1.16 + 0.30
kpis = [("18", "тестов pytest", C.ACCENT), ("2", "файла тестов", C.TEAL),
        ("ruff", "линтер и pre-commit", C.AMBER), ("2", "ветки: main и Info", C.GOOD)]
kw = (W - 3 * 0.18) / 4
kg = []
for i, (big, cap, col) in enumerate(kpis):
    cx = X0 + i * (kw + 0.18)
    bg = card(s, cx, y2, kw, 1.05, fill=C.CARD, line=C.BORDER)
    b1 = textbox(s, cx + 0.22, y2 + 0.14, kw - 0.44, 0.46, inset_lr=0, inset_tb=0)
    fit_text(b1.text_frame, big, 26, col, bold=True, mono=(big == "ruff"),
             inset_lr=0, inset_tb=0)
    b2 = textbox(s, cx + 0.22, y2 + 0.62, kw - 0.44, 0.32, inset_lr=0, inset_tb=0)
    fit_text(b2.text_frame, cap, 13, C.MUTED, inset_lr=0, inset_tb=0)
    kg.append([bg, b1, b2])
call17 = callout(s, X0, y2 + 1.05 + 0.22, W,
                 "Проверки — до слияния, деплой — только после push в main.",
                 kind="teal", size=15, pad=0.20)
tl = Timeline(s, transition="cover", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(sg17, "wipe_left", trigger="auto", delay=80, dur=340, stagger=90)
tl.add(kg, "zoom", trigger="auto", delay=100, dur=380, stagger=100)
tl.add(call17, "fade", trigger="auto", delay=100, dur=360)
tl.emph(sg17[5][0], "pulse", repeat=3, dur=420, trigger="with", delay=400)
tl.apply()
notes(s, "CI/CD: проверки на push и pull request, webhook на деплой после "
         "слияния в main.")

# ===========================================================================
# 18 — запуск
# ===========================================================================
s, y, hg, fl, bar = slide(18, "Запуск", "Как поднять проект",
                          "Одна команда поднимает базу и приложение")
panel = card(s, X0, y, 7.35, 3.55, fill=C.CODE_BG, line=C.CODE_BG)
lines18 = [
    ("$ cp .env.example .env", C.CODE_HI),
    ("$ docker compose up --build -d", C.CODE_HI),
    ("$ docker compose exec app \\", C.CODE_HI),
    ("    python -m api.app.manage_auth admin --create", C.CODE_HI),
    ("", C.CODE_FG),
    ("# http://localhost:8080", C.CODE_CMT),
]
line_groups = []
ly = y + 0.40
for txt, col in lines18:
    tb = textbox(s, X0 + 0.36, ly, 6.7, 0.40, inset_lr=0, inset_tb=0)
    if txt:
        fit_text(tb.text_frame, txt, 15, col, mono=True, inset_lr=0, inset_tb=0)
    line_groups.append(tb)
    ly += 0.48
rl18, _ = bullets_small(s, 8.35, y + 0.05, RIGHT - 8.35, [
    "База и приложение — один compose",
    "pgdata и uploads — в томах",
    "Порт 8080 — приложение",
    "Порт 5432 — база",
    "Администратор — интерактивно",
], size=15, gap=0.14)
call18 = callout(s, X0, y + 3.55 + 0.22, W,
                 "В .env задаются JWT_SECRET (не короче 32 байт), "
                 "POSTGRES_* и APP_PORT.",
                 kind="navy", size=15, pad=0.20)
tl = Timeline(s, transition="wipe", direction="d")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(panel, "wipe", trigger="auto", delay=100, dur=420)
tl.add(line_groups, "fade", trigger="auto", delay=80, dur=260, stagger=110)
tl.add(rl18, "rise", trigger="auto", delay=120, dur=380, stagger=90)
tl.add(call18, "fade", trigger="auto", delay=100, dur=380)
tl.emph(line_groups[1], "pulse", repeat=2, dur=420, trigger="with", delay=500)
tl.apply()
notes(s, "Запуск: скопировать .env, поднять compose, создать администратора "
         "локальной командой.")

# ===========================================================================
# 19 — результаты
# ===========================================================================
s, y, hg, fl, bar = slide(19, "Результат", "Что сделано",
                          "Работающее веб-приложение и воспроизводимый процесс разработки")
kpis19 = [("19", "таблиц БД", C.ACCENT), ("4", "роли доступа", C.TEAL),
          ("8", "разделов сайта", C.AMBER), ("18", "автотестов", C.GOOD)]
kw19 = (W - 3 * 0.18) / 4
kg19 = []
for i, (big, cap, col) in enumerate(kpis19):
    cx = X0 + i * (kw19 + 0.18)
    bg = card(s, cx, y, kw19, 1.25, fill=C.CARD, line=C.BORDER)
    b1 = textbox(s, cx + 0.24, y + 0.14, kw19 - 0.48, 0.76, inset_lr=0, inset_tb=0)
    fit_text(b1.text_frame, big, 36, col, bold=True, inset_lr=0, inset_tb=0)
    b2 = textbox(s, cx + 0.24, y + 0.86, kw19 - 0.48, 0.32, inset_lr=0, inset_tb=0)
    fit_text(b2.text_frame, cap, 14, C.MUTED, inset_lr=0, inset_tb=0)
    kg19.append([bg, b1, b2])
y2 = y + 1.25 + 0.26
rows19 = [
    "Публичный сайт кафедры: главная, о кафедре, новости, преподаватели, FAQ",
    "Учебные материалы: загрузка студентом и проверка администратором",
    "Расписание по группам с правкой в панели администратора",
    "Четыре роли, JWT и Argon2; регистрация закрыта",
    "Docker Compose, 18 тестов pytest и CI на GitHub Actions",
]
bl19, bh19 = bullets_small(s, X0, y2, W, rows19, size=15, gap=0.10)
call19 = callout(s, X0, y2 + bh19 + 0.18, W,
                 "Итог: проект разворачивается одной командой, проверяется "
                 "автоматически и готов к демонстрации.",
                 kind="accent", size=16, pad=0.22)
tl = Timeline(s, transition="push", direction="l")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(kg19, "zoom", trigger="auto", delay=100, dur=420, stagger=110)
tl.add(bl19, "rise", trigger="auto", delay=100, dur=360, stagger=80)
tl.add(call19, "fade", trigger="auto", delay=100, dur=380)
tl.emph(kg19[3][0], "pulse", repeat=2, dur=420, trigger="with", delay=600)
tl.apply()
notes(s, "Результаты: сайт, роли, расписание, материалы, тесты, "
         "контейнеризация и CI.")

# ===========================================================================
# 20 — развитие
# ===========================================================================
s, y, hg, fl, bar = slide(20, "Перспективы", "Куда развивать проект",
                          "Идеи от ближайших улучшений до интеграции с вузом")
plans = [
    ("Ближайшее", "недели", C.GOOD,
     ["Уведомления о новых материалах", "Поиск по сайту", "Профиль студента"]),
    ("Среднее", "семестр", C.ACCENT,
     ["Расписание преподавателей", "Экспорт в iCalendar", "Вход через SSO университета"]),
    ("Дальше", "год", C.AMBER,
     ["Мобильное приложение", "Интеграция с учебным планом", "Аналитика посещаемости"]),
]
pw20 = (W - 2 * 0.20) / 3
pg20 = []
for i, (hd, when, col, items_) in enumerate(plans):
    cx = X0 + i * (pw20 + 0.20)
    g = [card(s, cx, y, pw20, 3.55, fill=C.CARD, line=C.BORDER),
         rect(s, cx, y, pw20, 0.07, fill=col)]
    t = textbox(s, cx + 0.24, y + 0.22, pw20 - 0.48, 0.42, inset_lr=0, inset_tb=0)
    fit_text(t.text_frame, hd, 22, C.INK, bold=True, inset_lr=0, inset_tb=0)
    w_ = textbox(s, cx + 0.24, y + 0.70, pw20 - 0.48, 0.30, inset_lr=0, inset_tb=0)
    fit_text(w_.text_frame, when, 13, col, bold=True, spc=60, inset_lr=0, inset_tb=0)
    bl_, _ = bullets_small(s, cx + 0.24, y + 1.12, pw20 - 0.44, items_, size=15,
                        gap=0.14, marker_color=col)
    pg20.append(g)
    pg20.append([t, w_])
    pg20.append(bl_)
call20 = callout(s, X0, y + 3.55 + 0.26, W,
                 "Порядок задан пользой: сначала то, что ежедневно помогает "
                 "студентам и преподавателям.",
                 kind="teal", size=15, pad=0.22)
tl = Timeline(s, transition="fade")
tl.add(bar, "wipe_left", trigger="auto", dur=300)
tl.add(hg[:2], "rise", trigger="auto", dur=450, stagger=60)
tl.add(pg20[0], "left", trigger="auto", delay=80, dur=450)
tl.add(pg20[3], "rise", trigger="auto", delay=60, dur=450)
tl.add(pg20[6], "right", trigger="auto", delay=60, dur=450)
tl.add([pg20[1], pg20[2], pg20[4], pg20[5], pg20[7], pg20[8]], "fade",
       trigger="auto", delay=80, dur=380, stagger=70)
tl.add(call20, "fade", trigger="auto", delay=100, dur=380)
tl.apply()
notes(s, "Перспективы: уведомления, поиск, профили, SSO, мобильное "
         "приложение и аналитика.")

# ===========================================================================
# 21 — финал
# ===========================================================================
s = blank(prs)
light_bg(s, True)
decor(s, True)
big = textbox(s, X0, 2.25, 11.0, 1.2, inset_lr=0, inset_tb=0)
fit_text(big.text_frame, "Спасибо за внимание", 50, C.WHITE, bold=True,
         inset_lr=0, inset_tb=0)
sub21 = textbox(s, X0, 3.55, 10.0, 0.5, inset_lr=0, inset_tb=0)
fit_text(sub21.text_frame, "Сайт кафедры ВТИСиТ · курсовой проект · 2026",
         20, C.LIGHT, inset_lr=0, inset_tb=0)
line21 = rect(s, X0, 4.30, 2.2, 0.05, fill=C.TEAL)
chips21 = []
cxx = X0
for t in ["FastAPI", "PostgreSQL", "Docker", "pytest", "GitHub Actions"]:
    w_ = text_w_pt(t, 14, True) / 72 + 0.5
    box = rect(s, cxx, 4.75, w_, 0.42, fill=C.NAVY2, line=C.TEAL, lw=0.9,
               radius=0.5, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    tb = textbox(s, cxx, 4.81, w_, 0.30, inset_lr=0, inset_tb=0)
    fit_text(tb.text_frame, t, 14, C.WHITE, bold=True, align=PP_ALIGN.CENTER,
             inset_lr=0, inset_tb=0)
    chips21.append([box, tb])
    cxx += w_ + 0.16
bot21 = textbox(s, X0, 5.75, 8.0, 0.34, inset_lr=0, inset_tb=0)
fit_text(bot21.text_frame, "Вопросы?", 18, C.TEAL, bold=True, spc=100,
         inset_lr=0, inset_tb=0)
fl21 = rect(s, X0, 6.86, W, 0.012, fill=C.NAVY2)
tl = Timeline(s, transition="fade")
tl.add(big, "rise", trigger="auto", dur=650)
tl.add(sub21, "fade", trigger="auto", delay=150, dur=500)
tl.add(line21, "wipe_left", trigger="auto", delay=100, dur=420)
tl.add(chips21, "zoom", trigger="auto", delay=100, dur=420, stagger=90)
tl.add(bot21, "fade", trigger="auto", delay=150, dur=500)
tl.emph(bot21, "pulse", repeat="indefinite", dur=2000, delay=800)
tl.apply()
notes(s, "Финальный слайд: спасибо за внимание, вопросы.")

# ---------------------------------------------------------------------------
os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
path = os.path.join(HERE, "out", "Курсовой_проект_Сайт_кафедры.pptx")
prs.save(path)
print("saved:", path, "slides:", len(prs.slides))


