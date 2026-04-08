import { useCallback, useEffect, useState } from "react";
import { Card } from "../components/Card";
import { getConnectionStatus, type ConnectionStatus } from "../api";
import { Logs } from "./Logs";

interface LinkedInCreds {
  organizationId: string;
  clientId: string;
  clientSecret: string;
  accessToken: string;
}

const EMPTY_CREDS: LinkedInCreds = {
  organizationId: "",
  clientId: "",
  clientSecret: "",
  accessToken: "",
};

type SettingsTab = "connections" | "credentials" | "logs";

function StatusDot({ ok }: { ok: boolean }) {
  return (
    <span
      className={`conn-dot ${ok ? "conn-dot-ok" : "conn-dot-off"}`}
      aria-label={ok ? "Connected" : "Not configured"}
    />
  );
}

function ConnDetailRow({ label, ok, value }: { label: string; ok?: boolean; value?: string }) {
  return (
    <div className="conn-detail-row">
      <span className="conn-detail-label">{label}</span>
      {value != null ? (
        <span className="conn-detail-value">{value}</span>
      ) : (
        <span className={`conn-detail-status ${ok ? "conn-detail-ok" : "conn-detail-off"}`}>
          {ok ? "Configured" : "Missing"}
        </span>
      )}
    </div>
  );
}

export function Settings() {
  const [creds, setCreds] = useState<LinkedInCreds>(EMPTY_CREDS);
  const [showSecrets, setShowSecrets] = useState(false);
  const [tab, setTab] = useState<SettingsTab>("connections");
  const [connStatus, setConnStatus] = useState<ConnectionStatus | null>(null);
  const [connLoading, setConnLoading] = useState(false);
  const [connError, setConnError] = useState<string | null>(null);

  const fetchStatus = useCallback(async () => {
    setConnLoading(true);
    setConnError(null);
    try {
      const data = await getConnectionStatus();
      setConnStatus(data);
    } catch (err) {
      setConnError(String(err));
    } finally {
      setConnLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  function updateField(field: keyof LinkedInCreds, value: string) {
    setCreds((prev) => ({ ...prev, [field]: value }));
  }

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Settings</h1>
          <p className="subtle">Manage integrations, credentials, and pipeline logs.</p>
        </div>
      </div>

      <div className="settings-tabs">
        <button
          className={`settings-tab${tab === "connections" ? " active" : ""}`}
          onClick={() => setTab("connections")}
        >
          Connection Status
        </button>
        <button
          className={`settings-tab${tab === "credentials" ? " active" : ""}`}
          onClick={() => setTab("credentials")}
        >
          Credentials
        </button>
        <button
          className={`settings-tab${tab === "logs" ? " active" : ""}`}
          onClick={() => setTab("logs")}
        >
          Pipeline Logs
        </button>
      </div>

      {tab === "connections" && (
        <>
          {connLoading && !connStatus && <p className="empty">Loading status...</p>}
          {connError && <p className="error-text" style={{ fontSize: "0.82rem" }}>Failed to load: {connError}</p>}

          {connStatus && (
            <div className="conn-cards">
              {/* LinkedIn */}
              <Card title="LinkedIn API" accent="cyan">
                <div className="conn-card-header">
                  <StatusDot ok={connStatus.linkedin.configured} />
                  <span className={`conn-badge ${connStatus.linkedin.configured ? "conn-badge-ok" : "conn-badge-off"}`}>
                    {connStatus.linkedin.configured ? "Connected" : "Not configured"}
                  </span>
                </div>
                <div className="conn-card-details">
                  <ConnDetailRow label="Organization ID" ok={connStatus.linkedin.has_org_id} />
                  <ConnDetailRow label="Access Token" ok={connStatus.linkedin.has_access_token} />
                  <ConnDetailRow label="OAuth Client Credentials" ok={connStatus.linkedin.has_client_credentials} />
                </div>
              </Card>

              {/* CRM */}
              <Card title="CRM" accent="teal">
                <div className="conn-card-header">
                  <StatusDot ok={connStatus.crm.configured} />
                  <span className={`conn-badge ${connStatus.crm.configured ? "conn-badge-ok" : "conn-badge-off"}`}>
                    {connStatus.crm.configured ? "Connected" : "Not configured"}
                  </span>
                </div>
                <div className="conn-card-details">
                  <ConnDetailRow label="Source" value={connStatus.crm.provider} />
                  <ConnDetailRow label="Database" ok={connStatus.database.configured} />
                </div>
              </Card>

              {/* LLM */}
              <Card title="LLM (Sharpe)" accent="violet">
                <div className="conn-card-header">
                  <StatusDot ok={connStatus.llm.configured} />
                  <span className={`conn-badge ${connStatus.llm.configured ? "conn-badge-ok" : "conn-badge-off"}`}>
                    {connStatus.llm.configured ? "Connected" : "Not configured"}
                  </span>
                </div>
                <div className="conn-card-details">
                  <ConnDetailRow label="Provider" value={connStatus.llm.provider} />
                  <ConnDetailRow label="Model" value={connStatus.llm.model} />
                  <ConnDetailRow label="API Key" ok={connStatus.llm.configured} />
                </div>
              </Card>

              {/* Account Enrichment — Exa */}
              <Card title="Account Enrichment (Exa)" accent="indigo">
                <div className="conn-card-header">
                  <StatusDot ok={connStatus.exa.configured} />
                  <span className={`conn-badge ${connStatus.exa.configured ? "conn-badge-ok" : "conn-badge-off"}`}>
                    {connStatus.exa.configured ? "Connected" : "Not configured"}
                  </span>
                </div>
                <div className="conn-card-details">
                  <ConnDetailRow label="API Key" ok={connStatus.exa.configured} />
                  <ConnDetailRow label="Endpoint URL" ok={connStatus.exa.has_endpoint} />
                </div>
              </Card>

              {/* Account Enrichment — Parallel */}
              <Card title="Account Enrichment (Parallel)" accent="indigo">
                <div className="conn-card-header">
                  <StatusDot ok={connStatus.parallel?.configured ?? false} />
                  <span className={`conn-badge ${connStatus.parallel?.configured ? "conn-badge-ok" : "conn-badge-off"}`}>
                    {connStatus.parallel?.configured ? "Connected" : "Not configured"}
                  </span>
                </div>
                <div className="conn-card-details">
                  <ConnDetailRow label="API Key" ok={connStatus.parallel?.configured ?? false} />
                  <ConnDetailRow label="Endpoint URL" ok={connStatus.parallel?.has_endpoint ?? false} />
                </div>
              </Card>
            </div>
          )}

          <div>
            <button className="stage-btn compact-btn" onClick={fetchStatus} disabled={connLoading}>
              {connLoading ? "Checking..." : "Refresh Status"}
            </button>
          </div>
        </>
      )}

      {tab === "credentials" && (
        <Card title="LinkedIn API Credentials" accent="cyan">
          <p className="subtle" style={{ margin: "0 0 20px" }}>
            Provide your LinkedIn Marketing API credentials. These are used to fetch
            organization post analytics.
          </p>

          <div className="settings-form">
            <div className="settings-field">
              <label htmlFor="li-org-id">Organization ID</label>
              <input
                id="li-org-id"
                className="text-input"
                type="text"
                placeholder="e.g. 12345678"
                value={creds.organizationId}
                onChange={(e) => updateField("organizationId", e.target.value)}
              />
              <span className="settings-hint">Your LinkedIn Company Page numeric ID</span>
            </div>

            <div className="settings-field">
              <label htmlFor="li-client-id">Client ID</label>
              <input
                id="li-client-id"
                className="text-input"
                type="text"
                placeholder="e.g. 86abc12xyz"
                value={creds.clientId}
                onChange={(e) => updateField("clientId", e.target.value)}
              />
              <span className="settings-hint">OAuth 2.0 Client ID from your LinkedIn Developer App</span>
            </div>

            <div className="settings-field">
              <label htmlFor="li-client-secret">Client Secret</label>
              <input
                id="li-client-secret"
                className="text-input"
                type={showSecrets ? "text" : "password"}
                placeholder="WPL_AP1.xxxxx"
                value={creds.clientSecret}
                onChange={(e) => updateField("clientSecret", e.target.value)}
              />
              <span className="settings-hint">OAuth 2.0 Client Secret</span>
            </div>

            <div className="settings-field">
              <label htmlFor="li-access-token">Access Token</label>
              <input
                id="li-access-token"
                className="text-input"
                type={showSecrets ? "text" : "password"}
                placeholder="AQV..."
                value={creds.accessToken}
                onChange={(e) => updateField("accessToken", e.target.value)}
              />
              <span className="settings-hint">OAuth 2.0 Access Token (bearer token for API calls)</span>
            </div>
          </div>

          <div className="settings-actions">
            <label className="settings-toggle">
              <input
                type="checkbox"
                checked={showSecrets}
                onChange={(e) => setShowSecrets(e.target.checked)}
              />
              Show secrets
            </label>
          </div>
        </Card>
      )}

      {tab === "logs" && <Logs />}
    </div>
  );
}
