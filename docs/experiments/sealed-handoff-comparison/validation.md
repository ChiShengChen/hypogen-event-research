# P3-07 驗證、保存與證據界線

日期：2026-12-03（Asia/Taipei）。本頁區分實際執行紀錄、確定性機械驗證及模型評審；完整交付與雜湊通過不等於研究內容獲得獨立真值驗證。

## 已觀察到的原生終局

六份生成回答與兩份匿名評審均由原生 ingest 接受。終局為八次登記、八次實際觀測啟動、八份接受、零失敗、零 pending、零重試，總上限八次已用盡。兩份評審的完成觀測先於原生接受，隨後產生完整 native report。

終局原生 verify 回傳：

```json
{
  "action_contract_version": 2,
  "delivery_complete": true,
  "integrity_verified": true,
  "pending_worker_records": 0,
  "semantic_verified": false
}
```

公開 [execution-public.json](execution-public.json)僅導出聚合值、固定分母、逐項 checks、退步案例數及完整性雜湊。原生報告雖名為 `summary-public.json`，仍含私有案例識別，故原檔留在私有封存，不直接提交公開 Git。

## 事前版本及雜湊

| 項目 | 固定值 |
| --- | --- |
| 公開事前方法 commit | `0a9cea2f45014e63ea2bea518f3d61d3f8b8d835` |
| 公開事前方法 tree | `7e72c60c55fc1fd404134ad20bc22c389b01a34a` |
| 原資料檔 bytes SHA-256 | `ec6a54f844c9f1ef9180bb600b6c909188b8aa98c8d0f7975714c8d71ede81a3` |
| 原生 trial seal | `cd9e7a92b599245731fcf51177efdbb5800467572e69c61be4e0e1978d6a60a7` |
| 同時封存的評審 seal | `118c760f32c8baa47dfc520d11cb54853ecb8be10ecb177cd1f0f598fc37e0ec` |
| handoff helper SHA-256 | `34be31dfba8100a03ce1a474250ea95b60cfb1834f41c72ffd6d21dcea4a6628` |
| 共同工作者模板 SHA-256 | `55f73ffe17115c6c9a6cd7893af43b110de1e3176dc278a413b6b60f62692a35` |

原資料檔 bytes 雜湊與原生 canonical dataset 雜湊衡量不同序列化表示；機器可讀結果分別命名保存，不將兩者混為同一字串。執行封存綁定五十一份原生程式／方法及十二份不重複補充檔，共六十三份；後續公開報告是事後新增，不能改寫五份事前方法檔。第七輪紀錄只可在原文後追加明示的事後段落。

## 控制端收據與原文保存

每個工作包保存 dispatch、manifest、request hash、外部 expected seal、helper／模板版本、實際展開的啟動訊息及模型設定。實際 spawn 觀測與 planned invocation 分開；完成訊息及原始 response 雜湊保存後才接受。每組兩名工作者均完成後才變更原生試驗，避免尚在讀包時推進試驗狀態。

helper 的 range receipts 記錄同一已驗證 buffer 所準備的字元範圍；範圍聯集可作機械核對，但不能證明顯示傳輸完成、完整閱讀、注意力、作業系統隔離或語義真確。讀取器及收據不把工作者自述升格為 provider attestation。

本輪所有原始回答保存，沒有語義重抽、後補答案或改寫原評審。原生 scorer 使用接受的兩份評審資料，按事前固定六案 Q、四案 D、六案 R 及原守門計算。重播只可確定性重算這批既有資料，不可加入新模型評分。

## 分離覆核與抽取後重播

分離執行與數值覆核完成 **36 項檢查、零阻擋**，確認八份接受、四組完成後接受順序、76 份 helper 範圍收據、原始輸出、63 份方法／程式綁定、92 份來源稽核綁定與歷史檔案；兩輪主要數值及 13 項失敗 checks 依既有資料重算一致，未新增語義評分。覆核收據 SHA-256：`b34b5ff2c536901ae2f17d7fdc4b8e9876f7015fcc22096544fb98db8b43138f`。

最終私有封存已實際建立並保存成功：`Hypogen_P307_sealed_handoff_development_replay_20261203.zip`，**222 份 payload、223 個 ZIP 成員、9,469,767 bytes**，SHA-256 為 `2d7b6a6a9010cf511e5df62d13861ac869f37072ac2b8453e07f39bfdb140364`。ZIP CRC、逐檔大小與 manifest 雜湊核對通過；解壓副本使用事前 Git commit 的暫存程式匯出版本執行原生 verify，結果為 complete=true、integrity=true、pending=0、semantic_verified=false。重播沒有模型呼叫、沒有啟用歷史絕對 job 路徑，也沒有新增讀取收據或改寫原試驗。

公開草稿另經分離的 51 項數值／範圍檢查，1,088 個私有標記零命中。草稿覆核包含在封存；封存完成後的最終公開範圍審查、GitHub 讀回與保存收據不可能反向成為該 ZIP 的內容，另行保存。完整保存欄位見 [persistence.json](persistence.json)。

覆核應確認全部八次啟動／完成／接受紀錄、各組完成後才接受的順序、原始 bytes、六十三份綁定、歷史來源與 P3-03／P3-05 檔案保持原狀，以及公開數值與 native summary 相符。抽取副本的重播使用精確已發布 Git 版本，不在原試驗上改寫或重開工作；歷史絕對路徑僅作資料比對，不重新啟動其 handoff reader。

## 工程測試與品質評分分開

[P3-06](../sealed-worker-handoff/validation.md)先前已完成 42 項聚焦測試與九項分離合成檢查；P3-07 沒有修改該 helper 或新增品質程式。這些工程測試的通過不增加實驗案例數，也不證明 Q／D／R 改善。

本輪品質觀察來自兩名全新、同 requested model 的匿名評審，固定正序與反序。不是兩份獨立樣本，也不是獨立人類或外部真值裁定。實際 provider snapshot、推論設定、calls、tokens、費用與推論延遲均未知，保留 null。

本機驗證與分離工作者覆核不等於 GitHub CI；遠端 checks、reviews、head／base 及合併結果須在 PR 發布後另以實際狀態確認。結果未通過事前門檻，不能因工程完整性通過而將正式確認或成功旗標改成 true。
