import requests
import time
import random
import os
import base64
import io
import json
from PIL import Image, ImageDraw, ImageFont

# ================= НАСТРОЙКИ =================
TG_TOKEN = ""
TG_CHANNEL = ""

VK_TOKEN = ""        # User-токен (загрузка фото, начинается с vk1.a.)
VK_GROUP_TOKEN = ""  # Токен сообщества (публикация)
VK_GROUP_ID = ""
VK_API_VERSION = "5.199"

# Cloudflare — запасной движок картинок
CF_ACCOUNT_ID = ""
CF_API_TOKEN = ""

# Gemini — ТЕКСТ (бесплатный ключ из aistudio.google.com)
GEMINI_API_KEY = "AQ.A..."            # вставьте целиком, как есть
GEMINI_PROXY = ""                     # "" = системный VPN; или "http://127.0.0.1:7890"

# Цепочка текстовых моделей: пробуем по порядку, берём первую свободную (лечит 503)
GEMINI_MODELS = [
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]

# Gemini — КАРТИНКИ
GEMINI_IMAGE_MODEL = "gemini-2.5-flash-image"   # "nano banana"; pro: "gemini-3-pro-image"
IMAGE_ENGINE = "gemini"                          # "gemini" или "cloudflare"

INTERVAL_SECONDS = 14400
USED_MEMES_FILE = "used_memes.json"
MAX_USED_MEMES = 3000
# =============================================


# =====================================================
# 1. ИСТОРИЯ (защита от повторов)
# =====================================================
def load_used_memes():
    if os.path.exists(USED_MEMES_FILE):
        try:
            with open(USED_MEMES_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            pass
    return set()


def save_used_memes(memes_set):
    memes_list = list(memes_set)[-MAX_USED_MEMES:]
    try:
        with open(USED_MEMES_FILE, "w", encoding="utf-8") as f:
            json.dump(memes_list, f, ensure_ascii=False)
    except Exception:
        pass


USED_MEMES = load_used_memes()


# Направления для вдохновения (seed для разнообразия тем, НЕ скелеты)
MEME_TOPICS = [
    "утро и будильник", "работа и начальник", "удалёнка и созвоны", "зарплата и траты",
    "еда и диеты", "коты и их характер", "собаки и прогулки", "спортзал и лень",
    "сон и прокрастинация", "телефон и зарядка", "интернет и пароли", "обновления Windows",
    "доставка еды", "магазин и очереди", "соседи и перфоратор", "общественный транспорт",
    "погода и одежда", "учёба и дедлайны", "родители и технологии", "дети и вопросы",
    "отпуск и сборы", "ремонт и инструкции", "посиделки и друзья", "свидания и неловкость",
    "врачи и анализы", "аптека и цены", "банк и карты", "подписки и автосписания",
    "кухня и готовка", "уборка и бардак", "зеркало и понедельник", "весы и обещания",
]


def _extract(response, marker, next_markers):
    i = response.find(marker)
    if i == -1:
        return ""
    start = i + len(marker)
    ends = [response.find(m, start) for m in next_markers]
    ends = [e for e in ends if e != -1]
    end = min(ends) if ends else len(response)
    return response[start:end].strip().replace("**", "").replace("`", "").strip()


# =====================================================
# 2. GEMINI: ТЕКСТ (с авто-перебором моделей)
# =====================================================
def list_gemini_models():
    """Показывает, какие модели реально доступны вашему ключу."""
    sess = requests.Session()
    sess.headers.update({"x-goog-api-key": GEMINI_API_KEY})
    if GEMINI_PROXY:
        sess.proxies = {"http": GEMINI_PROXY, "https": GEMINI_PROXY}
    r = sess.get("https://generativelanguage.googleapis.com/v1beta/models",
                 params={"pageSize": 100}, timeout=60)
    print("status:", r.status_code)
    if r.status_code != 200:
        print(r.text[:500])
        return
    for m in r.json().get("models", []):
        print(m.get("name"))


def _gemini_session():
    sess = requests.Session()
    sess.headers.update({"x-goog-api-key": GEMINI_API_KEY})
    if GEMINI_PROXY:
        sess.proxies = {"http": GEMINI_PROXY, "https": GEMINI_PROXY}
    return sess


def _gemini_call(model, prompt, sess):
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent")
    return sess.post(url, json={
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.95, "maxOutputTokens": 1200},
    }, timeout=(15, 240))


def ask_llm(prompt):
    sess = _gemini_session()

    for model in GEMINI_MODELS:
        for attempt in range(1, 3):          # 2 попытки на каждую модель
            try:
                r = _gemini_call(model, prompt, sess)
            except requests.exceptions.Timeout:
                print(f"    ⚠️ {model}: таймаут, беру след. модель...")
                break
            if r.status_code == 404:
                print(f"    ⚠️ {model}: нет такой модели, пропускаю...")
                break
            if r.status_code in (429, 503):
                print(f"    ⚠️ {model}: {r.status_code} (перегруз), жду 25с...")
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

    raise RuntimeError("Ни одна модель Gemini не ответила (перегруз бесплатного тарифа?)")


# =====================================================
# 3. ГЕНЕРАЦИЯ МЕМА (свободный юмор + само-отбор)
# =====================================================
def generate_meme():
    topic = random.choice(MEME_TOPICS)

    prompt = (
        "Ты — автор вирусных мемов, которые реально рвут от смеха. Придумай ОДИН оригинальный, "
        "очень смешной мем для русскоязычной аудитории.\n\n"
        f"Направление для вдохновения (можно отойти, если есть идея смешнее): {topic}.\n\n"
        "ЧТО ДЕЛАЕТ МЕМ СМЕШНЫМ (используй минимум два приёма):\n"
        "- Неожиданный поворот: сетап ведёт к одному выводу, панчлайн бьёт в другой.\n"
        "- Конкретная бытовая деталь (время, число, предмет, фраза) вместо абстракции.\n"
        "- Узнаваемая боль/стыд, в которой читатель ловит себя.\n"
        "- Преувеличение обычной ситуации до абсурда.\n"
        "- Ирония или самоирония.\n\n"
        "ПРОЦЕСС:\n"
        "1. Придумай 3 разных варианта шутки.\n"
        "2. Оцени каждый: насколько неожидан панчлайн? насколько узнаваемо?\n"
        "3. Выбери самый смешной и выведи ТОЛЬКО его (без рассуждений).\n\n"
        "ОГРАНИЧЕНИЯ:\n"
        "- ВЕРХ (сетап) до 35 символов, НИЗ (панчлайн) до 45 символов.\n"
        "- Разговорный русский, без канцелярита.\n"
        "- Без пошлости, оскорблений, политики, брендов.\n"
        "- Панчлайн НЕ должен быть просто продолжением сетапа — он должен ломать ожидание.\n\n"
        "Затем:\n"
        "- ЭМОЦИЯ: одно выражение лица, совпадающее с панчлайном (на английском).\n"
        "- ПРОМПТ: сцена на английском, показывающая ПАНЧЛАЙН крупным планом "
        "(кот/пёс с человеческой эмоцией или человек в ситуации). No text, no letters, no signs.\n\n"
        "Формат ответа СТРОГО (без вступлений, без markdown, без рассуждений):\n"
        "ТЕМА: [3-5 слов]\n"
        "ВЕРХ: [сетап]\n"
        "НИЗ: [панчлайн]\n"
        "ЭМОЦИЯ: [англ. эмоция]\n"
        "ПРОМПТ: [англ. сцена]"
    )

    print(f"\n[{time.strftime('%H:%M:%S')}] Направление: «{topic}» (в базе {len(USED_MEMES)})")

    for attempt in range(1, 6):
        try:
            response = ask_llm(prompt)

            theme = _extract(response, "ТЕМА:", ["ВЕРХ:", "НИЗ:", "ЭМОЦИЯ:", "ПРОМПТ:"])
            top = _extract(response, "ВЕРХ:", ["НИЗ:", "ЭМОЦИЯ:", "ПРОМПТ:"])
            bottom = _extract(response, "НИЗ:", ["ЭМОЦИЯ:", "ПРОМПТ:"])
            emotion = _extract(response, "ЭМОЦИЯ:", ["ПРОМПТ:"])
            img_prompt = _extract(response, "ПРОМПТ:", [])

            if not top or not bottom or not img_prompt:
                print(f"    ⚠️ Попытка {attempt}: неполный ответ, повторяю...")
                continue

            if len(top) > 40 or len(bottom) > 50:
                print(f"    ⚠️ Попытка {attempt}: строки слишком длинные, повторяю...")
                continue

            key = " ".join(f"{theme} {bottom}".lower().split()).rstrip(".,!?;:")
            if key in USED_MEMES:
                print(f"    ⚠️ Попытка {attempt}: уже было, повторяю...")
                continue

            USED_MEMES.add(key)
            save_used_memes(USED_MEMES)
            print(f"✅ Мем: «{top}» / «{bottom}»")
            return top, bottom, emotion, img_prompt

        except Exception as e:
            print(f"❌ Ошибка ИИ (попытка {attempt}): {e}")
            time.sleep(3 * attempt)

    print("❌ Не удалось получить мем за 5 попыток")
    return None, None, None, None


# =====================================================
# 4. КАРТИНКИ: CLOUDFLARE (запасной)
# =====================================================
def generate_image(prompt, emotion=""):
    if not prompt:
        return None

    emotion_part = f", {emotion}, close-up" if emotion else ", expressive comedic emotion, close-up"

    final_prompt = (
        f"{prompt}{emotion_part}, candid amateur smartphone photo, natural imperfect lighting, "
        f"realistic meme aesthetic, "
        f"ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO SIGNS, NO CAPTIONS, NO WATERMARK"
    )

    url = (f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
           f"/ai/run/@cf/black-forest-labs/flux-1-schnell")
    sess = requests.Session()
    sess.headers.update({"Authorization": f"Bearer {CF_API_TOKEN}"})
    sess.proxies = {}

    for attempt in range(1, 4):
        print(f"[-] Cloudflare-картинка (попытка {attempt}/3)...")
        try:
            r = sess.post(url, json={"prompt": final_prompt}, timeout=(10, 120))
            if r.status_code != 200:
                print(f"⚠️ Cloudflare HTTP {r.status_code}: {r.text[:150]}")
                time.sleep(2 * attempt)
                continue

            ct = r.headers.get("Content-Type", "")
            img_bytes = None
            if "json" in ct:
                data = r.json()
                result = data.get("result", {})
                img_b64 = result.get("image") if isinstance(result, dict) else result
                if img_b64:
                    img_bytes = base64.b64decode(img_b64)
            elif "image" in ct:
                img_bytes = r.content

            if not img_bytes:
                time.sleep(2 * attempt)
                continue

            img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
            img.save("temp_meme.jpg", format="JPEG", quality=92, optimize=False, progressive=False)
            print(f"✅ Cloudflare-картинка сохранена ({os.path.getsize('temp_meme.jpg')} байт)")
            return "temp_meme.jpg"

        except Exception as e:
            print(f"⚠️ Ошибка Cloudflare: {e}")
            time.sleep(3 * attempt)
    return None


# =====================================================
# 5. КАРТИНКИ: GEMINI (основной) + диспетчер
# =====================================================
def generate_image_gemini(prompt, emotion=""):
    emotion_part = f", {emotion}, close-up" if emotion else ", expressive comedic emotion, close-up"
    final_prompt = (
        f"{prompt}{emotion_part}, candid amateur smartphone photo, natural imperfect lighting, "
        f"realistic meme aesthetic, no text, no letters, no words, no signs, no watermark"
    )
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{GEMINI_IMAGE_MODEL}:generateContent")
    sess = _gemini_session()

    for attempt in range(1, 4):
        try:
            r = sess.post(url, json={
                "contents": [{"parts": [{"text": final_prompt}]}],
            }, timeout=(15, 240))

            if r.status_code in (429, 503):
                print(f"    ⚠️ Gemini-image {r.status_code} (квота), жду 25с...")
                time.sleep(25)
                continue
            if r.status_code == 404:
                print(f"    ⚠️ Модели {GEMINI_IMAGE_MODEL} нет для картинок")
                return None
            if r.status_code != 200:
                print(f"    ⚠️ Gemini-image HTTP {r.status_code}: {r.text[:200]}")
                time.sleep(3 * attempt)
                continue

            data = r.json()
            for cand in data.get("candidates", []):
                for part in cand.get("content", {}).get("parts", []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        img_bytes = base64.b64decode(inline["data"])
                        img = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                        img.save("temp_meme.jpg", format="JPEG", quality=92,
                                 optimize=False, progressive=False)
                        print(f"✅ Gemini-картинка сохранена ({os.path.getsize('temp_meme.jpg')} байт)")
                        return "temp_meme.jpg"

            print("    ⚠️ В ответе Gemini нет картинки")
            time.sleep(3 * attempt)
        except Exception as e:
            print(f"    ⚠️ Ошибка Gemini-image: {e}")
            time.sleep(3 * attempt)
    return None


def make_image(prompt, emotion=""):
    """Gemini сначала; если квота/сбой — автоматически падаем на Cloudflare."""
    if IMAGE_ENGINE == "gemini":
        img = generate_image_gemini(prompt, emotion)
        if img:
            return img
        print("    ⚠️ Gemini-картинка не получилась, падаю на Cloudflare...")
    return generate_image(prompt, emotion)


# =====================================================
# 6. НАЛОЖЕНИЕ МЕМНОГО ТЕКСТА (белый + чёрная обводка)
# =====================================================
def _load_font(size):
    for path in [
        "C:\\Windows\\Fonts\\impact.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Impact.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_lines(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [text]


def _fit_font(draw, text, max_w, base=72):
    size = base
    while size > 24:
        font = _load_font(size)
        lines = _wrap_lines(draw, text, font, max_w)
        if all(draw.textlength(l, font=font) <= max_w for l in lines):
            return font, lines
        size -= 4
    return _load_font(24), _wrap_lines(draw, text, _load_font(24), max_w)


def add_meme_text(image_path, top_text, bottom_text):
    if not os.path.exists(image_path):
        return image_path
    try:
        img = Image.open(image_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        W, H = img.size
        margin = 24
        max_w = W - margin * 2

        def draw_block(text, y_start):
            if not text:
                return
            font, lines = _fit_font(draw, text.upper(), max_w)
            lh = font.size + 6
            for dx, dy in [(-3, -3), (3, -3), (-3, 3), (3, 3), (0, -4), (0, 4), (-4, 0), (4, 0)]:
                y = y_start
                for ln in lines:
                    x = (W - draw.textlength(ln, font=font)) / 2
                    draw.text((x + dx, y + dy), ln, font=font, fill="black")
                    y += lh
            y = y_start
            for ln in lines:
                x = (W - draw.textlength(ln, font=font)) / 2
                draw.text((x, y), ln, font=font, fill="white")
                y += lh

        draw_block(top_text, margin)
        if bottom_text:
            f2, l2 = _fit_font(draw, bottom_text.upper(), max_w)
            block_h = (f2.size + 6) * len(l2)
            draw_block(bottom_text, H - block_h - margin)

        img.save(image_path, format="JPEG", quality=95)
        print("✅ Мемный текст наложен")
        return image_path
    except Exception as e:
        print(f"⚠️ Ошибка наложения текста: {e}")
        return image_path


# =====================================================
# 7. ПУБЛИКАЦИЯ: ВК
# =====================================================
def vk_request(method, token, **params):
    params.update({"access_token": token, "v": VK_API_VERSION})
    r = requests.post(f"https://api.vk.com/method/{method}", data=params, timeout=60)
    return r.json()


def vk_upload_photo(image_path, gid):
    last_err = None
    for try_num in range(1, 4):
        try:
            up = vk_request("photos.getWallUploadServer", VK_TOKEN, group_id=gid)
            if "error" in up:
                raise RuntimeError(f"getWallUploadServer: {up['error']}")
            upload_url = up["response"]["upload_url"]

            sess = requests.Session()
            sess.proxies = {}
            with open(image_path, "rb") as f:
                r = sess.post(upload_url, files={"file1": ("upload.jpg", f, "image/jpeg")}, timeout=120)

            try:
                up_data = r.json()
            except Exception:
                snippet = (r.text[:300] if r.text else "<пустое тело>")
                raise RuntimeError(f"upload-сервер вернул НЕ JSON (status={r.status_code}): {snippet!r}")

            if "error" in up_data:
                raise RuntimeError(f"upload: {up_data['error']}")
            if not up_data.get("photo"):
                raise RuntimeError(f"upload вернул пустой photo: {up_data}")

            save = vk_request("photos.saveWallPhoto", VK_TOKEN, group_id=gid, **up_data)
            if "error" in save:
                raise RuntimeError(f"saveWallPhoto: {save['error']}")

            photo = save["response"][0]
            print(f"    [debug] upload ok на попытке {try_num}")
            return f"photo{photo['owner_id']}_{photo['id']}"

        except Exception as e:
            last_err = e
            print(f"    ⚠️ Попытка загрузки {try_num}/3 не удалась: {e}")
            time.sleep(2 * try_num)

    raise RuntimeError(f"Не удалось загрузить фото за 3 попытки. Последняя ошибка: {last_err}")


def post_to_vk(image_path):
    print("\n[-] Публикуем мем в ВКонтакте...")
    if not VK_GROUP_TOKEN or not VK_GROUP_ID or not image_path:
        print("⚠️ Пропускаю ВК (нет токена или картинки).")
        return

    gid = str(VK_GROUP_ID).lstrip("-")
    owner_id = -int(gid)

    try:
        attachments = vk_upload_photo(image_path, gid)
        print(f"    ✅ Фото загружено: {attachments}")
    except Exception as e:
        print(f"    ⚠️ Не удалось загрузить фото: {e}")
        return

    post = vk_request("wall.post", VK_GROUP_TOKEN,
                      owner_id=owner_id, message="", attachments=attachments, from_group=1)
    if "error" in post:
        print(f"    ❌ wall.post: {post['error']}")
    else:
        print(f"    ✅ Мем в ВК опубликован. ID: {post['response']['post_id']}")


# =====================================================
# 8. ПУБЛИКАЦИЯ: TELEGRAM
# =====================================================
def post_to_telegram(image_path):
    if not TG_TOKEN or not TG_CHANNEL or not image_path:
        return
    print("\n[-] Публикуем мем в Telegram...")
    try:
        with open(image_path, "rb") as photo:
            files = {"photo": ("meme.jpg", photo, "image/jpeg")}
            r = requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto",
                              data={"chat_id": TG_CHANNEL}, files=files, timeout=60)
        print("✅ Telegram: мем-картинка" if r.status_code == 200 else f"❌ ТГ: {r.text}")
    except Exception as e:
        print(f"⚠️ Ошибка ТГ: {e}")


# =====================================================
# ГЛАВНЫЙ ЦИКЛ
# =====================================================
if __name__ == "__main__":
    print("🚀 Мем-бот запущен (текст+картинки: Gemini, фолбэк: Cloudflare)!")
    print(f"📚 В истории {len(USED_MEMES)} мемов — повторов не будет.")
    # Раскомментируйте для разовой проверки доступных моделей ключа:
    # list_gemini_models()

    while True:
        try:
            top, bottom, emotion, img_prompt = generate_meme()

            if top and bottom and img_prompt:
                image_path = make_image(img_prompt, emotion)
                if image_path:
                    image_path = add_meme_text(image_path, top, bottom)
                    post_to_vk(image_path)
                    post_to_telegram(image_path)
                    if os.path.exists(image_path):
                        os.remove(image_path)
                        print("🗑️ Временный файл удалён")
        except Exception as e:
            print(f"💥 Критическая ошибка: {e}")
            import traceback; traceback.print_exc()

        print(f"\n💤 Ждём {INTERVAL_SECONDS // 3600} ч...\n")
        time.sleep(INTERVAL_SECONDS)
