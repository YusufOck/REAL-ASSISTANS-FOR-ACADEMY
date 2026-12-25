import {test,beforeEach,afterEach} from 'node:test';
import assert from 'node:assert/strict';
import {startRealtime,websocketURL} from '../src/lib/realtime.ts';
const flush=async()=>{for(let i=0;i<8;i++)await Promise.resolve()};
beforeEach(()=>{
 globalThis.document=Object.assign(new EventTarget(),{visibilityState:'visible'});
 globalThis.window=new EventTarget();
 Object.defineProperty(globalThis,'navigator',{configurable:true,value:{onLine:true}});
});
afterEach(t=>t.mock.timers.reset());
function fixture(){
 const sockets=[],events=[],states=[];let refresh=0;
 const stop=startRealtime({url:'wss://backend.example/ws/communications/',token:()=> 'unit-test-token',refreshAuth:async()=>{refresh++},onState:v=>states.push(v),onEvent:e=>events.push(e),createSocket:url=>{const s={url,sent:[],send(v){this.sent.push(v)},close(){this.onclose?.({code:1000})}};sockets.push(s);return s}});
 return {sockets,events,states,stop,get refresh(){return refresh}};
}
test('socket URL uses the backend origin without credentials or query values',()=>{
 assert.equal(websocketURL('https://backend.example/api','https://ui.example'),'wss://backend.example/ws/communications/');
 assert.equal(websocketURL('http://127.0.0.1:9000/api','http://localhost:5173'),'ws://127.0.0.1:9000/ws/communications/');
});
test('authentication stays in the first frame; ready and events reach the app',()=>{
 const f=fixture(),s=f.sockets[0];assert.ok(!s.url.includes('unit-test-token'));
 s.onopen();assert.deepEqual(JSON.parse(s.sent[0]),{type:'authenticate',token:'unit-test-token'});
 s.onmessage({data:JSON.stringify({type:'ready'})});assert.equal(f.states.at(-1),true);assert.equal(f.events[0].type,'sync');
 s.onmessage({data:JSON.stringify({type:'message.created',message:{id:1}})});assert.equal(f.events.at(-1).type,'message.created');
 s.onmessage({data:'null'});s.onmessage({data:'bad-json'});f.stop();
});
test('disconnect refreshes expired authentication and reconnects with backoff',async t=>{
 t.mock.timers.enable({apis:['setTimeout']});const f=fixture();f.sockets[0].onclose({code:4001});await flush();assert.equal(f.refresh,1);
 t.mock.timers.tick(1000);assert.equal(f.sockets.length,2);f.stop();t.mock.timers.tick(60000);assert.equal(f.sockets.length,2);
});
test('hidden and offline tabs close sockets and reopen when active',()=>{
 const f=fixture();document.visibilityState='hidden';document.dispatchEvent(new Event('visibilitychange'));assert.equal(f.states.at(-1),false);
 document.visibilityState='visible';navigator.onLine=false;document.dispatchEvent(new Event('visibilitychange'));assert.equal(f.sockets.length,1);
 navigator.onLine=true;window.dispatchEvent(new Event('online'));assert.equal(f.sockets.length,2);f.stop();
});
