export const meta = {
  name: 'aa-by-parts',
  description: '눈까지 그린 캔버스에서 나머지 선화를 부위마다 새 도우미가 그리고, 그리지 않은 쪽이 검수합니다',
  whenToUse: 'Only when the user asks for the workflow. The canvas is framed and its eyes are drawn and reviewed; every other part of the line-art is still open. args: {tool, dir, source, canvas, python, until, from, notes, big}',
  phases: [
    { title: '계획', detail: '무엇을 갈라 보여야 하는지 물건 표로 정하고, 그림을 이루는 긴 선과 맞물리는 자리를 적음' },
    { title: '얼굴', detail: '턱, 코와 입' },
    { title: '머리', detail: '정수리, 앞머리, 옆머리, 긴 머리' },
    { title: '옷', detail: '목, 어깨, 팔다리, 옷, 손' },
    { title: '장식', detail: '귀와 장식' },
    { title: '전체 확인', detail: '원본을 모르는 쪽이 먼저 읽고, 통째로 검수하고 고침' },
  ],
}

// tool: aa_tool.py의 전체 경로, dir: 작업 폴더의 전체 경로 (둘은 꼭 필요)
// source: 원본 그림 (dir 안의 이름, 없으면 framed/color.png만 봄), canvas: 캔버스 이름, python: 파이썬을 부르는 말
// until / from: 한 단계까지만 하고 멈추거나 그 단계부터 이어서 함. 이어 할 때는 앞에서 돌려받은 notes와 big을 함께 줌
// big: 모자나 날개처럼 커서 따로 한 명이 그릴 장식 (계획이 정함)
const given = typeof args === 'string' ? JSON.parse(args) : args || {}
if (!given.tool || !given.dir) return { stopped: 'args', needs: 'tool: full path of aa_tool.py, dir: full path of the folder that holds the canvas and framed/. Optional: source, canvas (stage1.json), python (python), until, from, notes, big' }
const T = (given.python || 'python') + ' -X utf8 "' + given.tool + '"'
const DIR = given.dir
const CV = given.canvas || 'stage1.json'
const ORDER = ['계획', '얼굴', '머리', '옷', '장식', '전체 확인'] // meta.phases와 같게: 본문에서는 meta를 읽을 수 없음
for (const k of ['until', 'from']) if (given[k] && !ORDER.includes(given[k])) return { stopped: 'args', needs: k + ' is one of ' + ORDER.join(', ') }
const doing = name => ORDER.indexOf(name) >= (given.from ? ORDER.indexOf(given.from) : 0) && ORDER.indexOf(name) <= (given.until ? ORDER.indexOf(given.until) : ORDER.length)

const COMMON = [
  'You are one helper in a chain that draws a line-art AA (2ch / Yaruo style Shift-JIS art, HeadKasen font, 16px glyphs on 18px rows) from a picture. Every helper starts fresh, does one job on the same canvas file and hands over. Nobody else touches the canvas while you work.',
  '',
  'Folder: ' + DIR,
  (given.source ? '- ' + given.source + ': the original picture. ' : '- ') + 'framed/color.png and framed/lineart.png: the picture as it lies under the canvas, two pixels per dot. framed/grid.png: the same with dots and rows written on it.',
  '- ' + CV + ': the canvas, rows counted from R00. The eyes stand on it and passed their review; they do not move. Everything else is fitted to them.',
  '- plan.md: what is in the picture, what lies in front of what, where parts meet, and the long lines. The thing sheet on the canvas (`things --file ' + CV + '`; `rules <part>` prints it at its end) says what a viewer has to tell apart and what names each thing. It comes before the small bends of the source.',
  '- tmp/: put patches, sheets and other scratch files here (make it if missing).',
  '',
  'Tool, run from that folder: ' + T + ' <command>   (add --help to any command). `canvas zoom --file ' + CV + ' --rows r0,r1 --x x0,x1 --base color|lineart --out tmp/z.png` shows source under AA, AA alone and real size side by side; open the picture with Read. `canvas show` lists the rows, `steps --file ' + CV + '` says what is open. `left --file ' + CV + '` numbers the long lines of the source that no stroke follows yet, with their bend points.',
  '',
  'Limits:',
  '- Line-art only. No tone, no fills.',
  '- Change the canvas through the tool only (`canvas set --part ... --patch-json`, `canvas clear`, `canvas tidy --save`). Never edit it yourself and never write a script that places a whole part.',
  '- Write files in this folder only. Everything outside it is read-only for you.',
  '- Do not look for older attempts at this picture or for somebody else\'s AA of it: every line comes from the source.',
  '- Do not load the aa-maker skill. What you need is printed by `rules line` (how any line is drawn) and `rules <part>`.',
  '- Keep every command under about a minute. Do not run `canvas export` unless your job below says so.',
].join('\n')

const DRAW = [
  'How to draw a part:',
  '1. Read plan.md. Look at framed/color.png without any grid first: what is it, how does it sit or hang? Then at the whole canvas so far.',
  '2. For hair, ear, ornament, body, bust and hands first run `rules line --file ' + CV + '`: how a line is drawn, the same in every part. The helper before you read it, you did not. Then run `rules <part> --file ' + CV + '` (with `--sheet tmp/forms.png` where the part has forms) and read all of it; if the shell cuts it off, write it to tmp/ and Read it in pieces. Then hand in its read marks with `--marks`. Never filter the print or search it for the marks alone.',
  '3. List the long lines of the part before any glyph: for each one its two ends and its bends on the source, in dots and rows. Give them to `strand "x,row x,row ..." --part <part>`: it says for every stretch how many dots the line crosses in a row and which groups have that step. A group keeps to its own step; at any other slope it makes stairs, however close each piece lies to the source.',
  '4. Then choose the mark for each stretch from those that draw this slope, by eye and by what stands beside it. No list is a ranking. One mark for as long as the slope stays the same. Look at the plan of `strand` with `canvas zoom --try` before you take it over.',
  '5. A form that neither `rules` nor `strand` nor `parts` shows: look for how the diary pieces draw such a thing, do not invent one.',
  '6. Every part but the ear has numbered steps: `pick` where the part has forms, then `canvas zoom --try` with a patch or variants, choose at real size, then `canvas set --part`, then `done` twice (the second time with your answers).',
  '7. Clear every [STAIRS], [1DOT], [SLIDE], [BLIP] and [JOIN] of your part, and look at every [SOURCE], or know why one stays.',
  '8. Ask what is missing: `left --file ' + CV + ' --part <part>`. Draw every line a viewer needs (an outline, the crease under an arm, the side of a body, a fold that shapes the cloth, strands inside the hair) and give a reason for the others with `--leave "<number>=><why>"`; background goes as a whole place, `--leave "0..20:500..620=><why>"`.',
  '9. At the end look at the WHOLE picture at real size next to the source, not only at your part: does each thing read as what it is? Do your lines end where the neighbouring part will take over? Fix what does not.',
  '10. Copy the canvas file to tmp/after_<name>.json with the name given in your job.',
  'When the tool refuses something, do what it asks; use --break, --early or --new only with an honest reason.',
].join('\n')

// 작가가 직접 말한 기준. 새 말이 나오면 여기에 한 줄 더한다. 그리는 쪽은 읽고, 검수하는 쪽은 하나씩 답한다
const STANDARDS = [
  { id: 'slope', say: 'A long line has one slope and keeps the marks of that slope. A flat group repeated at another slope (_-￣ where the line goes 28 dots a row), or a flat piece glued to a slash (_／, ￣￣-_), is a staircase, and so is a line that stands up and leans in turns (| / | /).' },
  { id: 'strands', say: 'Hair is strands, not lumps: inside every mass run a few strands that start and end in different rows. Two edges around a blank read as cloth.' },
  { id: 'body_lines', say: 'The side of the body, the crease under the arm and the line of the chest are drawn when the source shows them, however faint they are there.' },
  { id: 'line_first', say: 'Every stroke draws a line of the source and goes where that line goes. A mark that lies on the source line but crosses its direction is wrong.' },
  { id: 'curved', say: 'Curved marks such as ) ( ノ only where the line really turns, never thrown beside a straight slanted run.' },
  { id: 'angles', say: 'No ＞ or ＜ (nor < >) as a hair line, and none as the outer corner of hair, a bow, a petal or a sleeve. They belong to the chin tip; wide curves such as _､＜⌒ are fine. Where an outline juts out, ／ stands right above ＼ so that the two meet, or it turns with |, 〈 〉, ), } or 八.' },
  { id: 'barbed', say: "~''＜_ only where nothing else fits, and no -‐''." },
  { id: 'no_join', say: 'Halfwidth ﾉ goes on into ／, not into /. 八 and / do join.' },
  { id: 'size', say: 'What repeats goes by its size: braids, curls, frills, fur, chains. Large (two rows and more for one lobe): its outline like any other line, each lobe as long and wide as it is there, no pattern. Shrinking: the same with even lobes. One row and less: one closed unit repeated at one constant step.' },
  { id: 'alive', say: 'Bare skin, the jaw and the bustline are lines that have to live: they run from end to end in the shape the source gives them.' },
  { id: 'mouth', say: 'On two-row eyes the mouth is two light corners and nothing between: ‘　’ is the soft, slightly open mouth. ´　｀ looks sulky. An undecided mouth is the prettier one.' },
  { id: 'things', say: 'Each thing has a definite form and can be told apart by eye at real size; two things that touch or run side by side do not use the same mark in the same lean.' },
]
const STANDARD = 'What the artist said about this work (it stands above every other rule and above the source):\n' + STANDARDS.map(s => '- ' + s.id + ': ' + s.say).join('\n')

const DRAWN = {
  type: 'object',
  properties: {
    finished: { type: 'boolean', description: 'true when the part is on the canvas and closed with `done` where it has steps' },
    lines: { type: 'array', items: { type: 'string' }, description: 'The long lines you drew: what it is, from where to where, dots per row, the group you took and why this one' },
    handoff: { type: 'string', description: 'For the helpers after you: where your lines end or stay open and what must meet them, with rows and dots' },
    left_out: { type: 'array', items: { type: 'string' }, description: 'What you left out on purpose, with the reason' },
    doubts: { type: 'array', items: { type: 'string' }, description: 'Places you are not sure about, with rows and dots' },
  },
  required: ['finished', 'lines', 'handoff', 'left_out', 'doubts'],
}

const REVIEWED = {
  type: 'object',
  properties: {
    passed: { type: 'boolean', description: 'true when nothing has to change' },
    fixes: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          part: { type: 'string', description: 'jaw, mouth, hair, body, bust, hands, ear, ornament or eyes' },
          where: { type: 'string', description: 'row and x' },
          fault: { type: 'string', description: 'what is wrong as seen at real size or against the source' },
          change: { type: 'string', description: 'what to do about it' },
        },
        required: ['part', 'where', 'fault', 'change'],
      },
    },
    notes: { type: 'string', description: 'Suggestions that need no change, and what works well' },
    standards: {
      type: 'array',
      description: 'One entry for each thing the artist said: ' + STANDARDS.map(s => s.id).join(', '),
      items: {
        type: 'object',
        properties: {
          id: { type: 'string', enum: STANDARDS.map(s => s.id) },
          broken: { type: 'array', items: { type: 'string' }, description: 'every place that breaks it, with part, row and x; empty when kept' },
        },
        required: ['id', 'broken'],
      },
    },
  },
  required: ['passed', 'fixes', 'notes', 'standards'],
}

async function run(prompt, opts) {
  const first = await agent(prompt, opts)
  if (first) return first
  log(opts.label + ': 응답이 없어 한 번 더 시도합니다')
  return agent(prompt + '\n\nAn earlier helper with this job stopped in the middle. Look at `steps` and `canvas show` first and go on from what is there.', { ...opts, label: opts.label + ' (다시)' })
}

const notes = [...(given.notes || [])]
const told = () => notes.length ? '\n\nHanded over by the helpers before you:\n' + notes.map(n => '- ' + n).join('\n') : ''

async function draw(phaseName, label, job) {
  const r = await run([COMMON, STANDARD, DRAW, 'YOUR JOB: ' + job].join('\n\n') + told(), { phase: phaseName, label, schema: DRAWN })
  if (r) {
    notes.push(label + ': ' + r.handoff + (r.left_out.length ? ' | left out: ' + r.left_out.join('; ') : '') + (r.doubts.length ? ' | not sure about: ' + r.doubts.join('; ') : ''))
    log(label + (r.finished ? ' 끝' : ' 못 끝냄') + (r.doubts.length ? ', 자신 없는 곳 ' + r.doubts.length + '군데' : ''))
  }
  return r
}

async function review(phaseName, label, job) {
  const r = await run([
    COMMON,
    STANDARD,
    'Answer each of these in `standards`: go through all rows of canvas show for them, not only the places that catch the eye.',
    'YOUR JOB: you are the reviewer and drew nothing of this. ' + job,
    'Judge at real size first, then on the source: name the thing you see, then compare it with the thing in the picture. A finding is a place where something reads wrong, is missing, floats, breaks off, crosses what lies in front of it, or breaks a rule. Give the place, what is wrong and what to do. Lying on the source line is not enough: a leg that runs in stairs or a braid whose lobes do not show is a finding. When the helper who drew it named a place as weak, judge that place and say so. Do not choose between tastes: what is only a matter of taste goes into the notes. Do not change any drawing.',
  ].join('\n\n') + told(), { phase: phaseName, label, schema: REVIEWED, agentType: 'aa-craft:aa-reviewer' })
  if (r) {
    const seen = new Set(r.standards.map(s => s.id))
    const missing = STANDARDS.filter(s => !seen.has(s.id))
    if (missing.length) log(label + ': 작가 기준에 답하지 않음 ' + missing.map(s => s.id).join(', '))
    for (const s of r.standards) for (const where of s.broken) r.fixes.push({ part: 'as named', where, fault: 'breaks what the artist said (' + s.id + ')', change: STANDARDS.find(q => q.id === s.id).say })
    log(label + (r.passed && !r.fixes.length ? ': 통과' : ': 고칠 곳 ' + r.fixes.length + '군데'))
  }
  return r
}

async function fix(phaseName, label, parts, fixes, copyName) {
  return draw(phaseName, label, 'correct what a reviewer found. Read the rules of the parts you touch (' + parts + ') first. Check every finding on the source before changing anything: where the reviewer is wrong, leave the place and say so in `doubts`. Change nothing else that is good. Parts with numbered steps need `done` again after a change. Copy name: ' + copyName + '.\n\nFindings:\n' + fixes.map((f, i) => (i + 1) + '. [' + f.part + '] ' + f.where + ': ' + f.fault + ' -> ' + f.change).join('\n'))
}

const spent = {}, reviews = {}, open = []
let last = budget.spent(), plan = null, big = given.big || []
const mark = name => { const s = budget.spent(); spent[name] = s - last; last = s }
const stop = (at, why) => ({ stopped: at, why, notes, big, reviews, open, spent })

if (doing('계획')) {
  phase('계획')
  plan = await run([
    COMMON,
    'YOUR JOB: write plan.md, the one page that keeps the picture together while different helpers draw its parts. Draw nothing.',
    'Run `steps --file ' + CV + '` first: when the eyes are not finished and reviewed, return written = false and say so.',
    'Look closely at the original, framed/color.png, framed/lineart.png and framed/grid.png (crop and enlarge pieces into tmp/ where needed), and at the eyes on the canvas. A row is 18 dots high; a thing smaller than one row can only become a single sign, so think about what stays readable. Write, with rows and dots of the canvas:',
    'First the thing sheet, from the colour picture alone: run `things --file ' + CV + '`, answer its questions, store them with `things --file ' + CV + ' --set tmp/sheet.json`. Look at the eyes on the canvas for the scale, not at the line-art, which shows every line as equally important.',
    'Then the plan:',
    '1. In one or two sentences: who is seen, in which pose, what gives the picture its mood.',
    '2. The things in the picture, each under the part that draws it: jaw, mouth (nose and mouth), hair (crown, bangs, side, long, braids), body (neck, shoulders, arms, legs, clothes), hands, ear, ornament. For each: its outline in words, where it starts and ends, and the bends that matter. Do not repeat the thing sheet. For a thing made of repeated units (a small braid, a frill, a chain) give the unit, how many there are and at which rows each one closes, never its edges row by row: a helper who gets edges traces them and the units are lost.',
    '3. What lies in front of what, and every place where two things meet or one hides the other: which line stops at which edge. These places are lost most easily when parts are drawn one by one.',
    '4. The five to nine long lines that carry the picture: for each its ends and bends in dots and rows, and how many dots it crosses in a row between two bends.',
    '5. What to leave out at this size and why, and what must not be left out.',
    'Describe shapes and slopes, not glyphs. If the bustline or the hands cannot be seen in the picture, run `skip bust --file ' + CV + ' --at "r0..r1:x0..x1" --why ...` / `skip hands ...` with the place where they would be; the first call shows which lines the source has there, the second one skips. Do not skip what is visible, and name in the plan the side of the body and the crease under the arm when the source shows them.',
  ].join('\n\n'), {
    phase: '계획', label: '계획 세우기',
    schema: { type: 'object', properties: { written: { type: 'boolean' }, summary: { type: 'string' }, skipped: { type: 'array', items: { type: 'string' } }, big: { type: 'array', items: { type: 'string' }, description: 'Ornaments so large that they shape the outline of the whole picture (a hat, wings, big horns), one or two words each, at most two; empty when there are none. Each gets a helper of its own' } }, required: ['written', 'summary', 'skipped', 'big'] },
  })
  mark('계획')
  if (!plan || !plan.written) return stop('계획', plan && plan.summary)
  big = plan.big.slice(0, 2)
}

if (doing('얼굴')) {
  phase('얼굴')
  const face = await draw('얼굴', '얼굴 그리기', 'the jaw, then nose and mouth. Parts `jaw` and `mouth`, in this order, each with its own `rules`. Jaw and face outline matter most after the eyes; they may leave the source a little when that keeps the same person. Copy name: face.')
  if (!face || !face.finished) return stop('얼굴', 'not finished')
  reviews.face = await review('얼굴', '얼굴 검수', 'Review the jaw and the nose and mouth together with the eyes. Is it the same person as in the picture? Read `rules jaw` and `rules mouth`, then record your verdicts on the jaw with `review jaw --file ' + CV + ' --by aa-reviewer`; on the mouth with `review mouth` in the same way; `face --file ' + CV + '` shows its place.')
  if (reviews.face && reviews.face.fixes.length) await fix('얼굴', '얼굴 고치기', 'jaw, mouth', reviews.face.fixes, 'face2')
  mark('얼굴')
}

if (doing('머리')) {
  phase('머리')
  const hair = await draw('머리', '머리 그리기', 'all of the hair, braids included, as part `hair` (first patch: the whole hair). Hair is strands, not two edges around a blank: inside every mass run a few that start and end in different rows; `done hair` waits until the lines that `left` names are drawn or explained. Copy name: hair.')
  if (!hair || !hair.finished) return stop('머리', 'not finished')
  reviews.hair = await review('머리', '머리 검수', 'Review the hair. Read `rules line` and `rules hair`, then record your verdicts with `review hair --file ' + CV + ' --by aa-reviewer`. Clothes and ornaments are not drawn yet, so their absence is no fault.')
  if (reviews.hair && reviews.hair.fixes.length) await fix('머리', '머리 고치기', 'hair', reviews.hair.fixes, 'hair2')
  mark('머리')
}

if (doing('옷')) {
  phase('옷')
  const body = await draw('옷', '옷 그리기', 'neck, shoulders, arms, legs and clothes: part `body`, one long line after the other, each from end to end. If the plan names a visible bustline, part `bust` as well, with its steps; visible hands as part `hands`. Ears, hair ornaments, bows and jewellery belong to the next helper. Where the hair hangs in front of the clothes, the clothes stop at the hair. Copy name: body.')
  if (!body) return stop('옷', 'no answer')
  mark('옷')
}

if (doing('장식')) {
  phase('장식')
  const YIELD = 'When a line of the hair or the clothes runs through the place of an ornament that lies in front of it, take that piece away from the hair or clothes layer by the tool, so that the line stops at the edge.'
  for (const [i, thing] of big.entries()) await draw('장식', '큰 장식: ' + thing, 'only this one thing: ' + thing + ' (part `ornament`, with a layer name of its own). It is large and shapes the outline of the whole picture, so its long edges come first, each from end to end, then where it rests on the hair or the body, then what lies on it. All other ornaments belong to the next helper. ' + YIELD + ' Copy name: big' + (i + 1) + '.')
  const orn = await draw('장식', '장식 그리기', 'ears (part `ear`) and all ornaments' + (big.length ? ' except what already stands (' + big.join(', ') + ')' : '') + ': hair ornaments, bows, pins, jewellery, tassels (parts `ornament:<name>`). ' + YIELD + ' Copy name: ornament.')
  if (!orn) return stop('장식', 'no answer')
  mark('장식')
}

if (doing('전체 확인')) {
  phase('전체 확인')
  const WHOLE = 'Run `canvas export --file ' + CV + ' --out-aa result.txt --out-white result.png` and open result.png at real size. Review the whole picture: first say what each area reads as without the source, then go through the source thing by thing. Look hardest at the long lines of limbs and clothes, which nobody has reviewed yet, at the places where two parts meet, since different helpers drew them, and at whether the parts look drawn by one hand. Run `check --aa result.txt`, `steps --file ' + CV + '` and `report --file ' + CV + '`, and record a review (`review <part> --file ' + CV + ' --by aa-reviewer`) for every part that says NOT REVIEWED. At most the ten findings that matter most.'
  const blind = await run([
    'You look at a finished text picture as a stranger. Work only in ' + DIR + ' and open nothing there but the picture that the command below names: not the source, the plan, the sheet or any note.',
    'Run from that folder: ' + T + ' things --file ' + CV + ' --blind --by stranger   and open the picture it names with Read. Say for every number what it reads as, where it ends, and which two read as one thing; "cannot tell" is an answer. Hand it in with --seen as the print says. Only after that open framed/color.png and give the verdicts with --verdict. An ordinary outline that reads well is ok.',
    'Return which things need work and why.',
  ].join('\n\n'), { phase: '전체 확인', label: '모르는 눈으로 읽기', schema: { type: 'object', properties: { unclear: { type: 'array', items: { type: 'string' }, description: 'thing: what it read as, what is missing' } }, required: ['unclear'] } })
  if (blind) log('모르는 눈으로 읽기: ' + (blind.unclear.length ? '구분이 안 되는 것 ' + blind.unclear.length + '개' : '모두 읽힘'))
  let whole = await review('전체 확인', '전체 검수', WHOLE + (blind && blind.unclear.length ? ' A stranger who did not know the source could not read these; judge them first:\n- ' + blind.unclear.join('\n- ') : ''))
  if (whole && whole.fixes.length) {
    const before = whole.fixes
    await fix('전체 확인', '전체 고치기', 'every part named in the findings', before, 'whole')
    whole = await review('전체 확인', '마지막 검수', WHOLE + ' This is the last look: one round of corrections has been made. Findings before it were:\n' + before.map(f => '- [' + f.part + '] ' + f.where + ': ' + f.fault).join('\n'))
    if (whole && whole.fixes.length) { open.push(...whole.fixes); log('남은 지적 ' + open.length + '군데는 고치지 않고 그대로 보고합니다') }
  }
  reviews.whole = whole
  mark('전체 확인')
}

return {
  plan: plan && plan.summary, skipped: plan && plan.skipped, big, notes, reviews, open, spent,
  next: given.until && given.until !== ORDER[ORDER.length - 1] ? 'Show the user the picture so far. To go on: from = the phase after ' + given.until + ', with these notes and big.'
    : 'Look at the picture yourself, run `canvas export`, and hand the user the AA with its check list, the open findings and what the helpers were not sure about.',
}
