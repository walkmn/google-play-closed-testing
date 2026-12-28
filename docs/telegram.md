# Telegram-бот для запису в кола

Другий шлях участі для тих, у кого немає GitHub. Учасник з Telegram проходить усе коло в боті: запис, `/app`, `/feedback`, `/fixed`, а також отримує всі сповіщення.

## Як це влаштовано
- **Cloudflare Worker** (`telegram/src/worker.js`, безкоштовний план) приймає повідомлення від Telegram (webhook із секретом) і одразу відповідає.
- На GitHub Worker діє твоїм fine-grained токеном (лише цей репозиторій, Issues: read/write, Contents: read): створює заявку і пише команди в issue кола. Кожен такий запис має прихований маркер `<!-- tg:tg_xxxxxxxxxx -->`.
- `circle/auto.py` довіряє маркеру **лише** від акаунта `walkmn` (`BRIDGE` у `circle.py`), тож ніхто інший не може писати від імені учасника з Telegram. Таких учасників звуть `tg_…` без `@`, щоб випадково не тегнути чужий GitHub-акаунт.
- Повідомлення бота кола (вітання, старт, нагадування, фініш) `auto.py` дублює в Telegram через `POST /notify` у Worker (секрет `TG_NOTIFY_SECRET`).
- **Кнопки.** Під полем вводу постійно є кнопки: до запису «Join the waitlist» і «How it works», після запису «My status», «All apps installed», «Send feedback», «I fixed something», «Register my app», «Help». Команди, яким потрібен текст, ідуть кроками: бот показує додатки кнопками, далі питає текст одним повідомленням. Очікуваний крок зберігається в KV (`await:<chat>`, живе годину). Набрані команди теж працюють.
- **Відлік і перевірка встановлених додатків.** `/status` в колі показує день, скільки днів лишилось, у яких додатках ще замало відгуків і чи підтверджено, що додатки встановлені. На дні 3, 7 і 11 (`checkin_days` у `circle/config.json`) бот питає «Усі додатки ще встановлені?» з кнопками. Відповідь іде в issue кола рядком `installed: yes|no`; учасники з GitHub пишуть цей рядок самі. Остання відповідь кожного видна на сторінці кола в колонці «Apps installed». Це самооцінка, а не стеження: бот не бачить телефонів учасників.
- Після деплою нової версії Worker сам оновлює webhook (щоб приходили натискання кнопок) і меню команд при першому повідомленні чи сповіщенні (ключ `setup:version` у KV).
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

## Оновити Worker після змін у коді
```bash
cd telegram && npx --yes wrangler@4 deploy
```
Потім напиши боту будь-що, наприклад `/help`: так Worker оновить webhook і меню.

## Тести
```bash
node --test telegram/test/worker.test.mjs
python3 -m unittest discover -s circle
```
Обидва набори запускаються і в GitHub Actions перед кожним прогоном кіл.

## Прозорість кола
- **👥 Circle** (`/circle`): дошка кола — шкала `▓░░ 1 of 13`, кожен учасник за назвою свого додатка (✅ / ⏳; після старту — скільки додатків має від нього відгуки), чого саме чекаємо. Учасників ніде не показуємо за акаунтом: назва береться з заявки (`### Your app`) і зберігається в `circles/<id>.json` як `label`.
- **👋 Nudge** під дошкою: бот пише тим, на кого чекає коло (до старту — без додатка, після — з боргом по відгуках): «Habit Hero's developer is waiting for your app». Кожну людину — не частіше разу на добу (KV `nudge:<tg>`), хоч би хто натискав.
- **Новини**: коли хтось реєструє додаток, `auto.py` пише в issue кола (і всім у Telegram) «📦 Agro Map is in — opt in…» зі шкалою.

## Запис із пакетом і неактивні учасники
- **Запис.** Бот просить назву пакета одразу (або посилання на Google Play). Без пакета заявка не створюється. Пакет зберігається в заявці (`### Package name`), і додаток потрапляє в коло разом з учасником. Виправити: `/app правильний.пакет Назва`.
- **Група.** Бот мовчить на звичайні повідомлення. `/circle` показує дошку кола, id якого є в назві групи (`c001`), а без нього — кола автора команди; на інші свої команди відповідає посиланням на приватний чат.
- **Останнє запитання** (`last_call` у `circle/config.json`, **увімкнене з 2026-12-28**). Прогін пише всім без додатка довше `app_days` днів: «Are you still in?» з кнопками «Add my app» і «Free my place». Без додатка через `last_call_days` (2) дні місце звільняється, навіть якщо ніхто не чекає. Спочатку задеплой Worker, інакше кнопок не буде.
- **Вийти** з кола до старту може лише учасник без додатка: `/leave` у боті або рядок `leave` в issue кола.

## Чат кола (робить власник, раз на коло)
1. Створи групу в Telegram, наприклад «12 Testers · Circle c001». Id кола (`c001`) у назві обов'язковий: за ним бот знаходить дошку для `/circle`.
2. Додай @ClosedTestingCircleBot адміністратором із правом **Invite users via link** (інші права не потрібні).
3. Group → Invite links → **Create a new link** з увімкненим **Request admin approval**. Посилання може бути публічним: бот сам схвалює заявки учасників активного кола й відхиляє решту.
4. Впиши посилання в `circles/<id>.json` як `"chat": "https://t.me/+…"` і запуш (`git pull --rebase` перед цим). Наступний прогін `auto.py` один раз оголосить чат у колі; далі він є на дошці й у привітанні нових учасників.

## Профіль бота (у @BotFather → /mybots → ClosedTestingCircleBot → Edit Bot)
- **Edit Botpic:** `telegram/bot-avatar.png` (640×640, та сама іконка, що й на сайті).
- **Edit About** (≤ 120 символів, видно в профілі й при пересиланні):
  > Free testers for Google Play closed testing: 15 indie devs test each other's apps for 14 days.
- **Edit Description** (≤ 512 символів, видно в порожньому чаті до /start):
  > Need 12 testers for Google Play closed testing?
  >
  > Join a free mutual testing circle: about 15 indie developers opt in to each other's apps, really use them for 14 days and send feedback — real testers plus honest evidence for your production access application.
  >
  > Fully automatic. No payments, no fake installs.
  >
  > Press Start, tap Join and send your app's package name.
