import {session,qr} from './phone.mjs';
import assert from 'node:assert/strict';
let calls=[],messages=[],states=[],listeners={},requests=[];
const sdk={EVENT:{SDK_READY:'ready',SDK_NOT_READY:'offline',KICKED_OUT:'kicked'},TYPES:{CONV_C2C:'C2C'},
create:()=>({setLogLevel(){},on(k,f){listeners[k]=f},async login(o){assert.equal(o.userID,'game_123');listeners.ready()},
createTextMessage(m){return m},async sendMessage(m){messages.push(m);return {code:0}}})};
const post=async(path,x)=>{calls.push(x.uid);return {appid:123,sign:'stub'}};
const send=await session({uid:'123',token:'stub'},t=>states.push(t),sdk,post);
assert.deepEqual(calls,['game_123']);
for(const cmd of ['hurt','#0'])await send({cmd,seq:Date.now()});
assert.equal(messages[0].to,'123');
assert.deepEqual(messages.map(m=>JSON.parse(m.payload.text)),[{code:'game_cmd',id:'hurt',token:'stub'},{code:'game_info',data:0,token:'stub'}]);
listeners.offline();
await assert.rejects(send({cmd:'hurt',seq:Date.now()}));
let shown;
await qr('abc',(t,v)=>shown=JSON.parse(v),async(p,x)=>{
 requests.push(x);
 return requests.length===1?{status:'pending',expires_in:80}:{status:'connected',uid:'123',token:'stub'}
},async()=>{});
assert.equal(requests.length,2);
assert.equal(shown.type,'game_connect');
assert.equal(shown.connect_id,requests[1].connect_id);
console.log('Offline IM and QR smoke test OK');
for(const uid of ['123','game_123',123]){
 const emitted=[];
 const mock=async(path,body)=>{
   if(path==='game_auth/query')return {status:'connected',uid,token:'stub'};
   assert.equal(body.uid,'game_123');
   return {appid:123,sign:'stub'};
 };
 await session({game_code:'abc'},t=>emitted.push(t),sdk,mock);
 assert.deepEqual(emitted,['diagnostic','online']);
}
await assert.rejects(session({uid:'123',token:'stub'},()=>{},sdk,async()=>{throw Error('rejected')}),/signature/);
const bad={...sdk,create:()=>({...sdk.create(),login:async()=>{throw {code:6206}}})};
await assert.rejects(session({uid:'123',token:'stub'},()=>{},bad,post),/im_6206/);
console.log('QR signature, IM account consistency and error cases OK');
const history=[];
const events={...sdk.EVENT,MESSAGE_RECEIVED:'message',MESSAGE_READ_BY_PEER:'peer',MESSAGE_READ_RECEIPT_RECEIVED:'receipt',NET_STATE_CHANGE:'network'};
const readSDK={...sdk,EVENT:events,create:()=>({...sdk.create(),async sendMessage(m){
 const message={...m,ID:'opaque',isPeerRead:true};
 listeners.peer({data:[message]});
 return {code:0,data:{message}};
}})};
const trial=await session({uid:'123',token:'secret'},(t,v)=>history.push([t,v]),readSDK,post);
const now=Date.now();
await trial({cmd:'hurt',seq:now});
listeners.receipt({data:[{userID:'123',messageID:'opaque',isPeerRead:true}]});
listeners.message({data:[{from:'123',conversationType:'C2C',payload:{text:'{"devices":[],"token":"secret","secret":"s"}'}}]});
assert.deepEqual(history.slice(-3),[['peer_read',now],['diagnostic',{kind:'receipt',fields:[]}],['diagnostic',{kind:'json',fields:['devices']}]]);
assert.ok(!JSON.stringify(history).includes('secret'));
assert.ok(!JSON.stringify(history).includes('opaque'));
console.log('Receipt race, duplicate callback, and field privacy OK');
