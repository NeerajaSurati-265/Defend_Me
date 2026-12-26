"""All numbers in a report. Plain code only."""

from ..interview.clarity import communication_verdict
from ..interview.levels import AREAS, COMMUNICATION

VERDICTS = ["Clear", "Partly clear", "Gap"]


def tally(verdicts: list[str]) -> dict:
    return {
        "clear": verdicts.count("Clear"),
        "partly": verdicts.count("Partly clear"),
        "gap": verdicts.count("Gap"),
        "total": len(verdicts),
    }


def count_results(answers: list[dict]) -> dict:
    """`answers` need `area`, `verdict` and `clarity`. Communication never changes the technical counts."""
    notes = [a["clarity"] for a in answers if a.get("clarity")]
    by_area = {area: [a["verdict"] for a in answers if a["area"] == area] for area in AREAS}
    by_area[COMMUNICATION] = [verdict for note in notes if (verdict := communication_verdict(note))]
    return {
        "all": tally([a["verdict"] for a in answers]),
        "areas": [{"area": area, **tally(verdicts)} for area, verdicts in by_area.items()],
        "english": {
            "checked": len(notes),
            "starts_with_point": sum(note["starts_with_point"] for note in notes),
            "easy_to_follow": sum(note["easy_to_follow"] for note in notes),
        },
    }
