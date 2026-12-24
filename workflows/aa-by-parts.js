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
const ORDER = ['계획', '얼굴', '머리', '옷', '장식'] // meta.phases와 같게: 본문에서는 meta를 읽을 수 없음
for (const k of ['until', 'from']) if (given[k] && !ORDER.includes(given[k])) return { stopped: 'args', needs: k + ' is one of ' + ORDER.join(', ') }
const doing = name => ORDER.indexOf(name) >= (given.from ? ORDER.indexOf(given.from) : 0) && ORDER.indexOf(name) <= (given.until ? ORDER.indexOf(given.until) : ORDER.length)

const COMMON = [
  'You are one helper in a chain that draws a line-art AA (2ch / Yaruo style Shift-JIS art, HeadKasen font, 16px glyphs on 18px rows) from a picture. Every helper starts fresh, does one job on the same canvas file and hands over. Nobody else touches the canvas while you work.',
  '',
  'Folder: ' + DIR,
  (given.source ? '- ' + given.source + ': the original picture. ' : '- ') + 'framed/color.png and framed/lineart.png: the picture as it lies under the canvas, two pixels per dot. framed/grid.png: the same with dots and rows written on it.',
  '- ' + CV + ': the canvas, rows counted from R00. The eyes stand on it and passed their review; they do not move. Everything else is fitted to them.',
  '- plan.md: what is in the picture, what lies in front of what, where parts meet, and the long lines. The thing sheet on the canvas (`things --file ' + CV + '` prints it) says what a viewer has to tell apart and what names each thing. It comes before the small bends of the source.',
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
  '- Keep every command under about a minute. Do not run `canvas export` unless your job below says so (a reviewer may, into tmp/).',
].join('\n')

const DRAW = [
  'How to draw a part:',
  '1. Read plan.md. Look at framed/color.png without any grid first: what is it, how does it sit or hang? Then at the whole canvas so far.',
  '2. For hair, ear, ornament, body, bust and hands first run `rules line --full --file ' + CV + '`: how a line is drawn, the same in every part. The helper before you read it, you did not. Then run `rules <part> --full --file ' + CV + '` (`--full`, because helpers before you have already been shown what several parts share; with `--sheet tmp/forms.png` where the part has forms) and read all of it; if the shell cuts it off, write it to tmp/ and Read it in pieces. Then hand in its read marks with `--marks`. Never filter the print or search it for the marks alone.',
  '3. List the long lines of the part before any glyph: for each one its two ends and its bends on the source, in dots and rows. Give them to `strand "x,row x,row ..." --part <part>`: it says for every stretch how many dots the line crosses in a row and which groups have that step. A group keeps to its own step; at any other slope it makes stairs, however close each piece lies to the source.',
  '4. Then choose the mark for each stretch from those that draw this slope, by eye and by what stands beside it. No list is a ranking. One mark for as long as the slope stays the same. Look at the plan of `strand` with `canvas zoom --try` before you take it over.',
  '5. A form that neither `rules` nor `strand` nor `parts` shows: look for how the diary pieces draw such a thing, do not invent one.',
  '6. Every part but the ear has numbered steps: `pick` where the part has forms, then `canvas zoom --try` with a patch or variants, choose at real size, then `canvas set --part`, then `done` twice (the second time with your answers).',
  '7. Clear every [STAIRS], [1DOT], [SLIDE] and [JOIN] of your part, and look at every [SOURCE], or know why one stays.',
  '8. Ask what is missing: `left --file ' + CV + ' --part <part>`. Draw every line a viewer needs (an outline, the crease under an arm, the side of a body, a fold that shapes the cloth, strands inside the hair) and give a reason for the others with `--leave "<number>=><why>"`; background goes as a whole place, `--leave "0..20:500..620=><why>"`.',
  '9. At the end look at the WHOLE picture at real size next to the source, not only at your part: does each thing read as what it is? Do your lines end where the neighbouring part will take over? Fix what does not.',
  '10. Copy the canvas file to tmp/after_<name>.json with the name given in your job.',
  'When the tool refuses something, do what it asks; use --break, --early or --new only with an honest reason.',
].join('\n')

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
          change: { type: 'string', description: 'what the source line does there; name no glyph' },
        },
        required: ['part', 'where', 'fault', 'change'],
      },
    },
    notes: { type: 'string', description: 'Suggestions that need no change' },
  },
  required: ['passed', 'fixes', 'notes'],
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
  const r = await run([COMMON, DRAW, 'YOUR JOB: ' + job].join('\n\n') + told(), { phase: phaseName, label, schema: DRAWN })
  if (r) {
    notes.push(label + ': ' + r.handoff + (r.left_out.length ? ' | left out: ' + r.left_out.join('; ') : '') + (r.doubts.length ? ' | not sure about: ' + r.doubts.join('; ') : ''))
    log(label + (r.finished ? ' 끝' : ' 못 끝냄') + (r.doubts.length ? ', 자신 없는 곳 ' + r.doubts.length + '군데' : ''))
  }
  return r
}

async function review(phaseName, label, job) {
  const r = await run([
    COMMON,
    'YOUR JOB: you are the reviewer and drew nothing of this. ' + job,
    'A finding is a place where something reads wrong, is missing, floats, breaks off, crosses what lies in front of it, or breaks a rule. Give the place, what is wrong and what the source line does there. Do not say which of two versions is prettier.',
  ].join('\n\n') + told(), { phase: phaseName, label, schema: REVIEWED, agentType: 'aa-craft:aa-reviewer' })
  if (r) {
    log(label + (r.passed && !r.fixes.length ? ': 통과' : ': 고칠 곳 ' + r.fixes.length + '군데'))
  }
  return r
}

async function fix(phaseName, label, parts, fixes, copyName) {
  return draw(phaseName, label, 'correct what a reviewer found. Read the rules of the parts you touch (' + parts + ') first. Check every finding on the source before changing anything: where the reviewer is wrong, leave the place and say so in `doubts`. Change nothing else that is good. Parts with numbered steps need `done` again after a change. Copy name: ' + copyName + '.\n\nFindings:\n' + fixes.map((f, i) => (i + 1) + '. [' + f.part + '] ' + f.where + ': ' + f.fault + ' -> ' + f.change).join('\n'))
}

const spent = {}, reviews = {}
let last = budget.spent(), plan = null, big = given.big || []
const mark = name => { const s = budget.spent(); spent[name] = s - last; last = s }
const stop = (at, why) => ({ stopped: at, why, notes, big, reviews, spent })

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
  const face = await draw('얼굴', '얼굴 그리기', 'the jaw, then nose and mouth. Parts `jaw` and `mouth`, in this order, each with its own `rules`. Copy name: face.')
  if (!face || !face.finished) return stop('얼굴', 'not finished')
  reviews.face = await review('얼굴', '얼굴 검수', 'Review the jaw and the nose and mouth together with the eyes. Read `rules jaw` and `rules mouth`, then record your verdicts on the jaw with `review jaw --file ' + CV + ' --by aa-reviewer`; on the mouth with `review mouth` in the same way; `face --file ' + CV + '` shows its place.')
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
  reviews.body = await review('옷', '옷 검수', 'Review the body with the clothes, and the bustline and the hands where they are drawn. Read `rules line` and the `rules` of these parts, then record your verdicts with `review body --file ' + CV + ' --by aa-reviewer`, and with `review bust` and `review hands` in the same way. Look hardest at the long lines of limbs and clothes. Ornaments are not drawn yet, so their absence is no fault.')
  if (reviews.body && reviews.body.fixes.length) await fix('옷', '옷 고치기', 'body, bust, hands', reviews.body.fixes, 'body2')
  mark('옷')
}

if (doing('장식')) {
  phase('장식')
  const YIELD = 'When a line of the hair or the clothes runs through the place of an ornament that lies in front of it, take that piece away from the hair or clothes layer by the tool, so that the line stops at the edge.'
  for (const [i, thing] of big.entries()) await draw('장식', '큰 장식: ' + thing, 'only this one thing: ' + thing + ' (part `ornament`, with a layer name of its own). It is large and shapes the outline of the whole picture, so its long edges come first, each from end to end, then where it rests on the hair or the body, then what lies on it. All other ornaments belong to the next helper. ' + YIELD + ' Copy name: big' + (i + 1) + '.')
  const orn = await draw('장식', '장식 그리기', 'ears (part `ear`) and all ornaments' + (big.length ? ' except what already stands (' + big.join(', ') + ')' : '') + ': hair ornaments, bows, pins, jewellery, tassels (parts `ornament:<name>`). ' + YIELD + ' Copy name: ornament.')
  if (!orn) return stop('장식', 'no answer')
  reviews.ornament = await review('장식', '장식 검수', 'Review the ears and all ornaments, and how they sit on the hair and the clothes, since different helpers drew them. Read `rules line` and `rules ornament`, then record your verdicts with `review ornament --file ' + CV + ' --by aa-reviewer`.')
  if (reviews.ornament && reviews.ornament.fixes.length) await fix('장식', '장식 고치기', 'ear, ornament', reviews.ornament.fixes, 'ornament2')
  mark('장식')
}

return {
  plan: plan && plan.summary, skipped: plan && plan.skipped, big, notes, reviews, spent,
  next: given.until && given.until !== ORDER[ORDER.length - 1] ? 'Show the user the picture so far. To go on: from = the phase after ' + given.until + ', with these notes and big.'
    : 'Look at the picture yourself, run `canvas export`, and hand the user the AA with its check list and what the helpers were not sure about.',
}
