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
const { summarize, splitRuns, describe, isProblem, groupOf, shortModel, modelLabel, scoreView, tsMs, who, roleOf, visionHeadline } = model;

const events = fs.readFileSync(eventsPath, 'utf8').split('\n').filter(Boolean).map((line) => JSON.parse(line));
const near = (a, b, what) => assert.ok(Math.abs(a - b) < 1e-6, `${what}: ${a} != ${b}`);
const SONNET = 'us.anthropic.claude-sonnet-4-6';
const HAIKU = 'us.anthropic.claude-haiku-4-5-20251001-v1:0';

// ------------------------------------------------------------ runs in one file
const runs = splitRuns(events);
assert.equal(runs.length, 2);
assert.deepEqual(runs.map((r) => [r.oneshot, r.team]), [[true, false], [false, true]]);
const [oneshot, team] = runs.map((r) => r.events);
assert.deepEqual(runs.map((r) => r.startMs), [tsMs(oneshot[0]), tsMs(team[0])], 'a run starts at its first event');
assert.equal(splitRuns([{ run_id: 'a', type: 'run_start' }])[0].startMs, null, 'no timestamp, no start');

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
{ // Memory with nothing to give, lessons as bare strings, and an event type with no timeline group of its own.
  const s = summarize([ev('memory_retrieved', 'agent', { query: 'q', lessons: [] }), ev('memory_stored', 'memory', { lessons: ['plain'] }),
    ev('screenshot', 'coder', { path: 'a.png' })]);
  assert.deepEqual([s.memory.used, s.memory.retrievals[0].lessons.length, s.memory.stored[0].text], [true, 0, 'plain']);
  assert.match(describe(ev('memory_retrieved', 'agent', { lessons: [] })), /^No lessons/);
  assert.deepEqual(['screenshot', 'visual_check', 'memory_stored', 'a_type_added_later'].map(groupOf), ['vision', 'vision', 'other', 'other']);
  assert.equal(summarize([]).memory.used, false);
}

// ---------------------------------------------------------------------- vision
// Shapes as the vision gate writes them (waa/vision_gate.py): one screenshot per image, then
// one visual_check per review. The critic's calls write no llm_response and are not in the
// agent's run_end usage, so visual_check.usage is the only place its cost appears.
{
  const shot = (check, width) => ev('screenshot', 'agent', {
    path: `.waa/shots/r${check}_board_${width}_1.png`, url: 'http://localhost:3000/',
    viewport: { width, height: 800 }, view: 'board', width, tile: 1, tiles: 1, check });
  const critic = { model: HAIKU, calls: 3, input_tokens: 8000, output_tokens: 1700, cost_usd: 0.0169 };
  const high = { severity: 'high', view: 'board', selector: '.card-title', what: 'Titles are covered', how_to_fix: 'Stack them' };
  const run = [
    ev('run_start', 'agent'), ev('llm_response', 'agent', { usage }),
    shot(1, 1280), shot(1, 800),
    ev('visual_check', 'agent', { check: 1, turn: 29, verdict: 'fail', rejected: true, issues: [high], sec: 17.2, usage: critic,
      shots: ['.waa/shots/r1_board_1280_1.png', '.waa/shots/r1_board_800_1.png'] }),
    ev('llm_response', 'agent', { usage }),
    shot(2, 1280),
    ev('visual_check', 'agent', { check: 2, turn: 39, verdict: 'pass', rejected: false, issues: [{ severity: 'medium', what: 'm' }], sec: 11,
      usage: { ...critic, calls: 2, cost_usd: 0.0158 }, shots: ['.waa/shots/r2_board_1280_1.png'] }),
    ev('run_end', 'agent', { usage: { calls: 2, input_tokens: 200, output_tokens: 20, cost_usd: 1, model: HAIKU } }),
  ];
  const s = summarize(run);

  // Cost: the agent's two calls plus both reviews, the critic as its own role.
  near(s.cost, 1 + 0.0169 + 0.0158, 'agent and critic cost');
  assert.deepEqual([s.llmCalls, s.inputTokens, s.outputTokens], [2 + 5, 200 + 16000, 20 + 3400]);
  assert.deepEqual(s.roles.map((r) => [r.role, r.calls, r.model]), [['agent', 2, HAIKU], ['vision', 5, HAIKU]]);
  near(s.roles[1].cost, 0.0169 + 0.0158, 'critic cost');
  assert.deepEqual(s.calls.map((c) => c.role), ['agent', 'vision', 'agent', 'vision']);   // one step per review
  assert.equal(who({ role: s.calls[3].role, check: s.calls[3].check }), 'vision · review 2');
  // The gate writes its events with the agent's role; the timeline shows who did the work.
  assert.deepEqual(['screenshot', 'visual_check', 'tool_call'].map((type) => roleOf({ role: 'agent', type })), ['vision', 'vision', 'agent']);
  assert.equal(who({ role: 'agent', type: 'visual_check' }), 'vision');
  near(s.spans[0].cost, 1, 'the agent run itself');
  let previous = 0;
  for (let cursor = 0; cursor <= run.length; cursor++) {       // every scrubber position
    const at = summarize(run.slice(0, cursor));
    assert.ok(at.cost >= previous - 1e-9, `vision: cost went down at event ${cursor}`);
    previous = at.cost;
    if (at.calls.length) near(at.calls.at(-1).total, at.cost, `vision: running total at event ${cursor}`);
  }

  // The card: reviews with their screenshots and issues.
  assert.deepEqual([s.vision.used, s.vision.sentBack], [true, 1]);
  assert.deepEqual(s.vision.checks.map((c) => [c.check, c.verdict, c.rejected, c.shots.length, c.turn]),
    [[1, 'fail', true, 2, 29], [2, 'pass', false, 1, 39]]);
  assert.deepEqual(s.vision.checks[0].shots[1],
    { path: '.waa/shots/r1_board_800_1.png', view: 'board', url: 'http://localhost:3000/', width: 800, tile: 1, tiles: 1 });
  assert.deepEqual(s.vision.checks[0].issues, [{ severity: 'high', view: 'board', selector: '.card-title', what: 'Titles are covered', fix: 'Stack them' }]);
  near(s.vision.checks[0].cost, 0.0169, 'cost of review 1');
  assert.equal(visionHeadline(s.vision), '2 reviews, agent sent back once, latest review passed');

  // Live: the screenshots of review 2 are there before its verdict is.
  const mid = summarize(run.slice(0, 7));
  assert.deepEqual(mid.vision.checks.map((c) => [c.verdict, c.shots.length]), [['fail', 2], [null, 1]]);
  assert.equal(visionHeadline(mid.vision), '2 reviews, agent sent back once, latest review failed');
  near(mid.cost, 1 + 0.0169, 'cost before review 2 returns');
  assert.equal(summarize(run.slice(0, 2)).vision.used, false);                 // card stays hidden until the gate fires
  assert.equal(summarize(run.slice(0, 3)).vision.checks[0].verdict, null);
  assert.equal(visionHeadline(summarize(run.slice(0, 3)).vision), '1 review, agent not sent back, no verdict yet');

  // Timeline text.
  assert.equal(describe(run[2]), 'Screenshot for visual review 1: view "board", 1280px wide');
  assert.equal(describe(run[4]), 'Visual review 1 failed, agent sent back (1 issue, 1 high, 2 screenshots, $0.017)');
  assert.equal(describe(run[7]), 'Visual review 2 passed (1 issue, 0 high, 1 screenshot, $0.016)');
  assert.deepEqual([isProblem(run[4]), isProblem(run[7]), isProblem(run[2])], [true, false, false]);
  assert.match(describe(ev('screenshot', 'agent', { path: 'a.png', tile: 2, tiles: 3, check: 1 })), /part 2 of 3/);

  // A review that could not run costs nothing and is not a verdict; the gate also stops
  // sending the agent back once its rounds are used up.
  const broken = ev('visual_check', 'agent', { check: 1, turn: 5, verdict: 'error', rejected: false, issues: [], shots: [], usage: {}, error: 'FileNotFoundError: no index.js to start' });
  const b = summarize([broken, ev('visual_check', 'agent', { check: 2, verdict: 'fail', rejected: false, issues: [high], usage: critic })]);
  assert.deepEqual(b.vision.checks.map((c) => [c.verdict, c.cost > 0]), [['error', false], ['fail', true]]);
  assert.equal(b.calls.length, 1);
  assert.equal(visionHeadline(b.vision), '2 reviews, agent not sent back, latest review failed');
  assert.equal(describe(broken), 'Visual review 1 could not run: FileNotFoundError: no index.js to start');
  assert.match(describe(ev('visual_check', 'agent', { check: 2, verdict: 'fail', rejected: false, issues: [high] })), /failed, agent not sent back \(1 issue, 1 high\)$/);
  assert.ok(isProblem(broken));
  assert.deepEqual(summarize([broken]).roles, []);

  // The older event shape in docs/EVENTS.md (no review number, one path on the verdict) still groups.
  const old = summarize([ev('screenshot', 'coder', { path: 'a.png', url: 'u' }), ev('visual_check', 'coder', { path: 'a.png', verdict: 'pass', issues: ['plain'] }),
    ev('screenshot', 'coder', { path: 'b.png' })]);
  assert.deepEqual(old.vision.checks.map((c) => [c.check, c.verdict, c.shots.map((x) => x.path)]), [[1, 'pass', ['a.png']], [2, null, ['b.png']]]);
  assert.equal(old.vision.checks[0].issues[0].what, 'plain');
  assert.equal(summarize([]).vision.used, false);
}

// ------------------------------------------------------------------ list price
// With the prompt cache on, cost_usd includes the cache discount, and a finished agent run
// and a vision review also report uncached_cost_usd: the same tokens at list price.
{
  const run = [
    ev('run_start', 'agent'), ev('llm_response', 'agent', { usage: { ...usage, cache_read_tokens: 90 } }),
    ev('visual_check', 'agent', { check: 1, verdict: 'pass', issues: [],       // a cache write costs more than list price
      usage: { calls: 1, input_tokens: 50, output_tokens: 5, cost_usd: 0.03, uncached_cost_usd: 0.025 } }),
    ev('run_end', 'agent', { usage: { calls: 1, input_tokens: 100, output_tokens: 10, cost_usd: 0.5, uncached_cost_usd: 3.4 } }),
  ];
  const s = summarize(run);
  near(s.cost, 0.53, 'cost with the cache discount');
  near(s.listCost, 3.4 + 0.025, 'list price');
  assert.deepEqual(s.roles.map((r) => [r.role, +r.listCost.toFixed(6)]), [['agent', 3.4], ['vision', 0.025]]);
  assert.equal(summarize(run.slice(0, 3)).listCost, null);     // the agent run is still open: its list price is not known yet
  const plain = summarize([ev('run_start', 'agent'), ev('llm_response', 'agent', { usage }), ev('run_end', 'agent', { usage })]);
  assert.deepEqual([plain.listCost, plain.roles[0].listCost], [null, null]);   // no cache, nothing to add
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
  assert.deepEqual(scoreView({ scored: false, command: 'python x' }), { state: 'unscored', command: 'python x', synthetic: false, app: true });
  assert.equal(scoreView({ scored: false, command: 'python x', app: false }).app, false);   // a record without the app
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

  // a vision task: the visual tests are a set of their own, between hidden and visible
  const ui = (passed, failed) => [{ kind: 'ui', ran: true, passed, failed, broken: 0 }];
  const vision = scoreView({ scored: true, scored_at: 5, command: 'c', sets: [
    { set: 'visual', passed: 0, failed: 3, total: 3, broken: 0, parts: ui(0, 3),
      failures: [{ kind: 'ui', title: 'the board is drawn', detail: 'Error: the canvas is empty', file: 'hidden/visual/ui.test.js' }] },
    { set: 'visible', passed: 26, failed: 0, total: 26, broken: 0, failures: [], parts: ui(26, 0) }] });
  assert.deepEqual(vision.sets.map((s) => [s.set, s.label, s.note, s.headline, s.clean]), [
    ['visual', 'Visual tests', 'hidden tests of how the page looks', '0 of 3 passed', false],
    ['visible', 'Visible tests', 'shipped with the task', '26 of 26 passed', true]]);
  assert.deepEqual(vision.sets[0].parts, ['UI 0 of 3']);
  assert.equal(vision.hasHidden, true);                        // the visual tests are hidden tests too
}

console.log('dashboard model: ok');
