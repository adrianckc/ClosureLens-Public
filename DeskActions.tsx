import {useState} from "react"
import {type Data} from "./client"
import {Tag,useDesk,type Mode} from "./DeskShared"
import {Confirm,Field,Intake,Iso,TransferFields} from "./DeskIntake"
import {StudyFields} from "./StudyFields"

function DecisionFields(){
  const {v,tr}=useDesk()
  const [action,setAction]=useState("")
  const blocked=!v.can_approve
  return <>
    <p>{tr("An approval requires all checks, a shift without holds and a different named reviewer. The recorded time is the local server's UTC time at preview.","批准須通過全部檢查、沒有交更障礙，並由另一位具名覆核員處理。以本機伺服器預覽時的 UTC 時間作紀錄。")}</p>
    <p>{tr("Investigator","調查員")} · <b>{v.investigator||"—"}</b>　 {tr("Failed checks","未通過檢查")} · {v.failed.length}</p>
    <label>{tr("Decision","決定")}<select name="action" required value={action} onChange={e=>setAction(e.target.value)}>
      <option value="" disabled>{tr("Choose a decision","選擇決定")}</option>
      <option value="return">{tr("Return to investigator","退回調查員")}</option>
      <option value="escalate">{tr("Escalate for investigation","升級調查")}</option>
      <option value="approve" disabled={blocked}>{tr("Approve local closure","批准本機結案")}</option>
    </select></label>
    {blocked&&<small className="warn">{tr("Review all receipts, checks, the shift and the investigator before approval.","批准前請核對所有收件、檢查、交更狀態和調查員。")}</small>}
    <Field name="reviewer" text={tr("Reviewer name","覆核員姓名")}/>
    <label>{tr("Rationale","理據")}<textarea name="reason" required maxLength={600} rows={4}/></label>
    {action==="approve"&&<Confirm text={tr("I checked replay limitations, independent evidence and shift history.","我已核對重播限制、獨立證據及交更紀錄。")}/>}
  </>
}

function ShiftFields({mode,target}:{mode:Mode,target:Data}){
  const {v,tr,label,config,time,zone}=useDesk()
  const transfer=mode==="handover",close=mode==="close"
  const next="S"+(v.shifts.length+1)
  const nextId=v.shifts.some((s:Data)=>s.id===next)?"":next
  const min=new Date(Math.max(Date.parse(v.shift_as_of),Date.parse(v.shifts.at(-1).time),Date.parse(v.decisions.at(-1)?.at||v.shift_as_of)))
  const [task,setTask]=useState("")
  const available=Object.values<Data>(v.studies).filter(s=>s.work==="available"&&!s.stale)
  const [linked,select]=useState<string[]>(available.some(s=>s.tool===target.tool)?[target.tool]:[])
  return <>
    <p>{tr("Latest checkpoint","最新紀錄")} · {time(min.toISOString())} {zone}</p>
    {transfer&&<>
      <p>{tr("Carry forward every open item, including omitted tasks, with original references and deadlines.","帶入所有未完成工作，包括漏記項目，保留原有引證和期限。")}</p>
      <div className="actions">{v.pending.map((g:string)=><Tag key={g} mood="warn">{label(config.gates[g])}</Tag>)}
        {!!v.tasks.length&&<Tag>{v.tasks.length} {tr("carried forward","項承接工作")}</Tag>}</div>
      {!!available.length&&<>
        <h3>{tr("Analysis follow-ups","專項分析跟進")}</h3>
        <small>{tr("Only selected analyses create tasks. Their source version remains linked to the work.","只會為已選取的分析新增工作，並記錄對應的來源版本。")}</small>
        {available.map(s=><label className="check" key={s.tool}>
          <input type="checkbox" name="follow" value={s.tool} checked={linked.includes(s.tool)} onChange={e=>select(e.target.checked?[...linked,s.tool]:linked.filter(x=>x!==s.tool))}/>
          <span><b>{s.tool}</b> · {s.case_id}
            {s.tool==="ExposureLedger"&&v.mail_hold&&<small className="warn">{tr("Needs proof before approval","批准前需要證明")}</small>}</span>
        </label>)}
      </>}
      <label>{tr("Additional task (optional)","額外工作（可選）")}<input name="extra_task" value={task} maxLength={1000} onChange={e=>setTask(e.target.value)}/></label>
      {!!(task||v.pending.length||linked.length)&&<Iso name="due" text={tr("Deadline for new work","新工作期限")}/>}
      {!v.pending.length&&!v.tasks.length&&!task&&!linked.length&&<small className="warn">{tr("No work to pass on. Specify an additional task.","未有可交接工作，請列明額外跟進事項。")}</small>}
    </>}
    {close&&<p>{tr("The final shift will reference this specific approval. The external SIEM and ticket remain unchanged.","結案更次會引用本次批准，外部 SIEM 和工單維持不變。")} <b>{v.decisions.at(-1)?.reviewer}</b></p>}
    <div className="fields">
      <Field name="shift_id" text={tr("New shift ID","新更次編號")} value={nextId}/>
      <Iso name="at" text={tr("New shift time","新更次時間")}/>
    </div>
    <Field name="owner" text={transfer?tr("Receiving owner","接更人"):tr("Type current owner to confirm","輸入現任負責人姓名確認")} hint={transfer?"":v.owner}/>
    {mode==="resolve"&&<>
      <h3>{tr("Work supported by this proof","此證據支持的工作")}</h3>
      {v.tasks.map((item:Data)=>{
        const locked=item.kind==="review"&&v.failed.some((key:string)=>item.detail==="ClosureLens / "+key)
        return <label className="check" key={item.id}><input type="checkbox" name="items" value={item.id} disabled={locked}/>
          {item.detail} {locked&&tr("· Check still failing","· 檢查仍未通過")}</label>})}
      <div className="fields">
        <Field name="proof_id" text={tr("Proof ID","證據編號")}/><Field name="source" text={tr("Proof source","證據來源")}/>
        <Iso name="event" text={tr("Event time","事件時間")}/><Iso name="received" text={tr("Proof received","收到證據時間")}/>
      </div>
    </>}
    <label>{transfer?tr("Handover note","交更備註"):tr("Rationale","理據")}<textarea required name={transfer?"note":"reason"} rows={3} maxLength={1000}/></label>
    {(transfer||close)&&<Confirm text={transfer?tr("I verified the case, tenant, subject and intended recipient.","我已核實個案、租戶、調查對象及接更人。"):tr("I checked the approval and authorize closure of this local file.","我已核實批准紀錄，並確認在本機結案。")}/>}
  </>
}

export function ActionFields({mode,target}:{mode:Mode,target:Data}){
  const {v,tr,rule}=useDesk()
  const info=v.rules[rule]
  switch(mode){
    case "intake":return <Intake initial={target.initial}/>
    case "trial":return <>
      <p>{info.name} · {tr("Current lookback","原回溯時間")} {info.lookback} min</p>
      <Field name="minutes" text={tr("Trial lookback (minutes)","試算回溯時間（分鐘）")} type="number" min={1} max={10080} hint={String(info.comparison[1]?.minutes??"")}/>
      <small>{tr("Changing replay inputs triggers a reassessment of any recorded decision.","更改重播輸入會令現有覆核決定需要重新評估。")}</small>
    </>
    case "events":case "evidence":return <>
      {mode==="events"&&<p>{info.name} · {tr("Replaces the rows and field mapping for this rule. Its predicate and execution history stay the same. Use explicit visibility clocks.","只取代此規則的資料列和欄位對應，保留條件及執行紀錄。須提供明確的可見時間。")}</p>}
      <TransferFields evidence={mode==="evidence"}/>
      <Confirm text={tr("I verified the tenant, subject, source and time window.","我已核實租戶、調查對象、來源及時段。")}/>
    </>
    case "claim":return <>
      <p>{target.id} · {target.source} / {target.action}</p>
      {!target.id&&<Field name="id" text={tr("New claim ID","新陳述編號")}/>}
      <Field name="count" type="number" value={target.expected} text={tr("Stated count","申報數目")}/>
      <h3>{tr("Evidence to cite","引用證據")}</h3>
      {v.evidence.filter((e:Data)=>e.included&&e.source===target.source).map((e:Data)=>
        <label className="check" key={e.id}><input type="checkbox" name="refs" value={e.id} defaultChecked={target.refs?.includes(e.id)}/>
          {e.id} · {e.status} · {e.events} {tr("events","個事件")}</label>)}
      <p>{tr("A corrected count does not clear a policy event. Cite complete coverage and the supporting event records.","更正數目後仍須跟進政策指定事件。請引用完整時段和相關事件證據。")}</p>
    </>
    case "reviewer":return <Field name="investigator" value={v.investigator} text={tr("Investigator name","調查員姓名")}/>
    case "decision":return <DecisionFields/>
    case "handover":case "resolve":case "close":return <ShiftFields mode={mode} target={target}/>
    case "attach":case "import_rows":case "capacity":case "practice":case "plan":case "respond":
      return <StudyFields mode={mode} target={target}/>
    case "acknowledge":return <>
      <p>{v.shift_id} · {v.owner} · {v.tasks.length} {tr("open tasks","項未完成工作")}</p>
      <p>{v.shifts.at(-1).note}</p>
      <Field name="owner" text={tr("Type receiving owner to accept","輸入接更人姓名以確認")}/>
    </>
    case "clock":return <>
      <p>{tr("Evidence cutoff","證據截止時間")} · {v.as_of}<br/>{tr("Shift cutoff","交更截止時間")} · {v.shift_as_of}</p>
      <Iso name="at" text={tr("New cutoff","新截止時間")}/>
      <label className="check"><input type="checkbox" name="include_review" defaultChecked={!!target.review}/>
        {tr("Reassess evidence received by this time and advance the shift cutoff if needed.","按此時間重新覆核已收到的證據，並按需要推進交更截止時間。")}</label>
    </>
  }
}
