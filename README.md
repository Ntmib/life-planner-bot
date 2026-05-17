# Life Planner Bot

AI-планировщик жизни в Telegram с принципом Парето (20% усилий → 80% результата).

Бот разбивает цели на задачи, задачи на конкретные шаги, выделяет самые важные и ведет по ним с прогресс-баром прямо в чате.

## Что умеет

- **Декомпозиция целей** — напиши цель, бот разобьет на 3-5 задач с шагами
- **Принцип Парето** — AI выделяет приоритетные задачи, которые дают 80% результата
- **Прогресс-бар** — визуальный прогресс `[████░░░░░░] 2 из 5` прямо в сообщении
- **Фокус на одном шаге** — показывает текущий шаг, остальные скрыты
- **Утренний брифинг** (08:00) — TOP-3 задачи на день
- **Вечерний итог** (21:00) — что сделано, streak продуктивных дней
- **Админ-панель** — управление пользователями, статистика
- **Авто-одобрение** — первые 200 пользователей получают доступ автоматически

## Стек

- Python 3.10+
- [aiogram 3.15](https://docs.aiogram.dev/) — Telegram Bot API
- aiosqlite — SQLite база данных
- APScheduler — расписание брифингов
- [OpenRouter](https://openrouter.ai/) — AI через любую модель (по умолчанию Gemini 2.5 Flash Lite)

## Установка

### 1. Клонируй репозиторий

```bash
git clone https://github.com/Ntmib/life-planner-bot.git
cd life-planner-bot
```

### 2. Создай виртуальное окружение

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Настрой переменные окружения

```bash
cp .env.example .env
```

Заполни `.env`:

| Переменная | Где взять |
|---|---|
| `BOT_TOKEN` | [@BotFather](https://t.me/BotFather) — создай бота, скопируй токен |
| `ADMIN_ID` | [@userinfobot](https://t.me/userinfobot) — узнай свой Telegram ID |
| `OPENROUTER_API_KEY` | [openrouter.ai/keys](https://openrouter.ai/keys) — создай ключ |

### 4. Запусти

```bash
python -m bot.main
```

## Деплой на сервер (VPS)

```bash
# Скопируй файлы на сервер
scp -r bot/ requirements.txt .env.example user@server:/home/life-planner/life-planner-bot/

# На сервере:
cd /home/life-planner/life-planner-bot
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
cp .env.example .env  # заполни!

# Скопируй systemd service
sudo cp life-planner-bot.service /etc/systemd/system/
# Отредактируй Environment= в service файле — впиши свои ключи
sudo systemctl enable --now life-planner-bot
```

## Структура проекта

```
life-planner-bot/
├── bot/
│   ├── main.py              # Точка входа
│   ├── config.py             # Конфигурация из .env
│   ├── db.py                 # SQLite: users, tasks, daily_logs
│   ├── utils.py              # progress_bar(), format_task_card()
│   ├── handlers/
│   │   ├── start.py          # /start, /help, /goal
│   │   ├── onboarding.py     # FSM: постановка цели
│   │   ├── tasks.py          # Добавление задач, шаги, прогресс
│   │   ├── briefing.py       # Утренний/вечерний брифинг
│   │   └── admin.py          # /admin панель
│   ├── keyboards/
│   │   └── inline.py         # Все inline-кнопки
│   ├── middlewares/
│   │   └── access.py         # Контроль доступа
│   └── services/
│       ├── ai.py             # OpenRouter API + промпты
│       └── scheduler.py      # APScheduler: крон-задачи
├── .env.example
├── requirements.txt
├── deploy.sh
└── life-planner-bot.service
```

## Как работает AI

Бот использует OpenRouter API (модель настраивается в `config.py`). По умолчанию — `google/gemini-2.5-flash-lite` ($0.10/M input).

Можно переключить на любую модель OpenRouter, например:
- `anthropic/claude-haiku` — точнее, дороже
- `google/gemini-2.5-flash` — баланс цены и качества
- `meta-llama/llama-3.1-8b-instruct` — бесплатная

Просто измени `OPENROUTER_MODEL` в `bot/config.py`.

## Лицензия

MIT — делай что хочешь, указывай автора.

## Автор

[Дмитрий Ледовских](https://t.me/mcdenil) — эксперт по нейросетям, 3000+ выпускников
