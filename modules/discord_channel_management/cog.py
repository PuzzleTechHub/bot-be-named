import asyncio

import nextcord
from nextcord.ext import commands

from utils import (
    command_predicates,
    discord_utils,
    sheet_utils,
    sheets_constants,
    solved_utils,
)

"""
Discord Channel management module. Bundle of all discord functions and commands related to managing a specific discord channel and managing it.

Code copied/adapted from DenverCoder1's  professor-vector-discord-bot repo - https://github.com/DenverCoder1/professor-vector-discord-bot
"""


class DiscordChannelManagementCog(commands.Cog, name="Discord Channel Management"):
    """
    For managing channels on discord.
    """

    def __init__(self, bot):
        self.bot = bot

    ####################
    # CHANNEL COMMANDS #
    ####################

    @command_predicates.is_verified()
    @commands.command(name="movechan", aliases=["movechannel"])
    async def movechannel(
        self,
        ctx: commands.Context,
        category_name: str,
        *args: nextcord.TextChannel | str,
    ):
        """Command to move channels to category with given name

        The category can be its name, its ID or its mention (`<#ID>`).

        Note that channels may be mentioned or named, but a channel is named "all", then it must be mentioned to avoid issues.

        Permission Category : Verified Roles only.
        Usage: `~movechannel "CatA"` (Moves current channel to CatA)
        Usage: `~movechannel "CatA" #chan1 "chan2" "chan3"` (Moves all listed channels to CatA. Note - This does not move current channel unless listed)
        Usage: `~movechannel "CatA" all` (Moves all channels in current category to CatA.)
        """
        embed = discord_utils.create_embed()

        # get current channel
        channel = ctx.channel
        # get new category
        new_category = await discord_utils.find_category(ctx, category_name)

        if new_category is None:
            await discord_utils.send_failure(
                ctx,
                f"Could not find category `{category_name}`",
            )
            return

        channels_to_move = []

        # No arg given. Move only current channel
        if len(args) == 0:
            channels_to_move.append(channel)
        # Only one arg given, "All". Move all channels in category
        elif len(args) == 1 and args[0] == "all":
            for chan in ctx.channel.category.channels:
                channels_to_move.append(chan)
        # One or more args given. All processed as channels.
        else:
            # Process as N channels then add
            for unclean_chan in args:
                if isinstance(unclean_chan, nextcord.TextChannel):
                    chan = unclean_chan
                else:
                    embed.add_field(
                        name="Error Finding Channel!",
                        value=f"Could not find channel `{unclean_chan}`. Perhaps check your spelling and try again.",
                        inline=False,
                    )
                    continue
                channels_to_move.append(chan)

        # Strip duplicates
        duplicates = [
            chan for chan in channels_to_move if channels_to_move.count(chan) > 1
        ]
        channels_to_move = list(set(channels_to_move))

        # Identify channels already in category
        channels_already_in_category = [
            chan for chan in channels_to_move if chan.category == new_category
        ]

        # Strip channels that are already in the new category
        channels_to_move = [
            chan for chan in channels_to_move if chan.category != new_category
        ]

        # Notify user of duplicates
        if len(duplicates) > 0:
            unique_duplicates = list(set(duplicates))
            embed.add_field(
                name="Duplicate channels!",
                value=f"The following channels were specified multiple times and will only be moved once:\n"
                f"{'\n'.join([f'- {chan.mention}' for chan in unique_duplicates])}",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)

        # Notify user of channels already in category
        if len(channels_already_in_category) > 0:
            unique_already_in_category = list(set(channels_already_in_category))
            embed = discord_utils.create_embed()
            embed.add_field(
                name="Channels already in category!",
                value=f"The following channels are already in category `{new_category.name}` and will not be moved:\n"
                f"{'\n'.join([f'- {chan.mention}' for chan in unique_already_in_category])}",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)

        # Calculate available capacity upfront
        initial_channel_count = len(new_category.channels)
        max_capacity = 50
        available_capacity = max_capacity - initial_channel_count

        embed = discord_utils.create_embed()

        # Check if category is already full
        if available_capacity == 0:
            await discord_utils.send_failure(
                ctx,
                f"Category `{new_category.name}` is already full, max limit is 50 channels!",
            )
            return

        channels_moved = []
        category_full_reached = False  # Track if we hit limit

        for chan in channels_to_move:
            if len(channels_moved) >= available_capacity:
                if not category_full_reached:
                    category_full_reached = True
                    remaining_channels = [
                        c.mention
                        for c in channels_to_move
                        if c not in channels_moved and c.category != new_category
                    ]
                    if remaining_channels:
                        embed.add_field(
                            name="Failed",
                            value=f"Category `{new_category.name}` reached max limit of 50 channels.\n"
                            f"Could not move: {', '.join(remaining_channels[:10])}"
                            f"{'...' if len(remaining_channels) > 10 else ''}",
                            inline=False,
                        )
                continue

            if chan.category == new_category:
                embed.add_field(
                    name="Failed",
                    value=f"Channel {chan.mention} is already in Category `{new_category.name}`.",
                    inline=False,
                )
                continue
            if discord_utils.category_is_full(new_category):
                embed.add_field(
                    name="Failed",
                    value=f"Could not move channel {chan.mention}. Category `{new_category.name}` is already full, max limit is 50 channels.",
                    inline=False,
                )
                continue
            # Move the channels
            try:
                await chan.edit(category=new_category)
                channels_moved.append(chan)
            except nextcord.Forbidden:
                embed.insert_field_at(
                    0,
                    name="Failed",
                    value="Forbidden! Have you checked if the bot has the required permissions?",
                    inline=False,
                )
                await discord_utils.send_message(ctx, embed)
                return

            except (
                nextcord.HTTPException
            ) as e:  # If category was filled externally/some other error
                if "Maximum number of channels in category reached (50)" in str(e):
                    embed.insert_field_at(
                        0,
                        name="Failed",
                        value=f"Someone filled up category `{new_category}` while I was moving channels!",
                        inline=False,
                    )
                    await discord_utils.send_message(ctx, embed)
                else:
                    embed.insert_field_at(
                        0,
                        name="Failed",
                        value=f"Could not move channel {chan.mention}: {str(e)}",
                        inline=False,
                    )
                    await discord_utils.send_message(ctx, embed)
            continue

        if len(channels_moved) < 1:
            embed.insert_field_at(
                0,
                name="Complete!",
                value=f"Did not move any channels to `{new_category.name}`.",
                inline=False,
            )
        else:
            embed.add_field(
                name="Success",
                value=f"Moved these channels to `{new_category.name}` : {', '.join([chan.mention for chan in channels_moved])}",
                inline=False,
            )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="renamechan", aliases=["renamechannel", "renamethread"])
    async def renamechannel(
        self,
        ctx: commands.Context,
        chan_a: nextcord.TextChannel | nextcord.Thread | str,
        chan_b: nextcord.TextChannel | nextcord.Thread | str = "",
    ):
        """Changes current channel name to whatever is asked.

        Can rename threads as well.

        Note that if you use more than 2 channel renaming commands quickly, Discord automatically stops any more channel-name changes for 10 more minutes.
        Those channels will have to be renamed manually, or wait for the full 10 mins.

        Permission Category : Verified Roles only.
        Usage: `~renamechannel newname` (Renames current channel)
        Usage: `~renamechan #old-chan newname`
        """
        embed = discord_utils.create_embed()

        if chan_b == "":
            old_channel_name = ctx.channel.name
            new_channel_name = chan_a
        else:
            old_channel_name = chan_a
            new_channel_name = chan_b

        old_channel = await discord_utils.find_chan_or_thread(ctx, old_channel_name)
        if old_channel is None:
            await discord_utils.send_failure(
                ctx,
                f"Channel `{old_channel_name}` was not found.",
            )
            return

        # If user managed to tag a channel name instead of typing
        if not isinstance(new_channel_name, str):
            new_channel_name = new_channel_name.name

        try:
            # rename channel. The names come back from the rename itself, since it may
            # have waited for earlier renames of the channel.
            renamed = await discord_utils.rename_channel(
                old_channel, new_channel_name, notify=ctx
            )
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Have you checked if the bot has the required permissions?",
            )
            return

        if renamed is None:
            await discord_utils.send_failure(
                ctx, f"{old_channel.mention} is already called `{new_channel_name}`."
            )
            return
        if renamed.replaced:
            return  # A later rename replaced this one, and its message says what happened
        embed.add_field(
            name="Success",
            value=f"Renamed `{renamed.old}` to `{renamed.new}`: {old_channel.mention}!",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="makethread", aliases=["createthread"])
    async def createthread(self, ctx: commands.Context, name: str):
        """Command to create thread in same channel with given name

        Permission Category : Verified Roles only.
        Usage: `~createthread new-thread-name`
        """
        embed = discord_utils.create_embed()

        if await discord_utils.is_thread(ctx, ctx.channel):
            await discord_utils.send_failure(
                ctx,
                "Invalid! You cannot make a thread from inside another thread!",
            )
            return

        channel = await discord_utils.createthreadgeneric(
            ctx, ctx.message, ctx.channel, name
        )
        # Send status (success or fail)
        if channel:
            embed.add_field(
                name="Success",
                value=f"Created channel {channel.mention} in `{channel.category.name}`!",
            )
        else:
            embed.add_field(
                name="Failed",
                value="Forbidden! Have you checked if the bot has the required permissions?",
            )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(
        name="createchan", aliases=["makechannel", "makechan", "createchannel"]
    )
    async def createchannel(
        self,
        ctx: commands.Context,
        name: str,
        category_arg: nextcord.CategoryChannel | str = "",
    ):
        """Command to create channel in a given category. If given no category name, it defaults to current category.

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~createchannel new-channel-name` (creates new-channel-name in the category it's called from)
        Usage: `~createchannel new-channel-name "Category Name"`
        """
        embed = discord_utils.create_embed()

        category = ctx.channel.category if category_arg == "" else category_arg

        category = await discord_utils.find_category(ctx, category)

        if category is None:
            if category_arg != "":
                embed.add_field(
                    name="ERROR: Cannot find category",
                    value=f"Sorry, I cannot find a category with name {category_arg}. "
                    f"Please make sure the spelling and capitalization are correct!",
                    inline=False,
                )
                await discord_utils.send_message(ctx, embed)
                return
            else:
                embed.add_field(
                    name="ERROR: Cannot find category",
                    value=f"Sorry, I cannot find the category for the channel {ctx.channel.mention}. "
                    f"Are you sure you are in a category?",
                    inline=False,
                )
                await discord_utils.send_message(ctx, embed)
                return

        # Category channel limit
        if discord_utils.category_is_full(category):
            await discord_utils.send_failure(
                ctx,
                f"Category `{category.name}` is already full, max limit is 50 channels.",
            )
            return None
        # Server channel limit
        if discord_utils.server_is_full(category.guild):
            await discord_utils.send_failure(
                ctx,
                f"Guild `{category.guild.name}` is completely full! Max limit is 500 channels/categories/... Please contact a mod for help.",
            )
            return None

        channel = await discord_utils.createchannelgeneric(ctx.guild, category, name)
        # Send status (success or fail)
        if channel:
            embed.add_field(
                name="Success",
                value=f"Created channel {channel.mention} in `{channel.category.name}`!",
            )
        else:
            embed.add_field(
                name="Failed",
                value="Forbidden! Have you checked if the bot has the required permissions?",
            )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_bot_owner_or_admin()
    @commands.command(
        name="addroletochan",
        aliases=["addroletochannel", "chanaddrole", "grantchanrole"],
    )
    async def addroletochan(
        self,
        ctx: commands.Context,
        role: nextcord.Role | str,
        channel: nextcord.TextChannel
        | nextcord.VoiceChannel
        | nextcord.Thread
        | str
        | None = None,
    ):
        """Grant a role view access to a channel (Discord permission overwrite).
        Merges onto existing overwrites; only sets `view_channel`.
        Does not assign the role to users — use `~assignrole` for that.
        Defaults to the current channel if none is given.
        Does not work on threads; use the parent text channel instead.

        Permission Category : Admin or Bot Owner only.
        Usage: `~addroletochan @Role`
        Usage: `~addroletochan RoleName`
        Usage: `~addroletochan @Role #channel`
        Usage: `~addroletochan RoleName #channel-name`
        Usage: `~addroletochan RoleName channel-name`
        """
        embed = discord_utils.create_embed()

        role_to_add = await discord_utils.find_role(ctx, role)
        if role_to_add is None:
            await discord_utils.send_failure(
                ctx,
                f"Role `{role}` was not found. Create it first with `~assignrole`, or check spelling.",
            )
            return

        if channel is None:
            target_channel = ctx.channel
        else:
            target_channel = await discord_utils.find_chan_or_thread(ctx, channel)

        if target_channel is None:
            await discord_utils.send_failure(
                ctx,
                f"Channel `{channel}` was not found.",
            )
            return

        if isinstance(target_channel, nextcord.Thread):
            await discord_utils.send_failure(
                ctx,
                "Threads inherit permissions from their parent channel. "
                f"Run this on {target_channel.parent.mention} instead.",
            )
            return

        try:
            overwrite = target_channel.overwrites_for(role_to_add)
            overwrite.update(view_channel=True)
            await target_channel.set_permissions(role_to_add, overwrite=overwrite)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Do I have the `Manage Roles` permission?",
            )
            return

        embed.add_field(
            name="Success",
            value=f"Granted {role_to_add.mention} view access to {target_channel.mention}.",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="clonechan", aliases=["clonechannel", "chanclone"])
    async def clonechannel(
        self,
        ctx: commands.Context,
        chan_a: nextcord.TextChannel | nextcord.VoiceChannel | str,
        chan_b: str = "",
        origRoleorUser: nextcord.Role | nextcord.Member | str | None = None,
        targetRoleorUser: nextcord.Role | nextcord.Member | str | None = None,
    ):
        """Command to create channel in same category with given name.
        If user/role is specified, then syncs permissions as well.
        The channel created is just below the channel being cloned
        Works for both text and voice channels.

        If making role/user changes, both old channel and new channel is necessary.

        Permission Category : Verified Roles only.
        Usage: `~clonechannel #channel-to-clone new-channel-name`
        Usage: `~clonechannel new-channel-name` (Clones current channel)
        Usage: `~clonechannel #chan1 chan2 @roleA @userB` (clones then syncs permission of A in chan1 with B in chan2)
        """
        embed = discord_utils.create_embed()

        if chan_b == "":
            old_channel_name = ctx.channel
            new_channel_name = str(chan_a)
        else:
            old_channel_name = await discord_utils.find_chan_or_thread(ctx, chan_a)
            new_channel_name = str(chan_b)

        old_channel = await discord_utils.find_chan_or_thread(ctx, old_channel_name)

        if old_channel is None:
            await discord_utils.send_failure(
                ctx,
                f"Channel `{old_channel_name}` was not found.",
            )
            return

        if isinstance(origRoleorUser, str):
            origUser = await discord_utils.find_user(ctx, origRoleorUser)
            if origUser is None:
                origRole = await discord_utils.find_role(ctx, origRoleorUser)
                if origRole is None:
                    await discord_utils.send_failure(
                        ctx,
                        f"Role/User `{origRoleorUser}` does not exist. Please use @ to tag them.",
                    )
                    return
                else:
                    origRoleorUser = origRole
            else:
                origRoleorUser = origUser

        if isinstance(targetRoleorUser, str):
            targetUser = await discord_utils.find_user(ctx, targetRoleorUser)
            if targetUser is None:
                targetRole = await discord_utils.find_role(ctx, targetRoleorUser)
                if targetRole is None:
                    try:
                        targetRoleorUser = await ctx.guild.create_role(
                            name=targetRoleorUser
                        )
                        await targetRoleorUser.edit(mentionable=True)
                        embed.add_field(
                            name=f"Created role {targetRoleorUser}",
                            value=f"Could not find role `{targetRoleorUser}`, so I created it.",
                            inline=False,
                        )
                    except nextcord.Forbidden:
                        await discord_utils.send_failure(
                            ctx,
                            f"I couldn't find role `{targetRoleorUser}`, so I tried to make it. But I don't have "
                            f"permission to add a role in this server. Do I have the `add_roles` permission?",
                        )
                        return
                else:
                    targetRoleorUser = targetRole
            else:
                targetRoleorUser = targetUser

        # get guild and category
        guild = old_channel.guild
        category = old_channel.category

        # Category limit
        if discord_utils.category_is_full(category):
            embed.add_field(
                name="Failed",
                value=f"Category `{category.name}` is already full, max limit is 50 channels.",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
            return
        # Server channel limit
        if discord_utils.server_is_full(guild):
            embed.add_field(
                name="Failed",
                value=f"Guild `{guild.name}` is completely full! Max limit is 500 channels/categories/... Please contact a mod for help.",
            )
            # reply to user
            await discord_utils.send_message(ctx, embed)
            return

        try:
            # create channel
            if isinstance(old_channel, nextcord.VoiceChannel):
                new_channel = await guild.create_voice_channel(
                    new_channel_name,
                    category=category,
                    overwrites=old_channel.overwrites,
                )
            else:
                new_channel = await guild.create_text_channel(
                    new_channel_name,
                    category=category,
                    overwrites=old_channel.overwrites,
                )
            await new_channel.edit(position=old_channel.position + 1)
        except nextcord.Forbidden:
            embed.add_field(
                name="Failed",
                value="Forbidden! Have you checked if the bot has the required permissions?",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
            return

        embed.add_field(
            name="Success",
            value=f"Created channel {new_channel.mention} in `{category}` as a clone of {old_channel.mention}!",
            inline=False,
        )

        # If roles exist, add them.
        if origRoleorUser and targetRoleorUser:
            overwrites = old_channel.overwrites
            if overwrites.get(origRoleorUser) is None:
                embed.add_field(
                    name="Failed",
                    value=f"{origRoleorUser.mention} is not in {old_channel.mention} overwrites. Skipping!",
                    inline=False,
                )
            else:
                try:
                    overwrite = overwrites.get(origRoleorUser)
                    await new_channel.set_permissions(origRoleorUser, overwrite=None)
                    await new_channel.set_permissions(
                        targetRoleorUser, overwrite=overwrite
                    )
                    embed.add_field(
                        name="Success",
                        value=f"Synced permissions of {origRoleorUser.mention} in {old_channel.mention} with that of {targetRoleorUser.mention} in {new_channel.mention}.",
                        inline=False,
                    )
                except nextcord.Forbidden:
                    embed.add_field(
                        name="Failed",
                        value="Forbidden! Have you checked if the bot has the required permissions?",
                        inline=False,
                    )
                    await discord_utils.send_message(ctx, embed)
                    return
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(name="shiftchan", aliases=["shiftchannel"])
    async def shiftchannel(
        self,
        ctx: commands.Context,
        chan_a_name: nextcord.TextChannel | str,
        chan_b_name: nextcord.TextChannel | str = "",
    ):
        """Shifts a channel to below another channel in the same category.

        Does not work for Voice Channels, just Text Channels.
        Channels may be mentioned or named, but better to mention (in case of multiple channels with same name).

        Note : Use "0" or "top" instead to say "Top of the category". But if a channel in the server is named #top or #0 then the respective argument wont work
        Permission Category : Verified Roles only.
        Usage: `~shiftchan #chana #chanb` (Shifts Chan A to just below Chan B)
        Usage: `~shiftchan "chanb"` (Shifts the current channel to just below Chan B)
        Usage: `~shiftchan "chana" top` (Shifts ChanA to top of category)
        Usage: `~shiftchan 0` (Shifts the current channel to top of category)
        """
        embed = discord_utils.create_embed()

        pos_to_shift_to = -1
        chan_to_shift = None

        if chan_b_name == "" and chan_a_name in ["top", "0"]:
            # Shift CurrChan to top
            chan_to_shift = ctx.channel
            pos_to_shift_to = 0
        elif chan_b_name in ["top", "0"]:
            # Shift Chan A to top
            chan_to_shift = chan_a_name
            pos_to_shift_to = 0
        else:
            if chan_b_name == "":
                # Shift CurrChan to ChanA
                chan_to_shift = ctx.channel
                chan_shifting_to = chan_a_name
            else:
                # Shift ChanA to ChanB
                chan_to_shift = chan_a_name
                chan_shifting_to = chan_b_name

        if not isinstance(chan_to_shift, nextcord.TextChannel):
            await discord_utils.send_failure(
                ctx,
                f"I cannot find channel `{chan_to_shift}`. Perhaps check your spelling and try again.",
            )
            return

        # Not top, so position needs to be given
        if pos_to_shift_to == -1:
            if not isinstance(chan_shifting_to, nextcord.TextChannel):
                await discord_utils.send_failure(
                    ctx,
                    f"I cannot find channel `{chan_shifting_to}`. Perhaps check your spelling and try again.",
                )
                return
            if chan_shifting_to.category != chan_to_shift.category:
                # Different categories for channel to shift to
                await discord_utils.send_failure(
                    ctx,
                    f"The channel to be shifted {chan_to_shift.mention} is in category `{chan_to_shift.category}` but it's trying to shift to channel {chan_shifting_to.mention}, which is in category `{chan_shifting_to.category}`"
                    f"\nUse `~movechan` to move the channel across categories first.",
                )
                return
            # No errors
            pos_to_shift_to = chan_shifting_to.position + 1

        # Move channels
        try:
            await chan_to_shift.edit(position=pos_to_shift_to)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Have you checked if the bot has the required permissions?",
            )
            return

        if pos_to_shift_to == 0:
            embed.add_field(
                name="Success",
                value=f"Successfully moved channel {chan_to_shift.mention} to top of category {chan_to_shift.category}",
            )
        else:
            embed.add_field(
                name="Success",
                value=f"Successfully moved channel {chan_to_shift.mention} to just below {chan_shifting_to.mention}",
            )
        await discord_utils.send_message(ctx, embed)

    ##########################
    # VOICE CHANNEL COMMANDS #
    ##########################

    @command_predicates.is_verified()
    @commands.command(name="renamevc", aliases=["renamevoicechan", "renamevoice"])
    async def renamevoicechan(self, ctx: commands.Context, new_name: str):
        """Command to rename the Voice Channel in which the user currently is

        Permission Category : Verified Roles only.
        Usage: `~renamevc "VC-Name"`
        """
        embed = discord_utils.create_embed()

        voice_chan_list = ctx.guild.voice_channels
        calling_user = ctx.author

        voice_chan_to_rename = None
        for vc in voice_chan_list:
            if calling_user in vc.members:
                voice_chan_to_rename = vc
                break

        if voice_chan_to_rename is None:
            await discord_utils.send_failure(
                ctx,
                f"User {calling_user.mention} needs to be in a Voice Channel to use `~renamevc`!",
            )
            return

        try:
            oldvcname = voice_chan_to_rename.name
            await voice_chan_to_rename.edit(name=new_name)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Have you checked if the bot has the required permissions?",
            )
            return
        embed.add_field(
            name="Success",
            value=f"Renamed voice channel `{oldvcname}` in category `{voice_chan_to_rename.category}` to {voice_chan_to_rename.mention}",
            inline=False,
        )
        # reply to user
        await discord_utils.send_message(ctx, embed)

    #####################
    # CATEGORY COMMANDS #
    #####################

    @command_predicates.is_verified()
    @commands.command(
        name="sortcat",
        aliases=["categorysort", "catsort", "sortcategory", "reorderchannels"],
    )
    async def categorysort(self, ctx: commands.Context, cat_name: str = ""):
        """Sort all channels in a category by name. Specifically for puzzle hunts, channels without a prefix come first,
        then `solvedish-`, `backsolved-`, `solved-` and `postsolved-` channels, in that order.

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~categorysort` (Sorts the current category)
        Usage: `~categorysort "Cat A"` (Sorts the given category)
        """
        embed = discord_utils.create_embed()

        category_to_sort_name = ctx.channel.category if cat_name == "" else cat_name

        category = await discord_utils.find_category(ctx, category_to_sort_name)

        if category is None:
            await discord_utils.send_failure(
                ctx,
                f"Error! The category named `{category_to_sort_name}` not found.  Perhaps check your spelling and try again.",
            )
            return

        channel_list = self.sort_channels(category.text_channels)
        new_positions = self.sorted_positions(category.text_channels, channel_list)

        if not new_positions:
            embed.add_field(
                name="Success",
                value=f"The channels in `{category.name}` are already sorted!",
            )
            await discord_utils.send_message(ctx, embed)
            return

        try:
            # One request for the whole category. channel.edit(position=...) would
            # rewrite every channel in the server, once per channel moved.
            await category.guild._state.http.bulk_channel_update(
                category.guild.id,
                [
                    {"id": channel.id, "position": position}
                    for channel, position in new_positions
                ],
                reason=f"~sortcat by {ctx.author}",
            )
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                f"Unable to sort `{category.name}`. Do I have the `manage_channels` permission?",
            )
            return

        embed.add_field(
            name="Success",
            value=f"Sorted the channels in `{category.name}`!",
        )
        await discord_utils.send_message(ctx, embed)

    def sort_channels(
        self,
        channel_list: list,
        prefixes: list = sheets_constants.SORTCAT_PREFIX_ORDER,
    ) -> list:
        """Sort channels by name, unprefixed ones first, then each prefix in turn."""

        def group(channel):
            for rank, prefix in enumerate(prefixes, start=1):
                if channel.name.startswith(prefix + "-"):
                    return rank
            if any(
                channel.name.startswith(prefix + "-")
                for prefix in sheets_constants.solved_prefixes
            ):
                return len(prefixes) + 1
            return 0

        return sorted(channel_list, key=lambda channel: (group(channel), channel.name))

    def sorted_positions(self, channels: list, sorted_channels: list) -> list:
        """The (channel, position) changes that put channels in sorted_channels order.

        The channels keep the category's existing position numbers, so channels outside
        the category don't move. Channels already in place are left out."""
        current = sorted(channels, key=lambda channel: (channel.position, channel.id))
        if current == sorted_channels:
            return []
        positions = [channel.position for channel in current]
        if len(set(positions)) != len(positions):
            # Discord sometimes has clashing positions. Number them up from the lowest.
            positions = range(positions[0], positions[0] + len(positions))
        return [
            (channel, position)
            for channel, position in zip(sorted_channels, positions, strict=True)
            if channel.position != position
        ]

    @command_predicates.is_verified()
    @commands.command(name="renamecat", aliases=["renamecategory"])
    async def renamecategory(
        self, ctx: commands.Context, cat_a_name: str, cat_b_name: str = ""
    ):
        """Renames the given category to whatever is asked

        Note that if you use more than 2 category renaming commands quickly, Discord automatically stops any more channel-name changes for 10 more minutes.
        Those categories will have to be renamed manually, or wait for the full 10 mins.

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~renamecat newname` (Changes current category name to newname)
        Usage: `~renamecat "CatA" CatB` (Changes CatA name to CatB)
        """
        embed = discord_utils.create_embed()

        if cat_b_name == "":
            old_category_name = ctx.channel.category.name
            new_category_name = cat_a_name
        else:
            old_category_name = cat_a_name
            new_category_name = cat_b_name

        old_category = await discord_utils.find_category(ctx, old_category_name)

        if old_category is None:
            await discord_utils.send_failure(
                ctx,
                f"Error! The category named `{old_category_name}` not found.  Perhaps check your spelling and try again.",
            )
            return

        try:
            # rename category
            await old_category.edit(name=new_category_name)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Have you checked if the bot has the `manage_channels` permissions?",
            )
            return
        embed.add_field(
            name="Success",
            value=f"Renamed `{old_category_name}` to `{new_category_name}`!",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_trusted()
    @commands.command(name="synccat", aliases=["synccategory", "catsync"])
    async def synccategory(self, ctx: commands.Context, cat_name: str = ""):
        """Changes permissions of all channels in Current Category to be synced to Cat-permissions.
        So any channel with different role permissions set up is reverted.

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Trusted Roles only.
        Usage: `~synccat` (Syncs current category)
        Usage: `~synccat "CatA"` (Syncs given category)
        """
        embed = discord_utils.create_embed()

        category_to_sync_name = ctx.channel.category if cat_name == "" else cat_name

        category = await discord_utils.find_category(ctx, category_to_sync_name)

        if category is None:
            await discord_utils.send_failure(
                ctx,
                f"Error! The category named `{category_to_sync_name}` not found.  Perhaps check your spelling and try again.",
            )
            return

        start_embed = discord_utils.create_embed()
        start_embed.add_field(
            name="Sync Started",
            value=f"Your syncing of category `{category.name}`"
            f" has begun! This may take a while. If I run into "
            f"any errors, I'll let you know.",
            inline=False,
        )
        start_msgs = await discord_utils.send_message(ctx, start_embed)
        start_msg = start_msgs[0]

        try:
            for channel in category.channels:
                await channel.edit(sync_permissions=True)
        except nextcord.Forbidden:
            if start_msg:
                await start_msg.delete()
            await discord_utils.send_failure(
                ctx,
                "Forbidden! Have you checked if the bot has the required permissions?",
            )
            return

        if start_msg:
            await start_msg.delete()
        embed.add_field(
            name="Success",
            value=f"All channels in category `{category.name}` successfully synced to Category!",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(
        name="shiftcat", aliases=["shiftcategory", "movecategory", "movecat"]
    )
    async def shiftcategory(
        self, ctx: commands.Context, cat_a_name: str, cat_b_name: str = ""
    ):
        """Shifts a category to below another category.

        Note : Use "0" or "top" instead to say "Top of the server". But if a category in the server is named "top" or "0" then the respective argument won't work

        Categories can be given by name, ID or mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~shiftcat "Category A" "Category B"` (Shifts Cat A to just below Cat B)
        Usage: `~shiftcat "Category B"` (Shifts the current category to just below Category B)
        Usage: `~shiftcat "Category A" 0` (Shifts Cat A to the top)
        Usage: `~shiftcat top` (Shifts the current category to the top)
        """
        embed = discord_utils.create_embed()

        pos_to_shift_to = -1
        cat_to_shift_name = None

        if cat_b_name == "" and cat_a_name in ["top", "0"]:
            # Shift Currcat to top
            cat_to_shift_name = ctx.channel.category
            pos_to_shift_to = 0
        elif cat_b_name in ["top", "0"]:
            # Shift cat A to top
            cat_to_shift_name = cat_a_name
            pos_to_shift_to = 0
        else:
            if cat_b_name == "":
                # Shift Currcat to catA
                cat_to_shift_name = ctx.channel.category
                cat_shifting_to_name = cat_a_name
            else:
                # Shift catA to catB
                cat_to_shift_name = cat_a_name
                cat_shifting_to_name = cat_b_name

        if cat_to_shift_name is None:
            await discord_utils.send_failure(
                ctx,
                f"The current channel {ctx.channel.mention} does not exist in a category I can move. Check `~help shiftcat`.",
            )
            return

        cat_to_shift = await discord_utils.find_category(ctx, cat_to_shift_name)
        if cat_to_shift is None:
            await discord_utils.send_failure(
                ctx,
                f"I cannot find category `{cat_to_shift_name}`. Perhaps check your spelling and try again.",
            )
            return

        # Not top, so position needs to be given
        if pos_to_shift_to == -1:
            cat_shifting_to = await discord_utils.find_category(
                ctx, cat_shifting_to_name
            )
            if cat_shifting_to is None:
                await discord_utils.send_failure(
                    ctx,
                    f"I cannot find category `{cat_shifting_to_name}`. Perhaps check your spelling and try again.",
                )
                return
            pos_to_shift_to = cat_shifting_to.position + 1

        try:
            await cat_to_shift.edit(position=pos_to_shift_to)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                f"I was unable to shift category `{cat_to_shift}`. Do I have the `manage_channels` permission?",
            )
            return

        if pos_to_shift_to == 0:
            embed.add_field(
                name="Success",
                value=f"Successfully moved Category `{cat_to_shift}` to top of the server.",
                inline=False,
            )
        else:
            embed.add_field(
                name="Success",
                value=f"Successfully moved Category `{cat_to_shift}` to just below Category `{cat_shifting_to}`",
                inline=False,
            )
        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_verified()
    @commands.command(
        name="clonecat",
        aliases=["copycategory", "clonecategory", "copycat", "catclone"],
    )
    async def clonecategory(
        self,
        ctx: commands.Context,
        origCatName: str,
        targetCatName: str,
        origRole: nextcord.Role | str = None,
        targetRole: nextcord.Role | str = None,
    ):
        """Clones one category as another.
        If roles are given, takes OrigRole's perms in OrigCat and clones them for Targetrole in TargetCat.
        Creates targetCat if it doesn't exist already.
        Create targetRole if it doesn't exist already (with same server permissions). See `~clonerole` for example.

        Categories can be given by name, ID or mention (`<#ID>`).

        Permission Category : Verified Roles only.
        Usage: `~clonecategory "Category A" "Category B"` (Clones Cat A as Cat B)
        Usage: `~clonecategory "Category A" "Category B" @RoleC @RoleD` (Clones Cat A as Cat B. Takes RoleC permission on Cat A, and replicates it with RoleD and Cat B)
        """
        embed = discord_utils.create_embed()

        # Input parsing I guess
        # First, make sure origCat exists
        origCat = await discord_utils.find_category(ctx, origCatName)
        if origCat is None:
            await discord_utils.send_failure(
                ctx,
                f"I cannot find category {origCatName}. Perhaps check your spelling and try again.",
            )
            return
        # Either neither origRole nor targetRole are supplied, or both are. If XOR, that's a fail.
        if (
            origRole is not None
            and targetRole is None
            or origRole is None
            and targetRole is not None
        ):
            await discord_utils.send_failure(
                ctx,
                "Next time, please supply both `origRole` and `targetRole`, or neither.",
            )
            return

        origRole_or_none = await discord_utils.find_role(ctx, origRole)
        targetRole_or_none = await discord_utils.find_role(ctx, targetRole)

        # If we have looped over all the roles and still can't find an origRole, then that's an error
        if origRole_or_none is None and origRole is not None:
            await discord_utils.send_failure(
                ctx,
                f"Cannot find role {origRole}, are you sure it exists? Retry this command with @{origRole} "
                + "if it does.",
            )
            return

        # if targetRole doesn't exist, create it
        if targetRole_or_none is None and targetRole is not None:
            try:
                targetRole = await ctx.guild.create_role(
                    name=targetRole,
                    permissions=origRole_or_none.permissions,
                    colour=origRole_or_none.colour,
                    hoist=origRole_or_none.hoist,
                    mentionable=origRole_or_none.mentionable,
                )
                embed.add_field(
                    name="Success",
                    value=f"\nCreated {targetRole.mention} with the same server permissions as {origRole_or_none.mention}",
                    inline=False,
                )
            except nextcord.Forbidden:
                await discord_utils.send_failure(
                    ctx,
                    f"I was unable to create role {targetRole}. Do I have the `manage_roles` permission?",
                )
                return

        targetCat = await discord_utils.find_category(ctx, targetCatName)
        try:
            # if targetCat doesn't exist, create it
            if targetCat is None:
                targetCat = await origCat.clone(name=targetCatName)
                await targetCat.edit(position=origCat.position + 1)
                embed.add_field(
                    name="Success",
                    value=f"Cloned `{origCat}` as `{targetCat}`",
                    inline=False,
                )
            # if targetCat exists, but no roles were given
            elif origRole is None:
                embed.add_field(
                    name="Success",
                    value=f"Nothing to do. Category `{origCat}` and `{targetCat}` already exist, and no roles were given to sync.",
                    inline=False,
                )

            if origRole is not None:
                if origRole in origCat.overwrites:
                    await targetCat.set_permissions(
                        targetRole, overwrite=origCat.overwrites[origRole]
                    )
                    # await targetCat.set_permissions(origRole, overwrite=None)
                    embed.add_field(
                        name="Success",
                        value=f"Synced {targetRole.mention}'s permissions in `{targetCat}` with {origRole.mention}'s in `{origCat}`",
                        inline=False,
                    )
                else:
                    embed.add_field(
                        name="Failed",
                        value=f"{origRole.mention} does not seem to have permission overwrites in `{origCat}`",
                        inline=False,
                    )
        except nextcord.Forbidden:
            embed.add_field(
                name="Failed",
                value=f"I was unable to create category {targetCatName}. Do I have the `manage_channels` permission?",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
            return

        await discord_utils.send_message(ctx, embed)

    @command_predicates.is_bot_owner_or_admin()
    @commands.command(
        name="listcat",
        aliases=["lscategories", "listcats", "lscats", "listcategories", "lscat"],
    )
    async def listcategories(self, ctx: commands.Context, cat_name: str = ""):
        """List all the categories in a server. If Category is provided, list all channels in it.

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Admin or Bot Owner only.
        Usage: `~listcat` (List all the categories in the server)
        Usage: `~listcat "Cat A"` (List all the channels in the given category)
        """
        embed = discord_utils.create_embed()

        if cat_name == "":
            # Return all category names in the server
            categories = [
                f"{cat.name}         : {len(cat.channels)}"
                for cat in ctx.guild.categories
            ]
            embed.add_field(
                name=f"Categories in {ctx.guild.name}",
                value=f"{chr(10).join(categories)}",
                inline=False,
            )
            await discord_utils.send_message(ctx, embed)
            return

        # Return the channel names in a given category
        category = await discord_utils.find_category(ctx, cat_name)

        if category is None:
            await discord_utils.send_failure(
                ctx,
                f"Error! The category named `{cat_name}` not found.  Perhaps check your spelling and try again.",
            )
            return

        channel_list = category.channels
        channels = [f"{chan.mention}" for chan in channel_list]
        if channels == []:
            channels = ["(This Category is empty)"]
        embed.add_field(
            name=f"Channels in {category}",
            value=f"{chr(10).join(channels)}",
            inline=False,
        )
        await discord_utils.send_message(ctx, embed)

    @commands.command(
        name="deletecat",
        aliases=["delcategory", "delcat", "deletecategory"],
    )
    @command_predicates.is_admin()
    async def deletecategory(self, ctx: commands.Context, cat_name: str = ""):
        """Delete a category in the server. Requires emoji confirmation

        The category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Admin only.
        Usage: `~deletecat "Cat A"` (Deletes Cat A and all its channels, after you confirm)
        """
        embed = discord_utils.create_embed()

        if cat_name == "":
            await discord_utils.send_failure(
                ctx,
                "No category given",
            )
            return

        # Return the channel names in a given category
        category = await discord_utils.find_category(ctx, cat_name)

        if category is None:
            await discord_utils.send_failure(
                ctx,
                f"Error! The category named `{cat_name}` not found.  Perhaps check your spelling and try again.",
            )
            return

        channel_list = category.channels

        channels = [f"#{chan.name}" for chan in channel_list]
        if channels == []:
            channels = ["(This Category is empty)"]

        confirm_emoji = "✅"
        cancel_emoji = "❌"

        # Send warning to user
        embed.add_field(
            name="Are you sure?",
            value=f"This will delete the category `{category.name}` and all its channels. This is not reversible. Make sure you archive the category first before continuing. You have 15 seconds to confirm.",
        )
        embed.add_field(
            name="Channels to delete", value=f"{chr(10).join(channels)}", inline=False
        )

        embs = await discord_utils.send_message(ctx, embed)
        emb = embs[0]
        await emb.add_reaction(confirm_emoji)
        await emb.add_reaction(cancel_emoji)

        # check that the reaction is the correct one and that the correct user reacted
        def check_correct_react(reaction, user):
            return (
                reaction.message.id == emb.id
                and (reaction.emoji == confirm_emoji or reaction.emoji == cancel_emoji)
                and user == ctx.author
            )

        final_embed = discord_utils.create_embed()

        try:
            react, _ = await self.bot.wait_for(
                event="reaction_add", check=check_correct_react, timeout=15
            )
            # delete category
            if react.emoji == confirm_emoji:
                try:
                    for channel in channel_list:
                        await channel.delete()
                    await category.delete()
                    final_embed.add_field(
                        name="Success",
                        value=f"The category named `{category.name}` has been deleted!",
                        inline=False,
                    )
                    final_embed.add_field(
                        name="Channels deleted",
                        value=f"{chr(10).join(channels)}",
                        inline=False,
                    )
                except nextcord.HTTPException:
                    final_embed.add_field(
                        name="Failed",
                        value=f"The category named `{category.name}` could not be deleted!",
                        inline=False,
                    )
            else:
                final_embed.add_field(
                    name="Canceled",
                    value="The operation was cancelled.",
                    inline=False,
                )
        except TimeoutError:
            final_embed.add_field(name="Canceled", value="The operation was cancelled.")
        finally:
            await discord_utils.send_message(ctx, final_embed)

    ################################
    # SOLVED COMMANDS WITHOUT LION #
    ################################

    @command_predicates.is_solver()
    @commands.command(name="solved", aliases=["solvedcrab"])
    async def solved(self, ctx: commands.Context):
        """Changes channel name to solved-<channel-name>

        Note that if you use more than 2 channel renaming commands quickly, Discord automatically stops any more channel-name changes for 10 more minutes. Those channels will have to be renamed manually, or wait for the full 10 mins.

        Permission Category : Solver Roles only.
        Usage: `~solved`
        """
        status = "Solved"
        status_prefix = sheets_constants.status_dict.get(status).get("prefix_name")
        embed = await solved_utils.status_channel(ctx, status_prefix)
        if embed is not None:
            await discord_utils.send_message(ctx, embed)

    @command_predicates.is_solver()
    @commands.command(name="solvedish", aliases=["solvedishcrab"])
    async def solvedish(self, ctx: commands.Context):
        """Changes channel name to solvedish-<channel-name>

        Note that if you use more than 2 channel renaming commands quickly, Discord automatically stops any more channel-name changes for 10 more minutes. Those channels will have to be renamed manually, or wait for the full 10 mins.

        Permission Category : Solver Roles only.
        Usage: `~solvedish`
        """
        status = "Solvedish"
        status_prefix = sheets_constants.status_dict.get(status).get("prefix_name")
        embed = await solved_utils.status_channel(ctx, status_prefix)
        if embed is not None:
            await discord_utils.send_message(ctx, embed)

    @command_predicates.is_solver()
    @commands.command(name="backsolved", aliases=["backsolvedcrab"])
    async def backsolved(self, ctx: commands.Context):
        """Changes channel name to backsolved-<channel-name>

        Note that if you use more than 2 channel renaming commands quickly, Discord automatically stops any more channel-name changes for 10 more minutes. Those channels will have to be renamed manually, or wait for the full 10 mins.

        Permission Category : Solver Roles only.
        Usage: `~backsolved`
        """
        status = "Backsolved"
        status_prefix = sheets_constants.status_dict.get(status).get("prefix_name")
        embed = await solved_utils.status_channel(ctx, status_prefix)
        if embed is not None:
            await discord_utils.send_message(ctx, embed)

    @command_predicates.is_solver()
    @commands.command(name="unsolved", aliases=["unsolvedcrab"])
    async def unsolved(self, ctx: commands.Context):
        """removes one of the solved prefixes from channel name

        Discord allows 2 renames per channel every 10 minutes. If it holds this one back, I'll say so and rename the channel when Discord allows it.

        Permission Category : Solver Roles only.
        Usage: `~unsolved`
        """
        embed = await solved_utils.status_remove(ctx)
        if embed is not None:
            await discord_utils.send_message(ctx, embed)

    @command_predicates.is_solver()
    @commands.command(name="mta", aliases=["movetoarchive", "mtacrab"])
    async def movetoarchive(
        self, ctx: commands.Context, archive_name: str | None = None
    ):
        """Finds a category with `<category_name> Archive`, and moves the channel to that category.
        Fails if there is no such category, or is the category is full (i.e. 50 Channels).
        If called from thread (instead of channel), closes the thread instead of moving channel.

        Attempts to search smart, for example `~mta "MH21 Students"` will search for "MH21 Students Archive" and "MH21 Archive" categories.
        Some other common variants for "Archive" will also be attempted.

        The archive category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Solver Roles only.
        Usage: `~mta`
        Usage: `~movetoarchive archive_category_name`
        """
        await discord_utils.movetoarchive_generic(ctx, archive_name)

    @command_predicates.is_solver()
    @commands.command(name="unmta", aliases=["unmovetoarchive", "unmtacrab"])
    async def unmovetoarchive(self, ctx: commands.Context, category_name: str = ""):
        """Does the rough opposite of ~mta. Moves the channel out of the archive, back into the main hunt category.
        Only moves the channel. Use `~unmtahydra` to move the puzzle's sheet tab back too.

        The main hunt category is the one tethered to the same sheet, if any, or else the archive's name
        without "Archive", e.g. `MH21 Archive 2` -> `MH21`. If I cannot find it, I will ask the user to specify it.

        The main hunt category can be its name, its ID or its mention (`<#ID>`).

        Permission Category : Solver Roles only.
        Usage: `~unmta`
        Usage: `~unmta "Main Hunt Category Name"` (If I cannot find the main hunt category automatically)
        """
        if not isinstance(ctx.channel, nextcord.TextChannel):
            await discord_utils.send_failure(
                ctx, "This command can only be used in a server text channel."
            )
            return
        if ctx.channel.category is None:
            await discord_utils.send_failure(
                ctx, f"The channel {ctx.channel.mention} is not in a category."
            )
            return

        tether, _ = await asyncio.to_thread(
            sheet_utils.find_channel_tether, ctx.channel
        )
        main_category = await sheet_utils.find_unarchive_category(
            ctx,
            category_name,
            str(tether.sheet_link) if tether is not None else None,
            "unmta",
        )
        if main_category is None:
            return

        try:
            await ctx.channel.edit(category=main_category)
        except nextcord.Forbidden:
            await discord_utils.send_failure(
                ctx,
                f"I do not have permission to move the channel {ctx.channel.mention} to category `{main_category.name}`.",
            )
            return
        await discord_utils.send_message(
            ctx,
            discord_utils.create_success_embed(
                f"Moved channel {ctx.channel.mention} to category `{main_category.name}`."
            ),
        )


def setup(bot):
    bot.add_cog(DiscordChannelManagementCog(bot))
