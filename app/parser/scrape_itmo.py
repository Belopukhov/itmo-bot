from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

import requests
from bs4 import BeautifulSoup

from app.config import AI_URL, AIP_URL, DATA_DIR, META_PATH, PLANS_DIR

# Вспомогательная функция: нормализация пробелов
_norm = lambda s: re.sub(r"\s+", " ", s or "").strip()

@dataclass
class ProgramMeta:
    slug: str
    title: str
    url: str
    cost_per_year_rub: Optional[int]
    study_form: Optional[str]
    duration_years: Optional[float]
    lang: Optional[str]
    dorm: Optional[bool]
    military: Optional[bool]
    accreditation: Optional[bool]
    manager_name: Optional[str]
    manager_email: Optional[str]
    manager_phone: Optional[str]
    directions: List[Dict]  # [{code, name, budget, target, contract}]
    plan_local_path: Optional[str]  # data/plans/*.pdf

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ITMO-Scraper/1.0)"}

PLAN_BUTTON_TEXT = "Скачать учебный план"

PROGRAMS = {
    "ai": AI_URL,
    "ai_product": AIP_URL,
}

# --- Основной парсер страницы ---

def fetch_html(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text


def parse_program_page(slug: str, html: str) -> ProgramMeta:
    soup = BeautifulSoup(html, "html.parser")

    # Заголовок
    h1 = soup.find("h1")
    title = _norm(h1.get_text(" ")) if h1 else slug

    # Простые флаги
    txt = _norm(soup.get_text(" "))

    def _bool_has(word: str) -> Optional[bool]:
        if word in txt:
            return True
        return None

    # Стоимость (например: 599 000 ₽)
    cost = None
    m = re.search(r"стоимость[^\d]*(\d[\d\s]{2,})\s*₽", txt, re.I)
    if m:
        cost = int(re.sub(r"\s+", "", m.group(1)))

    # Длительность (2 года)
    duration = None
    m = re.search(r"длительность\s*(\d+(?:[\.,]\d+)?)\s*г", txt, re.I)
    if m:
        duration = float(m.group(1).replace(",", "."))

    # Язык
    lang = "русский" if "язык обучения русский" in txt.lower() else None

    # Менеджер
    manager_name = None
    manager_email = None
    manager_phone = None
    # Поищем рядом с ключевыми словами
    mname = soup.find(text=re.compile(r"Менеджер программы", re.I))
    if mname:
        block = mname.find_parent()
        if block:
            block_text = _norm(block.get_text(" "))
            # Имя в той же секции
            m2 = re.search(r"Менеджер программы\s*(.+?)\s+(?:\+7|\w+@)", block_text)
            if m2:
                manager_name = m2.group(1).strip()
            # email
            m3 = re.search(r"([\w\.-]+@[\w\.-]+)", block_text)
            if m3:
                manager_email = m3.group(1)
            # телефон
            m4 = re.search(r"\+7[\d\-\s\(\)]+", block_text)
            if m4:
                manager_phone = _norm(m4.group(0))

    # Направления и места (бюджет/цел/контракт)
    directions: List[Dict] = []
    # Ищем паттерны вида: 09.04.01 ... 51 бюджетных 4 целевая 55 контрактных
    for mdir in re.finditer(r"(\d{2}\.\d{2}\.\d{2}).{0,120}?([А-Яа-яA-Za-z /-]{5,60}?)(\d+)\s+бюджетн.+?(\d+)\s+целев.+?(\d+)\s+контрактн",
                            txt, re.I | re.S):
        code = mdir.group(1)
        name = _norm(mdir.group(2))
        budget = int(mdir.group(3))
        target = int(mdir.group(4))
        contract = int(mdir.group(5))
        directions.append({
            "code": code, "name": name, "budget": budget,
            "target": target, "contract": contract,
        })

    meta = ProgramMeta(
        slug=slug,
        title=title,
        url=PROGRAMS[slug],
        cost_per_year_rub=cost,
        study_form="очная" if "форма обучения очная" in txt.lower() else None,
        duration_years=duration,
        lang=lang,
        dorm=_bool_has("общежитие"),
        military=_bool_has("военный учебный центр"),
        accreditation=_bool_has("гос. аккредитация"),
        manager_name=manager_name,
        manager_email=manager_email,
        manager_phone=manager_phone,
        directions=directions,
        plan_local_path=None,
    )
    return meta


# --- Поиск и загрузка «Скачать учебный план» ---

from pathlib import Path


def find_plan_href_static(html: str) -> Optional[str]:
    soup = BeautifulSoup(html, "html.parser")
    # 1) Прямая ссылка с текстом
    a = soup.find("a", string=re.compile(r"Скачать учебный план", re.I))
    if a and a.get("href"):
        return a.get("href")
    # 2) Любая ссылка, где в href встречается plan / pdf
    for tag in soup.find_all("a", href=True):
        if re.search(r"plan|учебн|pdf|upl|file|upload|plan", tag["href"], re.I):
            return tag["href"]
    return None


def absolutize(base: str, href: str) -> str:
    if href.startswith("http"):
        return href
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        from urllib.parse import urljoin
        return urljoin(base, href)
    from urllib.parse import urljoin
    return urljoin(base + "/", href)


def download(url: str, dst: Path) -> Path:
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    dst.write_bytes(r.content)
    return dst


def download_plan_with_playwright(page_url: str, dst: Path) -> Optional[Path]:
    """На случай, если кнопка генерируется JS и нужна эмуляция клика."""
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return None

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.goto(page_url, wait_until="networkidle")
        # Клик по кнопке с текстом
        try:
            page.get_by_text(PLAN_BUTTON_TEXT, exact=False).click(timeout=5000)
        except Exception:
            # Иногда кнопка — в секции «Учебный план»
            try:
                page.get_by_role("button", name=re.compile("учебный план", re.I)).click(timeout=5000)
            except Exception:
                pass
        # Ждем загрузку
        download_obj = page.expect_download(timeout=10000)
        download_path = download_obj.value.path()
        if download_path:
            Path(download_path).replace(dst)
            context.close(); browser.close()
            return dst
        context.close(); browser.close()
    return None


def fetch_and_parse_program(slug: str) -> ProgramMeta:
    url = PROGRAMS[slug]
    html = fetch_html(url)
    meta = parse_program_page(slug, html)

    plan_href = find_plan_href_static(html)
    plan_path = Path(PLANS_DIR) / (f"{slug}_plan.pdf")

    if plan_href:
        plan_url = absolutize(url, plan_href)
        try:
            download(plan_url, plan_path)
            meta.plan_local_path = str(plan_path)
        except Exception:
            # Падение на прямой загрузке — пробуем playwright
            got = download_plan_with_playwright(url, plan_path)
            if got:
                meta.plan_local_path = str(plan_path)
    else:
        # Пробуем через playwright сразу
        got = download_plan_with_playwright(url, plan_path)
        if got:
            meta.plan_local_path = str(plan_path)

    return meta


def save_meta(all_meta: Dict[str, ProgramMeta]):
    out = {k: asdict(v) for k, v in all_meta.items()}
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


def scrape_all() -> Dict[str, ProgramMeta]:
    all_meta: Dict[str, ProgramMeta] = {}
    for slug in PROGRAMS:
        meta = fetch_and_parse_program(slug)
        all_meta[slug] = meta
        # Небольшая пауза
        time.sleep(0.5)
    save_meta(all_meta)
    return all_meta
