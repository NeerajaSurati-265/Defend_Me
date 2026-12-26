"""Hide keys and personal data before text is stored or sent to an AI model.

Line numbers must stay correct, so a mask never removes a line break.
This catches common shapes of secrets. It cannot recognise names or addresses.
"""

import re

_WHOLE = [
    ("key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S)),
    ("key", re.compile(
        r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
        r"|\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b|\bglpat-[A-Za-z0-9_-]{16,}"
        r"|\bgsk_[A-Za-z0-9]{16,}\b|\b(?:sk|pk|rk)[-_][A-Za-z0-9_-]{16,}"
        r"|\bAIza[0-9A-Za-z_-]{30,}|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bhf_[A-Za-z0-9]{20,}\b"
        r"|\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
        r"|\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"
    )),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")),
    ("phone", re.compile(r"(?<![\w.])(?:\+\d{1,3}[ -]?(?:\(?\d{2,5}\)?[ -]?){2,4}\d{2,4}|[6-9]\d{4}[ -]?\d{5})(?![\w.])")),
]  # fmt: skip

_SECRET_WORD = r"(?:api[_-]?key|secret|token|passw(?:or)?d|pwd|private[_-]?key|access[_-]?key|auth[_-]?key|credential)"
# password = "value", "apiKey": 'value'
_QUOTED = re.compile(
    rf"(?i)({_SECRET_WORD}\w*[\"']?\s*(?::\s*\w+\s*)?[:=]\s*)([\"'])(?!\s*[\"'])([^\"'\n]{{6,}})\2"
)
# API_KEY=value on a line of its own, as in .env or YAML files
_BARE = re.compile(
    rf"(?im)^(\s*(?:export\s+|-\s*)?\w*{_SECRET_WORD}\w*\s*[=:]\s*)(?=\S*\d)([A-Za-z0-9+/_=!@#%^&*~-]{{8,}})[ \t]*$"
)
# scheme://user:password@host
_URL_LOGIN = re.compile(r"(\b[a-z][a-z0-9+.-]*://[^\s:/@\"']*:)([^\s@/\"']+)(@)")


def mask(text: str) -> str:
    text = _URL_LOGIN.sub(r"\1[hidden]\3", text)
    for kind, pattern in _WHOLE:
        text = pattern.sub(lambda m: f"[hidden {kind}]" + "\n" * m[0].count("\n"), text)
    text = _QUOTED.sub(r"\1\2[hidden]\2", text)
    return _BARE.sub(r"\1[hidden]", text)
