const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
(async()=>{
const [ui,apiRoot,accountsPath,output,...flags]=process.argv.slice(2);
assert.ok(ui&&apiRoot&&accountsPath&&output,'Usage: ui-origin api-root accounts-file report-directory [--allow-live-writes]');
const live=new URL(ui).protocol==='https:';assert.ok(!live||flags.includes('--allow-live-writes'),'Live writes require explicit authorization flag');
if(live){assert.ok(['https://reserchos.com.tr','https://www.reserchos.com.tr'].includes(ui));assert.equal(apiRoot,'https://real-assistans-for-academy.onrender.com/api');}else{assert.ok(['127.0.0.1','localhost'].includes(new URL(ui).hostname));assert.ok(['127.0.0.1','localhost'].includes(new URL(apiRoot).hostname));}
const marker='QA-UI-'+Date.now()+'-'+crypto.randomUUID().slice(0,6);const title=marker+' Robotics';
fs.mkdirSync(output,{recursive:true});
const report={target:ui,live,marker,checks:[],apiResponses:[],browserErrors:[],cleanup:[]};
function save(){fs.writeFileSync(path.join(output,'browser-report.json'),JSON.stringify(report,null,2),{mode:0o600});}
function pass(name){report.checks.push(name);save();console.log('PASS '+name);}
let proxy;if(live){const raw=process.env.HTTPS_PROXY||process.env.https_proxy;if(raw){const p=new URL(raw);proxy={server:p.origin};if(p.username)proxy.username=decodeURIComponent(p.username);if(p.password)proxy.password=decodeURIComponent(p.password);}}
const browser=await chromium.launch({executablePath:'/usr/bin/chromium',headless:true,args:['--disable-dev-shm-usage'],...(proxy?{proxy}:{})});
const accounts=JSON.parse(fs.readFileSync(accountsPath,'utf8')).accounts;
const leadAccount=accounts.find(a=>a.email==='demo.lead@researchos.example')||accounts.find(a=>a.role==='academician');
const memberAccount=accounts.find(a=>a.email==='demo.researcher@researchos.example')||accounts.find(a=>a.role==='student');
const actors=[];let projectId;
async function actor(account,viewport={width:1366,height:900}){
 const ctx=await browser.newContext({viewport});const page=await ctx.newPage();
 page.on('pageerror',e=>report.browserErrors.push(e.message));
 page.on('response',r=>{const u=new URL(r.url());if(u.pathname.includes('/api/'))report.apiResponses.push({path:u.pathname,status:r.status(),method:r.request().method()});});
 await page.goto(ui+'/login',{waitUntil:'domcontentloaded',timeout:45000});
 await page.locator('input[type=email]').fill(account.email);await page.locator('input[type=password]').fill(account.password);
 await page.locator('button[type=submit]').click();await page.waitForURL('**/dashboard',{timeout:90000});await page.getByText('Expertise Radar',{exact:true}).waitFor();
 const value={ctx,page};actors.push(value);return value;
}
async function call(actor,method,endpoint,data){
 const token=await actor.page.evaluate(()=>localStorage.getItem('accessToken'));
 const response=await actor.ctx.request.fetch(apiRoot+endpoint,{method,headers:{Authorization:'Bearer '+token},...(data===undefined?{}:{data}),timeout:100000});
 let body=null;try{body=await response.json();}catch{}return{status:response.status(),data:body};
}
try{
 const lead=await actor(leadAccount);const member=await actor(memberAccount,{width:412,height:824});
 const me=(await call(lead,'GET','/researchers/me/')).data;const other=(await call(member,'GET','/researchers/me/')).data;
 pass('Two independent accounts sign in through UI and render dashboards');
 const refreshed=lead.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/token/refresh/')&&r.request().method()==='POST');
 await lead.page.evaluate(()=>localStorage.setItem('accessToken','invalid-functional-test-token'));await lead.page.reload();assert.equal((await refreshed).status(),200);await lead.page.getByText('Expertise Radar',{exact:true}).waitFor();pass('Invalid access token refreshes without losing the session');
 await lead.page.getByRole('textbox',{name:'Search researchers',exact:true}).fill(other.full_name);await lead.page.getByRole('textbox',{name:'Search researchers',exact:true}).press('Enter');await lead.page.waitForURL('**/users?search=*');await lead.page.getByText(other.full_name,{exact:true}).first().waitFor();pass('Dashboard search opens the matching researcher directory');
 await lead.page.goto(ui+'/users');await lead.page.getByPlaceholder('Filter by name...').fill(other.full_name);await lead.page.getByText(other.full_name,{exact:true}).first().waitFor();pass('Directory search lists another user');
 await lead.page.goto(ui+'/projects');await lead.page.getByRole('button',{name:/START NEW PROJECT/}).click();
 const startButton=lead.page.getByRole('button',{name:/START OPERATION/});assert.equal(await startButton.isDisabled(),true);
 await lead.page.getByPlaceholder('Project Name (e.g., Quantum AI Lab)').fill(title);
 await lead.page.getByPlaceholder('Project Topic (Summary)...').fill('Disposable browser acceptance project for robotics collaboration.');
 await lead.page.getByPlaceholder('Technical Requirements (AI analysis source)...').fill('Python robotics machine learning environmental monitoring');
 await lead.page.getByPlaceholder('Estimated Budget ($)').fill('-1');
 const invalid=lead.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/api/projects/')&&r.request().method()==='POST');await startButton.click();assert.equal((await invalid).status(),400);await lead.page.getByRole('alert').waitFor();
 pass('Project validation error is visible and form stays open');
 await lead.page.getByPlaceholder('Estimated Budget ($)').fill('');
 const created=lead.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/api/projects/')&&r.request().method()==='POST');await startButton.click();const res=await created;assert.equal(res.status(),201);projectId=(await res.json()).project_id;
 await lead.page.getByRole('heading',{name:title,exact:true}).waitFor();pass('Project creation succeeds with an empty optional budget');
 await lead.page.getByRole('heading',{name:title,exact:true}).click();await lead.page.getByRole('button',{name:/ADD PARTICIPANT/}).waitFor();
 await lead.page.getByRole('button',{name:/ADD PARTICIPANT/}).click();await lead.page.getByRole('heading',{name:'Project AI Matching',exact:true}).waitFor();
 pass('Project recommendation panel opens');await lead.page.getByRole('button',{name:'Close project recommendations'}).click();await lead.page.getByRole('button',{name:'Close project details'}).click();
 await lead.page.goto(ui+'/researcher/'+other.researcher_id);await lead.page.getByRole('button',{name:'Invite Peer',exact:true}).waitFor();await lead.page.getByRole('button',{name:'Invite Peer',exact:true}).click();
 await lead.page.getByText(title,{exact:true}).click();const cover=marker+' cover note';await lead.page.getByPlaceholder('Write a message to synchronize research objectives...').fill(cover);
 const sent=lead.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/send-request/'));await lead.page.getByRole('button',{name:/SEND|LAUNCH|TRANSMIT/i}).last().click();assert.equal((await sent).status(),201);pass('Profile invitation sends the typed collaboration message');
 await member.page.reload();await member.page.getByRole('button',{name:'View notifications'}).click();
 const marked=member.page.waitForResponse(r=>r.request().method()==='PATCH'&&new URL(r.url()).pathname.includes('/notifications/'));
 await member.page.getByText(title,{exact:false}).last().click();const markedResponse=await marked;assert.equal(markedResponse.status(),200);const markedId=Number(new URL(markedResponse.url()).pathname.split('/').filter(Boolean).at(-1));
 await member.page.getByRole('heading',{name:'Researcher Review',exact:true}).waitFor();await member.page.getByText(cover,{exact:false}).waitFor();
 const readNotes=await call(member,'GET','/notifications/');assert.ok(readNotes.data.results.some(n=>n.notification_id===markedId&&n.is_read));pass('Opening a notification marks it read');
 const answer=marker+' acceptance note';await member.page.getByPlaceholder('Message to the researcher...').fill(answer);
 if(!live){
  await member.page.route('**/respond-request/',route=>route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'Controlled local outage'})}),{times:1});
  const failedDecision=member.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/respond-request/'));await member.page.getByRole('button',{name:'ACCEPT',exact:true}).click();assert.equal((await failedDecision).status(),503);await member.page.getByRole('heading',{name:'Researcher Review',exact:true}).waitFor();assert.equal(await member.page.getByPlaceholder('Message to the researcher...').inputValue(),answer);pass('Controlled decision failure keeps the modal and typed reply');
 }
 const accepted=member.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/respond-request/'));await member.page.getByRole('button',{name:'ACCEPT',exact:true}).click();assert.equal((await accepted).status(),200);pass('Mobile recipient views the message and accepts with a reply');
 await lead.page.goto(ui+'/dashboard');await lead.page.getByRole('button',{name:'View notifications'}).click();await lead.page.getByText(title,{exact:false}).last().click();
 await lead.page.getByRole('heading',{name:'Request Summary',exact:true}).waitFor();await lead.page.getByText('Response Message',{exact:true}).waitFor();await lead.page.getByText(answer,{exact:false}).waitFor();await lead.page.getByText(other.full_name,{exact:true}).last().waitFor();
 await lead.page.screenshot({path:path.join(output,'response-message.png'),fullPage:true});pass('Sender sees correct responder identity and acceptance message');
 await lead.page.getByRole('button',{name:'Close request review'}).click();await lead.page.getByRole('button',{name:'View notifications'}).click();
 const row=lead.page.getByText(title,{exact:false}).last().locator('..');const deleted=lead.page.waitForResponse(r=>r.request().method()==='DELETE'&&new URL(r.url()).pathname.includes('/notifications/'));await row.getByRole('button',{name:/Delete notification/}).click();assert.equal((await deleted).status(),204);pass('Own notification is deleted through UI');
 await lead.page.goto(ui+'/projects');await lead.page.getByRole('heading',{name:title,exact:true}).click();
 const remove=lead.page.getByRole('button',{name:'Remove '+other.full_name,exact:true});await remove.waitFor();const removed=lead.page.waitForResponse(r=>r.request().method()==='DELETE'&&new URL(r.url()).pathname.endsWith('/researchers/'));await remove.click();assert.equal((await removed).status(),204);await remove.waitFor({state:'detached'});pass('Lead removes accepted participant through project UI');
 assert.equal((await call(member,'GET',`/projects/${projectId}/`)).status,404);pass('Removed participant loses private project access');
 await lead.page.screenshot({path:path.join(output,'project-after-removal.png'),fullPage:true});
 await lead.page.goto(ui+'/researcher/'+other.researcher_id);await lead.page.getByRole('button',{name:'Invite Peer',exact:true}).click();await lead.page.getByText(title,{exact:true}).click();await lead.page.getByPlaceholder('Write a message to synchronize research objectives...').fill(marker+' second invitation');
 const reinvited=lead.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/send-request/'));await lead.page.getByRole('button',{name:/Launch Operation/i}).click();assert.equal((await reinvited).status(),201);
 await member.page.goto(ui+'/dashboard');await member.page.getByRole('button',{name:'View notifications'}).click();await member.page.getByText(title,{exact:false}).last().click();await member.page.getByRole('heading',{name:'Researcher Review',exact:true}).waitFor();const refusal=marker+' rejection reason';await member.page.getByPlaceholder('Message to the researcher...').fill(refusal);
 const rejected=member.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/respond-request/'));await member.page.getByRole('button',{name:'REJECT',exact:true}).click();assert.equal((await rejected).status(),200);assert.equal((await call(member,'GET',`/projects/${projectId}/`)).status,404);pass('Recipient rejects a repeat invitation without gaining membership');
 await lead.page.goto(ui+'/dashboard');await lead.page.getByRole('button',{name:'View notifications'}).click();await lead.page.getByText(title,{exact:false}).last().click();await lead.page.getByText('Rejection Reason',{exact:true}).waitFor();await lead.page.getByText(refusal,{exact:false}).waitFor();pass('Sender sees rejection status and the typed reason');
 await member.page.goto(ui+'/register');await member.page.locator('#department_id option').nth(1).waitFor({state:'attached'});
 assert.equal(await member.page.locator('#department_id').isEnabled(),true);
 const overflow=await member.page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+2);assert.equal(overflow,false);pass('Mobile registration loads departments without horizontal overflow');
 if(!live){
  await member.page.locator('#full_name').fill('QA Browser Registration');await member.page.locator('#email').fill(marker.toLowerCase()+'@example.invalid');await member.page.locator('#department_id').selectOption({index:1});
  const password=crypto.randomBytes(24).toString('base64url');await member.page.locator('#password').fill(password);await member.page.locator('#confirmPassword').fill(password);
  const onboard=member.page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/researchers/onboard/'));await member.page.locator('button[type=submit]').click();assert.equal((await onboard).status(),201);await member.page.waitForURL('**/login');pass('Registration creates a user in the isolated local database');
 }
 assert.deepEqual(report.browserErrors,[]);report.success=true;
}catch(error){report.success=false;report.failure=error.message;console.error(error.message);}
finally{
 if(projectId){for(const a of actors){try{const me=await call(a,'GET','/researchers/me/');for(const n of me.data?.notifications||[]){if(n.project_id===projectId)report.cleanup.push({kind:'notification',status:(await call(a,'DELETE',`/notifications/${n.notification_id}/`)).status});}}catch{}}
 try{report.cleanup.push({kind:'project',id:projectId,status:(await call(actors[0],'DELETE',`/projects/${projectId}/`)).status});}catch{report.cleanup.push({kind:'project',id:projectId,status:'failed'});}}
 if(report.cleanup.some(item=>![204,404].includes(item.status))){report.success=false;report.failure='QA cleanup did not complete';}
 if(report.success){try{await actors[0].page.goto(ui+'/dashboard');await actors[0].page.getByRole('button',{name:'Shut Down System',exact:true}).click();await actors[0].page.waitForURL('**/login');assert.equal(await actors[0].page.evaluate(()=>!localStorage.getItem('accessToken')&&!localStorage.getItem('refreshToken')),true);await actors[0].page.goto(ui+'/projects');await actors[0].page.waitForURL('**/login');pass('Logout clears the session and protects private routes');}catch(e){report.success=false;report.failure=e.message;}}
 save();for(const a of actors)await a.ctx.close();await browser.close();console.log(JSON.stringify({success:report.success,checks:report.checks.length,report:path.join(output,'browser-report.json')}));
}
if(!report.success)process.exitCode=1;
})().catch(err=>{console.error(err.message);process.exit(1)});
