import {useEffect,useRef,useState} from "react"
import type {Data} from "./client"
import {Edit,Heading,Icon,Outcome,Table,Tag,terms,useDesk} from "./DeskShared"

function Receipt({e}:{e:Data}){
  const {v,tr,time,focus,choose,go}=useDesk()
  const [limit,setLimit]=useState(30)
  const selected=focus===e.id
  const box=useRef<HTMLDetailsElement>(null)
  useEffect(()=>{
    if(selected&&box.current){
      box.current.open=true
      box.current.scrollIntoView({block:"center"})
      box.current.querySelector("summary")?.focus({preventScroll:true})
    }
  },[selected])
  const links=v.handoff.filter((r:Data)=>r.late_matches.some((m:Data)=>m.refs.includes(e.id)))
  return <details ref={box} className={"receipt "+(selected?"chosen":"")}>
    <summary><b>{e.id}</b> · {e.source} · {e.profile} · {time(e.received)} <Tag mood={e.status==="complete"?"ok":"warn"}>{e.status}</Tag>
      {v.received_later.includes(e.id)&&<Tag mood="warn">{tr("After review","覆核後收到")}</Tag>}
      {!e.included&&<Tag>{tr("Outside assessment","未計入覆核")}</Tag>}
      {!!links.length&&<Tag mood="info"><Icon id="link" size={13}/>{links.length}</Tag>}
    </summary>
    <div className="inline-info">{tr("Interval","時段")} [{time(e.start)}, {time(e.end)}) · {e.events} {tr("events","個事件")}
      {links.map((r:Data)=><button key={r.rule+"."+r.run} onClick={()=>{choose(r.rule-1,r.run-1);go("detection")}}>
        {v.rules[r.rule-1].name} #{r.run}<Icon id="arrow"/></button>)}
    </div>
    {!!e.rows.length&&<Table caption={e.id} labels={["ID",tr("Event time","事件時間"),tr("Action","動作")]}>
      {e.rows.slice(0,limit).map((row:Data,i:number)=><tr key={i}><td>{row.id}</td><td>{time(row.time)}</td><td>{row.action}</td></tr>)}
    </Table>}
    {limit<e.rows.length&&<button onClick={()=>setLimit(limit+100)}>{tr("Load more","顯示更多")}</button>}
  </details>
}

export function Review(){
  const {v,tr,time,zone,label,config,go,focus}=useDesk()
  const [receiptQuery,setReceiptQuery]=useState("")
  const receiptInput=useRef<HTMLInputElement>(null)
  useEffect(()=>{if(focus)setReceiptQuery("")},[focus])
  const needle=receiptQuery.trim().toLowerCase()
  const receipts=v.evidence.filter((e:Data)=>!needle||[e.id,e.source,e.profile,e.status].some(value=>String(value).toLowerCase().includes(needle)))
  const jumpToChecks=()=>{
    const target=document.getElementById("closure-checks")
    target?.focus({preventScroll:true})
    target?.scrollIntoView({block:"start"})
  }
  const gate=(pass:boolean)=>pass?<span className="ok">{tr("Pass","通過")}</span>:<span className="warn">{tr("Hold","暫緩")}</span>
  return <>
    <section className="review-summary" data-review-summary aria-labelledby="review-summary-title">
      <div className="review-summary-title">
        <h2 id="review-summary-title">{tr("Review at a glance","覆核重點")}</h2>
        <p>{tr("All closure checks must pass. A completeness score is not approval.","所有結案檢查必須通過；完整度分數不等於批准。")}</p>
      </div>
      <dl className="review-summary-facts">
        <div><dt>{tr("Failed checks","未通過檢查")}</dt><dd className={v.failed.length?"warn":""} data-failed-count>{v.failed.length}</dd></div>
        <div><dt>{tr("Deferred receipts","尚待納入的證據")}</dt><dd>{v.deferred.length}</dd></div>
        <div><dt>{tr("Decision","覆核決定")}</dt><dd>{label(terms[v.decision.state])}</dd></div>
      </dl>
      <button className="review-jump" data-jump-review-checks onClick={jumpToChecks}>{tr("View closure checks","查看結案檢查")}<Icon id="arrow"/></button>
    </section>
    {v.studies.ExposureLedger&&<div className="cross-check">
      <div><h3>ExposureLedger · {tr("External delivery","外部送達")}</h3>
        <p>{v.mail_hold?tr("Reconcile the linked ledger with a proof-backed shift task before approval. Mail analysis cannot fill a receipt gap.","批准前須透過交更工作及證明核實郵件紀錄。郵件分析不能填補收件證據缺口。"):
         tr("Check the analysis against independent mail receipts.","請對照獨立收件證據核實分析結果。")}</p>
      </div>
      <button onClick={()=>go("analyses","ExposureLedger")}>{tr("Inspect ledger","查看送達紀錄")}<Icon id="arrow"/></button>
    </div>}
    <section className="surface">
      <Heading title={tr("Claims and evidence","陳述與證據")} meta={v.policy+" · ["+time(v.start)+", "+time(v.end)+") "+zone}>
        <Edit mode="evidence" primary/>
      </Heading>
      <div className="inline-info">
        <span>{tr("Reviewed","初次覆核")} {time(v.reviewed)}</span>
        <span>{tr("Reassessed at","重新評估截至")} {time(v.as_of)}</span>
        <Tag>{v.metrics.original_quality} → {v.metrics.quality} / 100</Tag>
      </div>
      <Table caption="Claims" labels={[tr("Claim","陳述"),tr("Stated","申報"),tr("Observed","觀察"),tr("At review","初次覆核"),tr("Current","現時"),tr("Citations","引證"),tr("Action","操作")]}>
        {v.claims.map((c:Data,i:number)=><tr key={c.id}>
          <td><b>{c.id}</b><small>{c.source} / {c.action}</small></td>
          <td>{c.expected}</td><td>{v.before[i].observed} → {c.observed}</td>
          <td><Outcome value={v.before[i].result}/></td><td><Outcome value={c.result}/></td>
          <td>{c.refs.join(", ")||"—"}{!c.citations_ok&&<small className="warn">{tr("Check","核實")} {[...c.invalid,...c.uncited].join(", ")}</small>}</td>
          <td><Edit mode="claim" target={c}/></td>
        </tr>)}
      </Table>
      {v.missing_checks.map(([source,action]:string[])=><div className="notice" key={source+action}>
        {tr("Missing check","欠缺檢查")} · {source} / {action} <Edit mode="claim" target={{source,action}}/>
      </div>)}
      <div className="subhead"><h3>{tr("Source coverage","來源覆蓋")}</h3><Edit mode="clock" target={{review:true}}/></div>
      {!!v.deferred.length&&<p className="notice">{tr("In-scope evidence lies beyond this cutoff. Advance the review before approval.","有調查範圍內的證據在截止後才收到。批准前須推進覆核截止時間。")} {v.deferred.join(", ")}</p>}
      {!!v.decision.holds.gaps&&<p className="notice">{tr("Advance the cutoff to review later gap confirmations.","請推進覆核截點，核對其後確認的缺口。")} {v.decision.holds.gaps}</p>}
      <div className="coverage">{v.coverage.map((row:Data)=><div key={row.source}>
        <b>{row.source}</b><progress max={100} value={row.coverage_pct} aria-label={row.source}/><span>{row.coverage_pct}%</span>
        {row.gaps.map(([a,b]:string[],i:number)=><small className="warn" key={i}>{tr("Gap","缺口")} [{time(a)}, {time(b)})</small>)}
        {!!row.confirmed.length&&<small>{tr("Confirmed gaps","已確認缺口")} · {row.confirmed.join(", ")}</small>}
      </div>)}</div>
      {!!v.evidence.length&&<div className="receipt-filter">
        <div className="receipt-search">
          <label htmlFor="receipt-query">{tr("Find an evidence receipt","搜尋證據紀錄")}</label>
          <input id="receipt-query" ref={receiptInput} data-receipt-search type="search" value={receiptQuery}
            placeholder={tr("ID, source, profile or status","ID、來源、平台或狀態")} onChange={e=>setReceiptQuery(e.target.value)}/>
        </div>
        <button data-receipt-clear onClick={()=>{setReceiptQuery("");receiptInput.current?.focus()}}>{tr("Clear","清除")}</button>
        <span role="status" className="muted"><span data-receipt-count>{receipts.length} / {v.evidence.length}</span> {tr("receipts","筆紀錄")}</span>
      </div>}
      {receipts.map((e:Data)=><Receipt key={e.id} e={e}/>)}
      {!!v.evidence.length&&!receipts.length&&<p className="notice" data-receipt-empty>{tr("No matching receipts. Clear the search to see every receipt.","沒有相符紀錄。清除搜尋可查看所有紀錄。")}</p>}
      {!v.evidence.length&&<p className="notice">{tr("No independent receipts yet. Import each source for the review interval.","尚無獨立證據。請逐一匯入覆核時段內各來源的紀錄。")}</p>}
    </section>
    <div className="split">
      <section id="closure-checks" tabIndex={-1} className="surface" aria-label={tr("Closure checks","結案檢查")}>
        <Heading title={tr("Closure checks","結案檢查")} meta={tr("Every check must pass, even with a score of 100.","即使完整度達 100 分，每項檢查仍須通過。")}/>
        <Table caption="Gates" labels={[tr("Check","檢查"),tr("Before","初次"),tr("Now","現時"),tr("Follow-up","跟進")]}>
          {Object.keys(v.gates).map(k=><tr key={k}><td>{label(config.gates[k])}<small>{k}</small></td>
            <td>{gate(v.previous_gates[k])}</td><td>{gate(v.gates[k])}</td>
            <td>{v.gates[k]?"—":<button className="text-link" onClick={()=>go("shift")}>{v.covered[k]?tr("Assigned","已分派"):tr("To transfer","待交接")}<Icon id="arrow"/></button>}</td></tr>)}
        </Table>
      </section>
      <section className="surface">
        <Heading title={tr("Independent review","獨立覆核")}><Tag>{label(terms[v.decision.state])}</Tag></Heading>
        <div className="inset">
          <p>{tr("Investigator","調查員")} · <b>{v.investigator||"—"}</b></p>
          <div className="actions"><Edit mode="reviewer"/><Edit mode="decision" primary/></div>
          {v.hold&&<p className="warn">{tr("Approval is on hold until the shift issues are cleared.","須先處理交更問題，方可批准。")}</p>}
          {!!v.blockers.length&&<><h3>{tr("Blockers","結案障礙")} · {v.metrics.blockers}</h3><ul>{v.blockers.map((x:string,i:number)=><li key={i}>{x}</li>)}</ul></>}
          {!!v.statements.length&&<details><summary>{tr("Draft statements","草稿陳述")}</summary>{v.statements.map((s:Data,i:number)=><p key={i}>{s.claim_id} · {s.origin} · {s.count} · {s.result}</p>)}</details>}
          {v.decisions.length>0?<><h3>{tr("Decision log","覆核紀錄")}</h3>{[...v.decisions].reverse().map((d:Data,i:number)=><div className="record" key={i}><strong>{label(terms[d.action])} · {d.reviewer}</strong><small>{time(d.at)}</small><p>{d.reason}</p></div>)}</>:<p>{tr("No signed-off decision in this file.","此檔案尚未有簽核紀錄。")}</p>}
          <small>{tr("Names are self-declared. A local review has no effect on a live case.","姓名由操作人員自行申報。本機覆核不會更改實際個案。")}</small>
        </div>
      </section>
    </div>
  </>
}
