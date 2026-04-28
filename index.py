import discord
import config
from discord.ext import commands
from investmets import ListButton, investment_storage, InvestmentCog
from projects import CreateProjectButton, StaffSelectView
from moderation import Модерация
from staff_commands import StaffCommands
from stats import Stats

intents = discord.Intents.all()
bot = commands.Bot(command_prefix=config.prefix, intents=intents)

async def setup_views_combined(bot):
    from investmets import  InvestmentView, ProjectSelectView, ListView
    from projects import UpdateCollectedButton, DeclineClientButton, AllowPostButton, PublishProjectButton, AssignBrokerView, SomeView
    from storage.stoge import broker_storage, allowed_posts, waiting_messages, load_allowed, load_broker, load_investments, load_wm, investment_storage
    import investmets

    # Загрузка данных
    load_investments()
    load_broker()
    load_allowed()
    load_wm()

    print(">> Восстановление investment views...")

    for project_name, data in investment_storage.items():
        author_id = data["author_id"]

        # Кнопка обновления
        view_u = discord.ui.View(timeout=None)
        view_u.add_item(UpdateCollectedButton(author_id=author_id, project_name=project_name))
        bot.add_view(view_u)

        # View для инвестирования (с селектом и кнопками)
        invest_view = InvestmentView(user=None, projects=investment_storage)
        bot.add_view(invest_view)

        # View селектора
        select_view = ProjectSelectView(user=None, projects=investment_storage)
        bot.add_view(select_view)

    print(">> Восстановление project views...")

    guild = bot.get_guild(1378264260605378703)
    if not guild:
        print("❌ Гильдия не найдена")
        return

    for _, msg_data in waiting_messages.items():
        client_id2 = msg_data.get("client_id")
        channel_id = msg_data.get("channel_id")
        if channel_id:
            bot.add_view(AssignBrokerView(client_id=client_id2, client_channel=channel_id))

    for _, broker_data in broker_storage.items():
        client_id1 = broker_data.get("client_id")
        broker_id = broker_data.get("broker_id")
        message_id = broker_data.get("message_id")
        if broker_id:
            view_b = discord.ui.View(timeout=None)
            view_b.add_item(DeclineClientButton(client_id=client_id1, broker_id=broker_id))
            bot.add_view(view_b)
            view_a = discord.ui.View(timeout=None)
            view_a.add_item(AllowPostButton(client_id=client_id1, broker_id=broker_id, message_id=message_id))
            bot.add_view(view_a)

    for client_id_str, is_allowed in allowed_posts.items():
        if is_allowed:
            client_id = int(client_id_str)
            view_p = discord.ui.View(timeout=None)
            view_p.add_item(PublishProjectButton(client_id=client_id, message_id=message_id))
            bot.add_view(view_p)


    bot.add_view(SomeView())
    bot.add_view(ListView(bot))

    print("✅ Все view восстановлены.")

@bot.event
async def on_ready():
    guild = bot.get_guild(config.guild)
    if guild is None:
        print("Гильдия не найдена!")
        return
    
    await setup_views_combined(bot)
    print("View зарегистрированы.")
    await bot.add_cog(Stats(bot))

    activity = discord.Activity(type=discord.ActivityType.watching, name=f"за сервером {guild.name}")
    await bot.change_presence(status=discord.Status.online, activity=activity)
    print(f"Бот запущен как {bot.user}")
    try:
        bot.tree.clear_commands(guild=None)
        await bot.tree.sync()   
        #---INVESTMENTS---
        bot.tree.add_command(InvestmentCog(bot))
        #----МОДЕРАЦИЯ----
        bot.tree.add_command(Модерация(bot))

        bot.tree.add_command(StaffCommands(bot))
        synced = await bot.tree.sync(guild=discord.Object(id=config.guild))                
        print(f"Синхронизировано {len(synced)} команд.")
    except Exception as e:
        print(f"Ошибка при синхронизации команд: {e}")

#----ЛОГИ----

async def log_message_event(event_type: str, message: discord.Message, before: discord.Message = None):

    if message.author == bot.user or message.author.id in config.log_ignor_user:
        return
    
    log_channel = bot.get_channel(config.log_message_channel)
    if not log_channel:
        return
    
    message_link = f"https://discord.com/channels/{message.guild.id}/{message.channel.id}/{message.id}"
    
    embed = discord.Embed()
    embed.set_footer(text=f"ID сообщения: {message.id}")

    if event_type == "create":
        embed.title = "Новое сообщение"
        embed.description = f"<@{message.author.id}> написал в <#{message.channel.id}>: `{message.content}`\n-# [Перейти к сообщению]({message_link})"
        embed.color = discord.Color.green()

    elif event_type == "delete":
        embed.title = "Сообщение удалено"
        embed.description = f"<@{message.author.id}> удалил сообщение в <#{message.channel.id}>: `{message.content}`\n-# [Перейти к сообщению]({message_link})"
        embed.color = discord.Color.red()

    elif event_type == "edit" and before:
        if before.content == message.content:
            return
        embed.title = "Сообщение отредактировано"
        embed.description = f"<@{before.author.id}> отредактировал сообщение в <#{before.channel.id}>\n-# [Перейти к сообщению]({message_link})"
        embed.add_field(name="До", value=f"`{before.content}`", inline=False)
        embed.add_field(name="После", value=f"`{message.content}`", inline=False)
        embed.color = discord.Color.orange()

    await log_channel.send(embed=embed)

#----EMBEDS----

@bot.command(name="test_send")
async def тест(ctx):
    if ctx.guild.id != config.guild:
        return await ctx.send("Эта команда недоступна на этом сервере.")
    if ctx.author.id not in config.owner:
        await ctx.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return
    channel = bot.get_channel(1378480747328966697) #1378480747328966697 - тест канал
    if channel:
        embed = discord.Embed(
        title = "Title",
        description = f"Description"
        )

        if investment_storage:
            project_name, data = next(iter(investment_storage.items()))
            author_id = data["author_id"]
            author_user = bot.get_user(author_id) or await bot.fetch_user(author_id)
        else:
            # Если проектов нет, подставим заглушки
            project_name = "нет проектов"
            author_id = ctx.author.id
            author_user = ctx.author

        view = discord.ui.View()
        view.add_item(ListButton(bot))
        view.add_item(CreateProjectButton())
        await channel.send(embed=embed, view=view)

@bot.command(name="invite")
async def invite(ctx, channel: discord.TextChannel):
    if ctx.guild.id != config.guild:
        return await ctx.send("Эта команда недоступна на этом сервере.")
    if ctx.author.id not in config.owner:
        await ctx.send("У вас нет прав на использование этой команды.", ephemeral=True)
        return
    # создаём бесконечную ссылку на указанный канал
    invite = await channel.create_invite(max_age=0, max_uses=0, unique=True, reason=f"Приглашение по запросу {ctx.author}")
    await ctx.send(f"Вот ссылка на канал {channel.mention}: {invite.url}")

@bot.command(name="choose_broker")
async def выбрать_брокера(ctx):
    role_id = 1378264261091921949
    view = StaffSelectView(role_id)
    await ctx.send("Выберите доступного брокера:", view=view)

try:
    bot.run(config.token)
except Exception as e:
    print(f"Ошибка: {e}")
    input("Нажмите Enter, чтобы выйти...")
