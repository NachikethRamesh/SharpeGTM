import type { IdentitySummaryResponse } from "../types";

export function downloadIdentityResolutionCsv(identity: IdentitySummaryResponse | null) {
  const rows = identity?.matched_rows ?? [];
  if (rows.length === 0) return;

  const headers = [
    "social_event_id",
    "account_name",
    "contact_name",
    "engagement_type",
    "match_type",
    "match_confidence",
    "event_timestamp",
  ];

  const escapeCsv = (value: unknown) => {
    const text = value === null || value === undefined ? "" : String(value);
    const escaped = text.replace(/"/g, '""');
    return `"${escaped}"`;
  };

  const content = [
    headers.join(","),
    ...rows.map((row) =>
      headers.map((h) => escapeCsv((row as Record<string, unknown>)[h])).join(",")
    ),
  ].join("\n");

  const blob = new Blob([content], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "identity_resolution_results.csv";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
