"""
Embed utils. Building and splitting embeds. Sending them is in discord_utils (send_message, send_failure).
"""

import re
from typing import NamedTuple

import nextcord

import constants

# Match a code block or inline code block with its contents
CODE_RE = re.compile(
    r"(?P<block>```(?:[\w+-]{1,20}\n|\n)?)(?P<block_text>.*?)```"
    r"|(?<!`)(?P<inline>`{1,2})(?!`)(?P<inline_text>.+?)(?<!`)(?P=inline)(?!`)",
    re.DOTALL,
)


def create_embed() -> nextcord.Embed:
    """
    Create an empty discord embed with color.
    :return: (nextcord.Embed)
    """
    return nextcord.Embed(description="", color=constants.EMBED_COLOR)


class _Code(NamedTuple):
    """Code formatting in a text. Start and end are where the text inside it starts and ends."""

    start: int
    end: int
    opener: str
    closer: str


def _find_code(text: str) -> list[_Code]:
    """Find the code blocks and inline code in a text."""
    found = []
    for match in CODE_RE.finditer(text):
        if match["block"]:
            # Without newline, first word of reopened block could be read as its (programming) language
            opener = match["block"] if match["block"].endswith("\n") else "```\n"
            found.append(_Code(*match.span("block_text"), opener, "```"))
        else:
            tick = match["inline"]
            found.append(_Code(*match.span("inline_text"), tick, tick))
    return found


def _find_cut(text: str, limit: int) -> tuple[int, _Code | None]:
    """Finds where to cut a text that is longer than limit.
    Prefers the last line break, then the last space outside inline code, then any space.
    Returns
        - (int, _Code | None): The cut, and the code formatting it is inside of (if any)
    """
    codes = _find_code(text)
    cuts = []
    for cut in range(limit, 0, -1):
        code = next(
            (c for c in codes if c.start - len(c.opener) < cut < c.end + len(c.closer)),
            None,
        )
        if (
            code is not None
            and (
                cut + len(code.closer) > limit
                # Both halves need some text, which also rules out cuts inside the backticks
                or not text[code.start : cut].strip()
                or not text[cut : code.end].strip()
            )
        ):
            continue
        cuts.append((cut, code))

    def is_inline(code: _Code | None) -> bool:
        return code is not None and code.closer != "```"

    # An early line break or space would leave a nearly empty piece, so skip those at first
    late_cuts = [(cut, code) for cut, code in cuts if cut > limit // 2]
    for cut, code in late_cuts:
        if text[cut - 1] == "\n" and not is_inline(code):
            return cut, code
    for cut, code in late_cuts:
        if text[cut - 1] == " " and not is_inline(code):
            return cut, code
    for cut, code in cuts:
        if text[cut - 1].isspace():
            return cut, code
    return cuts[0] if cuts else (limit, None)


def split_text(text: str, limit: int) -> list[str]:
    """Splits a text into pieces of at most limit characters.
    Code blocks and inline code that get cut are closed, then reopened in the next piece.
    """
    pieces = []
    while len(text) > limit:
        cut, code = _find_cut(text, limit)
        piece, text = text[:cut], text[cut:]
        if code is not None:
            piece += code.closer
            text = code.opener + text
        pieces.append(piece)
    pieces.append(text)
    # Discord rejects empty fields. A text that was blank to begin with is left as it is.
    return [piece for piece in pieces if piece.strip()] or pieces[:1]


def merge_embed(orig: nextcord.Embed, to_merge: nextcord.Embed) -> nextcord.Embed:
    """
    Takes two discord embeds, and adds all fields in latter to former
    :return: (nextcord.Embed)
    """
    for field in to_merge.fields:
        orig.add_field(
            name=field.name,
            value=field.value,
            inline=field.inline,
        )
    return orig


def create_no_argument_embed(arg_name: str = "argument") -> nextcord.Embed:
    """
    Create an embed which alerts the user they need to supply an argument
    :param arg_name: (str) The type of argument needed (e.g. channel)
    """
    embed = create_embed()
    embed.add_field(name="Failed", value=f"You need to supply a {arg_name}!")
    return embed


def populate_embed(names: list, values: list, inline: bool = False) -> nextcord.Embed:
    """Populate an embed with a list of names and values"""
    assert len(names) == len(values), (
        "Tried to populate an embed with uneven numbers of names and values"
    )
    embed = nextcord.Embed(color=constants.EMBED_COLOR)
    for idx in range(len(names)):
        embed.add_field(name=names[idx], value=values[idx], inline=inline)
    return embed


def create_success_embed(message: str) -> nextcord.Embed:
    """Create a standardized success embed."""
    embed = create_embed()
    embed.add_field(
        name="Success",
        value=message,
        inline=False,
    )
    return embed


def create_failure_embed(message: str) -> nextcord.Embed:
    """Create a standardized failure embed."""
    embed = create_embed()
    embed.add_field(
        name="Failed",
        value=message,
        inline=False,
    )
    return embed


def split_embed(embed: nextcord.Embed) -> list[nextcord.Embed]:
    """Splits embeds that are too long (discord character limit)
    Arguments:
        - embed (nextcord.Embed)
    Returns
        - embed_list (list[nextcord.Embed]):
    """
    embed_title = embed.title or ""
    embed_description = embed.description or ""

    EMBED_CHARACTER_LIMIT = 2000  # Actual limit is 2000.
    FIELD_CHARACTER_LIMIT = 1000  # Actual limit is 1000.
    DISCORD_EMBED_LIMIT = 6000  # Total characters in one embed
    DISCORD_FIELD_COUNT_LIMIT = 25
    embed_list = []

    character_count = len(embed_title) + len(embed_description)
    # If the title + description exceeds the character limit, we must break up the description into smaller parts.
    if character_count > EMBED_CHARACTER_LIMIT:
        print(f"Title and description are too long with {character_count} characters")
        embed_list.extend(
            nextcord.Embed(
                title=embed_title + " (continued)" if embed_title else embed_title,
                description=piece,
                color=embed.color,
            )
            for piece in split_text(
                embed_description, EMBED_CHARACTER_LIMIT - len(embed_title)
            )
        )
    # If the title + description are small, we can just copy them over
    else:
        embed_list.append(
            nextcord.Embed(
                title=embed_title, description=embed_description, color=embed.color
            )
        )

    # Split each field into pieces of at most FIELD_CHARACTER_LIMIT,
    # then add them to embeds while each embed stays within Discord's limits.
    for field in embed.fields:
        pieces = split_text(field.value, FIELD_CHARACTER_LIMIT)
        inline = field.inline if len(pieces) == 1 else False

        for piece in pieces:
            current = embed_list[-1]
            if (
                len(current) + len(field.name) + len(piece) > DISCORD_EMBED_LIMIT
                or len(current.fields) >= DISCORD_FIELD_COUNT_LIMIT
            ):
                current = nextcord.Embed(
                    title=embed_title + " (continued)", color=embed.color
                )
                embed_list.append(current)
            current.add_field(name=field.name, value=piece, inline=inline)

    return embed_list
