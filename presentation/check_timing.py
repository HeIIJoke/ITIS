# -*- coding: utf-8 -*-
"""
Сводка по анимации: сколько клик-отсечек, сколько эффектов и в каком
порядке они сцеплены (afterEffect / withEffect / clickEffect).

«.» — авто-шаг, «»| — шаг по клику; в цепочке эффектов видно, что за
чем идёт.

Запуск: python check_timing.py [путь.pptx]
"""
import os
import sys

try:  # чтобы «→» в сводках не ломал консоль с cp1251
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pptx import Presentation
from pptx.oxml.ns import qn

DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out",
                       "Лекция_09_Артефакты_версии_релизы.pptx")

MARK = {"afterEffect": "→", "withEffect": "+", "clickEffect": "|"}


def main(path):
    prs = Presentation(path)
    print(f"{'слайд':>5} {'seek':>5} {'групп':>6} {'кликов':>7} {'эфф':>4}  цепочка")
    total_click = 0
    for i, s in enumerate(prs.slides, 1):
        t = s._element.find(qn("p:timing"))
        if t is None:
            print(f"{i:5d}   ---  нет анимации")
            continue
        seq = t.find(".//" + qn("p:seq"))
        main_ctn = seq.find(qn("p:cTn"))
        groups = main_ctn.find(qn("p:childTnLst")).findall(qn("p:par"))
        clicks = 0
        for g in groups:
            c = g.find(qn("p:cTn"))
            cond = c.find(qn("p:stCondLst")).find(qn("p:cond"))
            if cond.get("delay") == "indefinite":
                clicks += 1
        total_click += clicks
        chain = "".join(MARK.get(e.get("nodeType"), "?")
                        for e in t.iter(qn("p:cTn")) if e.get("nodeType") in MARK)
        print(f"{i:5d} {str(seq.get('nextAc')):>5} {len(groups):6d} {clicks:7d} "
              f"{len(chain):4d}  {chain[:60]}")
    print(f"\nвсего клик-отсечек: {total_click}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
