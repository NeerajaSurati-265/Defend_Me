from dataclasses import asdict, dataclass, field


@dataclass
class Question:
    kind: str  # common, code, resume, docs, gap
    text: str
    area: str
    topic: str
    expected_points: list[str]
    source_ref: dict | None = None  # {"type": "code", "path", "start", "end", "url", "snippet"}
    gap_id: int | None = None
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)
