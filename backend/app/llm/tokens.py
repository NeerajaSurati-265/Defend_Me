"""Count tokens before a request is sent."""

from functools import cache


@cache
def _encoding():
    """GPT-OSS uses this vocabulary. It is downloaded once, then cached by tiktoken."""
    try:
        import tiktoken

        return tiktoken.get_encoding("o200k_base")
    except Exception:  # offline, or the download is blocked
        return None


def count_tokens(text: str) -> int:
    encoding = _encoding()
    if encoding is None:
        # A careful guess that is higher than the real count for normal text and code.
        return len(text.encode()) * 2 // 5 + 1
    return len(encoding.encode(text, disallowed_special=()))
