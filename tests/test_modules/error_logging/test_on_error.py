from types import SimpleNamespace

import nextcord
import pytest

from modules.error_logging import cog, error_constants


class FakeChannel:
    def __init__(self, fail=False):
        self.sent = []
        self.fail = fail

    async def send(self, embed):
        if self.fail:
            raise nextcord.Forbidden(
                SimpleNamespace(status=403, reason="Forbidden"), ""
            )
        self.sent.append(embed)


@pytest.fixture(autouse=True)
def in_tmp_dir(tmp_path, monkeypatch):
    """The error log is written to the working directory."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


async def _fail_during(event, *args):
    """Call on_error the way nextcord does: from inside the except block."""
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        await cog.on_error(event, *args)


def _error_log(tmp_path):
    return (tmp_path / error_constants.ERROR_LOGFILE).read_text()


async def test_message_error_is_logged_and_told_to_the_channel(in_tmp_dir):
    channel = FakeChannel()
    await _fail_during("on_message", SimpleNamespace(channel=channel))
    [embed] = channel.sent
    assert embed.fields[0].value == "Something went wrong. The error has been logged."
    assert "RuntimeError: boom" in _error_log(in_tmp_dir)


async def test_other_events_are_only_logged(in_tmp_dir):
    channel = FakeChannel()
    # A channel event's first argument is the channel itself, not something with a channel
    await _fail_during("on_guild_channel_delete", channel)
    await _fail_during("on_ready")
    assert channel.sent == []
    assert _error_log(in_tmp_dir).count("RuntimeError: boom") == 2


async def test_channel_that_refuses_the_message_is_ignored(in_tmp_dir):
    await _fail_during("on_message", SimpleNamespace(channel=FakeChannel(fail=True)))
    assert "RuntimeError: boom" in _error_log(in_tmp_dir)
