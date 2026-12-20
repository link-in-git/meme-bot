import requests
import time
import random
import os
import sys
import base64
import io
import json
import re
import unicodedata
from PIL import Image, ImageDraw, ImageFont

# ================= НАСТРОЙКИ (ТОЛЬКО VK + ИИ, МЕМ-КАНАЛ) =================
VK_TOKEN = os.getenv("VK_TOKEN", "")
VK_GROUP_TOKEN = os.getenv("VK_GROUP_TOKEN", "")
VK_GROUP_ID = os.getenv("VK_GROUP_ID", "")
VK_API_VERSION = "5.199"

CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "")
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_PROXY = os.getenv("GEMINI_PROXY", "")

GEMINI_MODELS = [
    "gemini-flash-latest",
    "gemini-flash-lite-latest",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
IMAGE_ENGINE = os.getenv("IMAGE_ENGINE", "gemini")

USED_TOPICS_FILE = os.getenv("USED_TOPICS_FILE", "used_topics.json")
MAX_USED_TOPICS = 1000
CAPTION_BASE = "Жиза? Такого здесь много, не потеряй!"

# ================= РОТАЦИЯ: животные -> работа -> жизнь =================
SLOT_CYCLE = ["животные", "работа", "жизнь"]
ANIMALS = ["коты", "коты", "собаки", "собаки", "другой питомец"]
PROFESSIONS = [
    "офис и IT", "врачи и медицина", "учителя и школа", "бухгалтеры и банк",
    "курьеры и доставка", "строители и ремонт", "продавцы и маркетплейсы",
    "водители и транспорт", "фриланс и дедлайны",
]

# ================= БАНК МЕХАНИЗМОВ (тег, сетап, панч) =================
JOKE_BANK = [
    ("коты", "Кот лёг на клавиатуру", "Теперь он соавтор моего отчёта и требует гонорар кормом"),
    ("коты", "Кот орёт в пять утра", "Не потому что голоден, а потому что у него совещание"),
    ("коты", "Кот принёс игрушечную мышь", "Это не подарок, это отчёт о проделанной работе"),
    ("коты", "Кот игнорирует дорогую лежанку", "Коробка от неё признана лучшим жильём года"),
    ("коты", "Кот смотрит, когда я ем", "В его глазах я не хозяин, а персонал, задерживающий подачу"),
    ("коты", "Кот спит на моём месте", "Я теперь сплю с краю и ещё извиняюсь"),
    ("собаки", "Собака встречает меня у двери", "Как будто я вернулся из экспедиции, а не из магазина"),
    ("собаки", "Собака смотрит, когда я ем", "В её глазах я не хозяин, а шведский стол с ножками"),
    ("собаки", "Пёс принёс поводок", "Это не просьба погулять, это повестка на прогулку"),
    ("собаки", "Собака спит на моей подушке", "Я сплю с краю и плачу за ипотеку"),
    ("собаки", "Пёс радуется моему возвращению", "Даже если я выходил всего на минуту"),
    ("питомцы", "Хомяк крутит колесо ночью", "У него марафон, а у меня бессонница"),
    ("питомцы", "Попугай повторяет «алло»", "Теперь я разговариваю с ним чаще, чем с коллегами"),
    ("питомцы", "Черепаха смотрит на меня", "В её взгляде укор, что я опаздываю уже сорок лет"),
    ("работа", "Созвон, который мог быть письмом", "Письмо, которое могло быть молчанием"),
    ("работа", "Коллега: «давай быстро синхронизируемся»", "Быстро — это сорок минут и три темы не по делу"),
    ("работа", "Начальник: «есть маленькая правка»", "Маленькая правка переписала проект целиком"),
    ("работа", "Принтер печатает, когда не срочно", "Когда срочно — он «задумался»"),
    ("работа", "Открыл ноутбук в отпуске", "Отпуск закрылся сам"),
    ("работа", "Программист: «починил один баг»", "Починил один — подарил три новых"),
    ("работа", "Учитель: «это будет на контрольной»", "Контрольная состояла из всего, что он говорил мимоходом"),
    ("работа", "Бухгалтер в отпуске", "Считает сдачу в магазине и просит чек для отчётности"),
    ("работа", "Курьер: «я у подъезда»", "Подъезд другой, но он уверен, что это мой"),
    ("работа", "Продавец: «последняя модель»", "Последняя модель оказалась предпоследней со скидкой"),
    ("работа", "Водитель маршрутки: «передаём за проезд»", "Передали весь салон, а сдачу ждём до конечной"),
    ("работа", "Фрилансер: «сделаю к вечеру»", "Вечер наступил, дедлайн — нет"),
    ("работа", "Зарплата пришла", "И сразу ушла, даже не пообедав"),
    ("жизнь", "Купил абонемент в зал на год", "Теперь плачу за место, где мне стыдно не появляться"),
    ("жизнь", "Сказал себе: один эпизод перед сном", "Сезон кончился, а я всё ещё «один эпизод»"),
    ("жизнь", "Открыл холодильник просто посмотреть", "Жду, что через пять минут там появится что-то новое"),
    ("жизнь", "Стою на остановке в минус двадцать", "Приложение пишет «через 2 минуты» уже сорок минут"),
    ("жизнь", "Убрался в комнате за пять минут", "Потому что гости через пять минут"),
    ("жизнь", "Мама звонит «на минутку»", "Минутка длится сорок минут и три родственника"),
    ("жизнь", "Купил десять одинаковых носков", "Стирка вернула девять и один чужой"),
    ("жизнь", "Ремонт: «ещё пара дней»", "Пара дней идёт третий месяц"),
    ("жизнь", "Бесплатный пробный период", "Забыл отменить — плачу за сервис, который открыл один раз"),
    ("жизнь", "Доставка: «курьер уже рядом»", "Рядом — это в соседнем районе уже двадцать минут"),
    ("жизнь", "Выпил кофе, чтобы взбодриться", "Взбодрился: теперь тревога быстрее"),
]

PROMPT_TEMPLATE = """Ты — стендап-автор мем-канала. Ты сочиняешь шутки САМ.
ФОКУС ЭТОГО ПОСТА (обязательно): __FOCUS__.
Ситуация и панч должны быть именно про этот фокус; не уходи в другую тему.
Принципы: СЕТАП — узнаваемая конкретная ситуация из жизни.
ПАНЧ — осмысленное предложение, неожиданный логичный поворот из сетапа (самоирония, преувеличение,
обманутое ожидание, предмет или животное с человеческим мотивом).
Конкретика: цифры и время ТОЛЬКО если они часть шутки или узнаваемой детали
('уже сорок минут', 'в 9:40', 'третий месяц', 'десять носков').
НЕ приписывай случайное время ('в 14:20', 'в 19:30') к ситуации, где оно не нужно.
Бессмыслица и случайный абсурд запрещены.
Примеры-вдохновение (НЕ копируй, придумай своё, можно перенести механизм внутри фокуса):
__EXAMPLES__
Придумай НОВУЮ ситуацию и НОВУЮ шутку сам в рамках фокуса. Не повторяй недавние шутки.
Самопроверка: посылка узнаваема? панч осмысленный и вытекает из неё? фокус соблюдён? время и цифры уместны?
если нет — перепиши.
Вывод строго по строкам, без markdown и звёздочек:
ТЕМА: [5-10 слов]
СЕТАП: [одна строка до 60 символов]
ПАНЧ: [одна строка до 60 символов]
ПРОМПТ: [англ. комичная сцена ситуации маслом, до 25 слов, начни с 'Absurd humorous oil painting, visible brushstrokes, palette knife texture,'; без текста и букв]
"""

REFINE_TEMPLATE = """Ты — редактор мемов.
СЕТАП: __SETUP__
ПАНЧ: __PUNCH__
Проверь: панч осмысленный, вытекает из сетапа и переворачивает его? Время и цифры уместны (часть шутки),
а не приписаны случайно? Убери неуместное случайное время/цифры. Если панч слабый или бессмысленный — перепиши
(одна строка до 60 символов), сохранив сетап. Если хорошо — верни без изменений.
Верни ТОЛЬКО одну строку панча.
"""

STYLE_PREFIX = (
    "Absurd humorous oil painting, visible brushstrokes, palette knife texture, comedic composition. "
)
OIL_SUFFIX = (
    ", traditional oil painting on canvas, visible brushstrokes and palette knife texture, "
    "impasto paint ridges catching light, linen canvas showing through, painterly not photographic, "
    "any color palette, no smooth surfaces, no flat shading, no vector, no airbrush, no photorealism, no 3d, "
    "no artifacts, no deformed anatomy, ABSOLUTELY NO TEXT, NO LETTERS, NO WORDS, NO LABELS, NO SIGNS, NO WATERMARK"
)

STOP = {
    "когда", "потому", "который", "которая", "которые", "если", "только", "очень", "просто", "будто",
    "этого", "этой", "этих", "этим", "тому", "чем", "чему", "чего", "тогда", "теперь", "здесь", "там",
    "тут", "вот", "даже", "лишь", "почти", "совсем", "вообще", "конечно", "например", "такой", "такая",
    "такое", "такие", "один", "одна", "одно", "все", "всех", "всем", "нами", "вами", "ними", "меня",
    "тебя", "себя", "него", "неё", "них", "нам", "вам", "мне", "тебе", "себе", "тобой", "собой", "уже",
    "ещё", "никогда", "всегда", "каждый", "свой", "своя", "свои", "своё"
}


def _clean(s):
    s = (s or "").replace("**", "").replace("*", "").replace("#", "").replace("`", "")
    s = s.replace(" ", "\n").replace(" ", "\n").replace("­", "")
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = unicodedata.normalize("NFKC", s)
    s = "".join(
        ch for ch in s
        if unicodedata.category(ch) not in ("Mn", "Cf", "Co")
        and not (0x1D00 <= ord(ch) <= 0x1D7F)
    )
    return "\n".join(ln.strip() for ln in s.split("\n")).strip()


def _tokens(s):
    return {w[:6] for w in re.findall(r"[а-яё]{4,}", (s or "").lower()) if w not in STOP}


def _fp(theme, setup, punch):
    return sorted(_tokens(theme + " " + setup + " " + punch))


def load_history():
    if os.path.exists(USED_TOPICS_FILE):
        try:
            with open(USED_TOPICS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            out = []
            for d in data if isinstance(data, list) else []:
                if isinstance(d, dict):
                    d.setdefault("fp", _fp(d.get("theme", ""), d.get("setup", ""), d.get("punch", "")))
                    d.setdefault("pfp", sorted(_tokens(d.get("punch", ""))))
                    d.setdefault("sfp", sorted(_tokens(d.get("setup", ""))))
                    out.append(d)
                elif isinstance(d, str):
                    out.append({"theme": d, "setup": "", "punch": "", "fp": _fp(d, "", ""), "pfp": [], "sfp": []})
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


def _contain(a, b):
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def too_similar(theme, setup, punch):
    sl, pl = setup.lower(), punch.lower()
    for d in HISTORY:
        if sl and sl == d.get("setup", "").lower():
            return True
        if pl and pl == d.get("punch", "").lower():
            return True
    nt = _tokens(theme + " " + setup + " " + punch)
    ns, np = _tokens(setup), _tokens(punch)
    for d in HISTORY:
        if _contain(nt, set(d.get("fp") or [])) >= 0.55:
            return True
        if _contain(np, set(d.get("pfp") or [])) >= 0.60:
            return True
        if _contain(ns, set(d.get("sfp") or [])) >= 0.70:
            return True
    return False


def _extract(response, marker, nexts):
    i = response.find(marker)
    if i == -1:
        return ""
    start = i + len(marker)
    ends = [response.find(m, start) for m in nexts]
    ends = [e for e in ends if e != -1]
    end = min(ends) if ends else len(response)
    return _clean(response[start:end])


def _session():
    sess = requests.Session()
    sess.headers.update({"x-goog-api-key": GEMINI_API_KEY})
    if GEMINI_PROXY:
        sess.proxies = {"http": GEMINI_PROXY, "https": GEMINI_PROXY}
    return sess


def _call(model, prompt, sess, temp):
    url = "https://generativelanguage.googleapis.com/v1beta/models/" + model + ":generateContent"
    gen_cfg = {"temperature": temp, "maxOutputTokens": 2048}
    if "2.5" in model:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": gen_cfg,
    }
    r = sess.post(url, json=body, timeout=(15, 240))
    if r.status_code == 400 and "thinkingConfig" in body["generationConfig"]:
        body["generationConfig"].pop("thinkingConfig", None)
        r = sess.post(url, json=body, timeout=(15, 240))
    return r


def ask_llm(prompt, temp=0.9):
    sess = _session()
    for model in GEMINI_MODELS:
        try:
            r = _call(model, prompt, sess, temp)
        except requests.exceptions.Timeout:
            print(f"    ⚠️ {model}: таймаут, след. модель...")
            continue
        if r.status_code == 404:
            print(f"    ⚠️ {model}: нет модели, пропускаю...")
            continue
        if r.status_code == 429:
            print(f"    ⚠️ {model}: 429 (лимит), пробую следующую...")
            continue
        if r.status_code == 503:
            print(f"    ⚠️ {model}: 503 (перегрузка), жду 10с...")
            time.sleep(10)
            continue
        if r.status_code != 200:
            print(f"    ❌ {model} HTTP {r.status_code}: {r.text[:200]}")
            continue
        data = r.json()
        cands = data.get("candidates") or []
        if not cands:
            print(f"    ⚠️ {model}: пустой ответ (возможно, блокировка)")
            continue
        cand = cands[0]
        finish = cand.get("finishReason", "")
        if finish in ("MAX_TOKENS", "SAFETY", "RECITATION"):
            print(f"    ⚠️ {model}: ответ оборван/заблокирован ({finish}), пробую следующую...")
            continue
        parts = cand.get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        if text:
            return text
    raise RuntimeError("no model answered")


def current_focus():
    slot = SLOT_CYCLE[len(HISTORY) % len(SLOT_CYCLE)]
    if slot == "животные":
        sub = random.choice(ANIMALS)
        desc = ("коты и кошачьи повадки" if sub == "коты" else
                "собаки и собачьи повадки" if sub == "собаки" else
                "другой питомец: хомяк, попугай, черепаха, кролик, рыбки — выбери одного")
        return slot, sub, desc
    if slot == "работа":
        sub = random.choice(PROFESSIONS)
        return slot, sub, f"работа и профессия: {sub} (ситуации из этой профессии, не только офис)"
    return slot, "быт", "быт и повседневная жизнь (уборка, доставка, подписки, ремонт, носки, диеты)"


def build_prompt(focus_desc):
    slot, sub, desc = current_focus.__wrapped__() if hasattr(current_focus, "__wrapped__") else (None, None, focus_desc)
    return ""


def build_prompt_for(slot, sub, desc):
    if slot == "животные":
        tagmap = {"коты": {"коты"}, "собаки": {"собаки"}, "другой питомец": {"питомцы"}}
        tags = tagmap.get(sub, {"коты", "собаки", "питомцы"})
        pool = [j for j in JOKE_BANK if j[0] in tags]
        if not pool:
            pool = [j for j in JOKE_BANK if j[0] in {"коты", "собаки", "питомцы"}]
    elif slot == "работа":
        pool = [j for j in JOKE_BANK if j[0] == "работа"]
    else:
        pool = [j for j in JOKE_BANK if j[0] == "жизнь"]
    other = [j for j in JOKE_BANK if j not in pool]
    picked = random.sample(pool, min(4, len(pool))) + random.sample(other, 1)
    ex = "\n".join("СЕТАП: " + s + " / ПАНЧ: " + p for _, s, p in picked)
    recent = "; ".join(d.get("setup", "") + " -> " + d.get("punch", "") for d in HISTORY[-8:])
    return (PROMPT_TEMPLATE
            .replace("__FOCUS__", desc)
            .replace("__EXAMPLES__", ex)
            + "\nНедавние шутки (не повторяй): " + recent + "\n")


def refine(setup, punch):
    try:
        out = _clean(ask_llm(REFINE_TEMPLATE.replace("__SETUP__", setup).replace("__PUNCH__", punch), 0.7))
        out = out.split("\n")[0].strip().strip('"')
        if 3 <= len(out) <= 80:
            return out
    except Exception as e:
        print("    ⚠️ refine err:", e)
    return punch


def generate_post():
    slot, sub, desc = current_focus()
    print(f"    Фокус поста: {slot} / {sub}")
    for attempt in range(1, 7):
        try:
            resp = ask_llm(build_prompt_for(slot, sub, desc))
            theme = _extract(resp, "ТЕМА:", ["СЕТАП:", "ПАНЧ:", "ПРОМПТ:"])
            setup = _extract(resp, "СЕТАП:", ["ПАНЧ:", "ПРОМПТ:"])
            punch = _extract(resp, "ПАНЧ:", ["ПРОМПТ:"])
            img = _extract(resp, "ПРОМПТ:", [])
            if not theme or not setup or not punch or not img:
                print(f"    ⚠️ Попытка {attempt}: неполный ответ")
                continue
            punch = refine(setup, punch)
            norm = " ".join(theme.lower().split()).strip().rstrip(".,!?;:")
            if norm in USED_SET or too_similar(theme, setup, punch):
                print(f"    ⚠️ Попытка {attempt}: повтор/похоже")
                continue
            HISTORY.append({
                "theme": norm,
                "setup": setup,
                "punch": punch,
                "slot": slot,
                "sub": sub,
                "fp": _fp(theme, setup, punch),
                "pfp": sorted(_tokens(punch)),
                "sfp": sorted(_tokens(setup)),
            })
            USED_SET.add(norm)
            save_history(HISTORY)
            print(f"✅ Мем готов [{slot}/{sub}]: {setup} / {punch}")
            return setup, punch, img
        except Exception as e:
            print(f"❌ Ошибка генерации (попытка {attempt}): {e}")
            time.sleep(3 * attempt)
    return "", "", ""


# =====================================================
# КАРТИНКИ
# =====================================================
def _final(p):
    return STYLE_PREFIX + p + OIL_SUFFIX


def img_gemini(prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_IMAGE_MODEL}:generateContent"
    sess = _session()
    for attempt in range(1, 5):
        try:
            r = sess.post(url, json={"contents": [{"parts": [{"text": _final(prompt)}]}]}, timeout=(15, 240))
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
                        im = Image.open(io.BytesIO(base64.b64decode(inline["data"]))).convert("RGB")
                        im.save("temp_post.jpg", format="JPEG", quality=92, optimize=False, progressive=False)
                        print(f"✅ Gemini-картинка ({os.path.getsize('temp_post.jpg')} байт)")
                        return "temp_post.jpg"
            time.sleep(3 * attempt)
        except Exception as e:
            print(f"    ⚠️ Gemini-image: {e}")
            time.sleep(3 * attempt)
    return None


def img_cf(prompt):
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}"
        f"/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    sess = requests.Session()
    sess.headers.update({"Authorization": "Bearer " + CF_API_TOKEN})
    sess.proxies = {}
    for attempt in range(1, 4):
        print(f"[-] Cloudflare-картинка ({attempt}/3)...")
        try:
            r = sess.post(url, json={"prompt": _final(prompt)}, timeout=(10, 180))
            if r.status_code != 200:
                print(f"⚠️ Cloudflare HTTP {r.status_code}: {r.text[:150]}")
                time.sleep(2 * attempt)
                continue
            ct = r.headers.get("Content-Type", "")
            data = None
            if "json" in ct:
                res = r.json().get("result", {})
                b64 = res.get("image") if isinstance(res, dict) else res
                if b64:
                    data = base64.b64decode(b64)
            elif "image" in ct:
                data = r.content
            if not data:
                time.sleep(2 * attempt)
                continue
            im = Image.open(io.BytesIO(data)).convert("RGB")
            im.save("temp_post.jpg", format="JPEG", quality=92, optimize=False, progressive=False)
            print(f"✅ Cloudflare-картинка ({os.path.getsize('temp_post.jpg')} байт)")
            return "temp_post.jpg"
        except Exception as e:
            print(f"⚠️ Cloudflare: {e}")
            time.sleep(3 * attempt)
    return None


def make_image(prompt):
    for rnd in range(1, 3):
        if IMAGE_ENGINE == "gemini":
            p = img_gemini(prompt)
            if p:
                return p
            print("    ⚠️ Gemini не смог, пробую Cloudflare...")
        p = img_cf(prompt)
        if p:
            return p
        print(f"    ⚠️ Раунд {rnd}: картинки нет, повторяю...")
        time.sleep(5)
    return None


# =====================================================
# ОТРИСОВКА МЕМА
# =====================================================
def _font(size):
    for path in [
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def draw_meme(path, setup, punch):
    if not setup or not punch or not os.path.exists(path):
        return path
    try:
        im = Image.open(path).convert("RGB")
        w, h = im.size
        d = ImageDraw.Draw(im)
        max_w = w - 2 * int(w * 0.05)

        def toks(text):
            out = []
            for word in text.upper().split():
                if "-" in word:
                    parts = [p for p in word.split("-") if p]
                    for i, p in enumerate(parts):
                        out.append(p + ("-" if i < len(parts) - 1 else ""))
                else:
                    out.append(word)
            return out

        def wrap(t, font, stroke):
            lines, cur = [], ""
            for x in t:
                trial = (cur + x) if cur.endswith("-") else (cur + " " + x).strip()
                if d.textlength(trial, font=font) + stroke * 2 <= max_w:
                    cur = trial
                else:
                    if cur:
                        lines.append(cur)
                    cur = x
            if cur:
                lines.append(cur)
            return lines

        tt, bt = toks(setup), toks(punch)
        all_t = tt + bt
        chosen = None
        for size in [int(w * 0.09), int(w * 0.08), int(w * 0.07), int(w * 0.06), int(w * 0.05), 24, 20, 16]:
            font = _font(size)
            stroke = max(2, size // 10)
            longest = max([d.textlength(x, font=font) for x in all_t] or [0])
            if longest + stroke * 2 > max_w:
                continue
            top, bot = wrap(tt, font, stroke), wrap(bt, font, stroke)
            lh = int(size * 1.15)
            if len(top) * lh <= h * 0.30 and len(bot) * lh <= h * 0.34:
                chosen = (font, stroke, top, bot, lh)
                break
        if not chosen:
            font = _font(16)
            chosen = (font, 2, wrap(tt, font, 2), wrap(bt, font, 2), 18)

        font, stroke, top, bot, lh = chosen
        y = int(h * 0.03)
        for ln in top:
            tw = d.textlength(ln, font=font)
            d.text(((w - tw) / 2, y), ln, font=font, fill="white", stroke_width=stroke, stroke_fill="black")
            y += lh

        y = h - int(h * 0.03) - len(bot) * lh
        for ln in bot:
            tw = d.textlength(ln, font=font)
            d.text(((w - tw) / 2, y), ln, font=font, fill="white", stroke_width=stroke, stroke_fill="black")
            y += lh

        im.save(path, format="JPEG", quality=95)
        return path
    except Exception as e:
        print("⚠️ draw err:", e)
        return path


# =====================================================
# ВКОНТАКТЕ
# =====================================================
def vk_req(method, token, **params):
    params.update({"access_token": token, "v": VK_API_VERSION})
    return requests.post(f"https://api.vk.com/method/{method}", data=params, timeout=60).json()


def vk_upload(path, gid):
    last = None
    for t in range(1, 4):
        try:
            up = vk_req("photos.getWallUploadServer", VK_TOKEN, group_id=gid)
            if "error" in up:
                raise RuntimeError(str(up["error"]))
            sess = requests.Session()
            sess.proxies = {}
            with open(path, "rb") as f:
                r = sess.post(
                    up["response"]["upload_url"],
                    files={"file1": ("upload.jpg", f, "image/jpeg")},
                    timeout=120,
                )
            ud = r.json()
            if "error" in ud or not ud.get("photo"):
                raise RuntimeError("bad upload")
            save = vk_req("photos.saveWallPhoto", VK_TOKEN, group_id=gid, **ud)
            if "error" in save:
                raise RuntimeError(str(save["error"]))
            ph = save["response"][0]
            if ph["owner_id"] > 0:
                print(f"    ⚠️ фото на личной стене (owner={ph['owner_id']}) — добавьте владельца токена в руководители!")
            return f"photo{ph['owner_id']}_{ph['id']}"
        except Exception as e:
            last = e
            print(f"    ⚠️ загрузка {t}/3: {e}")
            time.sleep(2 * t)
    raise RuntimeError(str(last))


def post_vk(text, path):
    print("\n[-] ВК...")
    if not VK_GROUP_TOKEN or not VK_GROUP_ID:
        print("⚠️ пропуск ВК: нет VK_GROUP_TOKEN или VK_GROUP_ID")
        return False
    if not path or not os.path.exists(path):
        print("🚫 Нет фото — ВК НЕ публикуем")
        return False
    gid = str(VK_GROUP_ID).lstrip("-")
    print("    [1/2] Загружаю фото...")
    try:
        att = vk_upload(path, gid)
        print(f"    ✅ Фото: {att}")
    except Exception as e:
        print(f"    🚫 Фото не загружено: {e} — ВК НЕ публикуем")
        return False
    print("    [2/2] Публикую пост...")
    r = vk_req("wall.post", VK_GROUP_TOKEN, owner_id=-int(gid), message=text, from_group=1, attachments=att)
    if "error" in r:
        print("    ❌ wall.post:", r["error"])
        return False
    print("    ✅ ВК опубликован. ID:", r["response"]["post_id"])
    return True


# =====================================================
# ПРОГОН
# =====================================================
def run_once():
    try:
        setup, punch, img = generate_post()
        if not setup or not punch or not img:
            print("🚫 ИТОГ: мем не сгенерирован")
            return False
        path = make_image(img)
        if not path:
            print("🚫 ИТОГ: картинка не получена")
            return False
        path = draw_meme(path, setup, punch)
        ok = post_vk(CAPTION_BASE, path)
        if os.path.exists(path):
            os.remove(path)
            print("🗑️ временный файл удалён")
        if ok:
            print("✅ ИТОГ: мем опубликован в ВК")
            return True
        print("🚫 ИТОГ: мем НЕ опубликован")
        return False
    except Exception as e:
        print(f"💥 ИТОГ: исключение: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    if os.getenv("RUN_ONCE") == "1":
        print("🚀 GitHub Actions: мем-канал (VK)")
        sys.exit(0 if run_once() else 1)
    else:
        print("🚀 локальный цикл: мем-канал (VK)")
        while True:
            run_once()
            time.sleep(3600)
