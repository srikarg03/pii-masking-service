import re
from dataclasses import dataclass

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9_+%-]+(?:\.[A-Za-z0-9_+%-]+)*"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"
)


@dataclass(frozen=True)
class MaskedDocument:
    text: str
    token_map: dict[str, str]


def mask(text: str) -> MaskedDocument:
    tokens_by_email: dict[str, str] = {}
    token_map: dict[str, str] = {}

    def replace_email(match: re.Match[str]) -> str:
        email = match.group()
        if email not in tokens_by_email:
            token = f"[EMAIL_{len(tokens_by_email) + 1}]"
            tokens_by_email[email] = token
            token_map[token] = email

        return tokens_by_email[email]

    return MaskedDocument(
        text=EMAIL_PATTERN.sub(replace_email, text),
        token_map=token_map,
    )