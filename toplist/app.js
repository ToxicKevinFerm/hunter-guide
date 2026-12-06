// Toplist: every pre-raid BiS set ranked by DPS for one fight length and one number of targets, and a Score tab that
// ranks them over all nine runs; Improved Tracking off (a boss with no creature type) or on (a Humanoid boss, the
// guide's tree with Improved Tracking 5/5). The runs come from data.js (window.TOPLIST, written by toplist_runs.py and
// toplist_tracked.py): one Target ± sim per set, fight and tracking, and its WoWSims share link. Weaves, turrets and
// melee sets that rank next to each other fold under the best of them.
const T = window.TOPLIST;
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const KEYS = T.durations.flatMap(d => T.targets.map(n => `${d / 60}m${n}t`));

const state = { tab: 'list', len: 3, targets: 1, track: 0, open: new Set() };
const hash = new URLSearchParams(location.hash.slice(1));
if (hash.get('tab') === 'score') state.tab = 'score';
if (['1', '3', '5'].includes(hash.get('len'))) state.len = +hash.get('len');
if (['1', '3', '5'].includes(hash.get('targets'))) state.targets = +hash.get('targets');
if (hash.get('track') === '1') state.track = 1;

// A run as the toggle shows it: its DPS, ± and link with Improved Tracking off or on.
const run = r => (state.track ? { dps: r.tdps, pm: r.tpm, link: r.tlink } : { dps: r.dps, pm: r.pm, link: r.link });

// Each set's page on the pre-raid BiS page: playstyle, spec, budget and reputation in its hash.
// MM weave has no page of its own: it wears the MM + pet sets.
const PAGE = { weave: ['weave', 'max'], nweave: ['weave', 'normal'], mmweave: ['turret', 'mmpet'], turret: ['turret', 'mm'],
  mmpet: ['turret', 'mmpet'], bmturret: ['turret', 'bm'], melee: ['melee', 'pet'], meleelw: ['melee', 'lw'] };
const bisHref = s => {
  const [ps, spec] = PAGE[s.ps];
  const tier = s.tier === 'cheap' ? 'tier=cheap' : `tier=max&rep=${s.tier === 'max-av' ? 'av' : 'darkspear'}`;
  return `../prebis-new/#tab=gear&ps=${ps}&spec=${spec}&${tier}`;
};

// Score: every run counts the same. A set's DPS as a share of the best set in that run, averaged over the nine runs
// (100 = the best set in every run); Total is the nine runs' DPS added up.
function scores() {
  const out = Object.fromEntries(T.sets.map(s => [s.id, { share: 0, total: 0, firsts: 0 }]));
  for (const k of KEYS) {
    const runs = T.runs[k];
    const best = Math.max(...T.sets.map(s => run(runs[s.id]).dps));
    for (const s of T.sets) {
      const dps = run(runs[s.id]).dps;
      out[s.id].share += dps / best;
      out[s.id].total += dps;
      if (dps === best) out[s.id].firsts += 1;
    }
  }
  for (const v of Object.values(out)) v.score = (100 * v.share) / KEYS.length;
  return out;
}

// A set's family is the first word of its name: Weave (Max, Normal, MM), Turret (MM, MM + pet, BM) or Melee.
const family = r => r.title.split(' · ')[0];

// Runs of rows from one family, in rank order: [[row, row], [row], ...].
function folds(rows) {
  const out = [];
  for (const r of rows) {
    const last = out[out.length - 1];
    if (last && family(last[0]) === family(r)) last.push(r);
    else out.push([r]);
  }
  return out;
}

// The table body: each run's best row, then the rest of the run folded under it until its button opens them.
function body(rows, cells) {
  let i = 0;
  return folds(rows).map(run => run.map((r, j) => {
    const n = i++;
    const open = state.open.has(run[0].id);
    const cls = [n === 0 ? 'best' : '', j ? 'sub' : '', j === run.length - 1 && j ? 'last' : ''].filter(Boolean).join(' ');
    const btn = !j && run.length > 1
      ? `<button type="button" class="fold" data-fold="${esc(r.id)}" aria-expanded="${open}" title="${esc(run.slice(1).map(x => x.title).join(' · '))}">${run.length - 1} more</button>`
      : '';
    return `<tr${cls ? ` class="${cls}"` : ''}${j && !open ? ' hidden' : ''}>${cells(r, n, btn)}</tr>`;
  }).join('')).join('');
}

const bar = (v, top) => `<span class="dbar"><i style="width:${Math.max(0, Math.min(100, (100 * v) / top)).toFixed(1)}%"></i></span>`;
const setCell = (r, top, v, btn = '') => `<td class="c-set"><a href="${bisHref(r)}">${esc(r.title)}</a>${btn}<small>${esc(r.build)} · ${esc(r.rotation)}</small>${bar(v, top).replace('dbar', 'dbar under')}</td>`;
const how = () => (state.track
  ? 'Improved Tracking on: a Humanoid boss (every target) and the guide\'s tree with Improved Tracking 5/5; no set wears an item with a Humanoid bonus, so the gain is the talent\'s alone. BM does not take it.'
  : 'Improved Tracking off: a boss with no creature type and no biome, so the talent does nothing.');

function seg(id, key, values, label) {
  $(id).innerHTML = values.map(v => `<button type="button" data-${key}="${v}" aria-pressed="${state[key] === v}">${label(v)}</button>`).join('');
}

function renderList() {
  const runs = T.runs[`${state.len}m${state.targets}t`];
  const rows = T.sets.map(s => ({ ...s, ...run(runs[s.id]) })).sort((a, b) => b.dps - a.dps);
  const top = rows[0].dps;
  $('list').innerHTML = `<table class="bt tl">
    <colgroup><col class="w-n"><col class="w-set"><col class="w-bar"><col class="w-dps"><col class="w-gap"><col class="w-run"></colgroup>
    <thead><tr><th class="c-n">#</th><th>Set</th><th class="c-bar"></th><th class="c-d">DPS</th><th class="c-gap">vs #1</th><th class="c-run">Run</th></tr></thead>
    <tbody>${body(rows, (r, i, btn) => `
      <td class="c-n">${i + 1}</td>
      ${setCell(r, top, r.dps, btn)}
      <td class="c-bar">${bar(r.dps, top)}</td>
      <td class="c-d"><b>${r.dps.toFixed(0)}</b> <small>±${r.pm.toFixed(1)}</small></td>
      <td class="c-gap">${i ? `−${(top - r.dps).toFixed(0)}` : ''}</td>
      <td class="c-run"><a href="${esc(r.link)}" target="_blank" rel="noopener" title="Open this run in WoWSims">Sim ↗</a></td>`)}</tbody></table>`;
  $('note').textContent = `One sim per set and fight at Target ± ${T.targetPct}% on WoWSims Forever (${simOn()}), ` +
    `the sets as the pre-raid BiS page has them; more targets are copies of the boss. ${how()} On more targets every ` +
    'rotation uses its multi-target rows (Multi-Shot first, Serpent Sting on up to three targets, Volley, Explosive Trap ' +
    `in melee). ${MMWEAVE} Weaves, turrets and melee sets that rank next to each other fold under the best of them. Sim opens the ` +
    'same run in WoWSims.';
}

// The sim and the rotations the runs come from.
const simOn = () => `master ${T.master}, ${T.rotations ? `rotations of ${T.rotations}` : T.date}`;
const MMWEAVE = 'Weave · MM + pet is the MM + pet set weaving: the Normal weave, with Sniper Shot when Aimed Shot and ' +
  'Arcane Shot are cooling; it has no page of its own, so its name opens the MM + pet sets.';

function renderScore() {
  const S = scores();
  const rows = T.sets.map(s => ({ ...s, ...S[s.id] })).sort((a, b) => b.score - a.score);
  const top = rows[0].score;
  $('list').innerHTML = `<table class="bt tl sc">
    <colgroup><col class="w-n"><col class="w-set"><col class="w-bar"><col class="w-score"><col class="w-total"><col class="w-firsts"></colgroup>
    <thead><tr><th class="c-n">#</th><th>Set</th><th class="c-bar"></th><th class="c-d">Score</th><th class="c-gap c-total">Total DPS</th><th class="c-gap c-firsts" title="Runs this set tops">Firsts</th></tr></thead>
    <tbody>${body(rows, (r, i, btn) => `
      <td class="c-n">${i + 1}</td>
      ${setCell(r, top, r.score, btn)}
      <td class="c-bar">${bar(r.score, top)}</td>
      <td class="c-d"><b>${r.score.toFixed(1)}</b></td>
      <td class="c-gap c-total">${Math.round(r.total).toLocaleString('en-US')}</td>
      <td class="c-gap c-firsts">${r.firsts || ''}</td>`)}</tbody></table>`;
  $('note').textContent = 'Score: every one of the nine runs (1, 3 and 5 minutes against 1, 3 and 5 targets) counts the same. ' +
    'Each run gives a set its DPS as a share of the best set in that run; the score is the average, so 100 means the best ' +
    'set in every run. Total DPS is the nine runs added up, where the 3 and 5 target runs weigh more. Firsts: the runs a set ' +
    `tops. ${how()} Same sims as the Toplist tab (Target ± ${T.targetPct}%, ${simOn()}).`;
}

function render() {
  document.querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === state.tab)));
  seg('len', 'len', T.durations.map(d => d / 60), v => `${v} min`);
  seg('targets', 'targets', T.targets, v => (v === 1 ? '1 target' : `${v} targets`));
  seg('track', 'track', [0, 1], v => (v ? 'On' : 'Off'));
  $('lengroup').hidden = $('targetsgroup').hidden = state.tab === 'score';
  if (state.tab === 'score') renderScore();
  else renderList();
  const tr = state.track ? '&track=1' : '';
  history.replaceState(null, '', state.tab === 'score' ? `#tab=score${tr}` : `#len=${state.len}&targets=${state.targets}${tr}`);
}

document.addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.dataset.fold) {
    const id = b.dataset.fold;
    if (!state.open.delete(id)) state.open.add(id);
  } else if (b.dataset.tab) state.tab = b.dataset.tab;
  else if (b.dataset.len) state.len = +b.dataset.len;
  else if (b.dataset.targets) state.targets = +b.dataset.targets;
  else if (b.dataset.track !== undefined) state.track = +b.dataset.track;
  else return;
  render();
});
render();
