"""Everything on the My Growth page. Plain code over saved answers: no AI, no invented scores.

`interviews` are finished interviews with the same role and level, oldest first. Each has
"id", "date" and "counts" (from report.counts.count_results).
"""

DEFAULT_TARGET = 8
QUESTIONS = 10
MIN_FOR_TREND = 3


def growth(interviews: list[dict], target: int, walkthroughs: list[dict]) -> dict:
    result = {
        "interviews": [{"id": i["id"], "date": i["date"], **i["counts"]["all"]} for i in interviews],
        "target": target,
        "stage": stage(len(interviews)),
        "change": None,
        "areas": [],
        "to_improve": None,
        "walkthrough": None,
    }
    if not interviews:
        return result
    first, latest = interviews[0], interviews[-1]
    result["areas"] = compare_areas(first["counts"]["areas"], latest["counts"]["areas"])
    result["to_improve"] = to_improve(latest["counts"], target)
    if len(interviews) >= MIN_FOR_TREND:
        result["change"] = latest["counts"]["all"]["clear"] - first["counts"]["all"]["clear"]
    if walkthroughs:
        result["walkthrough"] = {
            "first": walkthroughs[0],
            "latest": walkthroughs[-1] if len(walkthroughs) > 1 else None,
        }
    return result


def stage(count: int) -> str:
    """How much may be said: none, start (1), too_few (2), trend (3 or more)."""
    if count == 0:
        return "none"
    if count == 1:
        return "start"
    return "trend" if count >= MIN_FOR_TREND else "too_few"


def compare_areas(first: list[dict], latest: list[dict]) -> list[dict]:
    before = {area["area"]: area for area in first}
    return [
        {
            "area": now["area"],
            "first": {"clear": before[now["area"]]["clear"], "total": before[now["area"]]["total"]},
            "latest": {"clear": now["clear"], "total": now["total"]},
        }
        for now in latest
    ]


def to_improve(counts: dict, target: int) -> dict:
    """How many more clear answers the latest interview needed, and where the misses were."""
    behind = [
        {"area": a["area"], "not_clear": a["total"] - a["clear"], "gap": a["gap"], "total": a["total"]}
        for a in counts["areas"]
        if a["total"] > a["clear"]
    ]
    # The largest share of unclear answers first. Counts are shown, never the share.
    behind.sort(key=lambda a: (-a["not_clear"] / a["total"], -a["not_clear"], -a["gap"]))
    return {
        "clear": counts["all"]["clear"],
        "more_needed": max(target - counts["all"]["clear"], 0),
        "areas_behind": behind[:3],
    }


def sort_gaps(gaps: list[dict]) -> dict:
    """Every gap appears in one group only."""
    open_gaps = [g for g in gaps if g["status"] == "open"]
    return {
        "fixed": [g for g in gaps if g["status"] == "fixed"],
        "keep_coming_back": [g for g in open_gaps if g["keeps_coming_back"]],
        "open": [g for g in open_gaps if not g["keeps_coming_back"]],
    }
