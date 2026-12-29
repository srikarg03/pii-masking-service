import re
from dataclasses import dataclass

PII_PATTERN = re.compile(
    r"(?P<ADDRESS>\b[0-9]{1,6} +(?:[A-Za-z0-9]+ +){1,5}"
    r"(?:Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Court|Ct)\b)"
    r"|(?P<EMAIL>\b[A-Za-z0-9_+%-]+(?:\.[A-Za-z0-9_+%-]+)*"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b)"
    r"|(?P<SSN>\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b)"
    r"|(?P<ACCOUNT>#AC-[0-9]+\b)"
    r"|(?P<PHONE>(?<![\w-])(?:\+1[ .-]?)?"
    r"(?:\([2-9][0-9]{2}\)[ .-]?|[2-9][0-9]{2}[ .-]?)"
    r"[2-9][0-9]{2}[ .-]?[0-9]{4}(?![\w-]))"
    r"|(?:\b(?:client|customer|investor|account holder|name)\s*:\s*)"
    r"(?P<CLIENT>(?-i:[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?"
    r"(?: +[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?){1,3})\b)",
    re.IGNORECASE,
)

MONEY_PATTERN = re.compile(
    r"\[CLIENT_[0-9]+\][ \t]+(?:invested|deposited|paid|withdrew)"
    r"[ \t]+(?P<AMOUNT>\$(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)"
    r"(?:\.[0-9]{2})?)(?![0-9,])",
    re.IGNORECASE,
)
TOKEN_PATTERN = re.compile(r"\[(?:CLIENT|SSN|ACCOUNT|PHONE|EMAIL|ADDRESS|AMOUNT)_[0-9]+\]")


def replace_spans(text, pattern, tokenize):
    chunks = []
    cursor = 0
    for match in pattern.finditer(text):
        kind = match.lastgroup
        start, end = match.span(kind)
        chunks.extend((text[cursor:start], tokenize(kind, match.group(kind))))
        cursor = end
    chunks.append(text[cursor:])
    return "".join(chunks)


@dataclass(frozen=True)
class MaskedDocument:
    text: str
    token_map: dict[str, str]


def mask(text: str) -> MaskedDocument:
    tokens_by_entity: dict[tuple[str, str], str] = {}
    token_map: dict[str, str] = {}
    counts: dict[str, int] = {}

    def replace_entity(kind: str, value: str) -> str:
        entity = (kind, value)

        if entity not in tokens_by_entity:
            counts[kind] = counts.get(kind, 0) + 1
            token = f"[{kind}_{counts[kind]}]"
            tokens_by_entity[entity] = token
            token_map[token] = value

        return tokens_by_entity[entity]

    if TOKEN_PATTERN.search(text):
        raise ValueError("Input contains reserved masking placeholders.")

    masked = replace_spans(text, PII_PATTERN, replace_entity)
    # Mask later mentions of names identified in labeled fields.
    names = {value: token for (kind, value), token in tokens_by_entity.items()
             if kind == "CLIENT"}
    if names:
        alternatives = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
        masked = re.sub(rf"\b(?:{alternatives})\b", lambda match: names[match.group()], masked)
    masked = replace_spans(masked, MONEY_PATTERN, replace_entity)
    return MaskedDocument(masked, token_map)
