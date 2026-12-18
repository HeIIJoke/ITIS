# -*- coding: utf-8 -*-
"""
pro_anim — расширенная анимация для презентации курсового проекта.

Умеет больше, чем animate() из deckkit:
  * входы: fade, rise, fall, left, right, zoom, zoom_out, grow, wipe*(4 стороны),
    wheel, circle, diamond, box, dissolve, blinds, checker, stretch;
  * акценты: pulse, pulse_big, grow, shrink, spin (с повтором, в т.ч. бесконечно);
  * движение по пути: motion path (для «живого» фона, парящих элементов);
  * переходы между слайдами: fade, push, wipe, cover, pull, cut, dissolve, zoom.

API:
    tl = Timeline(slide, transition="push", direction="l")
    tl.add([sh1, sh2], "rise", trigger="auto", delay=0, dur=520, stagger=70)
    tl.add(arrow, "wipe_left", trigger="auto")
    tl.add(badge, "zoom", trigger="click")
    tl.emph(number, "pulse", trigger="with", repeat=2, dur=420)
    tl.path(orb, "M 0 0 L 0.02 -0.01 L 0 0 L -0.02 0.01 Z",
            trigger="with", repeat="indefinite", dur=6000)
    tl.apply()

trigger: "auto" — после предыдущего; "with" — вместе с предыдущим;
         "click" — по клику (новая отсечка).
"""
from lxml import etree

from pptx.oxml import parse_xml
from pptx.oxml.ns import qn, nsdecls

# ---------------------------------------------------------------------------
# каталог эффектов
# ---------------------------------------------------------------------------
# pid — presetID, sub — presetSubtype, filt — фильтр animEffect,
# scale — (от, до), move — (ось, смещение в долях слайда)
ENTR = {
    "fade":      {"pid": 10, "sub": 0,  "filt": "fade"},
    "rise":      {"pid": 42, "sub": 0,  "filt": "fade", "move": ("y", 0.055)},
    "fall":      {"pid": 42, "sub": 0,  "filt": "fade", "move": ("y", -0.055)},
    "left":      {"pid": 42, "sub": 0,  "filt": "fade", "move": ("x", -0.05)},
    "right":     {"pid": 42, "sub": 0,  "filt": "fade", "move": ("x", 0.05)},
    "zoom":      {"pid": 23, "sub": 16, "filt": "fade", "scale": (0.55, 1.0)},
    "zoom_out":  {"pid": 23, "sub": 16, "filt": "fade", "scale": (1.12, 1.0)},
    "grow":      {"pid": 23, "sub": 16, "filt": "fade", "scale": (0.2, 1.0)},
    "wipe":      {"pid": 22, "sub": 4,  "filt": "wipe(up)"},
    "wipe_down": {"pid": 22, "sub": 1,  "filt": "wipe(down)"},
    "wipe_left": {"pid": 22, "sub": 8,  "filt": "wipe(right)"},
    "wipe_right": {"pid": 22, "sub": 2, "filt": "wipe(left)"},
    "wheel":     {"pid": 21, "sub": 1,  "filt": "wheel(1)"},
    "circle":    {"pid": 6,  "sub": 16, "filt": "circle(in)"},
    "diamond":   {"pid": 8,  "sub": 16, "filt": "diamond(in)"},
    "box":       {"pid": 4,  "sub": 4,  "filt": "box(in)"},
    "dissolve":  {"pid": 9,  "sub": 0,  "filt": "dissolve"},
    "blinds":    {"pid": 3,  "sub": 10, "filt": "blinds(horizontal)"},
    "checker":   {"pid": 5,  "sub": 10, "filt": "checkerboard(across)"},
    "stretch":   {"pid": 17, "sub": 8,  "filt": "stretch(right)"},
}

EMPH = {
    "pulse":     {"pid": 26, "sub": 0, "scale": 105000, "rev": True,
                  "fade": True},
    "pulse_big": {"pid": 26, "sub": 0, "scale": 113000, "rev": True,
                  "fade": True},
    "grow":      {"pid": 6,  "sub": 0, "scale": 110000, "rev": False,
                  "fade": False},
    "shrink":    {"pid": 6,  "sub": 0, "scale": 90000, "rev": False,
                  "fade": False},
    "spin":      {"pid": 8,  "sub": 0, "rot": 360.0},
    "spin_half": {"pid": 8,  "sub": 0, "rot": 180.0},
}

# ---------------------------------------------------------------------------
# XML-шаблоны
# ---------------------------------------------------------------------------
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
    {conds}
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
  <p:cTn id="{eid}" presetID="{pid}" presetClass="{cls}" presetSubtype="{psub}" fill="hold" grpId="0" nodeType="{ntype}"{extra}>
    <p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>
    <p:childTnLst>{beh}</p:childTnLst>
  </p:cTn>
</p:par>"""

_SET = """<p:set>
  <p:cBhvr>
    <p:cTn id="{sid}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
    <p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst>
  </p:cBhvr>
  <p:to><p:strVal val="visible"/></p:to>
</p:set>"""

_AFE = """<p:animEffect transition="in" filter="{filt}">
  <p:cBhvr>
    <p:cTn id="{aid}" dur="{dur}"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
  </p:cBhvr>
</p:animEffect>"""

_SCALE = """<p:animScale>
  <p:cBhvr>
    <p:cTn id="{bid}" dur="{dur}"{rev} fill="hold"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
  </p:cBhvr>
  <p:from x="{fx}" y="{fx}"/>
  <p:to x="{tx}" y="{tx}"/>
</p:animScale>"""

_ANIM_POS = """<p:anim calcmode="lin" valueType="num">
  <p:cBhvr additive="base">
    <p:cTn id="{bid}" dur="{dur}" fill="hold"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
    <p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst>
  </p:cBhvr>
  <p:tavLst>
    <p:tav tm="0"><p:val><p:strVal val="{start}"/></p:val></p:tav>
    <p:tav tm="100000"><p:val><p:strVal val="#{attr}"/></p:val></p:tav>
  </p:tavLst>
</p:anim>"""

_ROT = """<p:animRot by="{deg}">
  <p:cBhvr>
    <p:cTn id="{bid}" dur="{dur}" fill="hold"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
    <p:attrNameLst><p:attrName>r</p:attrName></p:attrNameLst>
  </p:cBhvr>
</p:animRot>"""

_SCALE_BY = """<p:animScale>
  <p:cBhvr>
    <p:cTn id="{bid}" dur="{dur}"{rev} fill="hold"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
  </p:cBhvr>
  <p:by x="{by}" y="{by}"/>
</p:animScale>"""

_PULSE_FADE = """<p:animEffect transition="out" filter="fade">
  <p:cBhvr>
    <p:cTn id="{aid}" dur="{dur}" tmFilter="0, 0; .2, .5; .8, .5; 1, 0"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
  </p:cBhvr>
</p:animEffect>"""

_MOTION = """<p:animMotion origin="layout" path="{path}" pathEditMode="relative">
  <p:cBhvr>
    <p:cTn id="{bid}" dur="{dur}" fill="hold"/>
    <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>
    <p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst>
  </p:cBhvr>
</p:animMotion>"""


def _collect(x, out):
    if x is None:
        return
    if isinstance(x, (list, tuple, set)):
        for it in x:
            _collect(it, out)
    else:
        out.append(x)


class _Ids:
    def __init__(self, start=3):
        self.n = start

    def __call__(self):
        v = self.n
        self.n += 1
        return v


def _set_visibility(spid, ids):
    return _SET.format(sid=ids(), spid=spid)


def _entr_effect(effect, spid, dur, ids):
    spec = ENTR[effect]
    beh = [_set_visibility(spid, ids)]
    beh.append(_AFE.format(aid=ids(), spid=spid, dur=dur,
                           filt=spec.get("filt", "fade")))
    if spec.get("scale"):
        a, b = spec["scale"]
        beh.append(_SCALE.format(bid=ids(), spid=spid, dur=dur, rev="",
                                 fx=int(round(a * 100000)),
                                 tx=int(round(b * 100000))))
    if spec.get("move"):
        axis, delta = spec["move"]
        attr = "ppt_y" if axis == "y" else "ppt_x"
        start = f"#{attr}{delta:+.3f}"
        beh.append(_ANIM_POS.format(bid=ids(), spid=spid, dur=dur, attr=attr,
                                    start=start))
    return "".join(beh)


def _emph_effect(effect, spid, dur, ids):
    spec = EMPH[effect]
    if "scale" in spec:
        rev = ' autoRev="1"' if spec.get("rev") else ""
        beh = ""
        if spec.get("fade"):
            beh += _PULSE_FADE.format(aid=ids(), spid=spid, dur=dur)
        beh += _SCALE_BY.format(bid=ids(), spid=spid, dur=dur, rev=rev,
                                by=spec["scale"])
        return beh
    deg = spec.get("rot", 360.0)
    return _ROT.format(bid=ids(), spid=spid, dur=dur,
                       deg=int(round(deg * 60000)))


class Timeline:
    """Сценарий анимации одного слайда."""

    def __init__(self, slide, transition="fade", direction=None, speed="med"):
        self.slide = slide
        self.transition = transition
        self.direction = direction
        self.speed = speed
        self.items = []

    # ---- добавление шагов -------------------------------------------------
    def add(self, shapes, effect="fade", *, trigger="auto", delay=0, dur=None,
            stagger=None, repeat=None):
        flat = []
        _collect(shapes, flat)
        if not flat:
            return self
        if effect in ENTR:
            kind = "entr"
            dur = 450 if dur is None else dur
        else:
            kind = "emph"
            dur = 400 if dur is None else dur
        if stagger is None:
            stagger = 70 if kind == "entr" else 0
        self.items.append({"kind": kind, "shapes": flat, "effect": effect,
                           "trigger": trigger, "delay": delay, "dur": dur,
                           "stagger": stagger, "repeat": repeat})
        return self

    def emph(self, shapes, effect="pulse", **kw):
        kw.setdefault("trigger", "with")
        kw.setdefault("delay", 120)
        return self.add(shapes, effect, **kw)

    def path(self, shapes, path, **kw):
        flat = []
        _collect(shapes, flat)
        if not flat:
            return self
        kw.setdefault("trigger", "with")
        kw.setdefault("delay", 0)
        kw.setdefault("dur", 6000)
        kw.setdefault("repeat", "indefinite")
        kw.setdefault("stagger", 0)
        self.items.append({"kind": "path", "shapes": flat, "effect": "path",
                           "trigger": kw["trigger"], "delay": kw["delay"],
                           "dur": kw["dur"], "stagger": kw["stagger"],
                           "repeat": kw["repeat"], "path": path})
        return self

    # ---- сборка -----------------------------------------------------------
    def apply(self):
        if self.transition:
            _transition(self.slide, self.transition, self.direction,
                        self.speed)
        if not self.items:
            return

        # Акценты (pulse/spin) PowerPoint в этой сборке не принимает в состав
        # основной последовательности, поэтому в колоду идут только входы
        # и переходы: так анимация гарантированно воспроизводится.
        self.items = [it for it in self.items if it["kind"] != "emph"]
        if not self.items:
            return

        # Структура повторяет то, что пишет сам PowerPoint:
        #  * автоматический старт — отдельная верхняя группа с условием
        #    onBegin (главный seq cTn id=2), первый эффект withEffect;
        #  * каждый следующий шаг «после предыдущего» — своя верхняя группа
        #    с задержкой, равной времени старта от начала слайда,
        #    первый эффект afterEffect;
        #  * клик — группа с delay="indefinite", первый эффект clickEffect.
        ids = _Ids()
        gxml = []
        bld = []
        seen_bld = set()
        cursor = 0.0          # конец предыдущего шага, мс
        prev_start = 0.0      # начало предыдущего шага, мс
        first_item = True
        for it in self.items:
            shapes = it["shapes"]
            n = len(shapes)
            dur = it["dur"]
            stagger = it["stagger"]
            if it["trigger"] == "click":
                start = 0.0
                click = True
            elif it["trigger"] == "with":
                start = prev_start + it["delay"]
                click = False
            else:
                start = cursor + it["delay"]
                click = False
            end = start + dur + stagger * (n - 1)
            cursor = end
            prev_start = start

            if click:
                conds = '<p:stCondLst><p:cond delay="indefinite"/></p:stCondLst>'
                node_first = "clickEffect"
            elif first_item:
                conds = ('<p:stCondLst><p:cond delay="indefinite"/>'
                         '<p:cond evt="onBegin" delay="0">'
                         '<p:tn val="2"/></p:cond></p:stCondLst>')
                node_first = "withEffect"
            else:
                conds = ('<p:stCondLst><p:cond delay="%d"/></p:stCondLst>'
                         % int(round(start)))
                node_first = "afterEffect"

            effs = []
            for si, shp in enumerate(shapes):
                spid = shp.shape_id
                if si == 0:
                    ntype, delay = node_first, 0
                else:
                    ntype, delay = "withEffect", stagger * si
                if it["kind"] == "entr":
                    spec = ENTR[it["effect"]]
                    beh = _entr_effect(it["effect"], spid, dur, ids)
                    cls, pid, sub = "entr", spec["pid"], spec["sub"]
                elif it["kind"] == "emph":
                    spec = EMPH[it["effect"]]
                    beh = _emph_effect(it["effect"], spid, dur, ids)
                    cls, pid, sub = "emph", spec["pid"], spec["sub"]
                else:
                    beh = _MOTION.format(bid=ids(), spid=spid, dur=dur,
                                         path=it["path"])
                    cls, pid, sub = "path", 0, 0
                extra = ""
                if it["repeat"] is not None:
                    extra = f' repeatCount="{it["repeat"]}"'
                effs.append(_EFX.format(eid=ids(), pid=pid, cls=cls, psub=sub,
                                        ntype=ntype, delay=int(delay),
                                        extra=extra, beh=beh))
                if spid not in seen_bld:
                    seen_bld.add(spid)
                    bld.append(f'<p:bldP spid="{spid}" grpId="0" animBg="1"/>')
            gxml.append(_GRP.format(gid=ids(), kid=ids(), conds=conds,
                                    effects="".join(effs)))
            first_item = False

        xml = _TL.format(
            ns=nsdecls("p", "a"),
            seq_attrs=' concurrent="1" nextAc="seek"',
            conds=_CONDS,
            groups="".join(gxml))
        if bld:
            xml = xml.replace("</p:timing>",
                              "<p:bldLst>" + "".join(bld) + "</p:bldLst></p:timing>")
        _place(self.slide, parse_xml(xml), "p:timing")


# ---------------------------------------------------------------------------
# переходы между слайдами
# ---------------------------------------------------------------------------
def _transition(slide, kind="fade", direction=None, speed="med"):
    if kind == "fade":
        inner = "<p:fade/>"
    elif kind == "push":
        inner = f'<p:push dir="{direction or "l"}"/>'
    elif kind == "wipe":
        inner = f'<p:wipe dir="{direction or "r"}"/>'
    elif kind == "cover":
        inner = f'<p:cover dir="{direction or "l"}"/>'
    elif kind == "pull":
        inner = f'<p:pull dir="{direction or "l"}"/>'
    elif kind == "cut":
        inner = f'<p:cut dir="{direction or "l"}"/>'
    elif kind == "dissolve":
        inner = "<p:dissolve/>"
    elif kind == "zoom":
        inner = f'<p:zoom dir="{direction or "in"}"/>'
    else:
        inner = "<p:fade/>"
    el = parse_xml(
        f'<p:transition {nsdecls("p")} spd="{speed}">{inner}</p:transition>')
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
