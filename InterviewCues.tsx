import {memo} from "react"
import {tools} from "./InterviewShared"

// Both pages use elapsed time even when the optional countdown is paused.
export const cues=[
  {
    at:"0:00",
    actions:["Try 5 and 10 min in QRadar and Elastic. Compare Sentinel and Splunk.","喺 QRadar 同 Elastic 試五分鐘同十分鐘，再對照 Sentinel 同 Splunk。"],
    takeaway:["QRadar recovers AR-11. Elastic matches it twice. Only Splunk records alerts.","QRadar 搵返 AR-11。Elastic 命中同一次登入兩次。只有 Splunk 有警報紀錄。"]
  },{
    at:"0:35",
    actions:["Select Later cutoff. Compare the claim with the receipt.","揀「較後截止時間」，對照原本陳述同收到嘅證據。"],
    takeaway:["E2 and E3 show one sign-in. Two claims change. E1 still has partial coverage.","E2 同 E3 只反映一次登入。兩項陳述嘅結果有變，E1 仍然唔完整。"]
  },{
    at:"1:00",
    actions:["Switch from M02 to M06. Follow the trace to E1.","由 M02 轉到 M06，追查傳送紀錄有冇對應嘅 E1 證據。"],
    takeaway:["Both reached outside.invalid. Only T01 matches an independent review receipt.","兩封郵件都送到 outside.invalid。只有 T01 對得上獨立覆核證據。"]
  },{
    at:"1:30",
    actions:["Advance three days. Keep the service-owner check selected.","將日期推後三日，保留「服務負責人核對工作」選項。"],
    takeaway:["Two critical endpoints made 57 allowed connections. Recheck the expired indicator before acting.","兩個關鍵端點有 57 次獲准連線。指標已過期，行動前要先核實。"]
  },{
    at:"2:00",
    actions:["Compare 7, 30 and 90 days of Identity retention.","比較保留 Identity 紀錄七日、三十日同九十日嘅影響。"],
    takeaway:["At 30 days all 11 asset and detection technique pairs are covered. Monthly savings are HK$21.60 versus 90 days.","保留三十日可以覆蓋全部 11 組資產與偵測技術組合，每月比九十日方案慳 HK$21.60。"]
  },{
    at:"2:25",
    actions:["Add one L2 analyst, then open the separate surge drill.","加一名 L2 分析員，再睇獨立嘅高峰演練。"],
    takeaway:["The case backlog falls from two to zero. The surge has 114 arrivals with 27 unfinished.","個案積壓由兩項減到零。高峰演練另有 114 項工作，其中 27 項未完成。"]
  },{
    at:"2:50",
    actions:["Choose once, reveal the suggestion and choose again.","先揀一次，再揭開提示，用相同證據重新決定。"],
    takeaway:["One pair can show a change. It cannot establish bias or authorize a case decision.","一次對照可以顯示決定有變，但未能證明有偏見，亦唔可以批核個案。"]
  },{
    at:"3:15",
    actions:["Assign to Gold, accept the handover and add proof.","交畀 Gold，確認接更，再加入傳送證明。"],
    takeaway:["With both follow-ups, six tasks move to Gold. Proof clears one task. Four checks still fail.","連同兩項專項跟進，Gold 接手六項工作。證明清咗一項，四項檢查仍然未通過。"]
  },{
    at:"3:50",
    actions:["Open Wrap-up and download the masked report.","開啟「總結」，下載已遮蔽報告。"],
    takeaway:["State who owns the work, what remains unverified and why the case must stay open.","講清楚邊個接手、邊啲證據仲未核實，同埋點解要保持個案開啟。"]
  }
]

export const CueSheets=memo(function CueSheets(){
  return <div className="cues" aria-hidden="true">{["en","zh-HK"].map((lang,k)=>
    <article key={lang} lang={lang}>
      <header><b>ClosureLens</b><span>LAB-008　/　{k?"合成個案":"Synthetic case"}　/　04:00</span></header>
      <h1>{k?"財務郵箱調查 · 面試提示":"Finance mailbox · Interview cues"}</h1>
      <p>{k?"開場可以咁講　兩封郵件送到外部，但只有一封有獨立佐證。我會示範點樣查清楚差異，再將餘下工作交畀下一更。":
        "Two messages reached an external destination. Only one has independent corroboration. I’ll trace that gap and show what the next shift needs to verify."}</p>
      {cues.map((cue,i)=><section key={cue.at}>
        <div><code>{cue.at}</code><strong>{tools[i]||(k?"總結":"Wrap-up")}</strong></div>
        <div><b>{cue.actions[k]}</b><p>{cue.takeaway[k]}</p></div>
      </section>)}
      <footer>{k?"時間由開場起計　·　← → 轉步驟　·　N 講稿　·　End 總結　·　毋須 AI 或連接 SIEM":
        "Elapsed time　·　← → Navigate　·　N Notes　·　End Wrap-up　·　No AI or SIEM connection required"}</footer>
    </article>)}</div>
})
