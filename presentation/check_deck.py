# -*- coding: utf-8 -*-
"""
Программная проверка колоды — без просмотра картинок.

Проверяет:
  1) все ли кегли >= 16 pt;
  2) влезает ли текст в свою фигуру (высота и ширина, с переносом);
  3) не выходят ли фигуры за пределы слайда и в «зону подвала»;
  4) не перекрываются ли два текстовых блока (наложение текста на текст).

Запуск: python check_deck.py [путь.pptx]
"""
import os
import re
import sys

try:  # чтобы «→» в сводках не ломал консоль с cp1251
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE

from deckkit import text_w_pt, wrap, line_h_pt, MIN_PT

EMU = 914400.0
FOOTER_RE = re.compile(r"^(Курсовой проект|\d\d / \d\d$|Сайт кафедры)")


def inch(v):
    return v / EMU


def shape_text(shape):
    if not shape.has_text_frame:
        return ""
    return "\n".join(p.text for p in shape.text_frame.paragraphs)


def para_info(p):
    size = None
    bold = False
    mono = False
    for r in p.runs:
        if r.font.size:
            s = r.font.size.pt
            size = s if size is None else max(size, s)
        if r.font.bold:
            bold = True
        if r.font.name and "Consol" in r.font.name:
            mono = True
    return size or 18.0, bold, mono


def need_height(shape, width_in):
    tf = shape.text_frame
    ml = inch(tf.margin_left or 0)
    mr = inch(tf.margin_right or 0)
    mt = inch(tf.margin_top or 0)
    mb = inch(tf.margin_bottom or 0)
    inner_pt = (width_in - ml - mr) * 72.0
    wrap_on = tf.word_wrap is not False
    total_pt = 0.0
    widest = 0.0
    for p in tf.paragraphs:
        size, bold, mono = para_info(p)
        spacing = p.line_spacing or 1.0
        if not p.runs:
            total_pt += line_h_pt(size, spacing, mono)
            continue
        txt = p.text
        if wrap_on:
            lines = wrap(txt, inner_pt, size, bold, mono)
        else:
            lines = [txt]
            widest = max(widest, text_w_pt(txt, size, bold, mono))
        total_pt += len(lines) * line_h_pt(size, spacing, mono)
    return total_pt / 72.0 + mt + mb, widest / 72.0, wrap_on


def main(path):
    prs = Presentation(path)
    SW, SH = inch(prs.slide_width), inch(prs.slide_height)
    problems = []
    small_fonts = []
    for si, slide in enumerate(prs.slides, start=1):
        boxes = []
        for sh in slide.shapes:
            x, y = inch(sh.left), inch(sh.top)
            w, h = inch(sh.width), inch(sh.height)
            tag = f"s{si:02d}"
            if x < -0.02 or y < -0.02 or x + w > SW + 0.02 or y + h > SH + 0.02:
                problems.append(f"{tag} ЗА СЛАЙДОМ: {x:.2f},{y:.2f} {w:.2f}x{h:.2f} "
                                f"«{shape_text(sh)[:40]}»")
            txt = shape_text(sh)
            for p in sh.text_frame.paragraphs if sh.has_text_frame else []:
                for r in p.runs:
                    if r.font.size and r.font.size.pt < MIN_PT:
                        small_fonts.append(f"{tag} {r.font.size.pt}pt «{r.text[:30]}»")
            if not txt.strip():
                continue
            is_footer = bool(FOOTER_RE.match(txt))
            if sh.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
                boxes.append((x, y, w, h, txt))
            need, widest, wrap_on = need_height(sh, w)
            if need > h + 0.03:
                problems.append(f"{tag} ПЕРЕПОЛНЕНИЕ по высоте: нужно {need:.2f} "
                                f"> есть {h:.2f} «{txt[:45]}»")
            if not wrap_on and widest > w + 0.02:
                problems.append(f"{tag} ПЕРЕПОЛНЕНИЕ по ширине: {widest:.2f} > "
                                f"{w:.2f} «{txt[:40]}»")
            if not is_footer and y + max(h, need) > 6.88:
                problems.append(f"{tag} НИЖЕ ПОДВАЛА: низ {y + max(h, need):.2f} "
                                f"«{txt[:45]}»")
        # наложение текстовых блоков
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                ax, ay, aw, ah, at = boxes[i]
                bx, by, bw, bh, bt = boxes[j]
                ox = min(ax + aw, bx + bw) - max(ax, bx)
                oy = min(ay + ah, by + bh) - max(ay, by)
                if ox > 0.02 and oy > 0.02:
                    area = ox * oy
                    small = min(aw * ah, bw * bh)
                    if small > 0 and area / small > 0.28:
                        problems.append(
                            f"s{si:02d} НАЛОЖЕНИЕ текста ({area/small:.0%}): "
                            f"«{at[:28]}» × «{bt[:28]}»")
        # текст не должен вылезать за пределы карточки, в которую он попал
        rects = []
        for sh in slide.shapes:
            if sh.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE:
                try:
                    if sh.fill.type is not None and sh.fill.type != 5:  # 5=bg
                        rects.append((inch(sh.left), inch(sh.top),
                                      inch(sh.width), inch(sh.height)))
                except Exception:
                    pass
        for (ax, ay, aw, ah, at) in boxes:
            for (rx, ry, rw, rh) in rects:
                if rw < 1.0 or rh < 0.4:      # тонкие полосы и маркеры не в счёт
                    continue
                ox = min(ax + aw, rx + rw) - max(ax, rx)
                oy = min(ay + ah, ry + rh) - max(ay, ry)
                if ox <= 0.02 or oy <= 0.02:
                    continue
                if ox * oy < 0.06 * min(aw * ah, rw * rh):
                    continue          # касание краем — не дефект вёрстки
                frac = 1.0 - (ox * oy) / max(aw * ah, 1e-6)
                if frac > 0.12:
                    problems.append(
                        f"s{si:02d} ТЕКСТ ВЫХОДИТ ЗА КАРТОЧКУ ({frac:.0%}): "
                        f"«{at[:34]}» карточка ({rx:.2f},{ry:.2f} "
                        f"{rw:.2f}x{rh:.2f})")
    print(f"слайдов: {len(prs.slides)}  проблем: {len(problems)}  "
          f"мелких кеглей: {len(small_fonts)}")
    if os.environ.get("DKDEBUG"):
        for si, slide in enumerate(prs.slides, start=1):
            bottoms = []
            for sh in slide.shapes:
                txt = shape_text(sh)
                if FOOTER_RE.match(txt or "") or not txt.strip():
                    continue
                bottoms.append((inch(sh.top) + inch(sh.height), txt[:22]))
            if bottoms:
                b = max(bottoms)
                print(f"  s{si:02d} низ={b[0]:.2f}  «{b[1]}»")
    for p in problems:
        print(" -", p)
    for p in small_fonts[:20]:
        print(" ·", p)
    return 1 if (problems or small_fonts) else 0


if __name__ == "__main__":
    default = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "out", "Лекция_09_Артефакты_версии_релизы.pptx")
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else default))
