#!/usr/bin/env python3
"""Writes RUNS_DIR/meta.json: the loadouts' facts and the guide's prose, from the runs in RUNS_DIR.

    python3 tools/make_meta.py RUNS_DIR FOREVER_CHECKOUT

RUNS_DIR holds <id>.guide.json per loadout, hit.json ({id: [melee %, ranged %]}) and, when measured, ep.json
({playstyle: {stat: value}}).
"""
import json, os, statistics, sys

R = sys.argv[1]
db = json.load(open(os.path.join(sys.argv[2], 'assets/database/db.json')))
NAME = {it['id']: it['name'] for it in db['items']}
SPEED = {it['id']: it.get('weaponSpeed', 0) for it in db['items']}
# <playstyle>-max is the Max set for a player exalted with Darkspear Raiders (Theramore), <playstyle>-max-av the one for a
# player exalted with Frostwolf Clan (Stormpike Guard) in Alterac Valley.
# mmpet-* is MM Turret with a pet (Raptor), meleelw-* SV Melee with no pet (Lone Wolf) (user, 2026-11-26).
PREFIXES = ['weave', 'nweave', 'turret', 'mmpet', 'bmturret', 'melee', 'meleelw']
IDS = [f'{p}-{t}' for p in PREFIXES for t in ('max', 'max-av', 'cheap')]
IDS = [i for i in IDS if os.path.exists(os.path.join(R, f'{i}.guide.json'))]
runs = {i: json.load(open(os.path.join(R, f'{i}.guide.json'))) for i in IDS}
hit = json.load(open(os.path.join(R, 'hit.json')))
IDS = [i for i in IDS if i in hit]  # a loadout whose run has not finished (no hit figure yet) is left out
runs = {i: runs[i] for i in IDS}
ep = json.load(open(os.path.join(R, 'ep.json'))) if os.path.exists(os.path.join(R, 'ep.json')) else {}
dps = {i: statistics.median(g['base'] for g in runs[i].values()) for i in IDS}
# The set's number with Ribbly's Quiver (14% ranged haste; user, 2026-11-26): dps_quiver.json holds each set's change from
# the 15% quiver the cards were run with, same seed. The cards' gaps are relative and stay.
if os.path.exists(os.path.join(R, 'dps_quiver.json')):
    for i, d in json.load(open(os.path.join(R, 'dps_quiver.json'))).items():
        if i in dps:
            dps[i] += d

# Build name and rotation per playstyle.
BUILDS = {
    'weave': ('SV Weave', 'Melee Weave (Max)'),
    'nweave': ('SV Weave', 'Melee Weave (Normal)'),
    'turret': ('MM', 'Turret'),
    'mmpet': ('MM with a pet', 'Turret'),
    'bmturret': ('BM', 'Turret (Hawks)'),
    'melee': ('SV Melee', 'Melee'),
    'meleelw': ('SV Melee, Lone Wolf', 'Melee'),
}
# The talents shown are the guide's trees (RUNS_DIR/talents.json): Improved Tracking is in every tree, though the sims
# run it at 0 (user, 2026-11-26: never counted). Older runs folders carry them in the run setups.
if os.path.exists(os.path.join(R, 'talents.json')):
    TALENTS = json.load(open(os.path.join(R, 'talents.json')))
else:
    TALENTS = {ps: json.load(open(os.path.join(R, f'{ps}.json')))['player']['talentsString'] for ps in BUILDS
               if os.path.exists(os.path.join(R, f'{ps}.json'))}
TITLES = {'weave': 'Weave', 'nweave': 'Weave · Normal', 'turret': 'Turret · MM', 'mmpet': 'Turret · MM + pet',
          'bmturret': 'Turret · BM', 'melee': 'Melee', 'meleelw': 'Melee · Lone Wolf'}
# Wowhead's Forever talent calculator reads a build as its hash version followed by the points per talent, trees in
# row and column order like the sim's. The version is "hashVersion" in nether.wowhead.com/forever/data/talents-classic;
# Wowhead converts links stamped with an older version when its trees change.
WOWHEAD_HASH_VERSION = 'vkndmh'
# WoWSims share links per loadout (aplkit link on each set's setup), when RUNS_DIR/links.txt has them: "<id> <url>".
LINKS = {}
if os.path.exists(os.path.join(R, 'links.txt')):
    LINKS = dict(line.split(None, 1) for line in open(os.path.join(R, 'links.txt')).read().split('\n') if line.strip())
# Improved Tracking counted (user, 2026-11-26): the same set on a boss of a creature type you track, Improved Tracking
# 5/5 against 0, both on that boss (tracking.json); shown in brackets beside the None boss number.
TRACK = json.load(open(os.path.join(R, 'tracking.json'))) if os.path.exists(os.path.join(R, 'tracking.json')) else {}
loadouts = {}
for i in IDS:
    ps, tier, *av = i.split('-')
    other = f"{ps}-{'cheap' if tier == 'max' else 'max'}"
    diff = dps[i] - dps.get(other, dps[i])
    b = BUILDS[ps]
    loadouts[i] = {
        'title': f"{TITLES[ps]} · {('Max · AV' if av else 'Max · Darkspear') if tier == 'max' else 'Cheap'}", 'build': b[0], 'talents': TALENTS[ps], 'rotation': b[1], 'dps': round(dps[i], 1),
        'hit': f"{hit[i][0]:g}% melee, {hit[i][1]:g}% ranged (cap 8%)",
        'vsOther': f"{'Cheap' if tier == 'max' else 'Max'} {dps.get(other, 0):.0f} ({diff:+.0f})",
        'talentLink': f"https://www.wowhead.com/forever/talent-calc/hunter/{WOWHEAD_HASH_VERSION}{TALENTS[ps]}",
        'simLink': LINKS.get(i, '').strip(),
    }
    if i in TRACK:
        loadouts[i]['dpsTracked'] = round(dps[i] + TRACK[i]['d'], 1)

def swapped(base, other):
    """The items set `other` wears that set `base` does not, in slot order."""
    a = json.load(open(os.path.join(R, f'{base}.gear.json'))); b = json.load(open(os.path.join(R, f'{other}.gear.json')))
    worn = {v[0] for v in a.values() if v and v[0]}
    names = [NAME[v[0]] for v in b.values() if v and v[0] and v[0] not in worn]
    return ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else ''.join(names)


NWEAVE_BLURB = ('Survival with Marksmanship, no pet (Lone Wolf), played with the Melee Weave (Normal) rotation: the shots '
                'come first, you walk in only once Aimed Shot and Arcane Shot are both cooling and Auto Shot has just gone '
                'off, and you stay while a melee cooldown comes up soon. Fewer trips than the max weave, and easier to play.')
nweave_html = ''
if 'nweave-max-av' in dps:
    def replaced(t):
        """'X for Y' per slot where the normal weave set `t` wears another item than the max weave one."""
        a = json.load(open(os.path.join(R, f'weave-{t}.gear.json'))); b = json.load(open(os.path.join(R, f'nweave-{t}.gear.json')))
        worn = {v[0] for v in a.values() if v and v[0]}
        out = [f"{NAME[v[0]]} for {NAME[a[s][0]]}" for s, v in b.items() if v and v[0] and v[0] not in worn]
        return ', '.join(out[:-1]) + ' and ' + out[-1] if len(out) > 1 else ''.join(out)
    by = {t: replaced(t) for t in ('max', 'max-av', 'cheap')}
    nw_swaps = (f"on both Max sets {by['max']}" if by['max'] == by['max-av'] else
                f"on Max · Darkspear {by['max']}, on Max · AV {by['max-av']}")
    nw_swaps += f"; on Cheap {by['cheap']}" if by['cheap'] else '. Cheap wears the same set for both'
    nweave_html = f"""<h3>Weave: max or normal</h3>
<p>Weave comes in two rotations, each with its own sets: pick Max weave or Normal weave under Rotation. The max weave
walks in after every Auto Shot and is the stronger, {dps['weave-max-av'] - dps['nweave-max-av']:.0f} DPS ahead on the AV
set ({dps['weave-max-av']:.0f} against {dps['nweave-max-av']:.0f}). The normal weave walks in only once Aimed Shot and
Arcane Shot are both cooling, and stays while a melee cooldown comes up soon. Its sets were searched on its own
rotation, with every two-hander and bow pair in the pool. They differ from the max weave sets in a few pieces:
{nw_swaps}. A two-hander still beats dual wield on the normal weave, by about 47 on Max.</p>"""


playstyles = [
    {'id': 'weave', 'short': 'Weave', 'name': 'Melee Weave',
     'blurb': 'Survival with Marksmanship, no pet (Lone Wolf). The two-hander and the bow are picked as a pair: each '
              'weave lasts as long as the slower swing.',
     # Weave comes as two rotations with their own sets: max weave (weave-*) and normal weave (nweave-*).
     'specLabel': 'Rotation',
     'specs': [{'id': 'max', 'short': 'Max weave', 'name': 'Melee Weave (Max): walk in after every Auto Shot',
                'title': 'Melee Weave', 'prefix': 'weave'},
               {'id': 'normal', 'short': 'Normal weave', 'title': 'Melee Weave · Normal', 'prefix': 'nweave',
                'name': 'Melee Weave (Normal): walk in only while the shots are cooling, stay for the melee cooldowns',
                'blurb': NWEAVE_BLURB}]},
    {'id': 'turret', 'short': 'Turret', 'name': 'Turret',
     'blurb': 'From range: Marksmanship with or without a pet, or Beast Mastery. The two-hander is only a stat stick. '
              'The bow is a slow one, practically the same as Eaglehorn Long Bow and ahead on trash you Volley: Deep '
              'Jungle Rifle on Marksmanship, Bloodseeker (a free quest reward) with a pet and on Beast Mastery. Pick a turret rotation: the Auto '
              'rotation weaves whenever a two-hander is equipped.',
     # Turret comes as three specs with their own sets: Marksmanship with no pet (turret-*), Marksmanship with a pet
     # (mmpet-*) and Beast Mastery (bmturret-*).
     'specLabel': 'Spec',
     'specs': [{'id': 'mm', 'short': 'MM', 'name': 'Marksmanship, no pet (Lone Wolf)', 'title': 'Turret · MM', 'prefix': 'turret'},
               {'id': 'mmpet', 'short': 'MM + pet', 'name': 'Marksmanship with a Raptor out', 'title': 'Turret · MM + pet',
                'prefix': 'mmpet',
                'blurb': 'Marksmanship from range with a Raptor out instead of Lone Wolf: the Lone Wolf point goes into '
                         'Efficiency and Barrage\'s two into Focused Fire. For when you want a pet anyway. The two-hander is only a stat stick and Bloodseeker is '
                         'the bow.'},
               {'id': 'bm', 'short': 'BM', 'name': 'Beast Mastery', 'title': 'Turret · BM', 'prefix': 'bmturret',
                'blurb': 'Beast Mastery from range with a Cat (Faster Attack II) and Summon Hawk (Turret (Hawks) rotation). The two-hander '
                         'is only a stat stick and Bloodseeker is the bow.'}]},
    {'id': 'melee', 'short': 'Melee', 'name': 'Survival Melee',
     'blurb': 'Dual wield in melee with hawks (Beast Mastery 16 / Survival 31). Crusader on the main hand; run out for '
              'Serpent Sting while Strider Kick speeds you up.',
     # Melee comes with a pet (melee-*) or without one, Lone Wolf (meleelw-*), each with its own sets.
     'specLabel': 'Pet',
     'specs': [{'id': 'pet', 'short': 'Raptor + hawks', 'name': 'A Raptor and Summon Hawk (Beast Mastery 16 / Survival 31)',
                'title': 'Melee', 'prefix': 'melee'},
               {'id': 'lw', 'short': 'Lone Wolf', 'name': 'No pet: Lone Wolf (Beast Mastery 5 / Marksmanship 15 / Survival 31)',
                'title': 'Melee · Lone Wolf', 'prefix': 'meleelw',
                'blurb': 'Dual wield in melee with no pet out (Lone Wolf): Deadly Aspects, Improved Stings and Careful Aim '
                         'carry the build. For fights where the pet dies or when you do not want one. Crusader on the main '
                         'hand; run out for Serpent Sting while Strider Kick speeds you up.'}]},
]

pairs = runs.get('weave-max', {}).get('weapons_ranged', {}).get('rows', [])
# The long fight toggles (<id>.long.json): the Beastmaster Armor pieces a 4-5 minute fight swaps in, and their gain.
LONG = {i: json.load(open(os.path.join(R, f'{i}.long.json'))) for i in IDS if os.path.exists(os.path.join(R, f'{i}.long.json'))}
def at(lf, t):
    return next(x['d'] for x in lf['at'] if x['t'] == t)
long_list = '; '.join(f"{loadouts[i]['title']}: {at(lf, '3 min'):+.0f} at 3 min, {at(lf, '4 min'):+.0f} at 4, {at(lf, '5 min'):+.0f} at 5"
                      for i, lf in LONG.items())
BM_WORN = {i: sum(1 for s, v in json.load(open(os.path.join(R, f'{i}.gear.json'))).items() if NAME.get(v[0], '').startswith('Beastmaster'))
           for i in IDS if i.startswith('bmturret')}
def swaps(t):
    mm = json.load(open(os.path.join(R, f'turret-{t}.gear.json'))); bm = json.load(open(os.path.join(R, f'bmturret-{t}.gear.json')))
    names = [NAME[bm[s][0]] for s in bm if bm[s][0] and bm[s][0] != mm.get(s, [0])[0]]
    return ', '.join(names[:-1]) + ' and ' + names[-1] if len(names) > 1 else ''.join(names)
bm_html = ''
if 'bmturret-max-av' in dps and 'turret-max-av' in dps and os.path.exists(os.path.join(R, 'bm', 'bmturret-max-av.long.draft.json')):
    bm_swaps = f"{swaps('max-av')} on Max; {swaps('cheap')} on Cheap"
    # The best Beastmaster four-piece on the BM turret AV set at each length (bm/long.py, not a toggle: it never gains).
    bm_long = {x['t']: x['d'] for x in json.load(open(os.path.join(R, 'bm', 'bmturret-max-av.long.draft.json')))['at']}
    _tl = sorted([('Beast Mastery', 'bmturret-max-av'), ('Marksmanship with a pet', 'mmpet-max-av'),
                  ('Marksmanship with Lone Wolf', 'turret-max-av')], key=lambda x: -dps.get(x[1], 0))
    _trk = [TRACK[l]['d'] for l in ('turret-max-av', 'mmpet-max-av') if l in TRACK]
    turret_order = (', '.join(f"{n} {dps[l]:.0f}" for n, l in _tl if l in dps)
                    + (f". Improved Tracking adds {min(_trk):.0f} to {max(_trk):.0f} to the two Marksmanship builds on a boss you "
                       f"track; Beast Mastery does not take it" if _trk else ''))
    bm_html = (f"""<h3>Turret: Marksmanship or Beast Mastery</h3>
<p>Turret comes in three specs, each with its own sets: pick one under Spec. On the AV set and this boss: {turret_order}.
Beast Mastery plays the Turret (Hawks) rotation with a Cat (Faster Attack II). Its sets were searched on its own build, with every
Beastmaster Armor combination in the pool, and differ from the Marksmanship ones in a few slots: {bm_swaps}. Four
Beastmaster pieces never pay on Beast Mastery, whose turret does not run dry: the best four-piece is still
{-bm_long['3 min']:.0f} behind at 3 minutes, {-bm_long['4 min']:.0f} at 4 and {-bm_long['5 min']:.0f} at 5 (Max · AV).</p>""")
long_html = ''
if LONG:
    long_html = f"""<h3>Long fights: Beastmaster Armor</h3>
<p>Beastmaster Armor, the hunter vendor set, gives +8 mana per 5 sec at three pieces and Sudden Insight, a mana proc on
5% of Auto Shots and white swings, at four. On a 3 minute boss no set runs dry, so the pieces cost more than their mana
is worth. Marksmanship turret runs low on mana past about three and a half minutes and Survival melee toward five, and
there four pieces pay; Beast Mastery turret never does. Those sets carry a Long fight (4–5 min) toggle in the character
window, which swaps the four pieces in: {long_list}. Weave
never gets there: its best four-piece is still 12–15 behind at 5 minutes.</p>"""


def tr(cells):
    return '<tr>' + ''.join(f'<td>{c}</td>' for c in cells) + '</tr>'


best_pair = json.load(open(os.path.join(R, 'weave-max.gear.json'))) if 'weave-max' in dps else None


def wname(i):
    return f"{NAME.get(i, i)} ({SPEED.get(i, 0):g} s)"


pair_rows = '' if not best_pair else tr([wname(best_pair['main_hand'][0]), wname(best_pair['ranged'][0]), 'worn']) + ''.join(
    tr([wname(r['move']['main_hand'][0]), wname(r['move']['ranged'][0]), f"{r['d']:+.1f} ± {r['m']:.1f}"])
    for r in pairs if r['move'].get('main_hand') and r['move'].get('ranged'))


ep_html = ''
if ep:
    # ep.json: the sim's own stat weights (gearkit epsim, core.StatWeights) in Agility, as the site's hunter EP is.
    stats = ['Agility', 'Strength', 'Intellect', 'Attack Power', 'Ranged Attack Power', 'Crit rating', 'Hit rating (under the cap)',
             'Haste rating', 'MP5', 'Main hand weapon DPS', 'Off hand weapon DPS', 'Ranged weapon DPS']
    cols = [c for c in [('weave', 'Weave'), ('nweave', 'Normal weave'), ('turret', 'MM Turret'), ('mmpet', 'MM + pet'),
                        ('bmturret', 'BM Turret'), ('melee', 'Melee'), ('meleelw', 'Lone Wolf melee')] if c[0] in ep]
    ep_html = ('<h3>What a point of each stat is worth</h3><p>The sim\'s own EP, its stat weights as the site runs them, on '
               'each playstyle\'s Max set, in Agility: Agility is 1. Hit is weighed under the cap. Item crit rating is 14 per '
               '1%, hit and haste rating 10 per 1%. Intellect counts twice: Careful Aim, which every build takes, turns each '
               'point into Attack Power and Ranged Attack Power, and it is mana. The MM Turret set runs short of mana, so '
               'Intellect and MP5 count more there.</p><p>These numbers hold for these sets only. EP changes with gear, '
               'talents, buffs and consumables, so for your own character run the stat weights in '
               '<a href="https://www.wowsims.com/forever/hunter/dps/" target="_blank" rel="noopener">the sim</a>.</p>'
               '<table><thead><tr><th>Stat</th>'
               + ''.join(f'<th>{n}</th>' for _, n in cols) + '</tr></thead><tbody>'
               + ''.join(tr([s] + [f"{ep.get(p, {}).get(s, 0):.2f}" for p, _ in cols]) for s in stats)
               + '</tbody></table>')

# The sims' master and date, for the Method and the footer.
MASTER, DATE = '67cdbdea0d', '2026-12-05'
# --- 2026-11-26: the How to gear and Method prose, its numbers read from the runs. ---
def gear_of(lid):
    return json.load(open(os.path.join(R, f'{lid}.gear.json')))


def nm(i):
    return NAME.get(i, str(i))


def card(lid, g):
    return (runs.get(lid, {}).get(g) or {}).get('rows') or []


def gap_of(lid, g, iid):
    """The Δ of the first row of card g on loadout lid that wears item iid, or None."""
    return next((r['d'] for r in card(lid, g) if any(v and v[0] == iid for v in r['move'].values())), None)


def first_other(lid, g, slot):
    """The best row of card g whose item in `slot` is not the set's own."""
    own = (gear_of(lid).get(slot) or [0])[0]
    return next((r for r in card(lid, g) if (r['move'].get(slot) or [0])[0] not in (0, own)), None)


def names_of(move):
    return ' with '.join(nm(v[0]) for v in move.values() if v and v[0])


def span(vals, unit=''):
    vals = [v for v in vals if v is not None]
    if not vals:
        return ''
    lo, hi = min(vals), max(vals)
    return f'{lo:.0f}{unit}' if round(lo) == round(hi) else f'{lo:.0f}–{hi:.0f}{unit}'


def listing(xs):
    xs = [x for x in xs if x]
    return ', '.join(xs[:-1]) + ' and ' + xs[-1] if len(xs) > 1 else ''.join(xs)


ENCH = json.load(open(os.path.join(R, 'ench.json'))) if os.path.exists(os.path.join(R, 'ench.json')) else {}
FOOD = json.load(open(os.path.join(R, 'foodcheck.json'))) if os.path.exists(os.path.join(R, 'foodcheck.json')) else {}
PSNAME = {'weave': 'weave', 'nweave': 'normal weave', 'turret': 'MM turret', 'mmpet': 'MM with a pet', 'bmturret': 'BM turret',
          'melee': 'melee', 'meleelw': 'Lone Wolf melee'}
EAGLEHORN, TRIDENT = 13023, 279910

kpis = ['<div class="kpi"><b>8% hit</b><span>The cap against a level 63 boss, melee and ranged. Surefooted counts.</span></div>',
        '<div class="kpi"><b>Agility</b><span>The best stat for every playstyle; weave values it most.</span></div>']
if best_pair:
    kpis.append(f'<div class="kpi"><b>Pair the weapons</b><span>Weave: pick the two-hander and the bow together '
                f'({nm(best_pair["main_hand"][0])} + {nm(best_pair["ranged"][0])} on Max).</span></div>')
kpis.append('<div class="kpi"><b>A slow bow</b><span>Turret: Deep Jungle Rifle or Bloodseeker, practically the same as Eaglehorn. Pick a turret '
            'rotation.</span></div>')

weave_html = ''
if best_pair:
    weave_html = f"""<h3>Weave: pick the two-hander and the bow together</h3>
<p>A melee swing resets Auto Shot, so after each weave the next shot waits a full swing of the bow. Each weave
therefore takes as long as the slower of your two weapons. A fast bow wastes a slow two-hander and the other way
around. These are the best pairs on the Max weave set:</p>
<table><thead><tr><th>Two-hander</th><th>Ranged</th><th>Δ DPS</th></tr></thead><tbody>
{pair_rows}
</tbody></table>
<p>The Max set wears Arcanite Reaper with Blackcrow by choice. Legionite Glaive with Riphook is about 3 ahead, but only
through the Minor Speed boots: the faster pair walks in more often, so the run speed is worth 13 to it and 3 to the slow
pair. With Greater Agility on the boots the slow pair is 7 ahead.</p>"""

turret_html = ''
if 'turret-max' in dps:
    eag = gap_of('turret-max', 'ranged', EAGLEHORN)
    two = gear_of('turret-max')['main_hand'][0]
    alt2 = first_other('turret-max', 'two_hand', 'main_hand')
    pair = card('turret-max', 'weapons')[:1]
    cheap2 = gear_of('turret-cheap')['main_hand'][0] if 'turret-cheap' in dps else None
    eag_txt = (f'{eag / dps["turret-max"] * 100:.1f}% behind on the 3 minute boss here ({eag:.0f} DPS on Max)' if eag else
               'about the same on the 3 minute boss here')
    turret_html = f"""<h3>Turret: a slow bow</h3>
<p>A slow bow ({nm(gear_of('turret-max')['ranged'][0])} on Marksmanship, Bloodseeker with a pet and on Beast Mastery) is practically the same as Eaglehorn Long Bow (1.8 s): {eag_txt},
within about 1% over a raid night of bosses, cleave and packs, and ahead on trash you Volley. Only long single-target
fights lean toward the fast bow. Why not Eaglehorn? next to the ranged slot has the numbers. The melee weapon is only a
stat stick, since turret never swings it: {nm(two)} is the best on Max{f", with {nm(alt2['move']['main_hand'][0])} {-alt2['d']:.0f} behind" if alt2 else ''}{f" and the best pair of one-handers ({names_of(pair[0]['move'])}) {-pair[0]['d']:.0f} behind" if pair else ''}.{f" Cheap wears {nm(cheap2)}." if cheap2 and cheap2 != two else ''}
The Weapons, Main hand, Off hand and Two-hander cards list them all. The Auto rotation weaves with any two-hander, so
with the turret sets choose the Turret rotation or the MM, BM or SV preset build.</p>"""

specs_html = ''
tl = [p for p in ('turret', 'mmpet', 'bmturret') if f'{p}-max-av' in dps]
if len(tl) > 1:
    ref = 'turret' if 'turret' in tl else tl[0]
    def vs(p, t='max-av'):
        return f"{PSNAME[p]} {dps[f'{p}-{t}']:.0f}" + ('' if p == ref else f" ({dps[f'{p}-{t}'] - dps[f'{ref}-{t}']:+.0f})")
    def diff_sets(p):
        out = []
        for t in ('max-av', 'cheap'):
            if f'{p}-{t}' not in dps or f'{ref}-{t}' not in dps:
                continue
            a, b = gear_of(f'{ref}-{t}'), gear_of(f'{p}-{t}')
            names = [nm(b[s][0]) for s in b if b[s] and b[s][0] and b[s][0] != (a.get(s) or [0])[0]]
            out.append(f"{'Max · AV' if t == 'max-av' else 'Cheap'}: {listing(names) or 'the same set'}")
        return '; '.join(out)
    order = sorted(tl, key=lambda p: -dps[f'{p}-max-av'])
    bm_line = ''
    if 'bmturret' in tl and os.path.exists(os.path.join(R, 'bm', 'bmturret-max-av.long.draft.json')):
        bl = {x['t']: x['d'] for x in json.load(open(os.path.join(R, 'bm', 'bmturret-max-av.long.draft.json')))['at']}
        bm_line = (f" Four Beastmaster pieces do not pay on Beast Mastery: {bl['3 min']:+.0f} at 3 minutes, {bl['4 min']:+.0f} at 4 and "
                   f"{bl['5 min']:+.0f} at 5 (Max · AV).")
    specs_html = f"""<h3>Turret: which spec</h3>
<p>Turret comes in {len(tl)} specs, each with its own sets: pick one under Spec. On the Max · AV sets: {listing([vs(p) for p in order])}.
Each spec's sets were searched on its own build (MM with a pet from the MM sets, BM from its 2026-11-20 sets). Where
they differ from Marksmanship:
{' '.join(f"{PSNAME[p][0].upper() + PSNAME[p][1:]}: {diff_sets(p)}." for p in tl if p != ref)}{bm_line}</p>"""

melee_specs_html = ''
if 'melee-max-av' in dps and 'meleelw-max-av' in dps:
    lw = {t: dps[f'meleelw-{t}'] - dps[f'melee-{t}'] for t in ('max', 'max-av', 'cheap') if f'meleelw-{t}' in dps and f'melee-{t}' in dps}
    diffs = []
    for t in ('max-av', 'cheap'):
        a, b = gear_of(f'melee-{t}'), gear_of(f'meleelw-{t}')
        names = [nm(b[s][0]) for s in b if b[s] and b[s][0] and b[s][0] != (a.get(s) or [0])[0]]
        diffs.append(f"{'Max · AV' if t == 'max-av' else 'Cheap'} {listing(names) or 'the same set'}")
    melee_specs_html = f"""<h3>Melee: pet or Lone Wolf</h3>
<p>Survival melee comes with a pet (a Raptor and Summon Hawk) or without one (Lone Wolf), each with its own sets: pick
under Pet. The pet build is ahead by {span([-v for v in lw.values()])} DPS on a 3 minute boss
({dps['melee-max-av']:.0f} against {dps['meleelw-max-av']:.0f} on Max · AV). Lone Wolf is for fights where the pet dies or you
don't want one. Its sets were searched on its own build from the pet ones and swap: {'; '.join(diffs)}.</p>"""

nweave_html = nweave_html.replace(' A two-hander still beats dual wield on the normal weave, by about 47 on Max.', '')

long_html = ''
if LONG:
    def pays(lf):
        return next((x['t'] for x in lf['at'] if x['d'] > x['m']), None)
    long_html = f"""<h3>Long fights: Beastmaster Armor</h3>
<p>Beastmaster Armor, the hunter vendor set, gives +8 mana per 5 sec at three pieces and Sudden Insight, a mana proc on
5% of Auto Shots and white swings, at four. On a 3 minute boss the pieces cost more than their mana is worth; once a set
runs low on mana, four pieces pay. These sets carry a Long fight (4–5 min) toggle in the character window: a set
searched for a 4 minute fight from the 3 minute one, with the Beastmaster pieces in, and once more with Trueaim
Gauntlets as well, whose +3% ranged hit covers the hit the Devilsaur pair gave. Against the 3 minute set: {long_list}.</p>"""

melee_html = ''
if 'melee-max' in dps:
    gm, gc = gear_of('melee-max'), (gear_of('melee-cheap') if 'melee-cheap' in dps else None)
    mh_m, oh_m = gm['main_hand'][0], gm['off_hand'][0]
    mh_c, oh_c = (gc['main_hand'][0], gc['off_hand'][0]) if gc else (mh_m, oh_m)
    mh_txt = nm(mh_m) if mh_m == mh_c else f'{nm(mh_m)} (Max) or {nm(mh_c)} (Cheap)'
    oh_txt = nm(oh_m) if oh_m == oh_c else f'{nm(oh_m)} (Max) or {nm(oh_c)} (Cheap)'
    alt = first_other('melee-max', 'main_hand', 'main_hand')
    waist = nm(gm['waist'][0])
    melee_html = f"""<h3>Melee: dual wield, Crusader on the main hand</h3>
<p>Survival melee dual wields: {mh_txt} in the main hand, with {oh_txt} in the off hand.{f" {nm(alt['move']['main_hand'][0])} is the next main hand on Max, {-alt['d']:.0f} behind." if alt else ''}{" Teebu's Firebolt is not simmed, so Teebu's does a little more in game." if 1728 in (mh_m, mh_c) else ''}
The main hand wears Crusader and the off hand +15 Agility. SV Melee takes Careful Aim, so Intellect pays here too
({waist} on the waist on Max), and the Elixir of Greater Intellect.</p>
<p>Annihilator and Rivenspike are bait. Their armor procs (Armor Shatter, Puncture Armor) share one slot with Faerie
Fire and Curse of Recklessness, and only the strongest in it counts. Faerie Fire and the curse are both stronger, so with
either on the boss the proc adds nothing.</p>
<h3>Dual wield while weaving</h3>
<p>If you weave with two one-handers, play Melee Weave (Normal): it walks in only when your shots are on cooldown and
stays for the melee cooldowns, which lets the off hand swing. A two-hander on the max weave is still higher (last
checked 2026-11-20).</p>"""

boots = {lid: e['boots_agi'][0] for lid, e in ENCH.items() if lid in dps}
saft = {lid: e['saft'][0] for lid, e in ENCH.items() if lid in dps}
def sspan(vals):
    lo, hi = min(vals), max(vals)
    return f'{lo:+.0f}' if round(lo) == round(hi) else f'{lo:+.0f} to {hi:+.0f}'


wb = [v for l, v in boots.items() if l.split('-')[0] in ('weave', 'nweave')]
weave_boots = 'Weave\'s walks use the run speed, so there Minor Speed ties Greater Agility or beats it.' if wb else ''
by_ps = lambda d: '; '.join(f"{PSNAME[p]} {sspan([v for l, v in d.items() if l.split('-')[0] == p])}"
                            for p in PREFIXES if any(l.split('-')[0] == p for l in d))
ench_note = ('<p>Every slot but the boots and the scope was checked against its other enchants. Superior Agility on '
             'gloves (+15) is from Ahn\'Qiraj, so it is not in these sets. On melee, Minor Haste edges out Greater Agility on '
             'the gloves. The boots wear Minor Speed by choice: run speed is worth more in game than on a boss that never '
             'moves. Greater Agility (+7) in its place, on the sets\' boss: ' + by_ps(boots) + ' DPS. ' + weave_boots + ' Strider Kick\'s speed does not stack with Minor Speed '
             '(only the highest counts). SAF-T Ultra Precision Scope cannot be had yet, so the '
             'scope is Sniper Scope, the best one left; SAF-T would add ' + by_ps(saft) + '.</p>') if boots else ''


def worn_trinkets(p):
    lid = f'{p}-max-av' if f'{p}-max-av' in dps else f'{p}-max'
    if lid not in dps:
        return ''
    g = gear_of(lid)
    return f"{PSNAME[p]} {nm(g['trinket1'][0])} and {nm(g['trinket2'][0])}"


hoj = gap_of('melee-max', 'trinket1', 11815) if 'melee-max' in dps else None
trinket_html = f"""<h2>Trinkets</h2>
<p>On Max · AV: {listing([worn_trinkets(p) for p in PREFIXES])}. Rune of the Guard Captain (Cleansed Vilebranch Medallion on
Alliance) gains +28 Attack Power in Forest/Grassland areas such as Mount Hyjal; on the sets' boss it keeps only its 14
Attack Power and 0.7% hit. Pick a Biome or a Creature type above the cards to see what passes the worn pair there.{f" Hand of Justice is about {-hoj:.0f} DPS behind on Max melee." if hoj else ''}
Some trinkets do more in game than here, because the sim does not model their effect and counts only their stats:
Arcanite Dragonling, Scented Runewood Brooch, the Defender of the Timbermaw and Barkskin pair (Teachings of the
Furbolgs), Devilsaur Eye's use, and Scalding Flamehoof's run speed.</p>"""

howto = f"""
<div class="kpis">
  {chr(10).join(kpis)}
</div>

<h2>Hit first</h2>
<p>Against a level 63 boss you miss 8% of your attacks, melee and ranged, until hit takes it away; past that hit is
worth nothing. Surefooted gives 3% and the Devilsaur two-piece another 2%, so the Survival sets need only about 3–5%
from gear. Every set here lands between {min(min(hit[i]) for i in IDS):g}% and {max(max(hit[i]) for i in IDS):g}%; the dual wield sets keep a little extra, since white swings with two weapons miss far more often.</p>
{ep_html}

<h2>Weapons decide the playstyle</h2>
{weave_html}
{turret_html}
{specs_html}
{nweave_html}
{long_html}
{melee_html}
{melee_specs_html}

<h2>Enchants</h2>
<table><thead><tr><th>Slot</th><th>Enchant</th><th>Where</th></tr></thead><tbody>
{tr(['Head, legs', 'Lesser Arcane Amalgamation (+8 Agility); Arcanum of Rapidity (+1% haste) on melee', 'Libram of Voracity, Libram of Rapidity (Dire Maul)'])}
{tr(['Neck', '+5 Agility', 'Enchanter'])}
{tr(['Back', '+5 Agility', 'Enchanter'])}
{tr(['Chest', 'Greater Stats (+4 all stats)', 'Enchanter'])}
{tr(['Wrist', '+9 Agility', 'Enchanter'])}
{tr(['Hands', 'Greater Agility (+10 Agility); Minor Haste (+1% attack speed) on melee', 'Enchanter'])}
{tr(['Feet', 'Minor Speed (+8% run speed)', 'Enchanter'])}
{tr(['Two-hander', '+25 Agility', 'Enchanter'])}
{tr(['Melee main hand / off hand', 'Crusader / +15 Agility', 'Enchanter'])}
{tr(['Ranged', 'Sniper Scope (+7 damage)', 'Engineering'])}
</tbody></table>
{ench_note}

{trinket_html}
"""

# --- How to gear, v2 (user, 2026-11-26: "very wall of texty"): sections per playstyle (data-for, filtered by the
# playstyle switch at the top), an "On this page" list, bullets and small tables instead of paragraphs, and a
# Beastmaster and long fights section. Numbers come from the runs as before.
def ul(items):
    items = [i for i in items if i]
    return '<ul>' + ''.join(f'<li>{i}</li>' for i in items) + '</ul>' if items else ''


def table(head, rows):
    return ('<table><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join(tr(r) for r in rows) + '</tbody></table>')


def block(ps, html):
    return f'<div data-for="{ps}">{html}</div>' if html else ''


TIER_LBL = (('max', 'Max · Darkspear'), ('max-av', 'Max · AV'), ('cheap', 'Cheap'))
PS_OF = {'weave': ('weave', 'nweave'), 'turret': ('turret', 'mmpet', 'bmturret'), 'melee': ('melee', 'meleelw')}
PS_LBL = {'weave': 'Max weave', 'nweave': 'Normal weave', 'turret': 'MM', 'mmpet': 'MM with a pet', 'bmturret': 'BM',
          'melee': 'Raptor + hawks', 'meleelw': 'Lone Wolf'}


def spec_table(ps):
    rows = []
    for p in PS_OF[ps]:
        if any(f'{p}-{t}' in dps for t, _ in TIER_LBL):
            rows.append([PS_LBL[p]] + [f"{dps[f'{p}-{t}']:.0f}" if f'{p}-{t}' in dps else '–' for t, _ in TIER_LBL])
    return table(['Spec'] + [l for _, l in TIER_LBL], rows) if len(rows) > 1 else ''


def bm_rows(ps):
    """Per Max set: the best Beastmaster four-piece at 3 min, and the long fight set at 4 and 5 min."""
    out = []
    for p in PS_OF[ps]:
        for t, lbl in TIER_LBL[:2]:
            lid = f'{p}-{t}'
            if lid not in dps:
                continue
            row = next((r for r in card(lid, 'sets') if len(r['move']) == 4 and all(NAME.get(v[0], '').startswith('Beastmaster') for v in r['move'].values())), None)
            lf = LONG.get(lid)
            a = {x['t']: x['d'] for x in lf['at']} if lf else {}
            sg = lambda x: '0' if round(x) == 0 else f'{x:+.0f}'
            out.append([f'{PS_LBL[p]} · {lbl}', sg(row['d']) if row else 'worn',
                        sg(a['4 min']) if lf else 'no gain', sg(a['5 min']) if lf else 'no gain'])
    return out


kpi = lambda b, s, ps=None: f'<div class="kpi"{f" data-for={chr(34)}{ps}{chr(34)}" if ps else ""}><b>{b}</b><span>{s}</span></div>'
kpis2 = [kpi('8% hit', 'The cap against a level 63 boss, melee and ranged. Surefooted counts.'),
         kpi('Agility', 'The best stat for every playstyle; weave values it most.')]
if best_pair:
    kpis2.append(kpi('Pair the weapons', f'Pick the two-hander and the bow together ({nm(best_pair["main_hand"][0])} + {nm(best_pair["ranged"][0])} on Max).', 'weave'))
kpis2.append(kpi('A slow bow', 'Deep Jungle Rifle on Marksmanship, Bloodseeker with a pet and on BM: practically the same as Eaglehorn.', 'turret'))
if 'melee-max' in dps:
    gm = gear_of('melee-max')
    kpis2.append(kpi('Dual wield', f'{nm(gm["main_hand"][0])} with {nm(gm["off_hand"][0])}, Crusader on the main hand.', 'melee'))

# Weapons.
w_weave = ''
if best_pair:
    w_weave = (ul(['A melee swing resets Auto Shot, so each weave lasts as long as the slower of the two-hander and the bow. '
                   'Pick them as a pair.',
                   'The Max set wears Arcanite Reaper with Blackcrow by choice. Legionite Glaive with Riphook is about 3 ahead, '
                   'only through the Minor Speed boots: the faster pair walks in more often, so the run speed is worth 13 to it '
                   'and 3 to the slow pair. With Greater Agility boots the slow pair is 7 ahead.'])
               + '<p>The best pairs on the Max weave set:</p>'
               + f'<table><thead><tr><th>Two-hander</th><th>Ranged</th><th>Δ DPS</th></tr></thead><tbody>{pair_rows}</tbody></table>')
w_turret = ''
if 'turret-max' in dps:
    eag = gap_of('turret-max', 'ranged', EAGLEHORN)
    two = gear_of('turret-max')['main_hand'][0]
    alt2 = first_other('turret-max', 'two_hand', 'main_hand')
    pair = card('turret-max', 'weapons')[:1]
    cheap2 = gear_of('turret-cheap')['main_hand'][0] if 'turret-cheap' in dps else None
    w_turret = ul([
        f'A slow bow by choice. Marksmanship picks among Bloodseeker, Deep Jungle Rifle and Blackcrow (3.1 to 3.3 s) and '
        f'wears <b>{nm(gear_of("turret-max")["ranged"][0])}</b>: its 0.5% hit lets another slot trade hit for crit (Mark of '
        f'Fordring on the neck on Max · AV). With a pet and on Beast Mastery it is <b>Bloodseeker</b>, a free quest reward.',
        f'Eaglehorn Long Bow (1.8 s) is {eag / dps["turret-max"] * 100:.1f}% ahead on this boss ({eag:.0f} DPS on Max), '
        'practically the same, and a slow bow pulls ahead on trash you Volley. Why not Eaglehorn? beside the ranged slot '
        'has the numbers.' if eag else 'Eaglehorn Long Bow is about the same on this boss.',
        f'The melee weapon is only a stat stick: <b>{nm(two)}</b> on Max'
        + (f', {nm(alt2["move"]["main_hand"][0])} {-alt2["d"]:.0f} behind' if alt2 else '')
        + (f', the best pair of one-handers ({names_of(pair[0]["move"])}) {-pair[0]["d"]:.0f} behind' if pair else '')
        + (f'. Cheap wears {nm(cheap2)}.' if cheap2 and cheap2 != two else '.'),
        'Play the Turret rotation (or the MM, BM or SV preset): the Auto rotation weaves whenever a two-hander is equipped.'])
w_melee = ''
if 'melee-max' in dps:
    gm, gc = gear_of('melee-max'), (gear_of('melee-cheap') if 'melee-cheap' in dps else gear_of('melee-max'))
    alt = first_other('melee-max', 'main_hand', 'main_hand')
    w_melee = ul([
        f'Main hand <b>{nm(gm["main_hand"][0])}</b> (Max) or <b>{nm(gc["main_hand"][0])}</b> (Cheap) with Crusader; off hand '
        f'<b>{nm(gm["off_hand"][0])}</b> with +15 Agility.'
        + (f' Next main hand on Max: {nm(alt["move"]["main_hand"][0])}, {-alt["d"]:.0f} behind.' if alt else ''),
        "Teebu's Firebolt is not simmed, so Teebu's does a little more in game." if 1728 in (gm['main_hand'][0], gc['main_hand'][0]) else '',
        f'Careful Aim makes Intellect pay: {nm(gm["waist"][0])} on the waist, and the Elixir of Greater Intellect.',
        'Annihilator and Rivenspike are bait: their armor procs share a slot with Faerie Fire and Curse of Recklessness, '
        'which are stronger, so with either on the boss the proc adds nothing.',
        'Weaving with two one-handers? Play the Normal weave, which lets the off hand swing. A two-hander on the max weave is '
        'still higher.'])

# Specs.
s_weave = ''
if spec_table('weave'):
    s_weave = (spec_table('weave') + ul(['Max weave walks in after every Auto Shot; Normal weave only once Aimed Shot and Arcane '
                                         'Shot are cooling, and stays for the melee cooldowns. Fewer trips, easier to play.']))
s_turret = ''
if spec_table('turret'):
    diffs = []
    for p in ('mmpet', 'bmturret'):
        for t in ('max-av', 'cheap'):
            if f'{p}-{t}' in dps and f'turret-{t}' in dps:
                a, b = gear_of(f'turret-{t}'), gear_of(f'{p}-{t}')
                names = [nm(b[s][0]) for s in b if b[s] and b[s][0] and b[s][0] != (a.get(s) or [0])[0]]
                diffs.append(f"{PS_LBL[p]}, {'Max · AV' if t == 'max-av' else 'Cheap'}: {listing(names) or 'the same set as MM'}")
    s_turret = (spec_table('turret') + ul([
        (f"BM turret leads on this boss since the 2026-12-04 hotfix: {dps['bmturret-max-av']:.0f} against "
         f"{dps['mmpet-max-av']:.0f} for MM with a pet (Max · AV). Improved Tracking puts MM with a pet back ahead on a boss you track.")
        if dps.get('bmturret-max-av', 0) > dps.get('mmpet-max-av', 1e9) else '',
        (f"MM with a pet trades Lone Wolf for a Raptor and does {dps['mmpet-max-av'] - dps['turret-max-av']:.0f} more since the "
         f"2026-12-04 hotfix (Max · AV).") if dps.get('mmpet-max-av', 0) > dps.get('turret-max-av', 1e9) else
        'MM with a pet trades Lone Wolf for a Raptor: for when you want a pet out anyway.'])
        + '<p>Where the sets differ from MM:</p>' + ul(diffs))
s_melee = ''
if spec_table('melee'):
    s_melee = spec_table('melee') + ul(['Lone Wolf is for fights where the pet dies, or when you don\'t want one. Deadly Aspects, '
                                        'Improved Stings and Careful Aim carry it.'])

# Beastmaster and long fights.
def bm_html(ps):
    rows = bm_rows(ps)
    if not rows:
        return ''
    lead = {'turret': 'Close on a 3 minute boss, and ahead once a fight runs long and the set runs low on mana. If you have '
                      'the pieces, wear them.',
            'melee': 'Close on a 3 minute boss and a small gain from about 5 minutes. Worth wearing if you have them.',
            'weave': 'Weave never runs low enough on mana: skip it.'}[ps]
    return (f'<p>{lead}</p>'
            + table(['Set', 'Best 4 pieces, 3 min', 'Long fight set, 4 min', '5 min'], rows)
            + ul(['Beastmaster Armor is the hunter vendor set (Mokvar, Orgrimmar): +8 mana per 5 sec at three pieces, Sudden '
                  'Insight (mana on 5% of Auto Shots and white swings) at four.',
                  'The Long fight set is searched for a 4 minute fight; pick 4–5 min under Fight length in the character '
                  'window to see it.' if ps != 'weave' else '']))


boots = {lid: e['boots_agi'][0] for lid, e in ENCH.items() if lid in dps}
saft = {lid: e['saft'][0] for lid, e in ENCH.items() if lid in dps}


def ench_bullets(ps):
    ps_l = PS_OF[ps]
    b = [v for l, v in boots.items() if l.split('-')[0] in ps_l]
    f = [v for l, v in saft.items() if l.split('-')[0] in ps_l]
    return ul([
        'Boots wear Minor Speed by choice: run speed counts in game.'
        + (f' On this boss Greater Agility would be {sspan(b)} DPS.' if b else '')
        + (' Weave\'s walks use the run speed, so there Minor Speed ties or wins.' if ps == 'weave' else ''),
        'SAF-T Ultra Precision Scope cannot be had yet, so the scope is Sniper Scope.' + (f' SAF-T would add {sspan(f)}.' if f else ''),
        'Superior Agility on gloves (+15) is from Ahn\'Qiraj, so it is not in these sets.',
        'Melee: Minor Haste edges out Greater Agility on the gloves.' if ps == 'melee' else ''])


def trinket_bullets(ps):
    worn = []
    for p in PS_OF[ps]:
        lid = f'{p}-max-av' if f'{p}-max-av' in dps else f'{p}-max'
        if lid in dps:
            g = gear_of(lid)
            worn.append(f"{PS_LBL[p]}: {nm(g['trinket1'][0])} and {nm(g['trinket2'][0])}")
    hj = gap_of('melee-max', 'trinket1', 11815) if ps == 'melee' and 'melee-max' in dps else None
    return ul(['On Max · AV: ' + '; '.join(worn) + '.' if worn else '',
               f'Hand of Justice is about {-hj:.0f} behind on Max.' if hj else '',
               'Rune of the Guard Captain gains +28 Attack Power in Forest/Grassland; elsewhere it keeps 14 Attack Power and '
               '0.7% hit. Pick a Biome or Creature type above the cards to see what passes the worn pair there.',
               'Not modelled (stats only): Arcanite Dragonling, Scented Runewood Brooch, Teachings of the Furbolgs, Devilsaur '
               'Eye\'s use, Scalding Flamehoof\'s run speed.'])


ep_tables = ''
if ep:
    stats_rows = ['Agility', 'Strength', 'Intellect', 'Attack Power', 'Ranged Attack Power', 'Crit rating', 'Hit rating (under the cap)',
                  'Haste rating', 'MP5', 'Main hand weapon DPS', 'Off hand weapon DPS', 'Ranged weapon DPS']
    for ps in PS_OF:
        cols = [p for p in PS_OF[ps] if p in ep]
        if not cols:
            continue
        rows = [[s] + [f"{ep[p].get(s, 0):.2f}" for p in cols] for s in stats_rows if any(abs(ep[p].get(s, 0)) >= 0.005 for p in cols)]
        ep_tables += block(ps, table(['Stat'] + [PS_LBL[p] for p in cols], rows))

toc = ('<p class="toc">On this page: <a href="#hg-hit">Hit</a> · <a href="#hg-stats">Stat weights</a> · <a href="#hg-weapons">Weapons</a> · '
       '<a href="#hg-spec">Spec</a> · <a href="#hg-bm">Beastmaster and long fights</a> · <a href="#hg-ench">Enchants</a> · '
       '<a href="#hg-trinkets">Trinkets</a></p>')
howto = f"""
<div class="seg hg-ps" role="group" aria-label="Playstyle">
  <button type="button" data-hgps="weave">Weave</button><button type="button" data-hgps="turret">Turret</button><button type="button" data-hgps="melee">Melee</button>
</div>
{toc}
<div class="kpis">
  {chr(10).join(kpis2)}
</div>

<h2 id="hg-hit">Hit first</h2>
{ul(['The cap is 8% against a level 63 boss, melee and ranged. Past it, hit is worth nothing.',
     'Surefooted gives 3% and the Devilsaur two-piece another 2%, so Survival needs only 3–5% from gear.',
     f'These sets land between {min(min(hit[i]) for i in IDS):g}% and {max(max(hit[i]) for i in IDS):g}%.'])}

<h2 id="hg-stats">Stat weights</h2>
<p>The sim's own EP on each spec's Max set, in Agility (Agility is 1). Hit is weighed under the cap. EP changes with
gear, talents and buffs: for your own character, run the stat weights in
<a href="https://www.wowsims.com/forever/hunter/dps/" target="_blank" rel="noopener">the sim</a>.</p>
{ep_tables}

<h2 id="hg-weapons">Weapons</h2>
{block('weave', w_weave)}{block('turret', w_turret)}{block('melee', w_melee)}

<h2 id="hg-spec">Which spec</h2>
{block('weave', s_weave)}{block('turret', s_turret)}{block('melee', s_melee)}

<h2 id="hg-bm">Beastmaster and long fights</h2>
{block('weave', bm_html('weave'))}{block('turret', bm_html('turret'))}{block('melee', bm_html('melee'))}

<h2 id="hg-ench">Enchants</h2>
<table><thead><tr><th>Slot</th><th>Enchant</th><th>Where</th></tr></thead><tbody>
{tr(['Head, legs', 'Lesser Arcane Amalgamation (+8 Agility); Arcanum of Rapidity (+1% haste) on melee', 'Dire Maul librams'])}
{tr(['Neck, back', '+5 Agility', 'Enchanter'])}
{tr(['Chest', 'Greater Stats (+4 all stats)', 'Enchanter'])}
{tr(['Wrist', '+9 Agility', 'Enchanter'])}
{tr(['Hands', 'Greater Agility (+10 Agility); Minor Haste on melee', 'Enchanter'])}
{tr(['Feet', 'Minor Speed (+8% run speed)', 'Enchanter'])}
{tr(['Two-hander', '+25 Agility', 'Enchanter'])}
{tr(['Main hand / off hand', 'Crusader / +15 Agility', 'Enchanter'])}
{tr(['Ranged', 'Sniper Scope (+7 damage)', 'Engineering'])}
</tbody></table>
{block('weave', ench_bullets('weave'))}{block('turret', ench_bullets('turret'))}{block('melee', ench_bullets('melee'))}

<h2 id="hg-trinkets">Trinkets</h2>
{block('weave', trinket_bullets('weave'))}{block('turret', trinket_bullets('turret'))}{block('melee', trinket_bullets('melee'))}
"""


gap = {ps: dps[f"{ps}-max"] - dps[f"{ps}-max-av"] for ps in PREFIXES if f"{ps}-max-av" in dps and f"{ps}-max" in dps}
food_txt = (f", Swiftstrike Steak (it beats Grilled Squid on every build, by {span(FOOD.values())} DPS)" if FOOD else ', Swiftstrike Steak')
method = f"""
<h2>How these were found</h2>
<p>Every number comes from WoWSims Forever ({DATE}; each set's DPS on master {MASTER}, after Arcane Shot's attack power
share fell to 10.5%; the cards' gaps on master 554a347eca, just before): a 180 s fight against one level 63 boss with no
creature type (None in the sim) and no biome, so no bonus that needs a biome or a creature type counts; an Orc hunter
with the full raid buffs and Ribbly's Quiver (14% ranged haste); the consumables of the sim's hunter presets, which
carry only what players can get (Minor Mana Oil on the turret builds, Dense Sharpening Stone on weave and melee weapons,
Elixir of Greater Strength), with no explosives (no Goblin Sapper Charge or Ez-Thro Dynamite II) and the Elixir of Greater
Intellect in every build{food_txt}; and a 150–350 ms reaction time. Improved Tracking is never counted: the sims run
it at 0 points, while the talent trees show it, since you take it in game (on this boss it does nothing either way).
Each loadout uses the sim's preset build and rotation for its playstyle, as the 2026-12-04 hotfix left them: SV Weave
for weave, MM (with a Raptor) for MM with a pet, BM (with a Cat and Faster Attack II) for BM turret, SV Melee (with a
Raptor) for melee. MM Turret is the MM rotation on the Lone Wolf tree; Lone Wolf melee is Beast Mastery 5 /
Marksmanship 15 / Survival 31 with no pet. The long fight sets were searched at 240 s and compared with the
3 minute set at 180, 240 and 300 s.</p>
<p>The sets were searched on 2026-11-26 (master 4269136e8f), and MM with a pet's again on {DATE}, which kept all three:
each slot's candidates against the set, a swap kept only when it gains more than its margin, until nothing moves, then
every two-slot combination of each slot's three best. Every card was run again on {DATE} against the sets as they
stand. The melee sets wore Highborne Research Tablet, which the item data now gives as an Alliance quest reward: each
took the best trinket of its own card in its place.
Each set's cards share one run against the finished set, so every gap on a page is against the same base. Weapon pairs
come from a screen: each two-hander and each bow (each main hand and each off hand on melee) is run beside the set's own
partner and beside a partner of the other speed, and the best eight of each side are paired, so a slow two-hander that
only pays with a slow bow still makes it. The Main hand and Off hand cards run every one-hander on its own beside the
set's other hand, so each weapon shows once. The turret sets wear a two-hander, so their one-hand lists run each one
beside Tooth of the Matriarch and take Δ against the set; their Two-hander card runs every two-hander, all against the
set. Every row wears the set's enchant in its slot.</p>
<p>Some items have a bonus that needs a biome or a creature type: Rune of the Guard Captain in Forest/Grassland,
Wyrmhide Spaulders against Dragonkin, Seal of the Dawn and the Argent Dawn pieces against Undead, King Mosh's Tooth
against Beasts, and more. None of them counts on the sets' boss. Pick a Biome or a Creature type above the cards and
they rerank: every such item a hunter can wear (whatever its stats, so ones that never make a card on the None boss
too) was run against each set under its condition. The sets stay as they are; only the cards move. With a biome and a
creature type both picked, an item with a bonus in both adds the two. Each of these rows shows its figure with its
condition the other way round under its source.</p>
<ul>
<li>Every Phase 1 item a hunter can wear was a candidate, except raid loot, raid reputation (The Watchers) and honor
rank gear. Items are Horde; Alliance mirrors (Theramore for Darkspear, Cleansed Vilebranch Medallion for Rune of the
Guard Captain) have the same stats. Alliance-only items with no Horde copy were run against every set as well: where
one beats the Horde pick, its card lists it above the set, marked Alliance only (Highborne Research Tablet on the
melee sets).</li>
<li>Each card is one ranking on the sim's precision engine (Target ± 0.3%): every candidate runs at the same seeds,
one that cannot reach the six shown leaves early, and the six run on until each one's DPS is within ±0.3% and their
order is settled or measured to that margin.
The turret sets wear a slow bow by choice: Marksmanship searches Bloodseeker, Deep Jungle Rifle and Blackcrow, MM + pet
and Beast Mastery wear Bloodseeker (a free quest reward). Eaglehorn Long Bow is a little ahead on this boss. Δ DPS is the confirmed gap, ± its 95% margin.</li>
<li>Set bonuses were tried as whole sets in the search, and every two-slot combination of each slot's best alternatives
was checked at the end.</li>
<li>The Set bonuses card swaps set pieces into each set together: the PvP set (Champion's Pursuit, the Premier Chain
pieces, +20 Agility at two) in its best two of all fifteen pairs, the Devilsaur pair (+2% hit) where the set does not
wear it, and on Max the best Beastmaster Armor four-piece of all seventy (its mana pays only once a set runs low, so on
a 3 minute boss it costs; the Long fight toggle shows where it pays). Nothing else in the set changes, so a set
already at the hit cap gets little from Devilsaur.</li>
</ul>
<h3>Max and Cheap</h3>
<p><b>Max</b> is everything outside raids, with Exalted reputation from the one faction you pick: <b>Darkspear</b>
(Darkspear Raiders, Theramore for the Alliance) or <b>AV</b> (Frostwolf Clan, Stormpike Guard for the Alliance). The AV
sets can wear Don Julio's Band; {f"the two Max sets end {span(gap.values())} DPS apart" if gap else 'the two Max sets end close'}. Items that need Exalted with any other
faction (The Defilers, Timbermaw Hold, the other Warsong Gulch and Alterac Valley rewards) are in neither. <b>Cheap</b>
leaves out exalted reputation, battleground quartermaster gear, the 0.5 set (the Beastmaster vendor pieces), crafted
epics (Black Dragonscale Helm, Dawn Armor, Timbermaw Tunic), epics that bind on equip (Lady Maye's Pendant, The Lion
Horn of Stormwind, Ankle Slicers), Arcanite Reaper, Annihilator, Heartseeker, Legionite Glaive, and world drops other
than random-suffix ones, Sword of Zeal and Eaglehorn Long Bow. The Devilsaur set counts as a cheap craft, and the Korrak
quest weapons (Bloodseeker, Ice Barbed Spear) as cheap. The Premier blues (the item level 60 PvP pieces) are in both: a
Cheap set wears two at most, Max any number. The item level 65 Premier epics are honor rank gear and in neither. Crafts
that need a material from Mount Hyjal (Outlaw's Collar, Mourning Handguards, Ironwood Blade, the Wildstalker set, Forest
Defender's Axe and everything else made from Malleable Essence of Nature) and items sold there (Bear Poking Stick) are
in no set, nor is Hyper Deluxe Sniper Rifle Mk XVII, which cannot be crafted yet. Max is a superset: every cheap item
was simmed in it too. A Cheap card also lists every Max option above the Cheap pick (a third Premier piece counts as
Max), run against the Cheap set, so you see what each upgrade is worth.</p>
<h3>Limits</h3>
<p>The sim models what the game files and combat logs show; a few trinket effects are missing (see How to gear). New
Forever items without a source in the game files are listed as such.</p>
"""

meta = {
    'meta': {'lede': 'WoW Forever · Phase 1 · simmed pre-raid gear for weave, turret and melee hunters',
             # Under the set's name in the character window: the boss every number is simmed on.
             'target': 'Simmed on a boss with no creature type and no biome. With tracking: Improved Tracking counted, on a boss you track.',
             'footer': f'Simmed with WoWSims Forever on {DATE} (master {MASTER}). Item data from the game files; links go to Wowhead.'},
    'playstyles': playstyles, 'loadouts': loadouts, 'howto': howto, 'method': method,
}
json.dump(meta, open(os.path.join(R, 'meta.json'), 'w'), indent=1)
print('meta for', ', '.join(f"{i} {dps[i]:.0f}" for i in IDS))
