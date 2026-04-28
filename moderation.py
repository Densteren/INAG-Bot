import discord
from discord.ext import commands
from discord import app_commands
from datetime import timedelta, datetime, timezone
import utils
import config
import asyncio
intents = discord.Intents.all()
bot = commands.Bot(command_prefix=config.prefix, intents=intents)

class Модерация(app_commands.Group):
 def __init__(self, bot: commands.Bot):
        super().__init__(name="panel", description="модераторские команды", guild_ids=[1378264260605378703])  # ✅
        self.bot = bot
 # ---PURGE---

 @app_commands.command(name="purge", description="удалить сообщения")
 @app_commands.describe(аргумент="целое число или формат времени")
 async def purge(self, interaction: discord.Interaction, аргумент: str):
    await interaction.response.defer(ephemeral=True)  # Откладываем ответ

    if not interaction.user.guild_permissions.manage_messages:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return
    
    is_time = utils.is_time_formate(аргумент)
    if is_time:
        seconds = utils.parse_time(аргумент)
        if seconds is None:
            await interaction.followup.send("Неправильный аргумент: введите целое число без букв (например: `10`) или **формат времени** (`5m`, `2h`).", ephemeral=True)
            return
    else:
        try:
            amount = int(аргумент)
            if amount <= 0:
                raise ValueError
        except ValueError:
            await interaction.followup.send("Неправильный аргумент: введите **целое число** без букв (например: `10`) или формат времени (`5m`, `2h`).", ephemeral=True)
            return
            
    try:
        if is_time:
            now = datetime.now(timezone.utc)
            deleted = await interaction.channel.purge(
                check=lambda m: (now - m.created_at).total_seconds() <= seconds
            )
            result_msg = f"Удалено {len(deleted)} сообщений за последние {аргумент}."
        else:
            deleted = await interaction.channel.purge(limit=amount)
            result_msg = f"Удалено {len(deleted)} сообщений."

        await interaction.followup.send(result_msg)

        # Логирование
        if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = bot.get_channel(config.log_command_channel)
        if log_channel:
            log_text = discord.Embed(
            title = "Очистка",
            description = f"{interaction.user.mention} использовал `/purge {аргумент}` в {interaction.channel.mention}\n{result_msg}",
            color = discord.Color.red()
            )
            await log_channel.send(content=f"<@640069373108813824>",embed=log_text)

    except Exception as e:
        await interaction.followup.send(f"Error unknow: {str(e)}", ephemeral=True)

 # ---KICK---

 @app_commands.command(name="kick", description="кикнуть пользователя")
 @app_commands.describe(участник="кого кикнуть", причина = "необязательно")
 async def kick(self, interaction: discord.Interaction, участник: discord.Member, причина: str = None):
    await interaction.response.defer(ephemeral=True)  # Откладываем ответ

    if not interaction.user.guild_permissions.kick_members:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return
    
    if utils.is_protected(interaction, участник):
        await interaction.followup.send("Данный пользователь защищён от модераторских воздействий.", ephemeral=True)
        return
    
    try:
        await участник.kick(reason=причина)
        await interaction.followup.send(f"{участник.mention} был кикнут. Причина: {причина or 'не указана'}")

        # Логирование
        if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = bot.get_channel(config.log_command_channel)
        if log_channel:
            embed = discord.Embed(title="Кик пользователя", color=discord.Color.red())
            embed.add_field(name="Пользователь", value=участник.mention, inline=False)
            embed.add_field(name="Модератор", value=interaction.user.mention, inline=False)  # <- вот тут правильно
            embed.add_field(name="Причина", value=причина or "не указана", inline=False)
            embed.timestamp = datetime.now(timezone.utc)
            await log_channel.send(content=f"<@640069373108813824>",embed=embed)
    except Exception as e:
        await interaction.followup.send(f"Error unknow: {str(e)}", ephemeral=True)

 #---MUTE---

 @app_commands.command(name="mute", description="замьютить пользователя")
 @app_commands.describe(участник="кого замьютить", время="формат времени", причина="необязательно")
 async def mute(self, interaction: discord.Interaction, участник: discord.Member, время: str, причина: str = None):
    await interaction.response.defer(ephemeral=True)  # Откладываем ответ

    if not interaction.user.guild_permissions.moderate_members:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return

    seconds = utils.parse_time(время)
    if seconds is None:
        await interaction.followup.send("Неправильный аргумент: введите формат времени (например: `5m`, `2h`).", ephemeral=True)
        return
    
    if utils.is_protected(interaction, участник):
        await interaction.followup.send("Данный пользователь защищён от модераторских воздействий.", ephemeral=True)
        return

    try:
        
        until = datetime.now(timezone.utc) + timedelta(seconds=seconds)
        await участник.timeout(until, reason=причина)
        await interaction.followup.send(f"{участник.mention} замьючен на {время}. Причина: {причина or 'не указана'}", ephemeral=True)

        if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = interaction.guild.get_channel(config.log_command_channel)
        if log_channel:
            embed = discord.Embed(title="Мут пользователя", color=discord.Color.red())
            embed.add_field(name="Пользователь", value=участник.mention, inline=False)
            embed.add_field(name="Модератор", value=interaction.user.mention, inline=False)  # <- вот тут правильно
            embed.add_field(name="Причина", value=причина or "не указана", inline=False)
            embed.add_field(name="Длительность", value=время, inline=False)
            embed.timestamp = datetime.now(timezone.utc)
            await log_channel.send(content=f"<@640069373108813824>",embed=embed)

    except Exception as e:
        await interaction.response.send_message(f"Error unknow: {str(e)}", ephemeral=True)

 #---UNMUTE---

 @app_commands.command(name="unmute", description="снять мут с пользователя")
 @app_commands.describe(участник="кого размьютить", причина="необязательно")
 async def unmute(self, interaction: discord.Interaction, участник: discord.Member, причина: str = None):
    await interaction.response.defer(ephemeral=True)

    if not interaction.user.guild_permissions.moderate_members:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return

    try:
        await участник.timeout(None, reason=причина)
        await interaction.followup.send(f"{участник.mention} размьючен. Причина: {причина or 'не указана'}", ephemeral=True)

        # Лог
        if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = interaction.guild.get_channel(config.log_command_channel)
        if log_channel:
            embed = discord.Embed(title="Размут", color=discord.Color.green())
            embed.add_field(name="Пользователь", value=участник.mention, inline=False)
            embed.add_field(name="Модератор", value=interaction.user.mention, inline=False)
            embed.add_field(name="Причина", value=причина or "не указана", inline=False)
            embed.timestamp = datetime.now(timezone.utc)
            await log_channel.send(content=f"<@640069373108813824>",embed=embed)

    except Exception as e:
        await interaction.followup.send(f"Error unknow: {str(e)}", ephemeral=True)

 #---BAN---

 @app_commands.command(name="ban", description="забанить пользователя")
 @app_commands.describe(участник="кого забанить", время="формат времени", причина="необязательно")
 async def ban(self, interaction: discord.Interaction, участник: discord.Member, время: str = None, причина: str = None):
    await interaction.response.defer(ephemeral=True)  # Откладываем ответ

    if not interaction.user.guild_permissions.ban_members:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return
    
    if время in [None]:
        seconds = None
    else:
        seconds = utils.parse_time(время)
        if seconds is None:
           await interaction.followup.send("Неправильный аргумент: введите формат времени (например: `5m`, `2h`).", ephemeral=True)
           return
        
    if utils.is_protected(interaction, участник):
        await interaction.followup.send("Данный пользователь защищён от модераторских воздействий.", ephemeral=True)
        return
    
    if seconds is None:
        await участник.ban(reason=причина)
        await interaction.followup.send(f"{участник.mention} забанен навсегда. Причина: {причина or 'не указана'}", ephemeral=True)
    else:
        await участник.ban(reason=причина)
        await interaction.followup.send(f"{участник.mention} забанен на {время}. Причина: {причина or 'не указана'}", ephemeral=True)
        await asyncio.sleep(seconds)
        await interaction.guild.unban(участник)
        
    log_channel = interaction.guild.get_channel(config.log_command_channel)
    if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
    if log_channel:
        embed = discord.Embed(title="Бан пользователя", color=discord.Color.red())
        embed.add_field(name="Пользователь", value=участник.mention, inline=False)
        embed.add_field(name="Модератор", value=interaction.user.mention, inline=False)
        embed.add_field(name="Причина", value=причина or "не указана", inline=False)
        embed.add_field(name="Длительность", value=время if время != "0" else "навсегда", inline=False)
        embed.timestamp = datetime.now(timezone.utc)
        await log_channel.send(content=f"<@640069373108813824>",embed=embed)

 #---UNBAN---

 @app_commands.command(name="unban", description="разбанить пользователя")
 @app_commands.describe(пользователь="ID пользователя", причина="необязательно")
 async def unban(self, interaction: discord.Interaction, пользователь: str, причина: str = None):
    await interaction.response.defer(ephemeral=True)

    if not interaction.user.guild_permissions.ban_members:
        await interaction.followup.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return

    try:
        user = await bot.fetch_user(int(пользователь))
        await interaction.guild.unban(user, reason=причина)
        await interaction.followup.send(f"{user.mention} разбанен. Причина: {причина or 'не указана'}", ephemeral=True)

        # Лог
        if interaction.user == bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = interaction.guild.get_channel(config.log_command_channel)
        if log_channel:
            embed = discord.Embed(title="Разбан", color=discord.Color.green())
            embed.add_field(name="Пользователь", value=f"{user.mention} (`{user.id}`)", inline=False)
            embed.add_field(name="Модератор", value=interaction.user.mention, inline=False)
            embed.add_field(name="Причина", value=причина or "не указана", inline=False)
            embed.timestamp = datetime.now(timezone.utc)
            await log_channel.send(content=f"<@640069373108813824>",embed=embed)

    except Exception as e:
        await interaction.followup.send(f"Error unknow: {str(e)}", ephemeral=True)
