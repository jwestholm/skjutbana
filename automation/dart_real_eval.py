"""Real-shot dart evaluation: every dart decision ([DART] lines in a session log) against the new holes of the
board audit (white board photo) of the same round.  Read-only; truth = the audit hole nearest the dart's measured
position (independent white-light measurement), its field computed with the board position at that dart.

usage: python3 -m automation.dart_real_eval [--audits DIR ...] [--logs DIR] [--out report.json]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "content" / "games"))
from dart import rules as R  # noqa: E402

AUDITS = Path("/data/skjutbana/board_audits")
LOGS = Path("/data/skjutbana/real_session_logs")
MATCH_PX = 8.0          # a dart's measured XY and its audit hole (game px); pellet ~4.5 mm = ~4-5 px
DECISIONS = ("auto", "uncertain", "auto_miss", "unknown", "manual")


def parse_log(path: Path):
    """Sequential [DART] events with the board centre / scale in force at each one."""
    out, board, ppm = [], None, None
    for line in path.read_text(errors="replace").splitlines():
        if not line.startswith("[DART] "):
            continue
        try:
            tag, js = line.split(" ", 2)[1:]
            d = json.loads(js)
        except Exception:
            continue
        if tag == "start":
            board, ppm = tuple(d["board_c"]), tuple(d["ppm"])
            out.append(dict(tag="start", board=board, ppm=ppm, options=d.get("options"), players=d.get("players")))
        elif tag == "move":
            board = tuple(d["board_c"])
        elif tag in DECISIONS and board is not None:
            if tag == "manual":                    # a correction: belongs to the shot in its rec
                rec = d.get("rec") or {}
                d = dict(d, shot_id=rec.get("shot_id"), peak_ts=rec.get("peak_ts"))
            out.append(dict(tag=tag, board=board, ppm=ppm, **d))
    return out


def measured_game_xy(ev):
    if ev.get("xy_mm") and ev.get("board") and ev.get("ppm"):
        return (ev["board"][0] + ev["xy_mm"][0] * ev["ppm"][0], ev["board"][1] + ev["xy_mm"][1] * ev["ppm"][1])
    if ev.get("dense_xy"):
        return tuple(ev["dense_xy"])
    return None


def evaluate_round(audit: dict, events: list) -> dict:
    holes = [dict(xy=tuple(h["game_xy"]), used=False) for h in audit.get("holes") or [] if h.get("game_xy")]
    t1 = min(audit.get("frame_ts") or [0])
    rows = []
    for ev in events:
        if ev["tag"] == "start" or not ev.get("peak_ts") or ev["peak_ts"] > t1:
            continue
        rows.append(ev)
    # a manual correction (K / dialog) replaces the decision of the same shot
    final = {}
    for ev in rows:
        key = ev.get("shot_id") or (ev.get("rec") or {}).get("shot_id") or ev.get("peak_ts")
        if ev["tag"] == "manual":
            if key in final:
                final[key]["manual"] = ev.get("dart")
            continue
        final[key] = dict(ev)
    out = []
    for key, ev in final.items():
        g = measured_game_xy(ev)
        decided = ev.get("manual") or ev.get("dart")
        truth, err_mm, hole = None, None, None
        if g is not None:
            cand = [h for h in holes if not h["used"] and math.dist(h["xy"], g) <= MATCH_PX]
            if cand:
                hole = min(cand, key=lambda h: math.dist(h["xy"], g))
                hole["used"] = True
                b, p = ev["board"], ev["ppm"]
                mm = ((hole["xy"][0] - b[0]) / p[0], (hole["xy"][1] - b[1]) / p[1])
                c = R.classify(*mm)
                truth = c.dart.label
                err_mm = round(math.hypot((g[0] - hole["xy"][0]) / p[0], (g[1] - hole["xy"][1]) / p[1]), 2)
        out.append(dict(shot=key, tag=ev["tag"], decided=decided, truth=truth, err_mm=err_mm,
                        margin_mm=None if truth is None else round(R.classify(*((hole["xy"][0] - ev["board"][0]) / ev["ppm"][0], (hole["xy"][1] - ev["board"][1]) / ev["ppm"][1])).margin_mm, 2),
                        verdict=("undecided" if decided is None else
                                 "no_truth" if truth is None else ("correct" if truth == decided else "WRONG"))))
    leftover = [h["xy"] for h in holes if not h["used"]]
    return dict(darts=out, unmatched_holes=leftover)


def dart_rounds(audit_dirs, logs_dir: Path):
    """(audit, events) for every round_end audit whose time window contains [DART] decisions."""
    logs = sorted(logs_dir.glob("*.log"))
    parsed = {lg: parse_log(lg) for lg in logs}
    for d in audit_dirs:
        try:
            a = json.loads((d / "audit.json").read_text())
        except Exception:
            continue
        if "round_end" not in d.name or not a.get("frame_ts"):
            continue
        t1 = min(a["frame_ts"])
        prev = d.parent / Path(a.get("previous") or "x").parent.name if a.get("previous") else None
        t0 = 0.0
        try:
            if prev is not None:
                t0 = min(json.loads((prev / "audit.json").read_text())["frame_ts"])
        except Exception:
            pass
        for lg, evs in parsed.items():
            sel = [e for e in evs if e["tag"] == "start" or (e.get("peak_ts") and t0 <= e["peak_ts"] <= t1)]
            dec = [e for e in sel if e["tag"] != "start"]
            if dec:
                # keep the start/move context: events of this log up to t1
                ctx = [e for e in evs if e["tag"] == "start" or (e.get("peak_ts") and t0 <= e["peak_ts"] <= t1)]
                yield d, a, ctx, lg
                break


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--audits", nargs="*", type=Path)
    ap.add_argument("--logs", type=Path, default=LOGS)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    dirs = a.audits or sorted(p.parent for p in AUDITS.glob("*/*/audit.json"))
    rounds, tot = [], dict(darts=0, correct=0, wrong=0, no_truth=0, undecided=0, auto=0, auto_wrong=0, uncertain=0,
                           uncertain_wrong=0, misses=0)
    errs = []
    for d, audit, events, lg in dart_rounds(dirs, a.logs):
        r = evaluate_round(audit, events)
        r.update(audit=str(d), log=lg.name)
        rounds.append(r)
        for x in r["darts"]:
            tot["darts"] += 1
            tot[{"correct": "correct", "WRONG": "wrong", "no_truth": "no_truth", "undecided": "undecided"}[x["verdict"]]] += 1
            if x["tag"] == "auto":
                tot["auto"] += 1
                tot["auto_wrong"] += x["verdict"] == "WRONG"
            elif x["tag"] in ("uncertain", "auto_miss"):
                tot["uncertain"] += 1
                tot["uncertain_wrong"] += x["verdict"] == "WRONG"
            if x["err_mm"] is not None:
                errs.append(x["err_mm"])
    if errs:
        e = sorted(errs)
        tot["err_mm"] = dict(n=len(e), median=e[len(e) // 2], p90=e[int(0.9 * (len(e) - 1))], max=e[-1])
    rep = dict(summary=tot, rounds=rounds)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(rep, indent=1))
    print(json.dumps(tot))
    return rep


if __name__ == "__main__":
    main()
