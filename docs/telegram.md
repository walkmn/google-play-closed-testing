# Telegram-бот для запису в кола

Другий шлях участі для тих, у кого немає GitHub. Учасник з Telegram проходить усе коло в боті: запис, `/app`, `/feedback`, `/fixed`, а також отримує всі сповіщення.

## Як це влаштовано
- **Cloudflare Worker** (`telegram/src/worker.js`, безкоштовний план) приймає повідомлення від Telegram (webhook із секретом) і одразу відповідає.
- На GitHub Worker діє твоїм fine-grained токеном (лише цей репозиторій, Issues: read/write, Contents: read): створює заявку і пише команди в issue кола. Кожен такий запис має прихований маркер `<!-- tg:tg_xxxxxxxxxx -->`.
- `circle/auto.py` довіряє маркеру **лише** від акаунта `walkmn` (`BRIDGE` у `circle.py`), тож ніхто інший не може писати від імені учасника з Telegram. Таких учасників звуть `tg_…` без `@`, щоб випадково не тегнути чужий GitHub-акаунт.
- Повідомлення бота кола (вітання, старт, нагадування, фініш) `auto.py` дублює в Telegram через `POST /notify` у Worker (секрет `TG_NOTIFY_SECRET`).
- У KV зберігається лише відповідність «чат Telegram ↔ `tg_…` ↔ номер заявки». Імена й юзернейми з Telegram ніде не публікуються.

## Налаштування (один раз, ~10 хв)
1. У Telegram відкрий **@BotFather** → `/newbot` → назва, наприклад «Closed Testing Circle», юзернейм на кшталт `ClosedTestingCircleBot` → скопіюй токен.
2. На GitHub: Settings → Developer settings → **Fine-grained tokens** → Generate. Repository access: лише `google-play-closed-testing`. Permissions: **Issues — Read and write**, **Contents — Read-only**. Скопіюй токен.
3. Зареєструйся на **cloudflare.com** (безкоштовно).
4. У терміналі з кореня проєкту:
   ```bash
   ./telegram/setup.sh
   ```
   Скрипт відкриє вхід у Cloudflare, попросить вставити обидва токени (введення приховане), створить KV, запише секрети, задеплоїть Worker, підключить webhook і меню команд, а також додасть `TG_NOTIFY_URL` і `TG_NOTIFY_SECRET` у секрети GitHub.
5. Напиши боту `/start`. Скажи Claude юзернейм бота, щоб додати посилання на сайт.

## Тести
```bash
node --test telegram/test/worker.test.mjs
python3 -m unittest discover -s circle
```
Обидва набори запускаються і в GitHub Actions перед кожним прогоном кіл.
