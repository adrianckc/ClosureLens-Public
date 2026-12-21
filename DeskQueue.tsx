import {useState} from "react"
import {call,download,request,type Data} from "./client"
import {Heading,Icon,Stat,Table,Tag,stateMood,useDesk,type State} from "./DeskShared"
import {get} from "./DeskDrawer"

export type Batch={documents:string[],samples:string[],rows:Data[],metrics:Data,tenant:string,profiles:Data,first:string,last:string}
type Props={board?:Batch,load:(next?:Batch)=>void}

export function Queue({board,load}:Props){
  const {tr,time,zone,zh,operate,config,snap,edit,label,busy}=useDesk()
  const [profile,filter]=useState("")
  const [term,search]=useState("")
  const [flag,show]=useState("")
  const [tool,selectTool]=useState("")
  const [language,setLang]=useState(zh?"zh-HK":"en")

  async function populate(files?:File[]){
    if(files&&(files.length>20||files.reduce((n,f)=>n+f.size,0)>4_000_000))throw Error(tr("Choose up to 20 files under 4 MB combined.","最多 20 個檔案，合計須少於 4 MB。"))
    const samples=files?[]:Object.keys(config.samples)
    const documents=files?
      await Promise.all(files.map(async f=>new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer()))):
      await Promise.all(samples.map(async key=>(await get("examples/"+key)).document))
    const result=await call("/workflow/queue",{documents})
    load({...result,documents,samples})
    filter("");search("");show("");selectTool("")
  }
  async function open(index:number){
    const next:State=await call("/workflow/open",{document:board!.documents[index]})
    // The same preview and replacement confirmation as single-file intake.
    return {next,sample:board!.samples[index]}
  }
  function inspect(index:number){
    if(!board||busy)return
    operate(async()=>{const prepared=await open(index);edit("intake",{prepared})})
  }
  function report(kind:string){
    if(!board)return
    operate(async()=>{
      const res=await request("/workflow/queue/reports/"+kind,{documents:board.documents,options:{language,zone,masked:true}})
      download(await res.blob(),`SOC-queue-${language}-masked.${kind}`)
    })
  }

  const rows=board?.rows.filter(r=>
    (!tool||(tool==="hold"?r.mail_hold:tool==="stale"?r.stale_analyses:r.analyses.includes(tool)))&&
    (!profile||r.profiles.includes(profile))&&(!flag||(flag==="failed"?r.failed:flag==="overdue"?r.overdue:flag==="omitted"?r.omitted:r.status===flag))&&
    [r.case_id,r.owner||""].some(text=>text.toLowerCase().includes(term.toLowerCase())))??[]
  const m=board?.metrics
  return <>
    <section className="surface">
      <Heading title={tr("Saved case queue","已儲存個案佇列")} meta={tr("Choose up to 20 workflow snapshots from one tenant. Each case ID must be unique.","選取同一租戶最多 20 個調查快照，個案編號不可重複。")}>
        <button data-queue-samples disabled={busy} onClick={()=>operate(()=>populate())}>{tr("Load examples","載入範例")}</button>
        {board&&<button disabled={busy} onClick={()=>load()}>{tr("Clear queue","清除佇列")}</button>}
      </Heading>
      <div className="inset">
        <label>{tr("Replace the queue from disk · combined request under 4 MB","從本機載入並取代佇列 · 整個請求上限為 4 MB")}
          <input type="file" multiple aria-label="Queue files" accept=".json" disabled={busy} onChange={e=>{
            const files=Array.from(e.target.files??[])
            e.target.value=""
            if(files.length)operate(()=>populate(files))
          }}/></label>
        <p>{tr("The queue reads saved versions only. Reload files to include edits. Opening a row requires confirmation.","佇列只分析已選的版本。修改個案後，請重新載入檔案。開啟個案前須確認。")}</p>
      </div>
    </section>
    {board&&m&&<>
      <div className="figures">
        <Stat name={tr("Cases in queue","佇列個案")} value={m.cases} tail={board.tenant}/>
        <Stat name={tr("Cases with overdue work","有逾期工作的個案")} value={m.overdue_cases} flag={m.overdue_cases?"risk":""}/>
        <Stat name={tr("Cases with failed checks","有未通過檢查的個案")} value={m.failed_cases} flag={m.failed_cases?"warn":""}/>
        <Stat name={tr("Checks to transfer","待交接檢查")} value={m.unassigned_checks}/>
      </div>
      <section className="surface">
        <Heading title={tr("Review order","覆核次序")+" · "+rows.length+" / "+m.cases} meta={tr("Overdue and omitted work first. Each file uses its own cutoff.","先跟進逾期和漏記事項。每個檔案使用本身的截止時間。")}/>
        <div className="inline-info filters">
          <input type="search" value={term} onChange={e=>search(e.target.value)} aria-label="Filter cases" placeholder={tr("Find case or owner","搜尋個案或負責人")}/>
          <select aria-label="Filter SIEM" value={profile} onChange={e=>filter(e.target.value)}>
            <option value="">{tr("All profiles","所有格式")}</option>
            {Object.keys(board.profiles).map(k=><option value={k} key={k}>{config.profiles[k][0]} · {board.profiles[k]}</option>)}
          </select>
          <select aria-label="Filter status" value={flag} onChange={e=>show(e.target.value)}>
            <option value="">{tr("All states","所有狀態")}</option>
            <option value="failed">{tr("Has failed checks","有未通過檢查")}</option>
            {Object.keys(config.reasons).map(k=><option key={k} value={k}>{label(config.reasons[k])}</option>)}
          </select>
          <select aria-label="Filter analysis" value={tool} onChange={e=>selectTool(e.target.value)}>
            <option value="">{tr("All analyses","所有分析")}</option>
            <option value="hold">{tr("Mail proof required","需核實郵件")}</option>
            <option value="stale">{tr("Rebuild analyses","需重建分析")}</option>
            {Object.keys(config.studies).map(k=><option key={k}>{k}</option>)}
          </select>
        </div>
        <Table caption="Case queue" labels={[tr("File / case","檔案 / 個案"),tr("Profiles","格式"),tr("Review first","優先跟進"),tr("Owner","負責人"),tr("Open / overdue","待辦 / 逾期"),tr("Cutoff","截止時間")+" "+zone,tr("Action","操作")]}>
          {rows.map(row=><tr key={row.index} data-queue-row={row.case_id} className={row.revision===snap.revision?"active-row":""}>
            <td><b>{row.case_id}</b><small>F{String(row.index+1).padStart(2,"0")} · {row.severity}</small></td>
            <td>{row.profiles.map((k:string)=>config.profiles[k][0]).join(" / ")}<small>{tr("Tools","工具")} · {3+row.analyses.length} / 8</small></td>
            <td><Tag mood={row.overdue?"risk":stateMood(row.status)}>{label(config.reasons[row.reason])}</Tag><small>{tr("Failed","未通過")} · {row.failed}</small>{row.mail_hold&&<small className="warn">{tr("Verify mail","核實郵件")}</small>}</td>
            <td>{row.owner||"—"}</td>
            <td>{row.open} / {row.overdue}</td>
            <td className="mono">{time(row.cutoff)}</td>
            <td><button data-inspect={row.index} disabled={busy} onClick={()=>inspect(row.index)}>{tr("Inspect","檢視")}<Icon id="right"/></button></td>
          </tr>)}
        </Table>
        {!rows.length&&<p className="empty">{tr("No cases match the current filters.","沒有符合條件的個案。")}</p>}
        <div className="inline-info">{tr("Cutoff range","截止時間範圍")} · {time(board.first)} – {time(board.last)} {zone}</div>
      </section>
      <section className="surface">
        <Heading title={tr("Masked report for the full queue","全佇列遮蔽報告")} meta={tr("Filters affect the table only. File aliases follow selection order.","篩選只影響表格。檔案代號按選取次序編排。")}>
          <select aria-label="Queue report language" value={language} onChange={e=>setLang(e.target.value)}><option value="en">English</option><option value="zh-HK">繁體中文</option></select>
          {["html","pdf"].map(kind=><button data-queue-report={kind} key={kind} disabled={busy} onClick={()=>report(kind)}><Icon id="save"/>{kind.toUpperCase()}</button>)}
        </Heading>
      </section>
    </>}
  </>
}
