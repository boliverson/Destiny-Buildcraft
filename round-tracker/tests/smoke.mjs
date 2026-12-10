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
const env={BUILDCRAFT_ORIGIN:origin,BUNGIE_CLIENT_ID:"123",BUNGIE_CLIENT_SECRET:"not-a-real-key",BUNGIE_API_KEY:"test",BUILDCRAFT_SESSION_KEY:"0".repeat(64)};
const user={"oai-authenticated-user-id":"test"};
assert.equal((await worker.fetch(req("/bungie/connect",{headers:user}),{...env,BUILDCRAFT_ORIGIN:"http://example.com"})).status,503);
assert.equal((await worker.fetch(req("/bungie/connect",{headers:user}),{...env,BUILDCRAFT_ORIGIN:undefined})).status,503);

r=await worker.fetch(req("/bungie/connect",{headers:user}),env);const loc=new URL(r.headers.get("Location")); const stateCookie=r.headers.getSetCookie()[0].split(";")[0];assert.equal(loc.origin,"https://www.bungie.net");assert.equal(loc.searchParams.get("redirect_uri"),origin+"/bungie/return");
const saved=global.fetch;
try{
  let called=0;
  global.fetch=async function(url,options){called++; assert.match(url,/oauth\/token/); assert.equal(options.method,"POST");return Response.json({access_token:"mock-secret",expires_in:3600})};
  r=await worker.fetch(req("/bungie/return?code=example&state=wrong",{headers:{...user,cookie:stateCookie}}),env);assert.equal(called,0);assert.equal(r.headers.get("Location"),"/?bungie=failed");
  r=await worker.fetch(req("/bungie/return?code=example&state="+loc.searchParams.get("state"),{headers:{...user,cookie:stateCookie}}),env);assert.equal(called,1);assert.equal(r.headers.get("Location"),"/?bungie=connected");
  const sessionCookie=r.headers.getSetCookie().find(c=>c.startsWith("__Host-vault_session")).split(";")[0];assert.ok(!sessionCookie.includes("mock-secret"));
  global.fetch=async function(url,options){assert.equal(options.headers.Authorization,"Bearer mock-secret");return Response.json({ErrorCode:1,Response:url.includes("/User/")?{destinyMemberships:[{membershipId:"123",membershipType:3}]}:fixture})};
  r=await worker.fetch(req("/api/gear",{headers:{...user,cookie:sessionCookie}}),env);assert.equal(r.status,200);assert.equal((await r.json()).items.length,2);
  r=await worker.fetch(req("/api/gear",{headers:{"oai-authenticated-user-id":"another-user",cookie:sessionCookie}}),env);assert.equal(r.status,401);
}finally{global.fetch=saved}
console.log("Inventory normalization, page JS, OAuth state, session binding and mock inventory verified.");
