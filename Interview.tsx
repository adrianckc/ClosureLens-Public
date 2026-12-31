import {useEffect,useRef,useState} from "react"
import {createRoot} from "react-dom/client"
import {Icon,locale} from "./DeskShared"
import {Session,initial,tools,type Choice,type Pack} from "./InterviewShared"
import {chapters} from "./InterviewCopy"
import {Replay,Review,Ledger,Impact} from "./InterviewEvidence"
import {Retention,Queue,Decisions,Handover} from "./InterviewOperations"
import {Summary,Portable} from "./InterviewSummary"
import {Dialog,Timer,Fullscreen,type Popup} from "./InterviewPresenter"
import {CueSheets} from "./InterviewCues"
import "./interview.css"

const views=[Replay,Review,Ledger,Impact,Retention,Queue,Decisions,Handover,Summary]
const last=tools.length
const number=(i:number)=>String(i+1).padStart(2,"0")
const query=new URLSearchParams(location.search)

function Demo({pack}:{pack:Pack}){
  const [zh,setZh]=useState(query.get("lang")==="zh-HK")
  const [zone,setZone]=useState(query.get("zone")==="HKT"?"HKT":"UTC")
  const [step,move]=useState(0)
  const [opened,mark]=useState([0])
  const [c,choose]=useState<Choice>(initial)
  const [popup,show]=useState<Popup>()
  const [round,cycle]=useState(0)
  const heading=useRef<HTMLHeadingElement>(null)
  const lang=locale(zh,zone)
  const {tr}=lang,{story}=pack
  const items=chapters(tr),current=items[step],wrap=step===last
  const View=views[step]
  const profile=story.rules[c.rule].profile
  const title=step!==0?current.title:
    profile==="sentinel"?tr("Why did the rule miss a mailbox change?","點解規則漏咗郵箱變更？"):
    profile==="splunk"?tr("What did the two Splunk runs record?","兩次 Splunk 執行記錄咗乜嘢？"):
    profile==="elastic"?tr("Can one sign-in match twice?","同一次登入會命中兩次嗎？"):current.title
  const name=(i:number)=>tools[i]||items[last].label
  function go(index:number){
    if(index<0||index>last||index===step)return
    show(undefined);move(index)
    if(index<last)mark(old=>old.includes(index)?old:[...old,index])
  }
  function restart(){
    show(undefined);move(0);mark([0]);choose(initial);cycle(n=>n+1)
  }
  useEffect(()=>{
    document.documentElement.lang=zh?"zh-HK":"en"
    document.title=tr("Interview demo","面試示範")+" · "+name(step)+" · ClosureLens"
  },[zh,step])
  useEffect(()=>{
    heading.current?.focus({preventScroll:true})
    window.scrollTo({top:0})
  },[step,round])
  useEffect(()=>{
    function key(e:KeyboardEvent){
      if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||e.defaultPrevented||e.isComposing||e.repeat)return
      if(e.target instanceof HTMLElement&&e.target.closest('input,select,textarea,[contenteditable=true]'))return
      if(e.key.toLowerCase()==="n"&&(!popup||popup==="notes")){
        e.preventDefault();show(popup?undefined:"notes");return
      }
      if(popup)return
      const next:Record<string,number>={ArrowLeft:step-1,ArrowRight:step+1,Home:0,End:last}
      if(Object.hasOwn(next,e.key)){e.preventDefault();go(next[e.key])}
    }
    window.addEventListener("keydown",key)
    return ()=>window.removeEventListener("keydown",key)
  },[popup,step])

  const params=new URLSearchParams({case:"05-soc",inspect:tools[step]||"reports",lang:zh?"zh-HK":"en",zone,profile})
  const graph=new URLSearchParams({case:"05-soc",tab:"graph",lang:zh?"zh-HK":"en",zone})
  const ctx={...lang,...pack,c,step,go,formats:()=>show("formats"),update:(delta:Partial<Choice>)=>choose(prev=>({...prev,...delta}))}
  const restartLabel=tr("Restart demo","重新示範")
  return <Session.Provider value={ctx}>
    <header className="top"><div className="frame">
      <div className="identity"><i><Icon id="present" size={24}/></i><strong>ClosureLens</strong>
        <span>{tr("Interview demo","面試示範")}</span></div>
      <div className="controls">
        <Timer key={round}/>
        <button data-zone title={tr("Switch time zone","切換時區")} onClick={()=>setZone(zone==="UTC"?"HKT":"UTC")}>{zone}</button>
        <button data-language lang={zh?"en":"zh-HK"} onClick={()=>setZh(!zh)}>{zh?"English":"繁中"}</button>
        <Fullscreen/>
        <button className="square" data-restart aria-label={restartLabel} title={restartLabel} onClick={()=>show("restart")}><Icon id="reset" size={18}/></button>
      </div>
    </div></header>
    <div className="layout frame">
      <aside className="rail">
        <div className="case"><div><span className="dot"/>{story.case_id} · {tr("Synthetic","合成個案")}</div>
          <strong>{tr("Finance mailbox","財務郵箱")}</strong></div>
        <nav aria-label={tr("Walkthrough","示範流程")}>
          {items.map((item,i)=><button key={i} data-chapter={i} aria-current={step===i?"step":undefined} data-visited={opened.includes(i)} onClick={()=>go(i)}>
            <i>{i===last?<Icon id="reports"/>:number(i)}</i>
            <span><b>{name(i)}</b>{i!==last&&<small>{item.label}</small>}</span>
          </button>)}
        </nav>
        <div className="rail-end"><Portable/></div>
      </aside>
      <main>
        <div className="mobile-nav">
          <select data-jump value={step} aria-label={tr("Jump to tool","跳到工具")} onChange={e=>go(+e.target.value)}>
            {items.map((item,i)=><option key={i} value={i}>{i===last?item.label:number(i)+"/"+number(last-1)+" · "+tools[i]}</option>)}
          </select>
          <span>{story.case_id} · {tr("Synthetic","合成")}</span>
          {wrap
            ?<button className="advance" onClick={()=>show("restart")}>{restartLabel}<Icon id="reset" size={16}/></button>
            :<button className="advance" onClick={()=>go(step+1)}>{tr("Next","下一步")}<Icon id="arrow" size={16}/></button>}
        </div>
        <section className="chapter" key={step+"-"+round} data-step={step} aria-labelledby="question">
          <div className="eyebrow" data-progress={!wrap}>
            <span>{wrap?tr(`${opened.length} of ${last} tools viewed`,`已檢視 ${opened.length} / ${last} 個工具`):<>
              {tr("Step","步驟")} {number(step)} / {number(last-1)} <em/> <b>{tools[step]}</b></>}</span>
            {!pack.reports&&<div className="demo-links">
              <a data-demo-graph target="_blank" rel="noopener noreferrer" href={"/workflow?"+graph}
                title={tr("Open the original case graph separately","另開原始合成個案關聯圖")}><Icon id="graph" size={15}/>{tr("Graph","關聯圖")}</a>
              <a data-inspect target="_blank" rel="noopener noreferrer" href={"/workflow?"+params}
                title={tr("Open the original synthetic case separately","另開原始合成個案")}><Icon id="external" size={15}/>{tr("Inspect original","查看原始個案")}</a>
            </div>}
          </div>
          <h1 id="question" ref={heading} tabIndex={-1}>{title}</h1>
          <View/>
        </section>
        {!wrap&&<div className="bridge"><Icon id="link" size={17}/><span>{current.bridge}</span></div>}
        <footer>
          <button data-back disabled={step===0} onClick={()=>go(step-1)}><Icon id="left"/>{tr("Back","上一步")}</button>
          <button data-notes className="text" aria-keyshortcuts="N" title={tr("Presenter notes","講稿提示")} onClick={()=>show("notes")}>
            <Icon id="notes"/><span>{tr("Presenter notes","講稿提示")}</span><kbd>N</kbd>
          </button>
          <button data-next className="primary" onClick={()=>wrap?show("restart"):go(step+1)}>
            {wrap?<>{restartLabel}<Icon id="reset"/></>:<><span>{tr("Next","下一步")}</span> {name(step+1)}<Icon id="arrow" size={19}/></>}
          </button>
        </footer>
      </main>
    </div>
    {popup&&<Dialog mode={popup} close={()=>show(undefined)} restart={restart}/>}
    <CueSheets/>
  </Session.Provider>
}

async function load(){
  const root=createRoot(document.getElementById("root")!)
  root.render(<p className="load">Preparing the exercise · 正在準備演練</p>)
  try{
    const embedded=document.getElementById("exercise")
    let pack:Pack
    if(embedded)pack=JSON.parse(embedded.textContent||"")
    else{
      if(location.protocol==="file:")throw Error()
      const response=await fetch("/workflow/interview/story")
      if(!response.ok)throw Error()
      pack=await response.json()
    }
    if(pack.story.case_id!=="LAB-008"||!pack.story.rules.length||Boolean(pack.reports)!==Boolean(embedded))throw Error()
    root.render(<Demo pack={pack}/>)
  }catch{
    root.render(<div role="alert" className="load">Unable to load the exercise. 載入演練失敗。<button onClick={()=>location.reload()}>Retry · 重試</button></div>)
  }
}
load()
