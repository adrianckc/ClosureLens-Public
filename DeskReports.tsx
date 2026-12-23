import {useState} from "react"
import {download,request} from "./client"
import {StudyFiles} from "./DeskAnalyses"
import {Heading,Icon,Listing,Tag,payload,terms,useDesk} from "./DeskShared"

const artifacts=[
  ["detection","MissedSignal-case","Replay inputs","偵測輸入"],
  ["review","ClosureLens-case","Review and replay","覆核連重播"],
  ["shift","ShiftTrace-case","Shift history","交更紀錄"],
  ["replay","MissedSignal-findings","Replay findings","重播結果"],
  ["findings","ClosureLens-findings","Review findings","覆核結果"],
  ["draft","ShiftTrace-draft","Handover draft","交更草稿"]
]

export function Reports(){
  const {v,config,tr,label,snap,zone,zh,time,busy,operate}=useDesk()
  const [language,setLanguage]=useState(zh?"zh-HK":"en")
  const [audience,setAudience]=useState("full")
  const [ai,setAI]=useState(false)
  const [selection,setSelection]=useState("")
  const statuses:Record<string,string>={
    off:tr("Local AI off","本機 AI 未啟用"),included:tr("One existing priority highlighted by local AI","本機 AI 已標示一項既有覆核重點"),
    unavailable:tr("Model unavailable. Standard report saved.","模型未能連線，已儲存標準報告。"),
    "no-selection":tr("No valid model selection. Standard report saved.","未收到有效選項，已儲存標準報告。")
  }
  function exportReport(kind:string){
    operate(async()=>{
      setSelection("")
      const options={language,zone,audience,masked:true,local_ai:config.ai&&ai&&audience!=="technical"}
      const response=await request("/workflow/reports/"+kind,{...payload(snap),options})
      download(await response.blob(),`SOC-workflow-${language}-${audience}-masked.${kind}`)
      setSelection(response.headers.get("X-Report-AI")||"off")
    })
  }
  return <>
    <section className="surface">
      <Heading title={tr("Investigation report","調查報告")} meta={tr("Replay, evidence, handover and linked analyses","偵測重播、證據、交更及已連結的專項分析")+" · "+(v.metrics.analyses+3)+" / 8"}><Tag mood="ok"><Icon id="shield" size={15}/>{tr("Masked","已遮蔽")}</Tag></Heading>
      <div className="split inspection">
        <div>
          <div className="fields">
            <label>{tr("Report language","報告語言")}<select aria-label="Report language" value={language} onChange={e=>setLanguage(e.target.value)}>
              <option value="en">English</option><option value="zh-HK">繁體中文（香港）</option></select></label>
            <label>{tr("Audience","報告對象")}<select aria-label="Audience" value={audience} onChange={e=>setAudience(e.target.value)}>
              <option value="full">{tr("Full report","完整報告")}</option><option value="executive">{tr("Executive","管理層摘要")}</option><option value="technical">{tr("Technical","技術覆核")}</option></select></label>
          </div>
          <p>{tr("Names, identifiers, notes and raw logs are omitted. Times and aggregate figures remain. Review before sharing.","省略姓名、識別碼、備註和原始日誌，保留時間和統計數字。分享前請先覆核。")}</p>
          {config.ai?<label className="check"><input type="checkbox" aria-label="Local AI" checked={ai&&audience!=="technical"} disabled={audience==="technical"} onChange={e=>setAI(e.target.checked)}/>
            {tr("Let local AI highlight one existing summary priority. Only counts and fixed keys are sent to loopback.","允許本機 AI 標示一項既有摘要重點。只向本機傳送統計數字和固定代碼。")}</label>:
            <p className="muted">{tr("Local AI is disabled. Reporting works offline.","本機 AI 已停用，仍可離線匯出報告。")}</p>}
          <div className="actions">{["html","pdf"].map(k=><button className={k==="html"?"primary":""} key={k} data-download={k} disabled={busy} onClick={()=>exportReport(k)}>
            <Icon id="save"/>{tr("Download","下載")} {k.toUpperCase()}</button>)}</div>
          {selection&&<p role="status">{statuses[selection]}</p>}
        </div>
        <div><h3>{tr("Contents","報告內容")} · {zone}</h3>
          <Listing rows={[[tr("State","進度"),label(config.states[v.status])],[tr("Executions","執行次數"),v.metrics.runs],
           ...(audience==="executive"?[]:[[tr("Graph · unique events","關聯圖 · 獨立事件"),v.graph.events.length] as [string,number]]),
           [tr("Review cutoff","覆核截止"),time(v.as_of)],[tr("Shift cutoff","交更截止"),time(v.shift_as_of)],
           [tr("Open tasks","未完成工作"),v.metrics.open],[tr("Linked analyses","已連結分析"),v.metrics.analyses]]}/>
          {!!v.metrics.analyses&&<p>{Object.keys(v.studies).join(" · ")}</p>}
        </div>
      </div>
    </section>
    <section className="surface">
      <Heading title={tr("Native case files","原生個案檔")} meta={tr("Sensitive, unmasked JSON. Keep these files private. The first three can be reopened in their individual apps.","JSON 含未遮蔽的敏感資料，請妥善保管。首三項可於相應工具重新開啟。")}/>
      <div className="artifacts">{artifacts.map(([key,name,en,hk])=><button key={key} data-export={key} disabled={busy} onClick={()=>operate(async()=>{
        const r=await request("/workflow/export/"+key,payload(snap))
        download(await r.blob(),name+".json")
      })}><Icon id="save"/><span><b>{tr(en,hk)}</b><small>{name}.json</small></span></button>)}</div>
    </section>
    {!!v.metrics.analyses&&<section className="surface">
        <Heading title={tr("Analysis files","專項分析檔案")} meta={tr("Unmasked. Use Case to reopen in the original tool, Stage to reconnect to this investigation and Findings for the calculated results.","未經遮蔽。原生個案可在相應工具重開。階段檔可連結至本調查，分析結果則保留計算輸出。")}/>
        {Object.keys(v.studies).map(name=><div key={name} className="inline-info" data-study-files={name}>
          <b>{name}</b><span className="mono">{v.studies[name].case_id}</span><StudyFiles name={name}/>
        </div>)}
    </section>}
    <section className="surface">
      <Heading title={tr("File history","檔案紀錄")} meta={tr("Checksums help detect accidental edits. They do not authenticate authors.","校驗碼有助找出意外變更，不能核實作者身分。")}/>
      <div className="inset">
        <small className="mono">SHA-256 · {snap.revision}</small>
        {!snap.history.length?<p>{tr("Original inputs. No changes applied.","原始輸入，未有套用變更。")}</p>:<ol>
         {[...snap.history].reverse().map(([kind,at],i)=><li key={i}>{time(at)} · {label(terms[kind])}</li>)}
        </ol>}
      </div>
    </section>
  </>
}
