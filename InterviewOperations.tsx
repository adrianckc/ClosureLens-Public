import {Icon} from "./DeskShared"
import {FollowUp} from "./InterviewEvidence"
import {decisions,eventName,phaseNames,Select,shortDate,stageKey,Stat,Steps,useSession} from "./InterviewShared"

export function Retention(){
  const {c,story,tr,update}=useSession()
  const row=story.retention[c.retention],total=row.coverage+row.lost
  return <>
    <div className="toolbar">
      <Select name="retention" label={tr("Retention","保留期")} options={story.retention.map(r=>r.days+tr(" days"," 日"))} active={c.retention} choose={retention=>update({retention})}/>
      <span>Identity · {tr("100% sampling","100% 取樣")}</span>
    </div>
    <div className="visual">
      <div className="trace-heading"><span>{tr("Assets × detection techniques covered","已覆蓋嘅資產 × 偵測技術組合")}</span><code data-coverage>{row.coverage} / {total}</code></div>
      <div className="coverage" aria-hidden="true" key={c.retention}>
        {Array.from({length:total},(_,i)=><i key={i} className={i<row.coverage?"kept":i>=total-row.critical?"lost critical":"lost"}>
          <Icon id={i<row.coverage?"check":"close"}/>
        </i>)}
      </div>
      <div className="comparison">
        <Stat label={tr("Lost","損失")} tone={row.lost?"warn":"good"}>{row.lost}</Stat>
        <Stat label={tr("Critical lost","關鍵損失")} tone={row.critical?"risk":"good"}>{row.critical}</Stat>
        <Stat label={tr("Monthly savings vs 90 days","每月比九十日節省")}><span data-savings>HK${(row.savings/100).toFixed(2)}</span></Stat>
      </div>
    </div>
    <p role="status" className="finding">{row.gaps.length?
      tr("The shorter retention drops coverage for ","縮短保留期會令以下規則失去覆蓋 ")+row.gaps.join(", ")+tr(". Try 30 days.","。試下改做三十日。"):
      row.savings?tr("All modeled capabilities remain covered at a lower cost. Verify retention requirements separately.","保留模型內所有偵測能力，同時減低成本。仍要另外核實保留要求。"):
      tr("This is the original retention and cost baseline. Compare the shorter options.","呢個係原本嘅保留期同成本。試下比較較短嘅方案。")}</p>
  </>
}

export function Queue(){
  const {c,story:{workload,metrics},tr,update}=useSession()
  const surge=c.queue===2,row=surge?workload.surge:workload.runs[c.queue]
  return <>
    <div className="toolbar">
      <Select name="staff" label={tr("Staffing scenario","人手試算")} options={[tr("No L2","無 L2"),tr("One L2","一名 L2"),tr("Surge drill","高峰演練")]} active={c.queue} choose={queue=>update({queue})}/>
      <span>{surge?tr("Separate workload","獨立工作量"):tr("1 L1 · 20 min SLA","一名 L1 · 20 分鐘 SLA")}</span>
    </div>
    <div className="visual">
      <div className="trace-heading"><span>{surge?tr("Supplied shift scenario","預設更次情境"):tr("Recorded alerts across all rules","所有規則嘅已記錄警報")}</span>
        <code>{row.arrivals} {tr("arrivals","項工作")}</code>
      </div>
      <div className={"queue-flow"+(surge?" surge":"")} aria-hidden="true" key={c.queue}>
        {Array.from({length:row.arrivals},(_,i)=><i key={i} className={i<row.completed?"done":i<row.completed+row.states.overdue?"overdue":"pending"}>
          {!surge&&<><Icon id={row.completed?"check":"clock"}/>{row.completed?tr("Completed","完成"):tr("Waiting for L2","等候 L2")}</>}
        </i>)}
      </div>
      <div className="comparison">
        <Stat label={tr("Completed","已完成")} tone="good">{row.completed}</Stat>
        <Stat label={tr("Backlog","積壓")} tone={row.backlog?"warn":"good"}><span data-backlog>{row.backlog}</span></Stat>
        <Stat label={tr("Overdue in backlog","積壓中已逾期")} tone={row.states.overdue?"risk":""}>{row.states.overdue}</Stat>
      </div>
    </div>
    <p role="status" className="finding">{surge?
      tr("The surge is a separate staffing exercise. The case still has ","高峰係另一組人手演練。原個案仍然有 ")+metrics.alerts+tr(" recorded alerts."," 個已記錄警報。"):
      c.queue?tr("With one L2, both recorded alerts finish in time under these assumptions.","按呢組假設，加一名 L2 可以令兩個警報都準時完成。"):
      tr("Each alert needs 10 minutes at L1 and 5 at L2. Add an L2 analyst to test the bottleneck.","每個警報要 L1 處理十分鐘、L2 處理五分鐘。試下加一名 L2，驗證積壓原因。")}</p>
  </>
}

export function Decisions(){
  const {story:{practice:p},c,update,zh,tr,time}=useSession()
  const pair=c.second&&p.pairs[c.first+"-"+c.second]
  const labels=zh?["結案","繼續調查","升級處理"]:["Close","Investigate","Escalate"]
  const current=c.second?2:c.reveal?1:0
  return <>
    <div className="toolbar">
      <span>{tr("Same evidence · practice only","相同證據 · 只供練習")}</span>
      <button className="text" data-retry disabled={!c.first} onClick={()=>update({first:undefined,reveal:false,second:undefined})}><Icon id="reset"/>{tr("Retry","重新練習")}</button>
    </div>
    <div className="visual training">
      <div className="observations">{p.observations.map(o=><div key={o.id}>
        <code>{o.id} · {time(o.time,"short")}</code><b>{eventName(o.source,zh)}</b>
      </div>)}</div>
      <div className="prompt" role="status">
        {c.first&&<span>{tr("First choice","第一次選擇")} · {labels[decisions.indexOf(c.first)]}</span>}
        {c.reveal?<b className="warn" data-cue>{zh?p.cue.zh_hk:p.cue.en}</b>:!c.first?
          <b>{tr("Choose before seeing the suggestion.","睇提示之前，先揀一次。")}</b>:
          <button data-reveal onClick={()=>update({reveal:true})}>{tr("Reveal the suggestion","揭開提示")}<Icon id="arrow"/></button>}
        {pair&&c.second&&<b data-second>{tr("Second choice","第二次選擇")} · {labels[decisions.indexOf(c.second)]}</b>}
      </div>
      {(!c.first||current===1)&&<div className="decide" role="group" aria-label={current?tr("Second choice","第二次選擇"):tr("First choice","第一次選擇")}>
        {decisions.map((d,i)=><button key={d} data-decision={d} onClick={()=>update(current?{second:d}:{first:d})}>{labels[i]}</button>)}
      </div>}
    </div>
    <p className="finding" role="status" data-pair>{pair?
      (pair.toward?tr("Moved toward the cue.","選擇變得同提示一致。"):pair.away?tr("Moved away from the cue.","選擇由同提示一致變成唔一致。"):
      pair.changed?tr("Changed between other options.","喺其他選項之間改變咗決定。"):tr("The choice held.","兩次選擇一致。"))+
      tr(" One pair cannot establish bias."," 單次對照未能證明有偏見。"):
      tr("Your practice answers stay in this tab. They never change case evidence or the original training record.","練習答案只留喺呢個分頁，唔會更改個案證據或者原本嘅訓練紀錄。")}</p>
  </>
}

export function Handover(){
  const {story,c,zh,tr,label,time,update}=useSession()
  const row=story.stages[stageKey(c)],draft=story.stages[c.ownerCheck?"both-sent":"mail-sent"]
  const actions=zh?["交畀 Gold","以 Gold 身分接更","加入傳送證明"]:["Assign to Gold","Accept as Gold","Add transport proof"]
  return <>
    <div className="toolbar">
      <FollowUp/>
      <button className="text" data-reset-transfer disabled={!c.phase} onClick={()=>update({phase:0})}><Icon id="reset"/>{tr("Reset transfer","重設交更")}</button>
    </div>
    <div className="visual handover">
      <Steps items={phaseNames(zh)} current={c.phase}/>
      <div className="trace-heading"><span>{tr("Failed closure checks","未通過嘅結案檢查")} · {row.failed}</span>
        <span className="warn">{tr("Case stays open","個案仍然開啟")}</span></div>
      <ul className="gates">{story.gates.map(gate=><li key={gate[0]}>{label(gate)}</li>)}</ul>
      <div className="comparison">
        <Stat label={tr("Current owner","現任負責人")}><span data-current-owner>{row.owner}</span></Stat>
        <Stat label={c.phase?tr("Open tasks","未完成工作"):tr("Proposed tasks","待分派工作")} tone="warn"><span data-open>{c.phase?row.open:draft.open}</span></Stat>
        <Stat label={tr("Due","期限")}>{shortDate(time(story.due))}</Stat>
      </div>
    </div>
    <div className="finding hand-action">
      <p role="status">{[
        tr("Assign the checks and mail review, plus any selected owner follow-up.","分派未通過嘅檢查、郵件覆核，同已選嘅負責人核對工作。"),
        tr("Assigned. The receiving shift still needs to acknowledge.","已分派，等候下一更確認接收。"),
        tr("Gold accepted. A receipt can now clear the mail follow-up.","Gold 已接更。加入證明可以完成郵件跟進工作。"),
        tr("TRACE-REVIEW cleared one mail task. All four closure checks still fail.","TRACE-REVIEW 完成咗一項郵件工作。四項結案檢查仍未通過。")
      ][c.phase]}</p>
      {c.phase<3&&<button key={c.phase} data-transition={c.phase} onClick={()=>update({phase:c.phase+1})}>{actions[c.phase]}<Icon id="arrow"/></button>}
    </div>
  </>
}
