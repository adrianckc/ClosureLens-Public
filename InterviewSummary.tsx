import {useEffect,useRef,useState} from "react"
import {request,download} from "./client"
import {Icon} from "./DeskShared"
import {phaseNames,shortDate,stageKey,useSession} from "./InterviewShared"

export function Portable(){
  const {reports,tr}=useSession()
  return reports?<span className="offline"><Icon id="shield"/>{tr("Offline edition","單檔離線版")}</span>:
    <a data-portable download href="/workflow/interview/download"><Icon id="save"/>{tr("Save offline demo","下載離線示範")}</a>
}

function Report(){
  const {story,c,zone,tr,ai,zh,reports}=useSession()
  const [optIn,choose]=useState(false)
  const [busy,wait]=useState(false)
  const [notice,setNotice]=useState("")
  const mounted=useRef(true)
  useEffect(()=>()=>{mounted.current=false},[])
  async function save(kind:"html"|"pdf"){
    const stage=stageKey(c),language=zh?"zh-HK":"en"
    const key=stage+"-"+language+"-"+zone
    const file=`ClosureLens-${story.case_id}-${key}-masked.${kind}`
    setNotice("");wait(true)
    try{
      if(reports){
        if(kind!=="html"||!reports[key])throw Error()
        download(new Blob([reports[key]],{type:"text/html;charset=utf-8"}),file)
        setNotice("offline")
      }else{
        const result=await request("/workflow/interview/reports/"+kind,{
          stage,options:{language,zone,masked:true,local_ai:ai&&optIn}
        })
        const blob=await result.blob()
        if(!mounted.current)return
        download(blob,file)
        setNotice(result.headers.get("X-Report-AI")||"off")
      }
    }catch{
      setNotice(kind==="pdf"?"pdf-error":"error")
    }finally{
      wait(false)
    }
  }
  const notices:Record<string,string>={
    offline:tr("HTML ready. Open it and print to PDF if needed.","HTML 已備妥。需要 PDF 時，可打開檔案列印成 PDF。"),
    included:tr("Report ready. Local AI selected one review priority.","報告已備妥。本機 AI 已揀選一項覆核重點。"),
    off:tr("Report ready. AI off.","報告已備妥。AI 已停用。"),
    "no-selection":tr("Standard report ready. No valid AI selection.","標準報告已備妥。AI 冇提供有效選項。"),
    unavailable:tr("Standard report ready. Local AI unavailable.","標準報告已備妥。本機 AI 暫時未能使用。"),
    "pdf-error":tr("PDF unavailable. Download HTML and print to PDF.","未能製作 PDF。請下載 HTML 再列印成 PDF。"),
    error:tr("The report could not be prepared. Retry the download.","未能製作報告。請重新下載。")
  }
  return <div className="export">
    <div className="toolbar"><b>{tr("Masked report","已遮蔽報告")} · {zh?"繁中":"EN"} / {zone}</b>
      <div className="formats">
        <button data-report="html" onClick={()=>save("html")} disabled={busy}><Icon id="save"/>{tr("Export HTML","匯出 HTML")}</button>
        {!reports&&<button data-report="pdf" onClick={()=>save("pdf")} disabled={busy}><Icon id="save"/>{tr("Export PDF","匯出 PDF")}</button>}
      </div>
    </div>
    <p>{tr("Includes the original case and this transfer stage. What-if changes and practice answers stay out.","報告包括原本個案同目前交更進度。試算變更同練習答案唔會寫入。")}</p>
    {ai&&!reports?<label className="choice"><input type="checkbox" data-ai checked={optIn} disabled={busy} onChange={e=>choose(e.target.checked)}/>
      {tr("Let local AI pick one review priority from aggregate metrics","容許本機 AI 根據彙總數字揀選一項覆核重點")}</label>:
      <small>{reports?tr("Offline · AI off · Open HTML to print a PDF","離線版 · AI 已停用 · 打開 HTML 可列印成 PDF"):tr("Local AI off · No model required","本機 AI 已停用 · 毋須模型")}</small>}
    <div role="status" data-status={notice}>{busy?tr("Preparing report…","製作報告中…"):notices[notice]}</div>
  </div>
}

export function Summary(){
  const {c,story,zh,tr,go,time}=useSession()
  const row=story.stages[stageKey(c)],m=story.metrics
  const items=[
    [0,tr("Detection","偵測"),tr(`${m.runs} runs · ${m.late_runs} late · ${m.alerts} recorded alerts`,`${m.runs} 次執行 · ${m.late_runs} 次有遲到事件 · ${m.alerts} 個已記錄警報`)],
    [2,tr("Exposure","外傳"),tr(`${story.mail.counts.confirmed} delivered · ${story.network.allowed} allowed connections`,`${story.mail.counts.confirmed} 封已送達 · ${story.network.allowed} 次獲准連線`)],
    [7,tr("Handover","交更"),phaseNames(zh)[c.phase]+" · "+row.owner+" · "+(c.phase?row.open+tr(" open tasks"," 項未完成工作"):tr("No tasks assigned","尚未分派"))],
    [1,tr("Closure","結案"),tr(`Blocked · ${row.failed} checks failed`,`未能結案 · ${row.failed} 項檢查未通過`)]
  ] as const
  return <>
    <div className="toolbar"><b>{tr("Finance mailbox","財務郵箱")} · {story.case_id}</b><code>{shortDate(time(row.shift_as_of))}</code></div>
    <div className="visual summary">
      {items.map(([i,name,text])=><button key={i} onClick={()=>go(i)}><span>{name}</span><b>{text}</b><Icon id="right"/></button>)}
    </div>
    <Report/>
    <div className="portable-mobile"><Portable/></div>
  </>
}
