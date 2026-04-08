import { useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { Modal } from "../components/Modal";
import { usePipeline } from "../hooks/usePipelineContext";
import type { IntentSummaryResponse } from "../types";

type AccountRow = IntentSummaryResponse["top_accounts"][number];

export function IntentScoring() {
  const { intent } = usePipeline();
  const [modalAccount, setModalAccount] = useState<AccountRow | null>(null);

  const accounts = intent?.top_accounts ?? [];

  return (
    <div className="page">
      <Link to="/" className="back-link">Dashboard</Link>
      <div className="page-header">
        <h1>Intent Scoring</h1>
        <p className="subtle">
          Resolved account engagement intent scores ({intent?.window ?? "rolling_30d"}).
        </p>
      </div>

      <Card title="Top Accounts by Intent Score" accent="green">
        {accounts.length === 0 ? (
          <p className="empty">No intent scores yet. Run the pipeline first.</p>
        ) : (
          <div className="table-scroll-wrap" style={{ maxHeight: 600 }}>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Account</th>
                  <th>Score</th>
                  <th>Confidence</th>
                  <th>Strong Signals</th>
                  <th>Website</th>
                  <th>Events</th>
                  <th>Stakeholders</th>
                  <th>AI Analysis</th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((row, i) => (
                  <tr key={row.account_id}>
                    <td>{i + 1}</td>
                    <td>{row.company_name}</td>
                    <td className="mono">{row.score.toFixed(2)}</td>
                    <td>{(row.confidence * 100).toFixed(0)}%</td>
                    <td>{row.strong_signal_count}</td>
                    <td>{row.website_signal_count}</td>
                    <td>{row.contributing_event_count}</td>
                    <td>{row.unique_stakeholder_count}</td>
                    <td>
                      {(row.comment_analysis_count ?? 0) > 0 ? (
                        <button
                          className="stage-btn compact-btn"
                          onClick={() => setModalAccount(row)}
                        >
                          View ({row.comment_analysis_count})
                        </button>
                      ) : (
                        <span className="subtle">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {modalAccount && (
        <Modal
          title={`Gemini Comment Analysis: ${modalAccount.company_name} (${modalAccount.comment_analysis_count ?? 0})`}
          onClose={() => setModalAccount(null)}
          accent="green"
        >
          {(modalAccount.comment_analyses ?? []).map((comment) => (
            <details key={comment.social_event_id} className="comment-item">
              <summary>
                #{comment.social_event_id} | {new Date(comment.event_timestamp).toLocaleString()} |
                Sentiment: {comment.sentiment} | Intent: {comment.intent} ({comment.confidence.toFixed(2)})
              </summary>
              <div className="comment-content">
                <p>
                  <strong>Original comment:</strong> {comment.comment_text || "-"}
                </p>
                <p>
                  <strong>Gemini summary:</strong> {comment.summary || "-"}
                </p>
              </div>
            </details>
          ))}
        </Modal>
      )}
    </div>
  );
}
