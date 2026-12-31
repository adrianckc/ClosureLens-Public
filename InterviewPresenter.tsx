import {useEffect,useLayoutEffect,useRef,useState} from "react"
import {Icon} from "./DeskShared"
import {chapters} from "./InterviewCopy"
import {cues} from "./InterviewCues"
import {useSession} from "./InterviewShared"

const limit=240
export function Timer(){
  const {tr}=useSession()
  const [remaining,setRemaining]=useState(limit)
  const [end,setEnd]=useState(0)
  const remainingAtPause=useRef(limit*1000)
  const running=end!==0
  function reset(){
    setEnd(0);setRemaining(limit);remainingAtPause.current=limit*1000
  }
  function toggle(){
    if(running){
      remainingAtPause.current=Math.max(0,end-performance.now())
      setRemaining(Math.ceil(remainingAtPause.current/1000));setEnd(0)
    }else{
      if(!remaining){reset()}
      setEnd(performance.now()+remainingAtPause.current)
    }
  }
  useEffect(()=>{
    if(!end)return
    const id=window.setInterval(()=>{
      const left=Math.max(0,Math.ceil((end-performance.now())/1000))
      setRemaining(left)
      if(!left)setEnd(0)
    },200)
    return ()=>clearInterval(id)
  },[end])
  const label=running?tr("Pause timer","暫停計時"):remaining===limit||!remaining?tr("Start 4-minute timer","開始四分鐘計時"):tr("Resume timer","繼續計時")
  const display=`${String(Math.floor(remaining/60)).padStart(2,"0")}:${String(remaining%60).padStart(2,"0")}`
  return <div className={"timer"+(remaining<=30?" warn":"")}>
    <button title={label} aria-label={label+" · "+display} onClick={toggle} data-timer aria-pressed={running}>
      <Icon id={running?"pause":"play"} size={16}/>
      <span role="timer">{display}</span>
    </button>
    {(running||remaining!==limit)&&<button data-zero title={tr("Reset timer","重設計時")} aria-label={tr("Reset timer","重設計時")} onClick={reset}><Icon id="reset" size={16}/></button>}
    <span role="status" className="sr">{!remaining&&tr("Time is up. Continue at your own pace.","時間到，可以按自己步伐繼續。")}</span>
  </div>
}

export function Fullscreen(){
  const {tr}=useSession()
  const [full,setFull]=useState(Boolean(document.fullscreenElement))
  const [error,fail]=useState(false)
  useEffect(()=>{
    function update(){setFull(Boolean(document.fullscreenElement))}
    document.addEventListener("fullscreenchange",update)
    return ()=>document.removeEventListener("fullscreenchange",update)
  },[])
  if(!document.fullscreenEnabled)return null
  const title=full?tr("Exit full screen","退出全螢幕"):tr("Full screen","全螢幕")
  return <button className="square" data-fullscreen aria-label={title} title={title} onClick={async()=>{
    try{
      fail(false)
      if(document.fullscreenElement)await document.exitFullscreen()
      else await document.documentElement.requestFullscreen()
    }catch{fail(true)}
  }}><Icon id={full?"shrink":"expand"} size={19}/>{error&&<span className="sr" role="alert">{tr("Full screen unavailable","未能開啟全螢幕")}</span>}</button>
}

function Notes(){
  const {tr,step,zh}=useSession()
  const item=chapters(tr)[step]
  return <div className="script">
    <div className="rehearse">{cues[step].actions[zh?1:0]}</div>
    <h3>{tr("What to say","示範講稿")}</h3>
    <p>{item.talk}</p>
    <h3>{tr("Interviewer question","面試官可能追問")}</h3>
    <strong>{item.question}</strong>
    <details><summary>{tr("Show a possible answer","顯示參考答案")}</summary><p>{item.answer}</p></details>
    <div className="shortcuts">
      <span><kbd>←</kbd><kbd>→</kbd> {tr("Navigate","轉步驟")}</span>
      <span><kbd>N</kbd> {tr("Notes","講稿")}</span>
      <span><kbd>Home</kbd> / <kbd>End</kbd> {tr("Start / wrap-up","開場 / 總結")}</span>
      <span><kbd>Esc</kbd> {tr("Dismiss","關閉")}</span>
    </div>
    <small>{tr("The timer is optional. Reaching zero never changes the screen.","可以自行選擇計時。倒數至零亦唔會自動轉頁。")}</small>
    <button className="text print" data-print onClick={()=>window.print()}><Icon id="notes"/>{tr("Print bilingual cue sheets","列印中英文提示紙")}</button>
  </div>
}

function Formats(){
  const {story,c,tr,time,zone}=useSession()
  const reference=story.rules[0]
  const [profile,pick]=useState(story.rules[c.rule].profile)
  const selected=story.profiles.find(p=>p.id===profile)!
  const event=reference.timeline[0]
  const table=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    const box=table.current,row=box?.querySelector<HTMLTableRowElement>("tr.reference")
    if(box&&row)box.scrollTop=row.offsetTop-(box.clientHeight-row.offsetHeight)/2
  },[profile])
  return <>
    <p>{tr("Parser comparison using ","格式對照一律採用 ")}<code>{reference.name} / {event.id}</code>
      {tr(". Every format uses the same QRadar times and runs. Close this panel to see each SIEM’s own replay.",
        " 嘅 QRadar 時間同執行紀錄。關閉呢個視窗，就可以睇返各個 SIEM 自己嘅重播結果。")}</p>
    <div className="clock-lab">
      <select data-profile aria-label={tr("Export profile","匯出設定")} value={profile} onChange={e=>pick(e.target.value)}>
        {story.profiles.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
      <div role="status" data-clock-map>
        <span><code>{selected.mapping.time}</code><b>{time(event.time,"short")}</b></span>
        <span><code>{selected.mapping.ingested}</code><b>{time(event.ingested,"short")}</b></span>
        <span><code>{tr("Searchable","可供搜尋")}</code><b>{time(event.available,"short")} {zone}</b></span>
        <span className="mini-result"><code>{tr("Late runs","遲到次數")}</code><b>{selected.late}</b></span>
        <span className="mini-result"><code>{tr("Hits","命中")} · 5 → 10m</code><b className="good">{selected.matches.join(" → ")}</b></span>
      </div>
    </div>
    <div className="mapping" ref={table} role="region" aria-label={tr("Clock mappings","時間欄位對照")} tabIndex={0}>
      <table>
        <thead><tr><th>{tr("Profile","設定")}</th><th>{tr("Event","事件")}</th><th>{tr("Ingested","入庫")}</th>
          <th>{tr("Late runs","遲到次數")}</th><th>{tr("Hits","命中")} · 5 → 10m</th></tr></thead>
        <tbody>{story.profiles.map(p=><tr key={p.id} className={p.id===profile?"reference":""}>
          <th scope="row">{p.name}</th><td><code>{p.mapping.time}</code></td><td><code>{p.mapping.ingested}</code></td>
          <td>{p.late}</td><td className="good">{p.matches.join(" → ")}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <small>{tr("Ten named profiles plus Generic and Custom. No live connection or SIEM writes.","十款具名設定，另加通用同自訂格式。冇連接或者寫入實際 SIEM。")}</small>
  </>
}

export type Popup="notes"|"formats"|"restart"
export function Dialog({mode,close,restart}:{mode:Popup,close:()=>void,restart:()=>void}){
  const {tr}=useSession()
  const box=useRef<HTMLDialogElement>(null)
  // Close while the dialog is still mounted so native focus restoration can run.
  useLayoutEffect(()=>{
    const d=box.current!
    const opener=document.activeElement
    d.showModal()
    return ()=>{
      d.close()
      if(opener instanceof HTMLElement&&opener.isConnected)opener.focus({preventScroll:true})
    }
  },[])
  const title=mode==="notes"?tr("Presenter notes","講稿提示"):mode==="formats"?tr("Export mappings","匯出欄位對照"):tr("Restart the demo?","重新開始示範？")
  return <dialog ref={box} className={mode} aria-labelledby="dialog-title" onCancel={e=>{e.preventDefault();close()}}>
    <div className="dialog-head"><h2 id="dialog-title">{title}</h2>
      <button className="square" data-dismiss aria-label={tr("Close","關閉")} onClick={close}><Icon id="close" size={20}/></button>
    </div>
    {mode==="notes"?<Notes/>:mode==="formats"?<Formats/>:<>
      <p>{tr("Reset the timer, choices and transfer. Keep the current language and time zone.","清除計時、選擇同交更進度。保留目前語言同時區。")}</p>
      <div className="buttons"><button onClick={close}>{tr("Cancel","取消")}</button>
        <button className="primary" data-confirm-restart onClick={restart}>{tr("Restart demo","重新開始")}</button></div>
    </>}
  </dialog>
}
