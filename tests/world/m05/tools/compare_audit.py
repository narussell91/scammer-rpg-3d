#!/usr/bin/env python3
"""Compare two world-audit reports (baseline vs candidate). QA only.

    python3 tests/world/m05/tools/compare_audit.py BASE_AUDIT.json NEW_AUDIT.json [--fail-on S1,S2]

Findings are matched by check name plus a location key: the building edge,
frontage run, prop or entrance they describe, rounded so that small numeric
noise does not count as a new finding. Prints the counts per check and lists
NEW and RESOLVED findings. Exit status: 1 if a NEW finding that is not accepted
has a --fail-on severity (default S1,S2), otherwise 0.
"""
import json
import sys


def key(f):
    w = f.get("where", {})
    c = f["check"]
    if "edge_mid" in w:
        loc = (w.get("building_id"), round(w["edge_mid"][0]), round(w["edge_mid"][1]), round(w.get("height_m", 0)))
    elif "leg" in w:
        loc = (w["leg"], w["side"], round(sum(w["along_m"]) / 2.0))
    elif "item" in w:
        loc = (w["item"].split("[")[0].split(" (")[0], tuple(round(v) for v in w.get("center", [0, 0, 0])))
    elif "business_id" in w:
        loc = (w["business_id"],)
    elif "building_id" in w:
        loc = (w["building_id"],)
    else:
        loc = ()
    return (c,) + tuple(loc)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    base = json.load(open(sys.argv[1]))
    new = json.load(open(sys.argv[2]))
    fail_on = {"S1", "S2"}
    if "--fail-on" in sys.argv:
        fail_on = set(sys.argv[sys.argv.index("--fail-on") + 1].split(","))
    bk = {key(f): f for f in base["findings"]}
    nk = {key(f): f for f in new["findings"]}
    checks = sorted(set(f["check"] for f in base["findings"]) | set(f["check"] for f in new["findings"]))
    print("%-32s %6s %6s" % ("check", "base", "new"))
    for c in checks:
        print("%-32s %6d %6d" % (c, sum(f["check"] == c for f in base["findings"]), sum(f["check"] == c for f in new["findings"])))
    added = [nk[k] for k in nk if k not in bk]
    resolved = [bk[k] for k in bk if k not in nk]
    print("\nNEW (%d):" % len(added))
    for f in added:
        print("  %s %s %s%s  %s" % (f["severity"], f["classification"], f["id"], " (accepted)" if f.get("accepted") else "", f["summary"][:100]))
    print("\nRESOLVED (%d):" % len(resolved))
    for f in resolved:
        print("  %s %s  %s" % (f["severity"], f["id"], f["summary"][:100]))
    blocking = [f for f in added if f["severity"] in fail_on and not f.get("accepted")]
    print("\nblocking new findings (%s): %d" % (",".join(sorted(fail_on)), len(blocking)))
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
