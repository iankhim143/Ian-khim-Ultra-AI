interface ModuleNoticeProps {
  phase: string;
  title: string;
  summary: string;
  capabilities: string[];
  actionLabel?: string;
}

export function ModuleNotice({
  phase,
  title,
  summary,
  capabilities,
  actionLabel,
}: ModuleNoticeProps) {
  return (
    <section className="panel panel--accent">
      <div className="panel-head-row">
        <div>
          <span className="phase-pill phase-pill--amber">{phase}</span>
          <h2 className="panel-title-lg">{title}</h2>
        </div>
        {actionLabel && (
          <button
            type="button"
            className="btn-disabled"
            disabled
            title={`Available once ${phase} is implemented`}
          >
            {actionLabel} ({phase})
          </button>
        )}
      </div>
      <p className="muted-copy">{summary}</p>
      <ul className="capability-list">
        {capabilities.map((cap) => (
          <li key={cap}>{cap}</li>
        ))}
      </ul>
    </section>
  );
}
