import pytest

from utils.argument_utils import split_arguments

URL = "http://x.com"


@pytest.mark.parametrize(
    "text, arguments",
    [
        ("", []),
        (f"Puzzle {URL}", ["Puzzle", URL]),
        (f'"B Puzzle" "{URL}" "Some notes"', ["B Puzzle", URL, "Some notes"]),
        # Curly quotes, as phones type them
        (f"“B Puzzle” {URL}", ["B Puzzle", URL]),
        (f"“B Puzzle” “{URL}”", ["B Puzzle", URL]),
        (f'“B Puzzle" {URL}', ["B Puzzle", URL]),
        # Apostrophes, straight and curly
        (f"Pat's {URL}", ["Pat's", URL]),
        (f"“Pat's Puzzle” {URL}", ["Pat's Puzzle", URL]),
        (f"“Pat\u2019s Puzzle” {URL}", ["Pat\u2019s Puzzle", URL]),
        # Quotes inside quotes
        ('"The "BIG" One"', ["The BIG One"]),
        ("“The “BIG” One”", ["The BIG One"]),
        (r'"The \"BIG\" One"', ['The "BIG" One']),
        ('"The “BIG” One"', ["The “BIG” One"]),
        # Not a comment
        ("#1 Puzzle", ["#1", "Puzzle"]),
        ('""', [""]),
    ],
)
def test_split_arguments(text, arguments):
    assert split_arguments(text) == arguments


@pytest.mark.parametrize("text", ['"B Puzzle', "“B Puzzle", '"B Puzzle”'])
def test_unclosed_quote_is_an_error(text):
    with pytest.raises(ValueError, match="No closing quotation"):
        split_arguments(text)
