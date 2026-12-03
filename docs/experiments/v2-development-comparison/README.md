# P3-05：v2 開發比較的實際執行結果

**本輪交付不完整，尚無有效的 Hypogen／Astra Q、D、R 比較。** 實際啟動兩個 stage-0 工作者：直接 Astra 工作者回報選錯歷史請求、未交付本輪回答；Hypogen 回答成功接受。依原八次總啟動上限，完整交付至少需要九次，已停止新分派。

Hypogen 的已接受第一階段包含六案、12 個原始候選、11 個發布候選、六次合法 ask／新證據收據、零非法行動。這些是單臂單階段流程觀察，沒有經過品質／深度盲評，不能推論優於 Astra。

| 文件 | 用途 |
| --- | --- |
| [事前計畫](plan.md)、[協議](protocol.json)、[共同交付規則](worker-delivery.md) | 在任何本輪實驗輸出前提交的方法與八次上限 |
| [公式](formulas.md)、[參考](references.md) | 固定 Q 六案、D 四案、R 六案及全部舊／新守門 |
| [完成紀錄](report.md)、[衍生狀態](execution-public.json) | 實際兩次啟動、失敗來源及不可比較的界線 |
| [驗證](validation.md)、[封存](persistence.json) | 原始 bytes、版本、來源與不完整重播 |

事前方法 commit：`5c62f8ade2b43f2cb1925faa31881e8b35041102`。資料是明示重用的六個已暴露開發案例；原選樣的 output_blind 只描述 P3-03 當時選樣。P3-03 的兩次失敗與本輪失敗均保留。
