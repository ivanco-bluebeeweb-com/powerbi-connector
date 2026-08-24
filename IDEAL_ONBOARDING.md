# Power BI Connector — идеальный первый запуск

Источник: `ONBOARDING_FIRST_LAUNCH_STANDARD.md`. Целевой пользователь: BI/Data
аналитик или IT/Power Platform админ на Microsoft-стеке.

## 1. Credential type
Azure AD Service Principal (tenant_id + client_id + client_secret) —
трёхкомпонентный OAuth client-credentials, тот же паттерн, что у Power
Automate/Azure/Dynamics 365 Connector в портфеле.

## 2. Идеальный флоу

1. **Первое открытие** — `Empty` со ссылкой на регистрацию Azure AD App +
   явным напоминанием про ключевой шаг, специфичный именно для Power BI:
   включить "Allow service principals to use Power BI APIs" в Power BI Admin
   Portal (это НЕ Azure AD настройка — легко пропустить, самая частая причина
   провала подключения).
2. **Форма** — tenant_id + client_id + client_secret с лейблами (GUID-формат
   виден по placeholder), плюс необязательный `label` для различения
   нескольких service principal-ов/тенантов.
3. **После успешного подключения** — сразу список workspaces, к которым у
   service principal есть доступ (Member/Admin), с явным счётчиком
   reports/datasets в каждом — если список пуст, точное объяснение "principal
   подключен, но не добавлен ни в один workspace" с инструкцией, куда идти.
4. **Health snapshot сразу после connect** — сколько datasets, сколько
   refresh упало за последние 24ч, сколько workspaces видно — POST_CONNECT_EXPERIENCE
   принцип, применённый с первого же взгляда.
5. **Admin mode** — если service principal имеет `Tenant.Read.All`, отдельный
   переключатель показывает организацию целиком (Admin API) — иначе эта опция
   скрыта без ошибки (мягкая деградация).
6. **Ошибка 403 на конкретном workspace** — конкретное сообщение "Service
   principal not a member of this workspace" с прямой инструкцией, а не общий
   "Access denied".

## 3. Разница с реализацией сейчас
См. `UI_COMPONENT_PLAN.md` §0.
