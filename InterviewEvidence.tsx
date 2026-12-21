import {Icon} from "./DeskShared"
import {eventName,Select,shortDate,Stat,useSession} from "./InterviewShared"

export function Replay(){
  const {story,c,tr,time,update,formats}=useSession()
  const rule=story.rules[c.rule],e=rule.timeline[0]
  const recorded=rule.runs.reduce((sum,r)=>sum+r.alerts,0)
  const trial=rule.comparison[c.window]
  // Equal spacing indicates sequence. Display a single event's trace and label rule-wide totals separately.
  const points=[
    {at:e.time,label:tr("Event","事件發生"),icon:"detection",tone:""},
    {at:e.ingested,label:tr("Ingested","入庫"),icon:"save",tone:""},
    {at:e.available,label:tr("Searchable","可供搜尋"),icon:"analyses",tone:"good"},
    ...rule.runs.filter(r=>rule.timeline.length===1||Date.parse(r.at)<Date.parse(rule.timeline[1].time)).map(r=>{
      const result=c.window?r.trial:r.prediction
      const hit=result==="MATCH",late=result==="LATE_ARRIVAL"
      return {at:r.at,label:hit?tr("Run · hit","執行 · 命中"):late?tr("Run · late","執行 · 未可見"):tr("Run · miss","執行 · 未命中"),
        icon:hit?"check":late?"clock":"close",tone:hit?"good":late?"warn":"dim"}
    })
  ].sort((a,b)=>Date.parse(a.at)-Date.parse(b.at))
  return <>
    <div className="toolbar">
      <Select name="siem" label="SIEM" options={story.rules.map(r=>r.label)} active={c.rule} choose={rule=>update({rule})}/>
      <button className="text" data-formats onClick={formats}><Icon id="queue"/>{tr("Compare export formats","比較匯出格式")} ({story.profiles.length})</button>
    </div>
    <div className="visual">
      <div className="trace-heading"><code>{rule.name} <span>/</span> {e.id}</code>
        {rule.profile==="elastic"?<span data-ecs>ECS · {rule.mapping.time} / {rule.mapping.ingested}</span>:
          <span>{rule.timeline.length>1?tr("First of two events","兩個事件中嘅第一個"):tr("Event and execution order","事件同執行先後次序")}</span>}</div>
      <ol className="timeline" data-trace key={c.rule}>
        {points.map(p=><li key={p.at} className={p.tone}>
          <time>{time(p.at,"short")}</time><i><Icon id={p.icon as Parameters<typeof Icon>[0]["id"]} size={20}/></i><strong>{p.label}</strong>
        </li>)}
      </ol>
      <div className="comparison replay">
        <div><span>{tr("Lookback","回溯範圍")}</span>
          <Select name="window" label={tr("Lookback","回溯範圍")} options={rule.comparison.map(r=>r.minutes+tr(" min"," 分鐘"))} active={c.window} choose={window=>update({window})}/>
        </div>
        <Stat label={tr("Replay hits","重播命中")} tone={trial.matches?"good":"warn"}><span data-matches>{trial.matches}</span></Stat>
        <Stat label={tr("Unique events","不重複事件")}><span data-unique>{trial.unique_events}</span></Stat>
        <Stat label={tr("Recorded alerts","已記錄警報")}><span data-recorded>{recorded}</span></Stat>
      </div>
    </div>
    <p className="finding" role="status">{trial.repeat_event_hits?
      tr("Both windows match the same sign-in. Next, check the alert logs and suppression settings.","兩個回溯時段重疊，同一次登入命中兩次。下一步要核對警報紀錄同抑制設定。"):
      rule.profile==="elastic"?tr("The first run matches the sign-in, with no alert recorded. Try 10 minutes to see the overlap.","第一次執行已經命中登入，但冇警報紀錄。試下改做十分鐘，睇吓回溯範圍點樣重疊。"):
      recorded?
      tr("Both events were searchable at execution. The longer window adds no hits.","兩個事件喺執行時都已經搜到。延長回溯範圍冇增加命中。"):
      c.window?tr("The second run recovers the event in replay. Recorded alerts stay at zero.","第二次執行喺重播時搵返事件。已記錄警報仍然係零。"):
      tr("The event became searchable after the first run. Try 10 minutes to catch it on the next run.","第一次執行後先搜到事件。試下改做十分鐘，睇下次執行會唔會命中。")}</p>
  </>
}

export function Review(){
  const {c,story,tr,time,update,zh}=useSession()
  const {claim,receipt,timeline,review,label}=story.rules[c.rule]
  const result=review[c.cutoff],late=Date.parse(receipt.received)>Date.parse(c.cutoff?story.as_of:story.reviewed)
  const contradicted=result.result==="CONTRADICTED"
  const receipts=result.evidence.join(" + ")
  return <>
    <div className="toolbar">
      <Select name="cutoff" label={tr("Review time","覆核時間")} options={[tr("Original review","原本覆核"),tr("Later cutoff","較後截止時間")]} active={c.cutoff} choose={cutoff=>update({cutoff})}/>
      <code>{shortDate(time(c.cutoff?story.as_of:story.reviewed))}</code>
    </div>
    <div className="visual">
      <div className="trace-heading"><code>{label} <span>/</span> {timeline[0].id} <span>→</span> {receipt.id} <span>→</span> {claim.id}</code>
        <span>{eventName(claim.source,zh)}</span></div>
      <div className="receipt">
        <div><span>{tr("Receipt arrival","證據送達")}</span>
          <strong>{shortDate(time(receipt.received))}</strong>
          <span className={late||receipt.status==="partial"?"warn":"good"}>{late?tr("Awaiting receipt","尚未收到"):receipt.status==="partial"?tr("Partial coverage","只覆蓋部分時段"):tr("Complete receipt","證據完整")}</span>
        </div>
        <Icon id="arrow" size={26}/>
        <div><span>{tr("Claim vs observed","陳述與所見次數")}</span>
          <strong>{claim.expected} <span> / </span> {result.observed}</strong>
          <span className={contradicted?"risk":"warn"} data-verdict>{contradicted?tr("Contradicted","證據與陳述矛盾"):tr("Insufficient evidence","證據不足")}</span>
        </div>
      </div>
      <div className="readout"><span>{tr("Case completeness","整體調查完整度")}</span>
        <progress value={c.cutoff?story.metrics.quality:story.metrics.original_quality} max={100} aria-label={tr("Completeness","完整度")}/>
        <b>{c.cutoff?story.metrics.quality:story.metrics.original_quality} / 100</b></div>
    </div>
    <p className="finding" role="status">{receipt.status==="partial"?tr("One matching forward does not establish full coverage. E1 is partial at both cutoffs.","一條相符轉寄紀錄未能證明覆蓋完整。兩次覆核嘅 E1 都只涵蓋部分時段。"):
      late?tr("A count of zero is unverified until the receipt arrives. Advance the cutoff.","收到證據前，零次只係未核實嘅陳述。試下將截止時間推後。"):
      result.evidence.length>1?tr(`${receipts} document the same sign-in. Count it once. That single event contradicts the claim of zero.`,
        `${receipts} 記錄同一次登入，只計一次。呢一次已經足以推翻零次登入嘅陳述。`):
      tr("A matching event now contradicts the zero count. Two claims change across the case.","新收到嘅事件同零次陳述有衝突。整單個案有兩項陳述嘅覆核結果改變。")}</p>
  </>
}

export function Ledger(){
  const {c,story:{mail,network},tr,time,update}=useSession()
  const selected=mail.deliveries[c.delivery]
  const groups=[
    ["confirmed",tr("Delivered","已送達")],["potential",tr("Potential","可能外傳")],
    ["blocked",tr("Blocked","已攔截")],["unknown",tr("Unknown","未確定")],
    ["local",tr("Internal","內部")],["outside",tr("Outside window","時段外")],
  ]
  return <>
    <div className="toolbar"><span>{mail.received} {tr("messages assessed","封已分析郵件")}</span><code>{network.domain}</code></div>
    <div className="visual">
      <div className="distribution">{groups.map(([key,label])=><div key={key} className={key}>
        <div>{Array.from({length:mail.counts[key]},(_,i)=><i key={i}/>)}</div>
        <strong>{mail.counts[key]}</strong><span>{label}</span>
      </div>)}</div>
      <div className="trace-heading"><span>{tr("Inspect a confirmed delivery","查看已確認送達嘅郵件")}</span>
        <Select name="delivery" label={tr("Message","郵件")} options={mail.deliveries.map(row=>row.message)} active={c.delivery} choose={delivery=>update({delivery})}/></div>
      <div className="mail-route" data-mail>
        <div><b>{selected.message}</b><span>{selected.revision} · {selected.action==="forward"?tr("Forward","轉寄"):tr("Redirect","重新導向")}</span></div>
        <Icon id="arrow" size={23}/><div><b>{selected.id}</b><span>{time(selected.time,"short")} · {tr("Delivered","已送達")}</span></div>
        <Icon id="arrow" size={23}/><div className={selected.linked?"good":"warn"}><b>{mail.receipts[0]}</b><span>{selected.linked?tr("ID and time match","編號同時間相符"):tr("No receipt match","無相符證據")}</span></div>
      </div>
    </div>
    <p className="finding" role="status">{selected.linked?tr("M02 has both a delivery trace and a matching review receipt. Compare M06.","M02 同時有送達紀錄同相符嘅覆核證據。試下對照 M06。"):
      tr("T03 confirms delivery. E1 does not independently corroborate M06. Keep this gap for handover.","T03 證實送達，但 E1 未能獨立佐證 M06。交更時要跟進呢個缺口。")}</p>
  </>
}

export function FollowUp(){
  const {c,tr,update}=useSession()
  return <label className="choice"><input type="checkbox" data-owner checked={c.ownerCheck} disabled={!!c.phase}
    onChange={e=>update({ownerCheck:e.target.checked})}/>{tr("Include the service-owner check in handover","交更時加入服務負責人核對工作")}{!!c.phase&&tr(" · Sent"," · 已交更")}</label>
}

export function Impact(){
  const {story:{network:n},c,tr,time,update}=useSession()
  const check=n.windows[c.validity],expired=check.state==="expired"
  return <>
    <div className="toolbar">
      <Select name="validity" label={tr("Review date","覆核日期")} options={[tr("At cutoff","截至覆核時"),tr("3 days later","三日後")]} active={c.validity} choose={validity=>update({validity})}/>
      <code>{shortDate(time(check.review))}</code>
    </div>
    <div className="visual">
      <div className="trace-heading"><code>{n.domain} <span>→</span> {n.apps[0].id}</code><span>{n.allowed} {tr("historical allows","次歷史獲准連線")}</span></div>
      <div className="assets">{n.assets.map(asset=><div key={asset.id}>
        <b>{asset.id}</b><progress max={n.allowed} value={asset.count} aria-label={asset.id}/><strong>{asset.count}</strong>
        <span>{asset.owner}{asset.critical&&tr(" · Critical"," · 關鍵")}</span>
      </div>)}</div>
      <div className="comparison">
        <Stat label={tr("Indicator","威脅指標")} tone={expired?"warn":"good"}><span data-indicator>{expired?tr("Expired","已過期"):tr("Current","有效")}</span></Stat>
        <Stat label={tr("Active exceptions","有效例外")}>{check.exceptions}</Stat>
        <Stat label={tr("App owner","應用程式負責人")}>{n.apps[0].owner}</Stat>
      </div>
    </div>
    <div className="finding"><p role="status">{expired?tr("The indicator and exception expired. Validate again before any action.","指標同例外已過期。採取任何行動前要再核實。"):
      tr("A block could disrupt invoicing. Check with Finance before taking action.","封鎖可能影響發票服務。採取行動前要先同財務部核實。")}</p><FollowUp/></div>
  </>
}
