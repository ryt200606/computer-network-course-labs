import { useState } from "react";
import raw from "../../network/evidence/shaping/measurements.jsonl?raw";

type Row = {server:string,rate_mbps:number,pair:number,ok:boolean,read_body_bytes:number,total_ms:number};
const rows:Row[] = raw.trim().split(/\r?\n/).map(line => JSON.parse(line));
const rates = [...new Set(rows.map(row => row.rate_mbps))].sort((a,b) => a-b);
function value(row: Row) {return row.read_body_bytes*8/(row.total_ms*1000)}
function median(values:number[]){const v=[...values].sort((a,b)=>a-b);const i=Math.floor(v.length/2);return v.length%2?v[i]:(v[i-1]+v[i])/2}
export function ArchiveRates(){
  const [selected,choose]=useState(0);
  const data=rows.filter(row=>row.server==="course"&&row.ok);
  return <div className="featuredchart" aria-label="隔离链路实测各档中位有效吞吐">
    <small>同一正文 · 本项目隔离链路实测</small>
    {rates.map(rate=>{
      const observed=median(data.filter(row=>row.rate_mbps===rate).map(value));
      return <div className="rate-row" key={rate}><button onClick={()=>choose(rate)}>
        <i style={{width:Math.min(100, observed / Math.max(...rates)*100)+"%"}}/>
        <strong>{observed.toFixed(2)}</strong></button><label>{rate} Mbit/s 限速</label></div>
    })}
    {selected>0&&<dialog open className="overlay"><div className="sectionhead"><h2>{selected} Mbit/s 下载样本</h2><button onClick={()=>choose(0)}>关闭</button></div>
      <p>每轮使用 8 MiB 正文。按完整正文字节数和整次请求耗时重新计算有效吞吐量。</p>
      {data.filter(row=>row.rate_mbps===selected).map(row=><details key={row.pair}>
        <summary>第 {row.pair} 对　{value(row).toFixed(3)} Mbit/s</summary>
        <p>{row.read_body_bytes} 字节，{row.total_ms.toFixed(2)} 毫秒。</p>
      </details>)}</dialog>}
  </div>
}
