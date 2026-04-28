import discord
from discord.ext import commands
import config
import json
import os
from datetime import datetime

STATS_DATA_FILE = "storage/top_stats.json"
INVITE_CACHE_FILE = "storage/invite_cache.json"


class Stats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.message_ids = []
        self.channel_id = config.stats_channel_id

        self.load_data()
        self.bot.loop.create_task(self.initialize_messages())

    def load_data(self):
        if os.path.exists(STATS_DATA_FILE):
            with open(STATS_DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.message_ids = data.get("message_ids", [])
        else:
            self.message_ids = []

    def save_data(self):
        with open(STATS_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"message_ids": self.message_ids}, f)

    async def initialize_messages(self):
        await self.bot.wait_until_ready()
        channel = self.bot.get_channel(self.channel_id)
        if not channel:
            print("❌ Канал для топа не найден")
            return

        embeds = await self.generate_embeds()

        if len(self.message_ids) != len(embeds):
            self.message_ids = []
            for embed in embeds:
                msg = await channel.send(embed=embed)
                self.message_ids.append(msg.id)
            self.save_data()
        else:
            for msg_id, embed in zip(self.message_ids, embeds):
                try:
                    msg = await channel.fetch_message(msg_id)
                    await msg.edit(embed=embed)
                except:
                    continue

    async def generate_embeds(self):
        guilds = self.bot.guilds
        sorted_guilds = sorted(guilds, key=lambda g: g.member_count, reverse=True)

        # Загрузка кэша ссылок
        invite_cache_path = "storage/invite_cache.json"
        if os.path.exists(invite_cache_path):
            with open(invite_cache_path, "r", encoding="utf-8") as f:
                invite_cache = json.load(f)
        else:
            invite_cache = {}

        embeds = []
        chunk_size = 25
        updated = False

        for chunk_start in range(0, len(sorted_guilds), chunk_size):
            embed = discord.Embed(
                title="🏆 Топ серверов по численности",
                color=discord.Color.gold()
            )

            chunk = sorted_guilds[chunk_start:chunk_start + chunk_size]
            for i, guild in enumerate(chunk, chunk_start + 1):
                guild_id_str = str(guild.id)
                invite_url = invite_cache.get(guild_id_str, "Нет ссылки")

                if invite_url == "Нет ссылки":
                    try:
                        invite = await guild.text_channels[0].create_invite(
                            max_age=0, max_uses=0, unique=False, reason="Кэшированное приглашение для топа"
                        )
                        invite_url = invite.url
                        invite_cache[guild_id_str] = invite_url
                        updated = True
                    except Exception:
                        invite_url = "Нет прав для создания приглашения"

                embed.add_field(
                    name=f"{i}. {guild.name}",
                    value=f"👥 {guild.member_count} участников\n🔗 [Приглашение]({invite_url})",
                    inline=False
                )

            embed.set_footer(text=f"Последнее обновление: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
            embeds.append(embed)

        # Сохраняем, если что-то обновили
        if updated:
            with open(invite_cache_path, "w", encoding="utf-8") as f:
                json.dump(invite_cache, f, indent=2)

        return embeds

    async def update_messages(self):
        channel = self.bot.get_channel(self.channel_id)
        if not channel:
            return

        embeds = await self.generate_embeds()

        if len(self.message_ids) != len(embeds):
            for msg_id in self.message_ids:
                try:
                    msg = await channel.fetch_message(msg_id)
                    await msg.delete()
                except:
                    continue
            self.message_ids = []
            for embed in embeds:
                msg = await channel.send(embed=embed)
                self.message_ids.append(msg.id)
            self.save_data()
        else:
            for msg_id, embed in zip(self.message_ids, embeds):
                try:
                    msg = await channel.fetch_message(msg_id)
                    await msg.edit(embed=embed)
                except:
                    continue

    @commands.command(name="topguilds")
    async def topguilds_text_command(self, ctx):
        if ctx.guild.id != config.guild:
            return await ctx.send("Эта команда недоступна на этом сервере.")
        if ctx.author.id not in config.owner:
            await ctx.send("У вас нет прав на использование этой команды.", ephemeral=True)
            return
        await self.update_messages()
        await ctx.send("Обновление топа выполнено.")

    @commands.command(name="leaders_create")
    async def leaders_command(self, ctx, guild_id: int, link: str):
        if ctx.guild.id != config.guild:
            return await ctx.send("Эта команда недоступна на этом сервере.")
        if ctx.author.id not in config.owner:
            return await ctx.send("У вас нет прав на использование этой команды.")

        if not link.startswith("https://discord.gg/"):
            return await ctx.send("Неверный формат ссылки. Используйте https://discord.gg/...")

        if os.path.exists(INVITE_CACHE_FILE):
            with open(INVITE_CACHE_FILE, "r", encoding="utf-8") as f:
                invite_cache = json.load(f)
        else:
            invite_cache = {}

        invite_cache[str(guild_id)] = link

        with open(INVITE_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(invite_cache, f, indent=2)

        await ctx.send(f"Ссылка для сервера `{guild_id}` обновлена: {link}")

    @commands.command(name="leaders_remove")
    async def leaders_remove_command(self, ctx, guild_id: int):
        if ctx.guild.id != config.guild:
            return await ctx.send("Эта команда недоступна на этом сервере.")
        if ctx.author.id not in config.owner:
            return await ctx.send("У вас нет прав на использование этой команды.")

        if not os.path.exists(INVITE_CACHE_FILE):
            return await ctx.send("Кеш ссылок ещё не создан.")

        with open(INVITE_CACHE_FILE, "r", encoding="utf-8") as f:
            invite_cache = json.load(f)

        if str(guild_id) in invite_cache:
            del invite_cache[str(guild_id)]
            with open(INVITE_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(invite_cache, f, indent=2)
            await ctx.send(f"Ссылка для сервера `{guild_id}` удалена.")
        else:
            await ctx.send("Нет сохранённой ссылки для этого сервера.")

    @commands.command(name="leaders_list")
    async def leaders_list_command(self, ctx):
        if ctx.guild.id != config.guild:
            return await ctx.send("Эта команда недоступна на этом сервере.")
        if ctx.author.id not in config.owner:
            return await ctx.send("У вас нет прав на использование этой команды.")

        if not os.path.exists(INVITE_CACHE_FILE):
            return await ctx.send("Кеш ссылок отсутствует.")

        with open(INVITE_CACHE_FILE, "r", encoding="utf-8") as f:
            invite_cache = json.load(f)

        if not invite_cache:
            return await ctx.send("Нет сохранённых ссылок.")

        msg = "**Сохранённые ссылки:**\n"
        for gid, url in invite_cache.items():
            msg += f"`{gid}` → {url}\n"

        await ctx.send(msg)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        await self.update_messages()

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await self.update_messages()

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        await self.update_messages()

    @commands.Cog.listener()
    async def on_guild_remove(self, guild):
        await self.update_messages()

async def setup(bot):
    await bot.add_cog(Stats(bot))
