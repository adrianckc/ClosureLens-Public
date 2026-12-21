import type {Data} from "./client"
import {Edit,Heading,Icon,Stat,Table,Tag,useDesk} from "./DeskShared"

export function Handover(){
  const {v,tr,time,zone,label,config,go,focus}=useDesk()
  const m=v.metrics
  const latest=v.shifts[v.shifts.length-1]
  return <>
    <div className="figures">
      <Stat name={tr("To transfer","待交接")} value={m.new_work} flag={m.new_work?"warn":""}/>
      <Stat name={tr("Open work","未完成")} value={m.open}/>
      <Stat name={tr("Overdue","逾期")} value={m.overdue} flag={m.overdue?"risk":""}/>
      <Stat name={tr("Missing in last shift","上更漏記")} value={m.omitted} flag={m.omitted?"warn":""}/>
    </div>
    <section className="surface">
      <Heading title={(v.owner||tr("No owner","未有負責人"))+" · "+v.shift_id} meta={tr("Cutoff","截至")+" "+time(v.shift_as_of)+" "+zone+" · "+tr("Severity to review","需核對的嚴重程度")+" · "+v.severity}>
        <Edit mode="clock"/>
        {!v.acknowledged&&v.owner&&<Edit mode="acknowledge" primary/>}
        <Edit mode="handover" primary={v.acknowledged||!v.owner}/>
      </Heading>
      <div className="inline-info">
        <Tag mood={v.acknowledged?"ok":"warn"}>{v.acknowledged?tr("Accepted","已接更"):tr("Not acknowledged","未確認接更")}</Tag>
        <Tag mood={v.hold?"warn":"ok"}>{v.hold?tr("On hold","暫緩結案"):tr("Shift clear","本更沒有未處理事項")}</Tag>
        <span>{latest.note}</span>
      </div>
      {!!v.metrics.analyses&&<div className="inline-info">
        <span>{tr("Open analysis tasks","未完成專項工作")} · {v.metrics.study_work}</span>
        {v.mail_hold&&<Tag mood="warn">{tr("Mail proof required","需要郵件跟進證明")}</Tag>}
        <button className="text-link" onClick={()=>go("analyses")}>{tr("Check analyses","查核專項分析")}<Icon id="arrow"/></button>
      </div>}
      {!!v.pending.length&&<div className="proposals">
        <strong>{tr("Checks awaiting handover","有待交接的檢查")}</strong>
        <div className="actions">{v.pending.map((key:string)=><Tag mood="warn" key={key}>{label(config.gates[key])} · {key}</Tag>)}</div>
        <p>{tr("A preview carries open tasks forward with their original deadlines. New work receives the deadline you supply.","預覽會帶入未完成的工作，並保留原有期限。新工作才會套用新期限。")}</p>
      </div>}
      <div className="subhead"><h3>{tr("Commitments","已記錄工作")}</h3>{!!v.tasks.length&&<Edit mode="resolve" disabled={!v.acknowledged}/>}</div>
      {v.tasks.length?<Table caption="Commitments" labels={[tr("Work","工作"),tr("Opened as","類別"),tr("Deadline","到期時間"),tr("Evidence","證據"),tr("State","狀態")]}>
        {v.tasks.map((row:Data)=><tr key={row.id} className={focus===row.id?"active-row":undefined}>
          <td><b>{row.detail}</b><small className="mono">{row.id}</small>
            {v.study_tasks[row.id]&&v.studies[v.study_tasks[row.id]]?.task!==row.id&&<Tag mood="warn">{tr("Earlier input version","較早版本的輸入")}</Tag>}</td>
          <td>{row.kind}</td><td className="mono">{time(row.due)}</td><td>{row.refs.join(", ")||"—"}</td>
          <td><Tag mood={row.overdue?"risk":""}>{row.overdue?tr("Overdue","逾期"):tr("Open","未完成")}</Tag> {latest.omitted.includes(row.id)&&<Tag mood="warn">{tr("Omitted","漏記")}</Tag>}</td>
        </tr>)}
      </Table>:<p className="empty">{tr("No open tasks in this shift.","本更沒有未完成工作。")}</p>}
      {v.status==="approved"&&<div className="notice"><Edit mode="close" primary/> {tr("Record the independent approval in a final local shift.","在本機的結案更次記錄獨立批准。")}</div>}
      {!!v.failed.length&&<div className="inline-info"><button className="text-link" onClick={()=>go("review")}>{tr("Revisit failed checks","返回未通過的檢查")}<Icon id="arrow"/></button></div>}
    </section>
    <section className="surface">
      <Heading title={tr("Shift history","交更紀錄")} meta={tr("Open each shift for decisions, notes, proof references and exceptions.","展開更次以查看決定、備註、證據參照和異常。")}/>
      {[...v.shifts].reverse().map((s:Data,i:number)=><details className="receipt" key={s.id} open={i===0}>
       <summary><b>{s.id} · {s.owner||"—"}</b> · {time(s.time)} <Tag>{s.severity}</Tag> <Tag>{s.state}</Tag> {!!s.issues.length&&<Tag mood="warn">{s.issues.length} {tr("issues","項問題")}</Tag>}</summary>
       <div className="inset">
        <p>{s.note}</p>
        <p>{tr("Acknowledged by","確認接更")} · {s.acknowledged_by||"—"}　 {tr("Open","未完成")} · {s.open.length}　 {tr("Resolved","已完成")} · {s.resolved.length}</p>
        {s.issues.length>0&&<div className="actions">{s.issues.map((issue:Data,j:number)=><Tag key={j} mood="warn">{issue.code} {issue.subject||""}</Tag>)}</div>}
        {s.resolutions.map((r:Data)=><p key={r.item}>{r.item} · {r.reason} · {r.refs.join(", ")||"—"}</p>)}
        {s.reason&&<p>{tr("Decision","決定")} · {s.reason}</p>}
        {s.usable.length>0&&<small>{tr("Available proof","可用證據")} · {s.usable.join(", ")}</small>}
       </div>
      </details>)}
    </section>
  </>
}
