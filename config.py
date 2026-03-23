import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID"))
VIBE_ROLE = int(os.getenv("VIBETEAM_ROLE_ID"))