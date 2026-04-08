import { useEffect, useState } from "react";
import { Card } from "../components/Card";
import { usePipeline } from "../hooks/usePipelineContext";
import { getJobs } from "../api";
import type { RunRecord } from "../types";

function formatDuration(ms: number | null): string {
  if (ms === null) return "-";
  return `${(ms / 1000).toFixed(2)}s`;
}

function statusClass(status: string): string {
  switch (status) {
    case "success": return "status-pill status-success";
    case "failed": return "status-pill status-failed";
    case "running": return "status-pill status-running";
    default: return "status-pill status-queued";
  }
}

export function Logs() {
  const { pipelineRunning } = usePipeline();
  const [allJobs, setAllJobs] = useState<RunRecord[]>([]);
  const [filterJob, setFilterJob] = useState<string>("all");
  const [filterStatus, setFilterStatus] = useState<string>("all");
  const [expandedId, setExpandedId] = useState<string | null>(null);

  async function loadJobs() {
    try {
      const data = await getJobs(100);
      setAllJobs(data);
    } catch { /* ignore */ }
  }

  useEffect(() => {
    loadJobs();
  }, []);

  // Auto-refresh while pipeline is running
  useEffect(() => {
    if (!pipelineRunning) return;
    const interval = setInterval(loadJobs, 5000);
    return () => clearInterval(interval);
  }, [pipelineRunning]);

  const jobNames = [...new Set(allJobs.map((j) => j.job_name))];
  const statuses = [...new Set(allJobs.map((j) => j.status))];

  const filtered = allJobs.filter((j) => {
    if (filterJob !== "all" && j.job_name !== filterJob) return false;
    if (filterStatus !== "all" && j.status !== filterStatus) return false;
    return true;
  });

  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>Pipeline Run Logs</h1>
          <p className="subtle">History of all job executions.</p>
        </div>
        <button className="stage-btn compact-btn" onClick={loadJobs}>
          Refresh
        </button>
      </div>

      <Card title={`Job Runs (${filtered.length})`} accent="slate">
        <div className="filter-bar">
          <label>
            Job:
            <select value={filterJob} onChange={(e) => setFilterJob(e.target.value)}>
              <option value="all">All</option>
              {jobNames.map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </label>
          <label>
            Status:
            <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
              <option value="all">All</option>
              {statuses.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="table-scroll-wrap" style={{ maxHeight: 600 }}>
          <table className="mini-table">
            <thead>
              <tr>
                <th>Run ID</th>
                <th>Job</th>
                <th>Status</th>
                <th>Started</th>
                <th>Duration</th>
                <th>Trigger</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((run) => (
                <>
                  <tr
                    key={run.run_id}
                    className="clickable-row"
                    onClick={() => setExpandedId(expandedId === run.run_id ? null : run.run_id)}
                  >
                    <td className="mono">{run.run_id.slice(0, 8)}</td>
                    <td>{run.job_name}</td>
                    <td>
                      <span className={statusClass(run.status)}>{run.status}</span>
                    </td>
                    <td>{new Date(run.started_at).toLocaleString()}</td>
                    <td className="mono">{formatDuration(run.duration_ms)}</td>
                    <td>{run.trigger_source}</td>
                  </tr>
                  {expandedId === run.run_id && (
                    <tr key={`${run.run_id}-detail`} className="detail-row">
                      <td colSpan={6}>
                        <div className="detail-content">
                          <p><strong>Full Run ID:</strong> <span className="mono">{run.run_id}</span></p>
                          {run.error_message && (
                            <p className="error-text"><strong>Error:</strong> {run.error_message}</p>
                          )}
                          <details>
                            <summary>Input Parameters</summary>
                            <pre className="json-block">{JSON.stringify(run.input_params_json, null, 2)}</pre>
                          </details>
                          <details>
                            <summary>Output Metrics</summary>
                            <pre className="json-block">{JSON.stringify(run.output_metrics_json, null, 2)}</pre>
                          </details>
                        </div>
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length === 0 && <p className="empty">No job runs found.</p>}
      </Card>
    </div>
  );
}
