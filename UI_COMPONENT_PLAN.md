# Power BI Connector — UI component plan

Источники: `Docs/session-notes/UI_COMPONENT_VOCABULARY.md`, `UI_INTERFACE_STANDARD.md`,
`concepts/panels.md`. Основано на функционале `powerbi-connector`.

## 0. Разница с IDEAL_ONBOARDING.md

Реализация ниже строго из существующего словаря `imperal_sdk.ui` — без
ограничений SDK картина была бы идентична (Power BI API уже даёт всё
необходимое: workspace membership, refresh history, admin scope). Единственный
компромисс — health snapshot после connect считается синхронно в первом рендере
sidebar (без отдельного фонового job), поэтому первый рендер после подключения
может занять на 1-2 секунды больше при большом количестве workspaces.

## 1. Компоненты

| Экран | Примитивы | Почему именно эти |
|---|---|---|
| Sidebar (left) | `ui.Column`(align="stretch") + connect `ui.Form`(label+placeholder на каждом поле) + `ui.Divider` + workspaces список (`ui.Stack` v, без карточек) + `ui.Button`("App settings") | Без карточек по стандарту, форма растянута на всю ширину. |
| Workspace content (center, `center_overlay=True`) | `ui.Tabs`(Reports/Dashboards/Datasets/Dataflows) + `ui.DataTable`(name, owner, modified; sortable) в каждой вкладке | Табы — стандартный способ переключать 4 типа контента одного workspace. |
| Dataset Detail | Back-button + `ui.KeyValue`(owner/created/configured_by) + `ui.Stats`(refresh success/fail last 7d) + `ui.DataTable`(refresh history: started, status Badge, duration) + `ui.Button`("Refresh now") | `Stats`+`DataTable` — стандартная пара для async-job истории (как Power Automate Run List). |
| Report Detail | Back-button + `ui.KeyValue`(dataset, created, modified) + `ui.Button`("Generate embed token") → `ui.Code`(json, readonly) | `Code`(json) для показа сырого embed token/config. |
| Dashboard Detail | Back-button + `ui.List`(tiles: title, type) | Простой список tiles дашборда. |
| App Settings | `ui.Accordion`([Connections+Disconnect, Admin mode toggle, Health snapshot]) | Централизованные настройки по стандарту. |

## 2. User flow (валидно по panel lifecycle)

1. **SESSION INIT** → `__panel__pbi_sidebar` рендерит форму подключения ИЛИ
   (если подключено) список workspaces + health snapshot inline.
2. Клик на workspace → `ui.Call(workspace_id=...)` → `pbi_center` панель
   рендерит Tabs с 4 разделами.
3. Клик на строку датасета в Datasets-табе → Dataset Detail (тот же center
   handler, параметризован `view="dataset_detail"`).
4. "Refresh now" на Dataset Detail → `ui.Call("trigger_dataset_refresh", ...)`
   → `refresh_panels=["pbi_center"]` (обновить историю сразу).
5. Report Detail → "Generate embed token" — отдельный `ui.Call`, результат
   рендерится тут же в `ui.Code`.
6. App Settings — единственная точка входа через кнопку в сайдбаре.

## 3. Экраны (конкретно, по файлам `panels.py`)

1. `powerbi_connect` (`slot="left"`) — форма подключения/workspaces список,
   App settings button последним.
2. `powerbi_connect_help` (`slot="center"`, `center_overlay=True`) — Dialog с
   пошаговой инструкцией (App Registration → Admin Portal toggle → workspace
   membership), включая явное предупреждение про 403/membership.
3. `powerbi_center` (`slot="center"`, `center_overlay=True`) — параметризован
   `view` (workspace_tabs/dataset_detail/report_detail/dashboard_detail).
4. `powerbi_settings` (`slot="center"`, `panels_settings.py`) — Accordion с
   Connections/Admin mode/Health snapshot.
