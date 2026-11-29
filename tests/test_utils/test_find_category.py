from unittest.mock import MagicMock

import nextcord
import pytest

from tests.fakes import FakeCategory, FakeChannel, FakeContext, FakeGuild
from utils import discord_utils

CATEGORY_ID = 123456789012345678
CHANNEL_ID = 223456789012345678


def real_category(category_id, name):
    """A category that passes isinstance(..., nextcord.CategoryChannel)."""
    category = MagicMock(spec=nextcord.CategoryChannel)
    category.id = category_id
    category.name = name
    category.text_channels = []
    return category


@pytest.fixture
def setup():
    category = real_category(CATEGORY_ID, "MH26 Puzzles")
    other = FakeCategory(5, "Other")
    channel = FakeChannel(CHANNEL_ID, "puzzle-1", category=other)
    guild = FakeGuild(categories=[category, other])
    return FakeContext(guild, channel), category


@pytest.mark.parametrize(
    "typed", [str(CATEGORY_ID), f"<#{CATEGORY_ID}>", f"  <#{CATEGORY_ID}>  "]
)
async def test_finds_category_by_id_or_mention(setup, typed):
    ctx, category = setup
    assert await discord_utils.find_category(ctx, typed) is category


async def test_id_of_a_text_channel_is_not_a_category(setup):
    ctx, _ = setup
    assert await discord_utils.find_category(ctx, str(CHANNEL_ID)) is None


@pytest.mark.parametrize(
    "typed",
    [
        "987654321098765432",  # no such channel in this server
        f"<#{CATEGORY_ID}",  # half a mention
        f"{CATEGORY_ID}>",
        "12345",  # too short to be an ID
        "No such category",
    ],
)
async def test_unknown_or_malformed_is_not_found(setup, typed):
    ctx, _ = setup
    assert await discord_utils.find_category(ctx, typed) is None


async def test_category_object_is_returned_as_is(setup):
    ctx, category = setup
    assert await discord_utils.find_category(ctx, category) is category
