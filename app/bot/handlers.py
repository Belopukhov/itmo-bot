from __future__ import annotations

import asyncio
import json
from typing import Any

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import FSInputFile, Message
from openai import OpenAI

from app.bot.classifier import gatekeep, off_topic_reply
from app.config import (CHAT_MODEL, META_PATH, OPENAI_API_KEY,
                        TELEGRAM_BOT_TOKEN)
from app.parser.scrape_itmo import scrape_all
from app.rag.index import build_corpus, build_index
from app.rag.retriever import retrieve_context
from app.recommend.recommender import recommend

client = OpenAI(api_key=OPENAI_API_KEY)

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

HELP = (
    "Я помогаю выбрать между двумя магистратурами ИТМО: \n"
    "• Искусственный интеллект\n"
    "• Управление ИИ‑продуктами (AI Product)\n\n"
    "Команды:\n"
    "/ask <вопрос> — спросить про условия/план/курсы\n"
    "/recommend <бэкграунд> — получить рекомендацию и элективы\n"
    "/plan — прислать учебные планы\n"
    "/reload — обновить данные (скачать планы и перестроить индекс)"
)


async def _ensure_index():
    import os
    if not os.path.exists(META_PATH):
        await _reload()


async def _reload():
    meta = scrape_all()
    corpus = build_corpus({k: v.__dict__ if hasattr(v, '__dict__') else v for k, v in meta.items()})
    build_index(corpus)


@dp.message(Command("start"))
async def on_start(message: Message):
    await _ensure_index()
    await message.answer("Привет! " + HELP)


@dp.message(Command("reload"))
async def on_reload(message: Message):
    await message.answer("Обновляю данные, подождите ~30–60 секунд…")
    await _reload()
    await message.answer("Готово! Данные обновлены и проиндексированы.")


@dp.message(Command("ask"))
async def on_ask(message: Message):
    q = message.text.split(" ", 1)[1] if " " in message.text else ""
    if not q:
        return await message.answer("Напишите вопрос после команды: /ask <вопрос>")

    if not gatekeep(q):
        return await message.answer(off_topic_reply())

    context = retrieve_context(q, k=7)

    prompt = (
        "Ты консультант для абитуриента. Отвечай строго по контексту. "
        "Если ответа в контексте нет — так и скажи. Не выдумывай.\n\n"
        f"Контекст:\n{context}\n\n"
        f"Вопрос: {q}\n\n"
        "Краткий и точный ответ на русском:"
    )

    resp = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )
    answer = resp.choices[0].message.content
    await message.answer(answer[:4000])


@dp.message(Command("recommend"))
async def on_recommend(message: Message):
    bg = message.text.split(" ", 1)[1] if " " in message.text else ""
    if not bg:
        return await message.answer("Опишите ваш бэкграунд после команды: /recommend <бэкграунд>")

    rec = recommend(bg)
    prog_name = {
        "ai": "Искусственный интеллект",
        "ai_product": "Управление ИИ‑продуктами/AI Product",
    }[rec["program"]]

    electives = "\n".join(f"• {e}" for e in rec["electives"]) or "— (элективы не найдены в плане, обновите /reload)"

    await message.answer(
        f"Рекомендация: {prog_name}\n\n" \
        f"Подходящие элективы (эвристически из плана):\n{electives}"
    )


@dp.message(Command("plan"))
async def on_plan(message: Message):
    import json
    import os
    if not os.path.exists(META_PATH):
        return await message.answer("Данные пока не загружены. Нажмите /reload")
    meta = json.load(open(META_PATH, "r", encoding="utf-8"))

    sent_any = False
    for slug in ("ai", "ai_product"):
        info = meta.get(slug) or {}
        pth = info.get("plan_local_path")
        if pth and os.path.exists(pth):
            await message.answer_document(FSInputFile(pth))
            sent_any = True
    if not sent_any:
        await message.answer("Не нашел локальные файлы учебных планов. Попробуйте /reload")


@dp.message(F.text)
async def fallback(message: Message):
    # Любая другая фраза — как /ask
    message.text = "/ask " + (message.text or "")
    await on_ask(message)


async def run():
    await _ensure_index()
    await dp.start_polling(bot)
