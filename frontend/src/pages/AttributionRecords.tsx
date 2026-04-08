import { useCallback, useEffect, useState } from "react";
import { Card } from "../components/Card";
import { getLocalRuns, getLocalRunDetail, type LocalRun } from "../api";

type RunDetail = Record<string, unknown>;

export function AttributionRecords() {
  const [runs, setRuns] = useState<LocalRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<string>("ingestion");

  const fetchRuns = useCallback(async () => {
    try {
      const data = await getLocalRuns();
      setRuns(data);
    } catch {
      /* ignore */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchRuns();
  }, [fetchRuns]);

  async function openDetail(runId: number) {
    setSelectedRunId(runId);
    setDetailLoading(true);
    setActiveTab("ingestion");
    try {
      const d = await getLocalRunDetail(runId);
      setDetail(d);
    } catch {
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  }

  function closeDetail() {
    setSelectedRunId(null);
    setDetail(null);
  }

  const statusClass = (s: string) =>
    s === "completed" ? "pill-green" : s === "running" ? "pill-blue" : "pill-gray";

  const TABS = ["ingestion", "identity", "exa", "intent", "attribution"] as const;

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Attribution Records</h1>
          <p className="subtle">Historical pipeline runs persisted locally across sessions.</p>
        </div>
      </div>

      {selectedRunId !== null ? (
        <div className="ar-detail">
          <button className="primary-btn back-link" onClick={closeDetail}>
            Back to Runs
          </button>

          {detailLoading ? (
            <Card title="Loading..." accent="violet">
              <p style={{ margin: 0, color: "var(--text-2)" }}>Fetching run detail...</p>
            </Card>
          ) : detail ? (
            <>
              <RunHeader run={detail.run as Record<string, unknown>} />

              <div className="ar-tabs">
                {TABS.map((tab) => (
                  <button
                    key={tab}
                    className={`ar-tab${activeTab === tab ? " ar-tab-active" : ""}`}
                    onClick={() => setActiveTab(tab)}
                  >
                    {tab === "exa" ? "Account Enrichment" : tab.charAt(0).toUpperCase() + tab.slice(1)}
                  </button>
                ))}
              </div>

              <div className="ar-tab-content">
                {activeTab === "ingestion" && <IngestionTab data={detail.ingestion as Record<string, unknown> | null} />}
                {activeTab === "identity" && <IdentityTab rows={detail.identity as Record<string, unknown>[]} />}
                {activeTab === "exa" && <ExaTab rows={detail.exa as Record<string, unknown>[]} />}
                {activeTab === "intent" && <IntentTab rows={detail.intent as Record<string, unknown>[]} />}
                {activeTab === "attribution" && <AttributionTab rows={detail.attribution as Record<string, unknown>[]} />}
              </div>
            </>
          ) : (
            <Card title="Error" accent="red">
              <p style={{ margin: 0 }}>Could not load run detail.</p>
            </Card>
          )}
        </div>
      ) : (
        <>
          {loading ? (
            <Card title="Loading..." accent="violet">
              <p style={{ margin: 0, color: "var(--text-2)" }}>Fetching attribution records...</p>
            </Card>
          ) : runs.length === 0 ? (
            <Card title="No Records Yet" accent="cyan">
              <p style={{ margin: 0, color: "var(--text-2)" }}>
                Run the pipeline from the Dashboard to create attribution records.
              </p>
            </Card>
          ) : (
            <Card title={`${runs.length} Pipeline Run${runs.length !== 1 ? "s" : ""}`} accent="violet">
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>#</th>
                      <th>Post URL</th>
                      <th>Author</th>
                      <th>Topic</th>
                      <th>Last Run</th>
                      <th>Status</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((r) => (
                      <tr key={r.id}>
                        <td>{r.id}</td>
                        <td className="ar-url-cell" title={r.post_url}>
                          {r.post_url.length > 60 ? r.post_url.slice(0, 60) + "..." : r.post_url}
                        </td>
                        <td>{r.author_name ?? "-"}</td>
                        <td>{r.topic ?? "-"}</td>
                        <td>{new Date(r.last_run_at).toLocaleString()}</td>
                        <td>
                          <span className={`status-pill ${statusClass(r.status)}`}>{r.status}</span>
                        </td>
                        <td>
                          <button className="ar-view-btn" onClick={() => openDetail(r.id)}>
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

/* ── Sub-components ────────────────────────────────────────────────── */

function RunHeader({ run }: { run: Record<string, unknown> }) {
  if (!run) return null;
  return (
    <Card title={`Run #${run.id}`} accent="violet">
      <div className="ar-run-meta">
        <div><strong>Post URL:</strong> <span className="mono">{String(run.post_url ?? "")}</span></div>
        <div><strong>Author:</strong> {String(run.author_name ?? "-")}</div>
        <div><strong>Topic:</strong> {String(run.topic ?? "-")}</div>
        <div><strong>Status:</strong> {String(run.status ?? "-")}</div>
        <div><strong>Last Run:</strong> {run.last_run_at ? new Date(String(run.last_run_at)).toLocaleString() : "-"}</div>
        <div><strong>Created:</strong> {run.created_at ? new Date(String(run.created_at)).toLocaleString() : "-"}</div>
      </div>
    </Card>
  );
}

function IngestionTab({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <EmptyState label="No ingestion data recorded." />;
  return (
    <Card title="Ingestion" accent="cyan">
      <div className="ar-kv-grid">
        <KV label="Post URL" value={data.post_url} />
        <KV label="Author" value={data.author_name} />
        <KV label="Topic" value={data.topic} />
        <KV label="CTA URL" value={data.cta_url} />
        <KV label="Posted At" value={data.post_created_at} />
        <KV label="Impressions" value={data.impressions} />
        <KV label="Likes" value={data.likes} />
        <KV label="Comments" value={data.comments} />
        <KV label="Reposts" value={data.reposts} />
        <KV label="Link Clicks" value={data.link_clicks} />
        <KV label="Source" value={data.source_name} />
        <KV label="Import Mode" value={data.import_mode} />
      </div>
    </Card>
  );
}

function IdentityTab({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows || rows.length === 0) return <EmptyState label="No identity resolution data recorded." />;
  return (
    <Card title={`Identity Resolution (${rows.length} records)`} accent="teal">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Event ID</th>
              <th>Account</th>
              <th>Contact</th>
              <th>Type</th>
              <th>Match</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>{String(r.social_event_id ?? "")}</td>
                <td>{String(r.account_name ?? "-")}</td>
                <td>{String(r.contact_name ?? "-")}</td>
                <td>{String(r.engagement_type ?? "-")}</td>
                <td>{String(r.match_type ?? "-")}</td>
                <td>{r.match_confidence != null ? Number(r.match_confidence).toFixed(2) : "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function ExaTab({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows || rows.length === 0) return <EmptyState label="No account enrichment data recorded." />;
  return (
    <Card title={`Account Enrichment (${rows.length} records)`} accent="indigo">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Candidate</th>
              <th>Company</th>
              <th>Domain</th>
              <th>Industry</th>
              <th>Contact</th>
              <th>Title</th>
              <th>Email</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>{String(r.candidate_id ?? "")}</td>
                <td>{String(r.company_name ?? "-")}</td>
                <td>{String(r.domain ?? "-")}</td>
                <td>{String(r.industry ?? "-")}</td>
                <td>{String(r.contact_name ?? "-")}</td>
                <td>{String(r.contact_title ?? "-")}</td>
                <td>{String(r.contact_email ?? "-")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function IntentTab({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows || rows.length === 0) return <EmptyState label="No intent scoring data recorded." />;
  return (
    <Card title={`Intent Scoring (${rows.length} accounts)`} accent="orange">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Account</th>
              <th>Company</th>
              <th>Score</th>
              <th>Confidence</th>
              <th>Stakeholders</th>
              <th>Strong Signals</th>
              <th>Events</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>{String(r.account_id ?? "")}</td>
                <td>{String(r.company_name ?? "-")}</td>
                <td>{r.score != null ? Number(r.score).toFixed(1) : "-"}</td>
                <td>{r.confidence != null ? Number(r.confidence).toFixed(2) : "-"}</td>
                <td>{String(r.stakeholder_count ?? "-")}</td>
                <td>{String(r.strong_signal_count ?? "-")}</td>
                <td>{String(r.event_count ?? "-")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function AttributionTab({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows || rows.length === 0) return <EmptyState label="No attribution data recorded." />;
  return (
    <Card title={`Opportunity Attribution (${rows.length} opportunities)`} accent="violet">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Opportunity</th>
              <th>Company</th>
              <th>Band</th>
              <th>Score</th>
              <th>Confidence</th>
              <th>Path</th>
              <th>Priority</th>
              <th>Next Action</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                <td>{String(r.opportunity_name ?? r.opportunity_id ?? "")}</td>
                <td>{String(r.company_name ?? "-")}</td>
                <td>{String(r.influence_band ?? "-")}</td>
                <td>{r.influence_score != null ? Number(r.influence_score).toFixed(1) : "-"}</td>
                <td>{r.confidence != null ? Number(r.confidence).toFixed(2) : "-"}</td>
                <td>{String(r.funnel_path ?? "-")}</td>
                <td>{String(r.action_priority ?? "-")}</td>
                <td>{String(r.next_action ?? "-")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function EmptyState({ label }: { label: string }) {
  return (
    <Card title="No Data" accent="gray">
      <p style={{ margin: 0, color: "var(--text-2)", fontSize: "0.875rem" }}>{label}</p>
    </Card>
  );
}

function KV({ label, value }: { label: string; value: unknown }) {
  const display = value != null && value !== "" ? String(value) : "-";
  return (
    <div className="ar-kv">
      <span className="ar-kv-label">{label}</span>
      <span className="ar-kv-value">{display}</span>
    </div>
  );
}
