import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
from src.config.command_release import CommandReleaseConfig
from src.config.database import init_db
from src.utils.commands import setup_commands
from src.utils.events import setup_events

load_dotenv()
load_dotenv(".env.commands")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)
command_release_config = CommandReleaseConfig.from_env()

init_db()
setup_events(bot, command_release_config)
setup_commands(bot, command_release_config)
bot.run(os.getenv("TOKEN"))