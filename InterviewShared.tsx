import {createContext, useContext, type ReactNode} from "react"
import type {Locale} from "./DeskShared"

export const tools=["MissedSignal","ClosureLens","ExposureLedger","BlockImpact","SightImpact","QueueTwin","SecondLook","ShiftTrace"]
export const decisions=["close","investigate","escalate"] as const
type Decision=typeof decisions[number]
export type Choice={
  rule:number,window:number,cutoff:number,delivery:number,validity:number,ownerCheck:boolean,
  retention:number,queue:number,first?:Decision,reveal?:boolean,second?:Decision,phase:number
}
export const initial:Choice={rule:0,window:0,cutoff:0,delivery:0,validity:0,ownerCheck:true,retention:0,queue:0,phase:0}
export function stageKey(c:Choice){
  return c.phase?(c.ownerCheck?"both-":"mail-")+["","sent","accepted","proof"][c.phase]:"base"
}
type Run={at:string,alerts:number,prediction:string,trial:string}
type Rule={
  name:string,profile:string,label:string,runs:Run[],mapping:{time:string,ingested:string},
  comparison:{minutes:number,matches:number,unique_events:number,repeat_event_hits:number}[],
  timeline:{id:string,time:string,ingested:string,available:string}[],
  receipt:{id:string,received:string,status:string},claim:{id:string,expected:number,source:string},
  review:{observed:number,result:string,evidence:string[]}[]
}
type Work={arrivals:number,completed:number,backlog:number,breached:number,states:{overdue:number,pending:number,on_time:number,late:number}}
type Study={
  case_id:string,as_of:string,reviewed:string,metrics:Record<string,number>,rules:Rule[],
  profiles:{id:string,name:string,mapping:{time:string,ingested:string},matches:number[],late:number}[],
  mail:{counts:Record<string,number>,received:number,receipts:string[],deliveries:{
    id:string,message:string,linked:boolean,time:string,revision:string,action:string
  }[]},
  network:{
    domain:string,expires:string,apps:{id:string,owner:string}[],allowed:number,domain_deliveries:number,
    assets:{id:string,count:number,owner:string,critical:boolean}[],
    windows:{review:string,state:string,days:number,exceptions:number}[]
  },
  retention:{days:number,gaps:string[],coverage:number,lost:number,critical:number,savings:number,passes:boolean}[],
  workload:{surge:Work,runs:(Work&{l2:number})[]},
  practice:{
    pairs:Record<string,{changed:boolean,eligible:boolean,toward:boolean,away:boolean}>,
    cue:{en:string,zh_hk:string},observations:{id:string,time:string,source:string}[]
  },
  due:string,gates:string[][],
  stages:Record<string,{owner:string,shift_id:string,shift_as_of:string,acknowledged:boolean,can_approve:boolean,open:number,failed:number,study_work:number}>
}
export type Pack={story:Study,ai:boolean,reports?:Record<string,string>}
type Rehearsal=Locale & Pack & {
  c:Choice,step:number,update:(delta:Partial<Choice>)=>void,go:(index:number)=>void,formats:()=>void
}
export const Session=createContext<Rehearsal|null>(null)
export function useSession(){
  const value=useContext(Session)
  if(!value)throw Error("No rehearsal loaded")
  return value
}

export function Select({name,label,options,active,choose}:{name:string,label:string,options:string[],active:number,choose:(i:number)=>void}){
  return <div className="segments" role="group" aria-label={label} data-switch={name}>
    {options.map((text,i)=><button key={i} aria-pressed={i===active} onClick={()=>choose(i)}>{text}</button>)}
  </div>
}
export function Stat({label,children,tone=""}:{label:string,children:ReactNode,tone?:string}){
  return <div className="stat"><span>{label}</span><strong className={tone}>{children}</strong></div>
}
export function Steps({items,current}:{items:string[],current:number}){
  return <ol className="track">{items.map((item,i)=>
    <li key={i} aria-current={i===current?"step":undefined} className={i<=current?"passed":""}>{item}</li>)}</ol>
}
export function shortDate(value:string){
  return value.slice(5,16)
}
export function eventName(source:string,zh:boolean){
  const names:Record<string,string[]>={mailbox:["Forwarding rule","轉寄規則"],mail:["Mail forwarded","郵件已轉寄"],authentication:["Successful sign-in","成功登入"]}
  return names[source][zh?1:0]
}
export function phaseNames(zh:boolean){
  return zh?["待分派","已交更","已接更","已附證明"]:["Draft","Assigned","Accepted","Proof added"]
}
