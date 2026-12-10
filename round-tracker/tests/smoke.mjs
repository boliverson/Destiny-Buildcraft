import assert from "node:assert/strict";
import {Script} from "node:vm";
import worker,{normalize} from "../worker/index.js";
const origin="https://example-vault-scout.chatgpt.site";
const req=(path,init={})=>new Request(origin+path,init);
const fixture={characters:{data:{a:{classType:1}}},profileInventory:{data:{items:[{itemHash:22,itemInstanceId:"2",bucketHash:138197802}]}},characterEquipment:{data:{a:{items:[{itemHash:10,itemInstanceId:"1",bucketHash:1498876634}]} }},characterInventories:{data:{a:{items:[]}}},itemComponents:{instances:{data:{"1":{damageType:1},"2":{primaryStat:{statHash:3897883278,value:400}}}},stats:{data:{"2":{stats:{"392767087":{value:40}}}}},reusablePlugs:{data:{"1":{plugs:{0:[{plugItemHash:8,canInsert:true}]}}}}}};
const gear=normalize(fixture);
assert.equal(gear.length,2); assert.equal(gear[0].equipped,true); assert.deepEqual(gear[0].choices,[8]); assert.equal(gear[1].stats.Health,40);
let r=await worker.fetch(req("/"),{}); assert.equal(r.status,200); assert.match(await r.text(),/Copy gear for Buildcraft/);
r=await worker.fetch(req("/client.js"),{}); const js=await r.text(); new Script(js);assert.match(js,/join\("\\n"\)/);
r=await worker.fetch(req("/api/sample"),{}); assert.equal((await r.json()).items.length,3);
assert.deepEqual(await (await worker.fetch(req("/api/status"),{})).json(),{ready:false,signed:false});
assert.equal((await worker.fetch(req("/api/gear"),{})).status,401);
assert.equal((await worker.fetch(req("/api/inventory-snapshot"),{})).status,401);
const env={BUILDCRAFT_ORIGIN:origin,BUNGIE_CLIENT_ID:"123",BUNGIE_CLIENT_SECRET:"not-a-real-key",BUNGIE_API_KEY:"test",BUILDCRAFT_SESSION_KEY:"0".repeat(64)};
const user={"oai-authenticated-user-id":"test"};
assert.equal((await worker.fetch(req("/bungie/connect",{headers:user}),{...env,BUILDCRAFT_ORIGIN:"http://example.com"})).status,503);
assert.equal((await worker.fetch(req("/bungie/connect",{headers:user}),{...env,BUILDCRAFT_ORIGIN:undefined})).status,503);

r=await worker.fetch(req("/bungie/connect",{headers:user}),env);const loc=new URL(r.headers.get("Location")); const stateCookie=r.headers.getSetCookie()[0].split(";")[0];assert.equal(loc.origin,"https://www.bungie.net");assert.equal(loc.searchParams.get("redirect_uri"),origin+"/bungie/return");
const saved=global.fetch;
try{
  let called=0;
  global.fetch=async function(url,options){called++; assert.match(url,/oauth\/token/); assert.equal(options.method,"POST");assert.equal(options.redirect,"manual");assert.ok(options.signal instanceof AbortSignal);return Response.json({access_token:"mock-secret",expires_in:3600})};
  r=await worker.fetch(req("/bungie/return?code=example&state=wrong",{headers:{...user,cookie:stateCookie}}),env);assert.equal(called,0);assert.equal(r.headers.get("Location"),"/?bungie=state_changed");
  r=await worker.fetch(req("/bungie/return?code=example&state="+loc.searchParams.get("state"),{headers:{...user,cookie:stateCookie}}),env);assert.equal(called,1);assert.equal(r.headers.get("Location"),"/?bungie=connected");
  const callback=()=>worker.fetch(req("/bungie/return?code=example&state="+loc.searchParams.get("state"),{headers:{...user,cookie:stateCookie}}),env);
  for(const [response,reason] of [
    [new Response(null,{status:302,headers:{Location:"https://example.invalid/"}}),"token_redirect"],
    [new Response("not JSON"),"token_format"],
    [Response.json({error:"invalid_client",error_description:"never show this"},{status:400}),"invalid_client"],
    [Response.json({error:"unknown",error_description:"never show this"},{status:400}),"token_rejected"],
  ]){
    let hits=0;
    global.fetch=async (_url,options)=>{hits++;assert.equal(options.redirect,"manual");return response};
    const result=await callback();
    assert.equal(result.headers.get("Location"),"/?bungie="+reason);
    assert.equal(hits,1);
    assert.ok(!result.headers.getSetCookie().some(x=>x.startsWith("__Host-vault_session")));
  }
  global.fetch=async ()=>{throw new TypeError("synthetic network failure")};
  assert.equal((await callback()).headers.get("Location"),"/?bungie=token_network");
  const sessionCookie=r.headers.getSetCookie().find(c=>c.startsWith("__Host-vault_session")).split(";")[0];assert.ok(!sessionCookie.includes("mock-secret"));
  global.fetch=async function(url,options){assert.equal(options.headers.Authorization,"Bearer mock-secret");return Response.json({ErrorCode:1,Response:url.includes("/User/")?{destinyMemberships:[{membershipId:"123",membershipType:3}]}:fixture})};
  r=await worker.fetch(req("/api/gear",{headers:{...user,cookie:sessionCookie}}),env);assert.equal(r.status,200);assert.equal((await r.json()).items.length,2);
  r=await worker.fetch(req("/api/gear",{headers:{"oai-authenticated-user-id":"another-user",cookie:sessionCookie}}),env);assert.equal(r.status,401);
  const signed={headers:{...user,cookie:sessionCookie}};
  const profile=structuredClone(fixture);
  profile.itemComponents.sockets={data:{"1":{sockets:[{}, {}, {plugHash:9}]}}};
  const manifest={version:"synthetic",jsonWorldComponentContentPaths:{en:{
    DestinyInventoryItemDefinition:"/common/destiny2_content/json/en/synthetic.json"
  }}};
  let calls=[];
  const apiFixture=(live=profile,profileStatus=200,errorCode=1)=>async (url,options)=>{
    assert.equal(options.method??"GET","GET");
    calls.push(url);
    if(url.endsWith("/Manifest/")){
      assert.equal(options.headers.Authorization,undefined);
      return Response.json({ErrorCode:1,Response:manifest});
    }
    assert.equal(options.headers.Authorization,"Bearer mock-secret");
    if(url.includes("/User/"))return Response.json({ErrorCode:1,Response:{
      destinyMemberships:[{membershipId:"123",membershipType:3}]
    }});
    assert.ok(url.endsWith("?components=102,200,201,205,300,304,305,310"));
    return Response.json({ErrorCode:errorCode,Response:live},{status:profileStatus});
  };
  const download=()=>worker.fetch(req("/api/inventory-snapshot",signed),env);
  global.fetch=apiFixture();
  r=await download();
  assert.equal(r.status,200);
  assert.equal(r.headers.get("Cache-Control"),"no-store");
  assert.match(r.headers.get("Content-Disposition"),/attachment/);
  const snapshot=await r.json();
  assert.equal(snapshot.format,"buildcraft-bungie-v1");
  assert.equal(snapshot.manifest.version,"synthetic");
  assert.equal(snapshot.vault[0].itemInstanceId,"2");
  assert.equal(snapshot.characters[0].equipment[0].itemInstanceId,"1");
  assert.equal(snapshot.components.sockets["1"].sockets[2].plugHash,9);
  assert.equal(snapshot.components.reusablePlugs["1"].plugs[0][0].plugItemHash,8);
  assert.deepEqual(Object.keys(snapshot.characters[0]).sort(),["classType","equipment","inventory"]);
  assert.equal(calls.length,3);

  global.fetch=apiFixture({...profile,itemComponents:{}});
  r=await download();
  assert.equal(r.status,200);
  assert.equal((await r.json()).components.instances,null);
  global.fetch=apiFixture({...profile,characterEquipment:{data:{}}});
  r=await download();
  assert.equal(r.status,502);
  assert.match((await r.json()).error,/complete vault/);
  global.fetch=apiFixture(profile,401,99);
  r=await download();
  assert.equal(r.status,401);
  assert.match((await r.json()).error,/expired/);
  global.fetch=apiFixture(profile,200,5);
  r=await download();
  assert.equal(r.status,502);
  assert.match((await r.json()).error,/could not return/);

}finally{global.fetch=saved}
console.log("Inventory normalization, page JS, OAuth state, session binding, read-only snapshot download and Bungie failure cases verified.");
