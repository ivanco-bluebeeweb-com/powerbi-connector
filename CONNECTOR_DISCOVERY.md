# Power BI Connector — Discovery

**Статус:** discovery завершён, готов к PREPARATION.md
**Источники:** learn.microsoft.com/en-us/rest/api/power-bi/ (Power BI REST API,
core + admin), learn.microsoft.com/en-us/power-bi/enterprise/service-premium-service-principal
(service principal auth), learn.microsoft.com/en-us/power-bi/developer/embedded/
(Power BI Embedded, out of v1 scope).

## 1. Что за продукт

Microsoft Power BI — самый массовый BI-инструмент enterprise (~22% доли рынка).
Дашборды/отчёты строятся в Power BI Desktop и публикуются в Power BI Service
(app.powerbi.com), где ими управляют через REST API. Организован по
**Workspaces** (ранее "Groups") — контейнерам отчётов/дашбордов/датасетов/
dataflows, с правами доступа на уровне workspace.

## 2. API-поверхность

Единый REST API: `https://api.powerbi.com/v1.0/myorg/*`.

- **Core API** (в рамках прав вызывающего) — Workspaces (Groups), Reports,
  Dashboards, Datasets, Dataflows, Dataset Refreshes (история и расписание),
  Gateways (для on-prem источников данных), Imports (загрузка .pbix файлов),
  Users (доступ на уровне workspace).
- **Admin API** (`admin/*`) — требует Power BI Administrator роли или
  `Tenant.Read.All`/`Tenant.ReadWrite.All` — читает ВСЮ организацию:
  `admin/workspaces`, `admin/reports`, `admin/apps`, `admin/dataflows`,
  активность (`admin/activityevents` — журнал аудита действий пользователей).
  Отдельный, более привилегированный ярус — не путать с обычным workspace-level
  API. В UI подписывается явно как "Admin" функции.
- **Dataset Refresh** — асинхронная операция: `POST /groups/{id}/datasets/{id}/refreshes`
  запускает обновление, статус читается через `GET .../refreshes` (история, последний
  статус: Unknown/Completed/Failed/Disabled). Стандартный async-job паттерн, уже
  используемый в портфеле (Salesforce Bulk Jobs, Shopify bulk operations).
- **Power BI Embedded** (генерация embed token для встраивания отчёта в чужой
  сайт) — реальная и востребованная фича, но требует Premium/Embedded capacity
  и отдельного embed-flow (`GenerateToken`). Включено в v1 как явный Tier 2 (не
  блокирует core release, но реализовано в этой же волне — "maximum functionality").

## 3. Авторизация

Azure AD OAuth2, две модели:

1. **Delegated (user token)** — работает от имени залогиненного пользователя,
   видит только то, что видит он. Требует интерактивный OAuth consent flow.
2. **Service Principal (client credentials)** — приложение работает как
   отдельная "служебная" identity, НЕ привязанная к живому человеку. Требует:
   - Azure AD App Registration (tenant_id, client_id, client_secret);
   - явно включённую настройку в Power BI Admin Portal: "Allow service
     principals to use Power BI APIs" (tenant-level, вкл. администратором
     Power BI, НЕ Azure AD администратором — разные роли);
   - Service Principal должен быть добавлен как участник (Member/Admin) КАЖДОГО
     workspace, к которому нужен доступ — Power BI не даёт service principal
     глобальный доступ ко всем workspaces автоматически, даже с
     `Tenant.Read.All` (это относится только к Admin API).

Для Imperal-коннектора **service principal — единственный практичный выбор**
(без интерактивного пользователя, без истекающего delegated refresh token в
контексте фонового приложения). Это фиксируется явно в форме подключения и в
help-модалке — с точным описанием, что администратору Power BI нужно включить
в Admin Portal и в какие workspace добавить principal.

## 4. Ограничения и ловушки

- Service principal БЕЗ явного членства в workspace получит 403 на все
  core-API запросы к этому workspace — это самая частая причина "не работает"
  для новых интеграций; помещено в явный troubleshooting-текст onboarding.
  Admin API (`admin/*`) — исключение, там видимость по всей организации при
  наличии `Tenant.Read.All`, но требует Power BI Admin роль на самом
  service principal (глобальная привилегия, а не workspace membership).
- `admin/*` endpoints требуют отдельного набора Azure AD permissions
  (`Tenant.Read.All`/`Tenant.ReadWrite.All`) сверх `Dataset.Read.All` и т.п.,
  которые нужны core API — на этапе connect нужно четко разделить "обычный"
  и "admin" режим доступа (или просто не показывать admin-функции, если
  вызов `admin/*` вернул 403 — деградация без ошибки).
- Refresh history возвращает максимум 4 (fabricated tier) / больше записей на
  Premium — не полагаться на глубину истории, показывать то, что вернул API.
- Rate limits: Power BI применяет per-tenant/per-API троттлинг (429 с
  `Retry-After`) — обязательно уважать заголовок при retry-логике.

## 5. Ярусы функционала (для PREPARATION.md §Scope)

**Ярус 1 (MVP, обязателен):** connect (service principal), list workspaces,
list reports/dashboards/datasets/dataflows per workspace, get dataset refresh
history, trigger dataset refresh, list refresh schedule, health audit (сколько
workspaces/datasets, сколько refresh упало за последние N часов).

**Ярус 2 (maximum functionality — тоже в этом релизе):** Admin API (list all
workspaces/reports in tenant, activity events audit log), gateways list,
generate embed token, import .pbix (через file upload — если поддерживается
платформой), manage dataset refresh schedule (create/update/delete), manage
workspace users (add/remove/update access level), rename/delete report or
dataset (с подтверждением), list dataflows + trigger dataflow refresh.

**Явно вне scope:** Power BI Desktop authoring (создание/редактирование самих
визуализаций — API этого не позволяет в принципе, только управление уже
опубликованным контентом).
