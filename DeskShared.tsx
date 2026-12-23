import {createContext, useContext, type ReactNode} from "react"
import type {Data, Translate} from "./client"

export type Tab="overview"|"graph"|"detection"|"review"|"analyses"|"shift"|"reports"|"queue"
export type Mode="intake"|"trial"|"events"|"evidence"|"claim"|"reviewer"|"decision"|"handover"|"acknowledge"|"resolve"|"clock"|"close"|"attach"|"capacity"|"practice"|"respond"|"plan"|"import_rows"
export type State={view:Data,document:string,revision:string,history:[string,string][],base?:string}
export type Locale={zh:boolean,zone:string,tr:Translate,time:(s:string,fmt?:"short"|"day"|"time")=>string,label:(pair:string[])=>string}
export type Desk=Locale & {
  config:Data,snap:State,v:Data,tab:Tab,busy:boolean,scenario:string,
  rule:number,run:number,focus:string,
  choose:(index:number,run?:number)=>void,
  go:(tab:Tab,focus?:string)=>void,
  edit:(mode:Mode,target?:Data)=>void,
  operate:(fn:()=>Promise<void>)=>void
}
export const Workspace=createContext<Desk|null>(null)
export function useDesk(){
  const ctx=useContext(Workspace)
  if(!ctx) throw Error("Missing workflow")
  return ctx
}

const paths={
  mail:"M3 5h18v14H3zM3 6l9 7 9-7",
  database:"M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0",
  minus:"M5 12h14",
  maplist:"M4 5h2M4 12h2M4 19h2M10 5h10m-10 7h10m-10 7h10",
  search:"M4 10a6.5 6.5 0 1 0 13 0 6.5 6.5 0 1 0-13 0M15.5 15.5 21 21",
  graph:"M10 5a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M3 18a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M16 18a2.5 2.5 0 1 0 5 0 2.5 2.5 0 1 0-5 0M11 7 6.5 15.5M14 7l3.5 8.5M8 18h8",
  present:"M3 4h18v13H3zM12 17v4m-4 0h8M10 7.5l5 3-5 3z",
  play:"M7 4l13 8-13 8z",
  pause:"M8 5v14m8-14v14",
  reset:"M4 10a8.5 8.5 0 1 1 .8 6M4 4v6h6",
  expand:"M9 4H4v5m11-5h5v5M9 20H4v-5m11 5h5v-5",
  shrink:"M4 9h5V4m6 0v5h5M4 15h5v5m6 0v-5h5",
  notes:"M5 3h14v13l-5 5H5zM14 21v-5h5M9 8h6M9 12h4",
  external:"M10 5H4v15h15v-6M14 4h6v6m0-6L10 14",
  workflow:"M4 5h5v5H4zM15 14h5v5h-5zM15 5h5v5h-5zM6.5 10v4a2.5 2.5 0 0 0 2.5 2.5h6M9 7.5h6",
  overview:"M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z",
  detection:"M2 12h5l3-8 4 16 3-8h5",
  review:"M14 3H5v18h14V8l-5-5ZM14 3v5h5M8 14l2.5 2.5 5-5",
  analyses:"M16 16l5 5M18 10.5A7.5 7.5 0 1 1 3 10.5a7.5 7.5 0 0 1 15 0ZM7 12v-2m3.5 3V7m3.5 5V9",
  shift:"M3 7h17l-4-4m4 4-4 4M21 17H4l4 4m-4-4 4-4",
  reports:"M3 20h18M5 16V9m7 7V3m7 13v-5",
  queue:"M4 5h2v2H4zM4 11h2v2H4zM4 17h2v2H4zM10 6h10M10 12h10M10 18h10",
  open:"M3 17V5h7l2 3h9v3M3 19l3-8h16l-3 8z",
  save:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  arrow:"M4 12h16m-6-6 6 6-6 6",
  clock:"M21 12a9 9 0 1 0-18 0 9 9 0 0 0 18 0ZM12 7v5l3 2",
  link:"M10 13a5 5 0 0 0 7 .5l3-3a5 5 0 0 0-7-7l-1.6 1.6M14 11a5 5 0 0 0-7-.5l-3 3a5 5 0 0 0 7 7l1.6-1.6",
  close:"M6 6l12 12M18 6 6 18",
  check:"M4 12l5 5L20 6",
  plus:"M12 4v16M4 12h16",
  left:"M15 5l-7 7 7 7",
  right:"M9 5l7 7-7 7",
  shield:"M12 2 3 6v6q1 6 9 10 8-4 9-10V6zM8 12l3 3 5-6",
  alert:"M12 8v5m0 3v.1M12 3l10 18H2z",
  edit:"M3 21l5-1L21 7l-4-4L4 16zM14 6l4 4",
  person:"M16 7a4 4 0 1 0-8 0 4 4 0 0 0 8 0ZM4 21v-2q0-5 8-5t8 5v2",
}
export function Icon({id,size=17}:{id:keyof typeof paths,size?:number}){
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[id]}/></svg>
}

export function locale(zh:boolean,zone:string):Locale{
  function tr(en:string,hk:string){return zh?hk:en}
  function time(s:string,fmt?:"short"|"day"|"time"){
    const dt=new Date(s)
    if(!Number.isFinite(+dt))return "—"
    const stamp=new Date(+dt+(zone==="HKT"?28800000:0)).toISOString()
    if(fmt==="short")return stamp.slice(11,16)
    if(fmt==="time")return stamp.slice(11,19)
    if(fmt==="day")return stamp.slice(0,10)
    return stamp.slice(0,19).replace("T"," ")
  }
  return {zh,zone,tr,time,label:pair=>pair[zh?1:0]}
}

export function stateMood(status:string){
  if(["closed","approved"].includes(status))return "ok"
  if(["review","assigned"].includes(status))return "info"
  if(["escalated","recheck"].includes(status))return "risk"
  return "warn"
}
export function Tag({children,mood=""}:{children:ReactNode,mood?:string}){
  return <span className={"tag "+mood}>{children}</span>
}
export function Heading({title,meta,children}:{title:string,meta?:string,children?:ReactNode}){
  return <div className="heading"><div><h2>{title}</h2>{meta&&<p>{meta}</p>}</div>{children&&<div className="actions">{children}</div>}</div>
}
export function Table({labels,children,caption}:{labels:string[],children:ReactNode,caption:string}){
  return <div className="table-scroll" role="region" tabIndex={0} aria-label={caption}><table>
    <thead><tr>{labels.map((t,i)=><th key={i} scope="col">{t}</th>)}</tr></thead>
    <tbody>{children}</tbody>
  </table></div>
}

export const terms:Record<string,[string,string]>={
  graph:["Graph","關聯圖"],
  intake:["Import cases","匯入個案"],trial:["Test lookback","試算回溯時間"],events:["Replace event export","更換事件匯出資料"],
  evidence:["Add evidence","補交證據"],claim:["Edit claim","修訂陳述"],reviewer:["Assign investigator","指定調查員"],
  decision:["Record decision","記錄覆核決定"],handover:["Prepare handover","準備交更"],acknowledge:["Accept shift","確認接更"],
  resolve:["Resolve work","核實完成工作"],clock:["Advance cutoff","更新截止時間"],close:["Close local case","在本機結案"],
  overview:["Overview","總覽"],detection:["Detection","偵測"],review:["Review","覆核"],shift:["Handover","交更"],reports:["Reports","報告"],
  queue:["Queue","佇列"],
  analyses:["Analyses","專項分析"],attach:["Link files","連結檔案"],import_rows:["Import SIEM data","匯入 SIEM 資料"],
  capacity:["Model recorded alerts","試算已記錄警報"],practice:["Start practice","開始演練"],
  respond:["Record practice choice","記錄演練選擇"],plan:["Edit assumptions","調整假設"],
  approve:["Approve","批准"],escalate:["Escalate","升級調查"],return:["Return","退回"],pending:["Pending","待覆核"],stale:["Reassess","重新覆核"]
}
export const results:Record<string,[string,string]>={
  LATE_ARRIVAL:["Late arrival","遲到事件"],BELOW_THRESHOLD:["Below threshold","未達門檻"],
  MATCH:["Match","命中"],MATCH_WITHOUT_ALERT:["Match without alert","命中但未見警報"],ALERT_RECORDED:["Alert recorded","已記錄警報"],
  INSUFFICIENT_EVIDENCE:["Incomplete","證據不足"],RUN_FAILED:["Execution failed","執行失敗"],SUPPRESSED:["Suppressed","已抑制"],
  EXECUTION_UNKNOWN:["Execution unknown","執行情況未明"],NO_TICKET:["No ticket","沒有工單"],
  SUPPORTED:["Supported","有證據支持"],CONTRADICTED:["Contradicted","證據矛盾"],UNVERIFIED:["Unverified","未能核實"],
  CITATION_GAP:["Citation gap","引證有缺漏"],
}
export function Outcome({value}:{value:string}){
  const {label}=useDesk()
  const mood=["MATCH","SUPPORTED","ALERT_RECORDED"].includes(value)?"ok":value==="BELOW_THRESHOLD"?"":value==="CONTRADICTED"?"risk":"warn"
  return <Tag mood={mood}>{results[value]?label(results[value]):value}</Tag>
}
export function editTitle(mode:Mode,label:Locale["label"]){return label(terms[mode])}
export function Edit({mode,target,primary,disabled}:{mode:Mode,target?:Data,primary?:boolean,disabled?:boolean}){
  const {edit,label,busy}=useDesk()
  return <button data-edit={mode} className={primary?"primary":""} disabled={busy||disabled} onClick={()=>edit(mode,target)}>{editTitle(mode,label)}<Icon id={primary?"arrow":"edit"} size={15}/></button>
}
export function payload(s:State){return {document:s.document,revision:s.revision}}
export function Stat({name,value,tail,flag=""}:{name:string,value:ReactNode,tail?:ReactNode,flag?:string}){
  return <div className="figure"><span>{name}</span><div><strong className={flag}>{value}</strong>{tail!==undefined&&<small>{tail}</small>}</div></div>
}
export function Listing({rows}:{rows:[string,ReactNode][]}){
  return <dl>{rows.map(([name,value])=><div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
}
