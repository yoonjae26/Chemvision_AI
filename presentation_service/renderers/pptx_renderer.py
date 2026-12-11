"""python-pptx renderer (spec §10.6).  Input: a validated `Presentation` plus resolved
assets.  Output: an editable 16:9 .pptx — text boxes, shapes, tables, grouped
diagrams and speaker notes; only molecule depictions are pictures.

Shape naming convention (used by the validator):
  bg_*      full-slide decoration, ignored for overlap
  decor_*   decorative shapes, ignored for overlap
  footer_*  footer elements
  card_*    container boxes; shapes fully inside a card are allowed
  everything else is content and must not partially overlap other content.
"""
from pathlib import Path

from pptx import Presentation as PptxPresentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from presentation_service.layout import fit_size, text_height_in
from presentation_service.renderers.text import add_runs, bullet, plain
from presentation_service.schema import Presentation, Slide
from presentation_service.templates.themes import Theme, get_theme

W, H = 13.333, 7.5
MX = 0.7                 # horizontal margin
TITLE_Y, TITLE_H = 0.42, 0.95
BODY_Y, BODY_BOTTOM = 1.62, 6.72
LABELS = {
    "objectives": {"ko": "학습 목표", "vi": "Mục tiêu", "en": "Objectives"},
    "problem": {"ko": "문제", "vi": "Đề bài", "en": "Problem"},
    "answer": {"ko": "답", "vi": "Đáp số", "en": "Answer"},
    "verified": {"ko": "화학 엔진으로 검증됨", "vi": "Đã kiểm chứng bằng Chemistry Engine", "en": "Verified by the Chemistry Engine"},
    "balanced": {"ko": "균형 확인됨 (화학 엔진)", "vi": "Đã cân bằng (Chemistry Engine)", "en": "Balanced (Chemistry Engine)"},
    "level": {"middle_school": {"ko": "중학교", "vi": "THCS", "en": "Middle school"},
              "high_school": {"ko": "고등학교", "vi": "THPT", "en": "High school"},
              "university": {"ko": "대학교", "vi": "Đại học", "en": "University"}},
    "minutes": {"ko": "{n}분", "vi": "{n} phút", "en": "{n} min"},
    "source": {"ko": "출처", "vi": "Nguồn", "en": "Source"},
}


def _l(key: str, lang: str) -> str:
    return LABELS[key].get(lang, LABELS[key]["en"])


def _rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


class Renderer:
    def __init__(self, deck: Presentation, assets: dict[str, dict] | None = None):
        self.deck = deck
        self.assets = assets or {}
        self.t: Theme = get_theme(deck.theme)
        self.lang = deck.language
        self.prs = PptxPresentation()
        self.prs.slide_width, self.prs.slide_height = Inches(W), Inches(H)
        self.blank = self.prs.slide_layouts[6]
        self.warnings: list[str] = []

    # ------------------------------------------------------------ primitives
    def box(self, slide, name, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, radius=0.08, line_w=1.0):
        s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        s.name = name
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
            s.adjustments[0] = radius
        if fill:
            s.fill.solid()
            s.fill.fore_color.rgb = _rgb(fill)
        else:
            s.fill.background()
        if line:
            s.line.color.rgb = _rgb(line)
            s.line.width = Pt(line_w)
        else:
            s.line.fill.background()
        s.shadow.inherit = False
        return s

    def text(self, slide, name, x, y, w, h, paragraphs, *, size, color=None, bold=False, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, bullets=False, min_size=12, para_space=6, shape=None, italic=False):
        """paragraphs: str or list[str]. Font size shrinks to fit the box (never below min_size)."""
        paras = [paragraphs] if isinstance(paragraphs, str) else list(paragraphs)
        measure = "\n".join(("•  " if bullets else "") + plain(p) for p in paras)
        pt = fit_size(measure, w - (0.32 if bullets else 0), h, size, min_size, para_space)
        if text_height_in(measure, w - (0.32 if bullets else 0), pt, para_space) > h:
            self.warnings.append(f"text may overflow in {name}")
        tb = shape or slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tb.name = name
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = Inches(0.08)
        tf.margin_top = tf.margin_bottom = Inches(0.04)
        for i, ptxt in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            if para_space and i < len(paras) - 1:
                p.space_after = Pt(para_space)
            add_runs(p, ptxt, size=pt, color=color or self.t.text, theme=self.t, lang=self.lang, bold=bold, italic=italic)
            if bullets:
                bullet(p, self.t.accent)
        return tb

    def background(self, slide):
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = _rgb(self.t.background)

    def title(self, slide, s: Slide):
        self.box(slide, "decor_title_bar", MX - 0.28, TITLE_Y + 0.14, 0.09, TITLE_H - 0.28, fill=self.t.accent)
        self.text(slide, "title", MX, TITLE_Y, W - 2 * MX, TITLE_H, s.title, size=self.t.title_size,
                  color=self.t.title, bold=True, anchor=MSO_ANCHOR.MIDDLE, min_size=22)

    def footer(self, slide, n: int, total: int):
        self.box(slide, "footer_line", MX, 6.98, W - 2 * MX, 0.02, fill=self.t.surface_line)
        self.text(slide, "footer_title", MX, 7.03, 8.5, 0.34, self.deck.title, size=11, color=self.t.muted, min_size=9)
        self.text(slide, "footer_number", W - MX - 1.6, 7.03, 1.6, 0.34, f"{n} / {total}", size=11,
                  color=self.t.muted, align=PP_ALIGN.RIGHT, min_size=9)

    # ------------------------------------------------------------ visuals
    def atom_diagram(self, slide, cx, cy, r_max, asset: dict):
        shells: list[int] = asset["shells"]
        grp = slide.shapes.add_group_shape()
        grp.name = f"visual_atom_{asset['symbol']}"
        n = len(shells)
        r_nuc = max(0.32, r_max * 0.2)
        step = (r_max - r_nuc) / max(n, 1)
        import math
        for i, count in enumerate(shells, 1):
            r = r_nuc + step * i
            ring = grp.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - r), Inches(cy - r), Inches(2 * r), Inches(2 * r))
            ring.fill.background()
            ring.line.color.rgb = _rgb(self.t.surface_line if self.t.name != "modern_science" else "9CC7DD")
            ring.line.width = Pt(1.5)
            ring.shadow.inherit = False
            shown = min(count, 32)
            er = 0.075 if shown <= 18 else 0.055
            for k in range(shown):
                a = 2 * math.pi * k / shown - math.pi / 2
                ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
                e = grp.shapes.add_shape(MSO_SHAPE.OVAL, Inches(ex - er), Inches(ey - er), Inches(2 * er), Inches(2 * er))
                e.fill.solid()
                e.fill.fore_color.rgb = _rgb(self.t.accent)
                e.line.fill.background()
                e.shadow.inherit = False
        nuc = grp.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - r_nuc), Inches(cy - r_nuc), Inches(2 * r_nuc), Inches(2 * r_nuc))
        nuc.fill.solid()
        nuc.fill.fore_color.rgb = _rgb(self.t.accent2)
        nuc.line.fill.background()
        nuc.shadow.inherit = False
        tf = nuc.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        add_runs(p, asset["symbol"], size=max(12, int(r_nuc * 40)), color=self.t.on_accent, theme=self.t,
                 lang=self.lang, bold=True)
        cap_y = cy + r_max + 0.12
        self.text(slide, "caption_atom", cx - 2.4, cap_y, 4.8, 0.4,
                  f"{asset.get('name', asset['symbol'])} · " + "-".join(str(c) for c in shells),
                  size=14, color=self.t.muted, align=PP_ALIGN.CENTER, min_size=10)

    def molecule(self, slide, x, y, w, h, asset: dict):
        self.box(slide, "card_molecule", x, y, w, h, fill="FFFFFF", line=self.t.surface_line,
                 shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.05)
        side = min(w, h - 0.5) - 0.3
        path = asset.get("path")
        if path and Path(path).exists():
            pic = slide.shapes.add_picture(path, Inches(x + (w - side) / 2), Inches(y + 0.12), Inches(side), Inches(side))
            pic.name = f"image_molecule_{asset['id']}"
        else:
            self.warnings.append(f"missing image for molecule {asset.get('id')}")
        self.text(slide, "caption_molecule", x + 0.1, y + h - 0.45, w - 0.2, 0.38,
                  f"{asset.get('name', '')} ({asset.get('formula', '')})", size=13, color="475569",
                  align=PP_ALIGN.CENTER, min_size=10)

    def reaction_diagram(self, slide, x, y, w, h, equation: str):
        left, _, right = equation.replace("→", "->").partition("->")
        sides = [[p.strip() for p in left.split("+")], [p.strip() for p in right.split("+")]]
        items: list[tuple[str, str]] = []
        for si, side in enumerate(sides):
            for i, sp in enumerate(side):
                if i:
                    items.append(("plus", "+"))
                items.append(("species", sp))
            if si == 0:
                items.append(("arrow", ""))
        weights = [1.0 if k == "species" else 0.35 if k == "plus" else 0.8 for k, _ in items]
        unit = w / sum(weights)
        grp = slide.shapes.add_group_shape()
        grp.name = "visual_reaction"
        cx = x
        size = max(14, min(28, int(unit * 16)))
        for (kind, label), wt in zip(items, weights):
            bw = unit * wt
            if kind == "species":
                s = grp.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx + 0.06), Inches(y), Inches(bw - 0.12), Inches(h))
                s.adjustments[0] = 0.18
                s.fill.solid()
                s.fill.fore_color.rgb = _rgb(self.t.surface)
                s.line.color.rgb = _rgb(self.t.accent)
                s.line.width = Pt(1.5)
                s.shadow.inherit = False
                tf = s.text_frame
                tf.word_wrap = False
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                add_runs(p, label, size=size, color=self.t.title, theme=self.t, lang=self.lang, bold=True)
            elif kind == "plus":
                s = grp.shapes.add_textbox(Inches(cx), Inches(y), Inches(bw), Inches(h))
                tf = s.text_frame
                tf.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER
                add_runs(p, "+", size=size, color=self.t.muted, theme=self.t, lang=self.lang, bold=True)
            else:
                ah = min(h * 0.45, 0.6)
                s = grp.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(cx + 0.1), Inches(y + (h - ah) / 2),
                                         Inches(bw - 0.2), Inches(ah))
                s.fill.solid()
                s.fill.fore_color.rgb = _rgb(self.t.accent)
                s.line.fill.background()
                s.shadow.inherit = False
            cx += bw

    def badge(self, slide, name, x, y, text, color):
        from presentation_service.layout import text_width_in
        w = min(6.5, 0.8 + 1.15 * text_width_in('✓ ' + text, 12))
        b = self.box(slide, name, x, y, w, 0.38, fill=None, line=color, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.5)
        self.text(slide, name, x, y, w, 0.38, "✓ " + text, size=12, color=color, bold=True, align=PP_ALIGN.CENTER,
                  anchor=MSO_ANCHOR.MIDDLE, min_size=9, shape=b)

    def visual(self, slide, s: Slide, x, y, w, h) -> bool:
        v = s.visual
        asset = self.assets.get(v.asset_id or "")
        if v.type == "atom_diagram" and asset:
            r = min(w, h - 0.6) / 2 - 0.05
            self.atom_diagram(slide, x + w / 2, y + r + 0.05, r, asset)
            return True
        if v.type == "molecule_2d" and asset:
            self.molecule(slide, x, y, w, min(h, w + 0.5), asset)
            return True
        if v.type == "reaction_diagram" and s.equation:
            self.reaction_diagram(slide, x, y + h / 2 - 0.6, w, 1.2, s.equation)
            return True
        if v.type != "none":
            self.warnings.append(f"slide {s.slide_number}: visual {v.type}/{v.asset_id} unavailable")
        return False

    # ------------------------------------------------------------ slide types
    def s_title(self, slide, s: Slide):
        t = self.t
        self.box(slide, "bg_band", 0, 0, 0.32, H, fill=t.accent)
        # decorative molecule motif (editable shapes)
        import math
        cx, cy, R = 10.6, 3.5, 1.55
        pts = [(cx + R * math.cos(a), cy + R * math.sin(a)) for a in [math.pi / 6 + k * math.pi / 3 for k in range(6)]]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
            c.line.color.rgb = _rgb(t.surface_line)
            c.line.width = Pt(3)
            c.name = "decor_bond"
        for i, (px, py) in enumerate(pts):
            r = 0.26 if i % 2 else 0.2
            self.box(slide, "decor_atom", px - r, py - r, 2 * r, 2 * r, fill=t.accent if i % 2 else t.accent2,
                     shape=MSO_SHAPE.OVAL)
        self.text(slide, "title", 1.0, 2.0, 7.6, 1.9, s.title, size=44, color=t.title, bold=True,
                  anchor=MSO_ANCHOR.BOTTOM, min_size=28)
        if s.subtitle:
            self.text(slide, "subtitle", 1.0, 4.05, 7.6, 0.9, s.subtitle, size=22, color=t.accent, min_size=14)
        meta = " · ".join(x for x in [self.deck.subject, self.deck.grade or LABELS["level"][self.deck.education_level][self.lang],
                                      _l("minutes", self.lang).format(n=self.deck.duration_minutes)] if x)
        self.text(slide, "meta", 1.0, 5.1, 7.6, 0.45, meta, size=16, color=t.muted, min_size=11)

    def s_objectives(self, slide, s: Slide):
        items = s.bullet_points or ([s.body] if s.body else [])
        n = max(len(items), 1)
        gap = 0.18
        hh = min(1.1, (BODY_BOTTOM - BODY_Y - gap * (n - 1)) / n)
        for i, obj in enumerate(items):
            y = BODY_Y + i * (hh + gap)
            card = self.box(slide, f"card_obj_{i}", MX, y, W - 2 * MX, hh, fill=self.t.surface, line=self.t.surface_line,
                            shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.12)
            del card
            d = min(hh - 0.24, 0.62)
            num = self.box(slide, f"num_{i}", MX + 0.2, y + (hh - d) / 2, d, d, fill=self.t.accent, shape=MSO_SHAPE.OVAL)
            self.text(slide, f"num_{i}", 0, 0, d, d, str(i + 1), size=18, color=self.t.on_accent, bold=True,
                      align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=num)
            self.text(slide, f"objective_{i}", MX + 0.4 + d, y + 0.08, W - 2 * MX - d - 0.6, hh - 0.16, obj, size=20,
                      anchor=MSO_ANCHOR.MIDDLE, min_size=13)

    def body_block(self, slide, s: Slide, x, y, w, h):
        """Body paragraph + bullets in one region."""
        if s.body and s.bullet_points:
            bh = min(h * 0.45, text_height_in(plain(s.body), w, 20) + 0.1)
            self.text(slide, "body", x, y, w, bh, s.body, size=20, min_size=13)
            self.text(slide, "bullets", x, y + bh + 0.15, w, h - bh - 0.15, s.bullet_points, size=20, bullets=True,
                      min_size=13, para_space=8)
        elif s.body:
            self.text(slide, "body", x, y, w, h, s.body, size=22, min_size=13)
        elif s.bullet_points:
            self.text(slide, "bullets", x, y, w, h, s.bullet_points, size=22, bullets=True, min_size=13, para_space=10)

    def s_concept(self, slide, s: Slide):
        region_h = BODY_BOTTOM - BODY_Y
        if s.visual.type != "none" and (s.visual.asset_id in self.assets or s.visual.type == "reaction_diagram"):
            tw = 6.9
            self.body_block(slide, s, MX, BODY_Y, tw, region_h - (0.9 if s.formula else 0))
            if s.formula:
                self.formula_box(slide, MX, BODY_BOTTOM - 0.8, tw, 0.8, s.formula, 24)
            self.visual(slide, s, MX + tw + 0.4, BODY_Y, W - 2 * MX - tw - 0.4, region_h)
        else:
            self.body_block(slide, s, MX, BODY_Y, W - 2 * MX, region_h - (1.0 if s.formula else 0))
            if s.formula:
                self.formula_box(slide, MX, BODY_BOTTOM - 0.85, W - 2 * MX, 0.85, s.formula, 26)

    def formula_box(self, slide, x, y, w, h, formula, size):
        b = self.box(slide, "card_formula", x, y, w, h, fill=self.t.surface, line=self.t.accent,
                     shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.15, line_w=1.5)
        self.text(slide, "formula", x, y, w, h, formula, size=size, color=self.t.title, bold=True, align=PP_ALIGN.CENTER,
                  anchor=MSO_ANCHOR.MIDDLE, min_size=14, shape=b)

    def s_formula(self, slide, s: Slide):
        self.formula_box(slide, MX + 1.5, BODY_Y + 0.1, W - 2 * MX - 3.0, 1.5, s.formula, 40)
        self.body_block(slide, s, MX, BODY_Y + 1.95, W - 2 * MX, BODY_BOTTOM - BODY_Y - 1.95)

    def s_molecule(self, slide, s: Slide):
        side = 4.9
        self.visual(slide, s, MX, BODY_Y, side, side + 0.2)
        x = MX + side + 0.5
        w = W - MX - x
        if s.formula:
            self.text(slide, "molecule_formula", x, BODY_Y, w, 0.9, s.formula, size=36, color=self.t.accent, bold=True,
                      min_size=20)
        y0 = BODY_Y + (1.0 if s.formula else 0)
        self.body_block(slide, s, x, y0, w, BODY_BOTTOM - y0)

    def s_reaction(self, slide, s: Slide):
        self.reaction_diagram(slide, MX, BODY_Y + 0.1, W - 2 * MX, 1.35, s.equation)
        self.badge(slide, "badge_balanced", MX, BODY_Y + 1.65, _l("balanced", self.lang), self.t.good)
        y0 = BODY_Y + 2.25
        self.body_block(slide, s, MX, y0, W - 2 * MX, BODY_BOTTOM - y0)

    def s_comparison(self, slide, s: Slide):
        c = s.comparison
        rows, cols = len(c.rows) + 1, len(c.headers)
        h = min(BODY_BOTTOM - BODY_Y - (1.0 if s.body else 0), 0.62 * rows + 0.1)
        gt = slide.shapes.add_table(rows, cols, Inches(MX), Inches(BODY_Y), Inches(W - 2 * MX), Inches(h))
        gt.name = "comparison_table"
        tbl = gt.table
        cell_w = (W - 2 * MX) / cols
        longest = max(len(x) for r in [c.headers, *c.rows] for x in r)
        size = 18 if longest < 28 else 16 if longest < 40 else 14
        for ci, head in enumerate(c.headers):
            self._cell(tbl.cell(0, ci), head, self.t.accent, self.t.on_accent, size, True)
        for ri, row in enumerate(c.rows, 1):
            for ci, val in enumerate(row):
                self._cell(tbl.cell(ri, ci), val, self.t.surface if ri % 2 else self.t.background, self.t.text, size,
                           ci == 0)
        del cell_w
        if s.body:
            self.text(slide, "body", MX, BODY_Y + h + 0.25, W - 2 * MX, BODY_BOTTOM - BODY_Y - h - 0.25, s.body,
                      size=18, color=self.t.muted, min_size=12)

    def _cell(self, cell, txt, fill, color, size, bold):
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(fill)
        tf = cell.text_frame
        tf.word_wrap = True
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        add_runs(p, txt, size=size, color=color, theme=self.t, lang=self.lang, bold=bold)

    def s_example(self, slide, s: Slide):
        ex = s.example
        ph = 1.15
        card = self.box(slide, "card_problem", MX, BODY_Y, W - 2 * MX, ph, fill=self.t.surface, line=self.t.surface_line,
                        shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.1)
        del card
        self.text(slide, "problem_label", MX + 0.2, BODY_Y + 0.08, 2.5, 0.35, _l("problem", self.lang).upper(), size=12,
                  color=self.t.accent, bold=True, min_size=10)
        self.text(slide, "problem", MX + 0.2, BODY_Y + 0.4, W - 2 * MX - 0.4, ph - 0.48, ex.problem, size=19, min_size=12)
        ans_h = 0.75
        steps_y = BODY_Y + ph + 0.25
        steps_h = BODY_BOTTOM - steps_y - ans_h - 0.25
        self.text(slide, "steps", MX, steps_y, W - 2 * MX, steps_h,
                  [f"{i}. {st}" for i, st in enumerate(ex.steps, 1)], size=19, min_size=12, para_space=6)
        ay = BODY_BOTTOM - ans_h
        aw = 6.6
        ab = self.box(slide, "card_answer", MX, ay, aw, ans_h, fill=self.t.accent, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
        self.text(slide, "answer", MX, ay, aw, ans_h, f"{_l('answer', self.lang)}: {ex.answer}", size=22,
                  color=self.t.on_accent, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, min_size=13, shape=ab)
        if ex.engine_verified:
            self.badge(slide, "badge_verified", MX + aw + 0.3, ay + 0.18, _l("verified", self.lang), self.t.good)

    def s_quiz(self, slide, s: Slide):
        n = len(s.quiz)
        region = BODY_BOTTOM - BODY_Y
        each = region / n
        letters = "ABCD"
        for qi, q in enumerate(s.quiz):
            y = BODY_Y + qi * each
            qh = min(0.95, each * 0.38) if n > 1 else 1.1
            prefix = f"{qi + 1}. " if n > 1 else ""
            self.text(slide, f"question_{qi}", MX, y, W - 2 * MX, qh, prefix + q.question, size=21 if n == 1 else 18,
                      bold=True, color=self.t.title, min_size=12)
            oy = y + qh + 0.08
            oh_total = each - qh - 0.2
            cols = 2
            rows = (len(q.options) + 1) // 2
            ow = (W - 2 * MX - 0.3) / cols
            oh = min(0.85, (oh_total - 0.12 * (rows - 1)) / rows)
            for oi, opt in enumerate(q.options):
                ox = MX + (oi % cols) * (ow + 0.3)
                yy = oy + (oi // cols) * (oh + 0.12)
                b = self.box(slide, f"option_{qi}_{oi}", ox, yy, ow, oh, fill=self.t.surface, line=self.t.surface_line,
                             shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.2)
                self.text(slide, f"option_{qi}_{oi}", ox, yy, ow, oh, f"{letters[oi]}.  {opt}", size=18 if n == 1 else 15,
                          anchor=MSO_ANCHOR.MIDDLE, min_size=10, shape=b)

    def s_list(self, slide, s: Slide, numbered=False, char="•"):
        items = s.bullet_points
        if numbered:
            items = [f"{i}. {b}" for i, b in enumerate(items, 1)]
            self.text(slide, "bullets", MX, BODY_Y, W - 2 * MX, BODY_BOTTOM - BODY_Y - (0.9 if s.body else 0), items,
                      size=22, min_size=13, para_space=14)
        else:
            self.body_block(slide, s.model_copy(update={"body": None}), MX, BODY_Y, W - 2 * MX,
                            BODY_BOTTOM - BODY_Y - (0.9 if s.body else 0))
        if s.body:
            self.text(slide, "body", MX, BODY_BOTTOM - 0.8, W - 2 * MX, 0.8, s.body, size=17, color=self.t.muted,
                      italic=True, min_size=11)

    def s_references(self, slide, s: Slide):
        lines = [f"[{i}] {r.title}" + (f" — {r.license}" if r.license else "") + (f"\n{r.url}" if r.url else "")
                 for i, r in enumerate(s.references, 1)]
        self.text(slide, "references", MX, BODY_Y, W - 2 * MX, BODY_BOTTOM - BODY_Y, lines, size=17, min_size=11,
                  para_space=10)

    def s_diagram(self, slide, s: Slide):
        has_text = bool(s.body or s.bullet_points)
        if has_text:
            self.s_concept(slide, s)
        elif not self.visual(slide, s, MX + 2, BODY_Y, W - 2 * MX - 4, BODY_BOTTOM - BODY_Y):
            self.text(slide, "body", MX, BODY_Y, W - 2 * MX, 1, s.title, size=20)

    # ------------------------------------------------------------ main
    def render(self) -> PptxPresentation:
        total = len(self.deck.slides)
        cp = self.prs.core_properties
        cp.title = self.deck.title
        cp.subject = f"{self.deck.subject} — {self.deck.topic_id or ''}"
        cp.author = "ChemVision AI"
        cp.language = {"ko": "ko-KR", "vi": "vi-VN", "en": "en-US"}[self.lang]
        cp.keywords = f"chemvision;{self.deck.topic_id};{self.lang};{self.deck.theme}"
        for s in self.deck.slides:
            slide = self.prs.slides.add_slide(self.blank)
            self.background(slide)
            if s.type == "title":
                self.s_title(slide, s)
                if s.slide_number > 1:  # a title slide moved later in the deck still gets its number
                    self.footer(slide, s.slide_number, total)
            else:
                self.title(slide, s)
                {
                    "learning_objectives": self.s_objectives, "concept": self.s_concept, "formula": self.s_formula,
                    "molecular_structure": self.s_molecule, "reaction": self.s_reaction,
                    "comparison": self.s_comparison, "diagram": self.s_diagram, "example": self.s_example,
                    "exercise": lambda sl, x: self.s_list(sl, x, numbered=True), "quiz": self.s_quiz,
                    "summary": self.s_list, "references": self.s_references,
                }[s.type](slide, s)
                self.footer(slide, s.slide_number, total)
            if s.speaker_notes:
                slide.notes_slide.notes_text_frame.text = s.speaker_notes
        return self.prs


def render(deck: Presentation, assets: dict[str, dict] | None, out: Path) -> list[str]:
    r = Renderer(deck, assets)
    prs = r.render()
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    return r.warnings


__all__ = ["render", "Renderer", "Emu"]
