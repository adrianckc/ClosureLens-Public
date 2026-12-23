import type {Data,Translate} from "./client"
import type {Desk,Icon} from "./DeskShared"

export type Observation={
  index:number,id:string,at:string,title:string,source:string,action:string,profiles:string[],
  refs:number[],replays:number[],delivery?:Data
}
export type Vertex={
  key:string,kind:"source"|"event"|"subject"|"domain"|"tool",title:string,detail:string,
  icon:Parameters<typeof Icon>[0]["id"],tone?:"attention"|"faded"|"context",
  event?:Observation,refs?:number[],deliveries?:Data[]
}
export type Edge={source:string,target:string,kind:string}
export type Network={columns:Vertex[][],links:Edge[]}
export const exactKinds=new Set(["receipt","delivery","traces","domain","rule","open","resolved"])
export const windowSize=4

const actions:Record<string,string[]> = {
  "authentication.success":["Sign-in","成功登入"], "authentication.failure":["Failed sign-in","登入失敗"],
  "mailbox.forward":["Forwarding rule","郵件轉寄規則"], "mail.forwarded":["Forwarded mail","郵件轉寄"],
  "mail.delivered":["Mail delivered","郵件送達"], "mail.blocked":["Mail blocked","郵件已封鎖"],
  "mail.quarantined":["Quarantined","已隔離郵件"], "mailbox.delete":["Delete rule","刪除規則"],
  "mailbox.move":["Move rule","移動規則"], "mfa.denied":["MFA denied","拒絕多重驗證"],
  "mfa.approved":["MFA approved","通過多重驗證"], "mfa.timeout":["MFA timeout","多重驗證逾時"],
  "web.clicked":["Link click","點擊連結"], "lockout.locked":["Account locked","帳戶鎖定"],
  "directory.granted":["Access granted","授予權限"], "directory.revoked":["Access revoked","撤銷權限"],
  "endpoint.executed":["Execution","程式執行"], "endpoint.isolated":["Isolation","端點隔離"],
  "network.connected":["Connection","網絡連線"], "network.uploaded":["Upload","上載"],
  "storage.downloaded":["Download","下載"], "storage.shared":["Shared file","分享檔案"],
  "cloud.modified":["Cloud change","雲端變更"], "oauth.granted":["Access granted","授予權限"],
  "oauth.revoked":["Access revoked","撤銷權限"], "vpn.connected":["VPN connection","VPN 連線"],
  "vpn.denied":["VPN denied","VPN 被拒"]
}

export const relations:Record<string,string[]>={
  receipt:["Evidence receipt","覆核收件紀錄"],delivery:["Delivery trace","送達追蹤配對"],
  scope:["Case scope","個案範圍"],replay:["Replay context","重播參考"],handover:["Review handover","交更覆核"],
  traces:["Paired traces","已配對追蹤"],domain:["Same domain","網域相符"],context:["Case context","個案參考"],
  rule:["Exact rule ID","規則編號相符"],scenario:["Scenario only","只供試算"],counts:["Modeled alert counts","警報數量試算"],
  practice:["Practice only","只供演練"],open:["Open task","未完成工作"],resolved:["Task with proof","已核實工作"]
}

export function observations({v,label}:Desk):Observation[]{
  return v.graph.events.map((node:Data,index:number)=>{
    const receipt=v.evidence[node.refs[0]],row=receipt.rows[node.row]
    const name=actions[receipt.source+"."+row.action]
    return {
      index,id:row.id,at:row.time,source:receipt.source,action:row.action,
      title:name?label(name):row.action,
      profiles:[...new Set<string>(node.refs.map((i:number)=>v.evidence[i].profile))],
      refs:node.refs,replays:node.replays,
      delivery:node.delivery===null?undefined:v.studies.ExposureLedger.deliveries[node.delivery]
    }
  })
}

export function evidenceMap({v,tr,time,config}:Desk,events:Observation[],profile:string):Network{
  const sources=new Map<string,Set<number>>(),links:Edge[]=[],actions:Vertex[]=[],deliveries:Data[]=[]
  for(const o of events){
    const key="event-"+o.index
    for(const ref of o.refs){
      const name=v.evidence[ref].profile
      if(profile&&name!==profile)continue
      if(!sources.has(name))sources.set(name,new Set())
      sources.get(name)!.add(ref)
    }
    for(const name of o.profiles)if(!profile||profile===name)links.push({source:"source-"+name,target:key,kind:"receipt"})
    actions.push({key,kind:"event",title:o.title,detail:time(o.at,"time"),event:o,
      icon:o.source==="authentication"?"person":o.source==="mail"?"mail":"clock"})
    links.push({source:key,target:"subject",kind:"scope"})
    if(o.delivery){
      deliveries.push(o.delivery)
      links.push({source:key,target:"domain",kind:"delivery"})
    }
  }
  const first:Vertex[]=[...sources].map(([name,refs])=>({
    key:"source-"+name,kind:"source",title:config.profiles[name][0],icon:"database",
    refs:[...refs],detail:refs.size===1?v.evidence[[...refs][0]].id:tr(refs.size+" receipts",refs.size+" 份證據")
  }))
  const scope:Vertex[]=[{key:"subject",kind:"subject",title:tr("Subject","調查對象"),detail:v.subject,icon:"person",tone:"context"}]
  if(deliveries.length){
    const domains=new Set(deliveries.map(d=>d.domain))
    scope.push({key:"domain",kind:"domain",icon:"external",title:tr("Destination","目的地"),
      detail:domains.size===1?deliveries[0].domain:tr(domains.size+" domains",domains.size+" 個網域"),deliveries})
  }
  return {columns:[first,actions,scope],links}
}

const positions=[
  ["SightImpact","MissedSignal","QueueTwin"],
  ["ExposureLedger","ClosureLens","SecondLook"],
  ["BlockImpact","ShiftTrace"]
]
const toolIcons:Record<string,Vertex["icon"]>={
  MissedSignal:"detection",ClosureLens:"review",ShiftTrace:"shift",ExposureLedger:"mail",
  BlockImpact:"shield",SightImpact:"analyses",QueueTwin:"queue",SecondLook:"person"
}
function toolLine(v:Data,name:string,tr:Translate):string{
  const s=v.studies[name],m=v.metrics
  if(name==="MissedSignal")return tr(m.runs+" rule runs",m.runs+" 次規則執行")
  if(name==="ClosureLens")return tr(m.failed+" failed checks",m.failed+" 項檢查未通過")
  if(name==="ShiftTrace")return tr(m.open+" open tasks",m.open+" 項未完成")
  if(!s)return tr("Not linked","未連結")
  if(s.stale)return tr("Rebuild required","需要重建")
  switch(name){
    case "ExposureLedger":return tr(s.counts.confirmed+" delivered",s.counts.confirmed+" 封送達")
    case "BlockImpact":return tr(s.critical_assets+" critical assets",s.critical_assets+" 個關鍵資產")
    case "SightImpact":return tr(s.scenario.lost+" pairs lost",s.scenario.lost+" 個配對失效")
    case "QueueTwin":return tr(s.scenario.backlog+" queued (model)",s.scenario.backlog+" 項模擬積壓")
    default:return tr("Practice only","只供演練")
  }
}

export function toolMap({v,tr}:Desk):Network{
  const columns=positions.map(group=>group.map((name):Vertex=>{
    const s=v.studies[name]
    const linked=["ClosureLens","MissedSignal","ShiftTrace"].includes(name)||s
    const issue=s?.stale||s?.attention||name==="ClosureLens"&&v.failed.length||name==="ShiftTrace"&&v.hold
    return {key:name,title:name,kind:"tool",detail:toolLine(v,name,tr),icon:toolIcons[name],
      tone:!linked?"faded":issue?"attention":name==="SecondLook"?"context":undefined}
  }))
  return {columns,links:v.graph.tools}
}
