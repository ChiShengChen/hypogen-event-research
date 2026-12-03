# P3-12：主張與證據義務可選政策工程完成

日期：2026-12-03（Asia/Taipei）。基於 P3-11 merge `b5cd474285183ead6f09f390ea64d8c87babb2aa`，實作 `claim_evidence_obligations_v1`。工程完成，模型品質效果未量測。

## 行為與依據

P3-11 已完成兩案原始空候選與全部共同目標更新的可追溯歸因。本輪在 Hypogen 三個階段替換舊提示組合，以具體可否證命題及相關證據角色指導生成、查證選擇與最終更新；一般資料需求不能冒充假說，合理棄答仍允許。這是生成指引，不是強制證據帳本或語義驗證器。

只有明示新政策與 v2 action contract 才啟用；original／independent、直接 Astra、schema、scorer、原生 gates、階段數與 production 預設保持。方法全文、公式、依據及介入邊界見[新政策目錄](../../claim-evidence-policy/README.md)。

## 實際驗證與保存

修改前基線12項通過。修正後聚焦100項通過；九套整合411項通過，含聚焦套件，不能相加。分離相容性探測105項通過；分離程式／方法覆核綁定九份檔案及實際測試證據，無阻擋。首次92passed／8fixture setup errors及修正紀錄保留，未修改政策以救測試。

411項測試執行期間55份檔案hash不變；聚焦100項期間68份不變。私有工程封存已保存並實際遠端讀回，CRC、inventory及所有payload hashes通過，見[機器可讀工程狀態](../../claim-evidence-policy/engineering-status.json)與[保存紀錄](../../claim-evidence-policy/persistence.json)。原始歷史trial仍使用原凍結checkout重播，不放寬source hash。

## 結論與下一步

新實驗worker、語義評分、開發案例、外部付費模型呼叫皆為零；Q/D/R效果為null。最新模型比較仍是P3-10的Q=NA、ΔD=+1/3、ΔR=−1/6，完整未改善計數維持五，正式確認啟動零。沒有宣稱勝過Astra或採用於production。

下一唯一工作單元P3-13是新來源框與六案準備：舊兩個240列框已暴露，須先公開固定新框／排除／取得與選案規則，再驗證來源與完整兩步任務，最後另開比較協議。P3-12不是新模型比較，也不重置任何舊實驗預算。

既有每六小時排程已於19:38實際恢復並讀回active；下一設定時間為12/04 00:45（flexible）。這不等於已驗證下一次執行或其繼承環境。
