"""Time a real construction replay without display, audio or presentation."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from omega_omarchy.physics import InputState
from omega_omarchy.rehearsal import Rehearsal, state_digest
from omega_omarchy.reachability import _ROUTE_CACHE


def measure(payload):
    session = Rehearsal(payload)
    metrics = {}
    while (inp := session.input(InputState())) is not None:
        sim, category = session.sim, session.sim.scene
        if category == "edit":
            category = ("seal-check" if sim.edit_seal_job is not None or inp.jump_pressed else
                        "paint" if inp.action_pressed else "forecast-or-cursor")
        started = perf_counter()
        sim.step(inp)
        metrics.setdefault(category, []).append((perf_counter() - started) * 1000)
    assert state_digest(session.sim) == payload["finalDigest"], "Replay state mismatch"
    return {key: {"frames": len(values), "medianMs": round(median(values), 3),
                  "p95Ms": round(sorted(values)[int((len(values) - 1) * .95)], 3),
                  "maxMs": round(max(values), 3)} for key, values in metrics.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("--out", type=Path, default=Path(".local/construction-timings.json"))
    args = parser.parse_args()
    payload = json.loads(args.replay.read_text())
    _ROUTE_CACHE.clear()
    report = {"cold": measure(payload), "warm": measure(payload)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
