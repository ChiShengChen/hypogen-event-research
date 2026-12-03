# P3-05 實際驗證與限制

本輪沒有修改凍結生成／評審程式，也沒有把 P3-04 的 260 項工程測試冒充本輪重跑。實際執行與核對如下。

## 事前檢查

- 初始完整性審查 23 項通過：原資料、來源依據、Q／D／任務分母、舊試驗、v2 程式與兩臂相同介面。
- 六份公開事前文件審查 20 項通過：歷史選樣沿用、暴露身分、八次上限、評審參照界線、共同模板與公開內容範圍。
- 實際分派前審查 31 項通過：公開 commit／本機 checkout、六份方法、51 份凍結程式／方法、試驗及 stage-0 封存、八個唯一工作者設定、零既有啟動。

以上是有重疊的工程檢查，不相加成獨立樣本或真值裁定。

## 實際執行與終止

根工作者以已提交的方法執行 `fresh_generation_trial.prepare(..., action_contract_version=2)`，登記兩份 stage-0 分派後啟動兩個新工作者。直接 Astra 工作者回報輸入選取錯誤且沒有回答檔，使用 `record_failure` 記錄；Hypogen 原始回答由 `ingest_generation` 成功接受。

`fresh_generation_trial.verify` 回傳：

```json
{
  "action_contract_version": 2,
  "integrity_verified": true,
  "semantic_verified": false,
  "delivery_complete": false,
  "pending_worker_records": 0
}
```

分離執行審查 31 項通過，重算得到兩次啟動、一接受、一失敗、零評審、零重試；完整設計最少仍需九次，超過八次上限。沒有後續階段、評審包、替換回答或品質分數摘要。

Hypogen 原始 UTF-8 bytes 與 `attempt-raw` 的 response_text 完全一致，原始 SHA-256 為 `12d66fea7f0180f082afb11173d1da944491b4df586be7eef641a3bfe628a9ce`。重播精確重現六案、12 原始／11 發布候選、六 ask／新證據、零第一階段非法行動、一候選 gate 變更。

錯檔讀取的具體動作只有工作者自述；工程審查沒有獨立讀檔軌跡，因此不能聲稱驗證了它讀取的確切歷史檔案。已獨立確認其本輪回答不存在，原 P3-03 的 17 份試驗檔、45 份凍結實作、92 份來源審查綁定檔，以及本輪六份輸入／暴露副本都保持原值。

## 關鍵封存與收據

| 項目 | 識別或 SHA-256 |
| --- | --- |
| 輸出前公開方法 commit | `5c62f8ade2b43f2cb1925faa31881e8b35041102` |
| 試驗封存 | `0afa5e9fe6cd850540851dd49afc93015e0a2972b6473efe663dc8915f691190` |
| 執行／沿用封存 | `8d39c23010b438a34b10151847178ff3ee814db6b32a7cf518997e9adfc5ab1d` |
| 分派前審查收據 | `429fee0184bf76a8330b12062c41f02e2b37b5d9f952b41cd5eb2c716e473481` |
| 執行完整性審查收據 | `b568f02986ba9a5ac8a71ec45dd07f3c619a5573e562cfd2bf38cb53e15385a9` |

新增結果段落後，迭代檔的事前版本以原 commit 讀回比對，不把後補結果冒充輸出前 bytes。其他五份事前方法文件保持原文。封存包的 manifest／CRC 與解壓後重播結果另見 [persistence.json](persistence.json)。
