import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {fileURLToPath} from "node:url";
import ts from "typescript";

const root=fileURLToPath(new URL("../../",import.meta.url));
const src=fs.readFileSync(path.join(root,"frontend/src/packetRanges.ts"),"utf8");
const js=ts.transpileModule(src,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {missing,inspectAck}=await import("data:text/javascript;base64,"+Buffer.from(js).toString("base64"));
assert.deepEqual(missing([[2960,4440],[0,1480],[4440,5008]],5008),[[1480,2960]]);
assert.deepEqual(missing([[0,8],[5,12],[12,14]],14),[]);
const example={stream:0,endpoints:["a:1","b:2"],bases:[1000,2000],syn_seen:[true,true],
  segments:[[1,0,0,null,2,0],[2,1,0,1,18,0],[3,0,1,1,16,8],[4,0,5,1,16,6],
    [5,1,1,11,16,0],[6,1,1,11,16,0],[7,0,11,1,17,0],[8,1,1,12,16,0]]};
assert.deepEqual(inspectAck(example,0,2).controls[0].range,[0,1]);
const ack=inspectAck(example,0,5);
assert.equal(ack.unique,10);
assert.equal(ack.repeatedBytes,4);
assert.deepEqual(ack.repeated[0].repeated,[[5,9]]);
assert.deepEqual(inspectAck(example,0,6).sameAckFrames,[5]);
assert.equal(inspectAck(example,0,6).unique,0);
assert.deepEqual(inspectAck(example,0,8).controls[0].range,[11,12]);
assert.equal(inspectAck(example,0,8).unavailable,0);
const real=path.join(root,"delivery/快照/09/result.json");
if (fs.existsSync(real)) {
  const data=JSON.parse(fs.readFileSync(real,"utf8")).packet_analysis;
  const flow=data.flows.find(f=>f.stream===28);
  assert.equal(inspectAck(flow,1,3162).unique,0);
  assert.deepEqual(inspectAck(flow,1,3163).newly,[177613,178149]);
  assert.equal(inspectAck(flow,1,3163).unique,536);
  assert.equal(inspectAck(flow,1,3163).repeatedBytes,0);
  const close=inspectAck(data.flows.find(f=>f.stream===15),0,1178);
  assert.deepEqual(close.controls,[{frame:1177,name:"FIN",range:[2054,2055]}]);
}
console.log("PASS: fragment gap, unique/overlapping payload, cumulative ACK, SYN/FIN sequence positions");
