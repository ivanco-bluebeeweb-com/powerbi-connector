"""Extension declaration, secrets, lifecycle hooks.

WHY BYOK, SAME REASONING AS Power Automate/Azure/Dynamics 365 Connector.
Power BI lives inside the USER'S own Microsoft 365 / Azure AD tenant --
Imperal cannot and should not broker access to someone else's tenant
centrally.

WHY AZURE AD SERVICE PRINCIPAL (tenant_id + client_id + client_secret), NOT
A GENERIC OAUTH FLOW. A background/server integration needs a non-
interactive identity. Microsoft's own recommended pattern for exactly this
is a Service Principal (App Registration) with "Allow service principals to
use Power BI APIs" enabled tenant-wide in the Power BI Admin Portal, then
added as a Member/Admin of each workspace it should reach. Confirmed in
CONNECTOR_DISCOVERY.md section 3.

WHY ONE SECRET HOLDING A JSON ARRAY, SAME PRECEDENT AS Power Automate/Slack
CONNECTOR. A user may have several service principals (e.g. one per tenant),
so connections are stored as a JSON array of {id, label, tenant_id,
client_id, client_secret, admin_mode} objects under one declared secret.
"""
from __future__ import annotations

from imperal_sdk import ChatExtension, Extension

ext = Extension(
    "powerbi-connector",
    version="0.1.0",
    display_name="Power BI",
    description=(
        "Connect your own Power BI tenant (Azure AD Service Principal) to "
        "manage workspaces, reports, dashboards, datasets and dataflows from "
        "Imperal -- trigger/schedule dataset refreshes, generate embed "
        "tokens, manage workspace access, and (with tenant admin rights) "
        "audit the whole organization's Power BI estate. Nothing is hosted "
        "or proxied by Imperal beyond the request itself."
    ),
    icon="icon.svg",
    capabilities=["powerbi:read", "powerbi:write"],
    actions_explicit=True,
    system=False,
)

chat = ChatExtension(
    ext,
    tool_name="powerbi",
    description=(
        "Power BI Connector -- connect via your own Azure AD Service "
        "Principal, then list/manage workspaces, reports, dashboards, "
        "datasets, dataflows, dataset refreshes/schedules, workspace users, "
        "embed tokens, and (with tenant admin rights) organization-wide "
        "admin data."
    ),
)

ext.secret(
    "powerbi_connections",
    (
        "Your connected Power BI service principals -- stored as a JSON "
        "array, one entry per tenant/service principal, each with "
        "tenant_id, client_id, client_secret and an optional label. "
        "Managed through connect_powerbi / disconnect_powerbi -- you should "
        "not need to edit this directly."
    ),
    required=True,
    write_mode="both",
    max_bytes=65536,
    rotation_hint_days=180,
)(lambda: None)


@ext.health_check
async def health_check(ctx) -> dict:
    """Fast configuration health; no third-party call -- just confirms at
    least one service principal connection is stored."""
    import json as _json
    raw = await ctx.secrets.get("powerbi_connections")
    try:
        count = len(_json.loads(raw)) if raw else 0
    except Exception:
        count = 0
    return {
        "healthy": True,
        "detail": (
            f"{count} Power BI service principal(s) connected." if count
            else "Not connected yet -- run connect_powerbi."
        ),
    }
