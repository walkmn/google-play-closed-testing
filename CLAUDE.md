# 12 Testers — Google Play Closed Testing Tracker + testing circles

Мова спілкування з власником — українська. Тексти на сайті й у боті — англійською.

## Що це
Безкоштовний сервіс для інді-розробників, яким Google Play каже знайти 12 тестувальників на 14 днів.
- **Сайт** (GitHub Pages): https://walkmn.github.io/google-play-closed-testing/ — трекер 14 днів, чекліст, чернетка заявки на production, генератор privacy policy, 11 SEO-гайдів (`guides/`), сторінка кіл `circle.html`. Репозиторій `walkmn/google-play-closed-testing`, гілка `main` = прод.
- **Кола взаємного тестування**: до 15 розробників тестують додатки одне одного. Усе автоматично: `.github/workflows/circles.yml` → `circle/auto.py` (стан у `circles/*.json`, сторінки `circles/<id>.html`).
- **Telegram-бот** @ClosedTestingCircleBot: Cloudflare Worker `telegram/src/worker.js` (KV `USERS`). Учасники з Telegram не потребують GitHub: Worker пише на GitHub від імені власника з маркером `<!-- tg:tg_xxxx -->`, `auto.py` шле повідомлення назад через `POST /notify`.
- **Статистика**: GoatCounter (`ognarik`).

Деталі: `README.md`, `docs/stage-2-circles.md`, `docs/telegram.md`, дизайн — `DESIGN.md` (читати перед будь-якою зміною UI; усі значення беруться звідти й з `site.css`).

## Правила кіл (стан на 2026-12-01)
- Коло відкривається, коли в черзі `open_at` = 4 людини; нові записи додаються у відкрите коло до 15.
- 14 днів стартують автоматично при `start_apps` = 13 додатків (тоді в кожного 12 тестувальників).
- Без `app:` за 5 днів місце звільняється (issue закривається), але лише коли коло повне й хтось чекає. Нагадування на 2-й день; кожні 4 дні до старту — заклик запросити інших (t.me/ClosedTestingCircleBot).
- Пакет додатка обов'язковий під час запису: додаток потрапляє в коло разом з учасником.
- `last_call` (вимкнено): «Are you still in?» неактивним, через 2 дні без додатка місце звільняється. Вмикає власник, бо це розсилка людям.
- У боті: дошка кола «👥 Circle», кнопка «👋 Nudge» (раз на добу на людину), новини про кожен новий додаток, чат кола з автосхваленням заявок (поле `chat` у `circles/<id>.json`; як створити — `docs/telegram.md`). Учасників показуємо лише за назвою додатка (`label`), не за акаунтом.
- Відгуки: ≥ 2 на кожен чужий додаток. Нагадування на дні 5/9/12, перевірка «додатки ще встановлені?» на дні 3/7/11 (кнопки в боті, `installed: yes|no` на GitHub).
- Параметри — `circle/config.json`.

## Як працювати
- Тести перед кожним комітом: `python3 -m unittest discover -s circle` і `node --test telegram/test/worker.test.mjs` (вони ж ідуть в Actions).
- Гайди генеруються: правити `GUIDES` у `scripts/build_guides.py`, потім `python3 scripts/build_guides.py .` (перезаписує guides/*.html, sitemap.xml і FAQ-розмітку index/circle).
- Бот `circle-bot` сам комітить `circles/` у `main` — перед push робити `git pull --rebase`.
- Коміти закінчуються рядком `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Що робить лише власник
- **Деплой Worker** після змін у `telegram/`: `cd telegram && npx --yes wrangler@4 deploy`. Після деплою Worker сам оновлює webhook і меню команд при першому повідомленні (`SETUP_VERSION` у worker.js — підняти, якщо змінюєш команди).
- Токени й секрети (BotFather, GitHub, Cloudflare) — ніколи не вводити й не читати за власника; первинне налаштування — `telegram/setup.sh`, його запускає власник.
- Профіль бота в @BotFather (назва, about, аватар `telegram/bot-avatar.png`).
- Пости в спільнотах і на GitHub від його імені.

## Не чіпати
- Ключ localStorage `play-launch-helper.v1` і назву експорту в `index.html` — від них залежать збережені дані відвідувачів.
- `BRIDGE = "walkmn"` у `circle/circle.py`: маркерам Telegram довіряємо лише від цього акаунта.

## Конкуренти й позиціювання
@Android12TestersBot / група @googleplay_console_12testers (DevTest Hub): біржа взаємних тестів 1:1, щоденні відмітки зі скріншотом, валюта $BUST, платний приватний тест $20, ~1 500 додатків. Наша відмінність: справжні відгуки → готові відповіді для заявки на production, без валюти й накруток, відкритий код. У їхній групі коло не рекламуємо.

## Що далі (ідеї, не зроблено)
- Зібрати перші 13 учасників: пости на Reddit (r/AndroidClosedTesting, r/androiddev, r/indiedev, r/SideProject) і в чатах розробників.
- Перейменувати бота в BotFather на «12 Testers for Google Play · Closed Testing» (юзернейм не змінюється).
- Відмітка зі скріншотом замість «так/ні» (зберігати лише факт відмітки, не скріншот).
- Bing Webmaster Tools (імпорт з Google Search Console).
- Монетизація пізніше: «підтримати автора» або платний пріоритетний старт.
