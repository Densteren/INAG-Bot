import discord
from discord import app_commands
import config
from storage.staff_storage import add_staff, edit_staff, remove_staff, get_staff

class StaffCommands(app_commands.Group):
 def __init__(self, bot):
     super().__init__(name="staff", description="персонал", guild_ids=[1378264260605378703])
     self.bot = bot

 @app_commands.command(name="add", description="добавить сотрудника в хранилище")
 @app_commands.describe(
     user="Пользователь-сотрудник",
     roles="Роли сотрудника (через упоминание (@роль))",
     specialization="Специализация",
     max_projects="Макс. количество проектов",
     image_url="Ссылка на изображение",
     description="Краткое описание"
 )
 async def add(self, interaction: discord.Interaction, user: discord.User, roles: str, specialization: str, max_projects: int = 0, image_url: str = "", description: str = ""):
     if interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не имеете прав.", ephemeral=True)
            return
     role_ids = [int(r[3:-1]) for r in roles.split() if r.startswith("<@&") and r.endswith(">")]
     data = {
         "name": user.display_name,
         "roles": role_ids,
         "specialization": specialization,
         "projects": 0,
         "max_projects": max_projects,
         "available": max_projects > 0,
         "image_url": image_url,
         "description": description            
     }
     add_staff(str(user.id), data)
     await interaction.response.send_message(f"Сотрудник {user.mention} добавлен.", ephemeral=True)

 @app_commands.command(name="edit", description="редактировать данные сотрудника")
 @app_commands.describe(
     user="Пользователь-сотрудник",
     roles="Новые роли (через запятую) или оставьте пустым",
     specialization="Новая специализация или оставьте пустым",
     max_projects="Новое макс. количество проектов (0 — не менять)",
     image_url="Новая ссылка на изображение (или пусто)",
     description="Новое описание (или пусто)"
 )
 async def edit(self, interaction: discord.Interaction, user: discord.User, roles: str = "", specialization: str = "", max_projects: int = 0, image_url: str = "", description: str = ""):
     if interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не имеете прав.", ephemeral=True)
            return
     updates = {}
     if roles:
         role_ids = [int(r[3:-1]) for r in roles.split() if r.startswith("<@&") and r.endswith(">")]
         updates["roles"] = role_ids
     if specialization:
         updates["specialization"] = specialization
     if max_projects > 0:
         updates["max_projects"] = max_projects,
     if image_url:
         updates["image_url"] = image_url
     if description:
         updates["description"] = description
     if updates:
         edit_staff(str(user.id), updates)
         await interaction.response.send_message(f"Данные сотрудника {user.mention} обновлены.", ephemeral=True)
     else:
         await interaction.response.send_message("Нет данных для обновления.", ephemeral=True)

 @app_commands.command(name="list", description="список всех сотрудников")
 async def list(self, interaction: discord.Interaction):
     if interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не имеете прав.", ephemeral=True)
            return
     staff = get_staff()
     if not staff:
         await interaction.response.send_message("Хранилище пусто.", ephemeral=True)
         return

     embed = discord.Embed(title="Сотрудники", color=discord.Color.blue())
     for uid, data in staff.items():
         user_id = int(uid)
         user = interaction.guild.get_member(user_id) or await interaction.client.fetch_user(user_id)
         mention = user.mention if user else f"<@{uid}>"
         roles = ", ".join(
         f"<@&{role_id}>" for role_id in data["roles"]
         )
         value = (
         f"Работник: {user.display_name if user else data['name']} ({mention})\n\n"
         f"Роли: {roles}\n\n"
         f"Специальность: {data['specialization']}\n\n"
         f"Загруженность: {data['projects']}/{data['max_projects']}\n\n"
         f"Доступен: {'✅' if data['available'] else '❌'}\n\n"
         )
         embed.add_field(
         name=f"=============================================================",
         value=value + (f"\n{data['description']}" if data.get("description") else ""),
         inline=False
         )
         if data.get("image_url"):
             embed.set_thumbnail(url=data["image_url"])
     await interaction.response.send_message(embed=embed, ephemeral=True)

 @app_commands.command(name="remove", description="удалить сотрудника")
 async def remove(self, interaction: discord.Interaction, user: discord.User):
     if interaction.user.id not in config.owner:
            await interaction.response.send_message("Вы не имеете прав.", ephemeral=True)
            return
     remove_staff(str(user.id))
     await interaction.response.send_message(f"Сотрудник {user.mention} удалён из хранилища.", ephemeral=True)

async def setup(bot):
    bot.tree.add_command(StaffCommands(bot))