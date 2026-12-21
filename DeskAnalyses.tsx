import {download,request,type Data,type Translate} from "./client"
import {Edit,Heading,Icon,Listing,Table,Tag,payload,useDesk} from "./DeskShared"
import {Mail,Network,Telemetry,Capacity,Practice} from "./StudyViews"
import "./analyses.css"

const titles:Record<string,string[]>={
  ExposureLedger:["Mail delivery","郵件送達"],BlockImpact:["Service impact","服務影響"],
  SightImpact:["Telemetry coverage","日誌覆蓋"],QueueTwin:["Shift capacity","輪班人手"],SecondLook:["Decision practice","決策演練"]
}
const intro:Record<string,string[]>={
  ExposureLedger:["Check external deliveries against independent mail receipts.","核對外部送達與獨立郵件收件證據。"],
  BlockImpact:["Check historical connections and active exceptions for a proposed indicator.","核對建議指標的歷史連線及有效例外。"],
  SightImpact:["Compare costs and rule dependencies before a telemetry change.","在調整日誌收集前比較成本及規則依賴。"],
  QueueTwin:["Compare staffing plans or model the recorded alerts in this investigation.","比較人手方案，或按本案記錄的警報試算。"],
  SecondLook:["Make two choices on the same observations. Practice cannot approve this case.","根據同一組觀察作兩次選擇。演練不能批准本案。"]
}

export function shortResult(s:Data,tr:Translate){
  switch(s.tool){
    case "ExposureLedger":return tr(`Confirmed deliveries ${s.counts.confirmed} · Linked traces ${s.corroborated}`,`${s.counts.confirmed} 封確認送達 · ${s.corroborated} 筆追蹤配對`)
    case "BlockImpact":return tr(`Allowed connections ${s.allowed} · Critical endpoints ${s.critical_assets}`,`${s.allowed} 次獲准連線 · ${s.critical_assets} 個關鍵端點`)
    case "SightImpact":return tr(`Lost pairs ${s.scenario.lost} · Critical losses ${s.scenario.critical}`,`失去 ${s.scenario.lost} 個覆蓋配對 · ${s.scenario.critical} 個屬關鍵資產`)
    case "QueueTwin":return tr(`Simulated backlog ${s.scenario.backlog} · Overdue ${s.scenario.states.overdue}`,`模擬積壓 ${s.scenario.backlog} 個警報 · ${s.scenario.states.overdue} 個逾期`)
    case "SecondLook":return s.phase==="debrief"?tr(`Decision changes · ${s.totals.changed} / ${s.totals.pairs}`,`改變決定 · ${s.totals.changed} / ${s.totals.pairs}`):
      s.phase==="blind"?tr("First choice pending","等待首次選擇"):tr("Second choice pending","等待第二次選擇")
    default:return "—"
  }
}

function Work({s}:{s:Data}){
  const {tr}=useDesk()
  if(s.stale)return <Tag mood="warn">{tr("Rebuild","需重建")}</Tag>
  if(s.work==="training")return <Tag mood="info">{tr("Practice","演練")}</Tag>
  if(s.work==="open")return <Tag mood="warn">{tr("Assigned","已交接")}</Tag>
  if(s.work==="resolved")return <Tag mood="ok">{tr("Resolved","已處理")}</Tag>
  if(s.tool==="ExposureLedger"&&s.attention)return <Tag mood="warn">{tr("Proof required","需提交證明")}</Tag>
  return <Tag mood={s.attention?"warn":""}>{s.tool==="ExposureLedger"?tr("Reviewed inputs","已分析輸入"):tr("Scenario","試算")}</Tag>
}

export function StudyRows(){
  const {tr,label,v,config,go}=useDesk()
  return <>{Object.keys(config.studies).map((name,i)=>{
    const s=v.studies[name]
    return <button key={name} className="stage-row" data-analysis-row={name} onClick={()=>go("analyses",name)}>
      <span className="mono">0{i+4}</span><strong>{name}</strong>
      <span>{s?shortResult(s,tr):label(intro[name])}</span>
      {s?<Work s={s}/>:<Tag>{tr("Not linked","未連結")}</Tag>}<Icon id="right"/>
    </button>
  })}</>
}

export function StudyFiles({name}:{name:string}){
  const {snap,busy,operate,tr}=useDesk()
  return <div className="actions">{[["case","Case","原生個案"],["stage","Stage","階段檔"],["findings","Findings","分析結果"]].map(([key,en,hk])=>
    <button key={key} disabled={busy} data-analysis-export={name+"-"+key} onClick={()=>operate(async()=>{
      const result=await request("/workflow/analyses/"+name+"/"+key,payload(snap))
      download(await result.blob(),name+"-"+key+".json")
    })}><Icon id="save" size={15}/>{tr(en,hk)}</button>
  )}</div>
}

function Details({s}:{s:Data}){
  const {tr,config,time,zone,go,v}=useDesk()
  const name=s.tool
  const origin=s.origin==="runs"?tr("Recorded alert counts","警報記錄數目"):s.origin==="receipts"?tr("Received events","已收事件"):
    s.origin==="rows"?tr("SIEM table import","SIEM 資料表匯入"):tr("Linked case","已連結個案")
  const canImport=name!=="SecondLook"||s.phase==="blind"
  const view={ExposureLedger:Mail,BlockImpact:Network,QueueTwin:Capacity,SightImpact:Telemetry,SecondLook:Practice} as Record<string,typeof Mail>
  const Panel=view[name]
  return <>
    <div className="inline-info references">
      <span className="mono">{s.case_id}</span>
      <span>{s.profiles.map((k:string)=>config.profiles[k][0]).join(" / ")} · {origin}</span>
      <span>{tr("Reference","參照")} · {time(s.at)} {zone}</span>
    </div>
    {s.stale&&<div className="notice">{tr("Source inputs changed. These results use an earlier version. Rebuild before continuing.","來源資料已更改。以下結果沿用舊版資料，繼續前請重建分析。")}</div>}
    <Panel s={s}/>
    {s.work!=="training"&&<div className="study-transfer">
      <div><h3>ShiftTrace</h3>
        {s.task?<p className="mono">{s.task}</p>:<p>{name==="ExposureLedger"&&v.mail_hold?
          tr("Acknowledge the handover and record proof before independent approval.","獨立批准前，須由接更人確認及記錄證明。"):
          tr("Create work only after checking these results with an owner.","先與負責人核實結果，再按需要開立工作。")}</p>}</div>
      {s.task?<button onClick={()=>go("shift",s.task)}>{tr("View handover","查看交更")}<Icon id="arrow"/></button>:<Edit mode="handover" target={{tool:name}} disabled={s.stale}/>}
    </div>}
    <details className="receipt">
      <summary>{tr("Source details and unmasked JSON","來源詳情及未遮蔽 JSON")}</summary>
      <div className="inset"><Listing rows={[[tr("Original case ID","原本個案編號"),s.case_id],["SHA-256",<span className="mono">{s.digest}</span>]]}/>
        {!!Object.keys(s.imports).length&&<Table caption="Analysis imports" labels={[tr("Table","資料表"),tr("Profile","格式"),tr("Rows","記錄數"),"SHA-256"]}>
          {Object.entries<Data>(s.imports).map(([key,a])=><tr key={key}><td>{key}</td><td>{a.profile}</td><td>{a.rows}</td><td className="mono">{a.file_sha256.slice(0,12)}</td></tr>)}
        </Table>}
        <p>{tr("Keep these private. Open the case in its own app or use the scoped stage in this investigation.","檔案含原始資料，請妥善保管。原生個案可於相應工具重開，階段檔可用於本調查。")}</p>
        <StudyFiles name={name}/>
      </div>
    </details>
    {canImport&&<div className="inline-info"><Edit mode="import_rows" target={{tool:name}}/><span>{tr("Replace one input table after preview.","先預覽，再取代一份輸入資料表。")}</span></div>}
  </>
}

export function Analyses(){
  const {config,v,focus,tr,label,go}=useDesk()
  const names=Object.keys(config.studies)
  const name=names.includes(focus)?focus:Object.keys(v.studies)[0]||names[0]
  const pick=(id:string)=>go("analyses",id)
  const s=v.studies[name]
  return <section className="surface connected">
    <div className="study-menu">
      <h2>{tr("Linked analyses","已連結分析")} <span>{v.metrics.analyses} / 5</span></h2>
      <select value={name} onChange={e=>pick(e.target.value)} aria-label="Choose analysis">
        {names.map(id=><option key={id} value={id}>{id} · {label(titles[id])}</option>)}
      </select>
      <div className="study-options">{names.map(id=>{
        const b=v.studies[id]
        return <button key={id} data-analysis={id} aria-pressed={id===name} onClick={()=>pick(id)}>
          <span><b>{id}</b><small>{label(titles[id])}</small></span>
          {!b?<Icon id="plus"/>:<span aria-label={b.attention||b.stale?tr("Needs review","需覆核"):tr("Linked","已連結")} className={"dot "+(b.attention||b.stale?"warn":"ok")}/>}
        </button>
      })}</div>
      <Edit mode="attach" target={{tool:name}}/>
    </div>
    <div className="study-details" key={name} data-active-study={name}>
      <Heading title={name} meta={label(intro[name])}>{s?<Work s={s}/>:<Tag>{tr("Not linked","未連結")}</Tag>}</Heading>
      {s?<Details s={s}/>:<div className="stack inset">
        <p>{tr("Open a scoped stage exported from this tool, or supply its native case and confirm the investigation ID.","請選擇此工具匯出的階段檔，或提供原生個案並確認主個案編號。")}</p>
        <div className="actions"><Edit mode="attach" target={{tool:name,native:true}} primary/>
          {name==="QueueTwin"&&<Edit mode="capacity"/>}{name==="SecondLook"&&<Edit mode="practice"/>}</div>
      </div>}
    </div>
  </section>
}
