import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import {
  completeLocalRun,
  getExaUnresolvedResults,
  getHealth,
  getIdentitySummary,
  getIngestionLatest,
  getIntentSummary,
  getJobs,
  getOpportunitySummary,
  getUnresolvedCandidates,
  pollRunUntilTerminal,
  resetUiData,
  saveStageData,
  triggerExaUnresolvedResearch,
  triggerIdentityResolution,
  triggerIntentScoring,
  triggerOpportunityAttribution,
  triggerOrgUrlIngestion,
} from "../api";
import type {
  ExaUnresolvedResultsResponse,
  IdentitySummaryResponse,
  IngestionLatestResponse,
  IntentSummaryResponse,
  OpportunitySummaryResponse,
  RunRecord,
  UnresolvedCandidatesResponse,
  WritebackRunRecord,
} from "../types";
import type { PipelineStage, StageStatus } from "../components/PipelineProgress";

type Banner = { tone: "neutral" | "success" | "error"; text: string };

const INITIAL_STAGES: PipelineStage[] = [
  { name: "Ingest", status: "pending" },
  { name: "Identity Resolution", status: "pending" },
  { name: "Account Enrichment", status: "pending" },
  { name: "Intent Scoring", status: "pending" },
  { name: "Attribution", status: "pending" },
];

interface PipelineContextValue {
  health: { status: string; db: string; time_utc: string } | null;
  banner: Banner;
  setBanner: (b: Banner) => void;
  pipelineRunning: boolean;
  pipelineStages: PipelineStage[];
  ingestion: IngestionLatestResponse | null;
  identity: IdentitySummaryResponse | null;
  intent: IntentSummaryResponse | null;
  opportunity: OpportunitySummaryResponse | null;
  unresolvedCandidates: UnresolvedCandidatesResponse | null;
  exaResults: ExaUnresolvedResultsResponse | null;
  jobs: RunRecord[];
  latestWritebackRun: WritebackRunRecord | null;
  runFullPipeline: (postUrl: string) => Promise<void>;
  refreshDashboardData: () => Promise<void>;
  resetData: () => Promise<void>;
}

const PipelineContext = createContext<PipelineContextValue | null>(null);

export function usePipeline(): PipelineContextValue {
  const ctx = useContext(PipelineContext);
  if (!ctx) throw new Error("usePipeline must be used inside PipelineProvider");
  return ctx;
}

export function PipelineProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<PipelineContextValue["health"]>(null);
  const [banner, setBanner] = useState<Banner>({ tone: "neutral", text: "" });
  const [pipelineRunning, setPipelineRunning] = useState(false);
  const [pipelineStages, setPipelineStages] = useState<PipelineStage[]>(INITIAL_STAGES);

  const [ingestion, setIngestion] = useState<IngestionLatestResponse | null>(null);
  const [identity, setIdentity] = useState<IdentitySummaryResponse | null>(null);
  const [intent, setIntent] = useState<IntentSummaryResponse | null>(null);
  const [opportunity, setOpportunity] = useState<OpportunitySummaryResponse | null>(null);
  const [unresolvedCandidates, setUnresolvedCandidates] = useState<UnresolvedCandidatesResponse | null>(null);
  const [exaResults, setExaResults] = useState<ExaUnresolvedResultsResponse | null>(null);
  const [jobs, setJobs] = useState<RunRecord[]>([]);
  const [latestWritebackRun, setLatestWritebackRun] = useState<WritebackRunRecord | null>(null);

  const refreshDashboardData = useCallback(async (exaRunId?: string) => {
    const effectiveExaRunId = exaRunId;
    const results = await Promise.allSettled([
      getHealth(),
      getJobs(50),
      getIngestionLatest(),
      getIdentitySummary(100, 0),
      getIntentSummary("rolling_30d", 100),
      getOpportunitySummary(),
      getUnresolvedCandidates(20),
      getExaUnresolvedResults(100, effectiveExaRunId, 0),
    ]);

    if (results[0].status === "fulfilled") setHealth(results[0].value);
    if (results[1].status === "fulfilled") setJobs(results[1].value);
    if (results[2].status === "fulfilled") setIngestion(results[2].value);
    if (results[3].status === "fulfilled") setIdentity(results[3].value);
    if (results[4].status === "fulfilled") setIntent(results[4].value);
    if (results[5].status === "fulfilled") setOpportunity(results[5].value);
    if (results[6].status === "fulfilled") setUnresolvedCandidates(results[6].value);
    if (results[7].status === "fulfilled") setExaResults(results[7].value);
  }, []);

  useEffect(() => {
    refreshDashboardData().catch(() => {});
  }, [refreshDashboardData]);

  function updateStage(index: number, status: StageStatus, durationMs?: number | null) {
    setPipelineStages((prev) => {
      const next = [...prev];
      next[index] = { ...next[index], status, durationMs: durationMs ?? next[index].durationMs };
      return next;
    });
  }

  async function executeStage(
    stageIndex: number,
    label: string,
    trigger: () => Promise<RunRecord>,
  ): Promise<RunRecord> {
    updateStage(stageIndex, "running");
    const start = Date.now();
    try {
      const initial = await trigger();
      const final = await pollRunUntilTerminal(initial.run_id, () => {});
      const elapsed = Date.now() - start;
      if (final.status === "success") {
        updateStage(stageIndex, "completed", elapsed);
      } else {
        updateStage(stageIndex, "failed", elapsed);
        setBanner({ tone: "error", text: `${label} failed: ${final.error_message ?? "unknown error"}` });
      }
      return final;
    } catch (error) {
      updateStage(stageIndex, "failed", Date.now() - start);
      setBanner({ tone: "error", text: `${label} failed: ${String(error)}` });
      throw error;
    }
  }

  async function runFullPipeline(postUrl: string) {
    setPipelineRunning(true);
    setPipelineStages(INITIAL_STAGES.map((s) => ({ ...s, status: "pending", durationMs: null })));
    setBanner({ tone: "neutral", text: "Pipeline started..." });

    try {
      const trimmedUrl = postUrl.trim();

      // Stage 1: Ingest
      setBanner({ tone: "neutral", text: "Stage 1/5: Ingesting LinkedIn post..." });
      const ingestResult = await executeStage(0, "Ingestion", () =>
        triggerOrgUrlIngestion({ post_url: trimmedUrl, run_pipeline: false, rebuild_downstream: false, window_days: 30 })
      );
      if (ingestResult.status === "failed") return;

      // Save ingestion to local DB
      try {
        const ingestionData = await getIngestionLatest();
        setIngestion(ingestionData);
        await saveStageData(trimmedUrl, "ingestion", ingestionData, ingestionData.post?.author_name ?? undefined, ingestionData.post?.topic ?? undefined);
      } catch { /* non-critical */ }

      // Stage 2: Identity Resolution
      setBanner({ tone: "neutral", text: "Stage 2/5: Running Identity Resolution..." });
      const idResult = await executeStage(1, "Identity Resolution", () => triggerIdentityResolution(false));
      if (idResult.status === "failed") return;

      // Save identity to local DB
      try {
        const idData = await getIdentitySummary(100, 0);
        setIdentity(idData);
        await saveStageData(trimmedUrl, "identity", idData.matched_rows ?? []);
      } catch { /* non-critical */ }

      // Stage 3: Account Enrichment (conditional)
      await refreshDashboardData();
      const unresolved = await getUnresolvedCandidates(20);
      setUnresolvedCandidates(unresolved);

      if (unresolved.count > 0) {
        setBanner({ tone: "neutral", text: `Stage 3/5: Running Account Enrichment (${unresolved.count} unresolved candidates)...` });
        updateStage(2, "running");
        const exaStart = Date.now();
        try {
          const run = await triggerExaUnresolvedResearch({ limit: 10, dry_run: false, simulate_local: true });
          setLatestWritebackRun(run);
          const elapsed = Date.now() - exaStart;
          if (run.status === "success" || run.status === "partial_success") {
            updateStage(2, "completed", elapsed);
            // Save exa to local DB
            try {
              const exaData = await getExaUnresolvedResults(100, run.writeback_run_id, 0);
              setExaResults(exaData);
              await saveStageData(trimmedUrl, "exa", exaData.results ?? []);
            } catch { /* non-critical */ }
          } else {
            updateStage(2, "failed", elapsed);
            setBanner({ tone: "error", text: `Account Enrichment failed: ${run.error_message ?? "unknown error"}` });
            return;
          }
        } catch (error) {
          updateStage(2, "failed", Date.now() - exaStart);
          setBanner({ tone: "error", text: `Account Enrichment failed: ${String(error)}` });
          return;
        }
      } else {
        updateStage(2, "skipped");
        setBanner({ tone: "neutral", text: "Stage 3/5: Account Enrichment skipped (no unresolved candidates)." });
      }

      // Stage 4: Intent Scoring
      setBanner({ tone: "neutral", text: "Stage 4/5: Running Intent Scoring..." });
      const intentResult = await executeStage(3, "Intent Scoring", () => triggerIntentScoring(false));
      if (intentResult.status === "failed") return;

      // Save intent to local DB
      try {
        const intentData = await getIntentSummary("rolling_30d", 100);
        setIntent(intentData);
        await saveStageData(trimmedUrl, "intent", intentData.top_accounts ?? []);
      } catch { /* non-critical */ }

      // Stage 5: Opportunity Attribution
      setBanner({ tone: "neutral", text: "Stage 5/5: Running Opportunity Attribution..." });
      const attrResult = await executeStage(4, "Attribution", () => triggerOpportunityAttribution(false, 30));
      if (attrResult.status === "failed") return;

      // Save attribution to local DB
      try {
        const attrData = await getOpportunitySummary();
        setOpportunity(attrData);
        const allOpps = [...(attrData.path_a_already_engaged ?? []), ...(attrData.path_b_not_yet_engaged ?? [])];
        await saveStageData(trimmedUrl, "attribution", allOpps);
      } catch { /* non-critical */ }

      // Mark run as completed
      try { await completeLocalRun(trimmedUrl); } catch { /* non-critical */ }

      setBanner({ tone: "success", text: "Pipeline completed successfully." });
    } catch {
      setBanner({ tone: "error", text: "Pipeline encountered an error." });
    } finally {
      await refreshDashboardData(latestWritebackRun?.writeback_run_id);
      setPipelineRunning(false);
    }
  }

  async function resetData() {
    setPipelineRunning(true);
    setBanner({ tone: "neutral", text: "Resetting data..." });
    try {
      await resetUiData();
      setLatestWritebackRun(null);
      setPipelineStages(INITIAL_STAGES.map((s) => ({ ...s, status: "pending", durationMs: null })));
      await refreshDashboardData();
      setBanner({ tone: "success", text: "Reset complete. All pipeline data cleared." });
    } catch (error) {
      setBanner({ tone: "error", text: `Reset failed: ${String(error)}` });
    } finally {
      setPipelineRunning(false);
    }
  }

  return (
    <PipelineContext.Provider
      value={{
        health,
        banner,
        setBanner,
        pipelineRunning,
        pipelineStages,
        ingestion,
        identity,
        intent,
        opportunity,
        unresolvedCandidates,
        exaResults,
        jobs,
        latestWritebackRun,
        runFullPipeline,
        refreshDashboardData,
        resetData,
      }}
    >
      {children}
    </PipelineContext.Provider>
  );
}
