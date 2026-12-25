/* Two-account chat and background notification acceptance.
 * node qa/messaging_browser.cjs ui-origin api-root accounts-file output-dir [--allow-live-writes]
 * Live checks use the original controlled demo accounts, leaving presentation accounts untouched.
 * Chat history is intentionally retained; only this run's project/notifications are cleaned.
 */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
  const [ui, api, accountsFile, output, ...flags] = process.argv.slice(2);
  const requireWebsocket = flags.includes('--require-websocket');
  const live = ui.startsWith('https:');
  if (live) { assert.ok(flags.includes('--allow-live-writes')); assert.equal(ui, 'https://www.reserchos.com.tr'); assert.equal(api, 'https://real-assistans-for-academy.onrender.com/api'); }
  else { assert.equal(new URL(ui).hostname, '127.0.0.1'); assert.equal(new URL(api).hostname, '127.0.0.1'); }
  const accounts = JSON.parse(fs.readFileSync(accountsFile)).accounts;
  const selected = ['demo.lead@researchos.example', 'demo.researcher@researchos.example'].map(email => accounts.find(a => a.email === email));
  assert.ok(selected.every(Boolean));
  const title = 'QA-CHAT-' + Date.now();
  const report = {started_at: new Date().toISOString(), ui, live, require_websocket: requireWebsocket, title, checks: [], cleanup: [], websocket_frames: []};
  fs.mkdirSync(output, {recursive: true, mode: 0o700});
  const save = () => fs.writeFileSync(path.join(output, 'report.json'), JSON.stringify(report, null, 2), {mode: 0o600});
  const pass = name => { report.checks.push(name); save(); console.log('PASS ' + name); };
  let proxy;
  if (live && process.env.HTTPS_PROXY) { const p = new URL(process.env.HTTPS_PROXY); proxy = {server: p.origin}; if(p.username)proxy.username=decodeURIComponent(p.username);if(p.password)proxy.password=decodeURIComponent(p.password); }
  const browser = await chromium.launch({executablePath: '/usr/bin/chromium', headless: true, args: ['--disable-dev-shm-usage'], ...(proxy ? {proxy} : {})});
  const actors = []; let project;
  async function until(predicate, timeout=15000) {const start=Date.now();while(!predicate()){if(Date.now()-start>timeout)throw Error('Required WebSocket event was not observed');await new Promise(r=>setTimeout(r,50));}}
  async function actor(account, viewport) {
    const actorIndex = actors.length;
    const context = await browser.newContext({viewport}); const page = await context.newPage(); page.setDefaultTimeout(45000);
    const frames=[];
    page.on('websocket',ws=>{
      if(new URL(ws.url()).pathname!=='/ws/communications/')return;
      assert.equal(new URL(ws.url()).search,'','Authentication must never appear in the socket URL');
      ws.on('framereceived',frame=>{try{const e=JSON.parse(String(frame.payload));if(e&&typeof e.type==='string'){const record={type:e.type,message_id:e.message?.id,received_at:Date.now()};frames.push(record);report.websocket_frames.push({actor:actorIndex,...record});}}catch{}});
    });
    await page.goto(ui + '/login', {timeout: 90000});
    await page.locator('input[type=email]').fill(account.email); await page.locator('input[type=password]').fill(account.password);
    await page.locator('button[type=submit]').click(); await page.waitForURL('**/dashboard', {timeout: 100000});
    await page.getByText('Expertise Radar', {exact: true}).waitFor();
    const a = {context, page, frames}; actors.push(a); a.me = (await call(a,'GET','/researchers/me/')).data;
    if(requireWebsocket)await until(()=>frames.some(f=>f.type==='ready'));
    return a;
  }
  async function call(a, method, endpoint, data) {
    const token = await a.page.evaluate(() => localStorage.getItem('accessToken'));
    const r = await a.context.request.fetch(api + endpoint, {method, headers: {Authorization:'Bearer '+token}, ...(data === undefined ? {} : {data}), timeout: 100000});
    let body;try{body=await r.json();}catch{}return {status:r.status(),data:body};
  }
  try {
    const a = await actor(selected[0], {width:1366,height:900}); const b = await actor(selected[1], {width:412,height:824});
    pass('Two accounts sign in through independent desktop and mobile sessions');
    if(requireWebsocket)pass('Both real WebSocket connections authenticate and receive ready frames');
    const created = await call(a,'POST','/projects/',{title,summary:'Disposable notification delivery check',requirements:'Python',phase:'PLANNING',department:a.me.department});
    assert.equal(created.status,201);project=created.data.project_id;report.project_id=project;save();
    assert.equal((await call(a,'POST',`/researchers/${b.me.researcher_id}/send-request/`,{receiver_id:b.me.researcher_id,project_id:project,request_type:'invite',message:title+' automatic invitation'})).status,201);
    await b.page.getByRole('button',{name:'View notifications'}).click();await b.page.getByText(title,{exact:false}).last().waitFor();
    await b.page.getByText(title,{exact:false}).last().click();await b.page.getByText(title+' automatic invitation',{exact:false}).waitFor();
    pass('Invitation appears on the already open recipient dashboard without reloading');
    await b.page.getByPlaceholder('Message to the researcher...').fill(title+' automatic acceptance');
    await b.page.getByRole('button',{name:'ACCEPT',exact:true}).click();
    await a.page.getByRole('button',{name:'View notifications'}).click();await a.page.getByText(title,{exact:false}).last().waitFor();
    await a.page.getByText(title,{exact:false}).last().click();await a.page.getByText(title+' automatic acceptance',{exact:false}).waitFor();
    pass('Acceptance reply appears on the already open sender dashboard without reloading');
    await a.page.goto(ui+'/researcher/'+b.me.researcher_id);await a.page.getByRole('button',{name:'Message',exact:true}).click();
    await a.page.waitForURL('**/messages?peer=*');await a.page.getByLabel('Your message',{exact:true}).waitFor();
    const greeting=title+' Merhaba, bu projeden bagimsiz bir ozel mesajdir.';
    await a.page.getByLabel('Your message',{exact:true}).fill(greeting);
    const sent=a.page.waitForResponse(r=>r.request().method()==='POST'&&new URL(r.url()).pathname==='/api/messages/');const sendStart=Date.now();await a.page.getByRole('button',{name:'Send message',exact:true}).click();const sentResponse=await sent;assert.equal(sentResponse.status(),201);
    if(requireWebsocket){const id=(await sentResponse.json()).id;await until(()=>b.frames.some(f=>f.type==='message.created'&&f.message_id===id));report.first_message_push_ms=b.frames.find(f=>f.message_id===id).received_at-sendStart;pass('Recipient receives the saved message in a real WebSocket frame');}
    pass('Profile Message action opens a private conversation and sends plain text');
    await b.page.locator('[aria-label$="unread messages"]').waitFor({state:'attached'});
    pass('Recipient message counter updates while the dashboard stays open');
    await b.page.goto(ui+'/messages');await b.page.getByRole('button').filter({hasText:a.me.full_name}).click();
    await b.page.getByRole('log',{name:'Message history'}).getByText(greeting,{exact:true}).waitFor();
    await a.page.getByRole('log').getByText(greeting,{exact:true}).locator('..').getByText(/· Read$/).waitFor();
    pass('Recipient opens the inbox thread and sender receives the read receipt without reload');
    const reply=title+' Mesajini aldim, arastirma planini burada konusabiliriz.';
    if(requireWebsocket)await a.page.route('**/api/messages/**',route=>route.request().method()==='GET'?route.abort('failed'):route.continue());
    await b.page.getByLabel('Your message',{exact:true}).fill(reply);await b.page.getByRole('button',{name:'Send message',exact:true}).click();
    await a.page.getByRole('log',{name:'Message history'}).getByText(reply,{exact:true}).waitFor();
    pass('Reply arrives automatically in the already open sender conversation');
    if(requireWebsocket){await a.page.unroute('**/api/messages/**');pass('Reply renders through WebSocket while all HTTP history reads are blocked');}
    const draft=title+' unsent draft';await b.page.getByLabel('Your message',{exact:true}).fill(draft);
    const html=title+' <img src=x onerror="window.chatXss=true">';await a.page.getByLabel('Your message',{exact:true}).fill(html);await a.page.getByRole('button',{name:'Send message',exact:true}).click();
    await b.page.getByRole('log').getByText(html,{exact:true}).waitFor();assert.equal(await b.page.getByLabel('Your message',{exact:true}).inputValue(),draft);
    assert.equal(await b.page.evaluate(()=>window.chatXss===true),false);assert.equal(await b.page.getByRole('log').locator('img').count(),0);
    pass('Incoming updates preserve the draft and render HTML as inert plain text');
    if(!live){
      const retryText=title+' response lost after server commit';const keys=[];let intercepted=false;
      await a.page.route('**/api/messages/',async route=>{if(route.request().method()!=='POST'||intercepted)return route.continue();intercepted=true;keys.push(route.request().postDataJSON().client_id);const committed=await route.fetch();assert.equal(committed.status(),201);await route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled lost acknowledgement'})});});
      await a.page.getByLabel('Your message',{exact:true}).fill(retryText);await a.page.getByRole('button',{name:'Send message',exact:true}).click();await a.page.getByRole('alert').waitFor();assert.equal(await a.page.getByLabel('Your message',{exact:true}).inputValue(),retryText);
      const retried=a.page.waitForResponse(r=>r.request().method()==='POST'&&new URL(r.url()).pathname==='/api/messages/');await a.page.getByRole('button',{name:'Send message',exact:true}).click();const rr=await retried;assert.equal(rr.status(),200);assert.equal(rr.request().postDataJSON().client_id,keys[0]);
      const history=await call(a,'GET',`/messages/?peer=${b.me.researcher_id}`);assert.equal(history.data.results.filter(m=>m.body===retryText).length,1);
      pass('Lost acknowledgement keeps the draft; retry reuses its key and creates no duplicate message');
    }
    assert.equal(await b.page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2),false);pass('Mobile conversation fits the viewport without horizontal overflow');
    await a.page.reload();await a.page.getByRole('log').getByText(greeting,{exact:true}).waitFor();pass('Messages persist across a page reload');
    if(requireWebsocket&&!live){
      const before=a.frames.filter(f=>f.type==='ready').length;
      await a.context.setOffline(true);await new Promise(r=>setTimeout(r,300));await a.context.setOffline(false);
      await until(()=>a.frames.filter(f=>f.type==='ready').length>before);pass('A dropped connection reconnects and authenticates automatically');
      await a.page.routeWebSocket('**/ws/communications/',ws=>ws.close({code:1013,reason:'Controlled local socket outage'}));
      await a.page.reload();await a.page.getByRole('log').getByText(greeting,{exact:true}).waitFor();
      const fallback=title+' fallback remains durable';assert.equal((await call(b,'POST','/messages/',{recipient_id:a.me.researcher_id,body:fallback,client_id:require('node:crypto').randomUUID()})).status,201);
      await a.page.getByRole('log').getByText(fallback,{exact:true}).waitFor();pass('HTTP polling still delivers messages during a controlled WebSocket outage');
    }
    await new Promise(resolve=>setTimeout(resolve,800));await a.page.screenshot({path:path.join(output,'private-conversation.png'),fullPage:true});
    report.success=true;
  } catch(e) {report.success=false;report.failure=e.message;console.error(e.message);for(const[i,a]of actors.entries())try{await a.page.screenshot({path:path.join(output,`failure-${i}.png`),fullPage:true});}catch{}}
  finally {
    if(project){for(const a of actors){try{const me=await call(a,'GET','/researchers/me/');for(const n of me.data.notifications||[])if(n.project_id===project)report.cleanup.push({kind:'notification',status:(await call(a,'DELETE',`/notifications/${n.notification_id}/`)).status});}catch{report.cleanup.push({kind:'notification',status:'failed'});}}
    try{report.cleanup.push({kind:'project',id:project,status:(await call(actors[0],'DELETE',`/projects/${project}/`)).status});}catch{report.cleanup.push({kind:'project',status:'failed'});}}
    if(report.cleanup.some(c=>![204,404].includes(c.status)))report.success=false;
    report.finished_at=new Date().toISOString();save();await browser.close();console.log(JSON.stringify({success:report.success,checks:report.checks.length,report:path.join(output,'report.json')}));
  }
  if(!report.success)process.exitCode=1;
})().catch(e=>{console.error(e.message);process.exitCode=1;});
