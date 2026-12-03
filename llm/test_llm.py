import os

from pathlib import Path
from dotenv import dotenv_values

env_path = Path(__file__).resolve().parent / ".env"

print("Ищем файл:", env_path)
print("Файл существует:", env_path.is_file())

config = dotenv_values(env_path, encoding="utf-8-sig")

print("Найденные переменные:", list(config.keys()))

key = config.get("DEEPSEEK_API_KEY") or ""

print("Длина ключа из файла:", len(key.strip()))

print(
    "Длина ключа из окружения:",
    len(os.getenv("DEEPSEEK_API_KEY", ""))
)