// Local pipe only. Do not print credentials, SDK messages or remote errors.
import {createInterface} from 'node:readline';
import {writeFileSync,mkdirSync} from 'node:fs';
import {join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';

export async function api(path,body){
  const response=await fetch('https://suo.jiushu1234.com/api.php/'+path,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),
    signal:AbortSignal.timeout(9000),redirect:'error'
  });
  if(!response.ok)throw Error();
  const {data,code}=await response.json();
  if(Number(code)!==1||!data)throw Error("rejected");
  return data;
}

export async function qr(game_code,emit,post=api,wait=sleep){
  const args={connect_id:randomUUID(),game_code};
  const end=Date.now()+180000;
  let shown=false;
  while(Date.now()<end){
    let info;
    try{info=await post('game_auth/query',args)}
    catch(e){throw Error(e.message==='rejected'?'qr_rejected':'qr_network')}
    if(info.status==='expired')throw Error('qr_expired');
    if(info.status==='connected')return info;
    if(info.status!=='pending')throw Error('qr_rejected');
    if(info.expires_in===0)break;
    if(!shown)emit('qr',JSON.stringify({type:'game_connect',...args}));
    shown=true;
    await wait(Math.max(1000,Number(info.retry_after_ms)||2000));
  }
  throw Error("qr_expired");
}

// Report only fixed field names. Never forward a payload, SDK ID, account or token.
const fieldNames=new Set(['code','data','id','cmd','command','status','type','name','result','success',
  'ack','messageID','message_id','msg_id','device','devices','device_list','device_count',
  'toy','toys','toy_list','toy_count','battery','connected','bluetooth','game_code','appid','sign']);
function shape(value){
  return Object.keys(value||{}).filter(k=>fieldNames.has(k)).sort();
}
export function monitor(chat,SDK,user,emit){
  const pending=new Map(), early=new Set();
  let sending=false;
  const diag=(kind,fields=[])=>emit('diagnostic',{kind,fields});
  const listen=(key,fn)=>{
    if(SDK.EVENT[key])chat.on(SDK.EVENT[key],ev=>{try{fn(ev.data)}catch{diag('unparsed')}});
  };
  const matched=id=>{
    if(!id||typeof id!=='string')return;
    const seq=pending.get(id);
    if(seq!==undefined){
      pending.delete(id);
      emit('peer_read',seq);
    }else if(sending&&early.size<64)early.add(id);
  };
  listen('NET_STATE_CHANGE',data=>{
    if(['connected','connecting','disconnected'].includes(data?.state))diag(data.state);
  });
  listen('MESSAGE_RECEIVED',messages=>{
    for(const m of messages){
      if(m?.conversationType!==SDK.TYPES.CONV_C2C||m.from!==user||m.flow==='out')continue;
      const raw=m.payload?.text??m.payload?.data;
      if(typeof raw!=='string'||raw.length>16384){diag('other');continue}
      let obj;
      try{obj=JSON.parse(raw)}catch{diag('text');continue}
      if(!obj||typeof obj!=='object'||Array.isArray(obj)){diag('other');continue}
      const fields=new Set(shape(obj));
      if(obj.data&&typeof obj.data==='object')for(const k of shape(obj.data))fields.add(k);
      diag('json',[...fields]);
    }
  });
  listen('MESSAGE_READ_BY_PEER',messages=>{
    for(const msg of messages){
      if(msg?.conversationType!==SDK.TYPES.CONV_C2C||msg.to!==user||msg.isPeerRead!==true)continue;
      diag('read');
      matched(msg.ID);
    }
  });
  listen('MESSAGE_READ_RECEIPT_RECEIVED',receipts=>{
    for(const info of receipts){
      if(info?.userID!==user||info.isPeerRead!==true)continue;
      diag('receipt');
      matched(info.messageID);
    }
  });
  return {
    begin(){sending=true;early.clear()},
    sent(seq,msg){
      sending=false;
      const id=msg?.ID;
      if(typeof id!=='string'||!id){diag('untracked');return}
      pending.set(id,seq);
      if(pending.size>512)pending.delete(pending.keys().next().value);
      if(early.has(id)||msg.isPeerRead===true||msg.readReceiptInfo?.isPeerRead===true)matched(id);
      early.clear();
    }
  };
}

export async function session(input,emit,SDK,post=api){
  const auth=input.game_code?await qr(input.game_code,emit,post):input;
  const user=String(auth.uid??'').trim().replace(/^game_/,'');
  const token=typeof auth.token==='string'?auth.token.trim():'';
  if(!/^\d+$/.test(user)||!token)throw Error('account');
  const uid='game_'+user;
  // The signature must be issued for exactly the ID passed to chat.login.
  let sign;
  try{sign=await post('user/game_sign',{uid,token})}
  catch(e){throw Error(e.message==='rejected'?'signature':'sign_network')}
  if(!Number(sign?.appid)||!sign?.sign)throw Error('sign_format');
  emit('diagnostic',{kind:'signature',fields:shape(sign)});
  let ready=false;
  let chat;
  try{chat=SDK.create({SDKAppID:Number(sign.appid)})}catch{throw Error('sdk')}
  chat.setLogLevel(3);
  const tracker=monitor(chat,SDK,user,emit);
  chat.on(SDK.EVENT.SDK_READY,()=>{ready=true;emit('online')});
  chat.on(SDK.EVENT.SDK_NOT_READY,()=>{if(ready){ready=false;emit('offline')}});
  chat.on(SDK.EVENT.KICKED_OUT,()=>{ready=false;emit('kicked')});
  let timer;
  try{
    const result=await Promise.race([
      chat.login({userID:uid,userSig:sign.sign}),
      new Promise((_,reject)=>{timer=setTimeout(()=>reject({code:'timeout'}),18000)})
    ]);
    if(result?.code)throw result;
  }catch(e){
    const number=String(e?.code??'');
    throw Error('im_'+(/^\d{1,7}$/.test(number)||number==='timeout'?number:'unknown'));
  }finally{clearTimeout(timer)}
  return async ({cmd,seq})=>{
    if(!ready||typeof cmd!=='string'||!cmd||cmd.length>128||Date.now()-seq>1200)throw Error();
    const item=cmd.startsWith('#')?{code:'game_info',data:Number(cmd.slice(1)),token}:{code:'game_cmd',id:cmd,token};
    const msg=chat.createTextMessage({to:user,conversationType:SDK.TYPES.CONV_C2C,payload:{text:JSON.stringify(item)}});
    tracker.begin();
    const res=await chat.sendMessage(msg);
    if(Number(res.code)!==0)throw Error();
    emit('sent',seq);
    tracker.sent(seq,res.data?.message??msg);
  };
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const emit=(type,value='')=>process.stdout.write('RELAY '+JSON.stringify({type,value})+'\n');
  console.log=console.warn=console.info=console.debug=console.error=()=>{};
  const lines=createInterface({input:process.stdin});
  lines.on('close',()=>process.exit(0));
  let send,started=false,scan=false;
  lines.on('line',async line=>{
    try{
      const input=JSON.parse(line);
      if(!started){
        started=true;scan=Boolean(input.game_code);
        const {default:SDK}=await import('./mobile_sdk/index.js');
        send=await session(input,emit,SDK);
      }else if(send)await send(input);
      else emit('failed');
    }catch(e){
      if(send)emit('failed');
      else {
        const stage=/^(account|signature|sign_network|sign_format|sdk|im_(?:\d{1,7}|unknown|timeout))$/.test(e.message)?e.message:'unknown';
        const type=scan?(['qr_expired','qr_rejected','qr_network'].includes(e.message)?e.message:'qr_auth'):'login_failed';
        try{
          const dir=join(process.env.LOCALAPPDATA,'Yokonex-Relay-Local');
          mkdirSync(dir,{recursive:true});
          writeFileSync(join(dir,'last-login-error.txt'),new Date().toISOString()+' '+type+' '+stage);
        }catch{}
        emit(type,stage);process.exitCode=1;setTimeout(()=>process.exit(1),80)
      }
    }
  });
}
