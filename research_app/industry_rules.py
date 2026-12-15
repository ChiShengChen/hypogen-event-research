"""Conditional probes for a particular economic relationship.

A route describes a possible mechanism, never an assertion about a named company.
Each test has a matched comparison, a rival and a second check for attribution.
"""

from dataclasses import dataclass, replace
import re
from unicodedata import normalize


@dataclass(frozen=True)
class Probe:
    label: str
    axis: str
    question: str
    rival: str
    metric: str
    positive: str
    other: str
    cross_check: str
    flip: str
    source: str


PROBES = {
    "supply": Probe(
        "上游採購",
        "second_order",
        "相對原排程，上游實際交付會增加嗎？",
        "客戶可先動用舊庫存，新增需求未必形成新採購。",
        "同產品對應交付量減原排程量",
        "上調交付假設，另查認列",
        "撤回新增交付假設，核對庫存",
        "核對買方耗用量與賣方出貨，排除備貨及其他客戶。",
        "新增認列量乘單位貢獻超過備料及擴產成本，上游營益才增加。",
        "供應商出貨說明、買方庫存附註",
    ),
    "demand": Probe(
        "下游客戶",
        "timing",
        "下游客戶驗收是否落後原部署計畫？",
        "買方可調整採購批次，實際投產時點仍不變。",
        "同一專案實際驗收日減原訂日",
        "將相關收入移至驗收期，先核對合約",
        "維持原時程，查是否只改變下單批次",
        "對照客戶投產里程碑與供應商收入認列政策。",
        "遞延毛利超過同期可提前驗收的替補毛利，當期獲利才減少。",
        "客戶投產公告、交付與驗收說明",
    ),
    "shared_buyer": Probe(
        "共用客戶",
        "second_order",
        "兩家供應商的交付是否隨同一客戶的排程同步變動？",
        "同一客戶有多條產品線，兩筆採購可能不共用專案或預算。",
        "另一供應商對同客戶同專案的實際交付量減原計畫",
        "追查共同專案增量，另查分單",
        "撤回同步受惠假設，查庫存或排程",
        "核對兩邊採購案、產品世代及單套用量。若為同一料號，另查是否有分單轉移。",
        "各自只計入已交付且可認列的新增毛利，扣除備貨和驗證成本。",
        "共同客戶採購案及兩家供應商的交付紀錄",
    ),
    "shared_supplier": Probe(
        "共用供應商",
        "bottleneck",
        "兩家買方是否競用同一條受限的產線或同一批關鍵材料？",
        "同一供應商可用不同工廠或料號供貨，產能不一定互相排擠。",
        "另一買方同一受限資源的實際到貨日減原訂到貨日",
        "檢查交期是否受分配限制",
        "撤回共同短缺造成的遞延",
        "比對廠區、規格、交期與供應配額，再核對替代來源和安全庫存。",
        "因缺料少交的產品貢獻大於替代供應及延後交付可補回的毛利時，營益才下降。",
        "供應商分配政策及兩端買方到貨紀錄",
    ),
    "peer": Probe(
        "同業對照",
        "mix",
        "兩者是否真的進入同一客戶、同一規格的採購名單？",
        "產品分類相似，製程或用途卻不同。",
        "同一規格、同採購案共同入圍家次",
        "只升級為替代候選，仍需客戶分單紀錄",
        "完整名單沒有交集時，維持同業對照",
        "先核對產品世代和認證，再查實際分配。同業身分不能推定轉單。",
        "只有分單後可認列的增量貢獻超過認證成本，才有新增利潤。",
        "買方完整招標、相容性或認證名單",
    ),
    "transfer": Probe(
        "訂單移轉",
        "substitution",
        "原供應受限後，買方有沒有把同規格的既有訂單改配給其他合格廠商？",
        "買方可等復工或消耗庫存，新供應商的成長也可能來自別的客戶。",
        "同一訂單由原廠改配並交付的數量",
        "僅計入已改配並交付部分",
        "在完整配置紀錄下撤回轉單增量",
        "交叉核對原廠減單、替代廠資格與新交付，扣除客戶新增需求。",
        "移轉量乘每單貢獻大於趕工與切換成本，承接方才受益。",
        "採購變更公告與兩端交貨說明",
    ),
    "substitute": Probe(
        "產品替代",
        "substitution",
        "新方案是否吃掉了原產品在同一批客戶中的用量？",
        "新方案用於新增需求，沒有取代舊品既有用量。",
        "原客群舊品基準用量減改用後同用途用量",
        "列為替代候選，查轉用方向",
        "保留新增需求解釋",
        "比對未切換客群趨勢，區分同品牌降級、外部替代與需求收縮。",
        "新產品毛利須超過流失舊品毛利與新增支出，整體利益才增加。",
        "產品別銷量、分群留存或通路調查",
    ),
    "niche": Probe(
        "同一預算競爭",
        "mix",
        "不同產品是否在爭奪同一買方、同一用途的有限預算？",
        "兩者可能由不同部門採購，或新方案使用追加預算。",
        "固定用途預算內新方案支出占比相對原計畫的變化",
        "追查被擠出的品項",
        "降低排擠假設權重",
        "對照同一批買方的預算總額與舊品支出，排除純擴編。",
        "新增份額帶來的貢獻須大於折扣與拓客費，搶到預算才會增利。",
        "採購預算、決標清單與分項財報",
    ),
    "technology": Probe(
        "跨技術替代",
        "substitution",
        "扣除遷移成本後，不同技術能否在同樣品質下取代原方案？",
        "新技術只適合部分場景，仍需要舊方案配合。",
        "等品質下舊方案單位總成本減新方案含遷移的單位總成本",
        "支持轉換誘因，另查實際部署",
        "撤回成本驅動的替代假設",
        "核對可移轉工作占比、實際切換量和既有長約。",
        "全期可移轉量乘單位節省超過未攤銷舊資產損失，轉換才增利。",
        "同工作負載測試、部署公告與折舊附註",
    ),
    "complement": Probe(
        "互補需求",
        "second_order",
        "新方案每套配套用量變化，會讓配套廠商的總需求反而增加嗎？",
        "新方案用量或良率改善足以抵銷裝機增長。",
        "新舊方案合計配套耗用量減原計畫耗用量",
        "上調配套用量，待查供應份額",
        "取消配套需求同步上修",
        "以各方案裝機量乘單套用量加總，扣除庫存變化，核對供應份額。",
        "新增出貨貢獻超過降價損失與固定投入，配套商才增利。",
        "規格文件、裝機統計及供應商出貨說明",
    ),
    "integration": Probe(
        "垂直整合",
        "unit_cost",
        "客戶轉向自製後，原供應商的毛利有多少真的留在客戶端？",
        "外購減少，卻新增研發、代工、報廢及閒置負擔。",
        "等效產出下可避免的外購支出減自製全部增量成本",
        "上調自製淨節省假設",
        "撤回靠自製增利的假設",
        "核對實際替代量、良率與利用率。避免重複扣除已費用化的研發。",
        "替代量乘每單可避免成本差須超過新增固定投入與閒置損失。",
        "採購承諾、研發費用、資本支出及折舊附註",
    ),
    "bargaining": Probe(
        "議價與利潤分配",
        "price",
        "即使沒有大規模轉單，替代選項能否迫使原供應商讓價？",
        "折扣來自市場行情或採購規模，與替代威脅無關。",
        "同規格可比客戶成交價變化減該買方成交價變化",
        "將額外折讓列入買方節省候選",
        "取消額外議價折讓假設",
        "同時核對採購量、服務及綁約條款，排除量折和品質差。",
        "留在原廠的數量乘額外折讓須超過維持第二方案的成本。",
        "公開採購合約與可比標案的單價",
    ),
    "bottleneck": Probe(
        "瓶頸轉移",
        "bottleneck",
        "新增產能是否被其他環節的交期卡住？",
        "完工後延遲可能是客戶需求不足而主動放慢。",
        "具名配套就緒日減原訂投產日",
        "調低本期可用產能",
        "撤回該環節造成的時程折減",
        "另查未履約訂單與實際利用率，確認確有需求等待。",
        "錯過交付的貢獻加閒置成本大於可節省費用時，擴產拖累當期獲利。",
        "許可與接通紀錄、工期及投產公告",
    ),
    "rebound": Probe(
        "需求反彈",
        "volume",
        "單位成本下降帶來的需求增長，能否讓原方案總用量也上升？",
        "新增使用量全由新方案承接，原方案仍縮量。",
        "市場總工作量乘原方案份額後的用量減原基準用量",
        "保留份額下滑但絕對量增加的情境",
        "排除原方案淨增量情境",
        "對照實際使用量、同口徑價格與付款客戶，排除促銷及免費試用。",
        "新增貢獻須覆蓋舊客降價損失與擴容費用。",
        "服務用量公布、計價表與分部業績",
    ),
    "outsourcing": Probe(
        "委外分工",
        "second_order",
        "自研哪些環節仍須外包，哪一類廠商能取得新增設計收入？",
        "內部團隊包辦設計，或只有一次性開發案而未量產。",
        "同專案已驗收的外部設計服務收入減原計畫",
        "僅計入可對應的服務貢獻",
        "排除這筆新增服務收入",
        "查買方合作公告與承包方驗收時程，分開一次性費用和量產分潤。",
        "外包新增收入扣除工程人力與驗證成本後為正才會增利。",
        "雙方合作公告、設計服務商專案說明",
    ),
    "allocation": Probe(
        "利潤重新分配",
        "price",
        "漲價後由誰留住增收，通路或合作方是否拿走更多分潤？",
        "標價提高但通路抽成、補貼與客戶流失也同步增加。",
        "相同客群每戶扣除通路及補貼後的實收變化",
        "上調留存客群單戶貢獻",
        "撤回單戶實收成長假設",
        "對照直營和通路的實收、會員留存及方案組合。",
        "留存戶實收增量須超過流失戶原貢獻及新增服務成本。",
        "費率條款、合作方案與收入認列附註",
    ),
    "inventory": Probe(
        "通路補庫",
        "second_order",
        "經銷商的終端銷售有多少會變成向原廠追加的訂單？",
        "經銷商用存貨滿足零售，原廠出貨仍會落後。",
        "同區同型號原廠交付經銷商數量減通路零售量",
        "查核補庫是否帶動原廠認列",
        "下調補庫貢獻，查是否仍在去庫存",
        "用期初與期末庫存核對出貨、退貨及零售差額，另查經銷商折讓。",
        "補庫毛利須覆蓋促銷與舊機跌價損失。",
        "經銷商庫存週數、零售與批發數據",
    ),
    "renewal": Probe(
        "合約流向",
        "second_order",
        "合約到期後，原客戶有多少業務改交其他承包商？",
        "客戶自行處理或總需求下滑，原廠失去的量未必流向同業。",
        "同客戶同範圍確認由其他承包商接手的業務量",
        "僅追蹤可對應的承接量",
        "保留客戶自營或縮量解釋",
        "比對原合約規模、新合約實際交付與客戶自營量，區分得標及履約。",
        "新增收入扣除履約成本須高於擴充網路和人力的成本。",
        "原客戶採購公告與新承包商履約說明",
    ),
    "cascade": Probe(
        "跨層傳導",
        "second_order",
        "終端需求的變化能否穿過中間商，傳到這一層？",
        "中間商庫存、分單或替代料吸收了變化。",
        "沿該路徑可歸因的末端出貨量減原計畫",
        "上調末端交付情境，逐層核對",
        "移除末端增量，檢查中間庫存",
        "逐段核對單位用量、採購份額、庫存及交期。任何一段斷開即停止外推。",
        "末端新增交付量乘單位貢獻須超過額外成本，不能逐層加總營收。",
        "各層供應商出貨說明與交易對手庫存",
    ),
}


# A technology-specific route changes the unit and the economic boundary too.
# Neither the incumbent GPU, the ASIC architecture nor a supplier is an observed fact.
CHIP_PATHS = {
    "substitute": (["外購 GPU"], "同一批工作負載"),
    "niche": (["ASIC 與 GPU"], "同一筆推論算力預算"),
    "technology": (["專用晶片與通用 GPU"], "同延遲、精度與吞吐的推論"),
    "complement": (["運算晶片", "HBM 與先進封裝"], "新舊方案的配套總量"),
    "bottleneck": (["伺服器部署", "資料中心", "電力、散熱與網路"], "可供使用的運算容量"),
    "integration": (["雲端商與晶片供應商"], "等效算力的自製與外購"),
    "outsourcing": (["晶片團隊", "外部設計服務商"], "晶片設計委外"),
    "bargaining": (["原 GPU 供應商"], "同規格 GPU 採購條款"),
    "rebound": (["推論服務使用者", "GPU 供應商"], "降本後的推論量與 GPU 份額"),
    "supply": (["上游晶圓代工廠"], "新舊晶片合計投片量"),
}

CHIP_RULES = {
    "substitute": replace(
        PROBES["substitute"],
        question="同一批工作負載消耗的外購 GPU 時數會減少嗎？",
        metric="相同任務、品質及請求量下，原計畫 GPU 時數減實際 GPU 時數",
        cross_check="比較未遷移的工作負載，排除軟體優化。另查有沒有取消訂單或釋出長約。",
        source="雲端商部署揭露、分流測試與採購承諾附註",
        flip="只有能取消或轉用的外購支出才算節省，須扣除遷移成本與閒置損失。",
    ),
    "niche": replace(
        PROBES["niche"],
        question="ASIC 和 GPU 會爭同一筆推論預算，還是分別承接新增與既有工作？",
        flip="若預算共用，須比較同樣服務收入下兩種方案的增量成本。",
    ),
    "technology": replace(
        PROBES["technology"], question="固定延遲、精度與吞吐量後，專用晶片每次推論省下的成本夠支付遷移費嗎？"
    ),
    "complement": replace(
        PROBES["complement"],
        question="即使少買 GPU，兩種晶片合計需要的 HBM 容量還會增加嗎？",
        metric="各方案部署數乘單套 HBM 容量後的合計，減原計畫容量",
        cross_check="先確認新晶片是否使用 HBM。另以封裝規格、每套封裝數和良率獨立核算先進封裝需求。",
    ),
    "bottleneck": replace(
        PROBES["bottleneck"], question="電力、散熱或網路哪一項會先延後資料中心的實際投產？"
    ),
    "integration": replace(
        PROBES["integration"],
        question="扣掉研發、良率損失、折舊與閒置成本，雲端商能把多少外購支出轉成自己的營業利益？",
    ),
    "outsourcing": replace(
        PROBES["outsourcing"], question="哪些設計或驗證工作會委外，服務商拿到的是一次性費用還是量產分潤？"
    ),
    "bargaining": replace(
        PROBES["bargaining"], question="即使 GPU 採購量不減，雲端商能否談到比其他同規模客戶更低的淨價？"
    ),
    "rebound": replace(
        PROBES["rebound"],
        question="推論降價帶來的新增工作，能否讓 GPU 使用占比下降、總時數反而上升？",
        metric="各類工作請求量乘 GPU 承接比例與每次 GPU 時數，加總後減原計畫時數",
        cross_check="分開計算工作量增長、分流和效率變化。再查利用率及可用存量能否吸收增量。",
        flip="既有閒置算力用盡且出現新增採購後，才能估 GPU 廠新增交付貢獻。",
    ),
    "supply": replace(
        PROBES["supply"],
        question="把 GPU 訂單可能減少的量也算進去，晶圓代工廠的總投片量還會增加嗎？",
        metric="同一代工廠新舊晶片合計投片量減原計畫",
        cross_check="逐一查核代工來源、晶片面積、良率和庫存。沒有共同代工廠時分開估算。",
    ),
}


def role_routes(text):
    """Screen for mechanisms in input text. No inferred firm or qualification."""
    text = normalize("NFKC", text).casefold()

    def has(pattern):
        return bool(re.search(pattern, text))

    make = has(
        r"自研|自製|自行研發|自主研發|自行設計|垂直整合|自行生產|in[- ]house|own (?:ai |custom )?(?:chip|silicon)|insourc"
    )
    chip = has(r"晶片|芯片|加速器|(?<![a-z])(?:chips?|gpu|asic|accelerators?|silicon)(?![a-z])")
    ai = chip and has(
        r"雲端|雲服務|推論|算力|人工智慧|(?<![a-z])(?:ai|cloud|inference|accelerator|gpu|asic)(?![a-z])"
    )
    shift = has(r"取代|替代|轉單|代替|substitut|replac")
    peer = has(r"競爭|競品|市占|competit")
    launch = has(r"推出|新品|發表|新款|新方案|launch|introduc|unveil") and has(
        r"產品|方案|晶片|設備|電視|訂閱|服務|手機|品牌|型號|車款|product|chip|service|model"
    )
    allocation = has(
        r"斷供|停產|停線|停工|轉單|缺貨|限產|第二供應商|供應合約到期|停供|短缺|supply disruption|outage|shortage|second sourc"
    )
    capacity = has(r"擴產|設廠|新廠|製造廠|增產|興建|新產能|新工廠|new (?:plant|factory)|capacity expansion")
    fees = has(r"漲價|調價|提價|新月費|月費|年費|price (?:increase|hike)|membership fee")
    if has(r"未自研|無意自研|不會自研|否認自研|無意自行研發|not developing its own"):
        make = False
    if make and ai:
        for kind, (tail, product) in CHIP_PATHS.items():
            yield kind, tail, product
    elif make or shift or launch or allocation:
        yield "substitute", ["原產品與替代方案"], "同用途的既有客群"
        yield "niche", ["不同解法的提供者"], "同一客戶的用途預算"
        if make or has(r"技術|製程|路線|電動|燃油|取代|technology|replace"):
            yield "technology", ["新舊技術路線"], "符合相同服務要求的工作"
    elif peer or fees:
        yield "niche", ["不同解法的提供者"], "同一客戶的用途預算"
    if not (make and ai):
        if make:
            yield "integration", ["自製部門與原供應商"], "同品質的自製與外購"
            yield "outsourcing", ["研發團隊", "外部設計服務商"], "自研計畫的委外範圍"
        if make or allocation or shift:
            yield "bargaining", ["原供應商"], "替代選項出現前後的採購條款"
        if has(r"降價|成本下降|降本|price cut|lower cost"):
            yield "rebound", ["服務使用者", "原方案供應商"], "降本後的總用量與供應份額"
        if capacity or allocation or make or has(r"採購|拉貨|供應商|supplier|procurement"):
            yield "supply", ["上游零組件或設備商"], "實際採購與交付"
    if has(r"通路庫存|經銷商庫存|dealer inventor"):
        yield "inventory", ["通路與原廠"], "零售、出貨與存貨"
    if has(r"合約到期|contract expir"):
        yield "renewal", ["原客戶", "其他承包商"], "合約到期後的同範圍業務"
    if capacity or allocation or has(r"驗收|交貨|交付|deliver"):
        yield "demand", ["下游客戶或通路"], "客戶驗收與部署"
    if allocation:
        yield "transfer", ["受影響買方", "備選供應商"], "原訂單的分配及認列"
    if capacity or allocation:
        yield "bottleneck", ["產能計畫", "關鍵配套"], "新增產能的到位時間"
    if fees or has(r"抽成|分潤|commission"):
        yield "allocation", ["通路或合作方"], "相同方案的實收"
