import asyncio
import contextlib
import os
import sys

import nextcord
from nextcord.ext import commands

from modules.error_logging import error_constants
from modules.error_logging.error_handling import ErrorHandler
from utils import command_predicates, discord_utils, embed_utils

"""
Error logging module.
Handles all the errors in the bot gracefully. Prints errors on respective bot log channels as well as private bot webhook.
See also logging_utils
Code copied/adapted from Denvercoder1's professor-vector-discord-bot - https://github.com/DenverCoder1/professor-vector-discord-bot
"""


class ErrorLogCog(commands.Cog):
    """
    Handle all errors.
    """

    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="errorlog")
    @command_predicates.is_bot_owner_or_admin()
    async def errorlog(self, ctx: commands.Context, num_lines: int = 50):
        """Shows errors in reverse chronological order

        Permission Category : Admin or Bot Owner only.
        Usage: `~errorlog`
        """
        if not await asyncio.to_thread(os.path.exists, error_constants.ERROR_LOGFILE):
            embed = embed_utils.create_embed()
            embed.add_field(
                name="Error!",
                value="Is this an error? Is it a blessing in disguise? I don't know, but there have been "
                "no errors since I've last started!",
            )
            await discord_utils.send_message(ctx, embed)
            return

        def read_log():
            with open(error_constants.ERROR_LOGFILE) as f:
                return f.readlines()

        lines = await asyncio.to_thread(read_log)
        last_n_lines = "".join(lines[-num_lines:])
        # Trim the length of the log messages
        if len(last_n_lines) > 1990:
            last_n_lines = f"...\n{last_n_lines[-1990:]}"
        await ctx.send(f"```{last_n_lines}```")


# Events whose first argument has the channel to tell, i.e., ctx or the message
MESSAGE_EVENTS = {
    "on_message",
    "on_message_discarded",
    "message",
    "message_discarded",
    "on_command_error",
}


async def on_error(event, *args, **kwargs):
    """When an event handler raises, log the error. For a message, also tell its channel."""
    for argsx in args:
        print(f"Printing from on_error: {argsx}")
    _, error, _ = sys.exc_info()
    first_arg = args[0] if args else None
    if event in MESSAGE_EVENTS:
        msg = "**Error while handling a message**"
    else:
        msg = f"An error occurred during an event and was not reported: {event}"
    user_error = ErrorHandler(first_arg, error, msg).handle_error()

    channel = getattr(first_arg, "channel", None)
    if event not in MESSAGE_EVENTS or not user_error or channel is None:
        return
    embed = embed_utils.create_embed()
    embed.add_field(name="Error!", value=user_error, inline=False)
    # The error is logged already, and the channel may not let us post
    with contextlib.suppress(nextcord.HTTPException):
        await channel.send(embed=embed)


async def on_command_error(ctx: commands.Context, error):
    """When a command exception is raised, log it in err.log and bot log channel"""
    details = f"**Error while running command**\n'''\n{ctx.message.clean_content}\n'''"
    handler = ErrorHandler(ctx.message, error, details, ctx)
    user_error = handler.handle_error()
    if user_error:
        embed = embed_utils.create_embed()
        embed.add_field(name="Error!", value=user_error, inline=False)
        handler.add_details(embed)
        await discord_utils.send_message(ctx, embed)
    else:
        print("on_command_error has no user_error")


def setup(bot):
    bot.add_cog(ErrorLogCog(bot))
    bot.on_error = on_error
    bot.on_command_error = on_command_error
