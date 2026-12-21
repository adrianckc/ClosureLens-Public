import {useState} from "react"
import {type Data} from "./client"
import {Edit,Heading,Icon,Listing,Outcome,Table,Tag,useDesk} from "./DeskShared"

export function Detection(){
  const {v,tr,config,time,zone,rule,run,choose,go}=useDesk()
  const r=v.rules[rule],selected=r.runs[run],unknown=tr("Unknown","未知")
  const trial=r.comparison[1]?.minutes
  const links=v.handoff.find((x:Data)=>x.rule===rule+1&&x.run===run+1)
  const ids=new Set([...selected.late_ids,...selected.matched_ids])
  const [filter,setFilter]=useState("")
  const [limit,setLimit]=useState(40)
  const rows=r.timeline.filter((e:Data)=>e.id.toLowerCase().includes(filter.toLowerCase()))
  const matching=rows.filter((e:Data)=>ids.has(e.id))
  const others=rows.filter((e:Data)=>!ids.has(e.id))
  return <>
    <section className="surface">
      <Heading title={tr("Rule execution","規則執行")} meta={tr("MissedSignal · Replay includes the end of each window and excludes its start.","MissedSignal · 重播包括時段終點，不包括起點。")}>
        <Edit mode="events"/><Edit mode="trial" primary/>
      </Heading>
      <div className="strip" aria-label="Rules">{v.rules.map((item:Data,i:number)=>
        <button key={i} aria-pressed={i===rule} onClick={()=>{choose(i);setFilter("");setLimit(40)}}><span className="mono">{config.profiles[item.profile][0]}</span> {item.name}</button>)}</div>
      <div className="inline-info"><b>{r.source}</b>
        <span>{r.events} {tr("events","個事件")} · {r.format}</span>
        <span>{tr("Lookback","回溯")} {r.lookback} min</span>
        <span>{tr("Threshold","門檻")} {r.threshold}</span>
        <Tag mood={r.coverage?"ok":"warn"}>{r.coverage?tr("Full export attested","已確認完整匯出"):tr("Coverage unverified","未確認完整性")}</Tag>
        {r.estimated&&<Tag mood="warn">{tr("Visibility estimated","使用估算可見時間")}</Tag>}
      </div>
      {!!r.generated&&<p className="notice">{tr("Generated event IDs prevent automatic evidence linking for this rule.","此規則使用自動產生的事件 ID，故停用自動配對證據。")} ({r.generated})</p>}
      {r.warning_text.map((msg:string,i:number)=><p key={i} className="notice">{String(msg)}</p>)}
      <Table caption="Executions" labels={[tr("Run","執行"),zone,tr("Prediction","預測"),tr("Observed alerts","已記錄警報"),tr("Result","結果"),tr("Trial","試算")+(trial?" · "+trial+"m":"")]}>
        {r.runs.map((item:Data,i:number)=><tr key={i} className={i===run?"active-row":""}>
          <td><button className="run-index" aria-pressed={i===run} onClick={()=>choose(rule,i)}>#{i+1}<Icon id="right" size={13}/></button></td>
          <td className="mono">{time(item.at)}</td><td><Outcome value={item.prediction}/></td>
          <td>{item.alerts??unknown}</td><td><Outcome value={item.result}/></td><td>{item.trial?<Outcome value={item.trial}/>:"—"}</td></tr>)}
      </Table>
      <div className="inspection split">
        <div>
          <h3>#{run+1} · {tr("Run details","執行詳情")}</h3>
          <Listing rows={[[tr("Window","時段"),"("+time(selected.start)+", "+time(selected.end)+"]"],
           [tr("Execution","執行狀態"),selected.execution],
           [tr("Matching / Late / Unclear","符合 / 遲到 / 未明"),[selected.matched,selected.late,selected.unknown].join(" / ")],
           [tr("Ticket","工單"),selected.ticket===null?unknown:selected.ticket?tr("Recorded","有記錄"):tr("Absent","未有記錄")]]}/>
        </div>
        <div>
          <h3>{tr("Evidence links","證據連結")}</h3>
          {links.late_matches.length===0&&<p>{tr("No unambiguous late-event link for this run.","本次執行未有可確定配對的遲到事件。")}</p>}
          {links.late_matches.map((m:Data)=><div className="actions" key={m.event}><span className="mono">{m.event}</span><Icon id="link"/>
            {m.refs.map((ref:string)=><button key={ref} onClick={()=>go("review",ref)}>{ref}<Icon id="arrow"/></button>)}</div>)}
          {!!links.ambiguous_events.length&&<p className="warn">{tr("Ambiguous","配對有歧義")} · {links.ambiguous_events.join(", ")}</p>}
          <p>{tr("Links use event ID and time in one source. Review the independent receipt before changing a claim.","按事件 ID 及時間配對單一來源。修訂陳述前須查閱獨立收到的證據。")}</p>
          <div className="actions">{r.findings.filter((x:Data)=>x.run===run+1).map((x:Data,i:number)=><Tag key={i}>{x.code} · {x.level}</Tag>)}</div>
        </div>
      </div>
      {v.shared.map((s:Data,i:number)=><div className="notice" key={i}>{tr("Shared dependency","共同依賴")} · {s.dependency} / {s.code} · {s.witnesses.map((w:Data)=>w.rule+" #"+w.run).join(" + ")}<p>{tr("Overlapping findings alone do not establish a common cause.","發現的時段重疊，仍須核實是否有共同成因。")}</p></div>)}
    </section>
    <section className="surface">
      <Heading title={tr("Lookback comparison","回溯時間比較")} meta={tr("Modeled counts only. Recorded alerts stay unchanged.","只顯示試算結果，保留原有警報紀錄。")}><Tag>{r.validation}</Tag></Heading>
      <Table caption="Trial" labels={[tr("Scenario","情境"),tr("Minutes","分鐘"),tr("Matching runs","命中次數"),tr("Distinct events","獨立事件"),tr("Repeated hits","重複計入")]}>
        {r.comparison.map((c:Data,i:number)=><tr key={i}><td>{i?tr("Trial","試算"):tr("Baseline","基準")}</td><td>{c.minutes}</td><td>{c.matches}</td><td>{c.unique_events}</td><td>{c.repeat_event_hits}</td></tr>)}
      </Table>
    </section>
    <section className="surface">
      <Heading title={tr("Event clocks","事件時間")} meta={tr("Matches and late records from the selected run appear first.","先列出所選執行的符合及遲到事件。")}>
        <input type="search" aria-label="Filter events" placeholder={tr("Find event ID","搜尋事件 ID")} value={filter} onChange={e=>{setFilter(e.target.value);setLimit(40)}}/>
      </Heading>
      <Table caption="Events" labels={["ID",tr("Event time","事件時間"),tr("Ingested","接收時間"),tr("Visible","可見時間"),tr("Missing fields","缺少欄位")]}>
        {[...matching,...others].slice(0,limit).map((e:Data)=><tr key={e.id} className={ids.has(e.id)?"active-row":""}>
          <td>{e.id}</td><td className="mono">{time(e.time)}</td><td className="mono">{e.ingested?time(e.ingested):unknown}</td>
          <td className="mono">{e.available?time(e.available):unknown}</td><td>{e.missing.join(", ")||"—"}</td></tr>)}
      </Table>
      <div className="inline-info">{Math.min(rows.length,limit)} / {rows.length}
        {rows.length>limit&&<button onClick={()=>setLimit(limit+100)}>{tr("Load more","顯示更多")}</button>}
        {Object.entries(r.mapping).map(([k,val])=><span key={k}>{k} ← {String(val)}</span>)}
      </div>
    </section>
  </>
}
