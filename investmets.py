import discord
import config
from discord.ext import commands
from discord import app_commands
from unidecode import unidecode
from storage import stoge
from storage.stoge import investment_storage, broker_storage


class InvestButton(discord.ui.Button):
    def __init__(self, parent_view: discord.ui.View):
        super().__init__(label="Инвестировать", style=discord.ButtonStyle.success, custom_id="invest_button")
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction):
        project_name = self.parent_view.selected_project
        if not project_name:
            await interaction.response.send_message("Сначала выберите проект из списка.", ephemeral=True)
            return

        project_data = self.parent_view.projects[project_name]
        
        
        await interaction.response.defer(ephemeral=True)

        guild = interaction.guild
        owner_user = guild.get_member(project_data.get("author_id"))
        broker_data = broker_storage.get(owner_user.id)
        broker_id = broker_data["broker_id"] if broker_data else None
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            owner_user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
        }
        if broker_id:
            broker_member = guild.get_member(broker_id)
            if broker_member:
                overwrites[broker_member] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        channel_name = f"💸・investment-in-{unidecode(project_name).lower().replace(' ', '-')}-from-{unidecode(interaction.user.name).lower().replace(' ', '-')}"
        existing_channel = discord.utils.get(guild.text_channels, name=channel_name)
        if existing_channel:
            await interaction.followup.send(f"Канал для обсуждения **{project_name}** уже существует: {existing_channel.mention}", ephemeral=True)
            return

        category = discord.utils.get(guild.categories, id=1378264261838766136)  # поменяй на нужный айди категории
        channel = await guild.create_text_channel(channel_name, overwrites=overwrites, category=category, reason="Новый инвестор")
        
        # Можно добавить сообщение с кнопками в этот канал
        await channel.send(f"<@{broker_id}>\n{interaction.user.mention} хочет инвестировать в проект {owner_user.mention}.")

        await interaction.followup.send(f"Канал {channel.mention} создан.", ephemeral=True)

class ListButton(discord.ui.Button):
    def __init__(self, bot):
        super().__init__(label="Список проектов", style=discord.ButtonStyle.success, custom_id="list_button_fixed")
        self.bot = bot

    async def callback(self, interaction: discord.Interaction):
        from investmets import investment_storage, ProjectSelectView
        import config

        embed = discord.Embed(
            title="Список инвестиционных проектов",
            description="Выберите проект из списка ниже",
            color=discord.Color.blurple()
        )

        for name, data in list(investment_storage.items())[:25]:
            author = interaction.guild.get_member(data["author_id"])
            author_name = author.display_name if author else "Неизвестен"
            embed.add_field(
                name=name,
                value=f"Собрано: **{data['collected']} ар / {data['goal']}ар**\nАвтор: {author_name}",
                inline=False
            )

        embed.set_footer(text=f"Всего проектов: {len(investment_storage)}")

        view = ProjectSelectView(user=interaction.user, projects=investment_storage)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        if interaction.user.id not in config.log_ignor_user:
            log_channel = self.bot.get_channel(config.log_command_channel)
            if log_channel:
                log_text = discord.Embed(
                    title="Просмотр списка инвестиций",
                    description=f"{interaction.user.mention} использовал кнопку просмотра списка в {interaction.channel.mention}",
                    color=discord.Color.orange()
                )
                await log_channel.send(embed=log_text)

class BackButton(discord.ui.Button):
    def __init__(self, parent_view: discord.ui.View):
        super().__init__(label="Назад", style=discord.ButtonStyle.secondary, custom_id="back_button")
        self.parent_view = parent_view

    async def callback(self, interaction: discord.Interaction):
        # Сбрасываем выбранный проект
        self.parent_view.selected_project = None
        projects = self.parent_view.projects

        # Создаём новый View и добавляем в него ProjectSelect
        new_view = discord.ui.View(timeout=180)
        new_view.projects = projects  # добавим вручную, если нужно
        new_view.selected_project = None

        project_select = ProjectSelect(parent_view=new_view, user=interaction.user, projects=projects)
        new_view.add_item(project_select)

        # Показываем начальный эмбед со списком проектов
        embed = discord.Embed(
            title="Список инвестиционных проектов",
            description="Выберите проект из списка ниже",
            color=discord.Color.blurple()
        )
        for name, data in self.parent_view.projects.items():
            embed.add_field(name=name, value=f"Собрано: **{data.get('collected', 0)} / {data.get('goal', 0)}**", inline=False)
        embed.set_footer(text=f"Всего проектов: {len(self.parent_view.projects)}")

        await interaction.response.edit_message(embed=embed, view=new_view)


class ListView(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.add_item(ListButton(bot))

class InvestmentView(discord.ui.View):
    def __init__(self, user: discord.User | None = None, projects: dict | None = None):
        super().__init__(timeout=None)
        self.user = user
        self.projects = projects or {}
        self.selected_project = None

        self.select = ProjectSelect(self, user, self.projects)
        self.add_item(self.select)
        self.add_item(InvestButton(self))
        self.add_item(BackButton(self))

class ProjectSelectView(discord.ui.View):
    def __init__(self, user, projects):
        super().__init__(timeout=None)
        self.selected_project = None
        self.projects = projects
        self.add_item(ProjectSelect(self, user, projects))


class ProjectSelect(discord.ui.Select):
    def __init__(self, parent_view: discord.ui.View, user: discord.User, projects: dict):
        self.parent_view = parent_view
        self.user = user
        options = [
            discord.SelectOption(
                label=name,
                description=data.get("description", "Без описания")[:100],
                value=name
            )
            for name, data in projects.items()
        ] if projects else [
            discord.SelectOption(label="Нет проектов", value="none", description="Нет доступных проектов")
        ]

        super().__init__(
            placeholder="Выберите проект...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="project_select"
        )

    async def callback(self, interaction: discord.Interaction):
        project_name = self.values[0]
        if project_name == "none":
            await interaction.response.send_message("Нет проектов для выбора.", ephemeral=True)
            return

        self.parent_view.selected_project = project_name
        project_data = self.parent_view.projects[project_name]
        

        author = interaction.guild.get_member(project_data.get("author_id"))
        author_name = author.display_name if author else "Неизвестен"
        author_avatar = author.display_avatar.url if author else None

        embed = discord.Embed(
            title=f"{project_name}",
            description=project_data.get("description", "Описание отсутствует"),
            color=discord.Color.green()
        )

        if author:
            embed.set_author(name=author_name, icon_url=author_avatar)
        else:
            embed.set_author(name="Неизвестен")

# Можно добавить миниатюру и основное изображение, если нужно
        thumbnail_url = project_data.get("thumbnail_url")
        if thumbnail_url == "0":
            thumbnail_url = None
        if thumbnail_url and thumbnail_url.startswith(("http://", "https://")):
            embed.set_thumbnail(url=thumbnail_url)

        image_url = project_data.get("image_url")
        if image_url == "0":
            image_url = None
        if image_url and image_url.startswith(("http://", "https://")):
            embed.set_image(url=image_url)

        embed.set_footer(text=f"Собрано: {project_data.get('collected', 0)} ар / {project_data.get('goal', 0)}ар  ||  Последнее изменение: {project_data.get('timestamp', 0)}")

        view = discord.ui.View()
        view.add_item(InvestButton(self.parent_view))  # Передаём view, а не author_id
        view.add_item(BackButton(self.parent_view)) 
        # Обновляем сообщение — показываем embed с деталями и кнопками
        await interaction.response.edit_message(embed=embed, view=view)


class InvestmentCog(app_commands.Group):
 def __init__(self, bot: commands.Bot):
        super().__init__(name="investment", description="управление инвестициями", guild_ids=[1378264260605378703])  # ✅
        self.bot = bot
        stoge.load_investments()
 async def autocomplete_names(self, interaction: discord.Interaction, current: str):
        suggestions = []
        for name, data in investment_storage.items():
            if (
                interaction.user.id == data["author_id"]
                or interaction.user.guild_permissions.manage_messages
            ) and current.lower() in name.lower():
                suggestions.append(app_commands.Choice(name=name, value=name))
        return suggestions[:25]

 @app_commands.command(name="delete", description="удалить инвестиционный проект")
 @app_commands.describe(name="Название проекта")
 @app_commands.autocomplete(name=autocomplete_names)
 async def delete(self, interaction: discord.Interaction, name: str):
        data = investment_storage[name]
        if interaction.user.id != data["author_id"] and interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не автор этого проекта и не имеете прав.", ephemeral=True)
            return
        if name not in investment_storage:
            await interaction.response.send_message("Проект не найден.", ephemeral=True)
            return

        # Попробуем удалить сообщение, если оно ещё существует
        channel = interaction.guild.get_channel(data["channel_id"])
        if channel:
            try:
                message = await channel.fetch_message(data["message_id"])
                await message.delete()
            except:
                pass  # Игнорируем, если сообщение уже удалено

        del investment_storage[name]
        stoge.save_investments()
        role = interaction.guild.get_role(1378049012841844806)
        member = interaction.guild.get_member(data["author_id"])
        if role and member and role in member.roles:
            await member.remove_roles(role, reason="Инвестиция удалена")
        await interaction.response.send_message(f"Проект **{name}** успешно удалён.", ephemeral=True)
        project_slug = f"💸・investment-in-{unidecode(name).lower().replace(' ', '-')}"
        for channel in interaction.guild.text_channels:
            if channel.name.startswith(project_slug):
                await channel.delete(reason=f"Проект '{name}' удалён")

        if interaction.user == self.bot.user or interaction.user.id in config.log_ignor_user:
            return
        log_channel = self.bot.get_channel(config.log_command_channel)
        if log_channel:
            log_text = discord.Embed(
            title = "Удаление инвестиции через команду",
            description = f"{interaction.user.mention} использовал `/investment delete {name}` в {interaction.channel.mention}",
            color = discord.Color.red()
            )
            await log_channel.send(content=f"<@640069373108813824>",embed=log_text)
        pass
