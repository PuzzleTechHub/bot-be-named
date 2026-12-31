import asyncio
import contextlib
import os
import re
import shutil

import googleapiclient
import httplib2
import nextcord
from googleapiclient import discovery
from nextcord.ext import commands
from nextcord.ext.tasks import loop

import constants
import database
from utils import (
    command_predicates,
    discord_utils,
    embed_utils,
    google_utils,
    logging_utils,
    sheet_utils,
    sheets_constants,
)

"""
Sheets module. Useful for any sheet related commands.
Required to allow Lion/Hydra commands.
"""


# ~downloadsheet saves the sheet here before sending it. The sheet's own title can hold
# "/" or "..", so it only names the file in Discord.
DOWNLOAD_DIR = "saved_sheets"
DOWNLOAD_PATH = os.path.join(DOWNLOAD_DIR, "sheet.xlsx")
# Excel does not like Google Sheet exports, most of the time.
DOWNLOAD_NOTE = (
    "Please open this file in Google Sheets (File > Import > Upload). "
    "Excel may not open this file correctly."
)


def download_filename(title: str) -> str:
    """The sheet's title as a file name. Characters Windows doesn't allow in file names
    become "_"."""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", title).strip(" .")
    return f"{name or 'sheet'}.xlsx"


class SheetsCog(commands.Cog, name="Sheets"):
    """
    Useful for any sheet related commands.
    """

    def __init__(self, bot):
        self.bot = bot
        self.lock = asyncio.Lock()
        self.gdrive_credentials = google_utils.get_gdrive_credentials()
        self.gspread_client = google_utils.create_gspread_client()

    # Reload the google sheet every hour
    @commands.Cog.listener()
    async def on_ready(self):
        """When discord is connected"""
        if not self.prune_tethers.is_running():
            self.prune_tethers.start()

    @command_predicates.is_solver()
    @commands.command(
        name="addtether",
        aliases=["editsheettether", "tether", "edittether", "addsheettether"],
    )
    async def addsheettether(self, ctx: commands.Context, sheet_key_or_link: str):
        """Tethers a sheet to the current category.

        For any Google sheets commands, a tether to either category or channel (See `~chantether`) is necessary.

        See also `~sheetcrab` and `~sheethydra`.

        Permission Category : Solver Roles only.
        Usage: `~tether SheetLink`
        """
        embed = embed_utils.create_embed()

        if ctx.channel.category is None:
            await discord_utils.send_failure(
                ctx,
                f"Sorry, tether is used for categories, there is no category for this channel. "
                f"Consider adding a category to this channel or using `{ctx.prefix}chantether`",
            )
            return

        proposed_sheet = await asyncio.to_thread(
            sheet_utils.addsheettethergeneric,
            self.gspread_client,
            sheet_key_or_link,
            ctx.guild,
            ctx.channel.category,
        )

        if proposed_sheet:
            embed.add_field(
                name="Success",
                value=f"The category **{ctx.channel.category.name}** is now tethered to the "
                f"[Google sheet at link]({proposed_sheet.url})",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
        # If we can't open the sheet, send an error and return
        else:
            await discord_utils.send_failure(
                ctx,
                "Sorry, we can't find a sheet there. "
                "Did you forget to set your sheet as 'Anyone with the link can edit'?",
            )
            return

    @command_predicates.is_solver()
    @commands.command(
        name="chantether",
        aliases=[
            "channeltether",
            "editchantether",
            "addchantether",
            "addchannelsheettether",
            "editthreadtether",
            "addthreadtether",
            "threadtether",
        ],
    )
    async def addchannelsheettether(
        self, ctx: commands.Context, sheet_key_or_link: str
    ):
        """Tethers a sheet to the current channel/thread

        For any Google sheets commands, a tether to either category (See `~tether`) or channel is necessary.

        See also `~sheetcrab` and `~sheethydra`.

        Permission Category : Solver Roles only.
        Usage: `~chantether SheetLink`
        """
        embed = embed_utils.create_embed()

        proposed_sheet = await asyncio.to_thread(
            sheet_utils.addsheettethergeneric,
            self.gspread_client,
            sheet_key_or_link,
            ctx.guild,
            ctx.channel,
        )

        if proposed_sheet:
            embed.add_field(
                name="Success",
                value=f"The channel {ctx.channel.mention} is now tethered to the "
                f"[Google sheet at link]({proposed_sheet.url})",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
        # If we can't open the sheet, send an error and return
        else:
            await discord_utils.send_failure(
                ctx,
                "Sorry, we can't find a sheet there. "
                "Did you forget to set your sheet as 'Anyone with the link can edit'?",
            )
            return

    @command_predicates.is_solver()
    @commands.command(
        name="removetether",
        aliases=[
            "deletetether",
            "untether",
            "deltether",
            "removetetherhydra",
            "deltetherhydra",
        ],
    )
    async def removesheettether(self, ctx: commands.Context):
        """Remove the Category or Channel tethering to the sheet.

        If a channel tether and a category tether both exist, the channel tether will always be removed first.
        See also `~tether` and `~sheetcrab` and `~sheethydra`.

        Permission Category : Solver Roles only.
        Usage: `~removetether`
        """
        embed = embed_utils.create_embed()

        curr_cat = ctx.message.channel.category
        curr_chan = ctx.message.channel
        in_thread = await discord_utils.is_thread(ctx, curr_chan)

        curr_chan_or_cat_row, tether_type = await asyncio.to_thread(
            sheet_utils.find_channel_tether, curr_chan
        )

        # If the tethering exists, remove it from the sheet.
        if curr_chan_or_cat_row is not None:
            sheet_link = curr_chan_or_cat_row.sheet_link
            await asyncio.to_thread(
                database.delete_tether, curr_chan_or_cat_row.channel_or_cat_id
            )
            if tether_type == sheets_constants.THREAD:
                embed.add_field(
                    name="Success",
                    value=f"{ctx.channel.mention}'s tether to [sheet]({sheet_link}) has been removed!",
                    inline=False,
                )
            elif tether_type == sheets_constants.CHANNEL and in_thread:
                embed.add_field(
                    name="Success",
                    value=f"{ctx.channel.parent.mention}'s tether to [sheet]({sheet_link}) has been removed!",
                    inline=False,
                )
            elif tether_type == sheets_constants.CHANNEL:
                embed.add_field(
                    name="Success",
                    value=f"{ctx.channel.mention}'s tether to [sheet]({sheet_link}) has been removed!",
                    inline=False,
                )
            elif tether_type == sheets_constants.CATEGORY:
                embed.add_field(
                    name="Success",
                    value=f"The category **{ctx.channel.category}**'s tether to [sheet]({sheet_link}) has been removed!",
                    inline=False,
                )
            # Else: Generic catch
            else:
                embed.add_field(
                    name="Success",
                    value=f"The tether to [sheet]({sheet_link}) has been removed!",
                    inline=False,
                )
            await discord_utils.send_message(ctx, embed)
        elif curr_cat is None:
            await discord_utils.send_failure(
                ctx,
                f"The channel {curr_chan.mention} is not tethered to any Google sheet.",
            )
            return
        else:
            await discord_utils.send_failure(
                ctx,
                f"The category **{curr_cat}** or the channel {curr_chan.mention} "
                f"are not tethered to any Google sheet.",
            )
            return

    @command_predicates.is_bot_owner_or_admin()
    @commands.command(
        name="prunetethers",
    )
    async def prunetethers(self, ctx: commands.Context):
        """Remove all tethers from channels that no longer exist

        See also : ~addtether

        Permission Category : Admin or Bot Owner only.
        Usage: `~prunetethers`
        """
        embed = embed_utils.create_embed()

        to_delete = await self.prune_tethers()

        embed.add_field(
            name="Success",
            value=f"**{len(to_delete)}** tethers deleted.",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_solver()
    @commands.command(
        name="showtether",
        aliases=["showsheettether", "displaysheettether", "displaytether"],
    )
    async def displaysheettether(self, ctx: commands.Context):
        """Find the sheet the category is current tethered too

        Permission Category : Solver Roles only.
        Usage: `~showtether`
        """
        embed = embed_utils.create_embed()

        curr_cat = ctx.message.channel.category
        curr_chan = ctx.message.channel
        in_thread = await discord_utils.is_thread(ctx, curr_chan)

        curr_chan_or_cat_row, tether_type = await asyncio.to_thread(
            sheet_utils.find_channel_tether, curr_chan
        )

        if curr_chan_or_cat_row is not None:
            curr_sheet_link = curr_chan_or_cat_row.sheet_link
            if tether_type == sheets_constants.THREAD:
                embed.add_field(
                    name="Result",
                    value=f"The channel {curr_chan.mention} is currently tethered to the "
                    f"[Google sheet at link]({curr_sheet_link})",
                    inline=False,
                )
            elif tether_type == sheets_constants.CHANNEL and in_thread:
                embed.add_field(
                    name="Result",
                    value=f"The channel {curr_chan.parent.mention} is currently tethered to the "
                    f"[Google sheet at link]({curr_sheet_link})",
                    inline=False,
                )
            elif tether_type == sheets_constants.CHANNEL:
                embed.add_field(
                    name="Result",
                    value=f"The channel {curr_chan.mention} is currently tethered to the "
                    f"[Google sheet at link]({curr_sheet_link})",
                    inline=False,
                )
            elif tether_type == sheets_constants.CATEGORY:
                embed.add_field(
                    name="Result",
                    value=f"The category **{curr_cat}** is currently tethered to the "
                    f"[Google sheet at link]({curr_sheet_link})",
                    inline=False,
                )
            # Generic catch
            else:
                embed.add_field(
                    name="Result",
                    value=f"There is a tether to [Google sheet at link]({curr_sheet_link})",
                    inline=False,
                )
            await discord_utils.send_message(ctx, embed)
        elif curr_cat is None:
            await discord_utils.send_failure(
                ctx,
                f"The channel {curr_chan.mention} is not tethered to any Google sheet.",
            )
            return
        else:
            await discord_utils.send_failure(
                ctx,
                f"Neither the category **{curr_cat}** nor the channel {curr_chan.mention} "
                f"are tethered to any Google sheet.",
            )
            return

    @command_predicates.is_solver()
    @commands.command(name="downloadsheet", aliases=["savesheet"])
    async def downloadsheet(self, ctx: commands.Context, sheet_url=None):
        """Download the channel/category's currently tethered sheet. You can supply a URL or it will
        use the currently tethered sheet.

        Permission Category : Solver Roles only.
        Usage: `~savesheet`
        """
        if sheet_url is None:
            tether_db_result, _ = await asyncio.to_thread(
                sheet_utils.find_channel_tether, ctx.channel
            )
            if tether_db_result is None:
                if ctx.channel.category is None:
                    where = f"{ctx.channel.mention}"
                else:
                    where = (
                        f"{ctx.channel.mention} or the "
                        f"**{ctx.channel.category.name}** category"
                    )
                await discord_utils.send_failure(
                    ctx,
                    f"There is no sheet tethered to {where}. You'll need to supply a sheet link "
                    f"for me to download.",
                )
                return
            sheet_url = tether_db_result.sheet_link

        sheet = await asyncio.to_thread(
            sheet_utils.get_sheet_from_key_or_link, self.gspread_client, sheet_url
        )
        if sheet is None:
            await discord_utils.send_failure(
                ctx,
                "I can't find that sheet. Are you sure the link is a valid sheet with permissions set to "
                "'Anyone with the link can edit'?",
            )
            return

        def export_sheet():
            http = self.gdrive_credentials.authorize(httplib2.Http())
            service = discovery.build("drive", "v3", http=http)
            request = service.files().export_media(
                fileId=sheet.id, mimeType=sheets_constants.MIMETYPE
            )
            return request.execute()

        # The export can take a while for big sheets, so say it has started
        progress_embed = embed_utils.create_embed()
        progress_embed.add_field(
            name="Download in Progress",
            value=f"Downloading **{sheet.title}**. Please wait...",
            inline=False,
        )
        progress_msg = (await discord_utils.send_message(ctx, progress_embed))[0]
        try:
            await self._send_sheet(ctx, sheet, export_sheet)
        finally:
            with contextlib.suppress(nextcord.HTTPException):
                await progress_msg.delete()

    async def _send_sheet(self, ctx, sheet, export_sheet):
        """The rest of ~downloadsheet: export the sheet and send it as a file."""
        try:
            response = await asyncio.to_thread(export_sheet)
        except googleapiclient.errors.HttpError:
            await discord_utils.send_failure(
                ctx,
                "Sorry, your sheet is too large and cannot be downloaded.",
            )
            return

        if len(response) > constants.HARDCODED_FILE_SIZE:
            await discord_utils.send_failure(
                ctx,
                f"Sorry, your sheet is {len(response) / constants.BYTES_TO_MEGABYTES:.2f}MB big, "
                "but I can only send files of up to "
                f"{constants.HARDCODED_FILE_SIZE / constants.BYTES_TO_MEGABYTES:.2f}MB.",
            )
            return

        def save_sheet():
            if os.path.exists(DOWNLOAD_DIR):
                shutil.rmtree(DOWNLOAD_DIR)
            os.mkdir(DOWNLOAD_DIR)
            with open(DOWNLOAD_PATH, "wb") as sheet_file:
                sheet_file.write(response)

        async with self.lock:
            await asyncio.to_thread(save_sheet)
            await ctx.send(
                embed=embed_utils.create_success_embed(DOWNLOAD_NOTE),
                file=nextcord.File(
                    DOWNLOAD_PATH, filename=download_filename(sheet.title)
                ),
            )

    async def _is_deleted(self, guild: nextcord.Guild, channel_id: int) -> bool:
        """Whether Discord says the channel or thread no longer exists. Archived threads do,
        and so do channels the bot can't see. If Discord can't tell us, assume it exists."""
        try:
            await guild.fetch_channel(channel_id)
        except nextcord.NotFound:
            return True
        except (nextcord.HTTPException, nextcord.InvalidData) as e:
            logging_utils.print_with_timestamp(
                f"Keeping tether at {guild.id} - {channel_id}, couldn't check it: {e}"
            )
        return False

    @loop(hours=12)
    async def prune_tethers(self):
        """Function which runs periodically to remove all tethers to channels which have been deleted"""
        listresults = await asyncio.to_thread(database.get_all_tethers)
        to_delete = []
        not_in_server = set()
        for x in listresults:
            serv = x.server_id
            chan = x.channel_or_cat_id
            botguilds = [guild.id for guild in self.bot.guilds]
            if serv == 0:
                pass
            elif serv not in botguilds and serv != 0:
                not_in_server.add(serv)
            else:
                serverguild = next(g for g in self.bot.guilds if g.id == serv)
                # Don't delete server tethers
                if chan != serv:
                    chan_cat_threads = serverguild.channels + serverguild.threads
                    chan_cat_threads_id = [x.id for x in chan_cat_threads]
                    # The bot only knows about active threads, so ask Discord about the rest
                    if chan not in chan_cat_threads_id and await self._is_deleted(
                        serverguild, chan
                    ):
                        to_delete.append((serv, chan))

        logging_utils.print_with_timestamp(
            "Server not in bot for these channels... Probably running the test version of the bot"
        )
        print(list(not_in_server))

        print()
        for x in to_delete:
            await asyncio.to_thread(database.delete_tether, x[1])
            print(f"Deleting tether at {x[0]} - {x[1]}")
        return to_delete


def setup(bot):
    bot.add_cog(SheetsCog(bot))
