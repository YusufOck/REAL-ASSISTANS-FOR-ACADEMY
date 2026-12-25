/* Isolated browser regression for slow reads, AI completion and failure feedback.
 * Run against a local build preview. All backend traffic is intercepted fixtures.
 */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({executablePath:'/usr/bin/chromium', headless:true, args:['--disable-dev-shm-usage']});
  const context = await browser.newContext({viewport:{width:1440,height:1000}});
  await context.addInitScript(() => localStorage.setItem('accessToken','local-fixture-token'));
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  let project, releaseList, holdList = false, suggestions = 0, meReads = 0, listReads = 0, feedIdentity = 1;
  const profile = {researcher_id:1,full_name:'Demo Lead',title:'Coordinator',bio:'English biography',department:1,department_name:'Demo Robotics',role:'student',skills:{Python:90},suggestions:[],notifications:[],analysis_status:'completed',is_analyzing:false};
  await page.route('**/api/**', async route => {
    const request = route.request(), endpoint = new URL(request.url()).pathname.split('/api')[1];
    let data;
    if(endpoint === '/token/') data = {access:'local-fixture-token',refresh:'local-fixture-refresh'};
    else if(endpoint === '/researchers/me/') {meReads++; data=profile;}
    else if(endpoint === '/realtime/') data={enabled:false};
    else if(endpoint === '/notifications/feed/') data={researcher_id:feedIdentity,notifications:[],unread_count:0,message_unread_count:0};
    else if(endpoint === '/projects/' && request.method()==='POST') {
      project={...request.postDataJSON(),project_id:99,pi:1,pi_name:'Demo Lead',phase:'PLANNING',analysis_status:'processing',members:[],funding:[]};
      holdList=true;
      await route.fulfill({status:201,json:project}); return;
    } else if(endpoint === '/projects/') {
      listReads++;
      if(holdList) {holdList=false; await new Promise(resolve => {releaseList=resolve;});}
      data={count:project?1:0,results:project?[project]:[],next:null,previous:null};
    } else if(endpoint === '/projects/99/suggestions/') {suggestions++;data=[{researcher_id:7,full_name:'Demo Emma Carter',score:79,department_name:'Demo Robotics'}];}
    else {throw new Error('Unexpected fixture request '+endpoint);}
    await route.fulfill({status:200,json:data});
  });
  try {
    const feedReady=page.waitForResponse(r => r.url().includes('/notifications/feed/'));
    await page.goto('http://127.0.0.1:4173/projects');
    await page.getByText('No operation detected in this sector.',{exact:true}).waitFor();
    await feedReady;
    await page.getByRole('button',{name:/START NEW PROJECT/}).click();
    await page.getByPlaceholder('Project Name (e.g., Quantum AI Lab)').fill('Local slow-read regression');
    const started=Date.now();
    await page.getByRole('button',{name:/START OPERATION/}).click();
    await page.getByRole('heading',{name:'Local slow-read regression',exact:true}).waitFor({timeout:1500});
    assert.ok(Date.now()-started<1500,'Created card must render before held list response');
    await page.getByRole('heading',{name:'Local slow-read regression',exact:true}).click();
    await page.getByRole('button',{name:/ADD PARTICIPANT/}).click();
    assert.equal(meReads,0,'Known feed identity avoids a redundant full profile read');
    await page.getByText('Analyzing project requirements',{exact:true}).waitFor();
    assert.equal(suggestions,0,'No recommendations are requested before real readiness');
    await page.waitForTimeout(1400);
    assert.equal(listReads,2,'Analysis polling must not overlap the held background list request');
    project.analysis_status='completed';
    assert.ok(releaseList,'Background list request is held'); releaseList();
    await page.getByText('Demo Emma Carter',{exact:true}).waitFor();
    assert.equal(suggestions,1);
    console.log('PASS saved card is immediate during a slow read; pending panel updates automatically with no duplicate profile query');
    await page.getByLabel('Close project recommendations').click();
    await page.getByLabel('Close project details').click();
    project.analysis_status='failed';project.analysis_error='AI provider temporarily unavailable. Please retry later.';
    await page.reload();
    await page.getByText('AI analysis needs attention',{exact:true}).waitFor();
    await page.getByRole('heading',{name:project.title,exact:true}).click();
    await page.getByRole('button',{name:/ADD PARTICIPANT/}).click();
    await page.getByRole('alert').getByText(project.analysis_error,{exact:true}).waitFor();
    assert.equal(suggestions,1,'Failed analysis must not present stale matches as successful');
    console.log('PASS failed analysis has explicit feedback and does not request misleading matches');
    feedIdentity=undefined;
    const priorReads=meReads;
    await page.reload();
    await page.getByRole('heading',{name:project.title,exact:true}).click();
    await page.getByRole('button',{name:/ADD PARTICIPANT/}).waitFor();
    assert.equal(meReads,priorReads+1,'Older feeds without identity retain a working profile fallback');
    console.log('PASS older backend feeds retain the authenticated identity fallback');
    feedIdentity=7;
    const foreignFeedReady=page.waitForResponse(r=>r.url().includes('/notifications/feed/'));
    await page.reload();await foreignFeedReady;
    await page.getByRole('heading',{name:project.title,exact:true}).click();
    await page.getByText('Restricted Access (Read-Only)',{exact:true}).waitFor();
    assert.equal(await page.getByRole('button',{name:/ADD PARTICIPANT/}).count(),0);
    assert.ok(await page.getByRole('button',{name:'ACTIVE',exact:true}).isDisabled());
    console.log('PASS another authenticated identity gets read-only project controls');
    await page.goto('http://127.0.0.1:4173/login');
    await page.locator('input[type=email]').fill('fixture@example.invalid');
    await page.locator('input[type=password]').fill('fixture-password');
    let authenticatedAt;
    const authenticated=page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/token/')).then(()=>{authenticatedAt=Date.now();});
    await page.locator('button[type=submit]').click();
    await authenticated;
    await page.waitForURL('**/dashboard');
    const loginTransitionMs=Date.now()-authenticatedAt;
    assert.ok(loginTransitionMs<900,'Successful authentication must not add an artificial one-second delay: '+loginTransitionMs+'ms');
    await page.getByText('Expertise Radar',{exact:true}).waitFor();
    assert.deepEqual(errors,[]);
    console.log('PASS successful login navigates immediately; no browser runtime errors');
    console.log(JSON.stringify({success:true,checks:5,listReads,loginTransitionMs}));
  } finally {releaseList?.();await browser.close();}
})().catch(error=>{console.error(error.message);process.exitCode=1;});
