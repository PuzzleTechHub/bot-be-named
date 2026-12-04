"""
Embed utils. Building and splitting embeds. Sending them is in discord_utils (send_message, send_failure).
"""

import nextcord

import constants


def create_embed() -> nextcord.Embed:
    """
    Create an empty discord embed with color.
    :return: (nextcord.Embed)
    """
    return nextcord.Embed(description="", color=constants.EMBED_COLOR)


def merge_embed(orig: nextcord.Embed, to_merge: nextcord.Embed) -> nextcord.Embed:
    """
    Takes two discord embeds, and adds all fields in latter to former
    :return: (nextcord.Embed)
    """
    for field in to_merge.fields:
        orig.add_field(
            name=field.name,
            value=field.value,
            inline=field.inline,
        )
    return orig


def create_no_argument_embed(arg_name: str = "argument") -> nextcord.Embed:
    """
    Create an embed which alerts the user they need to supply an argument
    :param arg_name: (str) The type of argument needed (e.g. channel)
    """
    embed = create_embed()
    embed.add_field(name="Failed", value=f"You need to supply a {arg_name}!")
    return embed


def populate_embed(names: list, values: list, inline: bool = False) -> nextcord.Embed:
    """Populate an embed with a list of names and values"""
    assert len(names) == len(values), (
        "Tried to populate an embed with uneven numbers of names and values"
    )
    embed = nextcord.Embed(color=constants.EMBED_COLOR)
    for idx in range(len(names)):
        embed.add_field(name=names[idx], value=values[idx], inline=inline)
    return embed


def create_success_embed(message: str) -> nextcord.Embed:
    """Create a standardized success embed."""
    embed = create_embed()
    embed.add_field(
        name="Success",
        value=message,
        inline=False,
    )
    return embed


def create_failure_embed(message: str) -> nextcord.Embed:
    """Create a standardized failure embed."""
    embed = create_embed()
    embed.add_field(
        name="Failed",
        value=message,
        inline=False,
    )
    return embed


def split_embed(embed: nextcord.Embed) -> list[nextcord.Embed]:
    """Splits embeds that are too long (discord character limit)
    Arguments:
        - embed (nextcord.Embed)
    Returns
        - embed_list (list[nextcord.Embed]):
    """
    embed_title = embed.title or ""
    embed_description = embed.description or ""

    EMBED_CHARACTER_LIMIT = 2000  # Actual limit is 2000.
    FIELD_CHARACTER_LIMIT = 1000  # Actual limit is 1000.
    DISCORD_EMBED_LIMIT = 6000  # Total characters in one embed
    DISCORD_FIELD_COUNT_LIMIT = 25
    embed_list = []

    character_count = len(embed_title) + len(embed_description)
    # If the title + description exceeds the character limit, we must break up the description into smaller parts.
    if character_count > EMBED_CHARACTER_LIMIT:
        print(f"Title and description are too long with {character_count} characters")
        description = embed_description
        while description != "":
            embed_list.append(
                nextcord.Embed(
                    title=(
                        embed_title + " (continued)"
                        if len(embed_title) > 0
                        else embed_title
                    ),
                    color=embed.color,
                )
            )
            # Find the point that is closest to the cutoff but with a space.
            cutoff_point = description[
                : (EMBED_CHARACTER_LIMIT - len(embed_title))
            ].rfind(" ")
            if cutoff_point == -1:
                cutoff_point = EMBED_CHARACTER_LIMIT - len(embed_title) - 1
            embed_list[-1].description = description[: cutoff_point + 1]
            description = description[cutoff_point + 1 :]
    # If the title + description are small, we can just copy them over
    else:
        embed_list.append(
            nextcord.Embed(
                title=embed_title, description=embed_description, color=embed.color
            )
        )

    # Split each field into pieces of at most FIELD_CHARACTER_LIMIT, cutting at spaces,
    # then add them to embeds while each embed stays within Discord's limits.
    for field in embed.fields:
        pieces = []
        value = field.value
        while len(value) > FIELD_CHARACTER_LIMIT:
            cutoff_point = value[:FIELD_CHARACTER_LIMIT].rfind(" ")
            if cutoff_point == -1:
                cutoff_point = FIELD_CHARACTER_LIMIT - 1
            pieces.append(value[: cutoff_point + 1])
            value = value[cutoff_point + 1 :]
        # A field cut exactly at its end leaves nothing, and Discord rejects empty fields
        if value or not pieces:
            pieces.append(value)
        inline = field.inline if len(pieces) == 1 else False

        for piece in pieces:
            current = embed_list[-1]
            if (
                len(current) + len(field.name) + len(piece) > DISCORD_EMBED_LIMIT
                or len(current.fields) >= DISCORD_FIELD_COUNT_LIMIT
            ):
                current = nextcord.Embed(
                    title=embed_title + " (continued)", color=embed.color
                )
                embed_list.append(current)
            current.add_field(name=field.name, value=piece, inline=inline)

    return embed_list
