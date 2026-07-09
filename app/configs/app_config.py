import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

ASSETS_DIR = PROJECT_ROOT / "assets"
OUTPUT_DIR = PROJECT_ROOT / "output"

MODEL = os.getenv("OPENAI_MODEL")

USERNAME_KEY = os.getenv("USERNAME_KEY")
PASSWORD_KEY = os.getenv("PASSWORD_KEY")
