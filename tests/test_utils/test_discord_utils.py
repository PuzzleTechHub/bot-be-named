import pytest

from utils import discord_utils


@pytest.mark.parametrize(
    "n, expected",
    [
        (0, "th"),
        (1, "st"),
        (2, "nd"),
        (3, "rd"),
        (4, "th"),
        (11, "th"),
        (12, "th"),
        (13, "th"),
        (21, "st"),
        (101, "st"),
        (111, "th"),
        (112, "th"),
        (113, "th"),
    ],
)
def test_get_ordinal_suffix(n, expected):
    assert discord_utils.get_ordinal_suffix(n) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("general", "general"),
        ("#general", "general"),
        ("  #general  ", "general"),
        ("\u2060test-mostlybbn", "test-mostlybbn"),  # Discord paste word joiner
        ("#\u200bgeneral", "general"),
        ("\ufeff#general\ufeff", "general"),
        ("👩\u200d💻-puzzle", "👩\u200d💻-puzzle"),  # keep mid-name ZWJ
        (
            "👨\u200d👩\u200d👧\u200d👦",
            "👨\u200d👩\u200d👧\u200d👦",
        ),
        ("test\u200bchannel", "test\u200bchannel"),  # mid ZWSP kept
        ("\u2060test\u200bchan\u2060", "test\u200bchan"),  # edges only
        ("#1", "1"),  # normalize strips #; find_chan_or_thread tries exact first
        ("", None),
        ("   ", None),
        ("###", None),
        ("\u200b\u200b", None),
        (None, None),
    ],
)
def test_normalize_channel_query(raw, expected):
    assert discord_utils._normalize_channel_query(raw) == expected


async def test_send_failure_sends_one_failed_field():
    from tests.fakes import FakeCategory, FakeChannel, FakeContext, FakeGuild

    channel = FakeChannel(20, "puzzle-1", FakeCategory(10, "Puzzles"))
    ctx = FakeContext(FakeGuild(categories=[channel.category]), channel)

    sent = await discord_utils.send_failure(ctx, "Channel `x` was not found.")

    assert sent == ctx.sent
    [embed] = ctx.sent_embeds
    [field] = embed.fields
    assert field.name == "Failed"
    assert field.value == "Channel `x` was not found."
    assert field.inline is False
