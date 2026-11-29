import datetime
from types import SimpleNamespace

import pytest

from modules.discord import cog as discord_cog
from tests.fakes import FakeChannel, FakeContext, FakeGuild
from utils import paging_utils

POSTED = datetime.datetime(2026, 11, 29, 12, 0, tzinfo=datetime.UTC)


def fake_pin(number, content="", attachments=(), embeds=()):
    return SimpleNamespace(
        content=content,
        attachments=list(attachments),
        embeds=list(embeds),
        jump_url=f"https://discord.com/channels/1/201/{number}",
        author=SimpleNamespace(display_name=f"solver{number}"),
        created_at=POSTED,
    )


def _ctx(pins):
    channel = FakeChannel(201, "puzzle-1")

    async def get_pins():
        return pins

    channel.pins = get_pins
    return FakeContext(FakeGuild(), channel)


@pytest.fixture
def cog():
    return discord_cog.DiscordCog(None)


# Previews


def test_preview_is_one_line():
    assert discord_cog.pin_preview(fake_pin(1, "Answer:\n\n  CAT  ")) == "Answer: CAT"


def test_long_preview_is_cut_with_an_ellipsis():
    preview = discord_cog.pin_preview(fake_pin(1, "word " * 50))
    assert len(preview) == discord_cog.PIN_PREVIEW_LENGTH
    assert preview.endswith("…")


def test_preview_escapes_markdown():
    assert discord_cog.pin_preview(fake_pin(1, "**bold")) == "\\*\\*bold"


def attachment(filename, content_type=None):
    return SimpleNamespace(filename=filename, content_type=content_type)


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"attachments": [attachment("grid.png", "image/png")]}, "*(image: grid.png)*"),
        ({"attachments": [attachment("Grid.JPG")]}, "*(image: Grid.JPG)*"),
        (
            {"attachments": [attachment("notes.pdf", "application/pdf")]},
            "*(file: notes.pdf)*",
        ),
        ({"attachments": [attachment("my_grid.png")]}, "*(image: my\\_grid.png)*"),
        ({"embeds": ["embed"]}, "*(embed)*"),
        ({}, "*(no text)*"),
    ],
)
def test_preview_without_text_says_what_the_pin_holds(kwargs, expected):
    assert discord_cog.pin_preview(fake_pin(1, **kwargs)) == expected


def test_header_counts_files():
    pin = fake_pin(
        1, "see grid", attachments=[attachment("a.png"), attachment("b.png")]
    )
    assert discord_cog.pin_header(1, pin).endswith(" · 📎 2")
    assert "📎" not in discord_cog.pin_header(1, fake_pin(1, "no files"))


# Pages


def test_each_pin_shows_link_author_date_and_preview():
    [page] = discord_cog.pin_pages("puzzle-1", [fake_pin(1, "Answer is CAT")])

    stamp = int(POSTED.timestamp())
    assert page.title == "Pins in #puzzle-1"
    assert page.description == (
        f"**1.** [Jump](https://discord.com/channels/1/201/1) · solver1 · <t:{stamp}:d>\n"
        "Answer is CAT"
    )
    assert page.footer.text == "1 pinned message"


def test_pins_are_split_into_pages():
    pins = [fake_pin(n, f"pin {n}") for n in range(1, 24)]

    pages = discord_cog.pin_pages("puzzle-1", pins)

    assert len(pages) == 3
    assert pages[0].description.startswith("**1.**")
    assert pages[2].description.startswith("**21.**")
    assert pages[1].footer.text == "23 pinned messages • Page 2/3"


def test_no_pins_is_one_page_saying_so():
    [page] = discord_cog.pin_pages("puzzle-1", [])

    assert page.description == "There are no pinned messages here."
    assert page.footer.text == "0 pinned messages"


# The command


async def test_many_pins_are_one_message_with_buttons(cog):
    ctx = _ctx([fake_pin(n, f"pin {n}") for n in range(1, 16)])

    await cog.listpin.callback(cog, ctx)

    [message] = ctx.sent
    assert isinstance(message.view, paging_utils.PageView)
    assert len(message.view.embeds) == 2


async def test_few_pins_are_one_message_without_buttons(cog):
    ctx = _ctx([fake_pin(1, "only pin")])

    await cog.listpin.callback(cog, ctx)

    [message] = ctx.sent
    assert message.view is None
    assert "only pin" in message.embed.description
