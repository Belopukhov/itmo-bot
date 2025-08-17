import os

from dotenv import load_dotenv

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-large")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")

AI_URL = "https://abit.itmo.ru/program/master/ai"
AIP_URL = "https://abit.itmo.ru/program/master/ai_product"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
PLANS_DIR = os.path.join(DATA_DIR, "plans")
CORPUS_PATH = os.path.join(DATA_DIR, "corpus.jsonl")
META_PATH = os.path.join(DATA_DIR, "meta.json")
INDEX_PATH = os.path.join(DATA_DIR, "index.npz")

os.makedirs(PLANS_DIR, exist_ok=True)
