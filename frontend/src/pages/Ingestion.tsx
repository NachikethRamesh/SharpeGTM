import { Link } from "react-router-dom";
import { Card } from "../components/Card";
import { Stat } from "../components/Stat";
import { usePipeline } from "../hooks/usePipelineContext";

export function Ingestion() {
  const { ingestion } = usePipeline();

  const post = ingestion?.post;
  const events = ingestion?.event_counts ?? {};
  const dbCounts = ingestion?.db_counts;
  const totalEvents = Object.values(events).reduce((sum, v) => sum + v, 0);

  return (
    <div className="page">
      <Link to="/" className="back-link">Dashboard</Link>
      <div className="page-header">
        <div>
          <h1>Ingestion</h1>
          <p className="subtle">LinkedIn post ingestion details and engagement breakdown.</p>
        </div>
      </div>

      {!post ? (
        <Card title="No Data" accent="slate">
          <p className="empty">No ingestion data yet. Run the pipeline from the Dashboard first.</p>
        </Card>
      ) : (
        <>
          {/* Post Info */}
          <Card title="Post Details" accent="violet">
            <div className="ingestion-detail-grid">
              <div className="ingestion-detail-row">
                <span className="ingestion-detail-label">Post URL</span>
                <span className="ingestion-detail-value mono">{post.post_url}</span>
              </div>
              <div className="ingestion-detail-row">
                <span className="ingestion-detail-label">Author</span>
                <span className="ingestion-detail-value">{post.author_name}</span>
              </div>
              <div className="ingestion-detail-row">
                <span className="ingestion-detail-label">Topic</span>
                <span className="ingestion-detail-value">{post.topic}</span>
              </div>
              <div className="ingestion-detail-row">
                <span className="ingestion-detail-label">Created</span>
                <span className="ingestion-detail-value">{new Date(post.created_at).toLocaleString()}</span>
              </div>
              {post.cta_url && (
                <div className="ingestion-detail-row">
                  <span className="ingestion-detail-label">CTA URL</span>
                  <span className="ingestion-detail-value mono">{post.cta_url}</span>
                </div>
              )}
              {post.imported_at && (
                <div className="ingestion-detail-row">
                  <span className="ingestion-detail-label">Imported At</span>
                  <span className="ingestion-detail-value">{new Date(post.imported_at).toLocaleString()}</span>
                </div>
              )}
              {ingestion?.source_name && (
                <div className="ingestion-detail-row">
                  <span className="ingestion-detail-label">Source</span>
                  <span className="ingestion-detail-value">{ingestion.source_name}</span>
                </div>
              )}
              {ingestion?.import_mode && (
                <div className="ingestion-detail-row">
                  <span className="ingestion-detail-label">Import Mode</span>
                  <span className="ingestion-detail-value">{ingestion.import_mode}</span>
                </div>
              )}
            </div>
          </Card>

          {/* Engagement Stats */}
          <Card title="Engagement Breakdown" accent="cyan">
            <div className="stats-grid">
              <Stat label="Total Events" value={totalEvents} />
              <Stat label="Impressions" value={events.post_impression ?? 0} />
              <Stat label="Likes" value={events.post_like ?? 0} />
              <Stat label="Comments" value={events.post_comment ?? 0} />
              <Stat label="Reposts" value={events.post_repost ?? 0} />
              <Stat label="Link Clicks" value={events.post_link_click ?? 0} />
            </div>
          </Card>

          {/* DB Counts */}
          {dbCounts && (
            <Card title="Database Records" accent="slate">
              <div className="stats-grid">
                <Stat label="Posts" value={dbCounts.posts} />
                <Stat label="Social Events" value={dbCounts.social_events} />
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
