export type StageStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export interface PipelineStage {
  name: string;
  status: StageStatus;
  durationMs?: number | null;
}

function formatMs(ms: number | null | undefined): string {
  if (ms == null) return "";
  return `${(ms / 1000).toFixed(1)}s`;
}

function CircleIndicator({ status, index }: { status: StageStatus; index: number }) {
  const num = index + 1;

  if (status === "running") {
    // Blue rotating double-arrow ring
    return (
      <div className="pipeline-dot running">
        <svg className="pipeline-arrows" viewBox="0 0 44 44" width="44" height="44">
          {/* Arc 1: top-right to bottom-right */}
          <path
            d="M 22 3 A 19 19 0 0 1 41 22"
            fill="none"
            stroke="var(--accent)"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          {/* Arrow 1 */}
          <polygon
            points="38,21 42,24 42,18"
            fill="var(--accent)"
          />
          {/* Arc 2: bottom-left to top-left */}
          <path
            d="M 22 41 A 19 19 0 0 1 3 22"
            fill="none"
            stroke="var(--accent)"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          {/* Arrow 2 */}
          <polygon
            points="6,23 2,20 2,26"
            fill="var(--accent)"
          />
        </svg>
        <span className="dot-num">{num}</span>
      </div>
    );
  }

  if (status === "completed") {
    // Green stationary double-arrow ring
    return (
      <div className="pipeline-dot completed">
        <svg className="pipeline-arrows-static" viewBox="0 0 44 44" width="44" height="44">
          {/* Arc 1 */}
          <path
            d="M 22 3 A 19 19 0 0 1 41 22"
            fill="none"
            stroke="var(--green)"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <polygon
            points="38,21 42,24 42,18"
            fill="var(--green)"
          />
          {/* Arc 2 */}
          <path
            d="M 22 41 A 19 19 0 0 1 3 22"
            fill="none"
            stroke="var(--green)"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
          <polygon
            points="6,23 2,20 2,26"
            fill="var(--green)"
          />
        </svg>
        <span className="dot-num">{num}</span>
      </div>
    );
  }

  // pending / failed / skipped — grey stationary circle with number
  return (
    <div className={`pipeline-dot ${status}`}>
      {status === "failed" && <span>&#10007;</span>}
      {status === "skipped" && <span>&mdash;</span>}
      {status === "pending" && <span className="dot-num">{num}</span>}
    </div>
  );
}

export function PipelineProgress({ stages }: { stages: PipelineStage[] }) {
  return (
    <div className="pipeline-stepper">
      {stages.map((stage, i) => (
        <>
          {i > 0 && (
            <div
              key={`conn-${i}`}
              className={`pipeline-connector${stages[i - 1].status === "completed" ? " done" : ""}`}
            />
          )}
          <div key={stage.name} className="pipeline-stepper-item">
            <CircleIndicator status={stage.status} index={i} />
            <span className={`pipeline-label ${stage.status}`}>{stage.name}</span>
            {stage.durationMs != null && stage.status !== "pending" && (
              <span className="pipeline-duration">{formatMs(stage.durationMs)}</span>
            )}
          </div>
        </>
      ))}
    </div>
  );
}
