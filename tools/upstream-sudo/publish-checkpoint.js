// SPDX-License-Identifier: GPL-3.0-or-later
// This is a code-mode factory: new Function('tools', 'store', 'notify', source).
// The caller supplies the already authorized GitHub tools and exact plan paths.
// Payloads stay in orchestration memory and scratch; progress contains metadata.
return async function publishCheckpoint(config) {
 const sq=s=>"'"+String(s).replace(/'/g,"'\\''")+"'";
 const run=async(cmd,max=1500)=>{const r=await tools.exec_command({cmd,max_output_tokens:max,yield_time_ms:10000});if(r.exit_code!==0)throw Error("Publication command failed: "+r.output.slice(0,500));return r.output.trim();};
 const get=async url=>{const r=await tools.mcp__codex_apps__github_fetch({url});store("last_publication_fetch",r);if(r.isError)throw Error("GitHub read failed");return JSON.parse(r.structuredContent.content);};
 const plan=JSON.parse(await run("cat "+sq(config.directory+"/prepared.json"),6000));
 const base="https://api.github.com/repos/"+config.repository;
 const refURL=base+"/git/ref/heads/"+config.branch.split("/").map(encodeURIComponent).join("/");
 let status=JSON.parse(await run("python3 "+sq(config.helper)+" status "+sq(config.directory),3500));
 if(status.plan_sha256!==plan.plan_sha256)throw Error("Validated journal differs from the loaded plan");
 const sameParents=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((p,i)=>p&&Object.keys(p).sort().join(",")==="sha,tree"&&p.sha===b[i].sha&&p.tree===b[i].tree);
 const parents=plan.version===2?[{sha:plan.parent,tree:plan.base_tree}]:plan.parents;
 if(!sameParents(parents,status.parents))throw Error("Validated parent bindings differ from the loaded plan");
 const head=await get(refURL);
 const receiptPath=config.directory+"/remote-commit.json";
 const priorText=await run("python3 -c "+sq("from pathlib import Path; import sys; p=Path(sys.argv[1]); print(p.read_text() if p.exists() else 'null')")+" "+sq(receiptPath));
 let receipt=JSON.parse(priorText);
 if(receipt && receipt.plan_sha256!==plan.plan_sha256)throw Error("Commit receipt is from another plan");
 if(receipt && (receipt.repository!==config.repository || receipt.branch!==config.branch))throw Error("Commit receipt destination differs or lacks a repository binding; inspect the saved publication");
 if(receipt){
  const recorded=receipt.parents===undefined&&plan.version===2?[{sha:receipt.parent,tree:plan.base_tree}]:receipt.parents;
  if(receipt.parent!==plan.parent||receipt.tree!==plan.expected_tree||receipt.local_candidate!==plan.local_commit||!sameParents(recorded,parents))throw Error("Commit receipt parent/tree bindings do not match candidate");
 }
 if(head.object.sha!==plan.parent && head.object.sha!==receipt?.sha)throw Error("Remote branch no longer matches planned parent");
 // Parent blobs may be referenced without sending their bodies. Verify every
 // parent commit and bound tree at this destination before any remote mutation,
 // including on resume and for a merge whose tree equals its first parent's.
 const verifiedTrees=new Set();
 for(const parent of parents){
  const commit=await get(base+"/git/commits/"+parent.sha);
  if(commit.sha!==parent.sha||commit.tree?.sha!==parent.tree)throw Error("Destination parent commit/tree binding mismatch");
  if(!verifiedTrees.has(parent.tree)){
   const tree=await get(base+"/git/trees/"+parent.tree);
   if(tree.sha!==parent.tree||!Array.isArray(tree.tree))throw Error("Destination parent tree is unavailable or mismatched");
   verifiedTrees.add(parent.tree);
  }
 }
 const verifyCommit=async sha=>{
  const commit=await get(base+"/git/commits/"+sha);
  if(commit.sha!==sha||commit.tree?.sha!==plan.expected_tree||!Array.isArray(commit.parents)||commit.parents.length!==parents.length||commit.parents.some((parent,i)=>parent.sha!==parents[i].sha))throw Error("Remote commit does not match candidate tree and ordered parents");
 };
 if(receipt)await verifyCommit(receipt.sha);
 const decode64=value=>{const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";let acc=0,bits=0,out=[];for(const c of value){if(c==="=")break;const n=alphabet.indexOf(c);if(n<0)throw Error("Invalid base64");acc=(acc<<6)|n;bits+=6;if(bits>=8){bits-=8;out.push(String.fromCharCode((acc>>>bits)&255));}}return out.join("");};
 for(let batch=status.next;batch<plan.chunks;batch++){
  const meta=plan.payloads[batch];
  const reconstructed=JSON.parse(await run("python3 -c "+sq("import tempfile,os,json,sys; f,p=tempfile.mkstemp(prefix='transport-'+sys.argv[2]+'-',dir=sys.argv[1]); os.close(f); print(json.dumps(p))")+" "+sq(config.directory)+" "+batch));
  let offset=0,binary="";
  while(offset<meta.bytes){
   const part=JSON.parse(await run("python3 "+sq(config.helper)+" read "+sq(config.directory)+" --batch "+batch+" --offset "+offset+" --length 8192",12000));
   if(part.plan_sha256!==plan.plan_sha256||part.offset!==offset||part.base_tree!==meta.base_tree||part.expected_tree!==meta.expected_tree||part.payload_sha256!==meta.sha256||part.payload_bytes!==meta.bytes)throw Error("Slice identity mismatch");
   const bytes=decode64(part.base64);
   if(bytes.length!==part.bytes||part.next_offset!==offset+bytes.length)throw Error("Slice length mismatch");
   const py="import base64,pathlib,sys; p=pathlib.Path(sys.argv[1]); offset=int(sys.argv[2]); data=base64.b64decode(sys.argv[3],validate=True); assert p.stat().st_size==offset; f=p.open('ab'); f.write(data); f.close()";
   await run("python3 -c "+sq(py)+" "+sq(reconstructed)+" "+offset+" "+sq(part.base64),100);
   binary+=bytes;offset=part.next_offset;
  }
  const checked=JSON.parse(await run("python3 -c "+sq("import hashlib,json,pathlib,sys; b=pathlib.Path(sys.argv[1]).read_bytes(); print(json.dumps({'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}))")+" "+sq(reconstructed),200));
  if(checked.bytes!==meta.bytes||checked.sha256!==meta.sha256)throw Error("Assembled payload mismatch");
  const entries=JSON.parse(decodeURIComponent(binary.replace(/[\s\S]/g,c=>"%"+c.charCodeAt(0).toString(16).padStart(2,"0"))));
  const created=await tools.mcp__codex_apps__github_create_tree({repository_full_name:config.repository,base_tree_sha:meta.base_tree,tree_elements:entries});
  store("last_publication_tree",created);
  let tree=created.structuredContent;if(typeof tree?.content==="string")tree=JSON.parse(tree.content);
  if(created.isError||tree?.sha!==meta.expected_tree)throw Error("Remote intermediate tree mismatch");
  status=JSON.parse(await run("python3 "+sq(config.helper)+" advance "+sq(config.directory)+" --batch "+batch+" --plan-sha256 "+plan.plan_sha256+" --tree "+tree.sha,500));
  notify({repository:config.repository,batch:batch+1,total:plan.chunks,bytes:checked.bytes,verified_tree:tree.sha});
 }
 if(status.next!==plan.chunks||status.tree!==plan.expected_tree)throw Error("Final journal tree mismatch");
 const save=async()=>{await run("python3 -c "+sq("from pathlib import Path; import os,sys,tempfile; p=Path(sys.argv[1]); fd,tmp=tempfile.mkstemp(dir=p.parent,prefix='receipt-'); f=os.fdopen(fd,'w'); f.write(sys.argv[2]+'\\n'); f.flush(); os.fsync(f.fileno()); f.close(); os.replace(tmp,p)")+" "+sq(receiptPath)+" "+sq(JSON.stringify(receipt)),100);};
 const before=await get(refURL);
 if(before.object.sha!==plan.parent && before.object.sha!==receipt?.sha)throw Error("Branch advanced during transport; inspect before ref update");
 if(!receipt){
  const created=await tools.mcp__codex_apps__github_create_commit({repository_full_name:config.repository,message:plan.message,parent_sha:plan.parent,tree_sha:plan.expected_tree,...(parents.length>1?{additional_parent_shas:parents.slice(1).map(parent=>parent.sha)}:{})});
  store("last_publication_commit",created);
  const sha=created.structuredContent?.sha;
  if(created.isError||!sha)throw Error("Commit creation returned no SHA; saved response for recovery");
  receipt={repository:config.repository,sha,parent:plan.parent,parents,tree:plan.expected_tree,local_candidate:plan.local_commit,plan_sha256:plan.plan_sha256,branch:config.branch,ref_updated:false};
  await save();
 }
 await verifyCommit(receipt.sha);
 if(before.object.sha!==receipt.sha){
  const update=await tools.mcp__codex_apps__github_update_ref({repository_full_name:config.repository,branch_name:config.branch,sha:receipt.sha,expected_sha:plan.parent,force:false});
  store("last_publication_update",update);if(update.isError)throw Error("Leased update failed");
 }
 const after=await get(refURL);if(after.object.sha!==receipt.sha)throw Error("Remote head readback differs");
 receipt.ref_updated=true;receipt.remote_readback=after.object.sha;await save();
 return {published:receipt.sha,parent:plan.parent,parents,tree:plan.expected_tree,repository:config.repository,branch:config.branch,files:plan.files,batches:plan.chunks,bytes:plan.payload_bytes};
};

