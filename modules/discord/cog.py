import io

import aiohttp
import emoji
import nextcord
from nextcord.ext import commands

from utils import command_predicates, discord_utils, paging_utils

"""
Discord module. Functions and commands related specifically to discord functionality, that does not intersect with any other modules.
For example, pinning/unpinning messages, or getting statistics for a server.
"""

# ~listpins shows this many pins per page.
PINS_PER_PAGE = 10
# Characters of each pin's text shown in ~listpins.
PIN_PREVIEW_LENGTH = 100


IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def is_image(attachment: nextcord.Attachment) -> bool:
    """Whether Discord would show this attachment as an image."""
    if attachment.content_type:
        return attachment.content_type.startswith("image/")
    return attachment.filename.lower().endswith(IMAGE_EXTENSIONS)


def pin_header(number: int, pin: nextcord.Message) -> str:
    """First line of pin, with number, jump link, author, date and how many files it has."""
    header = (
        f"**{number}.** [Jump]({pin.jump_url}) · {pin.author.display_name} · "
        f"<t:{int(pin.created_at.timestamp())}:d>"
    )
    if pin.attachments:
        header += f" · 📎 {len(pin.attachments)}"
    return header


def pin_preview(pin: nextcord.Message) -> str:
    """The start of a pin's text on one line, or what it holds if it has no text."""
    text = " ".join(pin.content.split())
    if not text:
        if pin.attachments:
            first = pin.attachments[0]
            kind = "image" if is_image(first) else "file"
            name = nextcord.utils.escape_markdown(first.filename)
            return f"*({kind}: {name})*"
        if pin.embeds:
            return "*(embed)*"
        return "*(no text)*"
    if len(text) > PIN_PREVIEW_LENGTH:
        text = text[: PIN_PREVIEW_LENGTH - 1].rstrip() + "…"
    # Keep a preview from opening formatting that runs into the next line
    return nextcord.utils.escape_markdown(text)


def pin_pages(channel_name: str, pins: list[nextcord.Message]) -> list[nextcord.Embed]:
    """The ~listpins reply"""
    lines = [
        f"{pin_header(number, pin)}\n{pin_preview(pin)}"
        for number, pin in enumerate(pins, start=1)
    ]
    chunks = [
        lines[i : i + PINS_PER_PAGE] for i in range(0, len(lines), PINS_PER_PAGE)
    ] or [[]]

    count = f"{len(pins)} pinned message{'' if len(pins) == 1 else 's'}"
    embeds = []
    for number, chunk in enumerate(chunks, start=1):
        embed = discord_utils.create_embed()
        embed.title = f"Pins in #{channel_name}"[:256]
        embed.description = "\n\n".join(chunk) or "There are no pinned messages here."
        footer = count
        if len(chunks) > 1:
            footer += f" • Page {number}/{len(chunks)}"
        embed.set_footer(text=footer)
        embeds.append(embed)
    return embeds


class DiscordCog(commands.Cog, name="Discord"):
    """
    Commands for generic discord things.
    """

    def __init__(self, bot):
        self.bot = bot

    ####################
    # PINNING COMMANDS #
    ####################

    @commands.command(name="pin")
    async def pin(self, ctx: commands.Context, to_delete: str = ""):
        """Pin a message (Either reply to the message, or it auto pins the message above)

        If the message is already pinned, just unpins and repins (brings it to top of pins).

        If you say delete after the command, it deletes original message that called the command.

        Usage: `~pin` (as reply to message)
        Usage: `~pin` (to just pin the last message)
        Usage: `~pin del` (to pin the message and also delete the msg)
        """
        if not ctx.message.reference:
            channel_history = [
                message async for message in ctx.message.channel.history(limit=2)
            ]
            message = channel_history[-1]
        else:
            message = await ctx.fetch_message(ctx.message.reference.message_id)

        embed_or_none = await discord_utils.pin_message(message)

        # Error pinning, send error message to user
        if embed_or_none is not None:
            await discord_utils.send_message(ctx, embed_or_none)
        else:
            await message.add_reaction(emoji.emojize(":pushpin:"))
            await ctx.message.add_reaction(emoji.emojize(":check_mark_button:"))

        try:
            if to_delete.lower()[0:3] == "del":
                await ctx.message.delete()
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Unable to delete original message. Do I have `manage_messages` permissions?",
            )
            return

    @commands.command(name="pinme")
    async def pinme(self, ctx: commands.Context):
        """Pins the message that called it.

        Usage: `~pinme Message`
        """
        embed_or_none = await discord_utils.pin_message(ctx.message)
        # Error pinning, send error message to user
        if embed_or_none is not None:
            await discord_utils.send_message(ctx, embed_or_none)
        else:
            await ctx.message.add_reaction(emoji.emojize(":pushpin:"))

    @commands.command(name="unpin")
    async def unpin(
        self, ctx: commands.Context, num_to_unpin: int = 1, delete_argument: str = ""
    ):
        """Unpins a specific message from a channel, or a given number of pins.

        If `delete` is passed in as the last argument, it deletes the original message that called the command and
        no bot messages are sent.

        Usage: `~unpin 2` (unpins latest 2 pins)
        Usage: `~unpin` (as a reply to pinned message)
        Usage: `~unpin 3 delete` (unpins latest 3 pins and deletes command message)
        """
        embed = discord_utils.create_embed()

        to_delete = False  # Use this to decide whether to delete extra messages or not
        if delete_argument.lower()[0:3] in ["del", "delete"]:
            to_delete = True

        if not isinstance(num_to_unpin, int) or num_to_unpin < 1:
            embed = discord_utils.create_no_argument_embed(
                "number of messages to unpin"
            )
            await discord_utils.send_message(ctx, embed)
            return

        pins = await ctx.message.channel.pins()
        messages_to_unpin = []

        reply = False
        # If unpin is in direct reply to another message, unpin only that message
        if ctx.message.reference:
            reply = True
            orig_msg = ctx.message.reference.resolved
            if not orig_msg.pinned:
                await discord_utils.send_failure(
                    ctx,
                    f"The linked message [Msg]({orig_msg.jump_url}) has not been pinned, there's nothing to unpin.",
                )
                return
            messages_to_unpin.append(orig_msg)
        # Else unpin the last X messages
        else:
            if num_to_unpin < len(pins):
                messages_to_unpin = pins[:num_to_unpin]
            # If too many messages to unpin, just unpin all
            else:
                messages_to_unpin = pins

        description_to_send = []
        for i, pin in enumerate(messages_to_unpin):
            try:
                await pin.unpin()
                await pin.remove_reaction(emoji.emojize(":pushpin:"), ctx.me)

                description_to_send.append(f"- [Message {i + 1}]({pin.jump_url})")

            except nextcord.Forbidden:
                await discord_utils.send_failure(
                    ctx,
                    "I do not have permissions to unpin that message. Please check my perms and try again?",
                )
                return

        embed.add_field(
            name="Success",
            value=f"Unpinned {'the most recent' if not reply else ''} {len(messages_to_unpin) if len(messages_to_unpin) != 1 else ''} {'messages' if len(messages_to_unpin) != 1 else 'message'}\n"
            f"{''.join(description_to_send)}",
            inline=False,
        )
        if to_delete:
            await ctx.message.delete()
        else:
            await discord_utils.send_message(ctx, embed)
            await ctx.message.add_reaction(emoji.emojize(":check_mark_button:"))

    @commands.command(name="lspin", aliases=["lspins", "listpin", "listpins"])
    async def listpin(self, ctx: commands.Context):
        """Lists the pinned messages in the current channel, newest first

        Each pin shows who posted it, when, how many files it has (📎),
        and the start of its text.
        Long lists are split into pages with ◀ ▶ buttons.

        Usage: `~listpins`
        """
        pins = await ctx.message.channel.pins()
        await paging_utils.send_pages(ctx, pin_pages(ctx.message.channel.name, pins))

    #######################
    # STATISTICS COMMANDS #
    #######################

    @command_predicates.is_verified()
    @commands.command(name="stats")
    async def stats(self, ctx: commands.Context):
        """Get server stats

        Permission Category : Verified Roles only.
        Usage: `~stats`
        """
        embed = discord_utils.create_embed()

        guild = ctx.guild

        embed.add_field(name="Members", value=f"{guild.member_count}", inline=False)
        embed.add_field(name="Roles", value=f"{len(guild.roles)}", inline=False)
        embed.add_field(
            name="Regular emoji (limit)",
            value=f"{sum(1 for emoji in guild.emojis if not emoji.animated)} ({guild.emoji_limit})",
            inline=False,
        )

        embed.add_field(
            name="Animated emoji (limit)",
            value=f"{sum(1 for emoji in guild.emojis if emoji.animated)} ({guild.emoji_limit})",
            inline=False,
        )

        embed.add_field(
            name="Categories/Channels/VCs (limit)",
            value=f"{len(guild.channels)} (500)",
            inline=False,
        )

        embed.add_field(
            name="Categories", value=f"{len(guild.categories)}", inline=False
        )
        embed.add_field(
            name="Text Channels", value=f"{len(guild.text_channels)}", inline=False
        )
        embed.add_field(
            name="Voice Channels", value=f"{len(guild.voice_channels)}", inline=False
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="catstats")
    async def catstats(self, ctx: commands.Context, cat_name: str = ""):
        """Get category stats

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~catstats` (current category)
        Usage: `~catstats "Cat Name"` (Named category)
        """
        embed = discord_utils.create_embed()

        if cat_name == "":
            cat = ctx.message.channel.category
        else:
            cat = await discord_utils.find_category(ctx, cat_name)

        if cat is None:
            await discord_utils.send_failure(
                ctx,
                f"I cannot find category `{cat_name}`. Perhaps check your spelling and try again.",
            )
            return

        embed.add_field(name="Category Name", value=f"{cat.name}", inline=False)
        embed.add_field(
            name="Text Channels", value=f"{len(cat.text_channels)}", inline=False
        )
        embed.add_field(
            name="Voice Channels", value=f"{len(cat.voice_channels)}", inline=False
        )
        await discord_utils.send_message(ctx, embed)

    ##################
    # EMOJI COMMANDS #
    ##################

    @commands.command(
        name="listreacts",
        aliases=[
            "lsreacts",
            "listreact",
            "lsreact",
            "listreactions",
            "lsreactions",
            "listreaction",
            "lsreaction",
        ],
    )
    async def listreacts(self, ctx: commands.Context):
        """List all reactions made to a given message

        Usage: `~listreacts` (as a reply to a message)
        """
        embed = discord_utils.create_embed()

        if not ctx.message.reference:
            await discord_utils.send_failure(
                ctx,
                "Command `~listreacts` can only be called as a reply to another message.",
            )
            return
        else:
            message = await ctx.fetch_message(ctx.message.reference.message_id)

        embed_message = ""
        for reaction in message.reactions:
            embed_message = (
                embed_message
                + "\n"
                + f" {reaction.emoji} - {' : '.join([user.mention async for user in reaction.users()])}"
            )

        embed.add_field(
            name=f"Reactions to message = {len(message.reactions)}",
            value=embed_message,
        )
        await discord_utils.send_message(ctx, embed)

    @commands.command(name="listemoji", aliases=["lsemoji", "listemojis", "lsemojis"])
    async def listemoji(self, ctx: commands.Context):
        """List all emojis in a server

        Usage: `~listemojis`
        """
        embed = discord_utils.create_embed()
        embed.add_field(
            name=f"Emoji in {ctx.guild.name}",
            value=f"{chr(10).join([f'{emoji} - {emoji.name} - {emoji.id}' for emoji in ctx.guild.emojis])}",
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="steal")
    async def steal(
        self,
        ctx: commands.Context,
        *emojis: nextcord.Emoji | nextcord.PartialEmoji,
    ):
        """Steals an emote from another server and uploads it to this server with the same name.

        Permission Category : Verified Roles only.
        Usage: `~steal :emote1: :emote2:`
        """
        embed = discord_utils.create_embed()

        for to_steal in emojis:
            url = str(to_steal.url)
            name = to_steal.name
            async with (
                aiohttp.ClientSession() as ses,
                ses.get(url) as r,
            ):
                try:
                    img_or_gif = io.BytesIO(await r.read())
                    b_value = img_or_gif.getvalue()
                    try:
                        to_steal = await ctx.guild.create_custom_emoji(
                            image=b_value, name=name
                        )

                        embed.add_field(
                            name="Success",
                            value=f"Added {to_steal} with name {to_steal.name}",
                        )
                        await ses.close()
                    except nextcord.Forbidden:
                        embed.add_field(
                            name="Failed",
                            value=f"Error adding `:{name}:` to server. Do I have the correct permissions to manage emotes in this server?",
                        )
                        await ses.close()
                    except nextcord.HTTPException:
                        embed.add_field(
                            name="Failed",
                            value=f"Could not add `:{name}:` to server. Do you have any emote slots left?",
                        )
                        await ses.close()
                except aiohttp.ClientError:
                    embed.add_field(
                        name="Failed",
                        value=f"Could not find emote `:{name}:`.",
                    )
        await discord_utils.send_message(ctx, embed)

    #####################
    # UNCATEGORIZED /   #
    # TO BE CATEGORIZED #
    #####################

    @command_predicates.is_solver()
    @commands.command(name="delete")
    async def delete(self, ctx: commands.Context, to_delete: str = ""):
        """Delete a message sent by me and only me by replying to it with `~delete`.

        If you say del after the command, it deletes the original message that called the command too.

        Permission Category : Solver Roles only.
        Usage: `~delete` (as a reply to a bot message)
        Usage: `~delete del` (delete both the bot message and the command message)
        """

        if not ctx.message.reference:
            await discord_utils.send_failure(
                ctx,
                "Command `~delete` can only be called as a reply to a message sent by me.",
            )
            return

        try:
            referenced_message = await ctx.channel.fetch_message(
                ctx.message.reference.message_id
            )
        except nextcord.NotFound:
            await discord_utils.send_failure(
                ctx,
                "I couldn't find the message you're replying to. It may have been deleted already.",
            )
            return
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "I don't have permission to access that message.",
            )
            return

        if referenced_message.author.id != self.bot.user.id:
            await discord_utils.send_failure(
                ctx,
                "I can only delete messages that I sent myself.",
            )
            return

        try:
            await referenced_message.delete()
            await ctx.message.add_reaction(emoji.emojize(":check_mark_button:"))
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "I don't have permission to delete that message. Do I have `manage_messages` permissions?",
            )
            return
        except nextcord.NotFound:
            await discord_utils.send_failure(
                ctx,
                "The message was already deleted.",
            )
            return

        try:
            if to_delete.lower()[:3] == "del":
                await ctx.message.delete()
        except nextcord.Forbidden:
            # Silent fail for command deletion since the main action succeeded
            pass


def setup(bot):
    bot.add_cog(DiscordCog(bot))
