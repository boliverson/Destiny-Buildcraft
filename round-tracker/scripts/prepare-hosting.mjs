/** Bind this fresh copy to the project the Sites host already created. No secrets. */
import {mkdir,readFile,writeFile} from "node:fs/promises";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
const args=process.argv.slice(2);
const id=args[0]==="--project-id"&&args[1];
if(args.length!==2||typeof id!=="string"||!/^appgprj_[a-zA-Z0-9]+$/.test(id)){
 console.error("Usage: node scripts/prepare-hosting.mjs --project-id <new Site project id>");
 process.exit(2);
}
const root=dirname(dirname(fileURLToPath(import.meta.url))),path=resolve(root,".openai","hosting.json");
try{
 const old=JSON.parse(await readFile(path,"utf8"));
 if(old.project_id!==id||old.static)throw Error("This folder already belongs to a different or static Site. Use a fresh copy.");
 console.log("Existing Vault Scout manifest kept.");
}catch(e){
 if(e.code!=="ENOENT")throw e;
 await mkdir(dirname(path),{recursive:true});
 await writeFile(path,JSON.stringify({project_id:id},null,2)+"\n",{flag:"wx"});
 console.log("Vault Scout Worker manifest created for this checkout.");
}
