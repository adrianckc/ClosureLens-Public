// Keep the projected question short. The optional notes carry the spoken explanation.
import type {Translate} from "./client"

export function chapters(t:Translate){
  return [
    {
      label:t("Detection replay","偵測重播"),
      title:t("Why did the rule miss a sign-in?","點解規則漏咗一次登入？"),
      bridge:t("Take the event ID and timestamp into the closure review.","帶同事件編號同時間，核對結案時引用嘅證據。"),
      talk:t("A finance mailbox may be forwarding mail. QRadar can’t find AR-11 at the first run. Sentinel has a similar delay. Splunk records two alerts. Elastic can already see AR-11. At ten minutes, two overlapping runs match that one sign-in and the alert count stays at zero.",
        "財務郵箱可能有自動轉寄。QRadar 第一次執行時仲未搜到 AR-11，Sentinel 亦有類似延誤。Splunk 記錄咗兩個警報。Elastic 就一早搜到 AR-11，回溯加到十分鐘，兩次執行都命中同一次登入，已記錄警報仍然係零。"),
      question:t("Would you change the production rule now?","你會即刻改正式環境嘅規則嗎？"),
      answer:t("First replay a larger export. Measure recovered events, duplicate hits and run cost. Keep recorded alert counts separate from the trial.",
        "我會先重播更大批資料，量度搵返幾多事件、重複命中同執行成本。試算結果同實際警報要分開記。")
    },{
      label:t("Evidence review","證據覆核"),
      title:t("Did the evidence support closure?","當時嘅證據足夠結案嗎？"),
      bridge:t("The partial mail receipt E1 leaves a question for the transport logs.","郵件證據 E1 覆蓋唔完整，要再對照郵件傳送紀錄。"),
      talk:t("I compare the original review with the later cutoff. QRadar E2 and Elastic E3 agree on the sign-in ID and time, so I count it once. Two claims are contradicted. Mail coverage is still partial and the case stays open.",
        "我對照原本覆核同較後收到嘅證據。QRadar 嘅 E2 同 Elastic 嘅 E3 有相同登入編號同時間，所以只計一次。兩項陳述同證據有衝突，郵件紀錄依然唔完整，要繼續調查。"),
      question:t("Why use the receipt time as well as event time?","點解除咗事件時間，仲要睇收到證據嘅時間？"),
      answer:t("An earlier event can reach the reviewer later. I assess the original decision using what the analyst could actually inspect then.",
        "事件可以早已發生，但覆核人員遲啲先收到證據。我會用當時可以查閱嘅資料，公平評估原本嘅決定。")
    },{
      label:t("Mail exposure","郵件外傳"),
      title:t("Which messages left the mailbox?","邊幾封郵件確實送咗出去？"),
      bridge:t("Two transport traces point to one exact destination, outside.invalid.","兩條送達紀錄指向同一個網域 outside.invalid。"),
      talk:t("I separate delivered, blocked, potential and unknown outcomes. Both confirmed messages have transport traces. Only M02 also matches a review receipt by trace ID and time. Select M06 to see the missing corroboration.",
        "我會分開已送達、已攔截、可能外傳同未能確定。兩封已送達郵件都有傳送紀錄，但只有 M02 嘅編號同時間對得上覆核證據。揀 M06 就見到仲欠邊一份佐證。"),
      question:t("Can you say anyone read these messages?","可唔可以確定收件人睇過郵件？"),
      answer:t("The traces establish delivery. Reading or further disclosure needs separate evidence. I keep inconclusive outcomes in the follow-up.",
        "傳送紀錄只證明送達。要證明有人閱讀或者再轉發，需要其他證據。未確定嘅項目會留低跟進。")
    },{
      label:t("Block impact","封鎖影響"),
      title:t("What would a domain block affect?","封鎖網域會影響邊啲服務？"),
      bridge:t("Keep the owner check for handover. Next, test the cost of losing sign-in history.","先記低交更時要核對嘅服務負責人，再評估縮短登入紀錄保留期嘅影響。"),
      talk:t("I match the exact domain against connection history. There are 57 allowed connections across two critical endpoints. I check the application owner and the active exception. Moving the review forward three days also expires the indicator.",
        "我用完整網域比對連線紀錄。兩個關鍵端點有 57 次獲准連線，要先搵應用程式負責人核實例外安排。將覆核日期推後三日，威脅指標亦已過期。"),
      question:t("Is this approval to block?","呢個結果代表可以封鎖嗎？"),
      answer:t("This is a historical impact estimate. I still need current intelligence, service-owner review, authorization and a rollback plan.",
        "呢度只係估算歷史影響。實際封鎖前，要核實最新情報、同服務負責人覆核、取得授權同準備回復方案。")
    },{
      label:t("Detection coverage","偵測覆蓋"),
      title:t("How much history can we afford to lose?","縮短保留期會犧牲幾多偵測能力？"),
      bridge:t("Coverage protects detection. Recorded alerts tell us what staffed teams must handle.","確認偵測覆蓋之後，再用實際警報量估算人手。"),
      talk:t("I hold sampling at 100% and vary Identity retention. Seven days loses five capabilities, including the QR-login dependency. At 30 days the modeled coverage returns and we still save HK$21.60 a month against 90 days.",
        "我維持百分百取樣，只改 Identity 保留期。七日會損失五項能力，包括 QR-login 依賴嘅紀錄。保留三十日就可以恢復模型內嘅覆蓋，每月比九十日方案慳 HK$21.60。"),
      question:t("Is 30 days always enough?","三十日係咪一定夠？"),
      answer:t("It meets these modeled requirements. I would also verify investigation horizons, other dependencies and applicable retention rules.",
        "三十日符合呢組模型嘅要求。實際決定仲要核對調查追溯期、其他依賴同適用嘅保留要求。")
    },{
      label:t("Queue capacity","人手負荷"),
      title:t("Where does the queue stall?","邊個環節令警報積壓？"),
      bridge:t("Rehearse a decision under queue pressure with the evidence held fixed.","保持證據不變，試下工作壓力會唔會影響判斷。"),
      talk:t("The four rule histories contain two recorded alerts. I keep one L1 analyst and add an L2 analyst to see the backlog clear in this model. The surge drill is a separate workload, so I never add those arrivals to the case.",
        "四條規則嘅執行紀錄合共有兩個實際警報。我保持一名 L1，再加一名 L2，模型入面嘅積壓就清到。高峰演練係另一組工作量，唔會加落呢單個案。"),
      question:t("Why exclude recovered replay hits?","點解唔將重播搵返嘅命中加埋落去？"),
      answer:t("A replay hit does not establish a delivered alert. I would test that forecast separately and validate service-time assumptions against observations.",
        "重播命中未能證明警報已送到隊列。預測要獨立試算，再用實際紀錄核對處理時間假設。")
    },{
      label:t("Decision rehearsal","判斷演練"),
      title:t("Would pressure change your decision?","有壓力時，你會改變決定嗎？"),
      bridge:t("Keep practice separate. Carry the outstanding evidence checks to the next shift.","練習同個案分開，交俾下一更嘅係未完成嘅證據核對。"),
      talk:t("I make a choice before seeing the suggestion. Then I reveal it and choose again on the same observations. We can describe the direction of change. My answers stay in this rehearsal and cannot become case evidence.",
        "我會先按證據揀一次，再揭開提示，用同一組觀察重新決定。兩次結果可以描述轉變方向。練習答案只留喺示範入面，唔會變成個案證據。"),
      question:t("Does a changed answer prove bias?","轉軚係咪就代表有偏見？"),
      answer:t("One pair describes an observation. A causal claim would need controlled comparisons, repeated trials and a review of alternative explanations.",
        "一組前後答案只係一次觀察。要講因果，仲要做對照、重複試驗同排除其他解釋。")
    },{
      label:t("Shift handover","交更跟進"),
      title:t("Who owns the remaining work?","下一更由邊個跟進？"),
      bridge:t("Finish with a masked brief of this handover and the checks still open.","最後匯出已遮蔽報告，交代交更結果同未通過嘅檢查。"),
      talk:t("I transfer the failed checks and the selected follow-ups from Blue to Gold. Acknowledgment records ownership. Adding the transport proof clears one task. The four failed review checks remain visible and the case stays open.",
        "我將未通過嘅檢查同已選跟進工作由 Blue 交畀 Gold。接更確認只代表有人接手。加上傳送證明可以清一項工作，但四項覆核檢查仍未通過，個案保持開啟。"),
      question:t("What would let you close the case?","要做多啲乜先可以結案？"),
      answer:t("Resolve the remaining concerns with traceable proof, reconcile claims and coverage, rerun the checks and obtain an independent decision.",
        "餘下疑點要有可追溯嘅證明，重新核對陳述同覆蓋範圍，再執行檢查同交由獨立人員覆核。")
    },{
      label:t("Wrap-up","總結"),
      title:t("What can we defend at handover?","交更時，邊啲結論有證據支持？"),
      bridge:t("Rehearse again with another SIEM or a different handover scope.","可以再揀另一款 SIEM 或另一組交更工作重演。"),
      talk:t("My workflow connects a replay to the evidence the analyst could see, checks exposure and operational impact, then leaves a named owner and reviewable work. All eight tools use a synthetic exercise. Anyone can repeat the demonstration without AI.",
        "我由重播開始，追查分析員當時睇到嘅證據，核對外傳範圍同運作影響，再交代負責人同餘下工作。八個工具共用合成演練，唔開 AI 都可以重做。"),
      question:t("Which parts are simulated?","邊啲部分係模擬？"),
      answer:t("All inputs are synthetic. Local engines compute the case and alternatives. There is no live SIEM connection, enforcement, ticket creation or production decision.",
        "所有輸入都係合成資料。個案同對照方案由本機引擎計算，冇連接真實 SIEM、執行封鎖、開工單或者作出正式決定。")
    }
  ]
}
