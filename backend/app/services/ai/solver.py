"""/ai/solve (spec §8): problems that need computation.

1. Deterministic router (nlp → engine) — no model needed, always tried first.
2. If the router finds nothing and a private model is configured, the model plans
   tool calls (at most MAX_ROUNDS rounds).  Every call is executed by tools.execute;
   the model only sees tool results and may never state a number that no tool produced.
3. Otherwise a structured "cannot compute" answer — never a guessed number.
"""
import json
import logging
import re

from app.services.ai import nlp, tools, tutor
from app.services.ai.providers import ProviderError, get_provider, parse_json

log = logging.getLogger("chemvision.ai")
MAX_ROUNDS = 3

PLANNER = """You are the planning component of a chemistry tutor. You NEVER calculate yourself.
Reply ONLY with JSON: {{"tool_calls": [{{"tool": name, "arguments": {{...}}}}], "final": null}}
or, when the tool results already answer the problem, {{"tool_calls": [], "final": {{"answer": short answer in {lang},
"steps": [step strings in {lang}], "result_from_tool": tool name}}}}.
Every number in "final" must be copied from a tool result. If no tool fits, return
{{"tool_calls": [], "final": {{"answer": "", "unsupported": true}}}}.
Tools: {tools}"""

_NUM = re.compile(r"-?\d+(?:\.\d+)?(?:e[+-]?\d+)?", re.I)


def _numbers_in(obj) -> set[str]:
    return set(_NUM.findall(json.dumps(obj, ensure_ascii=False)))


def _ungrounded_numbers(final: dict, trace: list[dict], problem: str) -> list[str]:
    allowed = _numbers_in([t.get("result") for t in trace]) | set(_NUM.findall(problem))
    allowed |= {str(int(float(x))) for x in allowed if re.fullmatch(r"-?\d+\.0+", x)}
    # small integers (coefficients, step numbers) are allowed; any other number must come from a tool or the problem
    return [n for n in _NUM.findall(final.get("answer", "") or "")
            if n not in allowed and not (n.isdigit() and int(n) <= 20)]


def solve(problem: str, language: str = "en", level: str = "high_school") -> dict:
    text = nlp.normalize(problem)
    a = nlp.analyze(text, language)
    calc = tutor.run_engine(a, text)
    if calc and calc.get("calculation_type") != "error":
        res = tutor.answer(problem, language, level, force_offline=True)
        return {"status": "solved", "router": "deterministic", "answer": res["answer"],
                "result": calc.get("result") or {"display": calc.get("balanced_equation")},
                "calculation": calc, "tool_calls": res["tool_calls"], "rounds": 0}
    provider = get_provider()
    if provider is None:
        err = (calc or {}).get("error")
        return {"status": "unsupported", "router": "deterministic", "answer": None, "result": None,
                "error": err or {"code": "not_recognised",
                                 "message": "The problem could not be mapped to a verified calculation."},
                "tool_calls": tools.trace_from_calc(calc), "rounds": 0}
    system = PLANNER.format(lang=language, tools=json.dumps(
        [{"name": s["function"]["name"], "description": s["function"]["description"],
          "parameters": s["function"]["parameters"].get("properties")} for s in tools.tool_specs()],
        ensure_ascii=False))
    msgs = [{"role": "user", "content": f"PROBLEM:\n{problem}"}]
    trace: list[dict] = []
    for rnd in range(1, MAX_ROUNDS + 1):
        try:
            out = parse_json(provider.complete_json(system, msgs).text)
        except ProviderError as e:
            log.error("tool planner failed: %s", e)
            break
        except ValueError:
            msgs.append({"role": "user", "content": "Reply with valid JSON only."})
            continue
        calls = (out.get("tool_calls") or [])[:4]
        final = out.get("final")
        if calls:
            results = [tools.execute(c) for c in calls]
            trace += [{**r, "round": rnd, "router": "llm_planner"} for r in results]
            msgs += [{"role": "assistant", "content": json.dumps(out, ensure_ascii=False)},
                     {"role": "user", "content": "TOOL RESULTS:\n" + json.dumps(results, ensure_ascii=False)[:6000]}]
            continue
        if final and not final.get("unsupported") and any(t["ok"] for t in trace):
            bad = _ungrounded_numbers(final, trace, problem)
            if bad:
                return {"status": "rejected", "router": "llm_planner", "answer": None, "result": None,
                        "error": {"code": "ungrounded_numbers", "message": f"model stated numbers no tool produced: {bad}"},
                        "tool_calls": trace, "rounds": rnd}
            ok = [t for t in trace if t["ok"]]
            return {"status": "solved", "router": "llm_planner", "answer": final.get("answer"),
                    "steps": final.get("steps") or [], "result": ok[-1]["result"].get("result"),
                    "tool_calls": trace, "rounds": rnd}
        break
    return {"status": "unsupported", "router": "llm_planner", "answer": None, "result": None,
            "error": {"code": "no_verified_result", "message": "No tool produced a verified result."},
            "tool_calls": trace, "rounds": min(len(msgs) // 2, MAX_ROUNDS)}
