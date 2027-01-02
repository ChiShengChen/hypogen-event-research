"""Revenue, margins, earnings and share counts from the Taiwanese open data tables."""
from datetime import datetime, timezone
import ssl

import pytest

from research_app import tw_open_data as tw
from research_app.schema import Event

PROFILE_HEAD = ("出表日期,公司代號,公司名稱,公司簡稱,外國企業註冊地國,產業別,普通股每股面額,實收資本額,私募股數,特別股,英文簡稱,已發行普通股數或TDR原股發行股數")
REVENUE_HEAD = ("出表日期,資料年月,公司代號,公司名稱,產業別,營業收入-當月營收,營業收入-上月營收,營業收入-去年當月營收,營業收入-上月比較增減(%),"
                "營業收入-去年同月增減(%),累計營業收入-當月累計營收,累計營業收入-去年累計營收,累計營業收入-前期比較增減(%),備註")
PAR = "新台幣                 10.0000元"
# TSMC's row is the official one for November 2026; the company reported 5,619.07 億元, down 4.3% and up 63.5%.
LISTED = [("2330", "台灣積體電路製造股份有限公司", "台積電", "TSMC", 25932524521), ("9958", "世紀鐵工結構股份有限公司", "世紀鋼", "CSSC", 252987654),
          ("2025", "千興不銹鋼股份有限公司", "千興", "CHSC", 100000000), ("3711", "日月光投資控股股份有限公司", "日月光投控", "ASEH", 4400000000)]
SALES = {"2330": ("半導體業", 561906541, 586890319, 343613802, 5047523834, 3474051751, "-"),
         "9958": ("鋼鐵工業", 1234600, 0, 1000000, 9876000, 11000000, "依工程進度認列, 本月交貨較多。")}


# TSMC's official row for the first nine months of 2026. The company reported a gross margin of 66.8% and 78.75 元 per share.
TSMC = {"營業收入": 3898726974, "營業毛利（毛損）淨額": 2603984766, "營業費用": 309424177, "營業利益（損失）": 2302013957, "營業外收入及支出": 159254586,
        "稅前淨利（淨損）": 2461268543, "所得稅費用（利益）": 418345489, "本期淨利（淨損）": 2042923054, "淨利（淨損）歸屬於母公司業主": 2042106112, "基本每股盈餘（元）": "78.75"}
SHORT = ("營業收入", "營業利益", "營業外收入及支出", "稅後淨利", "基本每股盈餘(元)")


def rows(head, lines):
    """As the site writes them: a byte order mark, a bare header and every value in quotes."""
    return ("\ufeff" + "\r\n".join([head, *(",".join(f'"{v}"' for v in line) for line in lines)])).encode()


def profiles(*companies):
    return rows(PROFILE_HEAD, [("1151222", code, name, short, "－", "24", *(par or [PAR]), "1", "0", "0", english, count) for code, name, short, english, count, *par in companies])


def revenue(**sales):
    return rows(REVENUE_HEAD, [("1151217", "11511", code[-4:], "x", kind, now, last, before, "0", "0", total, earlier, "0", note)
                               for code, (kind, now, last, before, total, earlier, note) in sales.items()])


def statement(quarter="3", **companies):
    """The income statement of ordinary companies, whose column names have full-width brackets."""
    return rows(",".join(["出表日期", "年度", "季別", "公司代號", "公司名稱", *TSMC]),
                [("1151222", "115", quarter, code[-4:], "x", *(figures.get(name, "") for name in TSMC)) for code, figures in companies.items()])


def summary(**companies):
    return rows(",".join(["出表日期", "年度", "季別", "公司代號", "公司名稱", "產業別", *SHORT]), [("1151117", "115", "3", code[-4:], "x", *row) for code, row in companies.items()])


def margins(quarter="3", **companies):
    return rows(",".join(["出表日期", "年度", "季別", "公司代號", tw.GROSS_MARGIN]), [("1151223", "115", quarter, code[-4:], margin) for code, margin in companies.items()])


class Site:
    """The tables as files; a missing one cannot be reached."""

    def __init__(self, **changes):
        self.asked = []
        self.files = {"t187ap03_L": profiles(*LISTED), "t187ap05_L": revenue(**SALES), "t187ap05_O": revenue(**{"5314": ("半導體業", 24500, 23000, 0, 3045, 2000, "")}),
                      "t187ap03_O": profiles(("5314", "世紀民生科技股份有限公司", "世紀*", "MYSON", 45000000, "新台幣                  0.5000元")),
                      "t187ap03_R": profiles(("7907", "錸恩帕斯科技股份有限公司", "錸恩帕斯", "LPST", 30000000)), "t187ap05_R": revenue(),
                      "t187ap06_L_ci": statement(**{"2330": TSMC}), "t187ap06_O_ci": statement(), "t187ap06_U_ci": statement(),
                      **{f"{name}_{market}": make() for name, make in (("t187ap14", summary), ("t187ap17", margins)) for market in "LO"}, **changes}

    def __call__(self, url):
        self.asked.append(url)
        name = url.removeprefix(tw.SITE).removesuffix(".csv")
        if self.files.get(name) is None:
            raise OSError("no route")
        return self.files[name]


def event(text="台積電（2330）宣布擴產"):
    return Event(event_text=text, as_of="2026-12-23T00:00:00+00:00")


def look(text="公告", ticker=None, proposed=(), live=True, **changes):
    added, audit = tw.enrich(event(text), ticker, list(proposed), Site(**changes), live=live)
    return [next(iter(doc.paragraphs.values())) for doc in added.documents], audit


def test_the_paragraphs_agree_with_what_the_company_reported():
    (text, report), audit = look(ticker="2330")
    assert text.startswith("台積電（2330，上市，半導體業）2026 年 11 月營收 5,619.07 億元，月減 4.3%，年增 63.5%。")
    assert "2026 年 1 至 11 月累計 50,475.24 億元，年增 45.3%，平均每月 4,588.66 億元。" in text
    assert "已發行普通股 259.33 億股，每股面額新台幣 10 元。以此計算，稅後淨利每變動 10 億元，每股盈餘約變動 0.0386 元" in text
    assert "公司說明" not in text and "2026-12-17 出表" in text
    assert audit == {"status": "added", "reason": tw.REASONS["added"], "companies": [{"code": "2330", "name": "台積電", "market": "上市", "month": "2026-11", "period": "2026 年前三季"}]}
    assert report.startswith("台積電（2330，上市，半導體業）2026 年前三季損益，年初到 9 月底的累計數：營業收入 38,987.27 億元，營業毛利 26,039.85 億元（毛利率 66.8%），")
    assert "營業利益 23,020.14 億元（營業利益率 59.0%），營業外收支 1,592.55 億元（占營收 4.1%），" in report
    assert "所得稅占稅前淨利 17.0%，歸屬母公司淨利 20,421.06 億元（占營收 52.4%），基本每股盈餘 78.75 元。" in report
    assert "最近兩個月平均每月營收 5,743.98 億元，比前三季的月均 4,331.92 億元高 32.6%。" in report
    assert "這份資料沒有單季，也沒有去年同期的數字。資料來自公開資訊觀測站的綜合損益表，2026-12-22 出表" in report


def test_a_report_only_says_what_it_has():
    built = {"營業收入": 1000000, "營業毛利（毛損）淨額": 200000, "稅前淨利（淨損）": -50000, "所得稅費用（利益）": -1000, "本期淨利（淨損）": 100000, "淨利（淨損）歸屬於母公司業主": 60000, "基本每股盈餘（元）": "-0.38"}
    def report(quarter="3", figures=built, **sales): return look(ticker="9958", t187ap06_L_ci=statement(quarter, **{"9958": figures}), **sales)[0][1]
    text = report()
    assert "稅後淨利有 40.0% 屬於子公司的其他股東" in text and "稅前淨利 -5,000 萬元（占營收 -5.0%）" in text and "基本每股盈餘 -0.38 元" in text
    assert "所得稅" not in text and "營業費用" not in text
    # A statement without subsidiaries leaves the parent's share empty.
    assert "稅後淨利 1.00 億元（占營收 10.0%）" in report(figures=built | {"淨利（淨損）歸屬於母公司業主": ""})
    first = report("1")
    assert "2026 年第一季損益：" in first and "這份資料沒有去年同期的數字" in first and "累計數" not in first
    # One month after the report there is only that month to compare, and before its end there is none.
    october = {"t187ap05_L": revenue(**SALES).replace(b"11511", b"11510")}
    assert "之後一個月的營收 12.35 億元，比前三季的月均 1.11 億元高" in report(**october) and "月均" not in report("4")


def test_companies_outside_the_full_statement_come_from_the_short_tables():
    bank = {"2891": ("金融保險業", 4974714, "--", "--", 1513324, "0.77")}
    listed = profiles(*LISTED, ("2891", "中國信託金融控股股份有限公司", "中信金", "CTBC HOLDING", 19600000000))
    (_, text), audit = look(ticker="2891", t187ap03_L=listed, t187ap14_L=summary(**bank))
    assert "淨收益 49.75 億元，稅後淨利 15.13 億元（占營收 30.4%），基本每股盈餘 0.77 元。" in text and "毛利" not in text and "月均" not in text
    assert "每股盈餘統計，2026-11-17 出表" in text and audit["companies"][0]["period"] == "2026 年前三季"
    # The same tables stand in when the site refuses the full statement, and then nothing is missing.
    test_firm = {"5314": ("半導體業", 13853941, 4333580, 114416, 3553593, "7.49")}
    (_, text), audit = look(ticker="5314", t187ap06_O_ci=b"<html>FOR SECURITY REASONS</html>", t187ap14_O=summary(**test_firm), t187ap17_O=margins(**{"5314": "41.67"}))
    assert "營業毛利 57.73 億元（毛利率 41.7%），營業利益 43.34 億元（營業利益率 31.3%）" in text and "稅前淨利 44.48 億元" in text and "problem" not in audit
    assert "每股盈餘統計與營益分析表，2026-12-23 出表" in text
    # A margin of another quarter is not mixed in.
    (_, text), _ = look(ticker="5314", t187ap14_O=summary(**test_firm), t187ap17_O=margins("2", **{"5314": "41.67"}))
    assert "毛利" not in text and "每股盈餘統計，2026-11-17 出表" in text


def test_the_reader_learns_why_an_emerging_company_has_no_report():
    (text,), audit = look("股票代號：7907")
    assert "最近一期損益表沒有這家公司；興櫃公司只須公布半年報與年報。" in text and audit["companies"][0]["period"] is None and "problem" not in audit
    # Not when the table could not be read.
    (text,), audit = look("股票代號：7907", t187ap06_U_ci=None)
    assert "興櫃公司只須" not in text and "no route" in audit["problem"]


@pytest.mark.parametrize("period, wanted, instead", [
    ("2026 年第一季", "2025 年第四季、2025 年第一季", None),
    ("2026 年上半年", "2026 年第二季、2026 年第一季、2025 年第二季", "2026 年第一季"),
    ("2026 年前三季", "2026 年第三季、2026 年第二季、2025 年第三季", "2026 年上半年"),
    ("2026 年全年", "2026 年第四季、2026 年第三季、2025 年第四季", "2026 年前三季")])
def test_what_the_tables_leave_open_is_the_latest_quarter_alone(period, wanted, instead):
    rows = [{"code": "2330", "name": "台積電", "period": period}, {"code": "2303", "name": "聯電", "period": period}]
    asked = tw.quarter_alone({"companies": rows})
    assert asked["period"] == wanted and asked["question"].startswith("台積電（2330）") and "聯電" not in asked["question"]
    assert (f"改找 {instead}的累計數，兩者相減就是單季。" in asked["question"]) if instead else "累計" not in asked["question"]


def test_nothing_is_asked_without_a_report_of_the_first_company():
    without, other = {"code": "7907", "name": "樂意", "period": None}, {"code": "2303", "name": "聯電", "period": "2026 年前三季"}
    assert [tw.quarter_alone(audit) for audit in (None, {"companies": []}, {"companies": [without, other]})] == [None] * 3


def test_small_and_missing_figures_are_not_forced_into_a_comparison():
    (text,), _ = look(ticker="9958.TW")
    assert "11 月營收 12.35 億元，年增 23.5%。" in text  # Nothing was sold the month before, so there is no monthly change.
    assert "年減 10.2%" in text and "公司說明：依工程進度認列, 本月交貨較多。" in text and "每變動 1 億元，每股盈餘約變動 0.395 元" in text
    (small,), _ = look(ticker="5314")
    assert "11 月營收 2,450 萬元，月增 6.5%。" in small and "4,500 萬股，每股面額新台幣 0.5 元" in small and "上櫃" in small


@pytest.mark.parametrize("text, codes", [
    ("世紀鋼（9958）接獲訂單", ["9958"]), ("世紀鋼(9958-TW)擴廠", ["9958"]), ("Taiwan Semiconductor (TWSE: 2330, NYSE: TSM)", ["2330"]),
    ("股票代號：7907", ["7907"]), ("日月光（3711）與台積電（2330）", ["3711", "2330"]), ("TSMC (2330) expands", ["2330"]), ("2330 TT", ["2330"]),
    ("電話 02-2330-1234，金額 2330 萬元", []), ("本公司（2025）年度計畫", []), ("產品代號 2330", []),
])
def test_codes_count_only_when_written_as_codes_and_never_as_years(text, codes):
    _, audit = look(text)
    assert [row["code"] for row in (audit or {"companies": []})["companies"]] == codes


@pytest.mark.parametrize("code, name, fits", [
    ("5314", "世紀", True), ("9958", "世紀", False), ("9958", "世紀鋼", True), ("2330", "台灣積體電路", True), ("2330", "TSMC", True),
    ("3711", "日月光", True), ("2330", "鴻海", False), ("9999", "台積電", False), ("5314", "世紀民生", True),
])
def test_a_proposed_code_needs_the_name_of_that_company_alone(code, name, fits):
    _, audit = look(proposed=[{"code": code, "name": name}])
    assert audit["status"] == ("added" if fits else "not_found")


def test_the_text_comes_first_and_the_number_of_companies_is_limited():
    crowd = [(str(3000 + n), f"公司{n}股份有限公司", f"名稱{n}", f"NAME{n}", 10**8) for n in range(6)]
    found, audit = look("名稱5（3005）", proposed=[{"code": c, "name": s} for c, _, s, _, _ in crowd], t187ap03_L=profiles(*crowd))
    assert [row["code"] for row in audit["companies"]] == ["3005", "3000", "3001", "3002"] and len(found) == tw.MAX_COMPANIES


def test_nothing_is_downloaded_without_a_sign_of_a_taiwanese_company():
    site = Site()
    assert tw.enrich(event("Apple Inc. (Nasdaq: AAPL) update, up 12% in 2026"), "AAPL", [], site, live=True)[1] is None and site.asked == []
    # Whole tables are fetched, so no address carries the company.
    tw.enrich(event(), "2330", [], site, live=True)
    assert [url.removeprefix(tw.SITE) for url in site.asked] == ["t187ap03_L.csv", "t187ap03_O.csv", "t187ap03_R.csv", "t187ap05_L.csv", "t187ap06_L_ci.csv"]


def test_a_past_event_never_uses_the_latest_tables():
    site, start = Site(), event()
    same, audit = tw.enrich(start, "2330", [], site, live=False)
    assert same is start and audit["status"] == "past" and site.asked == []
    assert tw.enrich(event("（2025）年度計畫"), None, [], site, live=False)[1] is None


def test_every_failure_leaves_the_event_alone_and_says_why():
    everything = {name: None for name in Site().files}
    for ticker, changes, status, words in (("2330", everything, "failed", "no route"), ("1234", {}, "not_found", ""),
                                           ("2330", {"t187ap03_L": "<html>維護中</html>".encode()}, "failed", "missing columns")):
        start = event("公告")
        same, audit = tw.enrich(start, ticker, [], Site(**changes), live=True)
        assert same is start and audit["status"] == status and words in audit.get("problem", "")
    # A year in brackets is no reason to mention a table that was not needed.
    assert look("（2025）年度", **everything)[1] is None


def test_shares_alone_are_better_than_nothing():
    (text,), audit = look(ticker="2330", t187ap05_L=None, t187ap06_L_ci=None)
    assert text.startswith("台積電（2330，上市）已發行普通股") and audit["companies"][0]["month"] is None and "no route" in audit["problem"]
    # Without the sales of the month the report still stands, only the comparison goes.
    (_, report), audit = look(ticker="2330", t187ap05_L=None)
    assert "毛利率 66.8%" in report and "月均" not in report and "no route" in audit["problem"]
    # An unrelated table that failed is not the reader's business.
    assert "problem" not in look(ticker="2330", t187ap03_R=None)[1]


def test_the_certificate_chain_and_the_host_name_are_still_checked(monkeypatch):
    seen = {}
    monkeypatch.setattr(tw, "HTTPSHandler", lambda context: seen.setdefault("context", context) and __import__("urllib.request").request.HTTPSHandler(context=context))
    tw.reader()
    assert seen["context"].verify_mode == ssl.CERT_REQUIRED and seen["context"].check_hostname
    assert not seen["context"].verify_flags & ssl.VERIFY_X509_STRICT


def test_a_long_brief_gets_the_figures_of_the_company_and_of_those_the_search_names(monkeypatch):
    from fastapi.testclient import TestClient
    from research_app import supply_search
    from research_app.api import create_app
    from test_deep_brief import Saved, brief

    site, engine = Site(), Saved(brief(facts="台積電 11 月營收 5,619.07 億元 [E1]。"))
    monkeypatch.setattr(tw, "reader", lambda: site)
    client = TestClient(create_app(object(), engine))
    got = client.post("/events/deep", json={"text": "擴產公告", "ticker": "2330.TW"}).json()
    assert [row["quote"][:12] for row in engine.data["evidence"]] == ["台積電（2330，上市，"] * 2 and got["filings"] is None
    assert "台灣公司公開資料　已從公開資訊觀測站加入月營收、股數與最近一期損益。（台積電 2330，營收到 2026-11，損益到 2026 年前三季）" in got["markdown"]
    assert "程式讀取公開資料表" in got["markdown"] and "財報營收拆分" not in got["markdown"]
    # A private text is never the reason for a download, and a malformed code is refused.
    site.asked.clear()
    assert client.post("/events/deep", json={"text": "台積電（2330）擴產"}).json()["taiwan"] is None and site.asked == []
    assert client.post("/events/deep", json={"text": "x", "ticker": "23300"}).status_code == 422

    def met(store, start, *_, **__):
        rounds = [{"taiwan_companies": [{"code": "9958", "name": "世紀鋼"}]}, {"taiwan_companies": [{"code": "2330", "name": "鴻海"}]}, {}]
        return start.model_copy(update={"as_of": datetime(2026, 12, 23, tzinfo=timezone.utc)}), {"reason": "", "calls": 3, "accepted": 0, "rounds": rounds}

    monkeypatch.setattr(supply_search, "enrich", met)
    asked = {"text": "世紀鋼接獲水下基礎訂單", "public_domains": ["twse.com.tw"], "refine": False}
    got = client.post("/events/deep", json=asked).json()
    assert [row["name"] for row in got["taiwan"]["companies"]] == ["世紀鋼"] and got["filings"] is None
