import { useEffect, useState } from "react";
import { api, label, safe } from "./lib.js";

const ROW = 64, W = 860, BOX = 300;

export default function Links({ open, onError }) {
  const [net, setNet] = useState(null);
  const [onlyShared, setOnlyShared] = useState(true);
  useEffect(() => { api("/network").then(setNet).catch(onError); }, []);
  if (!net) return <p className="pad">Loading links…</p>;

  const ids = net.identifiers.filter((i) => i.shared || !onlyShared).sort((a, b) => b.shared - a.shared);
  const held = Object.fromEntries(net.cases.map((c) => [c.id, c.held_by]));
  const caseY = Object.fromEntries(net.cases.map((c, n) => [c.id, n * ROW + ROW / 2]));
  const height = Math.max(net.cases.length, ids.length, 1) * ROW;

  return (
    <main className="links">
      <div className="bar">
        <h1>Links between cases</h1>
        <label><input type="checkbox" checked={onlyShared} onChange={(e) => setOnlyShared(e.target.checked)} /> Only shared identifiers</label>
      </div>
      {!net.cases.length ? <p>No cases yet. Open a case to begin.</p> : (
        <div className="graph">
          <svg viewBox={`0 0 ${W} ${height}`} role="img" aria-label="Cases on the left joined to the identifiers found in them on the right">
            {ids.flatMap((i, n) => i.case_ids.map((c) => (
              <path key={i.id + c} className={i.shared ? "edge shared" : "edge"}
                d={`M${BOX} ${caseY[c]} C${W / 2} ${caseY[c]} ${W / 2} ${n * ROW + ROW / 2} ${W - BOX} ${n * ROW + ROW / 2}`} />
            )))}
            {net.cases.map((c) => (
              <g key={c.id} transform={`translate(0 ${caseY[c.id] - 24})`} className={c.held_by ? "node" : "node case"}
                {...(!c.held_by && { tabIndex: 0, role: "button", onClick: () => open(c.id), onKeyDown: (e) => e.key === "Enter" && open(c.id) })}>
                <rect width={BOX} height="48" rx="4" />
                <text x="12" y="20" className="strong">Case {c.id}: {c.held_by ? "another officer’s case" : c.title.length > 30 ? c.title.slice(0, 29) + "…" : c.title}</text>
                <text x="12" y="38">{c.held_by ? `Ask ${c.held_by}` : label(c.scam_type)}</text>
              </g>
            ))}
            {ids.map((i, n) => (
              <g key={i.id} transform={`translate(${W - BOX} ${n * ROW + ROW / 2 - 24})`} className={i.shared ? "node shared" : "node"}>
                <title>{safe(i.kind, i.value)}</title>
                <rect width={BOX} height="48" rx="4" />
                <text x="12" y="20" className="mono">{safe(i.kind, i.value).slice(0, 34)}</text>
                <text x="12" y="38">{label(i.kind)}{i.shared ? `, in ${i.case_ids.length} cases, ${i.confirmed ? "confirmed" : "not reviewed"}` : ""}</text>
              </g>
            ))}
          </svg>
          {!ids.length && <p>No identifier appears in more than one case yet.</p>}
        </div>
      )}
      {net.profiles.map((p) => (
        <section key={p.id} className="profile">
          <h2>Profile {p.id}</h2>
          <p>{p.case_ids.length} cases are joined by {p.shared.length} shared identifier{p.shared.length > 1 ? "s" : ""}. This is a lead, not proof that one person is behind them.</p>
          <dl>
            <dt>Cases</dt><dd>{p.case_ids.map((c) => held[c] ? <span key={c}>Case {c} (ask {held[c]}) </span> : <button key={c} className="link" onClick={() => open(c)}>Case {c}</button>)}</dd>
            <dt>Scam types</dt><dd>{p.scam_types.map(label).join(", ") || "Not classified"}</dd>
            <dt>Tactics</dt><dd>{p.tactics.map(label).join(", ")}</dd>
            <dt>Languages</dt><dd>{p.languages.map(label).join(", ")}</dd>
          </dl>
        </section>
      ))}
    </main>
  );
}
