"""
Splitting for command arguments.
"""

import shlex


def split_arguments(text: str) -> list[str]:
    """Splits text into words, keeping "double quoted words" together.

    Phones type curly quotes, so “these” count too, unless they are inside straight quotes.
    "The “Big” One" keeps the quotes. A backslash keeps a quote as typed: "The \\"Big\\" One".
    Single quotes are treated like ordinary characters.

    Raises ValueError if a quote is never closed."""
    lexer = shlex.shlex(_straighten_quotes(text), posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    lexer.quotes = '"'
    return list(lexer)


def _straighten_quotes(text: str) -> str:
    """Turns curly double quotes into straight ones, except inside straight quotes."""
    result = []
    in_straight_quotes = False
    escaped = False
    for char in text:
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == '"':
            in_straight_quotes = not in_straight_quotes
        elif char in "“”" and not in_straight_quotes:
            char = '"'
        result.append(char)
    return "".join(result)
