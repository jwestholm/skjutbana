"""Selftest: automation/dart_real_eval on a synthetic log + audit (board move, manual correction, hole matching)."""
import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from automation import dart_real_eval as E  # noqa: E402

PPM = (0.9, 1.1)


def gxy(board, x_mm, y_mm):
    return [board[0] + x_mm * PPM[0], board[1] + y_mm * PPM[1]]


def main():
    tmp = Path(tempfile.mkdtemp())
    b1, b2 = (300.0, 280.0), (320.0, 270.0)
    lines = [
        "[DART] start " + json.dumps(dict(board_c=list(b1), ppm=list(PPM), options={}, players=1)),
        # auto T20 (x 0, y -103), measured 0.3 mm off
        "[DART] auto " + json.dumps(dict(shot_id=1, peak_ts=100.0, xy_mm=[0.3, -103.0], dart="T20")),
        "[DART] move " + json.dumps(dict(board_c=list(b2))),
        # uncertain best estimate 25 at 10 mm right of the NEW centre; the operator corrected it to Bull (K)
        "[DART] uncertain " + json.dumps(dict(shot_id=2, peak_ts=110.0, xy_mm=[10.0, 0.0], dart="25")),
        "[DART] manual " + json.dumps(dict(dart="Bull", rec=dict(shot_id=2, peak_ts=110.0))),
        # auto 20 but its hole is not on the audit (hole in hole) -> no truth
        "[DART] auto " + json.dumps(dict(shot_id=3, peak_ts=120.0, xy_mm=[0.0, -60.0], dart="20")),
    ]
    logs = tmp / "logs"
    logs.mkdir()
    (logs / "s.log").write_text("\n".join(lines) + "\n")
    aud = tmp / "audits" / "20261127" / "130000_round_end"
    aud.mkdir(parents=True)
    holes = [dict(game_xy=gxy(b1, 0.0, -103.0)), dict(game_xy=gxy(b2, 3.0, 0.0))]
    (aud / "audit.json").write_text(json.dumps(dict(frame_ts=[200.0], holes=holes)))
    rep = E.main(["--audits", str(aud), "--logs", str(logs)])
    d = {x["shot"]: x for x in rep["rounds"][0]["darts"]}
    assert d[1]["verdict"] == "correct" and d[1]["truth"] == "T20" and abs(d[1]["err_mm"] - 0.3) < 0.01, d[1]
    assert d[2]["decided"] == "Bull" and d[2]["truth"] == "Bull" and d[2]["verdict"] == "correct", d[2]
    assert d[3]["verdict"] == "no_truth", d[3]
    s = rep["summary"]
    assert s["auto"] == 2 and s["auto_wrong"] == 0 and s["correct"] == 2 and s["no_truth"] == 1, s
    print("dart_real_eval_selftest: 3 checks passed")


if __name__ == "__main__":
    main()
