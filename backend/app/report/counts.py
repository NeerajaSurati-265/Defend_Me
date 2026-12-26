"""All numbers in a report. Plain code only."""

from ..interview.levels import AREAS

VERDICTS = ["Clear", "Partly clear", "Gap"]


def tally(verdicts: list[str]) -> dict:
    return {
        "clear": verdicts.count("Clear"),
        "partly": verdicts.count("Partly clear"),
        "gap": verdicts.count("Gap"),
        "total": len(verdicts),
    }


def count_results(answers: list[dict]) -> dict:
    """`answers` need `area` and `verdict`."""
    return {
        "all": tally([a["verdict"] for a in answers]),
        "areas": [{"area": area, **tally([a["verdict"] for a in answers if a["area"] == area])} for area in AREAS],
    }
