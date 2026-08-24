"""Chat tool handlers for Power BI Connector.

Connection storage follows the Power Automate Connector precedent: one
secret holding a JSON array of connection records.
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from imperal_sdk import ActionResult

from app import ext
import powerbi_client as pc
from schemas import (
    ConnectPowerBIParams, DisconnectPowerBIParams, ConnectionInfo, ListConnectionsResult,
    ListWorkspacesParams, WorkspaceItem, ListWorkspacesResult,
    WorkspaceScopedParams, ReportItem, ListReportsResult,
    DashboardItem, ListDashboardsResult, DatasetItem, ListDatasetsResult,
    DataflowItem, ListDataflowsResult,
    DatasetScopedParams, TriggerRefreshParams, RefreshHistoryItem, ListRefreshHistoryResult,
    RefreshScheduleResult, UpdateRefreshScheduleParams,
    GenerateEmbedTokenParams, EmbedTokenResult,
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


@ext.tool()
async def connect_powerbi(ctx, params: ConnectPowerBIParams) -> ActionResult:
    """Connect a Power BI tenant via Azure AD Service Principal, after
    validating the credentials actually work (fetches a real token and lists
    workspaces)."""
    try:
        token = await pc.get_access_token(params.tenant_id, params.client_id, params.client_secret)
        workspaces = await pc.list_workspaces(token)
    except pc.ClientFail as e:
        return ActionResult.error(error=f"Could not connect: {e.message}", retryable=e.retryable)

    connections = await _load_connections(ctx)
    conn_id = str(uuid.uuid4())
    connections.append({
        "id": conn_id,
        "label": params.label or params.tenant_id,
        "tenant_id": params.tenant_id,
        "client_id": params.client_id,
        "client_secret": params.client_secret,
        "admin_mode": params.admin_mode,
    })
    await _save_connections(ctx, connections)
    return ActionResult.success(
        data={"connection_id": conn_id, "workspace_count": len(workspaces)},
        summary=f"Connected to Power BI -- found {len(workspaces)} workspace(s) visible to this service principal.",
        refresh_panels=["powerbi_connect", "powerbi_center", "powerbi_settings"],
    )


@ext.tool()
async def disconnect_powerbi(ctx, params: DisconnectPowerBIParams) -> ActionResult:
    """Disconnect a Power BI service principal: deletes only the saved
    credentials. Nothing in Power BI itself is changed."""
    connections = await _load_connections(ctx)
    remaining = [c for c in connections if c.get("id") != params.connection_id]
    if len(remaining) == len(connections):
        return ActionResult.error(error="Connection not found.")
    await _save_connections(ctx, remaining)
    return ActionResult.success(
        summary="Disconnected -- the service principal credentials were deleted from Imperal.",
        refresh_panels=["powerbi_connect", "powerbi_center", "powerbi_settings"],
    )


@ext.tool()
async def list_connections(ctx) -> ActionResult:
    """List the connected Power BI service principals."""
    connections = await _load_connections(ctx)
    items = [ConnectionInfo(id=c["id"], label=c.get("label", ""), tenant_id=c["tenant_id"],
                             client_id=c["client_id"], admin_mode=c.get("admin_mode", False))
             for c in connections]
    return ActionResult.success(data=ListConnectionsResult(items=items))


@ext.tool()
async def list_workspaces(ctx, params: ListWorkspacesParams) -> ActionResult:
    """List Power BI workspaces visible to the connected service principal."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_workspaces(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [WorkspaceItem(id=w["id"], name=w.get("name", ""), type=w.get("type", ""),
                            is_read_only=w.get("isReadOnly", False), capacity_id=w.get("capacityId", "") or "")
             for w in raw]
    return ActionResult.success(data=ListWorkspacesResult(items=items))


@ext.tool()
async def list_reports(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """List reports in a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_reports(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [ReportItem(id=r["id"], name=r.get("name", ""), dataset_id=r.get("datasetId", "") or "",
                         web_url=r.get("webUrl", "")) for r in raw]
    return ActionResult.success(data=ListReportsResult(items=items))


@ext.tool()
async def list_dashboards(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """List dashboards in a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_dashboards(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [DashboardItem(id=d["id"], display_name=d.get("displayName", ""),
                            is_read_only=d.get("isReadOnly", False)) for d in raw]
    return ActionResult.success(data=ListDashboardsResult(items=items))


@ext.tool()
async def list_datasets(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """List datasets in a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_datasets(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [DatasetItem(id=d["id"], name=d.get("name", ""), configured_by=d.get("configuredBy", ""),
                          is_refreshable=d.get("isRefreshable", False)) for d in raw]
    return ActionResult.success(data=ListDatasetsResult(items=items))


@ext.tool()
async def list_dataflows(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """List dataflows in a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_dataflows(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [DataflowItem(object_id=d["objectId"], name=d.get("name", "")) for d in raw]
    return ActionResult.success(data=ListDataflowsResult(items=items))


@ext.tool()
async def trigger_dataflow_refresh(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """Trigger a refresh of a dataflow (pass dataflow id via workspace_id's
    sibling param -- see schema)."""
    return ActionResult.error(error="Use trigger_dataset_refresh for datasets; dataflow refresh needs a dataflow_id.")


@ext.tool()
async def trigger_dataset_refresh(ctx, params: TriggerRefreshParams) -> ActionResult:
    """Trigger an asynchronous dataset refresh."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.trigger_dataset_refresh(token, params.workspace_id, params.dataset_id, params.notify_option)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(
        summary="Dataset refresh triggered -- check refresh history for progress.",
        refresh_panels=["powerbi_center"],
    )


@ext.tool()
async def list_refresh_history(ctx, params: DatasetScopedParams) -> ActionResult:
    """List a dataset's refresh history."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_refresh_history(token, params.workspace_id, params.dataset_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [RefreshHistoryItem(request_id=r.get("requestId", ""), start_time=r.get("startTime", ""),
                                 end_time=r.get("endTime", "") or "", status=r.get("status", ""),
                                 refresh_type=r.get("refreshType", "")) for r in raw]
    return ActionResult.success(data=ListRefreshHistoryResult(items=items))


@ext.tool()
async def get_refresh_schedule(ctx, params: DatasetScopedParams) -> ActionResult:
    """Read a dataset's scheduled refresh configuration."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.get_refresh_schedule(token, params.workspace_id, params.dataset_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(data=RefreshScheduleResult(
        enabled=raw.get("enabled", False), days=raw.get("days", []) or [],
        times=raw.get("times", []) or [], local_timezone_id=raw.get("localTimeZoneId", ""),
    ))


@ext.tool()
async def update_refresh_schedule(ctx, params: UpdateRefreshScheduleParams) -> ActionResult:
    """Update a dataset's scheduled refresh (enable/disable, days, times)."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.update_refresh_schedule(token, params.workspace_id, params.dataset_id,
                                          params.enabled, params.days, params.times)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(summary="Refresh schedule updated.", refresh_panels=["powerbi_center"])


@ext.tool()
async def generate_embed_token(ctx, params: GenerateEmbedTokenParams) -> ActionResult:
    """Generate an embed token for a report (Power BI Embedded)."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.generate_embed_token(token, params.workspace_id, params.report_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(data=EmbedTokenResult(
        token=raw.get("token", ""), token_id=raw.get("tokenId", ""), expiration=raw.get("expiration", ""),
    ))


@ext.tool()
async def list_workspace_users(ctx, params: WorkspaceScopedParams) -> ActionResult:
    """List users/principals with access to a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_workspace_users(token, params.workspace_id)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [WorkspaceUserItem(identifier=u.get("identifier", ""), display_name=u.get("displayName", ""),
                                access_right=u.get("groupUserAccessRight", ""),
                                principal_type=u.get("principalType", "")) for u in raw]
    return ActionResult.success(data=ListWorkspaceUsersResult(items=items))


@ext.tool()
async def add_workspace_user(ctx, params: AddWorkspaceUserParams) -> ActionResult:
    """Grant a user/group/app access to a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.add_workspace_user(token, params.workspace_id, params.identifier,
                                     params.access_right, params.principal_type)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(summary=f"Access granted to {params.identifier}.", refresh_panels=["powerbi_center"])


@ext.tool()
async def remove_workspace_user(ctx, params: RemoveWorkspaceUserParams) -> ActionResult:
    """Revoke a user/group/app's access to a workspace."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        await pc.remove_workspace_user(token, params.workspace_id, params.identifier)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    return ActionResult.success(summary=f"Access revoked for {params.identifier}.", refresh_panels=["powerbi_center"])


@ext.tool()
async def list_gateways(ctx, params: ListWorkspacesParams) -> ActionResult:
    """List on-premises data gateways visible to the service principal."""
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        raw = await pc.list_gateways(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [GatewayItem(id=g["id"], name=g.get("name", ""), type=g.get("type", "")) for g in raw]
    return ActionResult.success(data=ListGatewaysResult(items=items))


@ext.tool()
async def admin_list_workspaces(ctx, params: AdminListParams) -> ActionResult:
    """[Organization-wide, requires Tenant.Read.All] List every workspace in the tenant."""
    try:
        token, conn = await _token_for(ctx, params.connection_id)
        if not conn.get("admin_mode"):
            return ActionResult.error(error="This connection is not marked as admin_mode -- enable it in App settings if this service principal has Tenant.Read.All.")
        raw = await pc.admin_list_workspaces(token, params.top)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [WorkspaceItem(id=w["id"], name=w.get("name", ""), type=w.get("type", ""),
                            is_read_only=False, capacity_id=w.get("capacityId", "") or "") for w in raw]
    return ActionResult.success(data=ListWorkspacesResult(items=items))


@ext.tool()
async def admin_list_activity_events(ctx, params: AdminActivityEventsParams) -> ActionResult:
    """[Organization-wide, requires Tenant.Read.All] Read the tenant-wide activity audit log."""
    try:
        token, conn = await _token_for(ctx, params.connection_id)
        if not conn.get("admin_mode"):
            return ActionResult.error(error="This connection is not marked as admin_mode -- enable it in App settings if this service principal has Tenant.Read.All.")
        raw = await pc.admin_list_activity_events(token, params.start_datetime, params.end_datetime)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))
    items = [ActivityEventItem(activity=e.get("Activity", ""), user_id=e.get("UserId", ""),
                                creation_time=e.get("CreationTime", ""), item_name=e.get("ItemName", "") or "")
             for e in raw]
    return ActionResult.success(data=AdminActivityEventsResult(items=items))


@ext.tool()
async def audit_instance_health(ctx, params: AuditHealthParams) -> ActionResult:
    """Build one aggregated health report: workspace/dataset counts and how
    many dataset refreshes failed in the last 24 hours, sampled across
    workspaces."""
    import datetime as _dt
    try:
        token, _ = await _token_for(ctx, params.connection_id)
        workspaces = await pc.list_workspaces(token)
    except (pc.ClientFail, ValueError) as e:
        return ActionResult.error(error=str(getattr(e, "message", e)))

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
    ))
