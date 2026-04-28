import config
import discord

def parse_time(time_str):
    units = {"m": 60, "h": 3600, "d": 86400, "w": 604800}
    try:
        return int(time_str[:-1]) * units[time_str[-1]]
    except:
        return None

def is_time_formate(arg:str):
    return arg[-1] in ("m", "h", "d", "w") and arg[:-1].isdigit()

def is_protected(interaction, member: discord.Member) -> bool:
    if member.id in config.protected_user:
        return True
    if any(role.id in config.protected_role for role in member.roles):
        return True
    if member.guild_permissions.administrator:
        return True
    if member.top_role >= interaction.guild.me.top_role:
        return True
    if member == interaction.user:
        return True
    if member == interaction.guild.me:
        return True
    return False
