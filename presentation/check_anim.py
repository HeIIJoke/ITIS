# -*- coding: utf-8 -*-
"""Проверка анимации: эффекты по типам, переходы, цели spid."""
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
from pptx import Presentation
from pptx.oxml.ns import qn

P = r"out\Курсовой_проект_Сайт_кафедры.pptx"
prs = Presentation(P)
ns_p = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
ns_a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

total_entr = total_emph = total_path = 0
for i, slide in enumerate(prs.slides, 1):
    sld = slide._element
    ids = set()
    for sh in sld.iter(ns_p + "cNvPr"):
        ids.add(sh.get("id"))
    timing = sld.find(qn("p:timing"))
    trans = sld.find(qn("p:transition"))
    tkind = "?"
    if trans is not None:
        child = [c.tag.split("}")[1] for c in trans]
        tkind = "+".join(child)
    entr = emph = path = 0
    targets = set()
    ctn_ids = []
    if timing is not None:
        for ctn in sld.iter(ns_p + "cTn"):
            ctn_ids.append(ctn.get("id"))
        for ctn in sld.iter(ns_p + "cTn"):
            cls = ctn.get("presetClass")
            if cls == "entr":
                entr += 1
            elif cls == "emph":
                emph += 1
            elif cls == "path":
                path += 1
        for tgt in sld.iter(ns_p + "spTgt"):
            targets.add(tgt.get("spid"))
    total_entr += entr
    total_emph += emph
    total_path += path
    missing = targets - ids
    dup = [k for k, v in Counter(ctn_ids).items() if v > 1]
    flag = ""
    if missing:
        flag += " НЕТ ЦЕЛИ:" + ",".join(sorted(missing))
    if dup:
        flag += " ДУБЛИ ID:" + ",".join(dup)
    print(f"s{i:02d} transition={tkind:8s} entr={entr:2d} emph={emph:2d} "
          f"path={path:2d} targets={len(targets):3d}{flag}")
print("всего:", "entr", total_entr, "emph", total_emph, "path", total_path)
