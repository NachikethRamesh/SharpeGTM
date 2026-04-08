import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { Stat } from "../components/Stat";
import { usePipeline } from "../hooks/usePipelineContext";

interface CrmEnrichment {
  company_name?: string;
  domain?: string;
  contact_full_name?: string;
  contact_title?: string;
  contact_email?: string;
  contact_linkedin_url?: string;
  additional_contacts?: Array<{
    contact_full_name?: string;
    contact_title?: string;
    contact_email?: string;
    contact_linkedin_url?: string;
  }>;
}

interface ExaRow {
  candidate_id: number;
  enrichment_type: string;
  likely_company_name: string | null;
  likely_domain: string | null;
  industry: string | null;
  confidence_notes: string | null;
  normalized_data_json: Record<string, unknown>;
  source_run_id: string | null;
  notes: string | null;
  received_at: string;
}

function getCrmEnrichment(row: ExaRow): CrmEnrichment {
  return (row.normalized_data_json?.crm_enrichment as CrmEnrichment) ?? {};
}

function getAllContacts(row: ExaRow): Array<{ name: string; title: string; email: string; linkedin: string }> {
  const crm = getCrmEnrichment(row);
  const contacts: Array<{ name: string; title: string; email: string; linkedin: string }> = [];

  if (crm.contact_full_name || crm.contact_email) {
    contacts.push({
      name: crm.contact_full_name ?? "-",
      title: crm.contact_title ?? "-",
      email: crm.contact_email ?? "-",
      linkedin: crm.contact_linkedin_url ?? "-",
    });
  }

  for (const c of crm.additional_contacts ?? []) {
    contacts.push({
      name: c.contact_full_name ?? "-",
      title: c.contact_title ?? "-",
      email: c.contact_email ?? "-",
      linkedin: c.contact_linkedin_url ?? "-",
    });
  }

  return contacts;
}

export function ExaResearch() {
  const { unresolvedCandidates, exaResults } = usePipeline();

  const results = (exaResults?.results ?? []) as ExaRow[];
  const unresolvedCount = unresolvedCandidates?.count ?? 0;
  const enrichedCount = results.length;
  const totalContacts = results.reduce((sum, r) => sum + getAllContacts(r).length, 0);

  return (
    <div className="page">
      <Link to="/" className="back-link">Dashboard</Link>
      <div className="page-header">
        <div>
          <h1>Account Enrichment</h1>
          <p className="subtle">
            Account enrichment for unresolved engagement candidates — company details, work emails, and contact info.
          </p>
        </div>
      </div>

      <div className="stats-grid" style={{ marginBottom: 8 }}>
        <Stat label="Unresolved Candidates" value={unresolvedCount} />
        <Stat label="Enriched Companies" value={enrichedCount} />
        <Stat label="Contacts Found" value={totalContacts} />
        <Stat label="Total Results" value={exaResults?.total_count ?? 0} />
      </div>

      {/* Unresolved Candidates */}
      <Card title="Unresolved Candidates" accent="indigo">
        <p className="subtle" style={{ margin: "0 0 12px" }}>
          People who engaged with your content but couldn't be matched to a CRM account.
        </p>
        {unresolvedCount === 0 ? (
          <p className="empty">No unresolved candidates. Run Identity Resolution first.</p>
        ) : (
          <div className="table-scroll-wrap" style={{ maxHeight: 360 }}>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Company (Raw)</th>
                  <th>Strongest Signal</th>
                  <th>Recent Signals</th>
                  <th>Events</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {(unresolvedCandidates?.candidates ?? []).map((c) => (
                  <tr key={c.candidate_id}>
                    <td className="mono">{c.candidate_id}</td>
                    <td>{c.candidate_company_name_raw}</td>
                    <td>{c.strongest_signal_type ?? "-"}</td>
                    <td className="mono">{c.recent_signal_count}</td>
                    <td className="mono">{c.contributing_event_count}</td>
                    <td>{c.selection_reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Account Enrichment Results */}
      <Card title="Account Enrichment Results" accent="cyan">
        <p className="subtle" style={{ margin: "0 0 12px" }}>
          Company and contact details discovered through account enrichment research.
        </p>
        {results.length === 0 ? (
          <p className="empty">No enrichment results yet. Run the pipeline to trigger research on unresolved candidates.</p>
        ) : (
          <div className="table-scroll-wrap" style={{ maxHeight: 500 }}>
            <table className="mini-table">
              <thead>
                <tr>
                  <th>Company</th>
                  <th>Domain</th>
                  <th>Industry</th>
                  <th>Contact Name</th>
                  <th>Title</th>
                  <th>Work Email</th>
                  <th>LinkedIn</th>
                  <th>Confidence</th>
                </tr>
              </thead>
              <tbody>
                {results.map((row) => {
                  const contacts = getAllContacts(row);
                  if (contacts.length === 0) {
                    return (
                      <tr key={row.candidate_id}>
                        <td>{row.likely_company_name ?? "-"}</td>
                        <td className="mono">{row.likely_domain ?? "-"}</td>
                        <td>{row.industry ?? "-"}</td>
                        <td colSpan={3} className="empty">No contacts found</td>
                        <td></td>
                        <td>{row.confidence_notes ?? "-"}</td>
                      </tr>
                    );
                  }
                  return contacts.map((contact, ci) => (
                    <tr key={`${row.candidate_id}-${ci}`}>
                      {ci === 0 ? (
                        <>
                          <td rowSpan={contacts.length}>{row.likely_company_name ?? "-"}</td>
                          <td rowSpan={contacts.length} className="mono">{row.likely_domain ?? "-"}</td>
                          <td rowSpan={contacts.length}>{row.industry ?? "-"}</td>
                        </>
                      ) : null}
                      <td>{contact.name}</td>
                      <td>{contact.title}</td>
                      <td className="mono">{contact.email}</td>
                      <td className="exa-linkedin-cell">
                        {contact.linkedin !== "-" ? (
                          <a href={contact.linkedin} target="_blank" rel="noopener noreferrer">
                            Profile
                          </a>
                        ) : (
                          "-"
                        )}
                      </td>
                      {ci === 0 ? (
                        <td rowSpan={contacts.length} className="exa-confidence">{row.confidence_notes ?? "-"}</td>
                      ) : null}
                    </tr>
                  ));
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Company Details (expandable) */}
      {results.length > 0 && (
        <Card title="Detailed Company Profiles" accent="teal">
          <div className="exa-profiles">
            {results.map((row) => {
              const data = row.normalized_data_json;
              const initiatives = (data.recent_initiatives as string[]) ?? [];
              const hiring = data.hiring_or_growth_signals as string | undefined;
              const desc = data.company_description as string | undefined;

              return (
                <details key={row.candidate_id} className="exa-profile">
                  <summary>
                    <strong>{row.likely_company_name ?? `Candidate ${row.candidate_id}`}</strong>
                    <span className="exa-profile-domain">{row.likely_domain}</span>
                    <span className="exa-profile-industry">{row.industry}</span>
                  </summary>
                  <div className="exa-profile-body">
                    {desc && <p>{desc}</p>}
                    {hiring && (
                      <p><strong>Growth Signals:</strong> {hiring}</p>
                    )}
                    {initiatives.length > 0 && (
                      <div>
                        <strong>Recent Initiatives:</strong>
                        <ul>
                          {initiatives.map((init, i) => (
                            <li key={i}>{init}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </details>
              );
            })}
          </div>
        </Card>
      )}
    </div>
  );
}
