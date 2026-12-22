# engineer-code-bot

Telegram-бот с кодами инженерного меню. Раз в час обновляет таблицу в ветке группы и отвечает на команды.
Тот же генератор есть на сайте: страница `/engineer-codes` и одноимённый раздел админки
(репозиторий `labautosoft.ru`, `src/lib/engineerCodes.ts`).

Формула: `#*[месяц + 5][день][час в 12-часовом формате]`, без ведущих нулей. Она записана в двух местах —
`codes.py` здесь и `engineerCodes.ts` на сайте; контрольные значения в тестах одинаковые.

## Команды

- Всем: `/table`, `/china`, `/china_now`, `/code_utc 3`, `/now`, `/timezones`.
- Администраторам группы: `/update`, `/reset_message`, `/config`.

## Настройки

Группа, ветка и сообщение — в `config.py`, переопределяются в `.env` (пример — `.env.example`).
Токен `BOT_TOKEN` — только в `.env` на сервере. Если таблицу в группе удалили, бот создаст новую и запомнит её.

## Сервер

Папка `/opt/labautosoft/engineer-code-bot` на VPS сайта, отдельный проект Docker Compose.

Выкладка новой версии из закоммиченного `main` (Git Bash):

```bash
git archive main | ssh -i ~/.ssh/labautosoft-deploy deploy@new.labautosoft.ru \
  'cd /opt/labautosoft/engineer-code-bot && tar x && docker compose up -d --build'
```

Токен (один раз), затем запуск и журнал:

```bash
ssh -i ~/.ssh/labautosoft-deploy deploy@new.labautosoft.ru
cd /opt/labautosoft/engineer-code-bot
nano .env                       # BOT_TOKEN=...
docker compose up -d
docker compose logs -f
```

Бот должен работать в одном месте: второй запуск с тем же токеном даёт ошибку `Conflict`.

Из сети VPS обычный адрес `api.telegram.org` не отвечает, поэтому в `compose.yaml` указан рабочий адрес
Telegram. Если в журнале пошли таймауты — проверить его и заменить.

## Проверки

```bash
python -m unittest discover -s tests -t .
```

Они же выполняются при сборке образа.
