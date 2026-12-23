import {useEffect,useMemo,useState} from "react"
import {Icon,useDesk} from "./DeskShared"
import {GraphCanvas} from "./GraphCanvas"
import {GraphInspector} from "./GraphInspector"
import {evidenceMap,observations,toolMap,windowSize,type Observation} from "./investigationMap"
import "./graph.css"

function Timing({rows,jump}:{rows:Observation[],jump:(index:number)=>void}){
  const {tr,v,time,zone}=useDesk()
  const t=v.graph.timing
  if(!t)return null
  const a=rows[t.delivery],b=rows[t.login]
  const gap=Math.abs(t.seconds)
  const duration=gap%60===0?tr(gap/60+" min",gap/60+" 分鐘"):tr(gap+" s",gap+" 秒")
  const finding=t.seconds>0?tr("The first paired delivery came before the first observed sign-in.","首筆配對送達早於首個觀察到的成功登入。"):
    t.seconds<0?tr("The first observed sign-in came before the first paired delivery.","首個觀察到的成功登入早於首筆配對送達。"):
      tr("The first paired delivery and sign-in share a timestamp.","首筆配對送達與首個觀察到的登入時間相同。")
  return <div className={"graph-time"+(t.seconds>0?" earlier":"")} data-timing={t.seconds}>
    <div className="graph-delta"><Icon id="clock" size={19}/>{duration}</div>
    <div><b>{finding}</b><small>{t.seconds>0?tr("Check earlier sessions and forwarding activity.","請核對更早的工作階段及轉寄活動。"):
      tr("Order alone cannot establish causation.","時間先後本身不足以證明因果。")}</small></div>
    <div className="graph-pair">
      {(t.seconds<0?[b,a]:[a,b]).map((o,i)=><button key={o.index} data-time-jump={o.index}
          title={time(o.at)+" "+zone} onClick={()=>jump(o.index)}>
          {i>0&&<Icon id="right" size={14}/>}<span>{o===a?tr("Delivery","送達"):tr("Sign-in","登入")} <b>{time(o.at,"short")}</b></span>
        </button>)}
      <small>{zone}</small>
    </div>
  </div>
}

export function InvestigationGraph(){
  const desk=useDesk()
  const {tr,v,config,zone,go}=desk
  const [tools,setTools]=useState(!v.graph.events.length)
  const [expanded,setExpanded]=useState(false)
  useEffect(()=>{
    if(!expanded)return
    const close=(e:KeyboardEvent)=>{if(e.key==="Escape")setExpanded(false)}
    window.addEventListener("keydown",close)
    return ()=>window.removeEventListener("keydown",close)
  },[expanded])
  const [list,setList]=useState(false)
  const [zoom,setZoom]=useState(0)
  const [query,setQuery]=useState("")
  const [profile,setProfile]=useState("")
  const [selected,setSelected]=useState(v.graph.timing?"event-"+v.graph.timing.login:"")
  const [tool,setTool]=useState("ClosureLens")
  const rows=useMemo(()=>observations(desk),[v,desk.zh])
  const platforms=[...new Set(rows.flatMap(o=>o.profiles))]
  const filtered=useMemo(()=>{
    const term=query.trim().toLowerCase()
    return rows.filter(o=>(!profile||o.profiles.includes(profile))&&(!term||
      [o.id,o.title,o.source,o.action,o.delivery?.domain,o.delivery?.message,
       ...o.refs.map(i=>v.evidence[i].id),...o.replays.map(i=>v.rules[i].name)]
        .some(value=>value?.toLowerCase().includes(term))))
  },[v,rows,profile,query])
  const [start,setStart]=useState(()=>v.graph.timing?Math.floor(v.graph.timing.login/windowSize)*windowSize:0)
  const offset=start>=filtered.length?0:start
  const shown=filtered.slice(offset,offset+windowSize)
  const map=tools?toolMap(desk):evidenceMap(desk,shown,profile)
  const node=map.columns.flat().find(n=>n.key===(tools?tool:selected))??map.columns[1][0]??map.columns[2][0]
  const empty=!tools&&!shown.length
  function pick(key:string){if(tools)setTool(key);else setSelected(key)}
  function clear(){setQuery("");setProfile("");setStart(0);setSelected("")}
  function jump(index:number){
    clear();setTools(false);setSelected("event-"+index)
    setStart(Math.floor(index/windowSize)*windowSize)
  }
  function page(direction:number){setStart(offset+direction*windowSize);setSelected("")}
  const linked=v.metrics.analyses+3
  const mode=expanded?tr("Exit focus view","退出專注檢視"):tr("Focus view","專注檢視")
  return <section className={"graph-workspace surface"+(expanded?" is-expanded":"")} data-graph>
    <div className="graph-top">
      <div><h2>{tr("Investigation graph","調查關聯圖")}</h2>
        <p>{expanded?v.case_id:tr("Select a node to inspect its sources.","選取節點查看來源。")} · {zone}</p></div>
      <div className="graph-switch" role="group" aria-label={tr("Graph layer","關聯圖圖層")}>
        <button aria-pressed={!tools} data-layer="events" onClick={()=>setTools(false)}>
          {tr("Evidence","證據")} <span>{rows.length}</span></button>
        <button aria-pressed={tools} data-layer="tools" onClick={()=>setTools(true)}>
          {tr("Tools","工具")} <span>{linked}/8</span></button>
      </div>
      <button className="text-link" data-graph-report onClick={()=>go("reports")}>
        <Icon id="reports"/>{tr("Masked report","遮蔽報告")}</button>
      <button className="square" data-graph-expand title={mode} aria-label={mode} aria-pressed={expanded}
        onClick={()=>{setExpanded(!expanded);window.scrollTo({top:0})}}><Icon id={expanded?"close":"expand"}/></button>
    </div>
    <Timing rows={rows} jump={jump}/>
    <div className="graph-layout">
      <div className="graph-content">
        <div className="graph-controls">
          {tools?<p>{tr("Open any tool to examine its inputs and results.","選擇工具檢視輸入資料和結果。")}</p>:
            <>
              <select aria-label={tr("Evidence source","證據來源")} data-graph-profile value={profile}
                onChange={e=>{setProfile(e.target.value);setStart(0);setSelected("")}}>
                <option value="">{tr("All sources","全部來源")}</option>
                {platforms.map(p=><option value={p} key={p}>{config.profiles[p][0]}</option>)}
              </select>
              <label className="graph-search"><Icon id="search" size={16}/>
                <input type="search" data-graph-search aria-label={tr("Find evidence","搜尋證據")}
                  placeholder={tr("Event, ID, rule or domain","事件、編號、規則或網域")} value={query}
                  onChange={e=>{setQuery(e.target.value);setStart(0);setSelected("")}}/>
              </label>
              {(query||profile)&&<button className="text-link" data-graph-clear onClick={clear}>{tr("Clear","清除")}</button>}
            </>}
          {!empty&&<div className="graph-display">
            {!list&&<>
              <button className="square" data-zoom="minus" disabled={!zoom} aria-label={tr("Zoom out","縮小")} onClick={()=>setZoom(zoom-1)}><Icon id="minus"/></button>
              <button className="graph-scale" data-zoom="reset" aria-label={tr("Fit graph","重設比例")} onClick={()=>setZoom(0)}>{100+zoom*25}%</button>
              <button className="square" data-zoom="plus" disabled={zoom===2} aria-label={tr("Zoom in","放大")} onClick={()=>setZoom(zoom+1)}><Icon id="plus"/></button>
            </>}
            <button data-graph-list onClick={()=>setList(!list)}><Icon id={list?"graph":"maplist"}/>{list?tr("Graph","關聯圖"):tr("List","清單")}</button>
          </div>}
        </div>
        {empty?<div className="graph-empty">
          <Icon id="graph" size={32}/>
          <h3>{rows.length?tr("No matching events","找不到相符事件"):tr("No events in the review window","覆核時段內未見事件")}</h3>
          <p>{rows.length?tr("Change the source or search term.","請調整來源或搜尋條件。"):
            tr("Check coverage and receipt times before drawing a conclusion.","請先核實覆蓋範圍及收件時間。")}</p>
          {rows.length?<button onClick={clear}>{tr("Clear filters","清除篩選")}</button>:<button onClick={()=>go("review")}>{tr("Inspect coverage","檢查覆蓋")}</button>}
        </div>:<GraphCanvas map={map} chosen={node} pick={pick} tools={tools} list={list} zoom={zoom}/>}
        {!empty&&<div className="graph-legend">
          <span>{tr("Matched record","紀錄配對")}</span><span>{tr("Context or model","參考或試算")}</span>
          {!tools&&<div className="graph-page">
            <button className="square" data-page="previous" disabled={!offset} aria-label={tr("Earlier events","較早事件")} onClick={()=>page(-1)}><Icon id="left"/></button>
            <span>{offset+1}–{offset+shown.length} / {filtered.length}</span>
            <button className="square" data-page="next" disabled={offset+shown.length>=filtered.length} aria-label={tr("Later events","較後事件")} onClick={()=>page(1)}><Icon id="right"/></button>
          </div>}
        </div>}
      </div>
      {!empty&&<GraphInspector key={node.key} node={node} map={map} pick={pick}/>}
    </div>
    <div className="graph-note"><Icon id="shield" size={16}/><span>
      {tr("Case times and reports use all sources. A link does not establish cause or authorize closure.",
        "個案時間比較及報告涵蓋全部來源。連線不能證明因果，亦不代表批准結案。")}
      {!!v.graph.ambiguous&&tr(" Ambiguous matches withheld: "+v.graph.ambiguous," 已略過 "+v.graph.ambiguous+" 項有歧義配對。")}
    </span></div>
  </section>
}
