"""Panel UI -- connections/connect form + workspaces list + center content.

SIDEBAR CONTENT -- NO CARDS, per ~/UI_INTERFACE_STANDARD.md. Every section is
a plain ui.Stack, content stacked vertically and left-aligned, sections
separated by ui.Divider() -- no Card border/background/shadow anywhere.
Disconnect lives in the "App settings" screen (panels_settings.py). The one
secondary "App settings" button is always the LAST element at the bottom.

Form is fully labelled (ui.Text caption + input, per the 2026-08-20 update to
UI_INTERFACE_STANDARD.md -- label= kwarg rejected by the live validator) and
stretched full-width (align="stretch"). No intro heading/description text
above the form -- that content lives only in the connect-help modal.
"""
from __future__ import annotations

from imperal_sdk import ui

import powerbi_client as pc
from app import ext
import handlers as h


def _settings_button() -> ui.UINode:
    return ui.Button(
        "App settings", variant="secondary", size="sm", icon="settings", on_click=ui.Call("__panel__powerbi_settings"),
    )


def _field(label: str, node: ui.UINode) -> ui.UINode:
    return ui.Stack(direction="v", gap=1, children=[ui.Text(label, variant="caption"), node])


def _connect_section() -> ui.UINode:
    return ui.Stack(direction="v", gap=3, align="stretch", children=[
        ui.Button("How do I set this up?", variant="ghost", size="sm", icon="HelpCircle",
                  on_click=ui.Call("__panel__powerbi_connect_help")),
        ui.Button("Sign in with Microsoft Power BI (OAuth 2.0)", variant="primary", size="sm", icon="login"),
        ui.Divider(),
        ui.Text("Or connect via Azure AD Service Principal", variant="caption"),
        ui.Form(
            action="connect_powerbi",
            submit_label="Verify and connect",
            children=[
                _field("Azure AD tenant ID", ui.Input(param_name="tenant_id", placeholder="e.g. 72f988bf-86f1-41af-91ab-2d7cd011db47")),
                _field("App Registration client ID", ui.Input(param_name="client_id", placeholder="e.g. 3f6a9c1d-...")),
                _field("App Registration client secret", ui.Password(param_name="client_secret", placeholder="Client secret VALUE (shown once)")),
                _field("Label (optional)", ui.Input(param_name="label", placeholder="e.g. Production tenant")),
            ],
        ),
    ])


def _workspace_row(w: dict) -> ui.UINode:
    return ui.Stack(direction="v", gap=1, children=[
        ui.Text(w.get("name", ""), variant="body"),
        ui.Text(w.get("type", "Workspace"), variant="caption"),
    ])


def _workspaces_section(workspaces: list[dict]) -> ui.UINode:
    if not workspaces:
        return ui.Text(
            "No workspaces visible yet -- add this service principal as a "
            "Member of at least one workspace in Power BI.",
            variant="caption",
        )
    children: list[ui.UINode] = []
    for i, w in enumerate(workspaces[:30]):
        if i > 0:
            children.append(ui.Divider())
        children.append(ui.Stack(direction="h", gap=2, align="center", children=[
            ui.Button(w.get("name", "Workspace"), variant="ghost", size="sm",
                      on_click=ui.Call("__panel__powerbi_center", {"workspace_id": w.get("id"), "workspace_name": w.get("name")})),
        ]))
    return ui.Stack(direction="v", gap=2, children=children)


@ext.panel("powerbi_connect", slot="left", title="Power BI", icon="📊",
           default_width=320, min_width=260, max_width=420)
async def powerbi_connect_panel(ctx, **kwargs) -> object:
    connections = await h._load_connections(ctx)
    header = ui.Header(text="Power BI", level=2,
                        subtitle="Manage your Power BI workspaces from Imperal")

    if not connections:
        return ui.Stack(direction="v", gap=4, align="stretch", children=[
            header, _connect_section(), ui.Divider(), _settings_button(),
        ])

    conn = connections[0]
    workspaces: list[dict] = []
    try:
        token = await pc.get_access_token(conn["tenant_id"], conn["client_id"], conn["client_secret"])
        workspaces = await pc.list_workspaces(token)
    except pc.ClientFail:
        workspaces = []

    return ui.Stack(direction="v", gap=4, align="stretch", children=[
        header,
        ui.Text(f"Connected -- {conn.get('label') or conn.get('tenant_id', '')}", variant="subtitle"),
        ui.Divider(),
        _connect_section(),
        ui.Divider(),
        ui.Text("Workspaces", variant="subtitle"),
        _workspaces_section(workspaces),
        ui.Divider(),
        _settings_button(),
    ])


@ext.panel("powerbi_connect_help", slot="center", title="How to connect Power BI", center_overlay=True)
async def powerbi_connect_help(ctx, **kwargs) -> object:
    content = ui.Stack(direction="v", gap=3, children=[
        ui.Text("1. In the Azure Portal, open Microsoft Entra ID > App registrations > New registration."),
        ui.Text("2. Copy the Application (client) ID and Directory (tenant) ID from its Overview page."),
        ui.Text("3. Under Certificates & secrets, create a new client secret and copy its VALUE (shown only once)."),
        ui.Text("4. In the Power BI Admin Portal (Tenant settings > Developer settings), turn ON 'Allow service principals to use Power BI APIs' and add your security group/App Registration to the allowed list."),
        ui.Text("5. In app.powerbi.com, open each workspace this integration should reach, go to Access, and add your App Registration as a Member or Admin."),
        ui.Divider(),
        ui.Alert(
            title="Workspace membership required per-workspace",
            message=(
                "A service principal with valid credentials but no workspace "
                "membership will see an empty workspace list, or a 403 on "
                "any workspace-scoped call. This is Power BI's own access "
                "model, not a limitation of this connector."
            ),
            type="warning",
        ),
        ui.Divider(),
        ui.Link(
            label="Open Microsoft's official service principal guide",
            href="https://learn.microsoft.com/en-us/power-bi/enterprise/service-premium-service-principal",
        ),
    ])
    return ui.Dialog(title="How to connect Power BI", content=content, confirm_label="", cancel_label="Close")


@ext.panel("powerbi_center", slot="center", title="Power BI", icon="📊", center_overlay=True)
async def powerbi_center_panel(ctx, workspace_id: str = "", workspace_name: str = "", view: str = "tabs", **kwargs) -> object:
    connections = await h._load_connections(ctx)
    if not connections:
        return ui.Empty(message="Connect a Power BI tenant from the sidebar to see it here.", icon="📊")

    if not workspace_id:
        return ui.Empty(message="Select a workspace on the left to see its reports, dashboards, datasets and dataflows.", icon="📊")

    conn = connections[0]
    try:
        token = await pc.get_access_token(conn["tenant_id"], conn["client_id"], conn["client_secret"])
        reports = await pc.list_reports(token, workspace_id)
        dashboards = await pc.list_dashboards(token, workspace_id)
        datasets = await pc.list_datasets(token, workspace_id)
        dataflows = await pc.list_dataflows(token, workspace_id)
    except pc.ClientFail as e:
        return ui.Alert(title="Could not load workspace", message=e.message, type="error")

    def _table(rows: list[dict], columns: list[ui.DataColumn]) -> ui.UINode:
        if not rows:
            return ui.Text("Nothing here yet.", variant="caption")
        return ui.DataTable(columns=columns, rows=rows)

    reports_tab = _table(reports, [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="datasetId", label="Dataset ID"),
        ui.DataColumn(key="webUrl", label="URL"),
    ])
    dashboards_tab = _table(dashboards, [
        ui.DataColumn(key="displayName", label="Name"),
        ui.DataColumn(key="isReadOnly", label="Read-only"),
    ])
    datasets_tab = _table(datasets, [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="configuredBy", label="Configured by"),
        ui.DataColumn(key="isRefreshable", label="Refreshable"),
    ])
    dataflows_tab = _table(dataflows, [
        ui.DataColumn(key="name", label="Name"),
        ui.DataColumn(key="objectId", label="Object ID"),
    ])

    return ui.Stack(direction="v", gap=3, align="stretch", children=[
        ui.Header(text=workspace_name or "Workspace", level=2),
        ui.Tabs(tabs=[
            ui.Tab(label=f"Reports ({len(reports)})", content=reports_tab),
            ui.Tab(label=f"Dashboards ({len(dashboards)})", content=dashboards_tab),
            ui.Tab(label=f"Datasets ({len(datasets)})", content=datasets_tab),
            ui.Tab(label=f"Dataflows ({len(dataflows)})", content=dataflows_tab),
        ]),
    ])