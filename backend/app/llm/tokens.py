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


def shorten(text: str, limit: int) -> str:
    """Keep the beginning, up to `limit` tokens."""
    if count_tokens(text) <= limit:
        return text
    low, high = 0, len(text)
    while low < high:  # the longest start that still fits
        middle = (low + high + 1) // 2
        low, high = (middle, high) if count_tokens(text[:middle]) <= limit else (low, middle - 1)
    return text[:low] + " [shortened]"
