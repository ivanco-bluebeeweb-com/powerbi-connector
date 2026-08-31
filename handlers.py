"""Chat tool handlers for Power BI Connector.

Connection storage follows the Power Automate Connector precedent: one
secret holding a JSON array of connection records.
"""
from __future__ import annotations

import json
import uuid

from imperal_sdk import ActionResult

import powerbi_client as pc
from app import chat
from schemas import (
    NoParams, ConnectPowerBIParams, DisconnectPowerBIParams, ConnectionInfo, ListConnectionsResult,
    ListWorkspacesParams, WorkspaceItem, ListWorkspacesResult,
    WorkspaceScopedParams, ReportItem, ListReportsResult,
    DashboardItem, ListDashboardsResult, DatasetItem, ListDatasetsResult,
    DataflowItem, ListDataflowsResult,
    DatasetScopedParams, TriggerRefreshParams, RefreshHistoryItem, ListRefreshHistoryResult,
    RefreshScheduleResult, UpdateRefreshScheduleParams,
    ReportScopedParams, GenerateEmbedTokenParams, EmbedTokenResult,
    ListWorkspaceUsersResult, WorkspaceUserItem, AddWorkspaceUserParams, RemoveWorkspaceUserParams,
    GatewayItem, ListGatewaysResult,
    AdminListParams, AdminActivityEventsParams, ActivityEventItem, AdminActivityEventsResult,
    AuditHealthParams, HealthAudit,
)

SECRET_NAME = "powerbi_connections"


async def _load_connections(ctx) -> list[dict]:
    raw = await ctx.secrets.get(SECRET_NAME)
    if not raw:
        return []
    try:
        return json.loads(raw)
    except Exception:
        return []


async def _save_connections(ctx, connections: list[dict]) -> None:
    await ctx.secrets.set(SECRET_NAME, json.dumps(connections))


async def _resolve_connection(ctx, connection_id: str) -> dict:
    connections = await _load_connections(ctx)
    if not connections:
        raise ValueError("No Power BI service principal connected yet. Run connect_powerbi first.")
    if connection_id:
        for c in connections:
            if c.get("id") == connection_id:
                return c
        raise ValueError(f"Connection '{connection_id}' not found.")
    return connections[0]


async def _token_for(ctx, connection_id: str) -> tuple[str, dict]:
    conn = await _resolve_connection(ctx, connection_id)
    token = await pc.get_access_token(conn["tenant_id"], conn["client_id"], conn["client_secret"])
    return token, conn


@chat.function("connect_powerbi", "Connect a Power BI tenant via Azure AD Service Principal, after validating the credentials actually work (fetches a real token and lists workspaces).", action_type="write", chain_callable=True, data_model=ConnectionInfo, event="powerbi-connector.connect_powerbi", effects=["powerbi.provider.connected"])
async def connect_powerbi(ctx, params: ConnectPowerBIParams) -> ActionResult:
    """Imperal action: connect_powerbi."""
    try:
        token = await pc.get_access_token(params.tenant_id, params.client_id, params.client_secret)
        workspaces = await pc.list_workspaces(token)
    except pc.ClientFail as e:
        return ActionResult.error(f"Could not connect: {e.message}", code="POWERBI_CONNECT_FAILED", retryable=e.retryable)

    connections = await _load_connections(ctx)
    conn_id = str(uuid.uuid4())
    record = {
        "id": conn_id, "label": params.label or params.tenant_id,
        "tenant_id": params.tenant_id, "client_id": params.client_id,
        "client_secret": params.client_secret, "admin_mode": params.admin_mode,
    }
    connections.append(record)
    await _save_connections(ctx, connections)
    return ActionResult.success(
        data=ConnectionInfo(id=conn_id, label=record["label"], tenant_id=record["tenant_id"],
                             client_id=record["client_id"], admin_mode=record["admin_mode"]),
        summary=f"Connected to Power BI -- found {len(workspaces)} workspace(s) visible to this service principal.",
        refresh_panels=["powerbi_connect", "powerbi_center", "powerbi_settings"],
    )


@chat.function("disconnect_powerbi", "Disconnect a Power BI service principal: deletes only the saved credentials. Nothing in Power BI itself is changed.", action_type="write", chain_callable=True, data_model=ListConnectionsResult, event="powerbi-connector.disconnect_powerbi", effects=["powerbi.provider.disconnected"])
async def disconnect_powerbi(ctx, params: DisconnectPowerBIParams) -> ActionResult:
    """Imperal action: disconnect_powerbi."""
    connections = await _load_connections(ctx)
    remaining = [c for c in connections if c.get("id") != params.connection_id]
    if len(remaining) == len(connections):
        return ActionResult.error("Connection not found.", code="POWERBI_CONNECTION_NOT_FOUND")
    await _save_connections(ctx, remaining)
    return ActionResult.success(
        summary="Disconnected -- the service principal credentials were deleted from Imperal.",
        refresh_panels=["powerbi_connect", "powerbi_center", "powerbi_settings"],
    )


@chat.function("list_connections", "List the connected Power BI service principals.", action_type="read", chain_callable=True, data_model=ListConnectionsResult, event="powerbi-connector.list_connections")
async def list_connections(ctx, params: NoParams) -> ActionResult:
    """Imperal action: list_connections."""
    connections = await _load_connections(ctx)
    items = [ConnectionInfo(id=c["id"], label=c.get("label", ""), tenant_id=c["tenant_id"],
                             client_id=c["client_id"], admin_mode=c.get("admin_mode", False))
             for c in connections]
    return ActionResult.success(data=ListConnectionsResult(items=items), summary="Connections listed.")


@chat.function("list_workspaces", "List Power BI workspaces visible to the connected service principal.", action_type="read", chain_callable=True, data_model=ListWorkspacesResult, event="powerbi-connector.list_workspaces")
async def list_workspaces(ctx, params: ListWorkspacesParams) -> ActionResult:
    """Imperal action: list_workspaces."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_workspaces(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_WORKSPACES_FAILED")
    items = [WorkspaceItem(id=w["id"], name=w.get("name", ""), type=w.get("type", ""),
                            is_read_only=w.get("isReadOnly", False), capacity_id=w.get("capacityId", "") or "")
             for w in raw]
    return ActionResult.success(data=ListWorkspacesResult(items=items), summary="Workspaces listed.")


@chat.function("list_reports", "List reports in a workspace.", action_type="read", chain_callable=True, data_model=ListReportsResult, event="powerbi-connector.list_reports")
async def list_reports(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Imperal action: list_reports."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_reports(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_REPORTS_FAILED")
    items = [ReportItem(id=r["id"], name=r.get("name", ""), dataset_id=r.get("datasetId", "") or "",
                         web_url=r.get("webUrl", "")) for r in raw]
    return ActionResult.success(data=ListReportsResult(items=items), summary="Reports listed.")


@chat.function("list_dashboards", "List dashboards in a workspace.", action_type="read", chain_callable=True, data_model=ListDashboardsResult, event="powerbi-connector.list_dashboards")
async def list_dashboards(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Imperal action: list_dashboards."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_dashboards(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_DASHBOARDS_FAILED")
    items = [DashboardItem(id=d["id"], display_name=d.get("displayName", ""),
                            is_read_only=d.get("isReadOnly", False)) for d in raw]
    return ActionResult.success(data=ListDashboardsResult(items=items), summary="Dashboards listed.")


@chat.function("list_datasets", "List datasets in a workspace.", action_type="read", chain_callable=True, data_model=ListDatasetsResult, event="powerbi-connector.list_datasets")
async def list_datasets(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Imperal action: list_datasets."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_datasets(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_DATASETS_FAILED")
    items = [DatasetItem(id=d["id"], name=d.get("name", ""), configured_by=d.get("configuredBy", ""),
                          is_refreshable=d.get("isRefreshable", False)) for d in raw]
    return ActionResult.success(data=ListDatasetsResult(items=items), summary="Datasets listed.")


@chat.function("list_dataflows", "List dataflows in a workspace.", action_type="read", chain_callable=True, data_model=ListDataflowsResult, event="powerbi-connector.list_dataflows")
async def list_dataflows(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Imperal action: list_dataflows."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_dataflows(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_DATAFLOWS_FAILED")
    items = [DataflowItem(object_id=d["objectId"], name=d.get("name", "")) for d in raw]
    return ActionResult.success(data=ListDataflowsResult(items=items), summary="Dataflows listed.")


@chat.function("trigger_dataset_refresh", "Trigger an asynchronous dataset refresh.", action_type="write", chain_callable=True, data_model=None, event="powerbi-connector.trigger_dataset_refresh", effects=["powerbi.dataset.refresh_triggered"])
async def trigger_dataset_refresh(ctx, params: TriggerRefreshParams) -> ActionResult:
    """Imperal action: trigger_dataset_refresh."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.trigger_dataset_refresh(token, params.workspace_id, params.dataset_id, params.notify_option)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_REFRESH_TRIGGER_FAILED")
    return ActionResult.success(
        summary="Dataset refresh triggered -- check refresh history for progress.",
        refresh_panels=["powerbi_center"],
    )


@chat.function("list_refresh_history", "List a dataset's refresh history.", action_type="read", chain_callable=True, data_model=ListRefreshHistoryResult, event="powerbi-connector.list_refresh_history")
async def list_refresh_history(ctx, params: DatasetScopedParams) -> ActionResult:
    """Imperal action: list_refresh_history."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_refresh_history(token, params.workspace_id, params.dataset_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_REFRESH_HISTORY_FAILED")
    items = [RefreshHistoryItem(request_id=r.get("requestId", ""), start_time=r.get("startTime", ""),
                                 end_time=r.get("endTime", "") or "", status=r.get("status", ""),
                                 refresh_type=r.get("refreshType", "")) for r in raw]
    return ActionResult.success(data=ListRefreshHistoryResult(items=items), summary="Refresh history listed.")


@chat.function("get_refresh_schedule", "Read a dataset's scheduled refresh configuration.", action_type="read", chain_callable=True, data_model=RefreshScheduleResult, event="powerbi-connector.get_refresh_schedule")
async def get_refresh_schedule(ctx, params: DatasetScopedParams) -> ActionResult:
    """Imperal action: get_refresh_schedule."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.get_refresh_schedule(token, params.workspace_id, params.dataset_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_GET_SCHEDULE_FAILED")
    return ActionResult.success(data=RefreshScheduleResult(
        enabled=raw.get("enabled", False), days=raw.get("days", []) or [],
        times=raw.get("times", []) or [], local_timezone_id=raw.get("localTimeZoneId", ""),
    ), summary="Refresh schedule retrieved.")


@chat.function("update_refresh_schedule", "Update a dataset's scheduled refresh (enable/disable, days, times).", action_type="write", chain_callable=True, data_model=None, event="powerbi-connector.update_refresh_schedule", effects=["powerbi.dataset.schedule_updated"])
async def update_refresh_schedule(ctx, params: UpdateRefreshScheduleParams) -> ActionResult:
    """Imperal action: update_refresh_schedule."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.update_refresh_schedule(token, params.workspace_id, params.dataset_id,
                                          params.enabled, params.days, params.times)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_UPDATE_SCHEDULE_FAILED")
    return ActionResult.success(summary="Refresh schedule updated.", refresh_panels=["powerbi_center"])


@chat.function("generate_embed_token", "Generate an embed token for a report (Power BI Embedded).", action_type="write", chain_callable=True, data_model=EmbedTokenResult, event="powerbi-connector.generate_embed_token", effects=["powerbi.embed_token.generated"])
async def generate_embed_token(ctx, params: GenerateEmbedTokenParams) -> ActionResult:
    """Imperal action: generate_embed_token."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.generate_embed_token(token, params.workspace_id, params.report_id, params.access_level)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_EMBED_TOKEN_FAILED")
    return ActionResult.success(data=EmbedTokenResult(
        token=raw.get("token", ""), token_id=raw.get("tokenId", ""), expiration=raw.get("expiration", ""),
    ), summary="Generate embed token done.")


@chat.function("list_workspace_users", "List users/principals with access to a workspace.", action_type="read", chain_callable=True, data_model=ListWorkspaceUsersResult, event="powerbi-connector.list_workspace_users")
async def list_workspace_users(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Imperal action: list_workspace_users."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_workspace_users(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_USERS_FAILED")
    items = [WorkspaceUserItem(identifier=u.get("identifier", ""), display_name=u.get("displayName", ""),
                                principal_type=u.get("principalType", ""),
                                group_user_access_right=u.get("groupUserAccessRight", "")) for u in raw]
    return ActionResult.success(data=ListWorkspaceUsersResult(items=items), summary="Workspace users listed.")


@chat.function("add_workspace_user", "Grant a user/group/app access to a workspace.", action_type="write", chain_callable=True, data_model=None, event="powerbi-connector.add_workspace_user", effects=["powerbi.workspace.user_added"])
async def add_workspace_user(ctx, params: AddWorkspaceUserParams) -> ActionResult:
    """Imperal action: add_workspace_user."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.add_workspace_user(token, params.workspace_id, params.identifier,
                                     params.access_right, params.principal_type)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_ADD_USER_FAILED")
    return ActionResult.success(summary=f"Access granted to {params.identifier}.", refresh_panels=["powerbi_center"])


@chat.function("remove_workspace_user", "Revoke a user/group/app's access to a workspace.", action_type="write", chain_callable=True, data_model=None, event="powerbi-connector.remove_workspace_user", effects=["powerbi.workspace.user_removed"])
async def remove_workspace_user(ctx, params: RemoveWorkspaceUserParams) -> ActionResult:
    """Imperal action: remove_workspace_user."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.remove_workspace_user(token, params.workspace_id, params.identifier)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_REMOVE_USER_FAILED")
    return ActionResult.success(summary=f"Access revoked for {params.identifier}.", refresh_panels=["powerbi_center"])


@chat.function("list_gateways", "List on-premises data gateways visible to the service principal.", action_type="read", chain_callable=True, data_model=ListGatewaysResult, event="powerbi-connector.list_gateways")
async def list_gateways(ctx, params: ListWorkspacesParams) -> ActionResult:
    """Imperal action: list_gateways."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_gateways(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_LIST_GATEWAYS_FAILED")
    items = [GatewayItem(id=g["id"], name=g.get("name", ""), type=g.get("type", "")) for g in raw]
    return ActionResult.success(data=ListGatewaysResult(items=items), summary="Gateways listed.")


@chat.function("admin_list_workspaces", "[Organization-wide, requires Tenant.Read.All] List every workspace in the tenant.", action_type="read", chain_callable=True, data_model=ListWorkspacesResult, event="powerbi-connector.admin_list_workspaces")
async def admin_list_workspaces(ctx, params: AdminListParams) -> ActionResult:
    """Imperal action: admin_list_workspaces."""
    try:
        token, conn = await _token_for(ctx, params.connection_id)
        if not conn.get("admin_mode"):
            return ActionResult.error("This connection is not marked as admin_mode -- enable it in App settings if this service principal has Tenant.Read.All.", code="POWERBI_ADMIN_MODE_OFF")
        raw = await pc.admin_list_workspaces(token, params.top)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_ADMIN_LIST_WORKSPACES_FAILED")
    items = [WorkspaceItem(id=w["id"], name=w.get("name", ""), type=w.get("type", ""),
                            is_read_only=False, capacity_id=w.get("capacityId", "") or "") for w in raw]
    return ActionResult.success(data=ListWorkspacesResult(items=items), summary="Admin list workspaces done.")


@chat.function("admin_list_activity_events", "[Organization-wide, requires Tenant.Read.All] Read the tenant-wide activity audit log.", action_type="read", chain_callable=True, data_model=AdminActivityEventsResult, event="powerbi-connector.admin_list_activity_events")
async def admin_list_activity_events(ctx, params: AdminActivityEventsParams) -> ActionResult:
    """Imperal action: admin_list_activity_events."""
    try:
        token, conn = await _token_for(ctx, params.connection_id)
        if not conn.get("admin_mode"):
            return ActionResult.error("This connection is not marked as admin_mode -- enable it in App settings if this service principal has Tenant.Read.All.", code="POWERBI_ADMIN_MODE_OFF")
        raw = await pc.admin_list_activity_events(token, params.start_datetime, params.end_datetime)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_ADMIN_ACTIVITY_FAILED")
    items = [ActivityEventItem(activity=e.get("Activity", ""), user_id=e.get("UserId", ""),
                                creation_time=e.get("CreationTime", ""), item_name=e.get("ItemName", "") or "")
             for e in raw]
    return ActionResult.success(data=AdminActivityEventsResult(items=items), summary="Admin list activity events done.")


@chat.function("audit_instance_health", "Build one aggregated health report: workspace/dataset counts and how many dataset refreshes failed in the last 24 hours, sampled across workspaces.", action_type="read", chain_callable=True, data_model=HealthAudit, event="powerbi-connector.audit_instance_health")
async def audit_instance_health(ctx, params: AuditHealthParams) -> ActionResult:
    """Imperal action: audit_instance_health."""
    import datetime as _dt
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        workspaces = await pc.list_workspaces(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(str(getattr(e, "message", e)), code="POWERBI_AUDIT_FAILED")

    notes: list[str] = []
    dataset_count = 0
    failed_24h = 0
    checked = 0
    cutoff = _dt.datetime.utcnow() - _dt.timedelta(hours=24)
    for w in workspaces[:20]:
        try:
            datasets = await pc.list_datasets(token, w["id"])
        except pc.ClientFail:
            continue
        dataset_count += len(datasets)
        checked += 1
        for ds in datasets[:10]:
            if not ds.get("isRefreshable"):
                continue
            try:
                history = await pc.list_refresh_history(token, w["id"], ds["id"])
            except pc.ClientFail:
                continue
            for r in history[:3]:
                if r.get("status") == "Failed":
                    try:
                        started = _dt.datetime.fromisoformat(r["startTime"].replace("Z", "+00:00")).replace(tzinfo=None)
                        if started > cutoff:
                            failed_24h += 1
                    except Exception:
                        pass
    if failed_24h:
        notes.append(f"{failed_24h} dataset refresh(es) failed in the last 24 hours.")
    if not workspaces:
        notes.append("No workspaces visible -- add this service principal as a Member to at least one workspace.")

    return ActionResult.success(data=HealthAudit(
        workspace_count=len(workspaces), dataset_count=dataset_count,
        failed_refreshes_24h=failed_24h, workspaces_checked=checked, notes=notes,
    ), summary="Instance health audit ready.")
