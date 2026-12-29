import re
from dataclasses import dataclass

PII_PATTERN = re.compile(
    r"(?P<EMAIL>\b[A-Za-z0-9_+%-]+(?:\.[A-Za-z0-9_+%-]+)*"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b)"
    r"|(?P<SSN>\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b)"
    r"|(?P<ACCOUNT>#AC-[0-9]+\b)"
    r"|(?P<PHONE>(?<![\w-])(?:\+1[ .-]?)?"
    r"(?:\([2-9][0-9]{2}\)[ .-]?|[2-9][0-9]{2}[ .-]?)"
    r"[2-9][0-9]{2}[ .-]?[0-9]{4}(?![\w-]))",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MaskedDocument:
    text: str
    token_map: dict[str, str]


def mask(text: str) -> MaskedDocument:
    tokens_by_entity: dict[tuple[str, str], str] = {}
    token_map: dict[str, str] = {}
    counts: dict[str, int] = {}

    def replace_entity(match: re.Match[str]) -> str:
        kind = match.lastgroup
        assert kind is not None
        value = match.group()
        entity = (kind, value)

        if entity not in tokens_by_entity:
            counts[kind] = counts.get(kind, 0) + 1
            token = f"[{kind}_{counts[kind]}]"
            tokens_by_entity[entity] = token
            token_map[token] = value

        return tokens_by_entity[entity]

    return MaskedDocument(
        text=PII_PATTERN.sub(replace_entity, text),
        token_map=token_map,
    )
