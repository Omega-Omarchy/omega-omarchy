"""Sweep seeded campaigns for safe required routes and buildable upper paths."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from omega_omarchy.generation import generate_world
from omega_omarchy.reachability import normalize_ladder_tiles, reachable_from
from omega_omarchy.skyway import upper_route_report
from omega_omarchy.zone_delta import MAX_PLACED, apply_operations


def check(seed, difficulty):
    started = perf_counter()
    world = generate_world(seed, difficulty=difficulty, force_logo=True)
    errors, maps = [], 0
    for chapter in world.chapters:
        for spec in [chapter, *chapter.get("maps", [])]:
            maps += 1
            rows, upper = spec["tiles"], spec["upperTraversal"]
            label = [chapter["chapterId"], spec.get("id", "overview")]
            report = upper_route_report(rows, upper)
            errors.extend([*label, error] for error in report["errors"])
            for ascent in upper.get("ascents", []):
                ops = [{"op": "place", "x": x, "y": y, "tile": "L"}
                       for x, y in ascent["repair"]]
                if len(ops) > MAX_PLACED:
                    errors.append([*label, "construction-over-budget"])
                repaired = normalize_ladder_tiles(apply_operations(rows, ops))
                reached = reachable_from(repaired, tuple(ascent["base"]), network_pairs=upper.get("networkPairs", True))
                if tuple(ascent["goal"]) not in reached:
                    errors.append([*label, "reward-unreachable-after-building"])
                if not all(tuple(p) in reached for p in upper["entries"]):
                    errors.append([*label, "upper-route-unreachable-after-building"])
                if ascent.get("platformRepair"):
                    stepped = normalize_ladder_tiles(apply_operations(rows, ascent["platformRepair"]))
                    climbed = reachable_from(stepped, tuple(ascent["base"]), network_pairs=upper.get("networkPairs", True))
                    if tuple(ascent["goal"]) not in climbed or not all(tuple(p) in climbed for p in upper["entries"]):
                        errors.append([*label, "platform-construction-unreachable"])
    return {"seed": seed, "difficulty": difficulty, "maps": maps,
            "attempts": [chapter["attempt"] for chapter in world.chapters],
            "seconds": round(perf_counter() - started, 2), "errors": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--prefix", default="closeout-sweep")
    parser.add_argument("--out", type=Path, default=Path(".local/campaign-routes.json"))
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    results = []
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for index in range(args.count):
        result = check(f"{args.prefix}-{index}", ("casual", "standard", "precise")[index % 3])
        results.append(result)
        args.out.write_text(json.dumps(results, indent=2) + "\n")
        print(json.dumps(result), flush=True)
    raise SystemExit(any(result["errors"] for result in results))


if __name__ == "__main__":
    main()
