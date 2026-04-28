import discord
from discord.ui import View, Button
import config
from datetime import datetime
from unidecode import unidecode
import investmets
from storage import stoge
from storage.stoge import waiting_messages, broker_storage, allowed_posts, investment_storage
from storage.staff_storage import get_available_staff


class CreateProjectButton(Button):
    def __init__(self):
        super().__init__(label="Создать проект", style=discord.ButtonStyle.gray, custom_id="create_project_button")

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        client = interaction.user
        guild = interaction.guild

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            client: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        }

        channel_name = f"➕・project-create-{client.name.lower()}"
        category = discord.utils.get(guild.categories, id=1378320534915252234)
    
        existing = discord.utils.get(guild.text_channels, name=channel_name)
        if existing:
            await interaction.followup.send(f"Опубликуйте сначала прошлый проект: {existing.mention}", ephemeral=True)
            return

        project_channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            category=category,
            reason="Создание проекта клиентом"
        )

        await send_broker_select(client, project_channel)

        await interaction.followup.send(f"Канал {project_channel.mention} создан. Ожидайте брокера.", ephemeral=True)

def get_broker_select_view(client: discord.User, client_channel: discord.TextChannel):
    return BrokerSelectView(client, client_channel)

async def send_broker_select(client: discord.User, client_channel: discord.TextChannel):
    view = get_broker_select_view(client, client_channel)
    msg = await client_channel.send(f"{client.mention}, выберите брокера:", view=view)
    waiting_messages[client.id] = {
        "client_id": client.id,
        "channel_id": client_channel.id,
        "message_id": msg.id
    }
    stoge.save_wm()

class BrokerSelect(discord.ui.Select):
    def __init__(self, client: discord.User, client_channel: discord.TextChannel):
        self.client = client
        self.client_channel = client_channel
        staff_data = get_available_staff(1378264261091921949)

        options = [
            discord.SelectOption(
                label=data["name"],
                value=uid,
                description=data.get("description", "Без описания")
            ) for uid, data in staff_data.items()
        ]

        if not options:
            options.append(discord.SelectOption(label="Нет доступных брокеров", value="none"))

        super().__init__(placeholder="Выберите брокера...", options=options, custom_id="broker_select")

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "none":
            await interaction.response.send_message("Нет доступных брокеров.", ephemeral=True)
            return

        selected_broker_id = int(self.values[0])
        broker_channel = interaction.guild.get_channel(1378322001403449346)

        embed = discord.Embed(
            title="Клиент выбрал брокера",
            description=f"Пользователь <@{self.client.id}> выбрал <@{selected_broker_id}> для проекта.",
            color=discord.Color.orange()
        )

        async def on_decline():
            await send_broker_select(self.client, self.client_channel)

        view = AssignBrokerView(
            client_id=self.client.id,
            client_channel=self.client_channel.id,
            broker_id=selected_broker_id,
            on_decline=on_decline
        )

        await broker_channel.send(embed=embed, view=view)
        await interaction.message.edit(content=f"Ожидайте ответа от <@{selected_broker_id}>...", view=None)
        await interaction.response.send_message("Выбор отправлен брокеру.", ephemeral=True)

class RandomBrokerButton(Button):
    def __init__(self, client: discord.User, client_channel: discord.TextChannel):
        super().__init__(label="Мне всё равно", style=discord.ButtonStyle.secondary)
        self.client = client
        self.client_channel = client_channel

    async def callback(self, interaction: discord.Interaction):
        broker_channel = interaction.guild.get_channel(1378322001403449346)

        embed = discord.Embed(
            title="Клиент ищет брокера",
            description=f"<@&1378264261091921949>, пользователь <@{self.client.id}> хочет начать проект.",
            color=discord.Color.blue()
        )

        async def on_decline():
            await send_broker_select(self.client, self.client_channel)

        view = AssignBrokerView(
            client_id=self.client.id,
            client_channel=self.client_channel.id,
            broker_id=None,
            on_decline=on_decline
        )

        await broker_channel.send(embed=embed, view=view)
        await interaction.message.edit(content="Ожидайте отклика от брокеров...", view=None)
        await interaction.response.send_message("Уведомление отправлено брокерам.", ephemeral=True)

class BrokerSelectView(View):
    def __init__(self, client: discord.User, client_channel: discord.TextChannel):
        super().__init__(timeout=None)
        self.add_item(BrokerSelect(client, client_channel))
        self.add_item(RandomBrokerButton(client, client_channel))


class AcceptClientButton(discord.ui.Button):
    def __init__(self, client_id, client_channel: discord.TextChannel):
        super().__init__(label="Принять клиента", style=discord.ButtonStyle.success, custom_id=f"accept_client_button_{client_id}")
        self.client_id = client_id
        self.client_channel = client_channel

    async def callback(self, interaction: discord.Interaction):
        broker_id = interaction.user.id
        if not any(role.id == 1378264261091921949 for role in interaction.user.roles):
            await interaction.response.send_message("Только брокер может принять этого клиента.", ephemeral=True)
            return

        # Добавить брокера в канал клиента
        guild = interaction.guild
        broker = guild.get_member(broker_id)
        if not broker:
            await interaction.response.send_message("Брокер не найден в гильдии.", ephemeral=True)
            return
        client_member = guild.get_member(self.client_id)
        if not client_member:
            await interaction.response.send_message("Клиент не найден в гильдии.", ephemeral=True)
            return
        channel = interaction.guild.get_channel(self.client_channel)  # <- получаем канал по ID
        if not channel:
            await interaction.response.send_message("Канал клиента не найден.", ephemeral=True)
            return

        await channel.set_permissions(
            broker,
            view_channel=True,
            send_messages=True,
            read_message_history=True
        )

        view = self.view
        view.clear_items()  # очищаем все кнопки
     # Добавляем кнопку отказа
        view = (DeclineClientView(client_id=self.client_id, broker_id=broker_id))

        await interaction.response.edit_message(content=f"Клиент принят брокером {broker.display_name}.", view=view)
        # Можно отправить уведомление клиенту или другим брокерам

        if channel:
            message = await channel.send(f"{client_member.mention} Ваш проект принят брокером {broker.mention}.", view=None)
            message_id = message.id        
            view = AllowPostView(client_id=self.client_id, broker_id=broker_id, message_id=message_id)
            await message.edit(view=view)

        
            broker_storage[self.client_id] = {
                "client_id": self.client_id,
                "channel_id": self.client_channel,
                "broker_id": broker_id,
                "message_id": message_id
            }
            stoge.save_broker()

        waiting_info = waiting_messages.get(self.client_id)
        if waiting_info:
            if channel:
                try:
                    msg = await channel.fetch_message(waiting_info["message_id"])
                    await msg.delete()
                except Exception:
                    pass
            del waiting_messages[self.client_id]
            stoge.save_wm()

class DeclineClientButton(discord.ui.Button):
    def __init__(self, client_id, broker_id):
        super().__init__(label="Отказаться от клиента", style=discord.ButtonStyle.danger, custom_id=f"decline_client_button_{client_id}")
        self.client_id = client_id
        self.broker_id = broker_id

    async def callback(self, interaction: discord.Interaction):
        broker_id = interaction.user.id
        if broker_storage.get(self.client_id) != broker_id:
            await interaction.response.send_message("Вы не связаны с этим клиентом.", ephemeral=True)
            return

        # Удаляем брокера из хранилища
        del broker_storage[self.client_id]
        stoge.save_broker()

        # Убираем права брокера на канал
        channel = interaction.channel
        guild = interaction.guild
        broker = guild.get_member(broker_id)
        await channel.set_permissions(broker, overwrite=None)

        client_member = guild.get_member(self.client_id)
        # Найти канал клиента (например, если хранится или можно определить по имени)
        channel_name = f"📁・project-{client_member.name.lower()}"
        client_channel = discord.utils.get(guild.text_channels, name=channel_name)
        waiting_msg = await client_channel.send(f"{client_member.mention}, ожидайте подключения брокера.")
        waiting_messages[self.client_id] = {
            "channel_id": waiting_msg.channel.id,
            "message_id": waiting_msg.id
        }
        stoge.save_wm()
        await notify_brokers_new_client(guild, client_member, client_channel)

        await interaction.response.edit_message(content="Вы отказались от клиента.", view=None)

class AllowPostButton(discord.ui.Button):
    def __init__(self, client_id, broker_id, message_id):
        super().__init__(label="Разрешить публикацию", style=discord.ButtonStyle.primary, custom_id=f"allow_post_button_{client_id}_{message_id}")
        self.client_id = client_id
        self.broker_id = broker_id
        self.message_id = message_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.broker_id:
            await interaction.response.send_message("Только брокер может разрешить публикацию.", ephemeral=True)
            return
        
        channel = interaction.channel
        try:
            message = await channel.fetch_message(self.message_id)
        except discord.NotFound:
            await interaction.response.send_message("Сообщение не найдено.", ephemeral=True)
            return

        # Сохраняем состояние, что брокер разрешил публикацию
        allowed_posts[self.client_id] = True
        stoge.save_allowed()

        # Меняем кнопку: можно её либо удалить, либо деактивировать

        view = PublishProjectView(client_id=self.client_id, message_id=self.message_id)
        await message.edit(view=view)

        await interaction.response.send_message("Публикация разрешена.", ephemeral=True)

class PublishProjectButton(discord.ui.Button):
    def __init__(self, client_id, message_id):
        super().__init__(label="Опубликовать проект", style=discord.ButtonStyle.success, custom_id=f"publish_project_button_{client_id}_{message_id}")
        self.client_id = client_id
        self.message_id = message_id

    async def callback(self, interaction: discord.Interaction):
        if not allowed_posts.get(self.client_id):
            await interaction.response.send_message("Брокер еще не разрешил публикацию.", ephemeral=True)
            return
        await interaction.response.send_modal(CreateProjectModal(client_id=self.client_id, message_id=self.message_id))

        # Здесь логика публикации проекта (например, добавление проекта в список)

        # Удаляем кнопку после публикации

class UpdateCollectedButton(discord.ui.Button):
    def __init__(self, author_id: int, project_name: str, ):
        super().__init__(
            label="Обновить сумму",
            style=discord.ButtonStyle.grey,
            custom_id=f"update_collected_{project_name}"
        )
        self.author_id = author_id
        self.project_name = project_name

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author_id and interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не автор этого проекта и не имеете прав.", ephemeral=True)
            return

        await interaction.response.send_modal(UpdateCollectedModal(self.project_name))


class UpdateCollectedModal(discord.ui.Modal, title="Обновить сумму"):

    def __init__(self, project_name: str):
        super().__init__()
        self.project_name = project_name

        self.collected_input = discord.ui.TextInput(
            label="Собрано сейчас",
            style=discord.TextStyle.short,
            placeholder="Введите новую сумму",
            required=True
        )
        self.add_item(self.collected_input)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            collected = int(self.collected_input.value.replace(' ', '').replace(',', ''))
        except ValueError:
            await interaction.response.send_message("Ошибка: введена неверная сумма.", ephemeral=True)
            return

        if self.project_name not in investment_storage:
            await interaction.response.send_message("Проект не найден.", ephemeral=True)
            return

        data = investment_storage[self.project_name]
        if collected <= data["collected"]:
            await interaction.response.send_message("Собранная сумма не может уменьшаться или оставаться той же.", ephemeral=True)
            return

        timestamp = datetime.now().strftime("%d.%m.%Y %H:%M")
        data["collected"] = collected
        data["timestamp"] = timestamp
        stoge.save_investments()
        

        channel1 = channel
        if not channel:
            await interaction.response.send_message("Канал не найден.", ephemeral=True)
            return

        try:
            msg = await channel.fetch_message(data["message_id"])
        except:
            await interaction.response.send_message("Сообщение не найдено.", ephemeral=True)
            return

        embed = msg.embeds[0]
        embed.set_footer(text=f"Собрано: {collected} ар / {data['goal']} ар  ||  Последнее изменение: {timestamp}")
        
        if collected >= data["goal"]:
            await msg.edit(embed=embed, view=None)
            await interaction.response.send_message(f"Сумма инвестиций по проекту **{self.project_name}** достигла цели и закрыта.", ephemeral=True)
            await interaction.channel.edit(name= f"⌛・project-{unidecode(self.name.value).lower().replace(' ', '-')}", category_id=1378320349346660402, reason="Новый этап проекта")
            project_slug = f"💸・investment-in-{unidecode(self.project_name).lower().replace(' ', '-')}"
            for channel in interaction.guild.text_channels:
                if channel.name.startswith(project_slug):
                    await channel.edit(name=f"⌛・investment-in-{unidecode(self.project_name).lower().replace(' ', '-')}",category_id=1378320349346660402, reason=f"Проект '{self.project_name}' достиг цели")
        else:
            await msg.edit(embed=embed)
            await interaction.response.send_message(f"Сумма инвестиций по проекту **{self.project_name}** обновлена на **{collected:,}**.", ephemeral=True)

class CreateProjectModal(discord.ui.Modal, title="Создание инвестиционного проекта"):
    name = discord.ui.TextInput(label="Название проекта", placeholder="Введите название", required=True, max_length=100)
    description = discord.ui.TextInput(label="Описание проекта", style=discord.TextStyle.paragraph, required=True, max_length=1000)
    goal = discord.ui.TextInput(label="Цель сбора (число)", placeholder="Введите сумму", required=True, min_length=3, max_length=10)
    image = discord.ui.TextInput(label="URL большого изображения (необязательно)", required=False)
    thumbnail = discord.ui.TextInput(label="URL миниатюры (необязательно)", required=False)

    def __init__(self, client_id: int, message_id: int):
        super().__init__()
        self.client_id = client_id
        self.message_id = message_id

    async def on_submit(self, interaction: discord.Interaction):
        # Валидация и создание проекта по логике из /create
        try:
            goal_int = int(self.goal.value)
        except ValueError:
            await interaction.response.send_message("Цель сбора должна быть числом.", ephemeral=True)
            return
        
        if goal_int < 100:
            await interaction.response.send_message("Минимальная сумма сбора — 100.", ephemeral=True)
            return
        
        # Проверка URL-ов
        def is_valid_url(url: str) -> bool:
            return url.startswith("http://") or url.startswith("https://")
        
        image_url = self.image.value if self.image.value else "0"
        thumbnail_url = self.thumbnail.value if self.thumbnail.value else "0"
        
        if image_url != "0" and not is_valid_url(image_url):
            await interaction.response.send_message("Неверный URL для большого изображения.", ephemeral=True)
            return
        if thumbnail_url != "0" and not is_valid_url(thumbnail_url):
            await interaction.response.send_message("Неверный URL для миниатюры.", ephemeral=True)
            return

        if self.name.value in investmets.investment_storage:
            await interaction.response.send_message("Проект с таким названием уже существует.", ephemeral=True)
            return

        collected = 0
        timestamp = datetime.now().strftime("%d.%m.%Y %H:%M")
        member = interaction.guild.get_member(interaction.user.id)
        author_name = member.display_name if member else interaction.user.name
        
        channel = interaction.guild.get_channel(1378480747328966697)  # 1378480747328966697 - тест
        if not channel:
            await interaction.response.send_message("Канал для публикаций не найден.", ephemeral=True)
            return
        
        embed = discord.Embed(title=self.name.value, description=self.description.value, color=discord.Color.green())
        embed.set_author(name=author_name, icon_url=interaction.user.avatar.url)
        if image_url != "0":
            embed.set_image(url=image_url)
        if thumbnail_url != "0":
            embed.set_thumbnail(url=thumbnail_url)
        embed.set_footer(text=f"Собрано: {collected} ар / {goal_int} ар  ||  Последнее изменение: {timestamp}")

        message = await channel.send(content=f"### <@&1378264261071077417> новый проект доступен в <#1378264262384029768>", embed=embed)

        investmets.investment_storage[self.name.value] = {
            "description": self.description.value,
            "author_id": interaction.user.id,
            "collected": collected,
            "goal": goal_int,
            "message_id": message.id,
            "channel_id": interaction.channel.id,
            "thumbnail_url": thumbnail_url,
            "image_url": image_url,
            "timestamp": timestamp
        }
        investmets.save_investments()

        role = interaction.guild.get_role(1378306331076857957)  # Роль для создателя
        if role:
            await interaction.user.add_roles(role, reason="Создан инвестиционный проект")

        await interaction.response.send_message("Инвестиционное предложение создано.", ephemeral=True)

        channel1 = interaction.channel
        try:
            message = await channel1.fetch_message(self.message_id)
        except discord.NotFound:
            await interaction.response.send_message("Сообщение не найдено.", ephemeral=True)
            return
        
        del allowed_posts[self.client_id]
        stoge.save_allowed()
        view = UpdateCollectedView(author_id=self.client_id, project_name=self.name.value)
        await message.edit(view=view)
        await interaction.channel.edit(name= f"⌛・project-{unidecode(self.name.value).lower().replace(' ', '-')}", category_id=1378320349346660402, reason="Новый этап проекта")


async def notify_brokers_new_client(guild, client_id, client_channel: discord.TextChannel ):

    # Канал или место, где брокеры получают уведомления
    broker_channel = guild.get_channel(1378322001403449346)

    broker_embed = discord.Embed(
            title="Новый клиент для проекта",
            description=f"Пользователь <@{client_id}> хочет создать проект.",
            color=discord.Color.orange()
        )

    # Создаём View с кнопками Принять/Отказаться (для брокеров только Принять)
    view = AssignBrokerView(client_id=client_id, client_channel=client_channel)

    await broker_channel.send(content="<@&1378264261091921949>", embed=broker_embed, view=view)


class SomeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(CreateProjectButton())

class AssignBrokerView(View):
    def __init__(self, client_id: int, client_channel: discord.TextChannel, broker_id: int):
        super().__init__(timeout=None)
        self.add_item(AcceptClientButton(client_id=client_id, client_channel=client_channel, broker_id=broker_id))

class DeclineClientView(discord.ui.View):
    def __init__(self, client_id: int, broker_id: int):
        super().__init__(timeout=None)
        self.add_item(DeclineClientButton(client_id=client_id, broker_id=broker_id))

class AllowPostView(discord.ui.View):
    def __init__(self, client_id: int, broker_id: int, message_id: int):
        super().__init__(timeout=None)
        self.add_item(AllowPostButton(client_id=client_id, broker_id=broker_id, message_id=message_id))

class PublishProjectView(discord.ui.View):
    def __init__(self, client_id: int, message_id):
        super().__init__(timeout=None)
        self.add_item(PublishProjectButton(client_id=client_id, message_id=message_id))

class UpdateCollectedView(discord.ui.View):
    def __init__(self, author_id: int, project_name: str):
        super().__init__(timeout=None)
        self.add_item(UpdateCollectedButton(author_id, project_name))

