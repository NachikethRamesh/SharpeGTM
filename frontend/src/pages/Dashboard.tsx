import { useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { PipelineProgress } from "../components/PipelineProgress";
import { Stat } from "../components/Stat";
import { usePipeline } from "../hooks/usePipelineContext";

const DEFAULT_POST_URL =
  "https://www.linkedin.com/posts/catalyst-analytics_sim_post_003";

export function Dashboard() {
  const {
    pipelineRunning,
    pipelineStages,
    ingestion,
    identity,
    intent,
    opportunity,
    exaResults,
    runFullPipeline,
    resetData,
  } = usePipeline();

  const [postUrl, setPostUrl] = useState(DEFAULT_POST_URL);

  return (
    <div className="dashboard">
      {/* URL Input + Run */}
      <Card title="Run Smart Attribution" accent="cyan">
        <label className="field-label">Drop your LinkedIn post URL below:</label>
        <input
          className="text-input"
          value={postUrl}
          onChange={(e) => setPostUrl(e.target.value)}
          placeholder="https://www.linkedin.com/posts/..."
        />
        <button
          className="primary-btn run-pipeline-btn-lg"
          disabled={pipelineRunning || !postUrl.trim()}
          onClick={() => runFullPipeline(postUrl)}
        >
          {pipelineRunning ? "Running..." : "Run Smart Attribution"}
        </button>
      </Card>

      {/* Pipeline Progress */}
      <PipelineProgress stages={pipelineStages} />

      {/* Summary Cards Grid */}
      <div className="summary-cards-grid">
        {/* Ingestion */}
        <Link to="/ingestion" className="summary-card-link">
          <Card title="1. Ingestion" accent="violet">
            {ingestion?.post ? (
              <>
                <p className="meta-line" style={{ marginTop: 0 }}>
                  <strong>{ingestion.post.author_name}</strong> &middot; {ingestion.post.topic}
                </p>
                <div className="stats-grid compact">
                  <Stat label="Impressions" value={ingestion.event_counts.post_impression ?? 0} />
                  <Stat label="Likes" value={ingestion.event_counts.post_like ?? 0} />
                  <Stat label="Comments" value={ingestion.event_counts.post_comment ?? 0} />
                  <Stat label="Reposts" value={ingestion.event_counts.post_repost ?? 0} />
                </div>
              </>
            ) : (
              <p className="empty">No ingestion data yet.</p>
            )}
          </Card>
        </Link>

        <Link to="/identity-resolution" className="summary-card-link">
          <Card title="2. Identity Resolution" accent="teal">
            <div className="stats-grid compact">
              <Stat
                label="Matched"
                value={(identity?.counts.contact_matches ?? 0) + (identity?.counts.account_only_matches ?? 0)}
              />
              <Stat label="Unresolved" value={identity?.counts.unresolved ?? 0} />
              <Stat label="CRM Accounts" value={identity?.counts.total_accounts_in_crm ?? 0} />
              <Stat label="New Added" value={identity?.counts.total_new_accounts_added_to_crm ?? 0} />
            </div>
          </Card>
        </Link>

        <Link to="/account-enrichment" className="summary-card-link">
          <Card title="3. Account Enrichment" accent="indigo">
            <div className="stats-grid compact">
              <Stat label="Results" value={exaResults?.count ?? 0} />
              <Stat label="Total" value={exaResults?.total_count ?? 0} />
            </div>
          </Card>
        </Link>

        <Link to="/intent-scoring" className="summary-card-link">
          <Card title="4. Intent Scoring" accent="green">
            <div className="stats-grid compact">
              <Stat
                label="Top Account"
                value={intent?.top_accounts?.[0]?.company_name ?? "-"}
              />
              <Stat
                label="Top Score"
                value={intent?.top_accounts?.[0]?.score?.toFixed(2) ?? "-"}
              />
              <Stat label="Accounts Scored" value={intent?.top_accounts?.length ?? 0} />
              <Stat
                label="Strong Signals"
                value={intent?.top_accounts?.reduce((s, a) => s + a.strong_signal_count, 0) ?? 0}
              />
            </div>
          </Card>
        </Link>

        <Link to="/opportunity-attribution" className="summary-card-link">
          <Card title="5. Opportunity Attribution" accent="pink">
            <div className="stats-grid compact">
              <Stat label="Path A (Engaged)" value={opportunity?.counts?.path_a ?? 0} />
              <Stat label="Path B (Not Engaged)" value={opportunity?.counts?.path_b ?? 0} />
              <Stat label="Total" value={opportunity?.counts?.total ?? 0} />
            </div>
          </Card>
        </Link>
      </div>

      {/* Reset */}
      <div className="dashboard-footer">
        <button className="stage-btn reset-btn" disabled={pipelineRunning} onClick={resetData}>
          Reset All Data
        </button>
      </div>
    </div>
  );
}
