import {useState} from "react"
import type {Data} from "./client"
import {useDesk,type Mode} from "./DeskShared"
import {Confirm,Field,Iso} from "./DeskIntake"
import {choices} from "./StudyViews"

export function PacketFiles({optional=false}:{optional?:boolean}){
  const {tr}=useDesk()
  return <label>{tr("Analysis stage files","專項分析階段檔")} · 1–5 {optional&&tr("(optional)","（可選）")}
    <input type="file" name="studies" multiple accept=".json" required={!optional}/>
    <small>{tr("Use one scoped stage per tool. Select the original JSON downloads together.","每個工具只選一份已核對範圍的階段檔，請一併選取原始 JSON 下載檔。")}</small></label>
}

function AttachFields({target}:{target:Data}){
  const {tr,config,v}=useDesk()
  const [native,setNative]=useState(target.native?target.tool:"")
  return <>
    <p>{v.tenant} · <b>{v.case_id}</b> · {v.subject}</p>
    <label>{tr("Analysis input","專項分析輸入")}
      <select name="native" value={native} onChange={e=>setNative(e.target.value)}>
        <option value="">{tr("Scoped stage files","已核對範圍的階段檔")}</option>
        {Object.keys(config.studies).map(name=><option key={name} value={name}>{name} · {tr("native case","原生個案")}</option>)}
      </select>
    </label>
    <div className="stack" key={native}>
      {native?<><label>{native} · JSON<input type="file" name="studies" required accept=".json"/></label>
        <p>{tr("Native files do not establish parent scope. Check the original source and type this investigation ID to associate it.","原生檔案未有主個案範圍。請檢查原始資料，再輸入本調查的個案編號。")}</p>
        <Field name="investigation_id" text={tr("Investigation ID","主個案編號")}/>
      </>:<><PacketFiles/><input type="hidden" name="investigation_id" value={v.case_id}/></>}
      <p>{tr("Use the exact mailbox for ExposureLedger. Its assessment must be within the review cutoff. Save a snapshot before replacing a linked analysis. Open work keeps its original references.","ExposureLedger 郵箱須與調查對象完全相同，評估時間不可遲於覆核截止時間。取代分析前請儲存快照。未完成工作會保留原有參照。")}</p>
      <Confirm text={tr("I checked the parent case, tenant, subject and time scope for each file.","我已核實每份檔案的主個案、租戶、調查對象及時段。")}/>
    </div>
  </>
}

function ImportFields({tool}:{tool:string}){
  const {tr,config,v}=useDesk()
  const inputs=config.studies[tool]
  const [table,select]=useState(Object.keys(inputs)[0])
  const [profile,pick]=useState(v.studies[tool].profile)
  const spec=inputs[table]
  return <>
    <p>{tool} · {v.studies[tool].case_id}</p>
    <div className="fields">
      <label>{tr("Replace table","取代資料表")}
       <select name="tableKey" value={table} onChange={e=>select(e.target.value)}>
         {Object.keys(inputs).map(k=><option key={k}>{k}</option>)}
       </select>
      </label>
      <label>{tr("SIEM profile","SIEM 格式")}
        <select aria-label="SIEM profile" name="profile" value={profile} onChange={e=>pick(e.target.value)}>
          {Object.entries<Data>(config.profiles).map(([k,row])=><option key={k} value={k}>{row[0]}</option>)}
        </select>
      </label>
    </div>
    <div key={table+profile} className="stack">
      <p>{tr("Required fields","必要欄位")} · {Object.keys(spec.fields).filter(k=>!spec.optional?.includes(k)).join(", ")}</p>
      <label>{tr("Export file","匯出檔案")} · JSON / JSONL / CSV<input type="file" name="rawfile" accept=".json,.jsonl,.ndjson,.csv,.txt"/></label>
      <label>{tr("Or paste records","或貼上記錄")}<textarea name="raw" rows={4} spellCheck={false}/></label>
      <details open={profile==="custom"}>
        <summary>{tr("Map columns and nested rows","欄位對應及巢狀記錄")} · {config.profiles[profile][1]}</summary>
        <p>{tr("Use source column names. Empty mappings use the preset. Separate list values with |.","填寫來源欄位名。留空時會使用預設值。清單用 | 分隔。")}</p>
        <div className="fields">
          {Object.keys(spec.fields).map(k=><Field name={"map."+k} key={k} text={k} hint={k==="time"?config.profiles[profile][1]:k} optional={k!=="time"||profile!=="custom"}/>)}
          <Field name="path" text={tr("Records path","記錄路徑")} optional hint="payload.items"/>
          {profile==="sentinel"&&<Field name="table" text={tr("Table name","資料表名")} optional/>}
        </div>
      </details>
      <Confirm text={tr("I verified scope, completeness and clock meanings. Replace this entire table.","我已核實範圍、完整度及時間欄位含義，並同意取代整份資料表。")}/>
    </div>
  </>
}

function PlanFields({s}:{s:Data}){
  const {tr,v}=useDesk()
  const [shift,select]=useState(0)
  const [source,pick]=useState(Object.keys(s.levels||{})[0])
  const [domain,setDomain]=useState("")
  const domains:Data[]=v.studies.ExposureLedger?.domains||[]
  return <>
    <p><b>{s.tool}</b> · {s.case_id}</p>
    {s.tool==="SightImpact"?<>
      <label>{tr("Source","日誌來源")}
        <select name="source" value={source} onChange={e=>pick(e.target.value)}>{Object.keys(s.levels).map(k=><option value={k} key={k}>{k}</option>)}</select>
      </label>
      <div key={source} className="fields">
        <Field type="number" name="days" min={1} max={3650} value={s.levels[source].days} text={tr("Retention days","保留日數")}/>
        <Field type="number" name="sample" max={100} value={s.levels[source].sample} text={tr("Collection (%)","收集比例（%）")}/>
      </div>
    </>:s.tool==="QueueTwin"?<>
      <label>{tr("Shift","更次")}
        <select name="shift" value={s.rosters[shift].id} onChange={e=>select(e.target.selectedIndex)}>{s.rosters.map((r:Data)=><option key={r.id} value={r.id}>{r.id}</option>)}</select>
      </label>
      <div key={shift} className="fields">
        {["l1","l2"].map(k=><Field type="number" key={k} name={k} max={100} value={s.rosters[shift][k]} text={k.toUpperCase()+" "+tr("analysts","分析員")}/>)}
      </div>
    </>:<>
      <p>{tr("Current target","現行目標")} · {s.indicator.value}</p>
      <Field type="number" name="review_days" max={365} value={s.days} text={tr("Review days after the original cutoff","原截止時間後的覆核日數")}/>
      {domains.length>0&&<label>{tr("Target from confirmed mail deliveries","已確認送達郵件的目標網域")}
        <select name="domain" value={domain} onChange={e=>setDomain(e.target.value)}>
          <option value="">{tr("Keep current target","保留原有目標")}</option>
          {domains.map(x=><option key={x.domain} value={x.domain}>{x.domain} · {x.delivered}</option>)}
        </select>
      </label>}
      {domain&&<div className="stack" key={domain}>
        <p>{tr("Provide independent dates and confidence for this exact domain. No live lookup or blocking.","請就此網域獨立提供有效日期和信心水平。不會即時查詢或封鎖。")}</p>
        <Iso name="issued" text={tr("Issued","發出時間")}/><Iso name="expires" text={tr("Expires","失效時間")}/>
        <label>{tr("Confidence","信心水平")}<select name="confidence" required defaultValue=""><option disabled value="">—</option>
          {["low","medium","high"].map(k=><option key={k}>{k}</option>)}</select></label>
      </div>}
    </>}
    <Confirm text={tr("I checked the assumptions for this local simulation.","我已核對本機模擬的假設。")}/>
  </>
}

function RespondFields(){
  const {v,tr,zh,label}=useDesk()
  const s=v.studies.SecondLook
  return <>
    <h3>{s.phase==="blind"?tr("First choice","首次選擇"):tr("Second choice","第二次選擇")}</h3>
    {s.cue&&<p className="warn">{tr("Simulated cue","模擬提示")} · {s.cue[zh?"zh_hk":"en"]}</p>}
    <p>{tr("Select the observations you used.","請選擇你引用的觀察資料。")}</p>
    {s.evidence.map((row:Data)=><label className="check" key={row.id}>
      <input type="checkbox" name="cites" value={row.id}/>{row.id} · {row.source} · {zh&&row.zh_hk||row.observation}
    </label>)}
    <div className="fields">
      <label>{tr("Choice","選擇")}<select name="choice" required defaultValue=""><option value="" disabled>—</option>
        {Object.entries(choices).map(([key,pair])=><option value={key} key={key}>{label(pair)}</option>)}</select></label>
      <Field type="number" name="confidence" max={100} text={tr("Confidence (%)","信心（%）")}/>
    </div>
    <label>{tr("Reason and uncertainty","理由及未明之處")}<textarea name="reason" rows={3} maxLength={1000} required/></label>
    <Confirm text={tr("I made this practice choice on the fixed observations.","我已根據固定觀察資料作出演練選擇。")}/>
  </>
}

export function StudyFields({mode,target}:{mode:Mode,target:Data}){
  const {v,tr}=useDesk()
  if(mode==="attach")return <AttachFields target={target}/>
  if(mode==="plan")return <PlanFields s={v.studies[target.tool]}/>
  if(mode==="import_rows")return <ImportFields tool={target.tool}/>
  if(mode==="respond")return <RespondFields/>
  if(mode==="practice")return <>
    <p>{tr("Start a new SecondLook exercise from 1–100 unique in-window events received by the cutoff. Choose a cue family. Record the first response to reveal the simulated cue.","以截止時已收、在調查時段內的 1 至 100 個不重複事件建立演練。選擇提示類別並記錄首次決定，才會顯示模擬提示。")}</p>
    <label>{tr("Cue family","提示類別")}<select name="cue">
      {[["prior","Previous opinion","先前意見"],["authority","Authority","權威"],["automation","Automation","自動化"],["severity","Severity","嚴重性"],["fatigue","Workload","工作量"],["hypothesis","Initial hypothesis","初步假設"]].map(([k,en,hk])=><option key={k} value={k}>{tr(en,hk)}</option>)}
    </select></label>
    <Confirm text={tr("I checked receipt scope and saved any earlier practice I need. Replace the exercise.","我已核對證據範圍及保存所需的舊演練，確認取代演練。")}/>
  </>
  return <>
    <p>{tr("Use recorded alert totals at execution times. Check that runs do not count the same alerts twice. One shift starts at the first execution. Each alert uses the same estimates and severity.","使用各執行時間的警報記錄數。請核對執行之間沒有重複警報。模擬由首次執行開始，只有一更，全部警報使用相同假設及嚴重性。")}</p>
    <div className="fields">
     <Field type="number" name="l1" max={100} text={tr("L1 analysts","L1 分析員")}/>
     <Field type="number" name="l2" max={100} text={tr("L2 analysts","L2 分析員")}/>
     <Field type="number" name="minutes" min={1} max={1440} text={tr("L1 minutes per alert","每個警報 L1 分鐘")}/>
     <Field type="number" name="l2_minutes" max={1440} text={tr("L2 minutes (0 to skip)","L2 分鐘（0 略過）")}/>
     <Field type="number" name="sla" min={1} max={43200} text={tr("Completion SLA (min)","完成時限（分鐘）")}/>
     <Field type="number" name="horizon" min={1} max={43200} text={tr("Minutes after last run","末次執行後的分鐘數")}/>
    </div>
    <label>{tr("Severity","嚴重性")}<select name="severity" defaultValue={v.severity}>
      {["low","medium","high","critical"].map(k=><option key={k}>{k}</option>)}</select></label>
    <Confirm text={tr("I checked the recorded counts. Replace the current QueueTwin scenario.","我已核實記錄數目，確認取代現有 QueueTwin 情境。")}/>
  </>
}
