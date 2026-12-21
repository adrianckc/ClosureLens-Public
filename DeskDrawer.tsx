import {useEffect,useRef,useState,type FormEvent} from "react"
import {call,type Data} from "./client"
import {editTitle,Icon,Listing,payload,stateMood,Tag,useDesk,type Mode,type State} from "./DeskShared"
import {ActionFields} from "./DeskActions"
import {readForm} from "./DeskIntake"
import {shortResult} from "./DeskAnalyses"

export async function get(path:string){
  const result=await fetch("/workflow/"+path)
  if(!result.ok)throw Error("Cannot load workflow data · "+result.status)
  return result.json()
}

function Impact({after,mode}:{after:State,mode:Mode}){
  const {tr,v,label,config,time,rule,zone}=useDesk()
  const a=after.view,m=a.metrics,importing=mode==="intake"
  const before=v.metrics
  const difference=(name:string)=>importing?m[name]:before[name]+" → "+m[name]
  const shift=a.shifts.at(-1)
  const changed=Object.values<Data>(a.studies).filter(s=>importing||s.digest!==v.studies[s.tool]?.digest||s.origin!==v.studies[s.tool]?.origin||s.stale!==v.studies[s.tool]?.stale)
  return <div className="stack" role="status" data-testid="impact">
    <div><div className="overline">{tr("Preview only","只供預覽")}</div><h3>{a.case_id}　<Tag mood={stateMood(a.status)}>{label(config.states[a.status])}</Tag></h3>
    <p>{a.tenant} · {a.subject} · {a.policy}</p></div>
    {importing&&<p className="warn">{tr("Applying replaces the active in-memory case. Save the current snapshot first if you need it.","套用後會取代目前記憶體內的個案。如需保留現有個案，請先儲存快照。")}</p>}
    <Listing rows={[
      [tr("Rules / executions","規則 / 執行"),m.rules+" / "+m.runs],
      [tr("Late runs","遲到影響的執行"),difference("late_runs")],
      [tr("Linked events","配對事件"),difference("links")],
      [tr("Completeness","完整度"),difference("quality")],
      [tr("Failed checks","未通過檢查"),difference("failed")],
      [tr("Open work","未完成工作"),difference("open")],
      [tr("Overdue","逾期"),difference("overdue")],
      [tr("Decision","覆核決定"),a.decision.state],
    ]}/>
    {a.failed.length>0&&<div className="actions">{a.failed.map((k:string)=><Tag key={k} mood="warn">{label(config.gates[k])}</Tag>)}</div>}
    {changed.map(s=><div key={s.tool} className="preview-task" data-preview-study={s.tool}>
      <b>{s.tool}</b> · {s.case_id} · {s.profiles.map((k:string)=>config.profiles[k][0]).join(" / ")}
      <p>{shortResult(s,tr)}</p>
      {!importing&&v.studies[s.tool]&&<small>{tr("Current","現有")} · {shortResult(v.studies[s.tool],tr)}</small>}
      {s.stale&&<small className="warn">{tr("Source inputs have changed. Rebuild this analysis.","來源資料有變，請重建此分析。")}</small>}
    </div>)}
    {a.mail_hold&&<p className="warn">{tr("Approval requires a verified ExposureLedger follow-up.","批准前須核實 ExposureLedger 跟進事項。")}</p>}
    {mode==="trial"&&<p>{a.rules[rule].comparison.map((c:Data)=>c.minutes+"m · "+c.matches+" "+tr("matching runs","次命中")).join(" → ")}<br/>{a.rules[rule].validation}</p>}
    {mode==="events"&&<p>{a.rules[rule].name} · {a.rules[rule].events} {tr("rows","列")} · {a.rules[rule].warnings} {tr("warnings","項警告")} · {a.rules[rule].coverage?tr("Full","完整"):tr("Coverage unconfirmed","覆蓋未核實")}</p>}
    {mode==="evidence"&&<p>{a.evidence.at(-1).id} · {a.evidence.at(-1).events} {tr("events","個事件")} · {a.evidence.at(-1).status} · {time(a.evidence.at(-1).received)} {zone}</p>}
    {mode==="decision"&&<p>{a.decisions.at(-1).reviewer} · {time(a.decisions.at(-1).at)} {zone}<br/>{a.decisions.at(-1).reason}</p>}
    {["acknowledge","handover","resolve","close","clock"].includes(mode)&&<>
      <h3>{a.shift_id} · {a.owner||"—"}</h3>
      <p>{time(shift.time)} {zone} · {a.acknowledged?tr("Accepted","已接更"):tr("Awaiting acceptance","待確認接更")}</p>
      <p>{shift.note}</p>
      {a.tasks.map((x:Data)=><div key={x.id} className="preview-task">
        <b>{x.detail}</b><small>{time(x.due)} {zone} · {shift.opened.includes(x.id)?tr("New","新增"):tr("Existing","承接")}</small>
      </div>)}
      {shift.resolved.length>0&&<p>{tr("Resolved","已處理")} · {shift.resolved.join(", ")}</p>}
    </>}
    {a.status==="recheck"&&<p className="warn">{tr("A recorded decision needs reassessment.","已有覆核決定需要重新評估。")}</p>}
  </div>
}

type Props={mode:Mode,target:Data,dismiss:()=>void,apply:(s:State,sample?:string,resumed?:boolean)=>void}

export function Drawer({mode,target,dismiss,apply}:Props){
  const {tr,label,snap,rule}=useDesk()
  const modal=useRef<HTMLDialogElement>(null)
  const [error,setError]=useState("")
  const [busy,setBusy]=useState(false)
  const [preview,setPreview]=useState<{next:State,sample?:string,resumed?:boolean} | undefined>(target.prepared)
  const opening=mode==="intake"
  useEffect(()=>{
    const el=modal.current!
    el.showModal()
    return ()=>el.close()
  },[])
  useEffect(()=>{
    modal.current?.querySelector(".scroll")?.scrollTo({top:0})
    if(preview)modal.current?.querySelector<HTMLButtonElement>("[data-back]")?.focus()
  },[preview])
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    if(preview||busy)return
    const form=new FormData(e.currentTarget)
    setBusy(true);setError("")
    try{
      const query=await readForm(form,tr)(mode,rule,target)
      const next:State=query.sample?await get(query.path):await call("/workflow/"+query.path,opening?query.data:{...payload(snap),change:query.data})
      if(!opening&&snap.revision!==next.base)throw Error(tr("Reopen the latest version.","請重新開啟最新版本。"))
      setPreview({next,sample:query.sample,resumed:query.path==="open"})
    }catch(err){setError(String(err instanceof Error?err.message:err))}
    finally{setBusy(false)}
  }
  return <dialog ref={modal} aria-labelledby="modal-title" onCancel={e=>{e.preventDefault();if(!busy)dismiss()}}>
    <form autoComplete="off" onSubmit={submit}>
      <div className="dialog-head"><div><div className="overline">{preview?tr("Confirm changes","確認變更"):tr("Local workspace","本機工作區")}</div>
        <h2 id="modal-title">{editTitle(mode,label)}</h2></div>
        <button type="button" aria-label={tr("Dismiss","關閉")} disabled={busy} className="square" onClick={dismiss}><Icon id="close"/></button></div>
      <div className="scroll">
        <fieldset disabled={busy||!!preview} hidden={!!preview}>
          <div className="stack">
            {["events","evidence","handover","resolve","close","clock","intake"].includes(mode)&&<small>{tr("Supply ISO times with Z or an explicit offset, e.g. +08:00.","時間請用 ISO 格式，包含 Z 或時區偏移，例如 +08:00。")}</small>}
            <ActionFields mode={mode} target={target}/>
          </div>
        </fieldset>
        {preview&&<Impact after={preview.next} mode={mode}/>}
      </div>
      {error&&<div role="alert" className="notice error">{error}</div>}
      <div className="dialog-foot">
        <button type="button" disabled={busy} data-cancel onClick={dismiss}>{tr("Cancel","取消")}</button>
        {preview?<>{!target.prepared&&<button type="button" data-back onClick={()=>setPreview(undefined)}>{tr("Back","返回")}</button>}
          <button type="button" data-apply className="primary" onClick={()=>apply(preview.next,preview.sample,!!target.prepared||preview.resumed)}>{opening?tr("Open case","開啟個案"):tr("Apply changes","套用變更")}</button></>:
          <button type="submit" data-preview disabled={busy} className="primary">{busy?tr("Checking…","正在核實…"):tr("Preview","預覽")}<Icon id="arrow"/></button>}
      </div>
    </form>
  </dialog>
}
