import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { Stat } from "../components/Stat";
import { usePipeline } from "../hooks/usePipelineContext";

export function OpportunityAttribution() {
  const { opportunity } = usePipeline();

  const pathA = opportunity?.path_a_already_engaged ?? [];
  const pathB = opportunity?.path_b_not_yet_engaged ?? [];
  const bands = opportunity?.by_band ?? {};

  return (
    <div className="page">
      <Link to="/" className="back-link">Dashboard</Link>
      <div className="page-header">
        <h1>Opportunity Attribution</h1>
        <p className="subtle">Actionable split by funnel engagement status.</p>
      </div>

      {/* Stats */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <Stat label="Path A (Engaged)" value={opportunity?.counts?.path_a ?? 0} />
        <Stat label="Path B (Not Engaged)" value={opportunity?.counts?.path_b ?? 0} />
        <Stat label="Total Resolved" value={opportunity?.counts?.total ?? 0} />
      </div>

      {/* Influence Bands */}
      {Object.keys(bands).length > 0 && (
        <Card title="Influence Bands" accent="amber">
          <div className="band-list">
            {Object.entries(bands).map(([band, count]) => (
              <div key={band} className="band-item">
                <span className={`band-pill band-${band.toLowerCase().replace(/\s+/g, "-")}`}>{band}</span>
                <span className="mono">{count}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Path A */}
      <Card title="Path A -- Already Engaged in Funnel" accent="pink">
        {pathA.length === 0 ? (
          <p className="empty">No Path A accounts yet.</p>
        ) : (
          <div className="table-scroll-wrap" style={{ maxHeight: 500 }}>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>Account</th>
                  <th>Opportunity</th>
                  <th>Influence Band</th>
                  <th>Score</th>
                  <th>Progression</th>
                  <th>Next Action</th>
                  <th>Gemini Summary</th>
                </tr>
              </thead>
              <tbody>
                {pathA.map((row) => (
                  <tr key={`a-${row.opportunity_id}`}>
                    <td>{row.company_name}</td>
                    <td>{row.opportunity_name}</td>
                    <td>
                      <span className={`band-pill band-${row.influence_band.toLowerCase().replace(/\s+/g, "-")}`}>
                        {row.influence_band}
                      </span>
                    </td>
                    <td className="mono">{row.influence_score.toFixed(2)}</td>
                    <td>{row.commercial_progression_flag ?? "-"}</td>
                    <td>{row.recommended_next_action ?? "-"}</td>
                    <td className="summary-cell">
                      {row.gemini_summary ? (
                        <details>
                          <summary>View</summary>
                          <p>{row.gemini_summary}</p>
                        </details>
                      ) : (
                        "-"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Path B */}
      <Card title="Path B -- Not Yet Engaged in Funnel" accent="orange">
        {pathB.length === 0 ? (
          <p className="empty">No Path B accounts yet.</p>
        ) : (
          <div className="table-scroll-wrap" style={{ maxHeight: 500 }}>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>Account</th>
                  <th>Opportunity</th>
                  <th>Influence Band</th>
                  <th>Score</th>
                  <th>Priority</th>
                  <th>Next Action</th>
                  <th>Gemini Summary</th>
                </tr>
              </thead>
              <tbody>
                {pathB.map((row) => (
                  <tr key={`b-${row.opportunity_id}`}>
                    <td>{row.company_name}</td>
                    <td>{row.opportunity_name}</td>
                    <td>
                      <span className={`band-pill band-${row.influence_band.toLowerCase().replace(/\s+/g, "-")}`}>
                        {row.influence_band}
                      </span>
                    </td>
                    <td className="mono">{row.influence_score.toFixed(2)}</td>
                    <td>{row.action_priority ?? "-"}</td>
                    <td>{row.recommended_next_action ?? "-"}</td>
                    <td className="summary-cell">
                      {row.gemini_summary ? (
                        <details>
                          <summary>View</summary>
                          <p>{row.gemini_summary}</p>
                        </details>
                      ) : (
                        "-"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
