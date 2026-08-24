# Power BI Connector — Preparation

## 1. Паспорт приложения

- **Название:** Power BI Connector
- **Короткое описание:** Управление workspaces, отчётами, дашбордами и
  датасетами Microsoft Power BI прямо из Imperal — обновление данных,
  расписания, доступ пользователей и admin-аудит организации.
- **Владелец продукта:** vlad@bluebeeweb.com
- **Дата подготовки:** 2026-08-24
- **Почему сейчас:** BI/Аналитика — новая категория портфеля (см.
  `Docs/session-notes/NEXT_12_CATEGORIES_RESEARCH.md` §5); Power BI — №1 по
  доле рынка в этой категории и уже есть смежные Microsoft-коннекторы (Azure,
  Dynamics 365, Power Automate) — Power BI логично замыкает Microsoft-стек.
- **Scope:** максимальный функционал, полный максимум (обозначено пользователем
  как явный release scope для КАЖДОГО нового приложения — не требует
  повторного вопроса).

## 2. Проблема в человеческих словах

Когда **BI/Ops-аналитик или админ Power BI** сталкивается с **необходимостью
проверить/обновить датасет, найти упавший refresh или дать/забрать доступ к
workspace**, ей приходится **открывать app.powerbi.com, переключаться между
Workspaces вручную, искать нужный отчёт/датасет в интерфейсе и вручную читать
историю refresh**, из-за чего возникает **задержка в реакции на упавшие
обновления данных (устаревшие дашборды у руководства) и отсутствие единого
места для мониторинга состояния Power BI рядом с остальными операционными
системами компании**.

## 3. Пользователи и роли

- **BI/Data аналитик** — публикует отчёты, следит за refresh, чинит упавшие
  обновления.
- **IT/Power Platform админ** — управляет workspace-доступом, service
  principal-ами, gateway-ами, видит организацию целиком через Admin API.
- **Руководитель/консьюмер отчётов** — не имеет прямого доступа к этому
  приложению, но выигрывает от того, что данные в дашбордах свежие.

## 4. Credential type и авторизация

Azure AD Service Principal (client credentials): `tenant_id` + `client_id` +
`client_secret`. См. `CONNECTOR_DISCOVERY.md` §3 для деталей и обязательных
шагов настройки на стороне Power BI Admin Portal.

## 5. Границы (что НЕ делает приложение)

- Не создаёт и не редактирует визуализации отчётов (Power BI Desktop
  authoring вне API).
- Не заменяет Power BI Desktop как средство построения датасетов.
- Не управляет Power BI Embedded капасити (только генерация embed token для
  уже существующей capacity).

## 6. Ярусы функционала

См. `CONNECTOR_DISCOVERY.md` §5 — Ярус 1 (MVP) + Ярус 2 (admin/embedded/
schedule management), оба входят в этот релиз согласно "максимальный
функционал" scope.

## 7. Данные и хранение

- Секреты (`tenant_id`, `client_id`, `client_secret`) хранятся через
  `ext.secret` (`powerbi_connections`), никогда не логируются.
- Access token (Azure AD, TTL ~60 минут) кэшируется в памяти на время запроса,
  не персистится.

## 8. Безопасность

- `client_secret` — только `ui.Password`, никогда не возвращается обратно в
  `list_connections`.
- Admin API вызовы (`admin/*`) — явно помечены в UI как "Organization-wide",
  чтобы не спутать с обычным workspace-scoped доступом.
- Удаление report/dataset/workspace user — двухшаговое подтверждение (стандарт
  портфеля для деструктивных действий).

## 9. UX-карта Imperal panel

1. **Первое открытие, не подключено** — сайдбар: форма подключения (3 поля:
   tenant_id, client_id, client_secret + Environment-подобное поле `label`),
   кнопка-инструкция "How do I set this up?" открывает модалку с полным
   пошаговым объяснением (App Registration → client secret → Admin Portal
   toggle → добавление principal в workspace).
2. **Подключено** — сайдбар показывает список workspaces (название, кол-во
   reports/datasets), клик на workspace → центр показывает содержимое
   (reports/dashboards/datasets/dataflows табами).
3. **Detail страницы** — Dataset detail (refresh history + trigger refresh +
   schedule), Report detail (metadata + embed token generation), Dashboard
   detail (tiles list). Каждая — с кнопкой "Назад" по стандарту.
4. **App settings** — единственная кнопка внизу сайдбара: подключения
   (добавить/отключить), admin mode toggle (если principal имеет Tenant.Read.All),
   healthcheck (сколько workspaces видно, сколько refresh упало за 24ч).
5. **Ошибка 403 "not a workspace member"** — понятное сообщение с прямой
   инструкцией добавить service principal в workspace как Member/Admin.

## 10. Тесты/валидация

- `py_compile` всех модулей перед деплоем.
- Живой `deploy_app` для проверки валидатора kwargs UI-компонентов (label=,
  editable=, и т.п. — см. UI_INTERFACE_STANDARD.md про расхождения
  офлайн-документации с реальным валидатором).
- Smoke-тест: connect с валидными test-credentials (если есть), list
  workspaces, list datasets, dataset refresh trigger.

## 11. Публикация

Git-репозиторий публичный без секретов → `developer.create_app` → `deploy_app`
→ `save_pricing` (per_action, обязательно перед submit) → `submit_for_review`.
Задача-трекер: Vikunja `BBW Imperal Apps` #2479.
