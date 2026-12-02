import os
import traceback
from datetime import datetime

import aiohttp
from nextcord import Webhook

from modules.error_logging import error_constants

"""
Logging utils. Sends errors to log and to a specific private webhook used for BBN errors and command usage.
Used by all modules.
"""

webhook_url = os.getenv("WEBHOOK_URL")
webhook = None
session = None


async def open_session():
    global session, webhook
    session = aiohttp.ClientSession()
    if webhook_url:
        webhook = Webhook.from_url(webhook_url, session=session)


def log_to_file(filename: str, text: str):
    """Appends the message to the log file"""
    with open(filename, "a") as f:
        f.write(f"[ {datetime.now().strftime('%m-%d-%Y, %H:%M:%S')} ] {text}\n\n")


async def send_to_webhook(text: str):
    """Send log to webhook"""
    if webhook:
        await webhook.send(text)
    log_to_file(error_constants.ERROR_WEBHOOKFILE, text)


def log_caught_error(error: BaseException, where: str) -> None:
    """Write an error the code caught and carried on from to the error log (see ~errorlog).

    For the few places that must keep going after any error, like a command that has
    already deleted a channel and still has to report what happened to its sheet tab."""
    trace = "".join(traceback.format_exception(error))
    text = f"Caught in {where}:\n{trace}"
    print_with_timestamp(text)
    log_to_file(error_constants.ERROR_LOGFILE, text)


def print_with_timestamp(text: str) -> None:
    """Print the message to the console, with the current time"""
    print(f"[ {datetime.now().strftime('%m-%d-%Y, %H:%M:%S')} ] {text}")


async def log_command(command: str, guild, channel, author: str) -> None:
    """Log the command used, what channel it's in, and who used it"""
    if not hasattr(guild, "name"):
        text = f"Received `{command}` from `{author}` in DMs"
    else:
        text = f"Received `{command}` from `{author}` in `{guild.name}` : `#{channel.name}`"
    print_with_timestamp(text)
    try:
        await send_to_webhook(text)
    except Exception:  # noqa: BLE001 - logging a command must never stop the command
        print("Webhook failed")


async def close_session():
    if session:
        await session.close()
