// Run only on a dedicated --operator automation console. This resets and ends test worlds.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const {mkdirSync} = require('node:fs');
const {join} = require('node:path');
const [url, dir] = process.argv.slice(2);
assert(/^http:\/\/127\.0\.0\.1:\d+\/[\w-]+\/$/.test(url));
mkdirSync(dir, {recursive:true});
const get = async () => (await fetch(url+'state')).json();

async function check(browser) {
  const initial = await get();
  assert.equal(initial.operator, 'automation');
  assert.equal(initial.history.length, 0);
  const fivePoint = ['anchor', 'sonic'].includes(initial.controller);
  assert.equal(initial.capabilities.right_wrist, fivePoint);
  const p = await browser.newPage({viewport:{width:1440, height:900}, locale:'en-US'});
  const errors = [], posts = [], frames = new Set();
  p.on('pageerror', e => errors.push(e.message));
  p.on('request', req => {
    assert(req.url().startsWith(url), 'Unexpected external resource');
    if (req.url() === url+'command') posts.push(req.postDataJSON());
  });
  p.on('response', async res => {
    if (res.url() === url+'state' && res.ok()) {
      const s = await res.json().catch(() => null);
      if (s?.frame_id) frames.add(s.frame_id);
    }
  });
  const wait = (fn,arg) => p.waitForFunction(fn,arg,{timeout:30000});
  const status = value => wait(v => document.querySelector('#status').textContent === v, value);
  const photo = name => p.screenshot({path:join(dir,name+'.png')});
  const focus = () => wait(() => document.activeElement.id === 'command');
  const field = p.locator('#command');
  const keys = p.keyboard;
  const delay = n => p.waitForTimeout(n);
  await p.goto(url);
  await status('READY');
  await focus();
  assert.equal(await p.locator('#views img').count(),3);
  assert(await p.evaluate(() => [...document.querySelectorAll('#views img')].every(
    i => i.naturalWidth === 640 && i.naturalHeight === 480)));
  assert(await p.evaluate(() => document.body.scrollHeight <= innerHeight && document.body.scrollWidth <= innerWidth));
  const s = await get();
  assert.deepEqual(s.observation.cameras.map(c => c.name),['head','left_wrist','side']);
  assert.equal(s.ms,1800);
  assert.equal(s.state_version,1);
  assert(!/["](qpos|ctrl|score|audit|verification|contacts|goal_id|segmentation|depth)["]:/.test(JSON.stringify(s)));
  for (const path of ['frame','verification.json','replay.mp4','public/trace.json','scene.json','rgb/3?1']) {
    assert.equal((await fetch(url+path)).status,404);
  }
  await photo('initial');
  const submit = async (text, expected='READY', fire=null) => {
    const start = Date.now(), n = posts.length, before=await get();
    if (!fire) {
      await field.fill(text);
      await keys.press('Enter');
    } else await fire();
    for(let i=0;i<100 && posts.length===n;i++) await delay(20);
    assert.equal(posts.length,n+1,text);
    const id = posts.at(-1).id;
    let q;
    for(let i=0;i<350;i++) {
      q = await get();
      if (q.status==='ERROR' || (q.history.at(-1)?.id===id && q.status!=='EXECUTING')) break;
      await delay(80);
    }
    const row = q.history.at(-1);
    console.log(text,q.status,q.state_version,q.ms,row?.detail,row?.delta,row?.error,Date.now()-start+'ms');
    if (typeof expected === 'function') expected = expected(row);
    assert.equal(q.status,expected);
    await status(expected);
    assert.equal(q.frame_ms,q.ms);
    const executed = expected==='READY' ? text.split('|').length : Number(expected==='PARTIAL');
    assert.equal(q.state_version,before.state_version+executed);
    assert.equal(posts.length,n+1);
    assert.equal(row.id,id);
    if (expected==='REJECTED') assert.equal(q.ms,before.ms);
    return q;
  };
  const control = async name => {
    const old = (await get()).session;
    await p.click('#'+name);
    await p.click('#confirmAction');
    if (name==='reset') {
      await wait(() => !document.querySelector('#count').textContent);
      await status('READY');
      assert.notEqual((await get()).session,old);
    } else await status('CLOSED');
  };
  if (fivePoint) {
    // Test the console's error reporting when a tracker misses a target.
    // Anchor 1 retains its original READY assertions for all four commands.
    const sonic = initial.controller === 'sonic';
    const tracking = (tolerance, reason) => !sonic ? 'READY' : row => {
      const [miss, angle = 0] = row.error.split(' · ').map(parseFloat);
      assert(Number.isFinite(miss) && Number.isFinite(angle));
      if (miss <= tolerance && angle <= 3) return 'READY';
      assert.equal(row.detail, reason);
      return 'PARTIAL';
    };
    const walk = await submit(sonic ? 'F50' : 'F10', tracking(30, 'Base off target'));
    if (sonic) assert(walk.readings.base[0] - s.readings.base[0] > 30);
    await submit('T-15', tracking(3, 'Turn off target'));
    await submit('L 2 0 0', tracking(5, 'Wrist off target'));
    await submit('R 0 0 2 0 5 0', tracking(5, 'Wrist off target'));
    await p.click('[data-hand="R"]');
    await p.click('[data-mode="jog"]');
    assert(await p.locator('[data-key="c"]').isDisabled());
    await photo('right');
    await p.click('[data-mode="command"]');
    await submit('RC','REJECTED');
    await p.click('[data-hand="L"]');
    await submit('S5');
    await submit('S0');
    const grip = async text => {
      // Signed widths can differ with the CPU backend. Never require a stuck jaw.
      await field.fill(text);
      const n = (await get()).history.length;
      await keys.press('Enter');
      await wait(n => Number(document.querySelector('#count').textContent)>n, n);
      await wait(() => ['READY','PARTIAL'].includes(document.querySelector('#status').textContent));
      const state = await get();
      const w = state.readings.left.width_mm;
      console.log(text, state.status, w, 'mm');
      assert.equal(state.status,w<0 || (text==='LO' && w<1) ? 'PARTIAL' : 'READY');
      return state;
    };
    await grip('LC');
    const open = await grip('LO');
    assert.equal(open.readings.left.grip,0);
    await photo('jaw');
    await submit('ABORT empty jaw test','FINISHED');
  } else {
    await keys.type('L 10 2 -5');
    await delay(250);
    assert.equal(posts.length,0);
    await p.click('[data-camera="1"]');
    await focus();
    await p.click('[data-camera="0"]');
    await focus();
    await field.dispatchEvent('compositionstart');
    await keys.press('Enter');
    await field.dispatchEvent('compositionend');
    assert.equal(posts.length,0);
    await field.fill('');
    const paste = text => p.evaluate(t => {
      const clipboardData = new DataTransfer();
      clipboardData.setData('text/plain',t);
      const field = document.querySelector('#command');
      if(field.dispatchEvent(new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData}))) {
        document.execCommand('insertText',false,t);
      }
    },text);
    await paste('LC\nLO');
    assert.equal(await field.inputValue(),'');
    await paste('L 0.5 0 0');
    const one = await submit('L 0.5 0 0','READY',async () => {
      await keys.press('Enter');
      await keys.press('Enter');
    });
    await focus();
    assert.equal(await field.inputValue(),'');
    await keys.press('ArrowUp');
    assert.equal(await field.inputValue(),'L 0.5 0 0');
    await control('reset');
    await p.click('[data-mode="jog"]');
    await keys.press('1');
    const jog = await submit('I','READY',async () => {
      await keys.down('i'); await keys.down('i'); await keys.up('i');
    });
    assert.deepEqual(one.action,jog.action);
    await photo('jog');
    await submit('U','READY',() => p.click('[data-key="u"]'));
    await p.click('[data-mode="command"]');
    await focus();
    await submit('F10');
    await submit('T-15');
    await submit('L 2 0 0');
    await submit('S5');
    await submit('F10','REJECTED');
    await photo('rejection');
    await submit('S0');
    const closed = await submit('LC');
    assert(closed.readings.left.width_mm<1);
    const opened = await submit('LO');
    assert(opened.readings.left.width_mm>80);
    await submit('R 2 0 0','REJECTED');
    await p.check('#sequence');
    await submit('T10 | missing','REJECTED');
    const before = await get();
    await field.fill('F15 | S5 | LC');
    await keys.press('Enter');
    await status('EXECUTING');
    await delay(200);
    await keys.press('Escape');
    await status('PAUSED');
    const stopped = await get();
    assert.equal(stopped.state_version,before.state_version+1);
    assert.equal(stopped.readings.target_squat_cm,0);
    await photo('paused');
    await p.click('#resume');
    await status('READY');
    await p.reload();
    await status('READY');
    assert.equal((await get()).state_version,stopped.state_version);
    await p.check('#sequence');
    const sequence = await submit('LO | S5 | S0');
    assert.equal(sequence.history.at(-1).step,3);
    await control('reset');
    await p.check('#sequence');
    const partial = await submit('L 120 0 0 C | F10','PARTIAL');
    assert.equal(partial.readings.left.grip,0);
    assert.equal(partial.history.at(-1).step,1);
    await photo('partial');
    await submit('END','FINISHED');
  }
  await control('end');
  assert.deepEqual(errors,[]);
  assert(frames.size>8);
  console.log('PASS',s.controller,posts.length,'submissions',frames.size,'observed frames');
}

(async () => {
  const browser = await chromium.launch({channel:'chrome', headless:true});
  try {await check(browser)} finally {await browser.close()}
})().catch(e => {console.error(e); process.exitCode=1});
