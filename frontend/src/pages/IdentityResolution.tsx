import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { DataTable, type Column } from "../components/DataTable";
import { Stat } from "../components/Stat";
import { usePipeline } from "../hooks/usePipelineContext";
import { getIdentitySummary } from "../api";
import { downloadIdentityResolutionCsv } from "../utils/csv";
import type { IdentitySummaryResponse } from "../types";

const PAGE_SIZE = 25;

export function IdentityResolution() {
  const { identity: ctxIdentity, unresolvedCandidates, exaResults } = usePipeline();

  const [identity, setIdentity] = useState<IdentitySummaryResponse | null>(ctxIdentity);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(false);

  const fetchPage = useCallback(async (newOffset: number) => {
    setLoading(true);
    try {
      const data = await getIdentitySummary(PAGE_SIZE, newOffset);
      setIdentity(data);
      setOffset(newOffset);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchPage(0);
  }, [fetchPage]);

  const totalMatched = identity?.matched_rows_total_count ?? 0;
  const totalPages = Math.ceil(totalMatched / PAGE_SIZE);
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;

  const matchedColumns: Column<Record<string, unknown>>[] = [
    { key: "account_name", header: "Account" },
    { key: "contact_name", header: "Contact", render: (r) => String(r.contact_name ?? "-") },
    { key: "engagement_type", header: "Engagement" },
    { key: "match_type", header: "Match Type" },
    {
      key: "match_confidence",
      header: "Confidence",
      render: (r) => `${(Number(r.match_confidence) * 100).toFixed(0)}%`,
    },
    {
      key: "event_timestamp",
      header: "Timestamp",
      render: (r) => new Date(String(r.event_timestamp)).toLocaleString(),
    },
    {
      key: "social_event_id",
      header: "Event ID",
      render: (r) => `#${r.social_event_id}`,
    },
  ];

  const unresolvedColumns: Column<Record<string, unknown>>[] = [
    { key: "candidate_company_name_raw", header: "Company" },
    { key: "strongest_signal_type", header: "Strongest Signal" },
    { key: "recent_signal_count", header: "Recent Signals" },
    { key: "contributing_event_count", header: "Events" },
    { key: "selection_reason", header: "Reason" },
  ];

  const exaColumns: Column<Record<string, unknown>>[] = [
    { key: "likely_company_name", header: "Company", render: (r) => String(r.likely_company_name ?? `Candidate ${r.candidate_id}`) },
    { key: "likely_domain", header: "Domain", render: (r) => String(r.likely_domain ?? "-") },
    { key: "industry", header: "Industry", render: (r) => String(r.industry ?? "-") },
    { key: "confidence_notes", header: "Notes", render: (r) => String(r.confidence_notes ?? "-") },
  ];

  return (
    <div className="page">
      <Link to="/" className="back-link">Dashboard</Link>
      <div className="page-header">
        <h1>Identity Resolution</h1>
        <p className="subtle">Deterministic contact/account matching results.</p>
      </div>

      {/* Stats */}
      <div className="stats-grid" style={{ marginBottom: 16 }}>
        <Stat
          label="Matched Accounts"
          value={(identity?.counts.contact_matches ?? 0) + (identity?.counts.account_only_matches ?? 0)}
        />
        <Stat label="Unresolved" value={identity?.counts.unresolved ?? 0} />
        <Stat label="Total Accounts in CRM" value={identity?.counts.total_accounts_in_crm ?? 0} />
        <Stat label="New Accounts Added" value={identity?.counts.total_new_accounts_added_to_crm ?? 0} />
      </div>

      {/* Matched Table */}
      <Card title="Matched Accounts" accent="teal">
        <div className="identity-table-toolbar">
          <p className="subtle inline">
            Showing {Math.min(PAGE_SIZE, identity?.matched_rows?.length ?? 0)} of {totalMatched} matched rows
            {loading && " (loading...)"}
          </p>
          <button
            className="stage-btn"
            disabled={!identity?.matched_rows?.length}
            onClick={() => downloadIdentityResolutionCsv(identity)}
          >
            Export CSV
          </button>
        </div>
        <DataTable
          columns={matchedColumns}
          data={(identity?.matched_rows ?? []) as Record<string, unknown>[]}
          keyField="social_event_id"
          emptyMessage="No matched accounts yet. Run Identity Resolution first."
          maxHeight={500}
        />
        {totalPages > 1 && (
          <div className="pagination">
            <button
              className="stage-btn compact-btn"
              disabled={currentPage <= 1}
              onClick={() => fetchPage(offset - PAGE_SIZE)}
            >
              Previous
            </button>
            <span className="pagination-info">
              Page {currentPage} of {totalPages}
            </span>
            <button
              className="stage-btn compact-btn"
              disabled={currentPage >= totalPages}
              onClick={() => fetchPage(offset + PAGE_SIZE)}
            >
              Next
            </button>
          </div>
        )}
      </Card>

      {/* Unresolved Candidates */}
      <Card title="Unresolved Candidates" accent="indigo">
        <p className="subtle inline">
          {unresolvedCandidates?.count ?? 0} candidates for Exa enrichment.
        </p>
        <DataTable
          columns={unresolvedColumns}
          data={(unresolvedCandidates?.candidates ?? []) as Record<string, unknown>[]}
          keyField="candidate_id"
          emptyMessage="No unresolved candidates."
          maxHeight={300}
        />
      </Card>

      {/* Exa Results */}
      {(exaResults?.count ?? 0) > 0 && (
        <Card title="Account Enrichment Results" accent="indigo">
          <DataTable
            columns={exaColumns}
            data={(exaResults?.results ?? []) as Record<string, unknown>[]}
            keyField="candidate_id"
            emptyMessage="No enrichment results yet."
            maxHeight={300}
          />
        </Card>
      )}
    </div>
  );
}
