import {useState} from "react"
import type {Data,Translate} from "./client"
import {type Mode,useDesk} from "./DeskShared"
import {PacketFiles} from "./StudyFields"

export function Field({name,text,value,type="text",hint,optional=false,min=0,max}:{name:string,text:string,value?:string|number,type?:string,hint?:string,optional?:boolean,min?:number,max?:number}){
  return <label>{text}<input type={type} name={name} autoComplete="off" required={!optional} defaultValue={value} placeholder={hint}
    min={type==="number"?min:undefined} max={type==="number"?(max??Number.MAX_SAFE_INTEGER):undefined}/></label>
}
export function Confirm({text}:{text:string}){
  return <label className="check"><input type="checkbox" required name="confirmed"/>{text}</label>
}
export function Iso({name,text,value}:{name:string,text:string,value?:string}){
  return <Field name={name} text={text} value={value} hint="YYYY-MM-DDThh:mm:ssZ"/>
}
function FileInput({name,text,optional=false}:{name:string,text:string,optional?:boolean}){
  return <label>{text}<input type="file" name={name} accept={optional?".csv,.json,.jsonl,.ndjson,.txt":".json"} required={!optional}/></label>
}
export function TransferFields({evidence=false,newRule=false}:{evidence?:boolean,newRule?:boolean}){
  const {v,tr,config,rule}=useDesk()
  const current=v.rules[rule]
  const [profile,setProfile]=useState<string>(newRule||evidence?"generic":current.profile)
  const [source,setSource]=useState<string>(v.coverage[0].source)
  const fields=(evidence?["id","time","action"]:["id","time","available","ingested"])
  const actions=config.vocabulary[source]||v.claims.filter((c:Data)=>c.source===source).map((c:Data)=>c.action)
  return <>
    <div className="fields">
      <label>{tr("SIEM profile","SIEM 格式")}<select aria-label="SIEM profile" name="profile" value={profile} onChange={e=>setProfile(e.target.value)}>
       {Object.entries(config.profiles).map(([key,item])=><option value={key} key={key}>{(item as string[])[0]}</option>)}</select></label>
      {evidence?<label>{tr("Review source","覆核來源")}<select name="source" value={source} onChange={e=>setSource(e.target.value)}>
        {v.coverage.map((s:Data)=><option key={s.source}>{s.source}</option>)}</select></label>:
        <Field name="source" text={tr("Source name","來源名稱")} value={newRule?undefined:current.source}/>}
    </div>
    <FileInput name="rawfile" text={tr("Export file · JSON, JSONL or CSV","匯出檔案 · JSON、JSONL 或 CSV")} optional/>
    <label>{tr("Or paste records","或貼上記錄")}<textarea rows={4} spellCheck={false} name="raw" placeholder={evidence?"id,time,action":"id,time,available,outcome"}/></label>
    <details key={profile} open={profile==="custom"}>
      <summary>{tr("Column mapping and nested records","欄位對應及巢狀資料")} · {config.profiles[profile][1]}</summary>
      <p>{tr("Use the export column names. Blank fields use profile defaults. Keep each clock separate.","輸入匯出檔的欄位名稱。留空使用預設值，請分開事件、接收及可見時間。")}</p>
      <div className="fields">
        {fields.map(k=><Field key={k} name={"map."+k} text={k} optional={profile!=="custom"||k!=="time"}
          hint={k==="time"?config.profiles[profile][1]:k==="ingested"?tr("Profile default","格式預設值"):k}/>)}
        <Field name="path" text={tr("Records path","記錄路徑")} hint="payload.items" optional/>
        {profile==="sentinel"&&<Field name="table" text={tr("Table name","資料表名")} optional/>}
      </div>
      {!evidence&&!newRule&&<label>{tr("Rule fields · one mapping per line","規則欄位 · 每行一組對應")}<textarea name="extra" rows={2} placeholder="outcome=Result"/></label>}
    </details>
    {evidence?<><label>{tr("Action mapping · one per line","動作對應 · 每行一組")}<textarea name="actions" rows={2} placeholder={"vendor_value="+(actions[0]||"action")}/></label>
      <small>{tr("Accepted actions","可用動作")} · {actions.join(", ")}</small>
      <div className="fields">
        <Field name="id" text={tr("Receipt ID","證據編號")}/>
        <label>{tr("Query status","查詢狀態")}<select name="status" defaultValue="partial">{["partial","complete","truncated","failed","unavailable"].map(x=><option key={x}>{x}</option>)}</select></label>
        <Iso name="start" text={tr("Coverage start","覆蓋開始")} value={v.start}/>
        <Iso name="end" text={tr("Coverage end","覆蓋結束")} value={v.end}/>
        <Iso name="received" text={tr("Received at","收到時間")}/>
        <Iso name="cutoff" text={tr("New review cutoff","新覆核截止時間")} value={v.as_of}/>
      </div>
      <p>{tr("Use a cutoff at or after receipt. Only complete exports cover time gaps.","截止時間須在收件時或之後。只有完整匯出才可填補覆蓋缺口。")}</p>
    </>:<label className="check"><input name="complete" type="checkbox"/>{tr("I verified full coverage for the replay window.","我已核實匯出資料完整覆蓋重播時段。")}</label>}
  </>
}

function NewRule(){
  const {tr}=useDesk()
  return <>
    <div className="fields">
      <Field name="case_id" text={tr("Case ID","個案編號")}/>
      <Field name="rule_id" text={tr("Rule ID","規則編號")}/>
      <Field name="field" text={tr("Field to match","條件欄位")} hint="outcome"/>
      <Field name="value" text={tr("Exact value","完全相符的值")} hint="success"/>
      <Field name="threshold" text={tr("Count threshold","數目門檻")} type="number" min={1} value={1}/>
      <Field name="lookback" text={tr("Lookback (min)","回溯（分鐘）")} type="number" min={1} max={10080} value={5}/>
    </div>
    <TransferFields newRule/>
    <FileInput name="runfile" text={tr("Execution history file","執行紀錄檔案")} optional/>
    <label>{tr("Or paste run history","或貼上執行紀錄")}<textarea name="runs" rows={3} placeholder="at,end,status,alerts,ticket" spellCheck={false}/></label>
    <small>{tr("CSV or JSON. Use offset timestamps for at and end. Status accepts ok, failed, suppressed or unknown. Leave unknown alert or ticket fields empty.","支援 CSV 或 JSON。at 和 end 須包含時區，status 可用 ok、failed、suppressed 或 unknown。未知警報或工單欄位請留空。")}</small>
  </>
}
export function Intake({initial}:{initial?:string}){
  const {tr,config,scenario}=useDesk()
  const [kind,setKind]=useState(initial||"open")
  const [policy,setPolicy]=useState("suspicious-login")
  const choices:Record<string,string>={
    open:tr("Resume a workflow snapshot","繼續已儲存的調查"),
    start:tr("Combine three stages and optional analyses","整合三個階段及可選的專項分析"),
    begin:tr("Start from a MissedSignal case","由 MissedSignal 個案開始"),
    raw:tr("Start from a SIEM export","由 SIEM 匯出開始"),
    sample:tr("Try a synthetic case","試用合成個案")
  }
  return <>
    <label>{tr("Input type","輸入類型")}<select name="kind" value={kind} onChange={e=>setKind(e.target.value)}>
      {Object.keys(choices).map(k=><option value={k} key={k}>{choices[k]}</option>)}</select></label>
    <div key={kind} className="stack">
      {kind==="sample"?<label>{tr("Exercise","演練")}<select name="sample" defaultValue={scenario}>{Object.entries(config.samples).map(([key,value])=><option key={key} value={key}>{(value as string[]).join(" / ")}</option>)}</select></label>
       :kind==="open"?<FileInput name="document" text="soc-workflow/v1 · v2 · JSON"/>:<>
        <div className="fields"><Field name="tenant" text={tr("Tenant","租戶")}/><Field name="subject" text={tr("Subject","調查對象")}/></div>
        {kind==="raw"?<NewRule/>:<FileInput name="detection" text="MissedSignal · JSON"/>}
        {kind==="start"?<>
          <FileInput name="review" text="ClosureLens · JSON"/><FileInput name="shift" text="ShiftTrace · JSON"/>
          <PacketFiles optional/>
          <p>{tr("Use scoped stage packets or original case inputs. Findings files cannot replace the underlying cases.","可用已核對範圍的階段檔案或原生個案輸入。分析結果檔不能取代個案檔。")}</p>
        </>:<>
          <h3>{tr("Investigation scope","調查範圍")}</h3>
          <div className="fields">
            <Field name="investigator" text={tr("Investigator","調查員")}/>
            <Field name="owner" text={tr("Shift owner","當值負責人")}/>
            <label>{tr("Severity","嚴重程度")}<select name="severity" required defaultValue=""><option value="" disabled>—</option>{["low","medium","high","critical"].map(k=><option key={k}>{k}</option>)}</select></label>
            <label>{tr("Review policy","覆核政策")}<select name="policy" value={policy} onChange={e=>setPolicy(e.target.value)}>{Object.keys(config.policies).map(k=><option key={k}>{k}</option>)}</select></label>
            <Iso name="start" text={tr("Start (inclusive)","開始（包括）")}/><Iso name="end" text={tr("End (exclusive)","結束（不包括）")}/>
            <Iso name="reviewed" text={tr("Reviewed at","覆核時間")}/><Iso name="as_of" text={tr("Evidence cutoff","證據截止時間")}/>
          </div>
          <h3>{tr("Analyst-stated counts","分析員申報數目")}</h3>
          <small>{tr("These claims need independent evidence. The cutoff must cover all executions.","這些陳述需要獨立證據。截止時間必須涵蓋所有執行。")}</small>
          <div className="fields" key={policy}>{Object.entries(config.policies[policy]).map(([source,action])=>
            <Field key={source} name={"count."+source} text={source+" / "+action} type="number"/>)}</div>
        </>}
        <Confirm text={tr("I verified the same case, tenant and subject across the inputs.","我已核實所有輸入屬於同一個案、租戶及調查對象。")}/>
       </>}
    </div>
    <small>{tr("Use UTF-8. Combined request limit 4 MB. This replaces the active file only after confirmation.","請用 UTF-8。整個請求上限為 4 MB，確認後才會取代現有檔案。")}</small>
  </>
}

export function readForm(form:FormData,tr:Translate){
  const value=(key:string)=>String(form.get(key)??"")
  const fields=(...keys:string[])=>Object.fromEntries(keys.map(k=>[k,value(k)]))
  const num=(k:string)=>{
    const n=Number(value(k))
    if(!value(k)||!Number.isSafeInteger(n))throw Error(tr("Use a whole number.","請輸入整數。"))
    return n
  }
  async function raw(name:string,alt?:string){
    const f=form.get(name),hasFile=f instanceof File&&!!f.name
    const paste=alt?value(alt):""
    if(hasFile&&paste.trim())throw Error(tr("Select a file or paste data, one at a time.","請選擇檔案或貼上資料，兩者只可選一。"))
    if(!hasFile&&!paste.trim())throw Error(tr("Choose a non-empty file or paste the records.","請選取有內容的檔案或貼上記錄。"))
    if(!hasFile)return paste
    if(f.size>4_000_000)throw Error(tr("File exceeds 4 MB.","檔案大於 4 MB。"))
    return new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer())
  }
  function pairs(s:string,seed:[string,string][]=[]){
    const entries=new Map(seed)
    for(const line of s.split(/\r?\n/)){
      if(!line.trim())continue
      const i=line.indexOf("="),key=line.slice(0,i).trim(),val=line.slice(i+1).trim()
      if(i<1||!key||!val||entries.has(key))throw Error(tr("Use unique name=column pairs.","每行填寫一組名稱=欄位，不可重複。"))
      entries.set(key,val)
    }
    return Object.fromEntries(entries)
  }
  async function upload(){
    const mapping=pairs(value("extra"),Array.from(form.keys()).filter(k=>k.startsWith("map.")&&value(k).trim()).map(k=>[k.slice(4),value(k).trim()]))
    return {profile:value("profile"),data:await raw("rawfile","raw"),mapping,path:value("path")||null,table:value("table")||null}
  }
  const confirmed=form.has("confirmed"),complete=form.has("complete")
  async function studyFiles(){
    const files=form.getAll("studies").filter((v):v is File=>v instanceof File&&v.name!=="")
    if(files.length>5||files.reduce((n,f)=>n+f.size,0)>4000000)throw Error(tr("Select at most five files, under 4 MB combined.","最多選擇五份檔案，總數須少於 4 MB。"))
    return Promise.all(files.map(async f=>new TextDecoder("utf-8",{fatal:true}).decode(await f.arrayBuffer())))
  }
  async function requestData(mode:Mode,rule:number,target:Data){
    const kind=value("kind")
    if(mode==="intake"){
      if(kind==="sample")return {path:"examples/"+value("sample"),sample:value("sample")}
      if(kind==="open")return {path:"open",data:{document:await raw("document")}}
      let detection:string
      if(kind==="raw"){
        const u=await upload()
        detection=JSON.stringify({...fields("case_id","rule_id","source"),rows:u.data,profile:u.profile,mapping:u.mapping,
          records_path:u.path,table_name:u.table,complete,match:{[value("field")]:value("value")},runs:await raw("runfile","runs"),
          threshold:num("threshold"),lookback:num("lookback")})
      }else detection=await raw("detection")
      const scope={...fields("tenant","subject"),confirmed,detection}
      if(kind==="start")return {path:"start",data:{...scope,review:await raw("review"),shift:await raw("shift"),studies:await studyFiles()}}
      const counts=Object.fromEntries(Array.from(form.keys()).filter(k=>k.startsWith("count.")).map(k=>[k.slice(6),num(k)]))
      return {path:"begin",data:{...scope,...fields("policy","investigator","owner","severity","start","end","reviewed","as_of"),counts}}
    }
    let delta:Data
    switch(mode){
      case "events":delta={...(await upload()),rule,source:value("source"),confirmed,complete};break
      case "evidence":delta={confirmed,cutoff:value("cutoff"),upload:{...(await upload()),target:"evidence",
          settings:{...fields("id","source","start","end","received","status"),actions:pairs(value("actions"))}}};break
      case "trial":delta={rule,minutes:num("minutes")};break
      case "claim":delta={...(target.id?{id:target.id}:{id:value("id"),source:target.source,action:target.action}),refs:form.getAll("refs"),count:num("count")};break
      case "reviewer":delta=fields("investigator");break
      case "decision":delta=fields("action","reviewer","reason");break
      case "handover":delta={...fields("shift_id","at","owner","note"),due:value("due")||null,extra_task:value("extra_task")||null,confirmed,studies:form.getAll("follow")};break
      case "attach":delta={confirmed,documents:await studyFiles(),native:value("native")||null,investigation_id:value("investigation_id")};break
      case "import_rows":delta={confirmed,tool:target.tool,upload:{...(await upload()),target:value("tableKey")}};break
      case "capacity":delta={confirmed,severity:value("severity"),l1:num("l1"),l2:num("l2"),minutes:num("minutes"),l2_minutes:num("l2_minutes"),horizon:num("horizon"),sla:num("sla")};break
      case "practice":delta={confirmed,cue:value("cue")};break
      case "respond":delta={confirmed,answer:{...fields("choice","reason"),confidence:num("confidence"),cites:form.getAll("cites")}};break
      case "plan":{
        const tool=target.tool
        if(tool==="SightImpact")delta={confirmed,update:{tool,source:value("source"),days:num("days"),sample:num("sample")}}
        else if(tool==="QueueTwin")delta={confirmed,update:{tool,shift:value("shift"),l1:num("l1"),l2:num("l2")}}
        else delta={confirmed,update:{tool,review_days:num("review_days"),destination:value("domain")?
          {kind:"domain",value:value("domain"),...fields("issued","expires","confidence")}:null}}
        break
      }
      case "acknowledge":delta=fields("owner");break
      case "resolve":delta={...fields("shift_id","at","owner","reason","proof_id","source","event","received"),items:form.getAll("items")};break
      case "clock":delta={at:value("at"),include_review:form.has("include_review")};break
      case "close":delta={...fields("shift_id","at","owner","reason"),confirmed};break
    }
    return {path:"preview",data:{kind:mode,...delta}}
  }
  return requestData
}
