// Checks the dashboard's page logic (waa/dashboard/static/model.js) without a browser.
// Run by tests/test_dashboard.py:
//
//     node tests/dashboard_model_check.mjs <model.js> <events.jsonl> <score.json>
//
// <events.jsonl> is what waa.dashboard.demo.play_all writes: a one-shot run, then a team run.
// <score.json> is the server's /api/score answer for that folder (the demo's made-up score).
import assert from 'node:assert/strict';
import fs from 'node:fs';

const [modelPath, eventsPath, scorePath] = process.argv.slice(2);
// Loaded from source so this also works on Node 18, which would read a bare .js file as CommonJS.
const model = await import('data:text/javascript,' + encodeURIComponent(fs.readFileSync(modelPath, 'utf8')));
const { summarize, splitRuns, describe, isProblem, groupOf, shortModel, modelLabel, scoreView, tsMs } = model;

const events = fs.readFileSync(eventsPath, 'utf8').split('\n').filter(Boolean).map((line) => JSON.parse(line));
const near = (a, b, what) => assert.ok(Math.abs(a - b) < 1e-6, `${what}: ${a} != ${b}`);
const SONNET = 'us.anthropic.claude-sonnet-4-6';
const HAIKU = 'us.anthropic.claude-haiku-4-5-20251001-v1:0';

// ------------------------------------------------------------ runs in one file
const runs = splitRuns(events);
assert.equal(runs.length, 2);
assert.deepEqual(runs.map((r) => [r.oneshot, r.team]), [[true, false], [false, true]]);
const [oneshot, team] = runs.map((r) => r.events);

// ------------------------------------------------------------------- one-shot
// Its llm_response has no usage; tokens and cost arrive with run_end.
{
  const s = summarize(oneshot);
  const reported = oneshot.at(-1).data.usage;
  assert.equal(oneshot.at(-1).type, 'run_end');
  assert.ok(reported.cost_usd > 0);
  assert.deepEqual([s.oneshot, s.team, s.finished], [true, false, true]);
  near(s.cost, reported.cost_usd, 'one-shot cost');
  assert.equal(s.inputTokens, reported.input_tokens);
  assert.equal(s.outputTokens, reported.output_tokens);
  assert.equal(s.llmCalls, 1);
  assert.equal(s.calls.length, 1);
  near(s.calls[0].total, s.cost, 'one-shot running total');
  near(s.spans[0].cost, s.cost, 'one-shot span cost');
  assert.deepEqual(s.roles.map((r) => [r.role, r.calls, r.model]), [['oneshot', 1, SONNET]]);
  assert.deepEqual(s.models, [SONNET]);
  assert.deepEqual(modelLabel(s), { text: 'claude-sonnet-4-6', title: SONNET });   // header label
  assert.equal(summarize(oneshot.slice(0, -1)).cost, 0);      // not known until the run ends
}

// ----------------------------------------------------------------------- team
{
  const s = summarize(team);
  const end = team.at(-1).data;
  assert.deepEqual([s.team, s.oneshot, s.finished], [true, false, true]);
  near(s.cost, end.usage_total.cost_usd, 'team cost');
  assert.equal(s.llmCalls, team.filter((e) => e.type === 'llm_response').length);

  // Reviewer v2: checks per review, and the review that returned no verdict.
  assert.equal(s.reviewerVersion, 2);
  assert.deepEqual([s.reviews, s.rejects, s.noVerdicts], [6, 3, 1]);
  assert.deepEqual([s.checks, s.checksFailed], [12, 3]);
  const [t1, t2] = s.tasks;
  assert.deepEqual(t1.verdicts[0].checks.map((c) => c.result), ['pass', 'fail', 'fail']);
  assert.ok(t1.verdicts[0].checks.every((c) => c.rule && c.method && c.evidence));
  assert.deepEqual(t1.verdicts[1].checks.map((c) => c.result), ['pass', 'pass', 'pass']);
  assert.deepEqual([t2.verdicts[0].verdict, t2.verdicts[0].malformed, t2.verdicts[0].checks.length], ['REJECT', true, 0]);
  assert.equal(t2.verdicts[1].malformed, false);
  assert.ok(s.tasks.every((t) => t.status === 'approved'));

  // Per-role models and cost; the memory call is counted but belongs to no agent run.
  assert.deepEqual(s.roles.map((r) => r.role), ['planner', 'coder', 'reviewer', 'memory']);
  const byRole = Object.fromEntries(s.roles.map((r) => [r.role, r]));
  assert.deepEqual([byRole.planner.model, byRole.coder.model, byRole.reviewer.model], [SONNET, HAIKU, SONNET]);
  assert.deepEqual([...s.models].sort(), [HAIKU, SONNET].sort());
  const label = modelLabel(s);                                // header label, roles on two models
  assert.equal(label.text, 'claude-sonnet-4-6 + claude-haiku-4-5');
  assert.match(label.title, new RegExp(`planner: ${SONNET}, coder: ${HAIKU}, reviewer: ${SONNET}`));
  for (const [role, usage] of Object.entries(end.usage_by_role)) {
    near(byRole[role].cost, usage.cost_usd, `${role} cost`);
    assert.equal(byRole[role].calls, usage.calls, `${role} calls`);
  }
  assert.equal(s.spans.reduce((n, span) => n + span.calls, 0), s.llmCalls - byRole.memory.calls);
  near(s.spans.reduce((n, span) => n + span.cost, 0), s.cost - byRole.memory.cost, 'cost inside agent runs');

  // Memory: lessons given to the run and lessons learned from it.
  assert.deepEqual([s.memory.used, s.memory.storedSeen], [true, true]);
  assert.equal(s.memory.retrievals.length, 1);
  assert.equal(s.memory.retrievals[0].lessons.length, 2);
  assert.equal(s.memory.stored.length, 2);
  assert.ok(s.memory.stored.every((l) => l.text && l.scope && l.tags.length));

  // The coder's model is known from the team config before the coder has finished a run.
  const firstCoderCall = team.findIndex((e) => e.type === 'llm_response' && e.role === 'coder');
  const early = summarize(team.slice(0, firstCoderCall + 1));
  assert.equal(early.roles.find((r) => r.role === 'coder').model, HAIKU);
}

// ---------------------------------------------------- replay and the timeline
for (const run of [oneshot, team]) {
  let previous = 0;
  for (let cursor = 0; cursor <= run.length; cursor++) {       // every scrubber position
    const s = summarize(run.slice(0, cursor));
    assert.ok(s.cost >= previous - 1e-9, `cost went down at event ${cursor}`);
    previous = s.cost;
    if (s.calls.length) near(s.calls.at(-1).total, s.cost, `running total at event ${cursor}`);
  }
  for (const ev of run) {
    const text = describe(ev);
    assert.ok(text && !/undefined|\[object/.test(text), `${ev.type}: ${text}`);
  }
}
const line = (type, pick = () => true) => describe(team.find((e) => e.type === type && pick(e)));
assert.match(line('team_start'), /reviewer v2, coder on claude-haiku-4-5/);
assert.match(line('memory_retrieved'), /Retrieved 2 lessons/);
assert.match(line('memory_stored'), /Stored 2 new lessons/);
assert.match(line('review_verdict'), /^Rejected: .*\(2 issues, 1 of 3 checks passed\)$/);
assert.match(line('review_verdict', (e) => e.data.malformed), /^Rejected, no verdict returned/);
assert.match(describe(oneshot.find((e) => e.type === 'run_start')), /one-shot/);
assert.match(describe(oneshot.find((e) => e.type === 'llm_response')), /characters/);
assert.ok(isProblem(team.find((e) => e.type === 'review_verdict' && e.data.malformed)));

// ------------------------------------------------------------------ edge cases
const ev = (type, role, data = {}, extra = {}) => ({ run_id: 'x', type, role, task_id: null, round: null, data, ...extra });
const usage = { input_tokens: 100, output_tokens: 10, cost_usd: 0.5 };

{ // An ordinary agent run reports usage on each call and again in run_end: count it once.
  const s = summarize([
    ev('run_start', 'agent'), ev('llm_response', 'agent', { usage }), ev('llm_response', 'agent', { usage }),
    ev('run_end', 'agent', { usage: { calls: 2, input_tokens: 200, output_tokens: 20, cost_usd: 1, model: 'm' } }),
  ]);
  assert.deepEqual([s.cost, s.inputTokens, s.outputTokens, s.llmCalls], [1, 200, 20, 2]);
  assert.equal(s.roles[0].model, 'm');
}
{ // A run that reports usage but logged no model call at all still shows its cost.
  const s = summarize([ev('run_start', 'oneshot', { mode: 'oneshot' }),
    ev('run_end', 'oneshot', { usage: { calls: 1, input_tokens: 7, output_tokens: 3, cost_usd: 0.25 } })]);
  assert.deepEqual([s.cost, s.llmCalls, s.calls.length, s.inputTokens + s.outputTokens], [0.25, 1, 1, 10]);
}
{ // Reviewer v1 (no checks), a v1 review with no verdict, and a check that is neither pass nor fail.
  const s = summarize([
    ev('team_start', 'orchestrator', { config: {} }),
    ev('review_verdict', 'reviewer', { verdict: 'REJECT', summary: 'x', issues: [] }, { task_id: 1, round: 1 }),
    ev('review_verdict', 'reviewer', { verdict: 'APPROVE', summary: '', issues: [], malformed: true }, { task_id: 1, round: 2 }),
    ev('review_verdict', 'reviewer', { verdict: 'APPROVE', checks: [{ rule: 'r', result: 'Skipped' }, 'junk', null] }, { task_id: 1, round: 3 }),
  ]);
  assert.deepEqual([s.reviewerVersion, s.checks, s.checksFailed, s.noVerdicts], [null, 1, 0, 1]);
  assert.deepEqual(s.tasks[0].verdicts.map((v) => v.checks.length), [0, 0, 1]);
  assert.equal(s.tasks[0].verdicts[2].checks[0].result, 'Skipped');
  assert.match(describe(ev('review_verdict', 'reviewer', { verdict: 'APPROVE', summary: '', malformed: true })), /^Approved by default/);
  assert.ok(isProblem(ev('review_verdict', 'reviewer', { verdict: 'APPROVE', malformed: true })));
  assert.ok(!isProblem(ev('review_verdict', 'reviewer', { verdict: 'APPROVE' })));
}
{ // Memory with nothing to give, lessons as bare strings, and an event type the page has no panel for.
  const s = summarize([ev('memory_retrieved', 'agent', { query: 'q', lessons: [] }), ev('memory_stored', 'memory', { lessons: ['plain'] }),
    ev('screenshot', 'coder', { path: 'a.png' })]);
  assert.deepEqual([s.memory.used, s.memory.retrievals[0].lessons.length, s.memory.stored[0].text], [true, 0, 'plain']);
  assert.match(describe(ev('memory_retrieved', 'agent', { lessons: [] })), /^No lessons/);
  assert.equal(groupOf('screenshot'), 'other');
  assert.equal(summarize([]).memory.used, false);
}
assert.equal(shortModel(HAIKU), 'claude-haiku-4-5');
assert.equal(shortModel(SONNET), 'claude-sonnet-4-6');
assert.equal(shortModel('mock'), 'mock');
assert.equal(modelLabel(summarize([])), null);                 // nothing named a model yet

// ----------------------------------------------------------------- final score
{
  const score = JSON.parse(fs.readFileSync(scorePath, 'utf8'));
  const lastMs = tsMs(events.at(-1));
  const view = scoreView(score, lastMs);                       // scored after the folder's last event
  assert.equal(view.state, 'scored');
  assert.equal(view.stale, false);
  assert.equal(view.hasHidden, true);
  assert.deepEqual(view.sets.map((s) => [s.label, s.headline, s.clean]),
    [['Hidden tests', '13 of 15 passed', false], ['Visible tests', '8 of 8 passed', true]]);
  assert.deepEqual(view.sets[0].parts, ['API 7 of 8', 'UI 6 of 7']);
  assert.deepEqual(view.sets[0].failures.map((f) => f.kind), ['API', 'UI']);
  assert.match(view.sets[0].failures[0].detail, /Expected: 400 · Received: 201/);

  assert.equal(scoreView(score, score.scored_at + 1).stale, true);   // an event after scoring: out of date
  assert.equal(scoreView(score, null).stale, false);
  assert.deepEqual(scoreView(null), { state: 'loading' });
  assert.deepEqual(scoreView({ scored: false, command: 'python x' }), { state: 'unscored', command: 'python x', synthetic: false });
  assert.equal(scoreView({ ...score, synthetic: true }).synthetic, true);

  // a test file that could not load, and a kind of test that never ran, are not a clean pass
  const rough = scoreView({ scored: true, scored_at: 5, command: 'c', sets: [
    { set: 'hidden', passed: 0, failed: 0, total: 0, broken: 1, failures: [{ kind: 'api', title: 'The test file could not run', broken: true }],
      parts: [{ kind: 'api', ran: true, passed: 0, failed: 0, broken: 1 }, { kind: 'ui', ran: false, passed: 0, failed: 0, broken: 0, note: 'did not run' }] },
    { set: 'visible', passed: 5, failed: 0, total: 5, broken: 0, failures: [],
      parts: [{ kind: 'api', ran: true, passed: 5, failed: 0, broken: 0 }, { kind: 'ui', ran: false, passed: 0, failed: 0, broken: 0, note: 'did not run' }] }] });
  assert.deepEqual(rough.sets.map((s) => [s.headline, s.clean]), [['No test ran', false], ['5 of 5 passed', false]]);
  assert.deepEqual(rough.sets[0].parts, ['API 0 of 0, 1 test file could not run', 'UI did not run']);
  assert.equal(scoreView({ scored: true, scored_at: 5, command: 'c', sets: [rough.sets[1]].map(() => (
    { set: 'visible', passed: 1, failed: 0, total: 1, broken: 0, failures: [], parts: [] })) }).hasHidden, false);
}

console.log('dashboard model: ok');
