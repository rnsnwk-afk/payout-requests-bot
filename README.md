<p align="center">
  <picture>
    <source media="(max-width: 576px)" srcset="docs/readme/compact.svg">
    <img src="docs/readme/cover.svg" width="100%" alt="Payout Requests — Заявки на выплату">
  </picture>
</p>

<p align="center">
  <a href="#start"><img src="docs/readme/start-mint.svg" alt="Запуск" width="112"></a> &nbsp;
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/archive/refs/heads/main.zip"><img src="docs/readme/zip.svg" alt="Скачать ZIP" width="147"></a>
</p>

<p align="center"><strong>Заявки на выплату: сумма и видео от исполнителя, решение админа в один клик</strong></p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/payout-requests-bot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white" alt="aiogram 3">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-View_and_Reference-lightgrey" alt="View and Reference License"></a>
</p>

## <a><img src="docs/readme/check.svg" width="35" alt="" align="absmiddle"></a>О проекте

Python, aiogram 3, SQLite. Воркер отправляет сумму и видео в личке. Администратор принимает или отклоняет заявку в админском чате. Принятая заявка публикуется одним видео с подписью в группе профитов. Кнопка «Принять» подтверждает заявку; перевод денег бот не выполняет.

<a id="start"></a>

## <a><img src="docs/readme/terminal.svg" width="35" alt="" align="absmiddle"></a>Установка в Ubuntu через Termux

В Termux установите Ubuntu: pkg install proot-distro, затем proot-distro install ubuntu и proot-distro login ubuntu. Внутри Ubuntu:

    apt update && apt install -y python3 python3-venv python3-pip
    cd /root/hediks
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    cp .env.example .env
    nano .env
    .venv/bin/python main.py

Если проект лежит в другом каталоге, замените путь cd. Бот блокирует запуск второго экземпляра с той же базой. Путь к .env и относительный путь базы вычисляются от папки проекта, поэтому запуск из другой рабочей папки использует ту же базу.

## <a><img src="docs/readme/gear.svg" width="35" alt="" align="absmiddle"></a>Настройка

Создайте бота через @BotFather, вставьте токен в BOT_TOKEN. В ADMIN_IDS укажите числовые Telegram ID администраторов через запятую. ADMIN_CHAT_ID — личный Telegram ID администратора из ADMIN_IDS: все заявки приходят только ему в личку. PROFIT_CHAT_ID — числовой ID группы с темами. PROFIT_THREAD_ID — числовой ID темы «Профиты» в этой группе. Название темы само по себе не используется для маршрутизации. ID супергрупп обычно начинаются с -100. CURRENCY — знак или короткое название валюты. В примере настроено GRAM: 100 GRAM профита и 70 GRAM доли воркера. Не публикуйте файл .env.

Администратор должен открыть личку бота и нажать /start, чтобы бот мог присылать ему заявки. Добавьте бота в группу с темами с правом отправлять видео в тему «Профиты». Тема должна быть открыта. Если требуется, назначьте бота администратором группы. Для причины отказа отвечайте на сообщение бота (ForceReply). Воркер также открывает личный чат с ботом и нажимает /start.

Публикация всегда содержит message_thread_id из PROFIT_THREAD_ID. Если тема отсутствует, закрыта или доступ запрещён, ошибка сообщается администратору, а заявка сохраняется. Отправки в общую тему в качестве запасного варианта нет.

ID темы можно взять из ссылки на саму тему или из поля message_thread_id обновления Telegram API. Не путайте его с ID произвольного сообщения внутри темы.

Числовые ID можно получить из Telegram API методом getUpdates после отправки сообщения в нужный чат; у бота должны быть права видеть это сообщение. Токен в URL или логи публично не выкладывайте.

## <a><img src="docs/readme/check.svg" width="35" alt="" align="absmiddle"></a>Одна тестовая заявка

1. В личке бота отправьте /start, нажмите «Подать заявку на выплату».
2. Введите 100,50, затем отправьте короткое MP4 как «Видео», не как файл или видеосообщение. В предпросмотре появятся 100.5 и 70.35 с настроенной валютой.
3. Нажмите «Отправить». Проверьте номер и статус «На рассмотрении» в личке, а также видео с кнопками в админском чате.
4. Администратор из ADMIN_IDS нажимает «Принять». Проверьте один пост в группе, подпись админской карточки без кнопок и уведомление в личке. Воркер может отправить /status в личке, чтобы посмотреть последние заявки.
5. Для проверки отказа подайте вторую заявку и нажмите «Отклонить», затем ответьте боту причиной. Пост в группе не появится.
6. Перезапустите бота и убедитесь, что записи и статусы остались в applications.sqlite3.

Если публикация отклонена Telegram из-за отсутствия прав, бот покажет ошибку. Исправьте права и нажмите «Принять» ещё раз. При сетевой ошибке или аварийном завершении во время публикации статус станет неопределённым. **Сначала проверьте группу.** Если видео уже есть, отправьте в админском чате /confirm_post НОМЕР_ЗАЯВКИ ID_ПОСТА: ID поста — последнее число в ссылке на сообщение Telegram. Бот отметит заявку одобренной без нового поста и уведомит воркера. Если видео в группе нет, отправьте /retry НОМЕР и нажмите «Принять». Автоматического повтора в неопределённом состоянии нет, поскольку Telegram мог принять видео до потери соединения.

Команда /pending показывает админам последние заявки, ожидающие решения или проверки публикации. Если карточка не дошла до админского чата, отправьте /card НОМЕР в этом чате. Для отказа ответьте на запрос бота причиной; /cancel_reject отменяет ввод причины без изменения заявки.

Черновик диалога хранится в памяти и после перезапуска вводится заново. Отправленные заявки, их номера, валюта и решения хранятся в SQLite. При обновлении старой базы колонка валюты добавляется автоматически; старые заявки без сохранённой валюты используют текущую CURRENCY.

Команды в личке: /help — справка, /status — последние заявки, /cancel — отменить ввод на любом шаге. Отправленные заявки команда /cancel не удаляет.

Для локальной проверки без Telegram: .venv/bin/python -m unittest -v test_project test_publication test_dialogue. Тест диалога использует настоящие обработчики aiogram и имитирует ответы Telegram API.

Результаты проверки и варианты дальнейшего развития: [REVIEW.md](REVIEW.md).

---

<p align="center">
  <a href="https://t.me/cunemu"><img src="docs/readme/dm-mint.svg" alt="Написать в Telegram" width="222"></a>
</p>

[Портфолио severom](https://github.com/rnsnwk-afk) · [Лицензия](LICENSE)
