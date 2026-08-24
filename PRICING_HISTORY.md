# Power BI Connector — история цен

## 2026-08-24 — первичный прайсинг (per_action, каноническая шкала {0,8,16,20,40,60})

Выставлено ДО `submit_for_review`, после чистого деплоя (21/22, только
некритичные warnings/info), согласно `PRICING_POLICY.md`.

| Функция | Цена | Обоснование |
|---|---|---|
| `connect_powerbi` | 0 | Настройка доступа/учётных данных — по правилу §2 не взимаем плату за connect/disconnect |
| `disconnect_powerbi` | 0 | Удаление доступа — то же правило |
| `list_connections` | 0 | Чисто локальный инвентарь сохранённых подключений, без обращения к Power BI API |
| `list_workspaces` | 8 | Простое чтение состояния (`list_*`) — базовая ставка чтения |
| `list_reports` | 8 | `list_*` в рамках workspace — простое чтение |
| `list_dashboards` | 8 | `list_*` — простое чтение |
| `list_datasets` | 8 | `list_*` — простое чтение |
| `list_dataflows` | 8 | `list_*` — простое чтение |
| `list_refresh_history` | 8 | `list_*` — простое чтение истории обновлений одного датасета |
| `get_refresh_schedule` | 8 | `get_*` — простое чтение состояния расписания |
| `list_workspace_users` | 8 | `list_*` — простое чтение прав доступа |
| `list_gateways` | 8 | `list_*` — простое чтение шлюзов |
| `admin_list_workspaces` | 8 | `list_*` (Admin API) — то же чтение, просто в масштабе тенанта |
| `admin_list_activity_events` | 8 | `list_*` (Admin API) — чтение журнала активности |
| `update_refresh_schedule` | 16 | Стандартный одиночный write на одной сущности (расписание одного датасета) |
| `generate_embed_token` | 16 | Одиночная write-подобная операция — генерация нового токена (создаёт новую сущность-токен) |
| `add_workspace_user` | 16 | Стандартный write — добавление одного пользователя в workspace |
| `remove_workspace_user` | 16 | Стандартный write — удаление одного пользователя из workspace |
| `trigger_dataset_refresh` | 20 | Реально запускает работу в проде пользователя прямо сейчас (полное обновление датасета в Power BI service) |
| `audit_instance_health` | 40 | Тяжёлая агрегирующая диагностика по многим объектам (workspaces + datasets + refresh failures) за один вызов |

Модель: `per_action`, `monthly_price: 0`, `currency: tokens`.
Файл-контракт: `tool-prices.json` (плоская карта, 20/20 функций покрыты).
Применено через `developer.update_pricing` с явным `revenue_split_dev`, по
методу из `PRICING_POLICY.md` §3 (не через `save_pricing` — известный
платформенный баг тихого несохранения, зафиксированный в нескольких
задачах Imperal Cloud, включая #2467 для BMC Helix Connector).
