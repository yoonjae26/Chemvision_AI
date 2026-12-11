"""Grading, learning-progress tracking and classroom analytics (PRD §3.9, §9.1 D)."""
from collections import Counter, defaultdict
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import Assignment, AssignmentSubmission, ClassroomMember, LearningProgress, User

MASTERY_ALPHA = 0.3  # exponential moving average weight of the newest answer


def public_questions(questions: list[dict]) -> list[dict]:
    """Strip answers/explanations before sending questions to students."""
    return [{k: v for k, v in q.items() if k not in ("answer_index", "explanation", "misconception_tag")}
            for q in questions]


def grade(questions: list[dict], answers: list[int | None]) -> tuple[float, list[dict]]:
    feedback, correct = [], 0
    for i, q in enumerate(questions):
        given = answers[i] if i < len(answers) else None
        ok = given is not None and given == q["answer_index"]
        correct += ok
        feedback.append({"index": i, "correct": ok, "given": given, "answer_index": q["answer_index"],
                         "explanation": q.get("explanation", ""), "topic": q.get("topic", ""),
                         "misconception_tag": None if ok else q.get("misconception_tag") or None})
    score = round(100 * correct / len(questions), 1) if questions else 0.0
    return score, feedback


def update_progress(db: Session, student_id: str, feedback: list[dict]) -> None:
    by_topic: dict[str, list[dict]] = defaultdict(list)
    for f in feedback:
        by_topic[f["topic"] or "general"].append(f)
    for topic, items in by_topic.items():
        lp = db.query(LearningProgress).filter_by(student_id=student_id, topic=topic).one_or_none()
        if not lp:
            lp = LearningProgress(student_id=student_id, topic=topic, mastery_score=0.0, attempts=0, correct=0,
                                  misconceptions_json={})
            db.add(lp)
        mis = dict(lp.misconceptions_json or {})
        for f in items:
            lp.attempts = (lp.attempts or 0) + 1
            lp.correct = (lp.correct or 0) + int(f["correct"])
            target = 100.0 if f["correct"] else 0.0
            lp.mastery_score = round((1 - MASTERY_ALPHA) * (lp.mastery_score or 0) + MASTERY_ALPHA * target, 1) \
                if lp.attempts > 1 else target
            if f["misconception_tag"]:
                mis[f["misconception_tag"]] = mis.get(f["misconception_tag"], 0) + 1
        lp.misconceptions_json = mis
        lp.last_activity_at = datetime.now(timezone.utc)


def recommendations(progress: list[LearningProgress]) -> list[dict]:
    """AI Learning Assistant (rule-based): weakest topics first, with their top misconception."""
    weak = sorted([p for p in progress if p.attempts], key=lambda p: p.mastery_score)
    out = []
    for p in weak[:3]:
        if p.mastery_score >= 80:
            continue
        top = max((p.misconceptions_json or {}).items(), key=lambda kv: kv[1], default=(None, 0))[0]
        out.append({"topic": p.topic, "mastery_score": p.mastery_score, "misconception_tag": top,
                    "action": "review_and_practice"})
    return out


def classroom_analytics(db: Session, classroom_id: str) -> dict:
    members = db.query(User).join(ClassroomMember, ClassroomMember.student_id == User.id) \
        .filter(ClassroomMember.classroom_id == classroom_id).all()
    assignments = db.query(Assignment).filter_by(classroom_id=classroom_id).order_by(Assignment.created_at).all()
    subs = db.query(AssignmentSubmission).filter(AssignmentSubmission.assignment_id.in_([a.id for a in assignments])).all() \
        if assignments else []
    by_student = defaultdict(list)
    for s in subs:
        by_student[s.student_id].append(s)

    students = []
    for u in members:
        ss = by_student.get(u.id, [])
        students.append({"id": u.id, "display_name": u.display_name,
                         "submissions": len(ss),
                         "average_score": round(sum(s.score for s in ss) / len(ss), 1) if ss else None})

    per_assignment, mis_counter, topic_stats = [], Counter(), defaultdict(lambda: [0, 0])
    for a in assignments:
        asubs = [s for s in subs if s.assignment_id == a.id]
        q_correct = [0] * len(a.questions_json or [])
        for s in asubs:
            for f in s.feedback_json:
                if f["index"] < len(q_correct):
                    q_correct[f["index"]] += int(f["correct"])
                topic_stats[f.get("topic") or "general"][0] += int(f["correct"])
                topic_stats[f.get("topic") or "general"][1] += 1
                if f.get("misconception_tag"):
                    mis_counter[f["misconception_tag"]] += 1
        per_assignment.append({
            "id": a.id, "title": a.title, "submissions": len(asubs), "students": len(members),
            "completion_rate": round(100 * len(asubs) / len(members), 1) if members else 0,
            "average_score": round(sum(s.score for s in asubs) / len(asubs), 1) if asubs else None,
            "question_accuracy": [{"index": i, "question": (a.questions_json[i].get("question", "")[:120]),
                                   "accuracy": round(100 * c / len(asubs), 1) if asubs else None}
                                  for i, c in enumerate(q_correct)],
        })
    scores = [s.score for s in subs]
    return {
        "classroom_id": classroom_id, "student_count": len(members), "assignment_count": len(assignments),
        "submission_count": len(subs),
        "average_score": round(sum(scores) / len(scores), 1) if scores else None,
        "score_distribution": [sum(1 for x in scores if lo <= x < hi) for lo, hi in
                               ((0, 50), (50, 70), (70, 85), (85, 101))],
        "students": students, "assignments": per_assignment,
        "topics": [{"topic": t, "accuracy": round(100 * c / n, 1), "answers": n} for t, (c, n) in
                   sorted(topic_stats.items(), key=lambda kv: kv[1][0] / max(kv[1][1], 1))],
        "common_misconceptions": [{"tag": t, "count": c} for t, c in mis_counter.most_common(8)],
    }
