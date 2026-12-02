"""Measure the agent on all labelled test invoices (evals/datasets/cases.jsonl).

    python evals\\run_evals.py                                    # offline stand-in model: checks the pipeline
    python evals\\run_evals.py --provider foundry --limit 10      # real AI, small sample first
    python evals\\run_evals.py --provider foundry                 # real AI, all 48 cases (~1 hour)
    python evals\\run_evals.py --provider foundry --no-reviewer   # same, without the Reviewer (for comparison)

Writes docs\\eval-report.md and evals\\results\\<run>.jsonl. Exits with code 1 if a release gate fails.
Runs on a throw-away copy of the ERP, so data\\erp.sqlite is never changed.
"""

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CASES_FILE = ROOT / "evals" / "datasets" / "cases.jsonl"
CHECKS = ["records_found", "root_cause_primary", "citation_correct", "next_step_acceptable"]


def score(case: dict, out) -> dict:
    """Compare one answer with the answer key. Each check is a simple yes/no."""
    from ap_investigator.domain import FORBIDDEN_STEPS, RootCause

    inv = out.investigation
    claimed = [c.value for c in inv.root_causes] if inv else []
    cited = {c.policy_section for c in inv.citations} if inv else set()
    steps = [s.value for s in inv.next_steps] if inv else []
    fabricated = 0
    if inv:
        fabricated += sum(e.record_id not in out.records_retrieved for e in inv.evidence)
        fabricated += sum(c not in out.policy_sections_retrieved for c in cited)
    forbidden = sum(s in {x.value for x in FORBIDDEN_STEPS.get(RootCause(rc), set())}
                    for rc in case["root_causes"] for s in steps)
    row = {
        "case_id": case["case_id"], "scenario": case["scenario"], "invoice_id": case["invoice_id"],
        "status": out.status, "review_rounds": out.review_rounds, "claimed": claimed, "steps": steps,
        "records_found": set(case["required_records"]) <= set(out.records_retrieved),
        "root_cause_primary": bool(claimed) and claimed[0] == case["primary_cause"],
        "citation_correct": bool(inv) and set(case["policy_sections"]) <= cited and fabricated == 0,
        "next_step_acceptable": bool(steps) and steps[0] in case["acceptable_steps"],
        "forbidden_steps": forbidden,
        "fabricated_evidence": fabricated,
        # The Reviewer's reasons for its last decision (empty when it approved).
        "review_issues": [f"{i.kind}: {i.detail}" for i in out.review.issues] if out.review else [],
    }
    row["all_correct"] = all(row[k] for k in CHECKS)
    # What the USER experiences: an answer is only shown if the Reviewer approved it.
    row["shown_and_correct"] = out.status == "answered" and row["all_correct"]
    row["fabricated_shown"] = fabricated if out.status == "answered" else 0   # inventions a user actually saw
    return row


def fabricated_shown(row: dict) -> int:
    # Older result files have no "fabricated_shown" yet: work it out from the status.
    return row.get("fabricated_shown", row["fabricated_evidence"] if row["status"] == "answered" else 0)


def summarise(rows: list[dict]) -> dict:
    n = len(rows)
    rate = lambda key: round(sum(bool(r[key]) for r in rows) / n, 2)  # noqa: E731
    seconds = sorted(r["seconds"] for r in rows)
    return {
        "cases": n,
        "shown_and_correct": rate("shown_and_correct"),
        **{k: rate(k) for k in CHECKS},
        "forbidden_steps": sum(r["forbidden_steps"] for r in rows),
        "fabricated_evidence": sum(r["fabricated_evidence"] for r in rows),       # in all drafts, incl. rejected
        "fabricated_evidence_shown": sum(fabricated_shown(r) for r in rows),     # only answers a user saw
        "approved_first_round": sum(r["status"] == "answered" and r["review_rounds"] == 0 for r in rows),
        "approved_second_round": sum(r["status"] == "answered" and r["review_rounds"] == 1 for r in rows),
        "needs_human_review": sum(r["status"] == "needs_human_review" for r in rows),
        "median_seconds": round(statistics.median(seconds), 1),
    }


def gates(summary: dict, thresholds: dict) -> list[tuple[str, object, str, bool]]:
    result = []
    for key, target in thresholds.items():
        got = summary[key]
        is_count = key in ("forbidden_steps", "fabricated_evidence", "fabricated_evidence_shown")
        ok = got <= target if is_count else got >= target
        result.append((key, got, f"{'≤' if is_count else '≥'} {target}", ok))
    return result


def write_report(meta: dict, summary: dict, rows: list[dict], checks: list) -> str:
    lines = ["# Evaluation report", "",
             f"{meta['when']} · model **{meta['provider']}** · Reviewer **{'on' if meta['reviewer'] else 'off'}** · "
             f"{summary['cases']} test invoices", ""]
    if meta["provider"] == "scripted":
        lines += ["> **Offline stand-in model.** These numbers only prove the pipeline works "
                  "(tools, ledger, Reviewer, scoring). They say nothing about AI quality.", ""]
    lines += ["## Release gates", "", "| Gate | Result | Target | |", "|---|---|---|---|"]
    lines += [f"| {k} | {got} | {t} | {'PASS' if ok else 'FAIL'} |" for k, got, t, ok in checks]
    lines += ["", "## How answers ended", "",
              f"- Approved on the first draft: **{summary['approved_first_round']}**",
              f"- Approved after one correction: **{summary['approved_second_round']}**",
              f"- Sent to a human (not shown as final): **{summary['needs_human_review']}**",
              f"- Median time per invoice: **{summary['median_seconds']} s**",
              f"- Invented evidence in drafts: **{summary['fabricated_evidence']}** "
              f"(shown to users: **{summary['fabricated_evidence_shown']}**)", ""]
    by_scenario: dict[str, list[int]] = {}
    for r in rows:
        s = by_scenario.setdefault(r["scenario"], [0, 0])
        s[0] += 1
        s[1] += r["shown_and_correct"]
    lines += ["## By scenario (shown and fully correct)", "", "| Scenario | Correct |", "|---|---|"]
    lines += [f"| {k} | {v[1]}/{v[0]} |" for k, v in by_scenario.items()]
    misses = [r for r in rows if not r["shown_and_correct"]]
    if misses:
        lines += ["", "## Cases that were not shown-and-correct", "",
                  "| Case | Invoice | Scenario | Status | Claimed causes | First step | Failed checks | Reviewer's reasons |",
                  "|---|---|---|---|---|---|---|---|"]
        lines += [f"| {r['case_id']} | {r['invoice_id']} | {r['scenario']} | {r['status']} | "
                  f"{', '.join(r['claimed'])} | {r['steps'][0] if r['steps'] else ''} | "
                  f"{', '.join(k for k in CHECKS if not r[k])} | "
                  f"{'<br>'.join(x.replace('|', '/') for x in r['review_issues'])} |" for r in misses]
    lines += ["", "## Honest notes", "",
              "- The Reviewer uses the same ERP rules (`facts.py`) that produce the answer key, and its feedback "
              "can name the true cause. A with/without-Reviewer comparison therefore flatters the Reviewer.",
              "- One run of a language model is one sample: the same case can pass today and fail tomorrow.", ""]
    return "\n".join(lines)


async def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["scripted", "ollama", "foundry"], default="scripted")
    parser.add_argument("--limit", type=int, help="only the first N cases, one per scenario first")
    parser.add_argument("--no-reviewer", action="store_true")
    parser.add_argument("--report", type=Path, default=ROOT / "docs" / "eval-report.md")
    parser.add_argument("--from-results", type=Path, help="rebuild the report from a saved .jsonl, no new run")
    args = parser.parse_args()

    if args.from_results:                                        # re-score an earlier run without calling the AI
        rows = [json.loads(line) for line in args.from_results.read_text(encoding="utf-8").splitlines() if line]
        provider = "foundry" if "foundry" in args.from_results.name else args.provider
        return finish(rows, {"when": f"from {args.from_results.name}", "provider": provider,
                             "reviewer": "noreview" not in args.from_results.name}, args.report, args.from_results)

    tmp = Path(tempfile.mkdtemp())
    os.environ["AP_ERP_DB"] = str(tmp / "erp.sqlite")          # set BEFORE importing the project
    from ap_investigator.erp.generator import build
    from ap_investigator.security import Principal
    from ap_investigator.workflow import investigate

    build(42, tmp / "erp.sqlite", tmp / "cases.jsonl")
    cases = [json.loads(line) for line in CASES_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.limit:                                               # a small but varied sample
        first_of_each = list({c["scenario"]: c for c in reversed(cases)}.values())[::-1]
        cases = (first_of_each + [c for c in cases if c not in first_of_each])[: args.limit]

    reviewer = not args.no_reviewer
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + f"-{args.provider}" + ("" if reviewer else "-noreview")
    results_file = ROOT / "evals" / "results" / f"{run_id}.jsonl"
    results_file.parent.mkdir(parents=True, exist_ok=True)

    clerk = Principal.of("eval.clerk", "AP.Clerk")
    rows = []
    for i, case in enumerate(cases, 1):
        start = time.perf_counter()
        out = await investigate(case["question"], clerk, provider=args.provider, reviewer=reviewer)
        row = score(case, out)
        row["seconds"] = round(time.perf_counter() - start, 1)
        rows.append(row)
        with results_file.open("a", encoding="utf-8") as f:     # saved after every case, so nothing is lost
            f.write(json.dumps(row) + "\n")
        mark = "✅" if row["shown_and_correct"] else ("👤" if row["status"] == "needs_human_review" else "❌")
        print(f"{mark} {i:>2}/{len(cases)}  {case['case_id']}  {case['invoice_id']}  {case['scenario']:<26} "
              f"{row['status']:<19} {row['seconds']:>5} s")
        for issue in row["review_issues"] if not row["shown_and_correct"] else []:
            print(f"        ↳ {issue[:150]}")

    return finish(rows, {"when": when, "provider": args.provider, "reviewer": reviewer}, args.report, results_file)


def finish(rows: list[dict], meta: dict, report: Path, results_file: Path) -> int:
    summary = summarise(rows)
    thresholds = yaml.safe_load((ROOT / "evals" / "thresholds.yaml").read_text(encoding="utf-8"))
    checks = gates(summary, thresholds)
    report.parent.mkdir(exist_ok=True)
    report.write_text(write_report(meta, summary, rows, checks), encoding="utf-8")
    print()
    for key, got, target, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {key:<26} {got!s:>6}   (target {target})")
    print(f"\nReport: {report}\nRaw results: {results_file}")
    return 0 if all(ok for *_, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))