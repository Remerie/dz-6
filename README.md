# ДЗ-6. Система управления задачами между отделами банка

## 1. Цель работы

Создать учебную backend-систему управления задачами между подразделениями
банка. Система поддерживает создание и обработку задач, уведомления и
регистрацию истории изменений.

Задание: [dz-6/readme.md](https://github.com/Kulikova-A18/python-iu8-13M-2026-2027/blob/main/dz-6/readme.md).

Используемый стек: Python 3.11, FastAPI, Pydantic, SQLite (стандартный
модуль sqlite3), HTTPX, Docker и Docker Compose. ORM и внешние серверы БД
не используются.

## 2. Архитектура

В проекте используется состав микросервисов из текстового раздела «Сервисы»
задания. На архитектурной диаграмме преподавателя указаны иные сервисы:
Directory Service, Task Service и Notification & Audit Service. Для соблюдения
текстовых требований справочники сотрудников и подразделений реализованы
в Task Service, а уведомления и аудит разделены на два самостоятельных сервиса.

| Сервис | Порт | Ответственность | База данных |
|---|---:|---|---|
| Task Service | 8001 | Задачи, комментарии, справочники и бизнес-правила | tasks.db |
| Notification Service | 8002 | Приём событий, уведомления и отметки о прочтении | notifications.db |
| Audit Service | 8003 | Приём событий и журнал истории изменений | audit.db |

```mermaid
flowchart LR
    Client[Swagger / HTTP-клиент]
    subgraph bank_net[Docker-сеть bank_net]
        TS[Task Service :8001]
        NS[Notification Service :8002]
        AS[Audit Service :8003]
        TD[(tasks.db)]
        ND[(notifications.db)]
        AD[(audit.db)]
        TS -->|POST /events| NS
        TS -->|POST /events| AS
        TS --- TD
        NS --- ND
        AS --- AD
    end
    Client --> TS
    Client --> NS
    Client --> AS
```

Сервисы взаимодействуют через HTTP. Каждая база SQLite подключена к своему
контейнеру через отдельный bind mount. Прямых обращений к базе соседнего
сервиса нет.

### Обработка запроса создания задачи

```mermaid
sequenceDiagram
    participant C as Клиент
    participant T as Task Service
    participant DB as tasks.db
    participant N as Notification Service
    participant A as Audit Service
    C->>T: POST /tasks
    T->>T: Валидация и бизнес-проверки
    T->>DB: INSERT + COMMIT
    T->>N: POST /events (task_created)
    N-->>T: 201 либо ошибка
    T->>A: POST /events (task_created)
    A-->>T: 201 либо ошибка
    T-->>C: 201 Created
```

Если зависимый сервис недоступен, Task Service регистрирует ошибку в логе,
но не откатывает уже сохранённую задачу и пытается отправить событие второму
сервису. Повторная доставка и гарантия полноты журнала при сетевых сбоях
в учебном варианте не реализованы.

## 3. Модель данных

Названия полей задач взяты из ER-диаграммы задания; в текстовом примере
преподавателя часть полей имеет сокращённые названия (from_department,
to_department, deadline и т. п.).

### Task Service — tasks.db

| Таблица | Поля |
|---|---|
| departments | id, name, code, manager_id |
| employees | id, full_name, login, password_hash, department_id, role, is_active |
| tasks | id, title, description, priority, status, author_id, initiator_department_id, assignee_department_id, assignee_id, due_date, created_at, updated_at |
| comments | id, task_id, author_id, text, created_at |

Связи:
- Подразделение содержит сотрудников и назначенного руководителя.
- Задача имеет автора, подразделение-инициатор и подразделение-исполнитель.
- Исполнитель-сотрудник может отсутствовать.
- Комментарий относится к задаче и имеет автора.
- Внешние ключи проверяются SQLite с включённым PRAGMA foreign_keys.
- Даты создания и изменения формируются сервером в UTC.

### Notification Service — notifications.db

| Таблица | Поля |
|---|---|
| notifications | id, recipient_id, department_id, text, is_read, created_at |

department_id добавлен для предусмотренной заданием фильтрации уведомлений
по подразделению. Если уведомление адресовано отделу, recipient_id допускает
NULL.

События: task_created, status_changed, deadline_near. Дополнительно
task_transferred применяется для уведомления о передаче в другой отдел,
в том числе при переходе new → new. Отправка уведомления имитируется
записью в лог и базу данных. Событие deadline_near принимается через API;
автоматическая проверка сроков не реализована.

### Audit Service — audit.db

| Таблица | Поля |
|---|---|
| audit_records | id, event_type, task_id, user_id, data_before, data_after, created_at |

data_before и data_after содержат JSON-представления данных. Служба аудита
не предоставляет эндпоинтов изменения или удаления записей.
Триггеры SQLite audit_no_update и audit_no_delete запрещают обычные
UPDATE и DELETE. Это не защищает от владельца файла БД, способного изменить
схему или сам файл.

Идентификаторы сотрудников и задач в Notification Service и Audit Service
являются ссылками на сущности другого сервиса, а не межбазовыми внешними ключами.

## 4. Структура проекта

```text
bank-task-system-final/
├── task_service/
│   ├── api/routes.py
│   ├── services/task_service.py
│   ├── repositories/repository.py
│   ├── schemas/models.py
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── notification_service/
│   ├── api/routes.py
│   ├── services/notification_service.py
│   ├── repositories/repository.py
│   ├── schemas/models.py
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── audit_service/
│   ├── api/routes.py
│   ├── services/audit_service.py
│   ├── repositories/repository.py
│   ├── schemas/models.py
│   ├── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── .env
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```

В пакетах api, services, repositories и schemas находятся файлы __init__.py.
У каждого контейнера есть .dockerignore. Каталог data/ с файлами SQLite
появляется при запуске и исключён из Git.

Слои имеют следующие обязанности:

- api — маршрутизация и обработка HTTP-запросов;
- services — бизнес-правила и межсервисное взаимодействие;
- repositories — запросы к SQLite, соединения и транзакции;
- schemas — валидация входных и выходных данных;
- main.py — запуск FastAPI, инициализация БД и GET /health.

## 5. Жизненный цикл задачи

Допустимые приоритеты: low, medium, high, critical.

```mermaid
stateDiagram-v2
    [*] --> new
    new --> in_progress: взять в работу
    in_progress --> on_review: отправить на проверку
    on_review --> done: закрыть
    in_progress --> rejected: отклонить с комментарием
    on_review --> rejected: отклонить с комментарием
    new --> new: передать другому отделу
    in_progress --> new: передать другому отделу
    on_review --> new: передать другому отделу
    done --> [*]
    rejected --> [*]
```

| Статус | Допустимые обычные переходы |
|---|---|
| new | in_progress |
| in_progress | on_review, rejected |
| on_review | done, rejected |
| done | нет |
| rejected | нет |

Передача другому подразделению — отдельная операция: статус устанавливается
в new, старый исполнитель снимается. Передавать задачу в тот же отдел нельзя.

Закрыть задачу может автор или руководитель подразделения-инициатора.
Взять задачу в работу и отправить на проверку может активный сотрудник
подразделения-исполнителя. Остальные изменения выполняются активными
сотрудниками участвующих подразделений. При отклонении обязателен комментарий;
статус и комментарий записываются в одной транзакции.

Конечные задачи нельзя редактировать, передавать или переводить в другой статус.

## 6. Установка и запуск

Требуется Docker Desktop с поддержкой Linux-контейнеров либо Docker Engine
с плагином Docker Compose. Python на хосте нужен только для локальной разработки:
в контейнерах используется Python 3.11.

1. Распаковать архив и открыть каталог bank-task-system-final в PyCharm.
2. Запустить Docker Desktop.
3. Перейти в корень проекта в терминале.
4. Если .env отсутствует, создать его из .env.example:

```powershell
Copy-Item .env.example .env
```

В архиве .env уже содержит демонстрационные настройки без паролей.

5. Проверить конфигурацию и запустить:

```powershell
docker compose config
docker compose up --build
```

6. Из отдельного терминала проверить состояние и логи:

```powershell
docker compose ps
docker compose logs -f
```

Swagger и проверка доступности:

| Сервис | Swagger | Health |
|---|---|---|
| Task Service | http://localhost:8001/docs | http://localhost:8001/health |
| Notification Service | http://localhost:8002/docs | http://localhost:8002/health |
| Audit Service | http://localhost:8003/docs | http://localhost:8003/health |

Task Service запускается после получения статуса healthy от двух зависимых
сервисов. Порты опубликованы только на 127.0.0.1 для локальной демонстрации.

Остановить контейнеры:

```powershell
docker compose down
```

Файлы БД остаются в data/tasks, data/notifications и data/audit.
Порты, адреса зависимых сервисов и пути хранилищ настраиваются в .env.
При изменении портов необходимо обновить соответствующие URL в .env.

## 7. Демонстрационные данные

Справочники создаются при запуске Task Service. Повторная инициализация
не создаёт дубликаты записей.

| ID отдела | Название | Код | ID руководителя |
|---:|---|---|---:|
| 1 | Информационные технологии | IT | 3 |
| 2 | Информационная безопасность | IS | 4 |
| 3 | Комплаенс | COMPLIANCE | — |

| ID сотрудника | ФИО | Логин | ID отдела | Роль |
|---:|---|---|---:|---|
| 1 | Иванов Иван | ivanov | 1 | employee |
| 2 | Петров Пётр | petrov | 2 | employee |
| 3 | Сидоров Сергей | sidorov | 1 | manager |
| 4 | Кузнецов Андрей | kuznetsov | 2 | manager |

Все сотрудники активны. Это вымышленные учебные данные. Для отдела 3
сотрудники не заведены: его можно использовать для проверки передачи
задачи без назначенного исполнителя. Пароли в учебном варианте не используются.

## 8. Документация API

Автоматическая документация FastAPI доступна по /docs.

### Task Service

| Метод | URL | Назначение |
|---|---|---|
| POST | /tasks | Создать задачу |
| GET | /tasks | Получить и отфильтровать задачи |
| GET | /tasks/{task_id} | Получить конкретную задачу |
| PATCH | /tasks/{task_id} | Изменить поля задачи |
| PATCH | /tasks/{task_id}/status | Изменить статус |
| POST | /tasks/{task_id}/transfer | Передать задачу другому отделу |
| POST | /tasks/{task_id}/comments | Добавить комментарий |
| GET | /tasks/{task_id}/comments | Получить комментарии |
| GET | /health | Проверить доступность |

Фильтры GET /tasks: department, status, priority, assignee_id.
Параметр department находит задачи, где отдел является инициатором
или исполнителем.

### Notification Service

| Метод | URL | Назначение |
|---|---|---|
| POST | /events | Получить событие |
| GET | /notifications?department=2 | Получить уведомления отдела |
| POST | /notifications/{notification_id}/read | Пометить уведомление прочитанным |
| GET | /health | Проверить доступность |

### Audit Service

| Метод | URL | Назначение |
|---|---|---|
| POST | /events | Сохранить запись об изменении |
| GET | /audit?task_id=1 | Отобрать записи по задаче |
| GET | /audit?actor=2 | Отобрать записи по сотруднику |
| GET | /audit | Получить журнал |
| GET | /health | Проверить доступность |

Параметры task_id и actor можно указать одновременно.

### HTTP-коды

| Код | Значение |
|---:|---|
| 200 | Успешное получение или изменение |
| 201 | Создание записи |
| 400 | Нарушение бизнес-правила |
| 403 | Сотрудник не имеет права выполнять действие |
| 404 | Запрашиваемая запись не найдена |
| 422 | Не прошла валидация входных данных |

## 9. Примеры запросов и проверка жизненного цикла

Выполнять запросы можно в Swagger. Выбрать нужный эндпоинт, нажать
Try it out, заполнить тело и параметры, затем нажать Execute.

### 9.1 Создание задачи

POST http://localhost:8001/tasks

```json
{
  "title": "Проверка прав доступа",
  "description": "Проверить права доступа сотрудников",
  "priority": "high",
  "author_id": 1,
  "initiator_department_id": 1,
  "assignee_department_id": 2,
  "assignee_id": 2,
  "due_date": "2027-01-15T18:00:00+00:00"
}
```

Ожидается HTTP 201, статус new и присвоенный id. Во всех последующих
примерах используется id=1; подставьте фактический идентификатор из ответа.

### 9.2 Получение и фильтрация задач

GET http://localhost:8001/tasks/1

GET http://localhost:8001/tasks?department=2&status=new&priority=high&assignee_id=2

### 9.3 Изменение полей

PATCH http://localhost:8001/tasks/1

```json
{
  "actor_id": 1,
  "priority": "critical"
}
```

### 9.4 Взятие в работу

PATCH http://localhost:8001/tasks/1/status

```json
{"actor_id": 2, "status": "in_progress"}
```

### 9.5 Комментарий

POST http://localhost:8001/tasks/1/comments

```json
{"author_id": 2, "text": "Проверка начата"}
```

GET http://localhost:8001/tasks/1/comments

### 9.6 Передача на проверку

PATCH http://localhost:8001/tasks/1/status

```json
{"actor_id": 2, "status": "on_review"}
```

### 9.7 Закрытие автором

PATCH http://localhost:8001/tasks/1/status

```json
{"actor_id": 1, "status": "done"}
```

### 9.8 Отклонение и передача другому отделу

Создать отдельные задачи для проверки этих сценариев, поскольку status done
является конечным.

Для отклонения после in_progress выполнить PATCH /tasks/{task_id}/status:

```json
{"actor_id": 2, "status": "rejected", "comment": "Требуется уточнение задачи"}
```

Для передачи новой либо незавершённой задачи выполнить
POST /tasks/{task_id}/transfer:

```json
{"actor_id": 2, "assignee_department_id": 3}
```

Ожидается status=new, assignee_department_id=3, assignee_id=null.

### 9.9 Уведомления и журнал аудита

GET http://localhost:8002/notifications?department=2

POST http://localhost:8002/notifications/{notification_id}/read

GET http://localhost:8003/audit?task_id=1

GET http://localhost:8003/audit?actor=2

Событие приближения срока можно проверить напрямую:
POST http://localhost:8002/events

```json
{"event_type": "deadline_near", "task_id": 1, "department_id": 2}
```

Сервис должен сохранить уведомление и вывести сообщение в журнал приложения.

## 10. Проверка обработки ошибок и отказоустойчивости

Примеры проверок после запуска:
- создать задачу с пустым названием или неизвестным приоритетом — HTTP 422;
- запросить несуществующую задачу — HTTP 404;
- выполнить переход new → done — HTTP 400;
- отклонить задачу без комментария — HTTP 400;
- закрыть задачу от имени сотрудника отдела-исполнителя — HTTP 403;
- попытаться редактировать закрытую задачу — HTTP 400;
- пометить несуществующее уведомление прочитанным — HTTP 404.

Проверка недоступности Notification Service:

```powershell
docker compose stop notification_service
```

Создать новую задачу в Swagger Task Service. При корректной работе задача
сохраняется, Audit Service получает событие, ошибка отправки уведомления
появляется в логах Task Service.

```powershell
docker compose logs task_service
docker compose start notification_service
```

Аналогично проверить недоступность Audit Service:

```powershell
docker compose stop audit_service
# Создать новую задачу в Swagger Task Service
docker compose logs task_service
docker compose start audit_service
```

Задача и уведомление должны сохраниться. Запись недоступного журнала
не будет доставлена автоматически.

Проверка сохранения данных:

```powershell
docker compose down
docker compose up -d
```

Повторно запросить созданные задачи и записи аудита.

## 11. Результаты фактически выполненных проверок

Исходный код проверен в Python 3.12.16 с FastAPI 0.141.1, Pydantic 2.13.4,
HTTPX 0.28.1 и Uvicorn 0.52.1. Три независимых сервиса запущены отдельными
процессами Uvicorn на локальных портах. Использовались временные раздельные
файлы SQLite и реальные HTTP-запросы.

| Проверка | Результат |
|---|---|
| Запуск трёх процессов, GET /health и OpenAPI | Пройдена |
| Создание, получение и фильтрация задач | Пройдена |
| Проверка пустого названия, неверного приоритета, неверного исполнителя и отсутствующей задачи | Пройдена |
| Изменение полей и добавление комментариев | Пройдена |
| Запрет new → done, отклонения без комментария и изменения конечной задачи | Пройдена |
| Переходы new → in_progress → on_review → done | Пройдена |
| Закрытие автором и руководителем инициатора; запрет закрытия исполнителем | Пройдена |
| Передача задачи и уведомление нового отдела | Пройдена |
| Отклонение с сохранением комментария | Пройдена |
| Получение уведомления deadline_near и отметка о прочтении | Пройдена |
| Создание и фильтрация истории аудита | Пройдена |
| Запрет UPDATE и DELETE журнала триггерами | Пройдена |
| Сохранение текста с апострофом в параметризованном запросе | Пройдена |
| Недоступность Notification Service: сохранение задачи и аудита | Пройдена |
| Недоступность Audit Service: сохранение задачи и уведомления | Пройдена |
| Перезапуск процессов: сохранение задач, уведомлений и аудита | Пройдена |
| Проверка синтаксиса YAML, наличия трёх сервисов и healthcheck | Пройдена |
| Сборка Docker-образов и запуск через Docker Compose | Не выполнялась: Docker отсутствует в среде проверки |

Файлы автоматических тестов в сдаваемый проект не включены, поскольку
автотесты не требуются по заданию. Проверки выполнены отдельно; итоговые
базы с демонстрационными задачами не включены.

## 12. Ограничения учебной реализации

- JWT и отдельный Directory Service не реализованы ввиду выбора текстовой
  архитектуры задания. actor_id и author_id передаются клиентом и не
  являются надёжным удостоверением личности. По этой причине API
  предназначено только для локальной учебной демонстрации.
- Модель сотрудника содержит nullable password_hash по ER-диаграмме; пароли
  не создаются и не используются.
- SQL-значения передаются через параметры, изменяемые имена столбцов
  ограничены разрешённым списком.
- При недоступности зависимого сервиса недоставленные события могут быть
  потеряны. Гарантированная доставка, серверная аутентификация и
  автоматический планировщик deadline_near не входят в выбранный
  минимальный вариант реализации.
- Образы рассчитаны на Python 3.11, но проверка работы в контейнере и
  на интерпретаторе 3.11 не проводилась.
