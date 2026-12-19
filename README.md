<p align="center">
  <a id="top"></a>
  <picture>
    <source media="(max-width: 576px) and (prefers-color-scheme: light)" srcset="docs/readme/compact-light.svg">
    <source media="(max-width: 576px)" srcset="docs/readme/compact.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/readme/cover-light.svg">
    <img src="docs/readme/cover.svg" alt="Payout Requests — Заявки на выплату" width="100%">
  </picture>
</p>

<p align="center">
  <a href="#start"><img src="docs/readme/start-mint.svg" alt="Запуск" width="112"></a> &nbsp;
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/archive/refs/heads/main.zip"><img src="docs/readme/zip.svg" alt="Скачать ZIP" width="147"></a> &nbsp;
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/"><img src="docs/showcase/site.svg" alt="Обзор" width="115"></a>
</p>

<p align="center"><strong>Заявки на выплату: сумма и видео от исполнителя, решение админа в один клик</strong></p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/payout-requests-bot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white" alt="aiogram 3">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-View_and_Reference-lightgrey" alt="View and Reference License"></a>
</p>

<p align="center">
  <a href="#stats">Статистика</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/discussions">Обсуждения</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/releases">Релизы</a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/#flow"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/demo-light.svg"><img src="docs/showcase/demo.svg" alt="Заявка → Решение → Статус" width="100%"></picture></a>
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

<p align="center">
  <img src="docs/showcase/line.svg" alt="" width="100%">
</p>

<a id="stats"></a>

<details>
<summary><strong>Статистика проекта · языки, коммиты и календарь</strong></summary>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/stargazers"><img src="https://img.shields.io/github/stars/rnsnwk-afk/payout-requests-bot?style=flat&amp;label=%D0%B7%D0%B2%D1%91%D0%B7%D0%B4%D1%8B&amp;labelColor=202E3D&amp;color=62edbc" alt="Звёзды GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/forks"><img src="https://img.shields.io/github/forks/rnsnwk-afk/payout-requests-bot?style=flat&amp;label=%D1%84%D0%BE%D1%80%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=62edbc" alt="Форки GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/commits/main/"><img src="https://img.shields.io/github/last-commit/rnsnwk-afk/payout-requests-bot/main?style=flat&amp;label=%D0%BA%D0%BE%D0%BC%D0%BC%D0%B8%D1%82&amp;labelColor=202E3D&amp;color=62edbc" alt="Последнее изменение в main"></a>
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/tree/main"><img src="https://img.shields.io/github/repo-size/rnsnwk-afk/payout-requests-bot?style=flat&amp;label=%D1%80%D0%B0%D0%B7%D0%BC%D0%B5%D1%80&amp;labelColor=202E3D&amp;color=62edbc" alt="Размер репозитория"></a>
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/releases"><img src="https://img.shields.io/github/downloads/rnsnwk-afk/payout-requests-bot/total?style=flat&amp;label=%D0%B7%D0%B0%D0%B3%D1%80%D1%83%D0%B7%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=62edbc" alt="Загрузки вложений релизов"></a>
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/actions"><img src="https://github.com/rnsnwk-afk/payout-requests-bot/actions/workflows/pages/pages-build-deployment/badge.svg" alt="Публикация сайта"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chart-light.svg"><img src="docs/showcase/chart.svg" alt="7 коммитов в main. Языки проекта — Python" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/grid-light.svg"><img src="docs/showcase/grid.svg" alt="Календарь активности. Активных дней — 2, рекорд подряд — 1" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/events-light.svg"><img src="docs/showcase/events.svg" alt="Коммиты за последние 30 дней — 7" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/tree/main"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/terminal-light.svg"><img src="docs/showcase/terminal.svg" alt="Клонировать payout-requests-bot через Git" width="100%"></picture></a>
</p>

Данные на 19 декабря 2026 г. Учтены коммиты в [основной ветке](https://github.com/rnsnwk-afk/payout-requests-bot/commits/main/). Доли языков рассчитаны по объёму кода в GitHub Linguist.

<p align="center">
  <a href="https://rnsnwk-afk.github.io/payout-requests-bot/#stats">Статистика на сайте</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/activity">Активность</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/actions">Сборки</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/releases">Релизы</a>
</p>

</details>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chase-light.svg"><img src="docs/showcase/chase.svg" alt="Все проекты severom" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/payout-requests-bot/discussions"><img src="docs/showcase/discuss.svg" alt="Обсудить" width="133"></a> &nbsp; <a href="https://github.com/rnsnwk-afk/payout-requests-bot/releases/tag/showcase-2026.12"><img src="docs/showcase/assets.svg" alt="Оформление" width="161"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/">Портфолио</a> · <a href="https://github.com/rnsnwk-afk/payout-requests-bot/releases">Релизы</a> · <a href="LICENSE">Лицензия</a> · <a href="docs/showcase/README.md">Об оформлении</a>
</p>

<p align="center">
  <a href="#top"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/footer-light.svg"><img src="docs/showcase/footer.svg" alt="Наверх" width="100%"></picture></a>
</p>
