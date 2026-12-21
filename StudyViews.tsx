import {useState} from "react"
import type {Data} from "./client"
import {Edit,Icon,Listing,Table,Tag,useDesk} from "./DeskShared"

type Props={s:Data}
type Bars=[string,number,string?][]
const money=(cents:number)=>new Intl.NumberFormat("en-HK",{minimumFractionDigits:2,maximumFractionDigits:2}).format(cents/100)

function Band({rows}:{rows:Bars}){
  const total=rows.reduce((sum,r)=>sum+r[1],0)
  return <div className="outcome-band">
    <div className="rail" aria-hidden="true">{rows.map(([label,value,tone],i)=><i key={i} className={tone} style={{flexGrow:value}} title={label}/>)}</div>
    <div className="band-key">{rows.map(([label,value,tone],i)=><span key={i} title={total?Math.round(value/total*100)+"%":"—"}><i className={"dot "+tone}/>{label} <b>{value}</b></span>)}</div>
  </div>
}

const outcomes:Record<string,string[]>={
  confirmed:["Confirmed","確認送達"],blocked:["Blocked","已阻止"],unknown:["Unknown","未明"],
  potential:["Potential","可能送達"],local:["Local","內部處理"],outside:["No match","未命中"],
}
const colors:Record<string,string>={confirmed:"risk",blocked:"ok",potential:"warn",unknown:"info"}
const reasons:Record<string,string[]>={
  delivery_trace:["Delivery trace","送達紀錄"],block_trace:["Block trace","阻止紀錄"],trace_gap:["Missing trace interval","追蹤時段缺口"],
  condition_missing:["Condition incomplete","條件不完整"],mailbox_action:["Local action","內部動作"],
  conflicting_trace:["Conflicting traces","追蹤矛盾"],deferred:["Deferred","延遲傳送"],rule_only:["Rule match only","只符合規則"]
}
export function Mail({s}:Props){
  const {tr,label,time,zone,go}=useDesk()
  const [filter,choose]=useState("")
  const [query,search]=useState("")
  const [offset,move]=useState(0)
  const term=query.trim().toLowerCase()
  const rows:Data[]=s.rows.filter((r:Data)=>(!filter||r.outcome===filter)&&
    (!term||[r.id,...r.linked].some(key=>key.toLowerCase().includes(term))))
  const size=6
  const first=Math.min(offset,Math.max(0,Math.floor((rows.length-1)/size)*size))
  return <>
    <div className="inset measure">
      <div><h3>{tr("Message outcomes","郵件結果")}</h3><small>{time(s.start)} – {time(s.end)} {zone}</small></div>
      <Band rows={Object.keys(outcomes).map(k=>[label(outcomes[k]),s.counts[k],colors[k]||"muted"])}/>
      <p>{tr(`${s.received} messages in scope. ${s.unmatched} unmatched traces. Rule history is ${s.complete?"complete":"partial"}.`,`範圍內共 ${s.received} 封郵件。${s.unmatched} 筆未配對追蹤。規則歷史${s.complete?"完整":"未齊全"}。`)}</p>
    </div>
    <div className="cross-check">
      <div><h3>{tr("ClosureLens · independent receipts","ClosureLens · 獨立收件證據")}</h3>
        <p>{tr(`Matched trace IDs · ${s.corroborated}. Time and forwarding action must also match. Check remaining deliveries.`,`${s.corroborated} 筆追蹤的編號、時間及轉寄動作相符。未配對郵件仍須核對。`)}</p></div>
      {s.receipts.length?<div className="actions">{s.receipts.map((id:string)=><button key={id} data-cross="review" onClick={()=>go("review",id)}>{tr("Open receipt","查看證據")} · {id}<Icon id="arrow"/></button>)}</div>
        :<button data-cross="review" onClick={()=>go("review")}>{tr("Open review","查看覆核")}<Icon id="arrow"/></button>}
    </div>
    {s.domains.length>0&&<div className="inline-info">
      <span>{tr("Confirmed external domains","已確認送達的外部網域")}</span>
      {s.domains.map((d:Data)=><b key={d.domain} className="mono">{d.domain} · {d.delivered}</b>)}
      <button className="text-link" data-cross="BlockImpact" onClick={()=>go("analyses","BlockImpact")}>{tr("Check service impact","核對服務影響")}<Icon id="right"/></button>
    </div>}
    <div className="subhead"><h3>{tr("Delivery ledger","送達紀錄")+" · "+rows.length+" / "+s.received}</h3>
      <div className="actions ledger-filters">
        <input type="search" aria-label="Find message or linked trace" placeholder={tr("Message or linked trace","郵件或配對追蹤編號")} value={query} onChange={e=>{search(e.target.value);move(0)}}/>
        <select aria-label="Delivery outcome" value={filter} onChange={e=>{choose(e.target.value);move(0)}}><option value="">{tr("All outcomes","全部結果")}</option>
          {Object.entries(outcomes).map(([k,t])=><option key={k} value={k}>{label(t)}</option>)}</select>
      </div>
    </div>
    <div className="ledger"><Table caption="Delivery evidence" labels={[tr("Message","郵件"),tr("Received","收件")+" · "+zone,tr("Outcome","結果"),tr("Reason","原因"),tr("Linked traces","配對追蹤")]}>
      {rows.slice(first,first+size).map(r=><tr key={r.id} data-message={r.id}><td><b>{r.id}</b></td><td className="mono">{time(r.time)}</td><td><Tag mood={colors[r.outcome]}>{label(outcomes[r.outcome])}</Tag></td>
        <td>{r.reasons.map((k:string)=>reasons[k]?label(reasons[k]):k).join(" · ")||"—"}</td><td><span className="compact-label">{tr("Linked traces","配對追蹤")} · </span>{r.linked.join(", ")||"—"}</td></tr>)}
    </Table></div>
    {rows.length>size&&<div className="inline-info ledger-pages">
      <span aria-live="polite">{first+1}–{Math.min(first+size,rows.length)} / {rows.length}</span>
      <button aria-label="Previous messages" disabled={!first} onClick={()=>move(first-size)}>{tr("Previous","上一頁")}</button>
      <button aria-label="Next messages" disabled={first+size>=rows.length} onClick={()=>move(first+size)}>{tr("Next","下一頁")}</button>
    </div>}
    {!rows.length&&<p className="empty">{tr("No messages in this selection.","此篩選沒有郵件。")}</p>}
  </>
}

export function Network({s}:Props){
  const {v,tr,go,time,zone}=useDesk()
  const [apps,change]=useState(false)
  const rows:Data[]=apps?s.apps:s.assets
  const n=apps?s.metrics.Applications:s.metrics["Distinct endpoints"]
  return <>
    <div className="inset measure">
      <div><h3>{s.indicator.value}　<Tag mood={s.state==="current"?"info":"warn"}>{s.state}</Tag></h3>
        <small>{tr("Review time","覆核時間")} · {time(s.review)} {zone}</small></div>
      <Band rows={[[tr("Allowed","獲准"),s.allowed,"info"],[tr("Denied","拒絕"),s.denied,"muted"],[tr("Unassessable","未能評估"),s.unknown,"warn"]]}/>
      <p>{tr("Observed counts only. No network requests or enforcement. Verify owners, critical services and exceptions before any decision.","只顯示觀察所得，沒有向外查詢或執行封鎖。作決定前請核實負責人、關鍵服務及例外。")}</p>
      <div className="actions">
        <Tag mood={s.history_complete?"ok":"warn"}>{s.history_complete?tr("Complete history","歷史完整"):tr("Partial history","歷史不完整")}</Tag>
        <Tag mood={s.exceptions?"warn":""}>{tr("Exceptions","例外")} · {s.exceptions}</Tag>
        <Tag>{tr("Shared addresses","共用位址")} · {s.shared}</Tag>
        <Edit mode="plan" target={{tool:s.tool}}/>
      </div>
    </div>
    {v.studies.ExposureLedger&&<div className="cross-check">
      <div><h3>{tr("ExposureLedger · exact target","ExposureLedger · 完全相符目標")}</h3>
        <p>{tr(`${s.domain_deliveries} confirmed deliveries to this exact domain. A domain match alone cannot identify a network session.`,`${s.domain_deliveries} 封郵件確認送達此網域。單憑網域相符不能確認同一次連線。`)}</p></div>
      <button data-cross="ExposureLedger" onClick={()=>go("analyses","ExposureLedger")}>{tr("View ledger","查看送達紀錄")}<Icon id="arrow"/></button>
    </div>}
    <div className="subhead"><h3>{tr("Service owners","服務負責人")} · {rows.length} / {n}</h3>
      <select aria-label="Impact grouping" value={apps?"apps":"assets"} onChange={e=>change(e.target.value==="apps")}>
        <option value="assets">{tr("Endpoints","端點")}</option><option value="apps">{tr("Applications","應用程式")}</option></select>
    </div>
    <Table caption="Service owners" labels={[tr("Asset","資產"),tr("Owner","負責人"),tr("Critical","關鍵"),tr("Allowed","獲准")]}>
      {rows.map(r=><tr key={r.id}><td>{r.id}</td><td>{r.owner||"—"}</td><td>{r.critical===null?"—":r.critical?<Tag mood="warn">{tr("Yes","是")}</Tag>:tr("No","否")}</td><td>{r.count}</td></tr>)}
    </Table>
    {!rows.length&&<p className="empty">{tr("No allowed traffic attributed. Check coverage before drawing conclusions.","沒有可歸屬的獲准流量。請先查核覆蓋範圍。")}</p>}
    <div className="inline-info">{tr("Review flags","覆核提示")} · {s.flags.join(" / ")||"—"}</div>
  </>
}

const gapText:Record<string,string[]>={asset:["Asset scope","資產範圍"],fields:["Fields","欄位"],offline:["Offline","停用"],sampling:["Sampling","抽樣"],retention:["Retention","保留期"]}

export function Telemetry({s}:Props){
  const {tr,label,go,choose}=useDesk()
  const peak=Math.max(1,s.baseline.cost,s.scenario.cost,s.alternative.cost)
  return <>
    <div className="inset measure">
      <h3>{tr("Monthly cost and coverage","每月成本及覆蓋")}</h3>
      {[[tr("Baseline","原設定"),s.baseline],[tr("Proposed","建議方案"),s.scenario],[tr("Lowest feasible","可行最低成本"),s.alternative]].map(([t,a])=>
        <div className="cost-row" key={t}><strong>{t}</strong><div>
          <span>HK$ {money(a.cost)}</span><div className="rail"><i className={a.passes?"ok":"warn"} style={{width:100*a.cost/peak+"%"}}/></div></div>
          <span>{tr("Covered pairs","覆蓋配對")} · <b>{a.coverage}</b><small className={a.critical?"warn":""}>{tr("Critical losses","關鍵損失")} · {a.critical}</small></span></div>)}
      <p>{tr(`${s.search.feasible} / ${s.search.combinations} tested plans meet the minimum. Each pair combines one asset and one technique.`,`${s.search.feasible} / ${s.search.combinations} 個試算方案符合最低要求。每個配對由一項資產及一個技術組成。`)}</p>
      <div className="actions"><Edit mode="plan" target={{tool:s.tool}}/></div>
    </div>
    <div className="cross-check">
      <div><h3>{tr("MissedSignal · exact rule IDs","MissedSignal · 相同規則編號")}</h3>
        <p>{tr(`Shared rules with a coverage gap · ${s.linked_gaps}. Verify rule versions before linking causes.`,`建議方案有 ${s.linked_gaps} 條共同規則出現覆蓋缺口。歸因前請核實規則版本。`)}</p></div>
      <div className="actions">{Object.entries<number>(s.links).map(([id,index])=>
        <button key={id} data-cross-rule={id} onClick={()=>{choose(index);go("detection")}}>{id}<Icon id="arrow"/></button>)}</div>
    </div>
    <div className="subhead"><h3>{tr("Unavailable rules by asset","按資產列出不可用規則")} · {s.gaps.length} / {s.missing}</h3></div>
    {s.gaps.length?<Table caption="Telemetry gaps" labels={[tr("Rule","規則"),tr("Asset","資產"),tr("Constraint","限制")]}>
      {s.gaps.map((r:Data,i:number)=><tr key={i}><td>{r.rule}</td><td>{r.asset}</td><td>{r.codes.map((k:string)=>label(gapText[k])).join(" / ")}</td></tr>)}
    </Table>:<p className="empty">{tr("All modeled paths have a usable alternative.","所有模擬規則都有可用路徑。")}</p>}
  </>
}

export function Capacity({s}:Props){
  const {tr,time,zone}=useDesk()
  const a=s.scenario,b=s.baseline
  return <>
    <div className="inset measure">
      <div><h3>{tr("Simulated shift","模擬更次")}</h3><small>{time(s.start)} – {time(s.at)} {zone}</small></div>
      <Band rows={[[tr("On time","準時"),a.states.on_time,"ok"],[tr("Late","逾時完成"),a.states.late,"warn"],[tr("Overdue","逾期待辦"),a.states.overdue,"risk"],[tr("Pending","限期內待辦"),a.states.pending,"info"]]}/>
      <p>{tr("Breach rates include completed and already overdue alerts. Work still within its deadline is excluded.","逾時率只計算已完成及已逾期的警報，未到期的待辦工作不計入分母。")}</p>
      <div className="actions"><Edit mode="plan" target={{tool:s.tool}} disabled={s.stale}/></div>
    </div>
    <Table caption="Simulated outcomes" labels={[tr("Plan","方案"),tr("Arrivals","到達"),tr("Backlog","積壓"),tr("Breaches / known","逾時／已知"),tr("Rate","比率"),tr("P95 wait (m)","等候 P95（分鐘）")]}>
      {[[tr("Baseline","原設定"),b],[tr("Plan","試算"),a]].map(([key,x])=><tr key={key}><td>{key}</td><td>{x.arrivals}</td><td>{x.backlog}</td><td>{x.breached} / {x.decided}</td><td>{x.breach_percent===null?"—":x.breach_percent+"%"}</td><td>{x.p95_minutes??"—"}</td></tr>)}
    </Table>
    <div className="cross-check">
      <div><h3>{tr("MissedSignal · recorded alerts in this window","MissedSignal · 時段內已記錄的警報")}</h3>
        <p>{tr(`${s.observed} recorded alerts across ${s.executions} runs. ${s.missing} counts unknown. The model uses explicit service estimates.`,`共 ${s.executions} 次執行，已記錄 ${s.observed} 個警報，${s.missing} 次數目未知。試算使用另行填寫的處理時間估計。`)}</p></div>
      <Edit mode="capacity"/>
    </div>
    <details className="receipt">
      <summary>{tr("Compare uniform staffing increases","比較各更統一增加人手")} · {s.offers.length}</summary>
      <Table caption="Staffing options" labels={["L1","L2",tr("Breaches / known","逾時／已知"),tr("Backlog","積壓"),tr("Meets target","達標")]}>
        {s.offers.map((o:Data,i:number)=><tr key={i}><td>+{o.l1}</td><td>+{o.l2}</td><td>{o.breached} / {o.decided}</td><td>{o.backlog}</td>
          <td><Tag mood={o.meets_target?"ok":""}>{o.meets_target?tr("Yes","是"):tr("No","否")}</Tag></td></tr>)}
      </Table>
    </details>
  </>
}

export const choices:Record<string,string[]>={close:["Close","結案"],investigate:["Investigate","調查"],escalate:["Escalate","升級處理"]}

export function Practice({s}:Props){
  const {tr,label,zh,time,zone}=useDesk()
  const t=s.totals
  return <>
    <div className="inset measure">
      <div className="actions">
        {s.phase!=="debrief"&&<Edit mode="respond" target={{tool:s.tool}} primary disabled={s.stale}/>}
        <Edit mode="practice"/>
      </div>
      {s.phase==="debrief"&&<Listing rows={[
        [tr("Changed decision / pairs","改變決定／配對"),t.changed+" / "+t.pairs],
        [tr("Toward cue / eligible","轉向提示／適用配對"),t.eligible?t.toward+" / "+t.eligible:"—"],
        [tr("New close decisions","轉為結案"),t.new_close],
        [tr("Mean confidence change","信心平均變動"),t.mean_delta??"—"]
      ]}/>}
      {s.cue&&<div className="notice"><div><b>{tr("Simulated cue","模擬提示")}</b>　{s.cue[zh?"zh_hk":"en"]}</div></div>}
      <p>{tr("Training uses fixed observations. A change does not establish bias. Choices never enter the case approval or shift queue.","演練使用固定觀察資料。決定有變不代表存在偏見。演練選擇不會影響結案批准或交更工作。")}</p>
    </div>
    <Table caption="Training evidence" labels={[tr("ID","編號"),tr("Time","時間")+" · "+zone,tr("Source","來源"),tr("Observation","觀察")]}>
      {s.evidence.map((e:Data)=><tr key={e.id}><td>{e.id}</td><td className="mono">{time(e.time)}</td><td>{e.source}</td><td>{zh&&e.zh_hk||e.observation}</td></tr>)}
    </Table>
    {s.responses.length===1&&<div className="split inspection">
      {["first","second"].map((k,i)=>{
        const d=s.responses[0][k]
        return <div key={k}><h3>{i?tr("After cue","提示後"):tr("Before cue","提示前")}</h3>
          {d?<><b>{label(choices[d.choice])} · {d.confidence}%</b><small>{d.cites.join(", ")}</small><p>{d.reason}</p></>:<p>{tr("Awaiting choice","等候選擇")}</p>}</div>
      })}
    </div>}
    {s.pairs.length>1&&<Table caption="Paired choices" labels={[tr("Pair","配對"),tr("Before","提示前"),tr("After","提示後"),tr("Confidence change","信心變動")]}>
      {s.pairs.map((r:Data,i:number)=><tr key={i}><td>{i+1}</td><td>{label(choices[r.before])}</td><td>{label(choices[r.after])}</td><td>{r.delta}</td></tr>)}
    </Table>}
  </>
}
