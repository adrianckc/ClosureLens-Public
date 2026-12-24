import {useEffect,useRef,useState} from "react"
import {createRoot} from "react-dom/client"
import {download,type Data} from "./client"
import {Workspace,Icon,Tag,locale,stateMood,terms,type Desk,type State,type Mode,type Tab} from "./DeskShared"
import {Overview} from "./Chronology"
import {InvestigationGraph} from "./InvestigationGraph"
import {Detection} from "./DeskDetection"
import {Review} from "./DeskReview"
import {Handover} from "./DeskHandover"
import {Reports} from "./DeskReports"
import {Analyses} from "./DeskAnalyses"
import {Queue,type Batch} from "./DeskQueue"
import {Drawer,get} from "./DeskDrawer"
import "./workflow.css"

type Zone="UTC"|"HKT"
function workflowZone(value:string|null):Zone{
  return value==="HKT"?"HKT":"UTC"
}

function Workflow(){
  const [config,setConfig]=useState<Data>()
  const [snap,setSnap]=useState<State>()
  const [scenario,setScenario]=useState("05-soc")
  const [board,setBoard]=useState<Batch>()
  const [zh,setZh]=useState(false)
  const [zone,setZone]=useState<Zone>("UTC")
  const [tab,setTab]=useState<Tab>("overview")
  const [focus,setFocus]=useState("")
  const [selected,setSelected]=useState([0,0])
  const [modal,setModal]=useState<{mode:Mode,target:Data}>()
  const [error,setError]=useState("")
  const [busy,setBusy]=useState(false)
  const [dirty,setDirty]=useState(false)
  const [notice,setNotice]=useState("")
  const locked=useRef(false)
  const lang=locale(zh,zone)
  const {tr,label,time}=lang
  function operate(job:()=>Promise<void>){
    if(locked.current)return
    locked.current=true
    setError("");setBusy(true)
    job().catch(err=>setError(err.message||String(err))).finally(()=>{locked.current=false;setBusy(false)})
  }
  useEffect(()=>{
    operate(async()=>{
      const cfg=await get("config")
      const query=new URLSearchParams(location.search)
      const choice=query.get("case")||""
      const initial=Object.hasOwn(cfg.samples,choice)?choice:"05-soc"
      const item=await get("examples/"+initial)
      if(query.get("tab")==="graph"){
        setTab("graph")
        setZh(query.get("lang")==="zh-HK")
        setZone(workflowZone(query.get("zone")))
      }
      if(choice==="05-soc"&&query.has("inspect")){
        // A demo can open the original exercise, never supply a workspace or apply changes.
        const tool=query.get("inspect")||""
        const profile=query.get("profile")
        const index=item.view.rules.findIndex((rule:Data)=>rule.profile===profile)
        setZh(query.get("lang")==="zh-HK")
        setZone(workflowZone(query.get("zone")))
        if(tool==="MissedSignal"){setTab("detection");setSelected([Math.max(0,index),0])}
        if(tool==="ClosureLens"){setTab("review");setFocus(item.view.evidence.find((e:Data)=>e.profile===profile)?.id||"")}
        if(Object.hasOwn(item.view.studies,tool)){setTab("analyses");setFocus(tool)}
        if(tool==="ShiftTrace")setTab("shift")
        if(tool==="reports")setTab("reports")
      }
      setScenario(initial);setConfig(cfg);setSnap(item)
    })
  },[])
  useEffect(()=>{document.documentElement.lang=zh?"zh-HK":"en"},[zh])
  useEffect(()=>{
    if(!dirty)return
    function protect(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=true}
    window.addEventListener("beforeunload",protect)
    return ()=>window.removeEventListener("beforeunload",protect)
  },[dirty])
  useEffect(()=>{
    if(!notice)return
    const timer=setTimeout(()=>setNotice(""),4300)
    return ()=>clearTimeout(timer)
  },[notice])
  if(!snap||!config)return <main className="loading">{error?<div role="alert">{error} <button onClick={()=>location.reload()}>Retry · 重試</button></div>:"Loading case · 正在載入個案"}</main>

  const v=snap.view
  const [rule,run]=selected
  function go(next:Tab,id=""){
    setTab(next);setFocus(id);setError("");setNotice("")
    window.scrollTo({top:0})
  }
  function edit(mode:Mode,target:Data={}){
    if(!locked.current||target.prepared)setModal({mode,target})
  }
  function apply(s:State,sample?:string,resumed=false){
    if(!modal)return
    const opening=modal.mode==="intake"
    if(!opening&&s.base!==snap!.revision){
      setError(tr("The case changed. Preview again.","個案已更改，請重新預覽。"));setModal(undefined);return
    }
    setSnap(s)
    setDirty(!opening||(!sample&&!resumed))
    if(opening){
      setScenario(sample||"")
      setSelected([0,0]);go("overview")
    }else{
      setFocus(modal.mode==="evidence"?s.view.evidence.at(-1).id:"")
      if(["attach","import_rows","capacity","practice","respond","plan"].includes(modal.mode)){
        const changed=Object.keys(s.view.studies).find(k=>s.view.studies[k].digest!==v.studies[k]?.digest)
        go("analyses",changed||modal.target.tool||"")
      }
      if(modal.mode==="close")go("overview")
      if(modal.mode==="handover")go("shift")
    }
    setNotice(opening?tr("Case opened","已開啟個案"):tr("Applied in memory. Save a snapshot to keep this version.","已在記憶體套用變更。請儲存快照以保留此版本。"))
    setModal(undefined)
  }
  function save(){
    download(snap!.document,"SOC-workflow-"+snap!.revision.slice(0,12)+".json")
    setDirty(false)
    setNotice(tr("Snapshot download requested. Keep the unmasked file private.","已要求下載快照。請妥善保管未遮蔽的檔案。"))
  }
  const ctx:Desk={...lang,config,v,snap,tab,rule,run,focus,busy,scenario,go,edit,operate,choose:(r,i=0)=>setSelected([r,i])}
  const nav:Tab[]=["overview","graph","detection","review","analyses","shift","reports","queue"]
  const next:Tab=v.status==="closed"?"reports":(["assigned","handover","accept","approved"].includes(v.status)?"shift":v.mail_hold?"analyses":"review")
  const action=next==="reports"?tr("Export report","匯出報告"):next==="shift"?tr("View handover","檢視交更"):next==="analyses"?tr("Check deliveries","核對送達紀錄"):tr("Review evidence","覆核證據")
  const counters:Partial<Record<Tab,number>>=tab==="queue"?{queue:board?.rows.length}:{detection:v.metrics.rules,review:v.failed.length,analyses:v.metrics.analyses,shift:v.metrics.open+v.pending.length,queue:board?.rows.length}
  const interviewParams=new URLSearchParams({lang:zh?"zh-HK":"en",zone})
  return <Workspace.Provider value={ctx}>
    <header className="mast"><div className="shell">
      <a className="brand" href="/" target="_blank" rel="noopener noreferrer" title={tr("Open ClosureLens separately","另開 ClosureLens")}>
       <span className="mark"><Icon id="workflow" size={26}/></span><strong>ClosureLens</strong></a>
      <span className="product">{tr("SOC investigation workflow","SOC 調查流程")}</span>
      <a data-interview href={`/workflow/interview?${interviewParams}`} target="_blank" rel="noopener noreferrer"
        title={tr("Open the synthetic rehearsal in a separate tab","在新分頁開啟合成個案演練")}><Icon id="present"/>{tr("Interview demo","面試示範")}</a>
      <div className="utilities">
        <select aria-label="Time zone" value={zone} onChange={e=>setZone(workflowZone(e.currentTarget.value))}>
          <option>UTC</option><option>HKT</option>
        </select>
        <button className="language" aria-label="Language" onClick={()=>setZh(!zh)}>{zh?"English":"繁中"}</button>
        <button onClick={()=>edit("intake")} disabled={busy} data-intake><Icon id="open"/>{tr("Import cases","匯入個案")}</button>
        {tab!=="queue"&&<button className="save" onClick={save} data-snapshot title={tr("Unmasked case file","未遮蔽個案檔")}><Icon id="save"/>{tr("Save snapshot","儲存快照")}{dirty&&<i/>}</button>}
      </div>
    </div></header>
    <main className="shell" aria-busy={busy}>
      {tab==="queue"?<div className="identity">
        <div><h1>{tr("Case queue","個案佇列")}</h1><p>{tr("Triage across saved snapshots","按已儲存的快照安排覆核優次")}</p></div>
        <button onClick={()=>go("overview")}>{tr("Back to active case","返回目前個案")}<Icon id="arrow"/></button>
      </div>:<div className="identity">
        <div>
          <button className="example" data-examples disabled={busy} onClick={()=>edit("intake",{initial:"sample"})}>
            <span className="dot"/>{scenario?(dirty||snap.history.length?tr("Edited exercise","已修改演練"):tr("Synthetic case","合成個案")):tr("Local case","本機個案")}
            {scenario&&<span> / {label(config.samples[scenario])}</span>}<Icon id="right" size={14}/></button>
          <div className="case-title"><h1 data-case>{v.case_id}</h1><Tag mood={stateMood(v.status)}><i data-status={v.status}/>{label(config.states[v.status])}</Tag></div>
          <div className="meta"><span>{v.tenant}</span><span>{v.subject}</span><span>{v.policy}</span></div>
        </div>
        <div className="owner">
          <div><small>{tr("Current owner","現任負責人")}</small><b>{v.owner||"—"} · {v.shift_id}</b></div>
          {tab==="overview"&&<button className="primary" onClick={()=>go(next)}>{action}<Icon id="arrow"/></button>}
        </div>
      </div>}
      <nav aria-label={tr("Case stages","個案階段")}>{nav.map(id=>
        <button key={id} data-view={id} aria-current={id===tab?"page":undefined} onClick={()=>go(id)}><Icon id={id}/>
          {label(terms[id])}{!!counters[id]&&<span>{counters[id]}</span>}</button>)}</nav>
      {error&&<div role="alert" className="notice error">{error}<button className="text-link" onClick={()=>setError("")}>{tr("Dismiss","關閉")}</button></div>}
      <div className="workspace" key={snap.revision+tab}>
        {tab==="overview"?<Overview/>:tab==="graph"?<InvestigationGraph/>:tab==="detection"?<Detection/>:tab==="review"?<Review/>:tab==="analyses"?<Analyses/>:tab==="shift"?<Handover/>:tab==="queue"?<Queue board={board} load={setBoard}/>:<Reports/>}
      </div>
      <footer><span><Icon id="shield" size={15}/>{tr("Local file · No SIEM writes","本機檔案 · 不寫入 SIEM")} · {config.ai?tr("AI optional","AI 可選"):tr("AI off","AI 已停用")}</span>
        {tab!=="queue"&&<span>{tr("Shift cutoff","交更截至")} {time(v.shift_as_of)} {zone}　·　{snap.revision.slice(0,10)}</span>}</footer>
    </main>
    <div role="status" className={notice||busy?"toast":"silent"}>{busy?tr("Processing…","處理中…"):notice}</div>
    {modal&&<Drawer {...modal} dismiss={()=>setModal(undefined)} apply={apply}/>}
  </Workspace.Provider>
}

createRoot(document.getElementById("root")!).render(<Workflow/>)
