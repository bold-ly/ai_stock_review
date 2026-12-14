"""Browser acceptance against a local frontend with deterministic API fixtures."""

import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright


ORIGIN = os.getenv("ANOMALY_UI_URL", "http://127.0.0.1:4173").rstrip("/")
DISCLAIMER = "注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。"
STOCKS = {"600001": "样本甲", "920113": "样本乙", "000001": "样本丙"}
TABS = {"similar": ("相似异动历史", "相似样本窗口", 1), "stock": ("个股历史异动", "个股样本窗口", 2),
        "sector": ("板块历史表现", "行业样本窗口", 3)}


def event(code, rank):
    return {"id": code, "code": code, "name": STOCKS[code], "time": "10:00", "rank": rank,
            "amountYi": 12, "changePct": 5.3, "anomalyType": "价格异动", "anomalyTypeKey": "price",
            "triggerRule": "合成测试样本"}


def review(code, deep=False):
    return {"isDeepAi": deep, "generatedAt": "2026-12-14 10:00:00", "disclaimer": DISCLAIMER,
            "summary": f"{'深度研判' if deep else '数据速览'}-{code}", "coreDrivers": ["已核对量价"],
            "riskWarnings": ["价格波动"], "operationNotes": ["观察数据时间"]}


def detail(code, tab):
    _, title, metric = TABS[tab]
    return {
        "stock": {"code": code, "name": STOCKS[code], "sector": "核心板块", "price": 10.5,
                  "preClose": 10, "changePct": 5, "changeAmount": 0.5},
        "intraday": {"times": ["09:30", "15:00"], "prices": [10, 10.5], "volumes": [100, 125],
                     "markers": [], "preClose": 10},
        "classification": {"resultLabel": "价格异动", "attentionLevel": "常规跟踪", "primaryType": "price",
                           "types": [{"key": "price", "name": "价格异动", "desc": "测试", "active": True}]},
        "reasonAnalysis": {"triggerReason": f"原因-{code}", "newsSummary": "测试公告", "newsItems": [],
                           "credibilityScore": 70, "credibilityLevel": "较高", "credibilityDetail": "测试分项",
                           "capitalBehavior": {"mainNetInflowYi": 1, "mainInflowRatioPct": 5, "largeOrderSummary": "测试"}},
        "sectorLinkage": {"topSectors": [{"name": name, "changePct": 4} for name in ("核心板块", "胶囊甲", "胶囊乙")],
                          "relatedSectors": [], "relatedStocks": [{"code": "000002", "name": f"联动-{code}", "changePct": 5}]},
        "historyTracking": {"subjectName": STOCKS[code], "titleSuffix": title, "periodLabel": "合成 10 日",
                            "similarCount": metric, "avgPerformance": {"nextDayPct": metric, "day3Pct": 2, "day5Pct": 3},
                            "chart": {"xLabels": ["T", "T+1"], "currentSeries": [0, metric], "avgSeries": [0, 1]},
                            "cases": [{"date": "2026-12-11", "anomalyType": title, "dayPct": metric,
                                       "nextDayPct": metric, "day3Pct": metric, "remark": "fixture"}]},
        "aiReview": review(code),
    }


def fulfill(route, data):
    route.fulfill(json={"success": True, "data": data})


@pytest.fixture(scope="session")
def browser():
    url = urlsplit(ORIGIN)
    if url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.scheme not in {"http", "https"}:
        pytest.fail("ANOMALY_UI_URL must point to the local frontend")
    with sync_playwright() as playwright:
        channel = os.getenv("ANOMALY_BROWSER_CHANNEL")
        instance = playwright.chromium.launch(**({"channel": channel} if channel else {}))
        try:
            yield instance
        finally:
            instance.close()


class AppFixture:
    def __init__(self, page):
        self.page = page
        self.queries = []
        self.pending = {}
        self.defer = set()
        self.ai_deep = True
        self.empty = False
        self.radar_empty = False

    def handle(self, route):
        url = urlsplit(route.request.url)
        local = urlsplit(ORIGIN)
        if (url.scheme, url.netloc) != (local.scheme, local.netloc):
            route.abort()
            return
        if not url.path.startswith("/api/"):
            route.continue_()
            return
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        endpoint = url.path.rsplit("/", 1)[-1]
        self.queries.append((endpoint, query))
        if endpoint == "overview":
            page = int(query.get("page", 1))
            if self.empty:
                rows, count = [], 0
            elif query.get("keyword") or query.get("market") == "BJ":
                rows, count = [event("920113", 1)], 1
            else:
                rows = [event("600001", 1), event("920113", 2)] if page == 1 else [event("000001", 3)]
                count = 3
            data = {"events": rows, "totalCount": count, "page": page, "hasMore": count == 3 and page == 1,
                    "defaultCode": rows[0]["code"] if rows else "", "tradingStatus": "交易中",
                    "tradeTime": "2026-12-14 10:00:00"}
            key = f"overview:{page}"
        elif endpoint == "detail":
            code, tab = query["code"], query["history_tab"]
            data, key = detail(code, tab), f"detail:{code}:{tab}"
        elif endpoint == "sector-stocks":
            sector = query["sector"]
            data = {"relatedStocks": [{"code": "000002", "name": f"领涨-{sector}", "changePct": 3}],
                    "sectorAnomalyStats": {"totalChanges": 7, "mainNetInflowWan": 10000}}
            key = f"sector:{sector}"
        elif endpoint == "ai-review":
            code = route.request.post_data_json["code"]
            data, key = review(code, self.ai_deep), f"ai:{code}"
        elif endpoint == "report":
            body = route.request.post_data_json
            assert body["format"] == "markdown"
            data = {"filename": "fixture.md", "content": f"# 测试报告 {body['code']}\n{DISCLAIMER}"}
            key = "report"
        elif endpoint == "severe-monitor":
            data = {"updateTime": "2026-12-11 15:45:00", "cards": [
                {"code": "920113", "name": "监控样本乙", "rangeDeviation": 80, "redlineProgress": 80,
                 "redlinePct": 100, "distanceToRedline": 20, "todayChange": 5, "status": "warning",
                 "reason": "预警样本", "window": "10日周期", "benchmarkName": "样本指数"},
            ]}
            key = endpoint
        elif endpoint in {"monitor-pool", "radar-rank"}:
            rows = [
                {"code": "920113", "name": "监控样本乙", "maxDeviation": 80, "abnormalCount": 3,
                 "endDate": "2026-12-16", "reason": "预警样本"},
            ]
            if endpoint == "radar-rank" and self.radar_empty:
                rows = []
            data = {"total": len(rows), "updateTime": "2026-12-11 15:45:00", "list": rows}
            key = endpoint
        elif url.path == "/api/v1/auth/me":
            data, key = {"id": 1, "username": "fixture", "role": "user", "vip_level": 0}, endpoint
        else:
            data, key = {}, endpoint
        if key in self.defer:
            self.pending[key] = (route, data)
        else:
            fulfill(route, data)

    def release(self, key):
        route, data = self.pending.pop(key)
        self.defer.remove(key)
        fulfill(route, data)

    def release_and_render(self, key, endpoint):
        with self.page.expect_response(lambda response: endpoint in response.url) as late:
            self.release(key)
        late.value.finished()
        self.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")

    def workbench(self):
        self.page.goto(f"{ORIGIN}/anomaly-workbench")
        expect(self.page.locator(".wb-stock-headline")).to_contain_text("样本甲")


@pytest.fixture
def ui(browser, request):
    theme, width = getattr(request, "param", ("tech", 1440))
    context = browser.new_context(viewport={"width": width, "height": 900}, service_workers="block")
    context.add_init_script(f"""
        localStorage.setItem('auth_token', 'fixture-local-only');
        localStorage.setItem('auth_user', JSON.stringify({{id: 1, username: 'fixture', role: 'user'}}));
        localStorage.setItem('stock-theme', {json.dumps(theme)});
    """)
    if hasattr(context, "route_web_socket"):
        context.route_web_socket("**/*", lambda ws: ws.close())
    page = context.new_page()
    fixture = AppFixture(page)
    context.route("**/*", fixture.handle)
    try:
        yield fixture
    finally:
        context.close()


def test_filters_and_load_more(ui):
    ui.workbench()
    page = ui.page
    page.get_by_role("button", name=re.compile("加载更多")).click()
    expect(page.locator("#wb-panel-1 .wb-table tbody tr")).to_have_count(3)
    expect(page.get_by_role("button", name=re.compile("加载更多"))).to_have_count(0)
    search = page.get_by_placeholder(re.compile("搜索股票代码"))
    search.fill("920113")
    with page.expect_response(lambda res: "keyword=920113" in res.url):
        search.press("Enter")
    expect(page.locator(".wb-stock-headline")).to_contain_text("样本乙")
    page.locator(".wb-market-select").click()
    with page.expect_response(lambda res: "market=BJ" in res.url):
        page.get_by_role("option", name="北交所").click()
    assert [q["page"] for name, q in ui.queries if name == "overview"][-2:] == ["1", "1"]
    with page.expect_response(lambda res: "quick_filter=pct_gte_5" in res.url):
        page.get_by_role("button", name="涨幅 ≥ 5%").click()
    page.get_by_role("button", name=re.compile("自定义筛选")).click()
    dialog = page.get_by_role("dialog", name="自定义异动筛选")
    minimum = dialog.get_by_role("spinbutton").first
    minimum.fill("5")
    minimum.press("Tab")
    with page.expect_response(lambda res: "min_pct=5" in res.url):
        dialog.get_by_role("button", name="应用筛选").click()
    query = [q for name, q in ui.queries if name == "overview"][-1]
    assert query.items() >= {"market": "BJ", "keyword": "920113", "page": "1", "min_pct": "5"}.items()


def test_six_panels_history_and_reverse_sector_response(ui):
    ui.workbench()
    page = ui.page
    for number in range(1, 7):
        page.locator(".wb-step-item").nth(number - 1).click()
        expect(page.locator(f"#wb-panel-{number}")).to_have_class(re.compile("is-highlighted"))
    for tab, title, value in TABS.values():
        page.get_by_role("button", name=tab).click()
        expect(page.locator(".wb-history-chart-title")).to_contain_text(title)
        expect(page.locator("#wb-panel-5 .stats-count strong")).to_contain_text(f"{value} 例")
    ui.defer.add("sector:胶囊甲")
    with page.expect_request(lambda req: "sector-stocks" in req.url):
        page.locator(".wb-sector-pill").filter(has_text="胶囊甲").click()
    page.locator(".wb-sector-pill").filter(has_text="胶囊乙").click()
    expect(page.get_by_role("button", name=re.compile("领涨-胶囊乙"))).to_be_visible()
    ui.release_and_render("sector:胶囊甲", "sector-stocks")
    assert [q["exclude_code"] for name, q in ui.queries if name == "sector-stocks"] == ["600001", "600001"]
    expect(page.get_by_role("button", name=re.compile("领涨-胶囊乙"))).to_be_visible()


def test_card_six_deep_fallback_report_and_disclaimer(ui, tmp_path):
    ui.workbench()
    page = ui.page
    panel = page.locator("#wb-panel-6")
    expect(panel.get_by_text("数据速览（非AI生成）", exact=True)).to_be_visible()
    button = panel.get_by_role("button", name="AI深度研判", exact=True)
    button.click()
    expect(panel.get_by_text("AI深度研判结果", exact=True)).to_be_visible()
    expect(panel.get_by_text(DISCLAIMER, exact=True)).to_be_visible()
    ui.ai_deep = False
    button.click()
    expect(panel.get_by_text("数据速览（非AI生成）", exact=True)).to_be_visible()
    panel.get_by_role("button", name="生成复盘报告").click()
    expect(page.locator(".wb-report-pre")).to_contain_text(f"# 测试报告 600001\n{DISCLAIMER}")
    page.get_by_role("dialog").locator(".el-dialog__headerbtn").click()
    with page.expect_download() as download:
        panel.get_by_role("button", name="导出", exact=True).click()
    path = Path(tmp_path) / download.value.suggested_filename
    download.value.save_as(path)
    assert path.suffix == ".md" and DISCLAIMER in path.read_text(encoding="utf-8")


def test_stock_switch_does_not_show_previous_stock_ai(ui):
    ui.workbench()
    page = ui.page
    ui.defer.add("ai:600001")
    with page.expect_request(lambda req: req.url.endswith("/ai-review")):
        page.get_by_role("button", name="AI深度研判", exact=True).click()
    page.locator("#wb-panel-1 tbody tr").filter(has_text="样本乙").locator(".col-time").click()
    expect(page.locator(".wb-stock-headline")).to_contain_text("样本乙")
    ui.release_and_render("ai:600001", "/ai-review")
    expect(page.get_by_role("button", name="AI深度研判", exact=True)).not_to_have_class(re.compile("is-loading"))
    expect(page.locator("#wb-panel-6 .ai-block-text")).to_have_text("数据速览-920113")


def test_previous_stock_capsule_does_not_overwrite_new_detail(ui):
    ui.workbench()
    page = ui.page
    ui.defer.add("sector:胶囊甲")
    with page.expect_request(lambda req: "sector-stocks" in req.url):
        page.locator(".wb-sector-pill").filter(has_text="胶囊甲").click()
    page.locator("#wb-panel-1 tbody tr").filter(has_text="样本乙").locator(".col-time").click()
    expect(page.locator(".wb-stock-headline")).to_contain_text("样本乙")
    ui.release_and_render("sector:胶囊甲", "sector-stocks")
    expect(page.locator("#wb-panel-4")).to_contain_text("联动-920113")


def test_empty_overview_stays_empty_after_pending_detail_finishes(ui):
    ui.workbench()
    page = ui.page
    ui.defer.add("detail:920113:similar")
    with page.expect_request(lambda req: "/detail?code=920113" in req.url):
        page.locator("#wb-panel-1 tbody tr").filter(has_text="样本乙").locator(".col-time").click()
    ui.empty = True
    page.get_by_role("button", name="刷新", exact=True).click()
    expect(page.get_by_text("暂无符合条件的异动事件", exact=True)).to_be_visible()
    ui.release_and_render("detail:920113:similar", "/detail?")
    expect(page.locator(".wb-stock-headline")).to_have_count(0)


def test_radar_chart_recovers_after_empty_response(ui):
    page = ui.page
    page.goto(f"{ORIGIN}/anomaly-monitor")
    chart = page.locator(".radar-chart-canvas canvas")
    expect(chart.first).to_be_visible()
    ui.radar_empty = True
    page.locator(".anomaly-monitor .refresh-btn").click()
    expect(chart).to_have_count(0)
    ui.radar_empty = False
    page.locator(".anomaly-monitor .refresh-btn").click()
    expect(chart.first).to_be_visible()


@pytest.mark.parametrize("ui", [("tech", 1440), ("minimal", 1440), ("tech", 390), ("minimal", 390)], indirect=True)
def test_responsive_charts_and_monitor_archive(ui, request):
    theme, width = request.node.callspec.params["ui"]
    ui.workbench()
    page = ui.page
    expect(page.locator("html")).to_have_attribute("data-theme", theme)
    expect(page.locator(".wb-intraday-chart canvas").first).to_be_visible()
    expect(page.locator(".wb-history-chart canvas").first).to_be_visible()
    assert page.locator(".wb-topbar").bounding_box()["width"] <= width
    page.goto(f"{ORIGIN}/anomaly-monitor")
    expect(page.locator(".update-time")).to_contain_text("2026-12-11 15:45:00")
    expect(page.get_by_text("10日红线 (+100%)", exact=True)).to_be_visible()
    expect(page.locator(".radar-chart-canvas canvas").first).to_be_visible()
