"""Tokenizacja: słowa i znaki interpunkcyjne (białe znaki są tylko flagami)."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional


class TokenKind(str, Enum):
    WORD = "word"
    PUNCT = "punct"


@dataclass
class Token:
    text: str
    kind: TokenKind
    start: int
    end: int
    space_before: bool = False
    space_after: bool = False
    norm: str = ""                      # klucz porównawczy
    punct_class: Optional[str] = None   # period, comma, quote, dash, bracket, ...

    @property
    def is_word(self) -> bool:
        return self.kind is TokenKind.WORD


_QUOTES = set("\"„”“«»‚‘’'`")
_DASHES = set("—–―‒")
_BRACKETS = set("()[]{}")
_INNER = {"-", "'", "’"}
_CLASS = {".": "period", ",": "comma", ";": "semicolon", ":": "colon",
          "!": "exclamation", "?": "question", "…": "ellipsis"}


def tokenize(text: str, strict_quotes: bool = False, strict_dashes: bool = False) -> List[Token]:
    tokens: List[Token] = []
    n = len(text)
    i = 0
    space = False
    while i < n:
        c = text[i]
        if c.isspace():
            space = True
            i += 1
            continue
        start = i
        sb = space and bool(tokens)
        space = False
        if c.isalnum():
            i += 1
            while i < n:
                d = text[i]
                if d.isalnum():
                    i += 1
                elif d in _INNER and i + 1 < n and text[i + 1].isalnum():
                    i += 2
                else:
                    break
            tok = Token(text[start:i], TokenKind.WORD, start, i, sb, norm=text[start:i])
        else:
            if c == "…":
                i += 1
                cls, norm = "ellipsis", "…"
            elif c == ".":
                j = i
                while j < n and text[j] == ".":
                    j += 1
                if j - i >= 3:
                    i = j
                    cls, norm = "ellipsis", "…"
                else:
                    i += 1
                    cls, norm = "period", "."
            else:
                i += 1
                if c in _DASHES or c == "-":
                    cls, norm = "dash", (c if strict_dashes else "–")
                elif c in _QUOTES:
                    cls, norm = "quote", (c if strict_quotes else '"')
                elif c in _BRACKETS:
                    cls, norm = "bracket", c
                else:
                    cls, norm = _CLASS.get(c, "other"), c
            tok = Token(text[start:i], TokenKind.PUNCT, start, i, sb, norm=norm, punct_class=cls)
        tokens.append(tok)
    for k in range(len(tokens) - 1):
        tokens[k].space_after = tokens[k + 1].space_before
    return tokens
