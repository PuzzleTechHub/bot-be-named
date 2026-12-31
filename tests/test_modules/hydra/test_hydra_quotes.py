"""Test different quotes for arguments"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from modules.hydra.cog import HydraCog
from tests.fakes import FakeChannel, FakeContext, FakeGuild
from utils import google_utils, sheet_utils

URL = "http://x.com"


@pytest.fixture
def cog(monkeypatch):
    monkeypatch.setattr(google_utils, "create_gspread_client", MagicMock())
    return HydraCog(MagicMock())


@pytest.fixture
def ctx():
    ctx = FakeContext(FakeGuild(), FakeChannel(201, "bot-spam"))
    ctx.invoked_with = "threadhydra"
    return ctx


@pytest.fixture
def create_one(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(sheet_utils, "create_puzzle_channel_from_template", mock)
    return mock


@pytest.fixture
def create_batch(monkeypatch):
    mock = AsyncMock(return_value=[])
    monkeypatch.setattr(sheet_utils, "batch_create_puzzle_channels", mock)
    return mock


async def test_chanhydra(cog, ctx, create_batch):
    content = f"“B Puzzle” {URL}\nPat's “{URL}” “Some notes”"
    await cog.chanhydra.callback(cog, ctx, content=content)
    assert create_batch.await_args.args[3] == [
        ("B Puzzle", URL, None),
        ("Pat's", URL, "Some notes"),
    ]


async def test_chanhydra_skips_line_with_unclosed_quote(cog, ctx, create_batch):
    await cog.chanhydra.callback(cog, ctx, content="“B Puzzle\nOther")
    assert create_batch.await_args.args[3] == [("Other", "", None)]
    assert "No closing quotation" in ctx.sent_embeds[0].fields[0].value


async def test_anychanhydra(cog, ctx, create_one):
    await cog.anychanhydra.callback(cog, ctx, args=f"“B Puzzle” “Square” {URL}")
    assert create_one.await_args.args[2:5] == ("B Puzzle", "Square", URL)


async def test_threadhydra(cog, ctx, create_one):
    await cog.threadhydra.callback(cog, ctx, args=f"“B Puzzle” {URL}")
    assert create_one.await_args.args[2:5] == ("B Puzzle", "Template", URL)


@pytest.mark.parametrize("command", ["anychanhydra", "threadhydra"])
async def test_unclosed_quote_shows_usage(cog, ctx, create_one, command):
    await getattr(cog, command).callback(cog, ctx, args="“B Puzzle Square")
    create_one.assert_not_awaited()
    reply = ctx.sent_embeds[-1].fields[0].value
    assert "No closing quotation" in reply
    assert "Usage" in reply
