"""Printable HTML export of lessons/quizzes/reports. The browser's print dialog turns it
into a PDF ("Save as PDF"), which renders Korean and Vietnamese text correctly with
system fonts and needs no server-side PDF toolchain."""
from html import escape

CSS = """
@page { size: A4; margin: 16mm; }
body { font-family: 'Segoe UI', 'Malgun Gothic', 'Apple SD Gothic Neo', 'Noto Sans KR', Arial, sans-serif;
       color: #0f172a; line-height: 1.5; max-width: 780px; margin: 24px auto; padding: 0 16px; }
h1 { font-size: 24px; border-bottom: 3px solid #06b6d4; padding-bottom: 6px; }
h2 { font-size: 17px; color: #0e7490; margin-top: 22px; }
.meta { color: #475569; font-size: 13px; }
.box { border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px 14px; margin: 8px 0; }
.note { background: #fff7ed; border-color: #fdba74; }
ol li, ul li { margin: 3px 0; }
.opt-correct { font-weight: 600; }
.footer { margin-top: 30px; font-size: 11px; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 8px; }
@media print { .noprint { display: none; } }
"""

LBL = {
    "objectives": {"en": "Learning objectives", "ko": "학습 목표", "vi": "Mục tiêu bài học"},
    "prereq": {"en": "Prerequisite knowledge", "ko": "선수 지식", "vi": "Kiến thức nền"},
    "intro": {"en": "Introduction", "ko": "도입", "vi": "Mở đầu"},
    "concepts": {"en": "Core concepts", "ko": "핵심 개념", "vi": "Khái niệm cốt lõi"},
    "explanations": {"en": "Scientific explanations", "ko": "과학적 설명", "vi": "Giải thích khoa học"},
    "vis": {"en": "Recommended ChemVision simulations", "ko": "추천 ChemVision 시뮬레이션", "vi": "Mô phỏng ChemVision đề xuất"},
    "activities": {"en": "Activities", "ko": "활동", "vi": "Hoạt động"},
    "assessment": {"en": "Assessment questions", "ko": "평가 문항", "vi": "Câu hỏi đánh giá"},
    "key": {"en": "Answer key", "ko": "정답", "vi": "Đáp án"},
    "mis": {"en": "Common misconceptions", "ko": "흔한 오개념", "vi": "Hiểu lầm thường gặp"},
    "notes": {"en": "Teacher notes", "ko": "교사용 메모", "vi": "Ghi chú cho giáo viên"},
    "min": {"en": "min", "ko": "분", "vi": "phút"},
    "print": {"en": "Print / Save as PDF", "ko": "인쇄 / PDF로 저장", "vi": "In / Lưu PDF"},
    "footer": {"en": "Generated with ChemVision AI. Models and analogies are educational simplifications; AI-generated content should be reviewed by the teacher.",
               "ko": "ChemVision AI로 생성됨. 모델과 비유는 교육용 단순화이며, AI 생성 콘텐츠는 교사가 검토해야 합니다.",
               "vi": "Tạo bằng ChemVision AI. Mô hình và phép so sánh là sự đơn giản hóa cho giáo dục; nội dung do AI tạo cần được giáo viên rà soát."},
}


def _l(k, lang):
    return LBL[k].get(lang, LBL[k]["en"])


def _doc(title: str, body: str, lang: str) -> str:
    return (f"<!DOCTYPE html><html lang='{lang}'><head><meta charset='utf-8'><title>{escape(title)}</title>"
            f"<style>{CSS}</style></head><body>"
            f"<p class='noprint'><button onclick='window.print()'>{_l('print', lang)}</button></p>{body}"
            f"<div class='footer'>{_l('footer', lang)}</div></body></html>")


def _ul(items, ordered=False):
    tag = "ol" if ordered else "ul"
    return f"<{tag}>" + "".join(f"<li>{escape(str(i))}</li>" for i in items if i) + f"</{tag}>"


def _mcqs(qs: list[dict], show_answers: bool) -> str:
    out = "<ol>"
    for q in qs:
        opts = "".join(
            f"<li class='{'opt-correct' if show_answers and i == q.get('answer_index') else ''}'>{escape(o)}"
            f"{' ✓' if show_answers and i == q.get('answer_index') else ''}</li>"
            for i, o in enumerate(q.get("options", [])))
        out += f"<li>{escape(q.get('question', ''))}<ol type='A'>{opts}</ol></li>"
    return out + "</ol>"


def lesson_html(c: dict, lang: str, level: str, duration: int | None = None) -> str:
    b = f"<h1>{escape(c.get('lesson_title', ''))}</h1><p class='meta'>{escape(level)} · {escape(lang)}</p>"
    b += f"<h2>{_l('objectives', lang)}</h2>{_ul(c.get('learning_objectives', []))}"
    if c.get("prerequisite_knowledge"):
        b += f"<h2>{_l('prereq', lang)}</h2>{_ul(c['prerequisite_knowledge'])}"
    b += f"<h2>{_l('intro', lang)}</h2><p>{escape(c.get('introduction', ''))}</p>"
    b += f"<h2>{_l('concepts', lang)}</h2>" + "".join(
        f"<div class='box'><b>{escape(x.get('title', ''))}</b><br>{escape(x.get('explanation', ''))}</div>"
        for x in c.get("core_concepts", []))
    if c.get("scientific_explanations"):
        b += f"<h2>{_l('explanations', lang)}</h2>{_ul(c['scientific_explanations'])}"
    if c.get("visualizations"):
        vis = [f"{v.get('simulation')} — {v.get('purpose', '')}" for v in c["visualizations"]]
        b += f"<h2>{_l('vis', lang)}</h2>{_ul(vis)}"
    if c.get("interactive_activities"):
        b += f"<h2>{_l('activities', lang)}</h2><ol>" + "".join(
            f"<li><b>{escape(a.get('title', ''))}</b> ({a.get('duration_minutes', 0)} {_l('min', lang)}): {escape(a.get('description', ''))}</li>"
            for a in c["interactive_activities"]) + "</ol>"
    if c.get("assessment_questions"):
        b += f"<h2>{_l('assessment', lang)}</h2>{_mcqs(c['assessment_questions'], False)}"
    if c.get("answer_key"):
        b += f"<h2>{_l('key', lang)}</h2>{_ul(c['answer_key'])}"
    if c.get("misconceptions"):
        b += f"<h2>{_l('mis', lang)}</h2>{_ul(c['misconceptions'])}"
    if c.get("teacher_notes"):
        b += f"<h2>{_l('notes', lang)}</h2><div class='box note'>{escape(c['teacher_notes']).replace(chr(10), '<br>')}</div>"
    return _doc(c.get("lesson_title", "Lesson"), b, lang)


def quiz_html(title: str, questions: list[dict], lang: str, show_answers: bool) -> str:
    b = f"<h1>{escape(title)}</h1>{_mcqs(questions, show_answers)}"
    if show_answers:
        b += f"<h2>{_l('key', lang)}</h2><ol>" + "".join(
            f"<li>{chr(65 + q['answer_index'])} — {escape(q.get('explanation', ''))}</li>" for q in questions) + "</ol>"
    return _doc(title, b, lang)


def report_html(classroom_name: str, a: dict, lang: str) -> str:
    rows = "".join(f"<tr><td>{escape(s['display_name'])}</td><td>{s['submissions']}</td>"
                   f"<td>{'' if s['average_score'] is None else s['average_score']}</td></tr>" for s in a["students"])
    topics = "".join(f"<li>{escape(t['topic'])}: {t['accuracy']}% ({t['answers']})</li>" for t in a["topics"])
    mis = "".join(f"<li>{escape(m['tag'])}: {m['count']}</li>" for m in a["common_misconceptions"])
    b = (f"<h1>{escape(classroom_name)} — Learning report</h1>"
         f"<p class='meta'>Students: {a['student_count']} · Assignments: {a['assignment_count']} · "
         f"Average: {a['average_score'] if a['average_score'] is not None else '–'}</p>"
         f"<h2>Students</h2><table border='1' cellpadding='4' style='border-collapse:collapse;width:100%'>"
         f"<tr><th>Name</th><th>Submissions</th><th>Average</th></tr>{rows}</table>"
         f"<h2>Topic accuracy</h2><ul>{topics}</ul><h2>{_l('mis', lang)}</h2><ul>{mis}</ul>")
    return _doc(f"{classroom_name} report", b, lang)
