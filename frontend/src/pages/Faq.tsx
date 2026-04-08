import { Card } from "../components/Card";

const FAQ_ITEMS = [
  {
    q: "What is Sharpe?",
    a: "Sharpe is a smart attribution engine for GTM teams. It ingests LinkedIn post engagement data, resolves identities against your CRM, scores intent, and attributes opportunities, all in one automated pipeline.",
  },
  {
    q: "How does the pipeline work?",
    a: "The pipeline runs 5 stages sequentially: (1) Ingestion pulls engagement data from a LinkedIn post, (2) Identity Resolution matches engagers to CRM accounts and contacts, (3) Account Enrichment enriches unresolved candidates with company and contact details, (4) Intent Scoring computes account-level intent scores from engagement signals, (5) Opportunity Attribution maps scored accounts to funnel paths and recommends next actions.",
  },
  {
    q: "What LinkedIn data does Sharpe need?",
    a: "Sharpe needs a LinkedIn organization post URL. It fetches impressions, likes, comments, reposts, and link clicks associated with that post, along with the actor (person) details for each engagement.",
  },
  {
    q: "What credentials do I need to set up?",
    a: "Under Settings > Credentials, provide your LinkedIn Organization ID, OAuth Client ID, Client Secret, and Access Token. You can check connection status for LinkedIn, CRM, LLM, and Exa under Settings > Connection Status. Contact Sharpe team for assistance.",
  },
  {
    q: "What is Identity Resolution?",
    a: "Identity Resolution matches LinkedIn engagers to your CRM contacts and accounts using deterministic matching (email, LinkedIn URL, company name). Engagers that can't be matched are flagged as 'unresolved candidates' for Account Enrichment.",
  },
  {
    q: "What does Account Enrichment do?",
    a: "Account Enrichment takes unresolved candidates, people who engaged with your content but couldn't be matched to your CRM, and enriches them with company details, work emails, titles, and LinkedIn profiles using the Exa API.",
  },
  {
    q: "How is Intent Score calculated?",
    a: "Intent scores are computed per account based on engagement signals: number of interactions, signal strength (comments rank higher than impressions), unique stakeholders involved, and recency. An LLM also analyzes comment text for sentiment and buying intent.",
  },
  {
    q: "What are Path A and Path B in Attribution?",
    a: "Path A (Already Engaged) contains accounts that are already in your sales funnel with active opportunities. Path B (Not Yet Engaged) contains accounts showing intent but not yet in the funnel. These are net-new pipeline opportunities.",
  },
  {
    q: "What is the influence band?",
    a: "Influence bands (High, Medium, Low) categorize how strongly a LinkedIn engagement correlates with an account's opportunity. High-influence accounts show multiple strong signals from key stakeholders.",
  },
  {
    q: "Can I export data?",
    a: "Yes. The Identity Resolution page has an Export CSV button that downloads matched account data. Other pages display data in sortable, scrollable tables.",
  },
  {
    q: "What CRM integrations are supported?",
    a: "Sharpe supports CSV-based CRM data (default), Salesforce, and HubSpot. Configure your CRM provider in the backend environment variables. Contact Sharpe team for assistance.",
  },
  {
    q: "How do I reset and start fresh?",
    a: "Use the 'Reset All Data' button at the bottom of the Dashboard. This clears all pipeline data (ingestion, identity resolution, scores, attributions) while preserving your CRM reference tables.",
  },
  {
    q: "I'm facing an issue. How do I get help?",
    a: "Contact Sharpe team for assistance at contact@sharpeGTM.com. We're happy to help with setup, configuration, or any technical issues.",
  },
];

export function Faq() {
  return (
    <div className="page">
      <div className="page-header">
        <div>
          <h1>FAQ</h1>
          <p className="subtle">Frequently asked questions about Sharpe.</p>
        </div>
      </div>

      <Card title="Contact Us" accent="violet">
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-2)" }}>
          Need help? Reach out to the Sharpe team at{" "}
          <a href="mailto:contact@sharpeGTM.com" className="faq-email">contact@sharpeGTM.com</a>
        </p>
      </Card>

      <div className="faq-list">
        {FAQ_ITEMS.map((item, i) => (
          <details key={i} className="faq-item">
            <summary>{item.q}</summary>
            <p>{item.a}</p>
          </details>
        ))}
      </div>
    </div>
  );
}
