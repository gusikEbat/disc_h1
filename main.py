import os
import io
import re
import asyncio
from datetime import datetime

import discord
from discord.ext import commands
from discord import app_commands
from dotenv import load_dotenv
import aiohttp

load_dotenv()

TOKEN = os.getenv("TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))
VIBETEAM_ROLE_ID = int(os.getenv("VIBETEAM_ROLE_ID"))
PLAYER_ROLE_ID = int(os.getenv("PLAYER_ROLE_ID"))
TRANSCRIPTS_CHANNEL_ID = int(os.getenv("TRANSCRIPTS_CHANNEL_ID"))

MC_API_URL = os.getenv("MC_API_URL")
MC_API_SECRET = os.getenv("MC_API_SECRET")

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

ticket_meta = {}
pending_forms = {}

APPROVE_TEXT = "Привет! Тебя добавили в вайтилст сервер! IP: vibe.vibewood.space"
REJECT_TEXT = "Привет! Тебе отказали в заявке!"

# -------------------- MINECRAFT API --------------------

async def add_to_whitelist(nick):
    payload = {
        "secret": MC_API_SECRET,
        "nickname": nick
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(MC_API_URL, json=payload) as r:
                text = await r.text()
                if r.status == 200:
                    return True, text
                return False, text
    except Exception as e:
        return False, str(e)

# -------------------- DISCORD --------------------

def has_vibeteam(member):
    return any(r.id == VIBETEAM_ROLE_ID for r in member.roles)

def get_ticket_number(guild):
    nums = []
    for ch in guild.text_channels:
        m = re.match(r"ticket-(\d+)", ch.name)
        if m:
            nums.append(int(m.group(1)))
    return max(nums)+1 if nums else 1

# -------------------- CREATE TICKET --------------------

async def create_ticket(guild, user, data):
    num = get_ticket_number(guild)
    channel = await guild.create_text_channel(f"ticket-{num}")

    embed = discord.Embed(title="Заявка", color=discord.Color.green())
    for k, v in data.items():
        embed.add_field(name=k, value=v, inline=False)

    msg = await channel.send(user.mention, embed=embed)
    await msg.add_reaction("✅")
    await msg.add_reaction("❌")

    ticket_meta[channel.id] = {
        "user": user.id,
        "nick": data["Ник"]
    }

    return channel

# -------------------- MODAL --------------------

class RegModal(discord.ui.Modal, title="Заявка"):
    nick = discord.ui.TextInput(label="Ник")
    age = discord.ui.TextInput(label="Возраст")
    gender = discord.ui.TextInput(label="Пол")
    plans = discord.ui.TextInput(label="Что будешь делать", style=discord.TextStyle.paragraph)
    source = discord.ui.TextInput(label="Откуда узнал")

    async def on_submit(self, interaction: discord.Interaction):
        pending_forms[interaction.user.id] = {
            "Ник": str(self.nick),
            "Возраст": str(self.age),
            "Пол": str(self.gender),
            "Планы": str(self.plans),
            "Источник": str(self.source)
        }

        await interaction.response.send_message("Ты ознакомился с правилами?", view=RulesView(), ephemeral=True)

# -------------------- RULES --------------------

class RulesSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(options=[
            discord.SelectOption(label="Да"),
            discord.SelectOption(label="Нет")
        ])

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()

        data = pending_forms.get(interaction.user.id)
        if not data:
            return

        data["Правила"] = self.values[0]

        channel = await create_ticket(interaction.guild, interaction.user, data)

        pending_forms.pop(interaction.user.id)

        await interaction.edit_original_response(content=f"Создано: {channel.mention}", view=None)

class RulesView(discord.ui.View):
    def __init__(self):
        super().__init__()
        self.add_item(RulesSelect())

# -------------------- BUTTON --------------------

class CreateButton(discord.ui.Button):
    def __init__(self):
        super().__init__(label="Создать заявку", style=discord.ButtonStyle.green)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(RegModal())

class Panel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(CreateButton())

# -------------------- COMMAND --------------------

@bot.tree.command(name="create_reg")
@app_commands.guilds(discord.Object(id=GUILD_ID))
async def create_reg(interaction: discord.Interaction):
    await interaction.response.send_message("Готово", ephemeral=True)
    await interaction.channel.send("Нажми кнопку", view=Panel())

# -------------------- REACTIONS --------------------

@bot.event
async def on_raw_reaction_add(payload):
    guild = bot.get_guild(payload.guild_id)
    channel = guild.get_channel(payload.channel_id)

    if channel.id not in ticket_meta:
        return

    member = guild.get_member(payload.user_id)

    if not has_vibeteam(member):
        return

    data = ticket_meta[channel.id]
    user = guild.get_member(data["user"])
    nick = data["nick"]

    if str(payload.emoji) == "✅":
        ok, msg = await add_to_whitelist(nick)

        await user.edit(nick=nick)
        role = guild.get_role(PLAYER_ROLE_ID)
        await user.add_roles(role)

        await channel.send(f"Одобрено\n{msg}")
        await channel.delete()

    elif str(payload.emoji) == "❌":
        await channel.send("Отклонено")
        await channel.delete()

# -------------------- READY --------------------

@bot.event
async def on_ready():
    await bot.tree.sync(guild=discord.Object(id=GUILD_ID))
    print("Бот запущен")

bot.run(TOKEN)