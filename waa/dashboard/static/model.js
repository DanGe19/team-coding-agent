// Pure functions: events in, view state out. No DOM in this file, so it can be
// run from Node as well as from the page. Event shapes: docs/EVENTS.md.

export const ROLE_ORDER = ['agent', 'oneshot', 'planner', 'coder', 'reviewer', 'vision', 'memory'];

const GROUPS = {
  llm_query: 'llm', llm_response: 'llm',
  tool_call: 'tool', tool_result: 'tool', parse_error: 'tool',
  test_result: 'test',
  team_start: 'team', team_end: 'team', plan_created: 'team',
  task_start: 'team', task_end: 'team', review_verdict: 'team',
  run_start: 'run', run_end: 'run',
  screenshot: 'vision', visual_check: 'vision',
};

/** Timeline filter group of an event type. Types without a group of their own
 *  (memory_*, anything added later) land in "other" and still show. */
export function groupOf(type) {
  return GROUPS[type] || 'other';
}

/** True for events a reader scanning for trouble wants to see. */
export function isProblem(ev) {
  const d = ev.data || {};
  return (ev.type === 'tool_result' && !d.ok)
    || ev.type === 'parse_error'
    || (ev.type === 'test_result' && !d.passed)
    || (ev.type === 'review_verdict' && (d.verdict === 'REJECT' || !!d.malformed))
    || (ev.type === 'visual_check' && visionVerdict(d) !== 'pass');
}

/** "us.anthropic.claude-haiku-4-5-20251001-v1:0" -> "claude-haiku-4-5" */
export function shortModel(id) {
  const name = String(id ?? '').split('.').pop();
  return name.replace(/-v\d+(:\d+)?$/, '').replace(/-\d{8}$/, '');
}

/**
 * The model label for the page header: the one model a run used, or each distinct one
 * when roles ran on different models. `title` is the full id, per role when they differ.
 * Null until an event names a model.
 */
export function modelLabel(summary) {
  const { models, roles } = summary;
  if (!models.length) return null;
  return {
    text: [...new Set(models.map(shortModel))].join(' + '),
    title: models.length === 1
      ? models[0]
      : roles.filter((r) => r.model).map((r) => `${r.role}: ${r.model}`).join(', '),
  };
}

const SCORE_SETS = {
  hidden: ['Hidden tests', 'never shown to the agent'],
  visual: ['Visual tests', 'hidden tests of how the page looks'],     // vision tasks only
  visible: ['Visible tests', 'shipped with the task'],
};

/**
 * What the Final score card says. `score` is the server's /api/score answer for the folder
 * (null while it loads) and `lastEventMs` the time of the folder's newest event. Scoring
 * happens after a run, so a score older than the newest event describes an earlier state
 * of the folder: it is still shown, marked `stale`. `app` is false when the folder holds no
 * app (no package.json), so the scoring command would run nothing there.
 */
export function scoreView(score, lastEventMs = null) {
  if (!score) return { state: 'loading' };
  if (!score.scored) return { state: 'unscored', command: score.command, synthetic: !!score.synthetic, app: score.app !== false };
  const sets = score.sets.map((set) => ({
    set: set.set,
    label: (SCORE_SETS[set.set] || SCORE_SETS.visible)[0],
    note: (SCORE_SETS[set.set] || SCORE_SETS.visible)[1],
    passed: set.passed, failed: set.failed, total: set.total, broken: set.broken,
    clean: set.total > 0 && set.failed === 0 && set.broken === 0 && set.parts.every((p) => p.ran),
    headline: set.total ? `${set.passed} of ${set.total} passed` : 'No test ran',
    parts: set.parts.map((p) => {
      const name = p.kind === 'ui' ? 'UI' : 'API';
      if (!p.ran) return `${name} ${p.note || 'did not run'}`;
      const could = p.broken ? `, ${p.broken} test file${p.broken === 1 ? '' : 's'} could not run` : '';
      return `${name} ${p.passed} of ${p.passed + p.failed}${could}`;
    }),
    failures: set.failures.map((f) => ({
      kind: f.kind === 'ui' ? 'UI' : 'API', title: f.title, detail: f.detail || '', file: f.file || '',
      flaky: !!f.flaky, broken: !!f.broken,
    })),
  }));
  return {
    state: 'scored', sets, command: score.command, scoredAt: score.scored_at, synthetic: !!score.synthetic,
    hasHidden: sets.some((s) => s.set === 'hidden' || s.set === 'visual'),     // the visual tests are hidden too
    stale: lastEventMs != null && score.scored_at != null && lastEventMs > score.scored_at,
  };
}

const passed = (check) => String(check?.result ?? '').toLowerCase() === 'pass';
const failed = (check) => String(check?.result ?? '').toLowerCase() === 'fail';

/** Reviewer v2 checks as the page shows them: result is 'pass', 'fail' or whatever else was sent. */
function checksOf(data) {
  return (Array.isArray(data.checks) ? data.checks : [])
    .filter((c) => c && typeof c === 'object')
    .map((c) => ({
      rule: String(c.rule ?? ''), method: String(c.method ?? ''),
      result: passed(c) ? 'pass' : failed(c) ? 'fail' : String(c.result ?? ''),
      evidence: String(c.evidence ?? ''),
    }));
}

/** A lesson is an object in the memory feature's events; accept a bare string too. */
function lessonsOf(list) {
  return (Array.isArray(list) ? list : []).map((l) => (l && typeof l === 'object'
    ? {
      text: String(l.text ?? ''), scope: String(l.scope ?? ''), source: String(l.source ?? ''),
      tags: Array.isArray(l.tags) ? l.tags.map(String) : [], seen: Number(l.seen) || 0,
    }
    : { text: String(l ?? ''), scope: '', source: '', tags: [], seen: 0 }));
}

// ---------------------------------------------------------------------- vision
// The vision gate (single-agent runs) reviews screenshots of the app before the run may end.
// It writes one `screenshot` event per image, then one `visual_check` per review.

/** 'pass', 'fail', or 'error' for a review that could not run. */
function visionVerdict(data) {
  const verdict = String(data.verdict ?? '').toLowerCase();
  return verdict === 'pass' || verdict === 'fail' ? verdict : 'error';
}

/** Only a high issue sends the agent back, so severity is kept as its own field. */
function visionIssues(list) {
  return (Array.isArray(list) ? list : []).map((i) => (i && typeof i === 'object'
    ? {
      severity: String(i.severity ?? '').toLowerCase(), view: String(i.view ?? ''),
      selector: String(i.selector ?? ''), what: String(i.what ?? ''), fix: String(i.how_to_fix ?? ''),
    }
    : { severity: '', view: '', selector: '', what: String(i ?? ''), fix: '' }));
}

/** One image. `path` is relative to the run folder; the page asks the server for it by that path. */
function shotOf(path, data = {}) {
  return {
    path: String(path), view: String(data.view ?? ''), url: String(data.url ?? ''),
    width: Number(data.width ?? data.viewport?.width) || null,
    tile: Number(data.tile) || 1, tiles: Number(data.tiles) || 1,     // a tall page is cut into tiles
  };
}

export const times = (n) => (n === 1 ? 'once' : n === 2 ? 'twice' : `${n} times`);

/** The line at the top of the Vision card: "2 reviews, agent sent back once, latest review passed". */
export function visionHeadline(vision) {
  const n = vision.checks.length;
  const judged = vision.checks.filter((c) => c.verdict === 'pass' || c.verdict === 'fail');
  return [
    `${n} review${n === 1 ? '' : 's'}`,
    vision.sentBack ? `agent sent back ${times(vision.sentBack)}` : 'agent not sent back',
    judged.length ? `latest review ${judged[judged.length - 1].verdict === 'pass' ? 'passed' : 'failed'}` : 'no verdict yet',
  ].join(', ');
}

/** `ts` is local time without a zone; Date.parse reads that form as local time. */
export function tsMs(ev) {
  const t = Date.parse(ev.ts);
  return Number.isNaN(t) ? null : t;
}

/** One folder's file can hold several `waa` invocations; split them by run_id. `startMs` is when a run began. */
export function splitRuns(events) {
  const runs = new Map();
  for (const ev of events) {
    const id = ev.run_id || '(no run id)';
    if (!runs.has(id)) runs.set(id, { id, events: [], team: false, oneshot: false, startMs: null });
    const run = runs.get(id);
    run.events.push(ev);
    if (run.startMs == null) run.startMs = tsMs(ev);
    if (ev.type === 'team_start') run.team = true;
    if (ev.type === 'run_start' && isOneshot(ev)) run.oneshot = true;
  }
  return [...runs.values()];
}

const isOneshot = (ev) => ev.role === 'oneshot' || (ev.data || {}).mode === 'oneshot';

/** Everything the page shows, computed from the events up to the replay cursor. */
export function summarize(events) {
  const s = {
    count: events.length, team: false, oneshot: false, finished: false,
    startMs: null, endMs: null, elapsedMs: 0,
    cost: 0, inputTokens: 0, outputTokens: 0, llmCalls: 0,
    listCost: null,   // the same tokens at list price, when the run used the prompt cache (see listPrice below)
    toolCalls: 0, toolErrors: 0, parseErrors: 0,
    tests: [], testRuns: 0,
    tasks: [], reviews: 0, rejects: 0,
    checks: 0, checksFailed: 0, noVerdicts: 0,    // reviewer v2: spec checks, and reviews that returned no verdict
    reviewerVersion: null,
    memory: { used: false, retrievals: [], stored: [], storedSeen: false },
    vision: { used: false, checks: [], sentBack: 0 },    // one entry per review, with its screenshots
    roles: [],    // per role: calls, tokens, cost, model
    models: [],   // distinct models the roles ran on
    calls: [],    // one per model call: when, who, cost, running total
    spans: [],    // one per role run (run_start..run_end): who was active when
    last: null,
  };
  const tests = new Map(), tasks = new Map(), roles = new Map();
  const configured = {};        // role -> model named in the team config
  let open = null, sawTeamEnd = false, sawRunEnd = false;
  let openCall = null, openMetered = false;     // the open span's last model call; did any call report usage?

  const roleFor = (role) => {
    if (!roles.has(role)) {
      roles.set(role, { role, calls: 0, inputTokens: 0, outputTokens: 0, cost: 0, listCost: null, model: configured[role] || '' });
    }
    return roles.get(role);
  };
  // With the prompt cache on, `cost_usd` includes the cache discount and a usage report also
  // carries `uncached_cost_usd`: what the same tokens cost at list price. Single calls do not
  // report it, only a finished agent run (run_end) and a vision review, so what is kept is
  // the difference per role, added to the cost once no agent run is still open. A cache
  // write costs more than list price, so the difference can be negative.
  const listExtra = new Map();
  const listPrice = (role, u) => {
    const extra = u.uncached_cost_usd == null ? NaN : Number(u.uncached_cost_usd) - (Number(u.cost_usd) || 0);
    if (Number.isFinite(extra)) listExtra.set(role, (listExtra.get(role) || 0) + extra);
  };
  const spend = (role, cost, inTok, outTok) => {
    s.cost += cost; s.inputTokens += inTok; s.outputTokens += outTok;
    const r = roleFor(role);
    r.inputTokens += inTok; r.outputTokens += outTok; r.cost += cost;
  };

  // The review an event belongs to. A screenshot arrives before its review's verdict, so a
  // review with `verdict: null` is one the critic is still looking at.
  const reviewFor = (d) => {
    const checks = s.vision.checks;
    const n = d.check ?? (checks.find((c) => c.verdict == null)?.check ?? checks.length + 1);
    let review = checks.find((c) => c.check === n);
    if (!review) {
      review = { check: n, turn: null, verdict: null, rejected: false, issues: [], shots: [], sec: null, cost: 0, error: '', t: null };
      checks.push(review);
    }
    s.vision.used = true;
    return review;
  };

  const taskFor = (id) => {
    if (!tasks.has(id)) {
      const task = { id, title: `Task ${id}`, description: '', acceptance: [], status: 'pending', rounds: 0, verdicts: [] };
      tasks.set(id, task);
      s.tasks.push(task);
    }
    return tasks.get(id);
  };

  for (const ev of events) {
    const d = ev.data || {};
    const ms = tsMs(ev);
    if (ms != null) {
      if (s.startMs == null) s.startMs = ms;
      s.endMs = Math.max(s.endMs ?? ms, ms);
    }
    const t = ms != null && s.startMs != null ? ms - s.startMs : s.elapsedMs;
    s.elapsedMs = Math.max(s.elapsedMs, t);

    switch (ev.type) {
      case 'llm_response': {
        const u = d.usage || {};
        const cost = Number(u.cost_usd) || 0, inTok = Number(u.input_tokens) || 0, outTok = Number(u.output_tokens) || 0;
        spend(ev.role, cost, inTok, outTok);
        s.llmCalls += 1;
        roleFor(ev.role).calls += 1;
        const call = { t, role: ev.role, taskId: ev.task_id, round: ev.round, cost, total: s.cost, inTok, outTok };
        s.calls.push(call);
        if (open && open.role === ev.role) {    // not another role's call made while this run is open (memory)
          open.calls += 1; open.cost += cost;
          openCall = call;
          if (cost || inTok || outTok) openMetered = true;
        }
        break;
      }
      case 'tool_call': s.toolCalls += 1; break;
      case 'tool_result': if (!d.ok) s.toolErrors += 1; break;
      case 'parse_error': s.parseErrors += 1; break;
      case 'test_result': {
        const key = d.test_file || d.tool || 'tests';
        const prev = tests.get(key);
        tests.set(key, { file: key, tool: d.tool, passed: !!d.passed, summary: d.summary || {}, runs: (prev ? prev.runs : 0) + 1 });
        s.testRuns += 1;
        break;
      }
      case 'run_start':
        if (open) open.t1 = t;                      // previous run never reported its end
        open = { role: ev.role, taskId: ev.task_id, round: ev.round, t0: t, t1: null, calls: 0, cost: 0 };
        openCall = null; openMetered = false;
        s.spans.push(open);
        if (isOneshot(ev)) s.oneshot = true;
        break;
      case 'run_end': {
        const u = d.usage || {};
        if (u.model) roleFor(ev.role).model = String(u.model);
        listPrice(ev.role, u);
        // One-shot mode reports usage only here, not on its llm_response. Without
        // this the run would show $0: put the run's usage on its last model call.
        if (open && open.role === ev.role && !openMetered) {
          const cost = Number(u.cost_usd) || 0, inTok = Number(u.input_tokens) || 0, outTok = Number(u.output_tokens) || 0;
          if (cost || inTok || outTok) {
            if (!openCall) {                        // usage, but no llm_response at all
              const n = Number(u.calls) || 1;
              openCall = { t, role: ev.role, taskId: ev.task_id, round: ev.round, cost: 0, total: 0, inTok: 0, outTok: 0 };
              s.calls.push(openCall);
              s.llmCalls += n; roleFor(ev.role).calls += n; open.calls += n;
            }
            openCall.cost += cost; openCall.inTok += inTok; openCall.outTok += outTok;
            open.cost += cost;
            spend(ev.role, cost, inTok, outTok);
            let total = 0;                          // the call sits earlier in the list: redo the running total
            for (const c of s.calls) { total += c.cost; c.total = total; }
            s.cost = total;
          }
        }
        if (open) { open.t1 = t; open = null; }
        sawRunEnd = true;
        break;
      }
      case 'team_start': {
        s.team = true;
        const config = d.config && typeof d.config === 'object' ? d.config : {};
        if (config.reviewer_version != null) s.reviewerVersion = Number(config.reviewer_version) || null;
        for (const role of ['planner', 'coder', 'reviewer']) {
          const model = config[`${role}_model`];
          if (model) { configured[role] = String(model); if (roles.has(role) && !roles.get(role).model) roles.get(role).model = String(model); }
        }
        break;
      }
      case 'memory_retrieved':
        s.memory.used = true;
        s.memory.retrievals.push({ query: String(d.query ?? ''), lessons: lessonsOf(d.lessons) });
        break;
      case 'memory_stored':
        s.memory.used = true;
        s.memory.storedSeen = true;
        s.memory.stored.push(...lessonsOf(d.lessons));
        break;
      case 'screenshot':
        if (d.path) {
          const review = reviewFor(d);
          if (!review.shots.some((x) => x.path === String(d.path))) review.shots.push(shotOf(d.path, d));
        }
        break;
      case 'visual_check': {
        const review = reviewFor(d);
        const u = d.usage || {};
        const cost = Number(u.cost_usd) || 0, inTok = Number(u.input_tokens) || 0, outTok = Number(u.output_tokens) || 0;
        const n = Number(u.calls) || 0;
        Object.assign(review, {
          turn: d.turn ?? null, verdict: visionVerdict(d), rejected: !!d.rejected, issues: visionIssues(d.issues),
          sec: d.sec ?? null, error: String(d.error ?? ''), cost, t,
        });
        for (const path of [...(Array.isArray(d.shots) ? d.shots : []), d.path].filter(Boolean)) {
          if (!review.shots.some((x) => x.path === String(path))) review.shots.push(shotOf(path));
        }
        if (review.rejected) s.vision.sentBack += 1;
        // The critic's model calls write no llm_response and are not in the agent's run_end
        // usage: this event is the only place its tokens and cost appear. One review is
        // several calls, so it is one step of the running total.
        if (cost || inTok || outTok || n) {
          spend('vision', cost, inTok, outTok);
          s.llmCalls += n;
          roleFor('vision').calls += n;
          if (u.model) roleFor('vision').model = String(u.model);
          s.calls.push({ t, role: 'vision', taskId: null, round: null, check: review.check, cost, total: s.cost, inTok, outTok });
          listPrice('vision', u);
        }
        break;
      }
      case 'team_end': sawTeamEnd = true; break;
      case 'plan_created':
        for (const p of d.tasks || []) {
          Object.assign(taskFor(p.id), { title: p.title || `Task ${p.id}`, description: p.description || '', acceptance: p.acceptance || [] });
        }
        break;
      case 'task_start': {
        const task = taskFor(ev.task_id);
        task.status = 'active';
        if (d.title) task.title = d.title;
        if (d.acceptance && !task.acceptance.length) task.acceptance = d.acceptance;
        break;
      }
      case 'review_verdict': {
        const task = taskFor(ev.task_id);
        const checks = checksOf(d);
        task.verdicts.push({
          round: ev.round, verdict: d.verdict, summary: d.summary || '', issues: d.issues || [],
          checks, malformed: !!d.malformed,
        });
        task.rounds = Math.max(task.rounds, ev.round || 0);
        s.reviews += 1;
        if (d.verdict === 'REJECT') s.rejects += 1;
        s.checks += checks.length;
        s.checksFailed += checks.filter((c) => c.result === 'fail').length;
        if (d.malformed) s.noVerdicts += 1;
        break;
      }
      case 'task_end': {
        const task = taskFor(ev.task_id);
        task.status = d.final === 'approved' ? 'approved' : 'forced';
        if (d.rounds) task.rounds = d.rounds;
        break;
      }
      default: break;
    }
  }

  for (const span of s.spans) {
    if (span.t1 == null) { span.t1 = s.elapsedMs; span.open = true; }
  }
  if (listExtra.size && !s.spans.some((span) => span.open)) {     // an open run has not reported its list price yet
    s.listCost = s.cost;
    for (const [role, extra] of listExtra) {
      const r = roleFor(role);
      r.listCost = r.cost + extra;
      s.listCost += extra;
    }
  }
  s.finished = s.team ? sawTeamEnd : sawRunEnd;
  s.tests = [...tests.values()];
  const rank = (role) => { const i = ROLE_ORDER.indexOf(role); return i < 0 ? ROLE_ORDER.length : i; };
  s.roles = [...roles.values()].sort((a, b) => rank(a.role) - rank(b.role));
  s.models = [...new Set(s.roles.map((r) => r.model).filter(Boolean))];
  s.last = events.length ? events[events.length - 1] : null;
  return s;
}

/**
 * Who an event belongs to. The vision gate writes its events with the agent's role, but the
 * agent does not take the screenshots or review them: the harness and the critic do.
 */
export function roleOf(ev) {
  return ev.type === 'screenshot' || ev.type === 'visual_check' ? 'vision' : ev.role;
}

/** "coder · task 1 · round 2", or "vision · review 2" for the vision critic's calls */
export function who(ev) {
  return [roleOf(ev) || '?', ev.task_id != null ? `task ${ev.task_id}` : null, ev.round != null ? `round ${ev.round}` : null,
    ev.check != null ? `review ${ev.check}` : null]
    .filter(Boolean).join(' · ');
}

function clip(text, max = 140) {
  const str = String(text ?? '').replace(/\s+/g, ' ').trim();
  return str.length > max ? str.slice(0, max - 1) + '…' : str;
}

/** One line of plain text for an event: the timeline row and the "now" line. */
export function describe(ev) {
  const d = ev.data || {};
  switch (ev.type) {
    case 'llm_query':
      return `Asking the model (turn ${d.turn ?? '?'}` + (d.message_count != null ? `, ${d.message_count} messages)` : ')');
    case 'llm_response': {
      const u = d.usage || {};
      const kind = d.is_tool_call ? 'a tool call' : d.is_termination ? 'done' : 'a message';
      const bits = [];
      if (u.output_tokens != null) bits.push(`${fmtCount(u.output_tokens)} tokens out`);
      if (u.latency_ms) bits.push(`${(u.latency_ms / 1000).toFixed(1)}s`);
      if (u.cost_usd) bits.push(fmtCost(u.cost_usd));
      if (!bits.length && d.chars != null) bits.push(`${fmtCount(d.chars)} characters`);    // one-shot mode
      return `Model replied with ${kind}` + (bits.length ? ` (${bits.join(', ')})` : '');
    }
    case 'tool_call': return `${d.tool} ${clip(JSON.stringify(d.arguments ?? {}), 110)}`;
    case 'tool_result': return d.ok ? `${d.tool} ok` + (d.path ? `: ${clip(d.path)}` : '') : `${d.tool} failed: ${clip(d.error)}`;
    case 'test_result': {
      const sum = d.summary || {};
      return `${d.test_file || d.tool}: ${d.passed ? 'passed' : 'failed'} (${sum.passed ?? 0} passed, ${sum.failed ?? 0} failed)`;
    }
    case 'parse_error': return `Malformed tool call: ${clip(d.error)}`;
    case 'review_verdict': {
      const n = (d.issues || []).length;
      const checks = checksOf(d);
      const bits = [];
      if (n) bits.push(`${n} issue${n === 1 ? '' : 's'}`);
      if (checks.length) bits.push(`${checks.filter((c) => c.result === 'pass').length} of ${checks.length} checks passed`);
      const rejected = d.verdict === 'REJECT';
      const head = d.malformed
        ? (rejected ? 'Rejected, no verdict returned' : 'Approved by default, no verdict returned')
        : (rejected ? 'Rejected' : 'Approved');
      return `${head}: ${clip(d.summary)}` + (bits.length ? ` (${bits.join(', ')})` : '');
    }
    case 'plan_created': {
      const list = d.tasks || [];
      return `Plan with ${list.length} task${list.length === 1 ? '' : 's'}: ` + clip(list.map((p) => `#${p.id} ${p.title}`).join('; '), 160);
    }
    case 'task_start': return `Task started: ${clip(d.title)}`;
    case 'task_end':
      return (d.final === 'approved' ? 'Task approved' : 'Task still rejected, moving on')
        + ` after ${d.rounds ?? '?'} round${d.rounds === 1 ? '' : 's'}`;
    case 'run_start':
      return isOneshot(ev)
        ? 'Started a one-shot run (one model call, no tools)'
        : `Started (up to ${d.max_turns ?? '?'} turns, ${(d.tools || []).length} tools)`;
    case 'run_end': {
      const u = d.usage || {};
      return `Ended after ${d.turns ?? '?'} turn${d.turns === 1 ? '' : 's'}` + (u.total_tokens != null ? `, ${fmtCount(u.total_tokens)} tokens, ${fmtCost(u.cost_usd)}` : '');
    }
    case 'team_start': {
      const config = d.config && typeof d.config === 'object' ? d.config : {};
      const bits = [];
      if (config.reviewer_version != null) bits.push(`reviewer v${config.reviewer_version}`);
      for (const role of ['planner', 'coder', 'reviewer']) {
        if (config[`${role}_model`]) bits.push(`${role} on ${shortModel(config[`${role}_model`])}`);
      }
      return 'Team run started' + (bits.length ? ` (${bits.join(', ')})` : '');
    }
    case 'memory_retrieved': {
      const n = (d.lessons || []).length;
      return n ? `Retrieved ${n} lesson${n === 1 ? '' : 's'} from earlier runs` : 'No lessons from earlier runs matched this task';
    }
    case 'memory_stored': {
      const n = (d.lessons || []).length;
      return n ? `Stored ${n} new lesson${n === 1 ? '' : 's'}` : 'No new lessons stored';
    }
    case 'screenshot': {
      const width = d.width ?? d.viewport?.width;
      const bits = [];
      if (d.view) bits.push(`view "${clip(d.view, 40)}"`);
      if (width) bits.push(`${width}px wide`);
      if (d.tiles > 1) bits.push(`part ${d.tile ?? '?'} of ${d.tiles}`);
      if (!bits.length && d.path) bits.push(clip(d.path));
      return 'Screenshot' + (d.check != null ? ` for visual review ${d.check}` : '') + (bits.length ? `: ${bits.join(', ')}` : '');
    }
    case 'visual_check': {
      const head = `Visual review${d.check != null ? ` ${d.check}` : ''}`;
      const verdict = visionVerdict(d);
      if (verdict === 'error') return `${head} could not run` + (d.error ? `: ${clip(d.error)}` : '');
      const issues = visionIssues(d.issues);
      const high = issues.filter((i) => i.severity === 'high').length;
      const shots = (d.shots || []).length;
      const bits = [];
      if (issues.length) bits.push(`${issues.length} issue${issues.length === 1 ? '' : 's'}, ${high} high`);
      if (shots) bits.push(`${shots} screenshot${shots === 1 ? '' : 's'}`);
      if ((d.usage || {}).cost_usd) bits.push(fmtCost(d.usage.cost_usd));
      const outcome = verdict === 'pass' ? 'passed' : d.rejected ? 'failed, agent sent back' : 'failed, agent not sent back';
      return `${head} ${outcome}` + (bits.length ? ` (${bits.join(', ')})` : '');
    }
    case 'team_end': {
      const u = d.usage_total || {};
      return `Team run finished in ${fmtDuration((d.elapsed_sec || 0) * 1000)}` + (u.cost_usd != null ? `, ${fmtCost(u.cost_usd)}` : '');
    }
    case 'note': return typeof d.text === 'string' && d.text ? clip(d.text, 160) : clip(JSON.stringify(d), 160);
    default: return clip(JSON.stringify(d), 160);
  }
}

// ------------------------------------------------------------------ formatting

export function fmtDuration(ms) {
  const total = Math.max(0, Math.round(ms / 1000));
  const h = Math.floor(total / 3600), m = Math.floor((total % 3600) / 60), sec = total % 60;
  const ss = String(sec).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`;
}

export function fmtCost(value) {
  const v = Number(value) || 0;
  if (v === 0) return '$0.00';
  return '$' + v.toFixed(v >= 1 ? 2 : v >= 0.01 ? 3 : 4);
}

export function fmtCount(value) {
  const n = Number(value) || 0;
  if (n < 10000) return n.toLocaleString('en-US');
  if (n < 1e6) return (n / 1e3).toFixed(n < 1e5 ? 1 : 0) + 'K';
  return (n / 1e6).toFixed(2) + 'M';
}

// ---------------------------------------------------------------------- scales

/** Clean axis ticks from 0 up to at least `max`: { top, ticks }. */
export function niceTicks(max, target = 4) {
  const span = max > 0 ? max : 1;
  const raw = span / target;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * pow).find((v) => v >= raw - 1e-12);
  const count = Math.ceil(span / step - 1e-9);
  const ticks = [];
  for (let i = 0; i <= count; i++) ticks.push(+(i * step).toPrecision(12));
  return { top: ticks[ticks.length - 1], ticks };
}

const TIME_STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200];

/** Tick positions in ms for an elapsed-time axis ending at `maxMs`. */
export function timeTicks(maxMs, target = 5) {
  const seconds = maxMs / 1000;
  const step = TIME_STEPS.find((v) => seconds / v <= target) || Math.ceil(seconds / target / 3600) * 3600;
  const ticks = [];
  for (let v = 0; v <= seconds + 1e-9; v += step) ticks.push(v * 1000);
  return ticks;
}
