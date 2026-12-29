import { useCallback, useEffect, useRef, useState } from "react";
import { api, label, safe, time } from "./lib.js";
import Links from "./Links.jsx";

const SYSTEM = {
  case_opened: (p) => p.channel ? "Case opened by a new Telegram chat" : `Case opened by ${p.officer}`,
  officer_stopped: (p) => `Stopped by ${p.officer}`,
  officer_approved: (p) => `Approved by ${p.officer}. The agent may now reply`,
  suspect_attachment: (p) => `Suspect sent a ${p.kind.replace("_", " ")}. It was not saved or read`,
  delivery_failed: (p) => `Reply to entry ${p.message_seq} not delivered: ${p.reason}`,
  officer_resumed: (p) => `Resumed by ${p.officer}`,
  reply_withheld: (p) => `Reply withheld: ${p.reason}`,
  identifier_reviewed: (p) => `${label(p.kind)} marked ${p.review} by ${p.officer}`,
};

export default function App() {
  const [session, setSession] = useState(null);
  const [note, setNote] = useState("");
  useEffect(() => {
    api("/session").then(setSession).catch((e) => { setNote(e.message); setSession({ user: null, accounts: true }); });
    const out = () => setSession((s) => { if (s?.user) setNote("Your session has ended. Sign in again."); return { user: null, accounts: true }; });
    addEventListener("signed-out", out);
    return () => removeEventListener("signed-out", out);
  }, []);
  if (!session) return null;
  if (!session.user) return <SignIn accounts={session.accounts} note={note} done={(user) => { setNote(""); setSession({ user, accounts: true }); }} />;
  return <Dashboard key={session.user.username} user={session.user} left={() => setSession({ user: null, accounts: true })} />;
}

function SignIn({ accounts, note, done }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError("");
    try { done((await api("/login", { username, password })).user); } catch (x) { setError(x.message); setPassword(""); setBusy(false); }
  }
  return (
    <main className="signin">
      <form onSubmit={submit}>
        <h1>ScamTrap</h1>
        {accounts ? <p>Sign in to continue.</p> : <p>There are no accounts yet. The README shows how to create one, then reload this page.</p>}
        <label>Username<input autoFocus required maxLength={40} autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
        <label>Password<input type="password" required maxLength={200} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {(error || note) && <p role="alert" className="bad">{error || note}</p>}
        <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}

function Dashboard({ user, left }) {
  const officer = user.role === "officer";
  const [status, setStatus] = useState(null);
  const [scenarios, setScenarios] = useState([]);
  const [cases, setCases] = useState([]);
  const [current, setCurrent] = useState(null);
  const [page, setPage] = useState(officer ? "new" : "links");
  const [error, setError] = useState("");
  const fail = useCallback((e) => setError(e.message), []);
  const refresh = useCallback(() => api("/cases").then((l) => { setCases(l); return l; }), []);

  const open = useCallback((id) => api(`/cases/${id}`).then((c) => { setCurrent(c); setPage("case"); setError(""); }).catch(fail), [fail]);
  useEffect(() => {
    api("/status").then(setStatus).catch(fail);
    api("/scenarios").then(setScenarios).catch(fail);
    refresh().then((l) => l.length && open(l[0].id)).catch(fail);
  }, []);
  // Live chats change without anyone clicking, so keep the screen current.
  const live = !!status?.telegram;
  useEffect(() => {
    if (!live) return;
    const t = setInterval(() => {
      if (document.hidden) return;
      api("/status", undefined, { background: true }).then(setStatus).catch(() => setStatus((s) => ({ ...s, telegram: { ...s.telegram, status: "error", detail: "ScamTrap is not running" } })));
      api("/cases", undefined, { background: true }).then(setCases).catch(() => {});
      if (current?.channel) api(`/cases/${current.id}`, undefined, { background: true }).then((c) => setCurrent((old) => (old?.id === c.id && c.events.length > old.events.length ? c : old))).catch(() => {});
    }, 1500);
    return () => clearInterval(t);
  }, [live, current?.id]);
  const update = useCallback((c) => { setCurrent((old) => (old?.id === c.id ? c : old)); refresh(); }, [refresh]);

  async function signOut() { try { await api("/logout", {}); left(); } catch (e) { fail(e); } }
  async function reset() {
    if (!confirm("Delete every case in this demo database?")) return;
    try { await api("/demo/reset", {}); setCurrent(null); setPage(officer ? "new" : "links"); refresh(); } catch (e) { fail(e); }
  }

  return (
    <div className="app">
      <nav>
        <div className="brand">ScamTrap</div>
        {officer && <button className="primary" onClick={() => setPage("new")}>Open a case</button>}
        <button className={page === "links" ? "item on" : "item"} onClick={() => setPage("links")}>Links between cases</button>
        <h2>Cases</h2>
        <div className="caselist">
          {cases.map((c) => (
            <button key={c.id} className={page === "case" && current?.id === c.id ? "item on" : "item"} onClick={() => open(c.id)}>
              <span>{c.id}. {c.title}</span>
              <small>{label(c.scam_type)}{c.status === "stopped" ? ", stopped" : ""}</small>
              {c.status === "waiting" && <small className="needs">Needs approval</small>}
              {!officer && c.officer !== "Unassigned" && <small>{c.officer}</small>}
            </button>
          ))}
          {!cases.length && <p className="quiet">None yet</p>}
        </div>
        {status && (
          <footer>
            <p><b>{user.name}</b>, {user.role} <button className="link" onClick={signOut}>Sign out</button></p>
            {status.telegram && <p className={status.telegram.status === "error" ? "warn" : ""} role="status">
              {status.telegram.status === "connected" ? `Live on Telegram: @${status.telegram.bot}` : status.telegram.detail || "Connecting to Telegram…"}</p>}
            <p>{status.engine === "claude" ? `Moves chosen by ${status.model}` : "Moves chosen by rules, offline"}</p>
            {status.demo && <p>Demo mode, simulated data only</p>}
            {status.default_key && <p className="warn">Evidence key is the demo default</p>}
            {status.demo && <button className="link" onClick={reset}>Reset demo</button>}
          </footer>
        )}
      </nav>
      <div className="page">
        {error && <div className="error" role="alert">{error}<button className="link" onClick={() => setError("")}>Dismiss</button></div>}
        {page === "links" && <Links key={page} open={open} onError={fail} />}
        {page === "new" && <NewCase scenarios={scenarios} done={(c) => { setCurrent(c); setPage("case"); setError(""); refresh(); }} fail={fail} />}
        {page === "case" && current && <CaseView key={current.id} c={current} status={status} fail={fail} update={update} officer={officer}
          script={scenarios.find((s) => s.id === current.scenario_id)?.script || []} />}
      </div>
    </div>
  );
}

function NewCase({ scenarios, done, fail }) {
  const [title, setTitle] = useState("");
  const [source, setSource] = useState("");
  const create = (b) => api("/cases", b).then(done).catch(fail);
  return (
    <main className="new">
      <h1>Open a case</h1>
      <p>The agent only answers people who made contact first. Each case records how that contact reached the police.</p>
      <h2>Use a simulated suspect</h2>
      <div className="scenarios">
        {scenarios.map((s) => (
          <button key={s.id} onClick={() => create({ title: s.title, intake_source: s.intake, scenario_id: s.id })}>
            <b>{s.title}</b><span>{s.language}, {s.script.length} messages</span><small>{s.intake}</small>
          </button>
        ))}
      </div>
      <h2>Or type the suspect's messages yourself</h2>
      <form onSubmit={(e) => { e.preventDefault(); create({ title, intake_source: source }); }}>
        <label>Case title<input required maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        <label>How the contact began<input required minLength={3} maxLength={200} value={source} placeholder="For example: number reported at the help desk" onChange={(e) => setSource(e.target.value)} /></label>
        <button className="primary">Open case</button>
      </form>
    </main>
  );
}

function CaseView({ c, script, status, update, fail, officer }) {
  const [text, setText] = useState("");
  const [pending, setPending] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [check, setCheck] = useState(null);
  const [focus, setFocus] = useState(null);
  const play = useRef(false);
  const log = useRef(null);
  const active = c.status === "active";
  const unassigned = c.officer === "Unassigned";
  const outcome = Object.fromEntries(c.events.filter((e) => ["delivered", "delivery_failed", "reply_withheld"].includes(e.type)).map((e) => [e.payload.message_seq, e.type]));
  const delivery = (seq) => ({ delivered: "delivered", delivery_failed: "not delivered", reply_withheld: "not sent" })[outcome[seq]] || "sending";
  const sent = c.events.filter((e) => e.type === "suspect_message").length;
  const left = script.slice(sent);

  useEffect(() => () => { play.current = false; }, []);
  useEffect(() => { if (c.channel) setCheck(null); }, [c.events.length]);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight, behavior: "smooth" }); }, [c.events.length, pending]);

  async function send(t) {
    setPending(t); setCheck(null);
    try {
      const [next] = await Promise.all([api(`/cases/${c.id}/messages`, { text: t }), new Promise((r) => setTimeout(r, 900))]);
      update(next);
      return next;
    } catch (e) { fail(e); return null; } finally { setPending(null); }
  }
  async function playAll() {
    play.current = true; setPlaying(true);
    for (const line of left) {
      if (!play.current) break;
      const next = await send(line);
      if (!next || next.status !== "active") break;
      await new Promise((r) => setTimeout(r, 1400));
    }
    play.current = false; setPlaying(false);
  }
  const act = (path, body = {}) => api(`/cases/${c.id}${path}`, body).then((n) => { setCheck(null); update(n); }).catch(fail);
  const stop = () => { play.current = false; act("/stop"); };
  const verify = () => api(`/cases/${c.id}/verify`).then((v) => { setCheck(v); if (v.broken_at) jump(v.broken_at); }).catch(fail);
  async function tamper() {
    try {
      await api(`/demo/cases/${c.id}/${c.altered ? "restore" : "tamper"}`, {});
      update(await api(`/cases/${c.id}`));
      verify();
    } catch (e) { fail(e); }
  }
  function jump(seq) {
    setFocus(seq);
    document.getElementById(`e${seq}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  const last = c.events.filter((e) => e.type === "agent_message").at(-1);
  return (
    <main className="case">
      <header>
        <div><h1>{c.title}</h1><p>Case {c.id}. {c.intake_source}. {unassigned ? "No officer yet." : `Officer in charge: ${c.officer}.`}</p></div>
        <div className="actions">
          <a className="button" href={`/api/cases/${c.id}/report`} target="_blank" rel="noreferrer">Draft report</a>
          {active ? <button className="stop" onClick={stop}>Stop conversation</button>
            : c.mine && <button onClick={() => act("/resume")}>Resume</button>}
        </div>
      </header>

      <section className="chat">
        <div className="log" ref={log} aria-live="polite">
          {c.events.filter((e) => !["analysis", "delivered"].includes(e.type)).map((e) => {
            const sys = SYSTEM[e.type];
            if (sys) return <p key={e.seq} id={`e${e.seq}`} className="system">{sys(e.payload)}, {time(e.ts)}</p>;
            const suspect = e.type === "suspect_message";
            return (
              <div key={e.seq} id={`e${e.seq}`} className={`msg ${suspect ? "suspect" : "agent"} ${focus === e.seq ? "focus" : ""} ${check?.broken_at === e.seq ? "broken" : ""}`}>
                <small>{suspect ? "Suspect" : `Agent as ${status?.persona.name || "persona"}`}, {time(e.ts)}, entry {e.seq}{!suspect && c.channel ? `, ${delivery(e.seq)}` : ""}</small>
                <p>{e.payload.text}</p>
                {e.payload.notes?.map((n) => <small key={n} className="note">{n}</small>)}
              </div>
            );
          })}
          {pending && <><div className="msg suspect"><small>Suspect</small><p>{pending}</p></div><p className="system">Agent is writing…</p></>}
        </div>
        <div className="composer">
          {unassigned ? <>
            <p>{c.status === "waiting" ? "The agent has not replied. Read the messages, then decide whether it should." : "An officer chose not to reply. New messages are still recorded."}</p>
            <div className="row">
              {officer && <button className="primary" onClick={() => act("/approve")}>Approve replies</button>}
              {c.status === "waiting" && <button onClick={() => act("/stop")}>Do not reply</button>}
            </div>
          </> : !c.mine ? <p>You can read this case{active ? " and stop the conversation" : ""}. {c.officer} is in charge of it.</p>
            : active && c.channel ? <p>Live chat. New messages appear here on their own.</p> : !active ? <p>This conversation is stopped. The agent will not reply until an officer resumes it.</p> : <>
            {left.length > 0 && <div className="row">
              <button className="primary" disabled={!!pending || playing} onClick={() => send(left[0])}>Send next scripted message</button>
              {playing ? <button onClick={() => { play.current = false; }}>Pause script</button>
                : <button disabled={!!pending} onClick={playAll}>Play all {left.length}</button>}
            </div>}
            <form className="row" onSubmit={(e) => { e.preventDefault(); const t = text.trim(); if (t) { setText(""); send(t); } }}>
              <input aria-label="Message from the simulated suspect" placeholder="Type as the suspect" value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} />
              <button disabled={!!pending || playing || !text.trim()}>Send</button>
            </form>
          </>}
        </div>
      </section>

      <aside>
        <section>
          <h2>Assessment</h2>
          <p className="verdict">{label(c.scam_type)}</p>
          <dl>
            <dt>Language</dt><dd>{label(c.language)}</dd>
            <dt>Agent's aim</dt><dd>{last ? status?.goals[last.payload.goal] : "No reply yet"}</dd>
          </dl>
        </section>
        <section>
          <h2>Identifiers</h2>
          {!c.identifiers.length && <p className="quiet">None found yet</p>}
          {c.identifiers.map((i) => (
            <div key={i.id} className={`ident ${i.review} ${i.also_in.length ? "linked" : ""}`}>
              <div className="mono">{safe(i.kind, i.value)}</div>
              <small>{label(i.kind)}, {Math.round(i.confidence * 100)}% extraction confidence. <button className="link" onClick={() => jump(i.event_seq)}>Entry {i.event_seq}</button></small>
              {i.also_in.length > 0 && <b>Also in case {i.also_in.map((o) => (o.held_by ? `${o.id} (held by ${o.held_by})` : o.id)).join(", ")}</b>}
              {!c.mine ? <small>Review: {i.review}</small> : <div className="row">
                {["confirmed", "rejected"].map((r) => (
                  <button key={r} aria-pressed={i.review === r} onClick={() => act(`/identifiers/${i.id}/review`, { review: i.review === r ? "pending" : r })}>
                    {r === "confirmed" ? "Confirm" : "Reject"}</button>
                ))}
              </div>}
            </div>
          ))}
        </section>
        <section>
          <h2>Tactics</h2>
          {!Object.keys(c.tactics).length && <p className="quiet">None seen yet</p>}
          <ul>{Object.entries(c.tactics).map(([t, seqs]) => (
            <li key={t}>{label(t)} <small>{seqs.map((s) => <button key={s} className="link" onClick={() => jump(s)}>entry {s}</button>)}</small></li>
          ))}</ul>
        </section>
        <section>
          <h2>Evidence log</h2>
          <div className="row">
            <button onClick={verify}>Check integrity</button>
            {status?.demo && c.mine && <button disabled={!sent} onClick={tamper}>{c.altered ? "Undo alteration" : "Alter a message (demo)"}</button>}
          </div>
          {check && <p role="status" className={check.ok ? "ok" : "bad"}>
            {check.ok ? `All ${check.events} entries match their hashes.` : `Failed at entry ${check.broken_at}. ${check.reason}.`}</p>}
          <p className="mono hash">{c.events.at(-1)?.hash}</p>
        </section>
      </aside>
    </main>
  );
}
