import {useState} from "react"
import type {Data} from "./client"
import {Icon,Listing,Outcome,Tag,useDesk,type Tab} from "./DeskShared"
import {shortResult} from "./DeskAnalyses"
import {relations,type Vertex,type Network} from "./investigationMap"

function ReceiptLinks({refs,rules,eventId}:{refs:number[],rules:number[],eventId?:string}){
  const {tr,v,config,choose,go}=useDesk()
  const [limit,setLimit]=useState(6)
  function replay(i:number){
    const run=v.rules[i].runs.findIndex((r:Data)=>r.late_ids.includes(eventId)||r.matched_ids.includes(eventId))
    choose(i,Math.max(0,run))
    go("detection")
  }
  return <>
    <h4>{tr("Evidence receipts","覆核證據")} · {refs.length}</h4>
    {refs.slice(0,limit).map(i=>{
      const e=v.evidence[i]
      return <button className="trace-jump" key={i} data-graph-ref={i} onClick={()=>go("review",e.id)}>
        <span>{config.profiles[e.profile][0]} · {e.id}</span>
        {e.status!=="complete"&&<Tag mood="warn">{tr("Incomplete","不完整")}</Tag>}<Icon id="right" size={15}/>
      </button>
    })}
    {refs.length>limit&&<button className="text-link" onClick={()=>setLimit(limit+12)}>{tr("Show more receipts","顯示更多證據")}</button>}
    {!!rules.length&&<>
      <h4>MissedSignal · {tr("Replay context","重播參考")}</h4>
      {rules.map(i=><button key={i} className="trace-jump" data-graph-replay={i}
        onClick={()=>replay(i)}>
        <span>{config.profiles[v.rules[i].profile][0]} · {v.rules[i].name}</span><Icon id="right" size={15}/>
      </button>)}
    </>}
  </>
}

function UnpairedMail(){
  const {v,tr}=useDesk()
  const [limit,setLimit]=useState(5)
  const missing=v.studies.ExposureLedger.rows.filter((r:Data)=>r.outcome==="confirmed"&&!r.linked.length)
  return <div data-graph-unpaired={missing.length}>
    <p>{tr("Case deliveries without independent receipts","全案欠缺獨立佐證的已送達郵件")} · {missing.length}</p>
    {missing.length>0&&<small>{missing.slice(0,limit).map((m:Data)=>m.id).join(" · ")}</small>}
    {missing.length>limit&&<button className="text-link" onClick={()=>setLimit(limit+10)}>{tr("Show more","顯示更多")}</button>}
  </div>
}

function ReviewDetail({node}:{node:Vertex}){
  const {v,tr,go,zone,time}=useDesk()
  if(node.kind==="subject")return <>
    <p>{tr("All displayed observations fall within this case scope. Verify identity separately.","圖中事件均在個案範圍內。操作人身分仍須獨立核實。")}</p>
    <Listing rows={[[tr("Subject","調查對象"),v.subject],[tr("Review cutoff","覆核截止"),time(v.as_of)+" "+zone],
      [tr("Failed checks","未通過檢查"),v.failed.length],[tr("Current owner","現任負責人"),v.owner||"—"]]}/>
    <button className="graph-open" onClick={()=>go("review")}>{tr("Review evidence","覆核證據")}<Icon id="arrow"/></button>
  </>
  if(node.kind==="source")return <>
    <p>{tr("Receipts on this page. Open one to inspect collection time and coverage.","本頁配對到的收件紀錄。選擇一份證據可核對收件時間及覆蓋範圍。")}</p>
    <ReceiptLinks refs={node.refs!} rules={[]}/>
  </>
  if(node.kind==="domain"){
    const net=v.studies.BlockImpact
    const related=net?.indicator.kind==="domain"&&net.domain_deliveries>0&&node.deliveries!.some(d=>d.domain===net.indicator.value)
    return <>
      {node.deliveries!.map((d,i)=><div className="graph-fact" key={i}>
        <strong>{d.domain}</strong><small>{d.message} · {d.trace} · {time(d.time,"time")} {zone}</small>
      </div>)}
      <UnpairedMail/>
      <button className="graph-open" onClick={()=>go("analyses","ExposureLedger")}>ExposureLedger<Icon id="arrow"/></button>
      {related&&<>
        <h4>{tr("Historical contacts","歷史連線")} · {net.indicator.value}</h4>
        <p>{tr("Check service impact before proposing a block. A shared domain alone cannot establish compromise.","建議封鎖前先核對服務影響。共用網域本身不足以證明系統受入侵。")}</p>
        <div>{net.assets.map((a:Data,i:number)=><div className="asset-pair" key={i}><b>{a.id}</b>
          <span>{a.owner}{a.critical&&<Tag mood="warn">{tr("Critical","關鍵")}</Tag>}</span></div>)}</div>
        <button className="graph-open" onClick={()=>go("analyses","BlockImpact")}>BlockImpact<Icon id="arrow"/></button>
      </>}
    </>
  }
  const o=node.event!
  const claims=v.claims.filter((c:Data)=>c.source===o.source&&c.action===o.action&&c.events.includes(o.id))
  return <>
    <div className="graph-fact"><b>{o.id}</b><small>{o.source} · {o.action}</small>
      <small>{time(o.at)} {zone}</small></div>
    {o.refs.length>1&&<p>{tr("One event. All supporting receipts are shown here, even when the graph is filtered.","同一事件只計算一次。篩選後仍列出全部相關收件紀錄。")}</p>}
    {o.delivery&&<button className="trace-jump" onClick={()=>go("analyses","ExposureLedger")}><span>
      {o.delivery.message} · {o.delivery.domain}</span><Icon id="right"/></button>}
    {claims.length>0&&<div className="graph-claims">{claims.map((c:Data)=><div className="asset-pair" key={c.id}>
      <b>{c.id}</b><Outcome value={c.result}/></div>)}</div>}
    <ReceiptLinks refs={o.refs} rules={o.replays} eventId={o.id}/>
    {!o.replays.length&&<p>{tr("No unambiguous replay match by SIEM, ID and time.","未能按 SIEM、編號及時間配對唯一的事件。")}</p>}
  </>
}

const tabs:Record<string,Tab>={MissedSignal:"detection",ClosureLens:"review",ShiftTrace:"shift"}
function ToolDetail({node}:{node:Vertex}){
  const {v,tr,go,edit,time,zone}=useDesk()
  const key=node.key,s=v.studies[key]
  if(!tabs[key]&&!s)return <>
    <p>{tr("No file linked to this case. Attach the matching analysis to see its relationships.","本案未連結這項分析。連結相符的檔案後即可查看關係。")}</p>
    <button className="graph-open" onClick={()=>edit("attach")}>{tr("Link files","連結檔案")}<Icon id="plus"/></button>
  </>
  return <>
    <div className="graph-fact">
      <b>{s?shortResult(s,tr):node.detail}</b>
      {key==="ClosureLens"&&<small>{tr("Review cutoff","覆核截止")} · {time(v.as_of)} {zone}</small>}
      {key==="ShiftTrace"&&<small>{v.owner||"—"} · {v.shift_id} · {v.acknowledged?tr("Accepted","已接更"):tr("Awaiting acceptance","待接更")}</small>}
      {key==="MissedSignal"&&<small>{tr("Recorded alerts","已記錄警報")} · {v.metrics.alerts}　{tr("Unknown counts","數目未知")} · {v.metrics.unknown_alerts}</small>}
      {s?.stale&&<Tag mood="warn">{tr("Inputs changed. Rebuild this analysis.","輸入已變更，請重建分析。")}</Tag>}
    </div>
    {key==="ExposureLedger"&&<UnpairedMail/>}
    {key==="BlockImpact"&&<p>{tr("Deliveries to this exact domain","送往此相同網域的郵件")} · {s.domain_deliveries}</p>}
    {key==="SightImpact"&&<p>{tr("Rules shared by explicit ID","按明確編號相符的規則")} · {Object.keys(s.links).length}</p>}
    {key==="QueueTwin"&&<p>{tr("Staffing simulation only. The backlog is not an observed incident count.","只供人手試算，積壓量並非實際事故數目。")}</p>}
    {key==="SecondLook"&&<p>{tr("Training cannot change the evidence, decision or handover.","演練不會更改證據、決定或交更工作。")}</p>}
    <button className="graph-open" data-open-tool={key} onClick={()=>go(tabs[key]||"analyses",tabs[key]?"":key)}>
      {tr("Open ","前往 ")}{key}<Icon id="arrow"/></button>
  </>
}

export function GraphInspector({node,map,pick}:{node:Vertex,map:Network,pick:(key:string)=>void}){
  const {tr,label}=useDesk()
  const others=map.columns.flat()
  const links=map.links.filter(l=>[l.source,l.target].includes(node.key))
  return <aside className="graph-inspector" data-graph-detail={node.key} aria-label={tr("Selected node","所選節點")}>
    <div aria-live="polite" className="graph-focus"><span className="overline"><Icon id={node.icon}/>{tr("Selected node","所選節點")}</span>
      <h3>{node.title}</h3></div>
    {node.kind==="tool"?<ToolDetail node={node}/>:<ReviewDetail node={node}/>}
    {!!links.length&&<details open={node.kind==="tool"}><summary>{tr("Connections","關聯")} · {links.length}</summary>
      {links.map(l=>{
        const key=l.source===node.key?l.target:l.source
        const target=others.find(n=>n.key===key)!
        return <button key={key} className="trace-jump" onClick={()=>pick(key)}>
          <span>{target.title}<small>{label(relations[l.kind])}</small></span><Icon id="right" size={15}/>
        </button>
      })}</details>}
  </aside>
}
