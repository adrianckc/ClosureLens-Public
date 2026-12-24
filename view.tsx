import {useState} from "react"
import {Context,Data,Translate,call,download,pretty,request} from "./client"

export function theme(tr:Translate){
 return {mark:"M24 6A12 12 0 1 0 25 24 M28 5L14 20L9 15",eyebrow:tr("INVESTIGATION QUALITY","調查質量管理"),title:tr("Closure review","結案覆核"),review:tr("Evidence","證據"),samples:["01 後補證據","02 覆蓋不足","03 缺少引用","04 密碼嘗試","05 釣魚電郵","06 對照案例"]}
}

function gates(tr:Translate):Record<string,string>{
 return {REQUIRED:tr("Mandatory checks","必要檢查"),COVERAGE:tr("Source coverage","來源覆蓋"),CLAIMS:tr("Claim support","陳述依據"),CITATIONS:tr("Citation integrity","引用完整性"),OBSERVED:tr("Indicator review","指標覆核"),UNRESOLVED:tr("Open follow-ups","未解決事項"),DRAFT:tr("Draft consistency","草稿一致性")}
}
function labelKey(text:string){
 return text.normalize("NFKC").replace(/\p{Cf}/gu,"").trim().replace(/\s+/g," ").toLowerCase()
}
function meaningful(text:string){
 return /[\p{L}\p{N}]/u.test(labelKey(text))
}
function EvidenceTrail({report:r,tr,time}:Context){
 const [page,show]=useState(0)
 const {facts,receipts,duplicate_rows,missing}=r.trace
 const size=8
 const needed=Object.keys(missing.intervals).length>0||missing.checks.length>0||r.claims.some((x:Data)=>!x.citations_ok)
 return <details data-evidence-trail>
  <summary>{tr("Evidence trail","證據脈絡")}</summary>
  <p><b>{tr("Recorded facts","紀錄事實")}</b> · {facts.length} {tr("distinct events","項不同事件")} · {duplicate_rows} {tr("duplicate rows counted once","行重複紀錄已合併")}</p>
  <p>{tr("Event time comes first. Each receipt shows when it arrived. Two copies may share one origin.","先列事件時間，再列各份證據的接收時間。兩份紀錄可能來自同一來源。")}</p>
  {facts.length>0&&<div className="scroll"><table><thead><tr>
    <th>{tr("Event time","事件時間")}</th><th>{tr("Observation","觀察所得")}</th><th>{tr("Receipt · received","證據 · 接收時間")}</th>
  </tr></thead><tbody>{facts.slice(page*size,(page+1)*size).map((e:Data,i:number)=>
   <tr key={i}><td>{time(e.time)}</td><td>{e.event}<br/>{e.source} / {e.action}</td>
    <td>{e.receipts.map((n:number)=>{
     const x=receipts[n]
     return <p key={n}>{x.id} · {x.profile} · {time(x.received)} {x.late&&<b>{tr("After review","初審後")}</b>}</p>
    })}</td></tr>)}</tbody></table></div>}
  {facts.length>size&&<div className="bar">
    <button disabled={!page} onClick={()=>show(page-1)}>{tr("Previous events","上一頁")}</button>
    <span aria-live="polite">{page+1} / {Math.ceil(facts.length/size)}</span>
    <button disabled={(page+1)*size>=facts.length} onClick={()=>show(page+1)}>{tr("Next events","下一頁")}</button>
  </div>}
  <p><b>{tr("Assessment","覆核判斷")}</b> · {tr("The ledger compares stated counts with observed events. A match cannot prove cause or authorize closure.","上表按已觀察事件核對陳述數量。吻合不代表因果關係，結案仍須由人決定。")}</p>
  <p><b>{tr("Evidence still needed","待補證據")}</b> · {needed?tr("Check the following claims and source windows.","請核實以下陳述及來源時段。"):tr("No citation or coverage gaps identified. Check scope and all remaining holds.","未發現引用或覆蓋缺口。請確認範圍及其他未解決事項。")}</p>
  {r.claims.filter((x:Data)=>!x.citations_ok).map((x:Data)=>{
    const gaps=missing.citation_intervals[x.id]
    return <p key={x.id}>{x.id} · {tr("Check citations","核對引用")} · {[...x.invalid,...x.uncited].join(", ")||x.source}
      {Array.isArray(gaps)&&gaps.slice(0,4).map(([start,end]:string[])=><span key={start}><br/>{tr("No complete citation","欠缺完整引用")} · {time(start)} – {time(end)}</span>)}
      {Array.isArray(gaps)&&gaps.length>4&&<span><br/>{tr("All intervals in findings JSON","完整時段見結果 JSON")} · {gaps.length}</span>}
    </p>
  })}
  {r.sources.filter((s:Data)=>!s.complete).map((s:Data)=><p key={s.source}>{s.source} · {s.gaps.length} {tr("missing intervals","個缺失時段")}</p>)}
  {missing.checks.map(([s,a]:string[])=><p key={s+"/"+a}>{tr("Missing check","欠缺檢查")} · {s} / {a}</p>)}
 </details>
}
function Human({data,report:r,update,tr}:Context){
 const [who,assign]=useState(data.investigator||"")
 const [reviewer,enter]=useState(""),[why,note]=useState(""),[error,warn]=useState("")
 const [busy,wait]=useState(false)
 async function act(action:string){
   warn("");wait(true)
   try{const out=await call("/decision",{case:data,move:{action,reviewer,reason:why,fingerprint:r.review.fingerprint,head:r.review.head}})
     update(out.case)}catch(e){warn(String(e))}finally{wait(false)}
 }
 const valid=meaningful(reviewer)&&meaningful(why)&&!busy
 return <div>
  <p>{tr("Save the reviewed JSON to keep the record. Names are self-declared. Recording a review never changes a ticket.","請儲存覆核後的 JSON。姓名由使用者申報，覆核不會改動工單。")}</p>
  <div className="bar">
    <label>{tr("Investigator","調查員")} <input value={who} onChange={e=>assign(e.target.value)} aria-label="Investigator" maxLength={80}/></label>
    <button disabled={!meaningful(who)||who.trim()===data.investigator} onClick={()=>update({...data,investigator:who.trim()})}>{tr("Set investigator","設定調查員")}</button>
    <label>{tr("Reviewer","覆核人")} <input aria-label="Reviewer" value={reviewer} onChange={e=>enter(e.target.value)} maxLength={80}/></label>
  </div>
  <textarea rows={2} maxLength={600} aria-label="Rationale" placeholder={tr("Decision rationale and next owner","決定原因及下一位負責人")} value={why} onChange={e=>note(e.target.value)}/>
  <div className="bar">
    <button disabled={!valid} onClick={()=>act("return")}>{tr("Return for evidence","退回補證")}</button>
    <button disabled={!valid} onClick={()=>act("escalate")}>{tr("Escalate","升級處理")}</button>
    <button className="primary" disabled={!valid||!!r.blockers.length||Object.values(r.review.holds).some(Boolean)||!meaningful(data.investigator||"")||labelKey(reviewer)===labelKey(data.investigator)||who.trim()!==data.investigator} onClick={()=>act("approve")}>{tr("Record approval","記錄批准")}</button>
  </div>
  {error&&<p role="alert">{error}</p>}
  {(data.decisions||[]).map((d:Data,i:number)=><p key={i}>{d.at} · {d.reviewer} · {d.action} · {d.reason}</p>)}
 </div>
}
function Team({config,tr,lang,zone}:Context){
 const [d,set]=useState<Data>(),[error,warn]=useState("")
 const [batch,keep]=useState(""),[busy,wait]=useState(false)
 async function run(files?:File[]){
    warn("");set(undefined);keep("");wait(true)
    try{
      if(files&&files.reduce((n,f)=>n+f.size,0)>3999700)throw Error(tr("Use files under 4 MB in total.","總檔案大小須少於 4 MB。"))
      const raw=files?"["+ (await Promise.all(files.map(async f=>(await f.text()).trim()))).join(",")+"]":JSON.stringify(Object.values(config.cases))
      const out=await call("/team",'{"cases":'+raw+"}")
      keep(raw);set(out)
    }catch(e){warn(String(e))}finally{wait(false)}
 }
 async function save(kind:string){
    warn("");wait(true)
    try{
      const body='{"cases":'+batch+',"options":'+JSON.stringify({language:lang,zone})+'}'
      const response=await request("/team/reports/"+kind,body)
      download(await response.blob(),"ClosureLens-team-"+lang+"."+kind)
    }catch(e){warn(String(e))}finally{wait(false)}
 }
 return <>
  <p>{tr("Count each case once. Review recurring process gaps without ranking individual analysts.","每宗案例只計一次，查看流程中重複出現的缺口。系統不會為個別調查員排名。")}</p>
  <div className="bar"><button disabled={busy} onClick={()=>void run()}>{tr("Review six samples","覆核六宗範例")}</button>
   <label className="file">{tr("Open case files","開啟多份案例")} ↑<input type="file" multiple disabled={busy} accept=".json" onChange={async e=>{
    const files=Array.from(e.target.files||[]);e.target.value=""
    if(!files.length)return
    await run(files)}}/></label>
   {d&&<button onClick={()=>download(pretty(d),"ClosureLens-team.json")}>{tr("Save aggregate results","儲存統計結果")}</button>}
   {d&&["html","pdf"].map(k=><button key={k} disabled={busy} onClick={()=>void save(k)}>{tr("Team report","團隊報告")} · {lang} · {k.toUpperCase()}</button>)}</div>
  {error&&<p role="alert">{error}</p>}
  {d&&<><p>{tr("Cases","案例")} {d.total}　 {tr("Blocked","未通過")} {d.blocked}　 {tr("Changed","判斷有變")} {d.changed}　 {tr("Stale reviews","待重審")} {d.decisions.stale}　 {tr("Ambiguous links","配對有歧義")} {d.ambiguous}</p>
   {!!d.held&&<p className="warn">{tr("Waiting for a later cutoff","須推進覆核截點")} · {d.held}</p>}
   {d.gaps.map(([k,n]:[string,number])=><div key={k} className="team"><span>{gates(tr)[k]}</span>
    <svg width="100%" height="14"><rect width="100%" height="14" fill="#223044"/><rect width={100*n/d.total+"%"} height="14" fill="var(--accent)"/></svg><code>{n}/{d.total}</code></div>)}</>}
 </>
}

export function Review(ctx:Context){
 const {data,report:r,tr,time,update}=ctx
 const [original,replay]=useState(false),[index,focus]=useState(0),[error,warn]=useState("")
 const snapshot=original?r.previous:r
 const held=!original&&Object.values(r.review.holds).some(Boolean)
 const {sources,quality,gates:checks}=snapshot,src=sources[index]
 const keyNames=gates(tr)
 const start=Date.parse(data.start),end=Date.parse(data.end)
 const offset=(stamp:string)=>100*(Date.parse(stamp)-start)/(end-start)
 const localState:Record<string,string>={pending:tr("Pending review","尚待覆核"),approve:tr("Approval recorded","已記錄批准"),return:tr("Returned for evidence","已退回補證"),escalate:tr("Escalated","已升級處理"),stale:tr("Evidence changed · renew review","資料已改動，須重新覆核")}
 const verdict=(v:string)=>ctx.lang==="en"?v:({SUPPORTED:"有證據支持",CONTRADICTED:"證據矛盾",CITATION_GAP:"引用不足",INSUFFICIENT_EVIDENCE:"證據不足",UNLINKED:"未連結",COUNT_MISMATCH:"數量不符"} as Record<string,string>)[v]||v
 async function attach(file?:File){
    warn("")
    try{
      if(file&&file.size>3500000)throw Error("Use a finding under 3.5 MB")
      const raw=file?(await file.text()).trim():await (await fetch("/handoff/sample")).text()
      const {detection,...rest}=data
      await call("/analyze",JSON.stringify(rest).slice(0,-1)+',"detection":'+raw+"}")
      const report=JSON.parse(raw)
      update({...data,detection:report})
    }catch(e){warn(String(e))}
 }
 return <>
  <div className="status">
   <div><h2 className={snapshot.blockers.length||held?"bad":"good"}>{tr(snapshot.mode,snapshot.blockers.length||held?"須進一步調查":"可交人工覆核")}</h2>
   <code>{data.case_id} · {data.policy} · {original?tr("Original snapshot","原有快照"):localState[r.review.state]}</code></div>
   <button onClick={()=>replay(!original)}>{original?tr("Include later evidence","包括後補證據"):tr("Replay original review","重播初次覆核")}</button>
  </div>
  <div className="metrics">
   <div><b>{snapshot.claims.filter((x:Data)=>x.result==="SUPPORTED").length}/{snapshot.claims.length}</b>{tr("Supported claims","有依據的陳述")}</div>
   <div><b>{snapshot.blockers.length}</b>{tr("Blockers","阻礙事項")}</div>
   <div><b>{original?0:r.received_later.length}</b>{tr("Later records","後補證據")}</div>
   <div><b>{original?0:r.changes.length}</b>{tr("Changed verdicts","判斷有變")}</div>
  </div>
  {held&&<p className="callout">{tr("Advance the cutoff before approval. Pending receipts / gap confirmations","批准前請推進覆核截點。待核對證據 / 缺口確認紀錄")} · {r.review.holds.receipts} / {r.review.holds.gaps}</p>}
  <div className="lens plot">
   <div><h2>{tr("Evidence coverage","證據覆蓋")}</h2>
    <p>{tr("Select a source to inspect the records available at","選擇來源以檢視於以下時間可用的紀錄")} {time(original?data.reviewed:data.as_of)}.</p>
    <div className="axis"><code>{time(data.start)}</code><code>{time(data.end)}</code></div>
    {sources.map((s:Data,i:number)=><button key={s.source} className="rail" aria-pressed={index===i} onClick={()=>focus(i)}>
      <span>{s.source}</span><svg width="100%" height="26" aria-hidden="true">
       <rect width="100%" height="26" rx="3" className="covered"/>
       {s.gaps.map(([a,b]:string[],j:number)=><rect key={j} className="missing" x={offset(a)+"%"} width={Math.max(.5,offset(b)-offset(a))+"%"} height="26"/>)}</svg>
      <code>{s.coverage_pct}%</code></button>)}
    <div className="source">
     <h3>{src.source} · {src.complete?tr("Interval covered","涵蓋整個時段"):tr("Coverage gap","覆蓋缺口")}</h3>
     {src.gaps.map(([a,b]:string[],i:number)=><p key={i} className="warn">{time(a)} → {time(b)}</p>)}
     {data.evidence.filter((e:Data)=>src.evidence.includes(e.id)).map((e:Data)=><div className="gate" key={e.id}><span>{e.id} · {e.profile||"generic"} · {e.status} · {e.events.length} {tr("events","事件")}</span><code>{time(e.received)}</code></div>)}
     {!!src.confirmed.length&&<p className="bad">{tr("Confirmed gap references","已核實缺口索引")} · {src.confirmed.join(", ")}</p>}
     {!original&&!!r.changes.length&&<p className="warn">{r.changes.join(" / ")}</p>}
    </div>
   </div>
   <div><div className="between"><h2>{tr("Completeness","完整度")}</h2><span className="big">{quality}<code>/100</code></span></div>
   <p>{tr("All seven gates must pass for approval.","必須通過全部七項檢查才可批准。")}</p>
   {Object.keys(checks).map(k=><div key={k} className="gate"><span>{keyNames[k]}</span><b className={checks[k]?"good":"bad"}>{checks[k]?tr("Pass","通過"):tr("Review","覆核")}</b></div>)}
   </div>
  </div>
  <h2>{tr("Claim ledger","陳述核對")}</h2>
  <div className="scroll"><table><thead><tr>{[tr("Claim","陳述"),tr("Stated / seen","聲稱 / 觀察"),tr("Original","初審"),tr("Selected","目前"),tr("Events","事件"),tr("Uncited / invalid","未引用 / 無效")].map(h=><th key={h}>{h}</th>)}</tr></thead>
   <tbody>{snapshot.claims.map((x:Data,i:number)=><tr key={x.id}><td>{x.id} · {x.source} / {x.action}</td><td>{x.expected} / {x.observed}</td><td>{verdict(r.previous.claims[i].result)}</td>
    <td><em className={x.result==="SUPPORTED"?"good":"bad"}>{verdict(x.result)}</em></td><td>{x.events.join(", ")||"—"}</td><td>{[...x.uncited,...x.invalid].join(", ")||"—"}</td></tr>)}</tbody></table></div>
  {snapshot.blockers.map((s:string,i:number)=><p key={i} className="warn">{s}</p>)}
  {snapshot.statements.map((s:Data,i:number)=><p key={i}>{s.origin} · {s.claim_id} · {s.count} · {verdict(s.result)}</p>)}
  {original?<p className="callout">{tr("Historical view only. Saved findings and reports always use the current cutoff.","此為歷史檢視。儲存結果及報告會使用目前的覆核截點。")}</p>:<>
   <EvidenceTrail key={r.review.fingerprint} {...ctx}/>
   <h2>{tr("MissedSignal handoff","MissedSignal 交接")}</h2>
   <div className="bar"><label className="file">↑ {tr("Attach findings","附加結果")}<input type="file" aria-label="Attach MissedSignal report" accept=".json" onChange={e=>{const f=e.target.files?.[0];e.target.value="";if(f)void attach(f)}}/></label>
    {data.case_id==="LAB-001"&&!data.detection&&<button onClick={()=>attach()}>{tr("Link paired sample","連結配對範例")}</button>}
    {data.detection&&<button onClick={()=>update({...data,detection:null})}>{tr("Detach","移除")}</button>}</div>
   {error&&<p role="alert">{error}</p>}
   {data.detection&&<div className="plot"><h3>{tr("Detection context","偵測背景")} · {r.detection_context.join(" / ")}</h3>
    <p>{tr("ID and event time correlations are leads. Check subject, source and provenance. They cannot alter claim counts or prove a telemetry gap.","編號與時間吻合只提供線索，請核對對象、來源及出處。關聯不會更改陳述計數，亦不能證明日誌有缺口。")}</p>
    {r.handoff.map((x:Data,i:number)=><div className="gate" key={i}><span>R{x.rule} / #{x.run} · {x.profile} · {x.outcome} {!x.complete&&" · ?"} {x.warnings>0&&" · ⚠ "+x.warnings}</span>
     <span className="accent">{x.late_matches.map((y:Data)=>y.event+" → "+y.refs.join(",")).join(" / ")}
     {!!x.ambiguous_events.length&&<span className="warn"> {tr("Ambiguous source","來源有歧義")} · {x.ambiguous_events.join(", ")}</span>}</span></div>)}
   </div>}
   <details><summary>{tr("Record an independent review","記錄獨立覆核")}</summary><Human {...ctx}/></details>
   <details><summary>{tr("Team quality review","團隊質量覆核")}</summary><Team {...ctx}/></details>
  </>}
 </>
}
