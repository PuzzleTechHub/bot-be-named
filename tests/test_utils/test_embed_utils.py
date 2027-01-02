import nextcord
import pytest

import constants
from utils import embed_utils

# Discord's own limits, which split_embed must stay within.
DISCORD_EMBED_LIMIT = 6000
DISCORD_DESCRIPTION_LIMIT = 4096
DISCORD_FIELD_VALUE_LIMIT = 1024


def test_create_embed():
    embed = embed_utils.create_embed()
    assert embed.description == ""
    assert embed.color.value == constants.EMBED_COLOR
    assert embed.fields == []


@pytest.mark.parametrize(
    "args, value",
    [
        ((), "You need to supply a argument!"),
        (("channel",), "You need to supply a channel!"),
    ],
)
def test_create_no_argument_embed(args, value):
    [field] = embed_utils.create_no_argument_embed(*args).fields
    assert (field.name, field.value) == ("Failed", value)


@pytest.mark.parametrize("inline", [False, True])
def test_populate_embed(inline):
    embed = embed_utils.populate_embed(["a", "b"], ["1", "2"], inline=inline)
    assert [(f.name, f.value, f.inline) for f in embed.fields] == [
        ("a", "1", inline),
        ("b", "2", inline),
    ]
    assert embed.color.value == constants.EMBED_COLOR


def test_populate_embed_uneven():
    with pytest.raises(AssertionError):
        embed_utils.populate_embed(["a", "b"], ["1"])


@pytest.mark.parametrize(
    "make_embed, field_name",
    [
        (embed_utils.create_success_embed, "Success"),
        (embed_utils.create_failure_embed, "Failed"),
    ],
)
def test_success_and_failure_embeds(make_embed, field_name):
    embed = make_embed("hello")
    assert len(embed.fields) == 1
    field = embed.fields[0]
    assert field.name == field_name
    assert field.value == "hello"
    assert field.inline is False
    assert embed.color.value == constants.EMBED_COLOR == 0xD4E4FF


def _assert_within_discord_limits(embeds):
    for embed in embeds:
        description = embed.description or ""
        assert len(description) <= DISCORD_DESCRIPTION_LIMIT
        for field in embed.fields:
            assert field.name
            assert len(field.value) <= DISCORD_FIELD_VALUE_LIMIT
        assert len(embed) <= DISCORD_EMBED_LIMIT


def test_split_embed_long_description():
    embed = nextcord.Embed(description="word " * 900)  # 4,500 characters
    embeds = embed_utils.split_embed(embed)
    assert [len(e.description) for e in embeds] == [2000, 2000, 500]
    assert "".join(e.description for e in embeds) == embed.description
    _assert_within_discord_limits(embeds)


def test_split_embed_long_fields():
    embed = nextcord.Embed(description="")
    for name in ["A", "B", "C"]:
        embed.add_field(name=name, value="word " * 300)  # 1,500 characters
    embeds = embed_utils.split_embed(embed)
    pieces = [(f.name, len(f.value)) for e in embeds for f in e.fields]
    assert pieces == [
        ("A", 1000),
        ("A", 500),
        ("B", 1000),
        ("B", 500),
        ("C", 1000),
        ("C", 500),
    ]
    _assert_within_discord_limits(embeds)


def _field_pieces(value):
    """The pieces split_embed makes of one long field."""
    embed = nextcord.Embed(description="")
    embed.add_field(name="Field", value=value, inline=False)
    embeds = embed_utils.split_embed(embed)
    _assert_within_discord_limits(embeds)
    return [field.value for e in embeds for field in e.fields]


def test_split_embed_reopens_code_block():
    names = [f"@user_name_{i}" for i in range(300)]
    pieces = _field_pieces(f"```{' '.join(names)}```")
    assert len(pieces) > 2
    for piece in pieces:
        assert piece.startswith("```")
        assert piece.endswith("```")
        assert piece.count("```") == 2
    # No name is lost or cut in half
    assert " ".join(piece.strip("`") for piece in pieces).split() == names


def test_split_embed_keeps_code_block_language():
    lines = [f"print({i})" for i in range(200)]
    pieces = _field_pieces("```py\n" + "\n".join(lines) + "\n```")
    assert len(pieces) > 1
    assert all(p.startswith("```py\n") and p.endswith("\n```") for p in pieces)


@pytest.mark.parametrize("padding", range(40))
def test_split_embed_cuts_between_lines(padding):
    """Wherever the limit lands, each `name` - `@owner` line stays whole."""
    lines = [f"`Some server name {i}` - `@owner{i}`" for i in range(56)]
    pieces = _field_pieces("x" * padding + "\n" + "\n".join(lines))
    assert len(pieces) > 1
    assert "".join(pieces).split("\n")[1:] == lines
    for piece in pieces[:-1]:
        assert piece.endswith("\n")


@pytest.mark.parametrize("padding", range(20))
def test_split_embed_avoids_inline_code(padding):
    """Without line breaks, the cut goes between the names and not inside one."""
    value = "x" * padding + " " + " ".join(["`two words`"] * 200)
    pieces = _field_pieces(value)
    assert "".join(pieces) == value
    assert all(piece.count("`") % 2 == 0 for piece in pieces)


def test_split_embed_reopens_long_inline_code():
    pieces = _field_pieces(f"Added `{'word ' * 500}end`")
    assert len(pieces) > 2
    assert all(piece.count("`") == 2 for piece in pieces)


@pytest.mark.parametrize("length", range(990, 1010))
def test_split_embed_no_empty_code_block(length):
    """A block that ends around the limit doesn't leave an empty block behind."""
    for piece in _field_pieces(f"```\n{'a' * length} \n```"):
        assert piece.strip("`\n ")
        assert piece.count("```") == 2


def test_split_embed_no_blank_piece():
    assert _field_pieces("a" * 999 + " \n ") == ["a" * 999 + " "]


def test_split_embed_without_spaces():
    assert _field_pieces("a" * 2500) == ["a" * 1000, "a" * 1000, "a" * 500]


def test_split_embed_reopens_code_block_in_description():
    embed = nextcord.Embed(title="Title", description=f"```{'word ' * 900}```")
    embeds = embed_utils.split_embed(embed)
    assert len(embeds) == 3
    assert all(e.description.count("```") == 2 for e in embeds)
    _assert_within_discord_limits(embeds)


def test_split_embed_short_embed_unchanged():
    embed = nextcord.Embed(title="Title", description="Short", color=0x123456)
    embed.add_field(name="Field", value="Value", inline=True)
    [result] = embed_utils.split_embed(embed)
    assert result.title == "Title"
    assert result.description == "Short"
    assert result.color.value == 0x123456
    assert [(f.name, f.value, f.inline) for f in result.fields] == [
        ("Field", "Value", True)
    ]


def test_merge_embed_keeps_field_order():
    first = nextcord.Embed()
    first.add_field(name="1", value="a")
    first.add_field(name="2", value="b")
    second = nextcord.Embed()
    second.add_field(name="3", value="c", inline=False)
    second.add_field(name="4", value="d")

    merged = embed_utils.merge_embed(first, second)

    assert merged is first
    assert [(f.name, f.value, f.inline) for f in merged.fields] == [
        ("1", "a", True),
        ("2", "b", True),
        ("3", "c", False),
        ("4", "d", True),
    ]
