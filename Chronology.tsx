import {useEffect,useMemo,useState} from "react"
import type {Data} from "./client"
import {Heading,Icon,Listing,Outcome,Stat,Tag,terms,useDesk,type Tab} from "./DeskShared"
import {StudyRows,shortResult} from "./DeskAnalyses"

type Lane="detection"|"review"|"shift"|"analyses"
type Point={lane:Lane,at:string,kind:"event"|"visible"|"run"|"receipt"|"reviewed"|"cutoff"|"shift"|"analysis",data:Data,rule?:number,run?:number}
type Column={at:string,lanes:Map<Lane,Point[]>}
const labels={detection:"MissedSignal",review:"ClosureLens",shift:"ShiftTrace",analyses:"Analyses"}
const eventLabels={
  analysis:["Reference time","參照時間"],
  event:["Event","事件"],visible:["Visible","可見"],run:["Execution","規則執行"],receipt:["Receipt","收到證據"],
  reviewed:["Review","覆核"],cutoff:["Cutoff","截止"],shift:["Shift","更次"]
}
function columnsToShow(){
  if(innerWidth<365)return 3
  if(innerWidth<=445)return 4
  if(innerWidth<=590)return 5
  return 7
}

function chronology(v:Data){
  const grouped=new Map<number,Column>()
  const add=(p:Point)=>{
    if(!p.at)return
    const t=Date.parse(p.at)
    if(!grouped.has(t))grouped.set(t,{at:p.at,lanes:new Map()})
    const slot=grouped.get(t)!.lanes
    if(!slot.has(p.lane))slot.set(p.lane,[])
    slot.get(p.lane)!.push(p)
  }
  v.rules.forEach((r:Data,rule:number)=>{
    const highlights=new Set<string>()
    r.runs.forEach((row:Data,run:number)=>{
      add({lane:"detection",kind:"run",at:row.at,data:row,rule,run})
      for(const id of row.late_ids)highlights.add(id)
    })
    r.timeline.forEach((row:Data)=>{
      if(!highlights.has(row.id))return
      add({lane:"detection",kind:"event",at:row.time,data:row,rule})
      if(row.available)add({lane:"detection",kind:"visible",at:row.available,data:row,rule})
    })
  })
  v.evidence.forEach((row:Data)=>{if(row.included)add({lane:"review",kind:"receipt",at:row.received,data:row})})
  add({lane:"review",kind:"reviewed",at:v.reviewed,data:v.previous_gates})
  add({lane:"review",kind:"cutoff",at:v.as_of,data:v.gates})
  v.shifts.forEach((row:Data)=>add({lane:"shift",kind:"shift",at:row.time,data:row}))
  for(const row of Object.values<Data>(v.studies))add({lane:"analyses",kind:"analysis",at:row.at,data:{...row,id:row.tool}})
  return [...grouped.values()].sort((a,b)=>Date.parse(a.at)-Date.parse(b.at))
}

function Inspector({points}:{points:Point[]}){
  const {tr,time,zone,label,choose,go,v}=useDesk()
  const [index,setIndex]=useState(0)
  const p=points[index]??points[0],d=p.data
  const matches:Data[]=v.handoff.filter((x:Data)=>x.late_matches.some((link:Data)=>p.kind==="receipt"?link.refs.includes(d.id):x.rule===p.rule!+1&&link.event===d.id))
  const events=[...new Set<string>(matches.flatMap(x=>x.late_matches.filter((m:Data)=>p.kind==="receipt"?m.refs.includes(d.id):m.event===d.id).map((m:Data)=>m.event)))]
  const references=[...new Set<string>(matches.flatMap(x=>x.late_matches.filter((m:Data)=>m.event===d.id).flatMap((m:Data)=>m.refs)))]
  function open(){
    if(p.lane==="detection")choose(p.rule!,p.run??0)
    go(p.lane,p.kind==="receipt"||p.kind==="analysis"?d.id:undefined)
  }
  return <aside className="inspector" data-testid="inspector" aria-live="polite">
    <div className="overline"><Icon id={p.lane}/>{p.lane==="analyses"?label(terms.analyses):labels[p.lane]}</div>
    <div className="inspect-title"><h3>{label(eventLabels[p.kind])}{d.id&&<> · {d.id}</>}</h3>
      {points.length>1&&<select aria-label={tr("At this time","同一時間")} value={index} onChange={e=>setIndex(+e.target.value)}>{points.map((item,i)=><option value={i} key={i}>{i+1}/{points.length} · {item.data.id??(item.kind==="run"?v.rules[item.rule!].name:label(eventLabels[item.kind]))}</option>)}</select>}</div>
    <div className="mono muted">{time(p.at)} {zone}</div>
    {p.kind==="analysis"?<>
      <h3>{shortResult(d,tr)}</h3>
      <p>{tr("Reference only. A scenario end or observation time does not establish when evidence arrived.","只供參考。情境結束或觀察時間不能用作證據收件時間。")}</p>
    </>:p.kind==="receipt"?<>
      <Listing rows={[[tr("Source","來源"),d.source],[tr("Events","事件"),d.events],
        [tr("Late link","遲到事件"),events.length?<span className="ok"><Icon id="link" size={14}/> {events.join(", ")}</span>:"—"]]}/>
      <p>{v.received_later.includes(d.id)?tr("Received after review. Check which claims changed.","證據在覆核後收到，請查核哪些陳述受到影響。"):tr("Available at the initial review.","在初次覆核時已收到。")}</p>
    </>:p.kind==="run"?<>
      <Listing rows={[[tr("Rule","規則"),v.rules[p.rule!].name],[tr("Forecast","預測"),<Outcome value={d.prediction}/>],[tr("Alerts","警報"),d.alerts??tr("Unknown","未知")]]}/>
      <p>{tr("Execution window","執行時段")} ({time(d.start,"time")}, {time(d.end,"time")}]</p>
    </>:p.kind==="shift"?<>
      <Listing rows={[[tr("Owner","負責人"),d.owner||"—"],[tr("Open work","未完成工作"),d.open.length],[tr("Omitted","漏記"),d.omitted.length]]}/>
      <p>{d.issues.length?tr("Inspect the issues recorded for this shift.","檢視這一更的交接問題。"):tr("No shift issues at this checkpoint.","此更次未發現交接問題。")}</p>
    </>:p.kind==="reviewed"||p.kind==="cutoff"?<>
      <Listing rows={[[tr("Completeness","完整度"),(p.kind==="reviewed"?v.metrics.original_quality:v.metrics.quality)+"/100"],
      [tr("Failed checks","未通過檢查"),Object.values(d).filter(x=>!x).length]]}/>
      <p>{tr("Only evidence received by this time is considered.","只計算此時或之前收到的證據。")}</p>
    </>:<Listing rows={[[tr("Event time","事件時間"),time(d.time,"time")],[tr("Visible","可見"),d.available?time(d.available,"time"):"—"],
      [tr("Linked proof","配對證據"),references.join(", ")||"—"]]}/>}
    <button className="text-link" onClick={open}>{tr("Open ","前往")}{label(terms[p.lane])}<Icon id="arrow"/></button>
  </aside>
}

function alertAt(p:Point){
  if(p.kind==="analysis")return !!p.data.attention||p.data.stale
  if(p.kind==="run")return p.data.late>0||p.data.execution!=="ok"||!!p.data.unknown
  if(p.kind==="shift")return !!p.data.issues.length
  if(p.kind==="cutoff"||p.kind==="reviewed")return Object.values(p.data).includes(false)
  return false
}

export function Overview(){
  const {tr,label,time,zone,v,go,edit}=useDesk()
  const m=v.metrics
  const columns=useMemo(()=>chronology(v),[v])
  const lanes:Lane[]=m.analyses?["detection","review","analyses","shift"]:["detection","review","shift"]
  const [selected,setSelected]=useState(()=>{
    const late=columns.findIndex(c=>c.lanes.get("review")?.some(p=>p.kind==="receipt"&&v.received_later.includes(p.data.id)))
    if(late>=0)return {column:late,lane:"review" as Lane}
    if(v.hold)return {column:columns.length-1-[...columns].reverse().findIndex(c=>c.lanes.has("shift")),lane:"shift" as Lane}
    return {column:columns.findIndex(c=>c.lanes.get("review")?.some(p=>p.kind==="cutoff")),lane:"review" as Lane}
  })
  const cursor=selected.column
  const [count,resize]=useState(columnsToShow)
  const [start,setStart]=useState(()=>Math.max(0,Math.min(cursor-Math.floor(count/2),columns.length-count)))
  useEffect(()=>{
    function update(){
      const width=columnsToShow()
      if(width!==count){
        resize(width)
        setStart(Math.max(0,Math.min(cursor-Math.floor(width/2),columns.length-width)))
      }
    }
    window.addEventListener("resize",update)
    return ()=>window.removeEventListener("resize",update)
  },[count,cursor,columns.length])
  const windowed=columns.slice(start,start+count)
  const points=columns[cursor].lanes.get(selected.lane)!
  function slide(delta:number){
    const next=Math.max(0,Math.min(columns.length-count,start+delta))
    setStart(next)
    const column=delta<0?next+count-1:next
    setSelected({column,lane:[...columns[column].lanes.keys()][0]})
  }
  function move(dir:number){
    const to=cursor+dir
    if(!columns[to])return
    const lane=columns[to].lanes.has(selected.lane)?selected.lane:[...columns[to].lanes.keys()][0]
    setSelected({column:to,lane})
    if(to<start)setStart(to)
    if(to>=start+count)setStart(to-count+1)
    requestAnimationFrame(()=>document.getElementById(`spot-${to}-${lane}`)?.focus())
  }
  return <>
    <div className="figures">
      <Stat name={tr("Runs affected by delay","受延誤影響的執行")} value={m.late_runs} flag={m.late_runs?"warn":""} tail={tr(`of ${m.runs} runs`,`共 ${m.runs} 次`)}/>
      <Stat name={tr("Linked late events","已配對的遲到事件")} value={m.links} tail={tr(`${m.ambiguous} ambiguous`,`${m.ambiguous} 項有歧義`)}/>
      <Stat name={tr("Review completeness","覆核完整度")} value={m.quality} tail={m.quality!==m.original_quality?tr(`from ${m.original_quality}`,`原為 ${m.original_quality}`):"/ 100"}/>
      <Stat name={tr("Open shift tasks","未完成交更工作")} value={m.open} flag={m.overdue?"risk":""} tail={m.new_work?tr(`${m.new_work} to transfer`,`${m.new_work} 項待交接`):tr(`${m.overdue} overdue`,`${m.overdue} 項逾期`)}/>
    </div>
    <section className="chronology surface">
      <div className="axis">
        <Heading title={tr("Investigation timeline","調查時間線")} meta={tr("Key times in order · intervals compressed","按先後排列關鍵時間 · 間距已壓縮")+" · "+zone}>
          {columns.length>count&&<><button className="square" aria-label="Earlier times" disabled={!start} onClick={()=>slide(-count)}><Icon id="left"/></button>
          <span className="mono muted">{start+1}–{start+windowed.length} / {columns.length}</span>
          <button className="square" aria-label="Later times" disabled={start+count>=columns.length} onClick={()=>slide(count)}><Icon id="right"/></button></>}
        </Heading>
        <div className="tracks" role="region" aria-label={tr("Interactive timeline","互動時間線")} tabIndex={0}>
          <table><thead><tr><th scope="col">{time(windowed[0].at,"day")}</th>{windowed.map((c,i)=>
            <th scope="col" key={c.at} className={start+i===cursor?"cursor":""}>
              {time(c.at,"short")}{i>0&&time(c.at,"day")!==time(windowed[i-1].at,"day")&&<small>{time(c.at,"day").slice(5)}</small>}
            </th>)}</tr></thead>
            <tbody>{lanes.map(lane=><tr key={lane}>
              <th scope="row"><button className="lane" onClick={()=>go(lane)}><Icon id={lane} size={16}/>{lane==="analyses"?label(terms.analyses):labels[lane]}</button></th>
              {windowed.map((group,i)=>{
                const list=group.lanes.get(lane),x=start+i
                const active=x===cursor&&lane===selected.lane
                return <td key={group.at} className={x===cursor?"cursor":""}>
                  {list&&<button className={"spot "+(list.some(alertAt)?"attention ":"")+(active?"selected":"")}
                    aria-pressed={active} aria-label={labels[lane]+" · "+time(group.at)+" · "+list.map(p=>label(eventLabels[p.kind])).slice(0,3).join(", ")}
                    id={`spot-${x}-${lane}`} data-point={list[0].kind} onClick={()=>setSelected({column:x,lane})}
                    onKeyDown={e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();move(e.key==="ArrowLeft"?-1:1)}}}>
                    <span/>{list.length>1&&<small>×{list.length}</small>}</button>}
                </td>
              })}
            </tr>)}</tbody>
          </table>
        </div>
        <div className="legend"><span><i/>{tr("Recorded","已記錄")}</span><span className="warn"><i/>{tr("Needs attention","需要跟進")}</span><span className="ok"><i/>{tr("Selected","已選取")}</span>
          <small>{tr("Select a point to inspect","選取時間點查看詳情")}</small></div>
      </div>
      <Inspector points={points} key={cursor+selected.lane}/>
    </section>
    <section className="surface queue">
      <Heading title={tr("Investigation tools","調查工具")+" · "+(m.analyses+3)+" / 8"} meta={tr("Open a result to follow its sources and next action.","選擇分析結果，查看來源及下一步工作。")}>
        <button data-open-graph onClick={()=>go("graph")}><Icon id="graph"/>{tr("Investigation graph","調查關聯圖")}</button>
        <button className="text-link" onClick={()=>edit("attach")}>{tr("Link files","連結檔案")}<Icon id="plus"/></button>
      </Heading>
      {([
        ["detection",labels.detection,tr(`${m.rules} rule${m.rules===1?"":"s"} · ${m.alerts} recorded alerts · ${m.unknown_alerts} unknown counts`,`${m.rules} 條規則 · 已記錄 ${m.alerts} 個警報 · ${m.unknown_alerts} 次數目未知`),m.incomplete||m.late_runs?tr("Inspect replay","核對重播"):tr("View runs","檢視執行")],
        ["review",labels.review,tr(`${m.changes} changed claim${m.changes===1?"":"s"} · ${m.failed} failed checks · ${m.blockers} blockers`,`${m.changes} 項陳述有變 · ${m.failed} 項檢查未通過 · ${m.blockers} 項結案障礙`),label(terms[v.decision.state])],
        ["shift",labels.shift,tr(`${v.owner||"—"} · ${m.omitted} omitted · ${m.overdue} overdue`,`${v.owner||"—"} · ${m.omitted} 項漏記 · ${m.overdue} 項逾期`),v.acknowledged?tr("Accepted","已接更"):tr("Unconfirmed","待確認")]
      ] as [Tab,string,string,string][]).map(([id,name,details,state],i)=>
        <button className="stage-row" onClick={()=>go(id)} key={id}><span className="mono">0{i+1}</span><strong>{name}</strong><span>{details}</span><Tag>{state}</Tag><Icon id="right"/></button>)}
      <StudyRows/>
    </section>
    {v.pending.length>0&&<div className="hint"><Icon id="link"/>{tr("Checks proposed for transfer stay separate from accepted work.","建議交接的檢查會與已接手的工作分開記錄。")}<button className="text-link" onClick={()=>edit("handover")}>{label(terms.handover)}<Icon id="arrow"/></button></div>}
  </>
}
