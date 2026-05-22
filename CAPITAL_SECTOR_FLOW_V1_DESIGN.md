# Capital Sector Flow V1 Design

## 1. Goal

Build the `capital-sector-flow` page as a concept-board-first module with:

- base date switch
- 5/10/15 trading-day window switch
- daily vs window metric switch
- recent 10 trading-day backfill for missing dates
- board-level rankings and trend analysis
- expand-to-limit-up-stock detail
- per-stock seal amount and main fund net flow
- one assigned hottest concept per stock per trade date

This document turns the confirmed product scope into an implementation-ready backend and data design.

## 2. Confirmed Product Rules

- Primary domain: concept boards, not industry boards.
- The top "pull 10" action means: backfill and recompute missing data for the most recent 10 trading days.
- Expanded stock detail must show limit-up stocks plus seal amount.
- A stock that belongs to multiple concepts must be assigned to exactly one hottest concept on that trade date.
- Board-level `inflow` and `outflow` must remain as independent columns.
- Stock-level `main net` is mandatory.

## 3. Current Reuse Map

### 3.1 Existing local modules that can be reused

- `hot_sectors`
  - current project source for concept board names, concept code, leader info, strength label, rank, up/down counts, net flow, turnover
  - good as a raw snapshot source
  - not enough for historical backfill
- `limit_up_stocks`
  - already stores daily limit-up stock detail
  - already includes first limit time, board count, amount, seal amount, reason
- `stock_concept_map`
  - already stores stock-to-concept mapping by date
  - service currently reads only "today" and keeps only recent 7 days
- `news_service` grouping logic
  - already has "group limit-up stocks into hot concepts" logic
  - can be reused as fallback grouping logic

### 3.2 Existing gaps that must not be ignored

- `hot_sectors.limit_up_count` is not reliable for this page because current code uses `up_count` as `limit_up_count`.
- `hot_sectors` is a same-day snapshot table, not a backfillable historical daily board-flow table.
- there is no existing stock-level main fund daily storage
- there is no existing board-level historical `inflow` / `outflow` storage

## 4. Verified External Data Sources

The following sources were verified against official AKShare docs:

### 4.1 Concept board daily quote history

- API: `stock_board_concept_hist_em`
- Source: Eastmoney
- Verified fields:
  - `date`
  - `change_pct`
  - `change_amount`
  - `amount`
  - `turnover_rate`
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_board_concept_hist_em`

### 4.2 Concept board historical fund flow

- API: `stock_concept_fund_flow_hist`
- Source: Eastmoney
- Verified fields:
  - `date`
  - `main_net`
  - `main_net_pct`
  - `super_big_net`
  - `super_big_net_pct`
  - `big_net`
  - `big_net_pct`
  - `medium_net`
  - `medium_net_pct`
  - `small_net`
  - `small_net_pct`
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_concept_fund_flow_hist`

### 4.3 Concept board current and staged flow ranking

- API: `stock_fund_flow_concept`
- Source: Tonghuashun
- Verified fields for `symbol="instant"`:
  - `concept_name`
  - `change_pct`
  - `inflow_amount`
  - `outflow_amount`
  - `net_amount`
  - `company_count`
  - `leader_stock`
  - `leader_change_pct`
- Verified staged windows:
  - `3 day rank`
  - `5 day rank`
  - `10 day rank`
  - `20 day rank`
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_fund_flow_concept`

### 4.4 Board-level concept ranking by main net

- API: `stock_sector_fund_flow_rank`
- Source: Eastmoney
- Use with:
  - `indicator in {"today", "5 day", "10 day"}`
  - `sector_type="concept fund flow"`
- Verified fields:
  - `change_pct`
  - `main_net`
  - `main_net_pct`
  - `super_big_net`
  - `big_net`
  - `medium_net`
  - `small_net`
  - `largest_main_net_stock`
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_sector_fund_flow_rank`

### 4.5 Stock-level daily fund flow history

- API: `stock_individual_fund_flow`
- Source: Eastmoney
- Verified fields:
  - `date`
  - `close`
  - `change_pct`
  - `main_net`
  - `main_net_pct`
  - `super_big_net`
  - `big_net`
  - `medium_net`
  - `small_net`
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_individual_fund_flow`

### 4.6 Stock-level ranked fund flow windows

- API: `stock_individual_fund_flow_rank`
- Source: Eastmoney
- Verified windows:
  - `today`
  - `3 day`
  - `5 day`
  - `10 day`
- Useful for cache warm-up and ranking validation
- Doc:
  - https://akshare.akfamily.xyz/data/stock/stock.html
  - section `stock_individual_fund_flow_rank`

## 5. Field Fidelity Matrix

This page must not mix exact, derived, and blocked fields without labeling them first.

| Page field | Exact from verified source | Derived | Approximate | Blocked |
|---|---|---|---|---|
| concept name | yes | no | no | no |
| concept code | yes | no | no | no |
| daily change pct | yes | no | no | no |
| daily amount | yes | no | no | no |
| daily turnover rate | yes | no | no | no |
| daily main net | yes | no | no | no |
| daily super/big/medium/small nets | yes | no | no | no |
| limit-up stock count | yes | yes, after assignment | no | no |
| assigned hottest concept for stock | no | yes | yes | no |
| stock main net | yes | no | no | no |
| stock seal amount | yes | no | no | no |
| board inflow | current exact via THS, historical not verified | no | possible only with custom source | yes for historical from verified APIs |
| board outflow | current exact via THS, historical not verified | no | possible only with custom source | yes for historical from verified APIs |
| historical leader stock | no | possible from assigned limit-up stock if present | yes | yes for exact all-board daily value |
| historical company count | current exact only | yes from current constituent count | yes | no |

## 6. Recommended V1 Data Strategy

### 6.1 Core board metric

Use `main net` as the canonical board flow metric for all historical daily and window calculations.

Why:

- Eastmoney historical concept fund flow provides exact daily `main net` history.
- stock-level expansion also needs `main net`.
- this keeps daily, window, and stock drill-down on the same metric family.

### 6.2 Current-day enrichment

Use Tonghuashun `stock_fund_flow_concept(symbol="instant")` to enrich current-day concept rows with:

- `inflow_amount`
- `outflow_amount`
- `net_amount`
- `company_count`
- `leader_stock`
- `leader_change_pct`

This should be stored when available, but it does not solve exact historical backfill for `inflow_amount` and `outflow_amount`.

### 6.3 Historical daily board snapshot

For each concept and trade date:

- quote layer:
  - `stock_board_concept_hist_em`
- fund layer:
  - `stock_concept_fund_flow_hist`
- merge key:
  - `concept_name + trade_date`

### 6.4 Limit-up stock detail layer

For each trade date:

- fetch or reuse `limit_up_stocks`
- enrich each limit-up stock with `stock_individual_fund_flow` row for the same trade date
- assign exactly one concept using the hottest concept rule

### 6.5 One hottest concept assignment rule

For each limit-up stock on `trade_date`:

1. load candidate concepts from `stock_concept_map(update_date=trade_date)`
2. intersect with concepts present in `concept_fund_flow_daily` for that trade date
3. rank candidates by:
   - lower board rank first
   - higher daily main net second
   - higher daily change pct third
4. if still tied, use lexicographic concept name as final tie-breaker
5. persist the chosen concept on the stock detail row

Fallback:

- reuse the existing `news_service` concept grouping helper if no exact concept match is found

## 7. Proposed Storage Changes

### 7.1 Keep `hot_sectors` as a raw same-day snapshot table

Do not overload `hot_sectors` as the canonical historical board-flow table.

Reason:

- it was built for same-day concept scanning
- its current `limit_up_count` logic is incorrect for this page
- its schema does not cleanly separate quote history, fund history, and derived page fields

### 7.2 New table: `concept_fund_flow_daily`

Purpose:

- canonical daily concept-level table for this page
- supports backfill, historical query, window aggregation, and page rendering

Suggested fields:

```sql
trade_date DATE not null
concept_name VARCHAR(100) not null
concept_code VARCHAR(20) null
quote_source VARCHAR(50) not null
flow_source VARCHAR(50) not null
change_pct DECIMAL(10, 2) null
change_amount DECIMAL(12, 2) null
amount DECIMAL(20, 2) null
turnover_rate DECIMAL(10, 2) null
main_net DECIMAL(20, 2) null
main_net_pct DECIMAL(10, 2) null
super_big_net DECIMAL(20, 2) null
super_big_net_pct DECIMAL(10, 2) null
big_net DECIMAL(20, 2) null
big_net_pct DECIMAL(10, 2) null
medium_net DECIMAL(20, 2) null
medium_net_pct DECIMAL(10, 2) null
small_net DECIMAL(20, 2) null
small_net_pct DECIMAL(10, 2) null
inflow_amount DECIMAL(20, 2) null
outflow_amount DECIMAL(20, 2) null
net_amount DECIMAL(20, 2) null
company_count INT null
leader_stock VARCHAR(50) null
leader_change_pct DECIMAL(10, 2) null
limit_up_stock_count INT default 0
board_rank INT default 0
backfill_status VARCHAR(20) default 'done'
created_at TIMESTAMP
updated_at TIMESTAMP
```

Keys and indexes:

- unique key: `(trade_date, concept_name)`
- index: `(trade_date, board_rank)`
- index: `(trade_date, main_net)`

### 7.3 Extend existing table: `limit_up_stocks`

Purpose:

- avoid creating a second stock-detail table for the same daily limit-up domain
- persist exact concept assignment and stock-level main net values

Suggested added fields:

```sql
assigned_concept_name VARCHAR(100) null
assigned_concept_code VARCHAR(20) null
assigned_concept_rank INT default 0
assigned_rule VARCHAR(50) null
main_net DECIMAL(20, 2) null
main_net_pct DECIMAL(10, 2) null
super_big_net DECIMAL(20, 2) null
big_net DECIMAL(20, 2) null
medium_net DECIMAL(20, 2) null
small_net DECIMAL(20, 2) null
```

Useful index:

- `(trade_date, assigned_concept_name, board_count, first_limit_time)`

### 7.4 Extend service behavior for `stock_concept_map`

Table change is not required, but service behavior must change:

- support `get_stock_concept_map(update_date=...)`
- keep at least 30 calendar days, not 7
- allow writing mapping rows for a target backfill date

### 7.5 New table: `concept_flow_sync_log`

Purpose:

- track backfill and recompute runs
- page should know whether a date is fully ready or partially ready

Suggested fields:

```sql
id BIGINT primary key
trade_date DATE not null
run_type VARCHAR(20) not null
status VARCHAR(20) not null
concept_total INT default 0
concept_success INT default 0
concept_failed INT default 0
stock_total INT default 0
stock_success INT default 0
stock_failed INT default 0
warning_text TEXT null
started_at DATETIME not null
finished_at DATETIME null
```

## 8. Proposed Backend Services

### 8.1 New service: `ConceptFlowService`

Main responsibilities:

- `backfill_recent_history(end_date, days, force)`
- `sync_trade_date(trade_date, force)`
- `build_concept_daily_rows(trade_date)`
- `assign_limit_up_stocks(trade_date)`
- `build_page_payload(trade_date, window, metric, detail_scope, detail_filter)`
- `get_concept_limit_up_detail(trade_date, concept_name)`

### 8.2 Suggested sync order for one trade date

1. ensure concept universe and concept code mapping
2. build `concept_fund_flow_daily` rows
3. fetch or reuse `limit_up_stocks`
4. enrich stock-level main net
5. assign one hottest concept to each limit-up stock
6. update board-level `limit_up_stock_count`
7. write sync log

## 9. Proposed API Design

### 9.1 Backfill API

`POST /api/v1/concept-flow/backfill`

Request:

```json
{
  "endDate": "2026-05-21",
  "days": 10,
  "force": false
}
```

Response:

```json
{
  "success": true,
  "message": "backfill started or completed",
  "data": {
    "endDate": "2026-05-21",
    "days": 10,
    "tradingDates": ["2026-05-08", "2026-05-11"],
    "completedDates": 8,
    "skippedDates": 2,
    "warnings": []
  }
}
```

### 9.2 Available dates API

`GET /api/v1/concept-flow/dates`

Returns dates that are ready for the page, plus readiness flags.

### 9.3 Page payload API

`GET /api/v1/concept-flow/page?trade_date=YYYY-MM-DD&window=5&metric=daily&detail_scope=all&detail_filter=all`

Recommended response shape:

```json
{
  "meta": {
    "tradeDate": "2026-05-21",
    "window": 5,
    "metric": "daily",
    "dataStatus": "ready",
    "warnings": []
  },
  "summary": {},
  "flip": {},
  "ranking": {},
  "acceleration": {},
  "trend": {},
  "windowTop": [],
  "detailRows": []
}
```

### 9.4 Expand detail API

`GET /api/v1/concept-flow/concepts/{concept_name}/limit-up-stocks?trade_date=YYYY-MM-DD`

Returns:

- assigned limit-up stocks only
- first limit time
- board count
- limit stat
- reason
- seal amount
- stock main net
- amount

## 10. Page Aggregation Rules

### 10.1 Summary cards

- `inCount`: count of boards with `main_net > 0`
- `outCount`: count of boards with `main_net < 0`
- `flatCount`: count of boards with `main_net = 0`
- `netTotal`: sum of `main_net`
- `netDelta`: current `netTotal - previous_day netTotal`
- `concentration`: `top3 positive main_net / total positive main_net`
- `strongLines`: count of boards where:
  - current `main_net > 0`
  - window sum `main_net > 0`
  - current `change_pct > 0`

### 10.2 Flip

- `turnPositive`: previous day `main_net < 0` and current day `main_net > 0`
- `turnNegative`: previous day `main_net > 0` and current day `main_net < 0`

### 10.3 Acceleration

- `acceleration = current_day main_net - previous_day main_net`

### 10.4 Window top

- `windowSum = sum(main_net over selected window)`

### 10.5 Limit-up board definition

A board is a `limit-up board` if it has at least one assigned limit-up stock on that trade date.

## 11. Known Hard Dependencies

### 11.1 Exact historical board inflow and outflow

This is the main unresolved requirement.

What is verified:

- current and staged THS concept pages expose `inflow`, `outflow`, `net`

What is not verified from current AKShare-covered sources:

- exact daily historical `inflow`
- exact daily historical `outflow`

Therefore:

- exact historical backfill for board `inflow` and `outflow` is blocked if the implementation must stay inside the currently verified source set
- solving it requires one of:
  - a direct custom scraper for historical Tonghuashun concept pages or APIs
  - another verified vendor source
  - product acceptance of null or approximate values for backfilled historical dates

### 11.2 Exact historical leader stock for every concept

Verified historical sources do not provide an exact daily leader stock for every concept.

Possible fallback:

- use assigned limit-up stock with highest board count and earliest first limit time
- or keep empty for historical dates with no qualified stock

## 12. Recommended Build Order

1. add `concept_fund_flow_daily`
2. extend `limit_up_stocks`
3. extend `stock_concept_map` retention and dated query support
4. implement `ConceptFlowService.sync_trade_date`
5. implement `ConceptFlowService.backfill_recent_history`
6. implement page payload API
7. wire front-end page to real APIs
8. decide how to solve exact historical board `inflow` and `outflow`

## 13. Short Conclusion

The page can be implemented with high confidence for:

- concept daily history
- concept daily `main net`
- recent 10 trading-day backfill
- stock-level seal amount
- stock-level main net
- one hottest concept assignment

The exact blocker is:

- exact historical board `inflow` and `outflow` are not available from the currently verified source set

If exact historical `inflow` and `outflow` remain mandatory, the next implementation phase must include a custom source strategy instead of only reusing the current repository data flow.
