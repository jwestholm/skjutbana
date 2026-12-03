"""Nightly that measures what matters (replaces the synthetic bench nightly, Jimmy 2026-11-26).

    python3 -m automation.nightly_real            # full run (cron)
    python3 -m automation.nightly_real --quick    # reuse cached real-shot measurements (fast check of the pipeline)

1. selftests  - every engine/measurement selftest suite (pass/fail per suite)
2. real       - replay of every board-verified REAL session on the CURRENT code (automation.loss_taxonomy, fresh
                extraction): correct / wrong object / coordinate error / false on verified misses; REGRESSION if
                correct drops versus the previous night or any wrong/false appears
3. model      - REAL-only logistic, session-held calibration and LOSO, SHADOW registry; never installs live
4. rounds     - every new board audit (round_end / after / manual) with a covering source recording gets automatic
                per-shot truth (automation/audit_truth.py), written into this night's directory (never into the session)
New rounds are labelled before replay/model so this night includes them.
Output: /data/skjutbana/nightly_real/<night>/, LATEST.md, history.jsonl.  Small disk footprint (no synthetic matrices).
Refuses to start while the game (main.py) runs.  Never deletes data.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("SKJUTBANA_NIGHTLY_REAL_ROOT", "/data/skjutbana/nightly_real"))
AUDITS = Path("/data/skjutbana/board_audits")
SESSIONS = Path("/data/skjutbana/source_sessions")
SESSION_LOGS = Path("/data/skjutbana/real_session_logs")
REAL_ROUNDS = Path("/data/skjutbana/evaluation_runs/real_rounds")
CACHE = Path("/data/skjutbana/evaluation_runs/loss_taxonomy_20261125_01")
SELFTESTS = """board_audit calibration_refine lens_model display_guard display_brightness render_motion zone_consensus rescue_shadow illum_assist dart_rules dart_game dart_combo dart_real_eval hit_freeze onset_core
real_fusion dense_feature dense_feature_fusion audit_truth loss_taxonomy shot_dense_hit object_physical_query object_readiness h15_dense dense_real precision_flash
f2_flash_gate object_glow colorsafe object_highlight render_change_mask physical_render_history snowmen_charter
menu_scroll light_targets object_dense_pair shot_critical_reliability bench_fidelity v240 v241 v242 v243 v244 v250
v251 v252 v253""".split()
ENV = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")


def _game_running() -> bool:
    for p in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            if any(Path(a.decode(errors="replace")).name == "main.py" for a in p.read_bytes().split(b"\0")):
                return True
        except OSError:
            pass
    return False


def _app_idle() -> tuple[bool, str]:
    """(True, '') when the running app is in the menu (no game) and no shot for 10 min; unreachable = not idle."""
    try:
        from src.engine.communication.tcp_network_handler import send_command
        st = (send_command("appStatus", {}) or {}).get("data") or {}
    except Exception as exc:
        return False, f"app not answering ({type(exc).__name__})"
    if st.get("game_active"):
        return False, f"game {st.get('game')} active"
    ssh = st.get("seconds_since_shot")
    if ssh is not None and ssh < 600:
        return False, f"shot {ssh:.0f} s ago"
    return True, ""


def _run(cmd, log: Path, timeout: int) -> int:
    with log.open("w") as f:
        try:
            return subprocess.run(cmd, cwd=REPO, env=ENV, stdout=f, stderr=subprocess.STDOUT, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            f.write(f"\nTIMEOUT after {timeout} s\n")
            return 124


def stage_selftests(night: Path) -> dict:
    out = {}
    for name in SELFTESTS:
        mod = f"automation.{name}_selftest"
        if not (REPO / "automation" / f"{name}_selftest.py").exists():
            out[name] = "missing"
            continue
        # dart_combo plays 144 full setups (~13-40 min under nice/ionice; "skjut igen" darts make games longer)
        code = _run([sys.executable, "-m", mod], night / "logs" / f"selftest_{name}.log",
                    3600 if name == "dart_combo" else 900)
        out[name] = "pass" if code == 0 else f"FAIL({code})"
    return out


def stage_real(night: Path, quick: bool, previous: dict | None) -> dict:
    out_dir = night / "loss_taxonomy"
    cmd = [sys.executable, "-m", "automation.loss_taxonomy", "--output", str(out_dir)]
    if quick and CACHE.exists():
        cmd += ["--reuse", str(CACHE)]
    code = _run(cmd, night / "logs" / "loss_taxonomy.log", 5400)
    if code != 0:
        return dict(status=f"ERROR({code})")
    _run([sys.executable, "-m", "automation.loss_taxonomy_report", str(out_dir)], night / "logs" / "loss_report.log", 900)
    try:
        report = json.loads((out_dir / "report.json").read_text())
    except Exception as exc:
        return dict(status=f"ERROR(report: {type(exc).__name__})")
    totals = {}
    for row in report if isinstance(report, list) else report.get("sessions", []):
        for arm, counts in (row.get("counts") or {}).items():
            t = totals.setdefault(arm, {})
            for k, v in counts.items():
                t[k] = t.get(k, 0) + int(v)
    from automation.loss_taxonomy import LIVE_ARM   # the live gate's arm (cached replays only have 0.15/0.1)
    live = totals.get(LIVE_ARM) or totals.get("0.1") or totals.get("0.10") or {}
    res = dict(status="OK", live=live, totals=totals, sessions=len(report) if isinstance(report, list) else None)
    if live.get("wrong_object", 0) or live.get("false", 0):
        res["status"] = "REGRESSION: wrong/false award on real shots"
    prev = ((previous or {}).get("real") or {}).get("live") or {}
    if prev and live.get("correct", 0) < prev.get("correct", 0):
        res["status"] = f"REGRESSION: correct {prev.get('correct')} -> {live.get('correct')}"
    return res


def _covering_session(t: float) -> Path | None:
    best = None
    for s in SESSIONS.glob("*/session.json"):
        try:
            start = float(json.loads(s.read_text())["created_wall"])
            end_file = s.parent / "session_end.json"
            end = float(json.loads(end_file.read_text())["stopped_wall"]) if end_file.exists() else time.time()
        except Exception:
            continue
        if start <= t <= end and (best is None or start > best[0]):
            best = (start, s.parent)
    return None if best is None else best[1]


def _session_log(session: Path) -> Path | None:
    """The start_real_session.sh log that recorded this session (engine decisions with scanner shot ids)."""
    for log in sorted(SESSION_LOGS.glob("*.log"), reverse=True):
        try:
            if f"recording to {session}" in log.read_text(errors="replace"):
                return log
        except OSError:
            pass
    return None


def stage_rounds(night: Path) -> dict:
    state_file = ROOT / "processed_audits.json"
    done = set(json.loads(state_file.read_text())) if state_file.exists() else set()
    out = {}
    for audit in sorted(AUDITS.glob("*/*/audit.json")):
        d = audit.parent
        if str(d) in done or not any(k in d.name for k in ("round_end", "after", "manual")):
            continue
        try:
            a = json.loads(audit.read_text())
        except Exception:
            continue
        if a.get("summary", {}).get("baseline") or not a.get("frame_ts"):
            done.add(str(d)); continue
        session = _covering_session(min(a["frame_ts"]))
        if session is None:
            out[d.name] = "no covering source recording"
            done.add(str(d)); continue
        target = night / "audit_truth" / f"{d.parent.name}_{d.name}.jsonl"
        target.parent.mkdir(exist_ok=True)
        log = _session_log(session)
        cmd = [sys.executable, "automation/audit_truth.py", str(session), str(d), "--out", str(target)]
        if log is not None:
            cmd += ["--shot-log", str(log)]
        code = _run(cmd, night / "logs" / f"audit_truth_{d.name}.log", 1800)
        projected = log is not None and "[TEST-SHOT]" in log.read_text(errors="replace")
        if projected:
            out[d.name] = dict(session=session.name, skipped="projected test shots in this session - never real truth")
            done.add(str(d)); continue
        if code == 0 and log is not None and target.exists():
            # becomes part of the real-shot replay set (automation/loss_taxonomy discovers real_rounds/)
            dest = REAL_ROUNDS / session.name
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(log, dest / "app.log")
            shutil.copy2(target, dest / f"audit_truth_{d.parent.name}_{d.name}.jsonl")
        summary = None
        try:
            summary = json.loads((night / "logs" / f"audit_truth_{d.name}.log").read_text().strip().splitlines()[-1])
        except Exception:
            pass
        out[d.name] = dict(session=session.name, exit=code, summary=summary)
        done.add(str(d))
    state_file.write_text(json.dumps(sorted(done), indent=1))
    return out


def stage_dart(night: Path) -> dict:
    """Real-shot dart scoreboard: every dart decision vs the board-audit holes of its round."""
    out = night / "dart_real.json"
    code = _run([sys.executable, "-m", "automation.dart_real_eval", "--out", str(out)], night / "logs" / "dart_real.log", 900)
    if code != 0 or not out.exists():
        return dict(status=f"ERROR({code})")
    summ = json.loads(out.read_text())["summary"]
    status = "OK" if not summ.get("auto_wrong") else "REGRESSION: wrong automatic dart score on real shots"
    return dict(status=status, **summ)


def stage_model(night: Path) -> dict:
    from automation.real_fusion import run
    return run(night / "model")


def report_md(s: dict) -> str:
    st = s.get("selftests") or {}
    fails = [k for k, v in st.items() if v != "pass"]
    real = s.get("real") or {}
    live = real.get("live") or {}
    lines = [f"# Nightly real {s['night']}", "", f"Status: {s['status']}", "",
             f"## Selftests: {len(st) - len(fails)}/{len(st)} pass" + (f" - FAILING: {', '.join(fails)}" if fails else ""),
             "", f"## Real board-verified shots (current code, live MIN_CORE): {real.get('status')}",
             f"correct {live.get('correct')} / wrong object {live.get('wrong_object')} / coordinate error "
             f"{live.get('coordinate_error')} / false {live.get('false')} / uncertain {live.get('uncertain')} "
             f"/ unknown {live.get('unknown')}", "", "## New rounds with automatic truth"]
    for k, v in (s.get("rounds") or {}).items():
        lines.append(f"- {k}: {v}")
    if not s.get("rounds"):
        lines.append("- none")
    dart = s.get("dart") or {}
    if dart:
        em = dart.get("err_mm") or {}
        lines += ["", f"## Dart on real shots (board-audit truth): {dart.get('status')}",
                  f"darts {dart.get('darts')} / correct {dart.get('correct')} / WRONG {dart.get('wrong')} / no truth "
                  f"{dart.get('no_truth')} / undecided {dart.get('undecided')}",
                  f"automatic: {dart.get('auto')} ({dart.get('auto_wrong')} wrong) / marked '?': {dart.get('uncertain')} "
                  f"({dart.get('uncertain_wrong')} wrong)",
                  f"XY error vs audit hole (mm): median {em.get('median')} p90 {em.get('p90')} max {em.get('max')} (n={em.get('n')})"]
    model = s.get("model") or {}
    lines += ["", "## REAL fusion (SHADOW only)",
              f"recommend_live={str(model.get('recommend_live', False)).lower()}",
              "; ".join(model.get("reasons", ["model stage unavailable"])),
              f"Report: {model.get('registry', 'unavailable')}"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="reuse cached real-shot measurements")
    ap.add_argument("--skip-selftests", action="store_true")
    a = ap.parse_args(argv)
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        night = ROOT / dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")
        (night / "logs").mkdir(parents=True)
        s = dict(night=night.name, status="RUNNING", started=time.time())
        hist = ROOT / "history.jsonl"
        previous = None
        if hist.exists():
            for line in hist.read_text().splitlines():
                try:
                    r = json.loads(line)
                    if (r.get("real") or {}).get("status", "").startswith(("OK", "REGRESSION")):
                        previous = r
                except Exception:
                    pass
        try:
            if _game_running():
                # Jimmy 2026-11-27: the app may be left on overnight - run anyway when it is idle in the menu
                # (no game, no shot for 10 min); otherwise wait up to 2 h, then skip the night.
                waited = 0
                while True:
                    ok, why = _app_idle()
                    if ok:
                        s["app"] = "running, idle in menu"
                        break
                    if waited >= 7200:
                        raise RuntimeError("Game in use: " + why)
                    time.sleep(300)
                    waited += 300
            if shutil.disk_usage(ROOT).free < 3e9:
                raise RuntimeError("less than 3 GB free on /data")
            if not a.skip_selftests:
                s["selftests"] = stage_selftests(night)
            s["rounds"] = stage_rounds(night)
            s["real"] = stage_real(night, a.quick, previous)
            s["dart"] = stage_dart(night)
            s["model"] = stage_model(night)
            bad = [k for k, v in (s.get("selftests") or {}).items() if v != "pass"]
            s["status"] = ("ATTENTION" if bad or not str(s["real"].get("status", "")).startswith("OK")
                           or not str((s.get("dart") or {}).get("status", "OK")).startswith("OK") else "OK")
        except Exception as exc:
            s["status"] = f"ERROR: {exc}"
        s["finished"] = time.time()
        (night / "summary.json").write_text(json.dumps(s, indent=1, default=str))
        (ROOT / "LATEST.md").write_text(report_md(s))
        with hist.open("a") as f:
            f.write(json.dumps(s, default=str) + "\n")
        print(report_md(s))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
