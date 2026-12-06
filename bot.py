import requests
import time
import random
import os
import base64
import io
import json
import re
import textwrap
from PIL import Image, ImageDraw, ImageFont

# ================= НАСТРОЙКИ =================
TG_TOKEN = os.getenv("TG_TOKEN", "")
TG_CHANNEL = os.getenv("TG_CHANNEL", "")
TG_CHANNEL_URL = os.getenv("TG_CHANNEL_URL", "")

VK_TOKEN = os.getenv("VK_TOKEN", "")
VK_GROUP_TOKEN = os.getenv("VK_GROUP_TOKEN", "")
VK_GROUP_ID = os.getenv("VK_GROUP_ID", "")
VK_GROUP_URL = os.getenv("VK_GROUP_URL", "")
VK_API_VERSION = "5.199"

CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "")
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_PROXY = os.getenv("GEMINI_PROXY", "")
GEMINI_MODELS = [
    "gemini-flash-latest", "gemini-flash-lite-latest",
    "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash",
]
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
IMAGE_ENGINE = os.getenv("IMAGE_ENGINE", "gemini")
USED_TOPICS_FILE = os.getenv("USED_TOPICS_FILE", "used_topics.json")
MAX_USED_TOPICS = 1000

CAPTION_BASE = "Жиза? Такого здесь много, не потеряй!"

SPARKS = [
    "работа и дедлайны", "учёба и экзамены", "отношения и свидания", "быт и уборка",
    "интернет и соцсети", "сезоны и погода", "утро и кофе", "транспорт и пробки",
    "деньги и зарплаты", "спорт и зал", "коты и питомцы", "родители и дети",
    "отпуск и дача", "новые технологии", "доставка и курьеры", "маркетплейсы",
    "подписки и тарифы", "техподдержка", "пароли и двухфакторка", "созвоны и камеры",
    "зарядки и кабели", "будильники и snooze", "офисная кухня", "корпоративы",
    "опенспейсы и кондиционеры", "лифты и парковки", "очереди и МФЦ", "принтеры",
    "соседи и ремонт", "ипотека и ЖКХ", "поликлиника и стоматолог", "гороскопы и приметы",
]

PROMPT = """
Ты — стендап-автор мем-канала «Мем-AI-чики». СМЕШНО = узнаваемая правда + неожиданный поворот, а не бессмыслица.

ГЛАВНЫЕ ЗАКОНЫ:
1. СЕТАП — узнаваемая конкретная ситуация из жизни (деталь: время, место, действие). Читатель думает «это про меня».
2. ПАНЧ — ОСМЫСЛЕННОЕ предложение, которое можно произнести всерьёз: логичный, но неожиданный поворот из сетапа
   (преувеличение реальной эмоции, самоирония, обманутое ожидание, предмет/животное с человеческим мотивом).
3. ЗАПРЕЩЕНА бессмыслица и случайный абсурд: фразы вроде «транспорт прибудет вечно», «утка плавает в борще» — НЕ шутка.
   Панч обязан быть грамматически и логически осмысленным и вытекать из сетапа.
4. Конкретика: цифры, время, названия («уже сорок минут», «в 9:40», «третий сезон»).

ПРИМЕРЫ ХОРОШИХ:
СЕТАП: Стою на остановке в минус двадцать
ПАНЧ: Приложение пишет «автобус через 2 минуты» уже сорок минут
---
СЕТАП: Купил абонемент в зал на год
ПАНЧ: Теперь я плачу за место, где мне стыдно не появляться
---
СЕТАП: Поставил будильник на 6:00, чтобы начать новую жизнь
ПАНЧ: Новая жизнь началась в 9:40 с чувства вины
---
СЕТАП: Кот смотрит на меня, когда я ем
ПАНЧ: В его глазах я не хозяин, а персонал, который задерживает подачу

ПРИМЕР ПЛОХОГО (не делай так): «Стою на остановке в минус двадцать / приложение говорит, что транспорт прибудет вечно» — бессмыслица.

ШАГ 1: выбери узнаваемую ситуацию (искры ниже — не ограничение). Каждый пост — новая ситуация и новая шутка.
АНТИ-ПОВТОР: не повторяй ситуацию/панч/перефразы из недавних ниже.
ШАГ 2: самопроверка: посылка узнаваема? панч осмысленный и вытекает из неё? есть деталь? если нет — перепиши.
ШАГ 3: вывод строго:
ТЕМА: [5-10 слов]
СЕТАП: [одна строка до 60 симв]
ПАНЧ: [одна строка до 60 симв, осмысленная]
ПРОМПТ: [англ. комичная сцена САМОЙ СИТУАЦИИ маслом: начни с 'Absurd humorous oil painting, visible brushstrokes, palette knife texture,'; до 25 слов; БЕЗ текста/букв/надписей/этикеток]
"""

PROMPT_SIMPLE = """
Ты — автор мемов. ОДИН смешной мем из узнаваемой жизненной ситуации.
СЕТАП: узнаваемая ситуация с деталью (до 60 символов).
ПАНЧ: осмысленное предложение, неожиданный логичный поворот из сетапа (до 60 символов). Без бессмыслицы и случайного абсурда.
ПРОМПТ: англ. комичная сцена ситуации маслом, до 25 слов, начни с 'Absurd humorous oil painting, visible brushstrokes, palette knife texture,'; без текста и букв.
Не повторяй недавние шутки ниже.
Вывод строго:
ТЕМА: [5-10 слов]
СЕТАП: [строка]
ПАНЧ: [строка]
ПРОМПТ: [строка]
"""

REFINE_PROMPT = """
Ты — редактор мемов. Проверь мем:
СЕТАП: {setup}
ПАНЧ: {punch}
Критерии: панч — осмысленное предложение, которое можно произнести всерьёз; он вытекает из сетапа и переворачивает его;
есть узнаваемая правда и конкретика. Бессмыслица и случайный абсурд запрещены.
Если панч слабый или бессмысленный — перепиши его (одна строка до 60 символов), сохранив сетап.
Если панч хороший — верни его без изменений.
Верни ТОЛЬКО одну строку панча, без пояснений и кавычек.
"""

STYLE_PREFIX = "Absurd humorous oil painting, visible brushstrokes, palette knife texture, comedic composition. "
OIL_SUFFIX = (
    ", traditional oil painting on canvas, visible brushstrokes and palette knife texture, "
    "impasto paint ridges catching light, linen canvas showing through, painterly not photographic, "
    "any color palette (free choice of colors), "
    "no smooth surfaces, no flat shading, no vector, no airbrush, no photorealism, no 3d, "
    "no artifacts, no deformed anatomy, "
    "ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO LABELS, NO SIGNS, NO WATERMARK"
)

STOP = {
    "когда", "потому", "который", "которая", "которые", "которого", "которой", "которым",
    "которых", "котором", "если", "только", "очень", "просто", "будто", "этого", "этой",
    "этих", "этим", "этому", "тому", "чем", "чему", "чего", "тогда", "теперь", "здесь",
    "там", "тут", "вот", "даже", "лишь", "почти", "совсем", "вообще", "конечно", "например",
    "кстати", "такой", "такая", "такое", "такие", "один", "одна", "одно", "все", "всех",
    "всем", "нами", "вами", "ними", "нему", "ней", "ним", "меня", "тебя", "себя", "него",
    "неё", "них", "нам", "вам", "мне", "тебе", "себе", "тобой", "собой", "уже", "ещё",
    "никогда", "всегда", "каждый", "свой", "своя", "свои", "своё", "своих", "своим",
}


def _clean(s):
    s = (s or "").replace("**", "").replace("*", "").replace("#", "").replace("`", "")
    return "\n".join(ln.strip() for ln in s.split("\n")).strip()


def _stem_tokens(s):
    return {w[:6] for w in re.findall(r"[а-яё]{4,}", (s or "").lower()) if w not in STOP}

def _fp_of(theme, setup, punch):
    return sorted(_stem_tokens(f"{theme} {setup} {punch}"))

def load_history():
    if os.path.exists(USED_TOPICS_FILE):
        try:
            with open(USED_TOPICS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            out = []
            if isinstance(data, list):
                for d in data:
                    if isinstance(d, dict):
                        if not d.get("fp"):
                            d["fp"] = _fp_of(d.get("theme", ""), d.get("setup", ""), d.get("punch", ""))
                        if not d.get("pfp"):
                            d["pfp"] = sorted(_stem_tokens(d.get("punch", "") or d.get("setup", "")))
                        if not d.get("sfp"):
                            d["sfp"] = sorted(_stem_tokens(d.get("setup", "")))
                        out.append(d)
                    elif isinstance(d, str):
                        out.append({"theme": d, "setup": "", "punch": "",
                                    "fp": _fp_of(d, "", ""), "pfp": [], "sfp": []})
            return out
        except Exception:
            pass
    return []

def save_history(lst):
    try:
        with open(USED_TOPICS_FILE, "w", encoding="utf-8") as f:
            json.dump(lst[-MAX_USED_TOPICS:], f, ensure_ascii=False)
    except Exception:
        pass

HISTORY = load_history()
USED_SET = {d.get("theme", "") for d in HISTORY}

def variety_block():
    spark = random.choice(SPARKS)
    recent = [f"{d.get('setup','')} → {d.get('punch','')}" for d in HISTORY[-8:]]
    return (
        f"\n\nСЛУЧАЙНАЯ ИСКРА (НЕ ограничение): {spark}.\n"
        f"НЕ ПОВТОРЯЙ недавние шутки: {'; '.join(recent)}\n"
    )

def _contain(a, b):
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0

def too_similar(theme, setup, punch):
    sl, pl = setup.lower(), punch.lower()
    for d in HISTORY:
        if sl and sl == d.get("setup", "").lower():
            return True
        if pl and pl == d.get("punch", "").lower():
            return True
    nt = _stem_tokens(f"{theme} {setup} {punch}")
    ns = _stem_tokens(setup)
    np = _stem_tokens(punch)
    for d in HISTORY:
        if _contain(nt, set(d.get("fp") or [])) >= 0.55:
            return True
        if _contain(np, set(d.get("pfp") or [])) >= 0.60:
            return True
        if _contain(ns, set(d.get("sfp") or [])) >= 0.70:
            return True
    return False


def _extract(response, marker, next_markers):
    i = response.find(marker)
    if i == -1:
        return ""
    start = i + len(marker)
    ends = [response.find(m, start) for m in next_markers]
    ends = [e for e in ends if e != -1]
    end = min(ends) if ends else len(response)
    return _clean(response[start:end])

def _gemini_session():
    sess = requests.Session()
    sess.headers.update({"x-goog-api-key": GEMINI_API_KEY})
    if GEMINI_PROXY:
        sess.proxies = {"http": GEMINI_PROXY, "https": GEMINI_PROXY}
    return sess

def _gemini_call(model, prompt, sess, temp=0.9):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    return sess.post(url, json={
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temp, "maxOutputTokens": 800},
    }, timeout=(15, 240))

def ask_llm(prompt, temp=0.9):
    sess = _gemini_session()
    for model in GEMINI_MODELS:
        for attempt in range(1, 3):
            try:
                r = _gemini_call(model, prompt, sess, temp)
            except requests.exceptions.Timeout:
                print(f"    ⚠️ {model}: таймаут, след. модель...")
                break
            if r.status_code == 404:
                print(f"    ⚠️ {model}: нет модели, пропускаю...")
                break
            if r.status_code in (429, 503):
                print(f"    ⚠️ {model}: {r.status_code}, жду 25с...")
                time.sleep(25)
                continue
            if r.status_code != 200:
                print(f"    ❌ {model} HTTP {r.status_code}: {r.text[:200]}")
                break
            data = r.json()
            cands = data.get("candidates") or []
            if not cands:
                break
            parts = cands[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                return text
            break
    raise RuntimeError("Ни одна модель Gemini не ответила")

def refine_punch(setup, punch):
    try:
        out = _clean(ask_llm(REFINE_PROMPT.format(setup=setup, punch=punch), temp=0.7))
        out = out.split("\n")[0].strip().strip('"«»')
        if out and 3 <= len(out) <= 80:
            return out
    except Exception as e:
        print(f"    ⚠️ Редактор панча не ответил: {e}")
    return punch


def generate_post():
    print(f"\n[{time.strftime('%H:%M:%S')}] Мемы, генерирую (в базе {len(HISTORY)} тем)")
    for attempt in range(1, 7):
        try:
            base = PROMPT if attempt <= 3 else PROMPT_SIMPLE
            if attempt == 4:
                print("    ⚠️ Перехожу на короткий промпт...")
            response = ask_llm(base + variety_block())
            theme = _extract(response, "ТЕМА:", ["СЕТАП:", "ПАНЧ:", "ПРОМПТ:"])
            setup = _extract(response, "СЕТАП:", ["ПАНЧ:", "ПРОМПТ:"])
            punch = _extract(response, "ПАНЧ:", ["ПРОМПТ:"])
            img_prompt = _extract(response, "ПРОМПТ:", [])
            if not theme or not setup or not punch or not img_prompt:
                print(f"    ⚠️ Попытка {attempt}: неполный ответ. Сырой: {response[:300]!r}")
                continue
            punch = refine_punch(setup, punch)
            norm = " ".join(theme.lower().split()).strip().rstrip(".,!?;:")
            if norm in USED_SET or too_similar(theme, setup, punch):
                print(f"    ⚠️ Попытка {attempt}: похожая шутка, повторяю...")
                continue
            HISTORY.append({
                "theme": norm, "setup": setup, "punch": punch,
                "fp": _fp_of(theme, setup, punch),
                "pfp": sorted(_stem_tokens(punch)),
                "sfp": sorted(_stem_tokens(setup)),
            })
            USED_SET.add(norm)
            save_history(HISTORY)
            print(f"✅ Мем готов! Сетап: «{setup}» / Панч: «{punch}»")
            return setup, punch, img_prompt
        except Exception as e:
            print(f"❌ Ошибка ИИ (попытка {attempt}): {e}")
            time.sleep(3 * attempt)
    return "", "", ""


def _final_prompt(prompt):
    return f"{STYLE_PREFIX}{prompt}{OIL_SUFFIX}"

def generate_image_gemini(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_IMAGE_MODEL}:generateContent"
    sess = _gemini_session()
    for attempt in range(1, 5):
        try:
            r = sess.post(url, json={"contents": [{"parts": [{"text": _final_prompt(prompt)}]}]},
                          timeout=(15, 240))
            if r.status_code in (429, 503):
                print(f"    ⚠️ Gemini-image {r.status_code}, жду 30с ({attempt}/4)...")
                time.sleep(30)
                continue
            if r.status_code == 404:
                return None
            if r.status_code != 200:
                print(f"    ⚠️ Gemini-image HTTP {r.status_code}: {r.text[:200]}")
                time.sleep(3 * attempt)
                continue
            for cand in r.json().get("candidates", []):
                for part in cand.get("content", {}).get("parts", []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        img = Image.open(io.BytesIO(base64.b64decode(inline["data"]))).convert("RGB")
                        img.save("temp_post.jpg", format="JPEG", quality=92, optimize=False, progressive=False)
                        print(f"✅ Gemini-картинка ({os.path.getsize('temp_post.jpg')} байт)")
                        return "temp_post.jpg"
            time.sleep(3 * attempt)
        except Exception as e:
            print(f"    ⚠️ Gemini-image: {e}")
            time.sleep(3 * attempt)
    return None

def generate_image_cloudflare(prompt):
    url = (f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
           f"/ai/run/@cf/black-forest-labs/flux-1-schnell")
    sess = requests.Session()
    sess.headers.update({"Authorization": f"Bearer {CF_API_TOKEN}"})
    sess.proxies = {}
    for attempt in range(1, 4):
        print(f"[-] Cloudflare-картинка ({attempt}/3)...")
        try:
            r = sess.post(url, json={"prompt": _final_prompt(prompt)}, timeout=(10, 180))
            if r.status_code != 200:
                print(f"⚠️ Cloudflare HTTP {r.status_code}: {r.text[:150]}")
                time.sleep(2 * attempt)
                continue
            ct = r.headers.get("Content-Type", "")
            img_bytes = None
            if "json" in ct:
                res = r.json().get("result", {})
                b64 = res.get("image") if isinstance(res, dict) else res
                if b64:
                    img_bytes = base64.b64decode(b64)
            elif "image" in ct:
                img_bytes = r.content
            if not img_bytes:
                time.sleep(2 * attempt)
                continue
            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            img.save("temp_post.jpg", format="JPEG", quality=92, optimize=False, progressive=False)
            print(f"✅ Cloudflare-картинка ({os.path.getsize('temp_post.jpg')} байт)")
            return "temp_post.jpg"
        except Exception as e:
            print(f"⚠️ Cloudflare: {e}")
            time.sleep(3 * attempt)
    return None

def make_image(prompt):
    for round_num in range(1, 3):
        if IMAGE_ENGINE == "gemini":
            img = generate_image_gemini(prompt)
            if img:
                return img
            print("    ⚠️ Gemini не смог, пробую Cloudflare...")
        img = generate_image_cloudflare(prompt)
        if img:
            return img
        print(f"    ⚠️ Раунд {round_num}: картинки нет, повторяю...")
        time.sleep(5)
    return None


def _load_font(size):
    for path in ["C:\\Windows\\Fonts\\arialbd.ttf", "C:\\Windows\\Fonts\\arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()

def draw_meme_text(image_path, setup, punch):
    if not setup or not punch or not os.path.exists(image_path):
        return image_path
    try:
        img = Image.open(image_path).convert("RGB")
        w, h = img.size
        draw = ImageDraw.Draw(img)
        margin = int(w * 0.05)
        max_w = w - 2 * margin

        def tokenize(text):
            out = []
            for word in text.upper().split():
                if "-" in word:
                    parts = [p for p in word.split("-") if p]
                    for i, p in enumerate(parts):
                        out.append(p + ("-" if i < len(parts) - 1 else ""))
                else:
                    out.append(word)
            return out

        def wrap(toks, font, stroke):
            lines, cur = [], ""
            for t in toks:
                trial = (cur + t) if cur.endswith("-") else (cur + " " + t).strip()
                if draw.textlength(trial, font=font) + stroke * 2 <= max_w:
                    cur = trial
                else:
                    if cur:
                        lines.append(cur)
                    cur = t
            if cur:
                lines.append(cur)
            return lines

        top_toks = tokenize(setup)
        bot_toks = tokenize(punch)
        all_toks = top_toks + bot_toks
        chosen = None
        for size in [int(w * 0.09), int(w * 0.08), int(w * 0.07), int(w * 0.06),
                     int(w * 0.05), int(w * 0.045), 24, 20, 18, 16]:
            font = _load_font(size)
            stroke = max(2, size // 10)
            longest = max([draw.textlength(t, font=font) for t in all_toks] or [0])
            if longest + stroke * 2 > max_w:
                continue
            top = wrap(top_toks, font, stroke)
            bot = wrap(bot_toks, font, stroke)
            line_h = int(size * 1.15)
            if len(top) * line_h <= h * 0.30 and len(bot) * line_h <= h * 0.34:
                chosen = (font, stroke, top, bot, line_h)
                break
        if not chosen:
            size = 16
            font = _load_font(size)
            stroke = 2
            chosen = (font, stroke, wrap(top_toks, font, stroke), wrap(bot_toks, font, stroke), int(size * 1.15))
        font, stroke, top, bot, line_h = chosen

        y = int(h * 0.03)
        for ln in top:
            tw = draw.textlength(ln, font=font)
            draw.text(((w - tw) / 2, y), ln, font=font, fill="white", stroke_width=stroke, stroke_fill="black")
            y += line_h
        y = h - int(h * 0.03) - len(bot) * line_h
        for ln in bot:
            tw = draw.textlength(ln, font=font)
            draw.text(((w - tw) / 2, y), ln, font=font, fill="white", stroke_width=stroke, stroke_fill="black")
            y += line_h
        img.save(image_path, format="JPEG", quality=95)
        print("✅ Мем-текст наложен")
        return image_path
    except Exception as e:
        print(f"⚠️ Наложение мем-текста: {e}")
        return image_path


def vk_request(method, token, **params):
    params.update({"access_token": token, "v": VK_API_VERSION})
    return requests.post(f"https://api.vk.com/method/{method}", data=params, timeout=60).json()

def vk_upload_photo(image_path, gid):
    last = None
    for t in range(1, 4):
        try:
            up = vk_request("photos.getWallUploadServer", VK_TOKEN, group_id=gid)
            if "error" in up:
                raise RuntimeError(f"getWallUploadServer: {up['error']}")
            sess = requests.Session()
            sess.proxies = {}
            with open(image_path, "rb") as f:
                r = sess.post(up["response"]["upload_url"],
                              files={"file1": ("upload.jpg", f, "image/jpeg")}, timeout=120)
            try:
                ud = r.json()
            except Exception:
                raise RuntimeError(f"upload не JSON ({r.status_code}): {r.text[:200]!r}")
            if "error" in ud:
                raise RuntimeError(f"upload: {ud['error']}")
            if not ud.get("photo"):
                raise RuntimeError(f"пустой photo: {ud}")
            save = vk_request("photos.saveWallPhoto", VK_TOKEN, group_id=gid, **ud)
            if "error" in save:
                raise RuntimeError(f"saveWallPhoto: {save['error']}")
            ph = save["response"][0]
            if ph["owner_id"] > 0:
                print(f"    ⚠️ фото на личной стене (owner={ph['owner_id']}) — добавьте владельца токена в руководители!")
            return f"photo{ph['owner_id']}_{ph['id']}"
        except Exception as e:
            last = e
            print(f"    ⚠️ загрузка {t}/3: {e}")
            time.sleep(2 * t)
    raise RuntimeError(f"фото не загружено: {last}")

def post_to_vk(text, image_path=None):
    print("\n[-] ВК...")
    if not VK_GROUP_TOKEN or not VK_GROUP_ID:
        print("⚠️ пропуск ВК")
        return
    if not image_path or not os.path.exists(image_path):
        print("🚫 Нет фото — ВК НЕ публикуем")
        return
    gid = str(VK_GROUP_ID).lstrip("-")
    try:
        att = vk_upload_photo(image_path, gid)
        print(f"    ✅ Фото: {att}")
    except Exception as e:
        print(f"    🚫 Фото не загружено: {e} — ВК НЕ публикуем")
        return
    if TG_CHANNEL_URL:
        text = f"{text}\n\n🔵 Посты каждый день и в Telegram:\n{TG_CHANNEL_URL}"
    post = vk_request("wall.post", VK_GROUP_TOKEN,
                      owner_id=-int(gid), message=text, from_group=1, attachments=att)
    if "error" in post:
        print(f"    ❌ wall.post: {post['error']}")
    else:
        print(f"    ✅ ВК опубликован. ID: {post['response']['post_id']}")


def _tg_request(method, data=None, files=None):
    for attempt in range(1, 6):
        try:
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/{method}",
                              data=data, files=files, timeout=60)
            if r.status_code == 429:
                ra = r.json().get("parameters", {}).get("retry_after", 30)
                time.sleep(ra + 10 + attempt * 5)
                continue
            return r
        except Exception as e:
            print(f"⚠️ ТГ ({attempt}): {e}")
            time.sleep(10 * attempt)
    return None

def post_to_telegram(text, image_path=None):
    if not TG_TOKEN or not TG_CHANNEL:
        return
    print("\n[-] Telegram...")
    if not image_path or not os.path.exists(image_path):
        print("🚫 Нет фото — Telegram НЕ публикуем")
        return
    if VK_GROUP_URL:
        text = f"{text}\n\n🔵 Посты каждый день и в ВК:\n{VK_GROUP_URL}"
    with open(image_path, "rb") as ph:
        r = _tg_request("sendPhoto",
                        data={"chat_id": TG_CHANNEL, "caption": text[:1024]},
                        files={"photo": ("image.jpg", ph, "image/jpeg")})
    if r is not None and r.status_code == 200:
        print("✅ Telegram: фото+подпись")
    else:
        print(f"❌ ТГ: {r.text[:200] if r is not None else 'нет ответа'}")


def run_once():
    try:
        setup, punch, img_prompt = generate_post()
        if not setup or not punch or not img_prompt:
            print("⚠️ Нет мема — пропускаю прогон")
            return
        image_path = make_image(img_prompt)
        if not image_path:
            print("🚫 Фото не получено — пост НЕ публикуется")
            return
        image_path = draw_meme_text(image_path, setup, punch)
        post_to_vk(CAPTION_BASE, image_path)
        post_to_telegram(CAPTION_BASE, image_path)
        if image_path and os.path.exists(image_path):
            os.remove(image_path)
            print("🗑️ временный файл удалён")
    except Exception as e:
        print(f"💥 {e}")
        import traceback; traceback.print_exc()

if __name__ == "__main__":
    if os.getenv("RUN_ONCE") == "1":
        print("🚀 GitHub Actions: Мем-AI-чики")
        run_once()
    else:
        print("🚀 локальный цикл: Мем-AI-чики")
        while True:
            run_once()
            time.sleep(14400)
