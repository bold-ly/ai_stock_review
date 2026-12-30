<template>
  <el-drawer
    :model-value="visible"
    :size="ntDrawerSize"
    :with-header="false"
    destroy-on-close
    class="nt-detail-drawer"
    :class="{ 'is-resizing-drawer': isNtResizing }"
    @close="$emit('close')"
  >
    <DrawerResizeHandle
      side="right"
      :active="isNtResizing"
      :value="ntDrawerWidth"
      :min="ntMinWidth"
      :max="ntMaxWidth"
      label="拖拽调整国家队详情侧栏宽度"
      @resize-start="startNtResize"
      @reset="resetNtWidth"
      @keydown="handleNtResizeKeydown"
    />
    <div v-if="detail" class="nt-drawer-shell">
      <header class="nt-drawer-head">
        <div class="nt-drawer-title-wrap">
          <div class="nt-drawer-label">{{ detail.label }}</div>
          <h2 class="nt-drawer-title">{{ detail.title }}</h2>
        </div>
        <div class="nt-drawer-nav">
          <el-button
            v-if="canRefreshIntraday"
            size="small"
            type="warning"
            plain
            :loading="refreshLoading"
            @click="$emit('refresh')"
          >
            ↻ 刷新盘中
          </el-button>
          <template v-if="hasListNav">
            <el-button size="small" :disabled="detail.index <= 0" @click="$emit('step', -1)">← 上一条</el-button>
            <span class="nt-drawer-idx">{{ detail.index + 1 }} / {{ detail.list.length }}</span>
            <el-button size="small" :disabled="detail.index >= detail.list.length - 1" @click="$emit('step', 1)">
              下一条 →
            </el-button>
          </template>
          <el-button size="small" @click="$emit('close')">关闭 ✕</el-button>
        </div>
      </header>

      <div class="nt-drawer-body">
        <!-- 0. 盘中全量宽基明细视图 -->
        <template v-if="detail.type === 'intraday'">
          <div v-if="detail.data.settled" class="nt-notice">
            {{ detail.data.note }}
          </div>
          <template v-else>
            <div class="nt-notice nt-intraday-note">
              {{ detail.data.note }}
            </div>

            <div class="nt-drawer-grid4">
              <div class="nt-mini-card">
                <div class="nt-mini-lbl">盘中行情时刻</div>
                <div class="nt-mini-val nt-mini-sm">
                  {{ detail.data.tradeDate }} · {{ detail.data.quoteTime || '实时' }}
                </div>
                <div class="nt-mini-sub">份额已结算至 {{ detail.data.settledDate }}</div>
              </div>
              <div class="nt-mini-card">
                <div class="nt-mini-lbl">样本实时成交额</div>
                <div class="nt-mini-val nt-mini-sm num">{{ fmtNum(detail.data.totalTurnover, 2, ' 亿') }}</div>
                <div class="nt-mini-sub">20日均额合计 {{ fmtNum(detail.data.avg20TotalTurnover, 2, ' 亿') }}</div>
              </div>
              <div class="nt-mini-card">
                <div class="nt-mini-lbl">放量异动 (≥2.0x)</div>
                <div class="nt-mini-val nt-mini-sm num" :class="{ rise: detail.data.volSpikeCount > 0 }">
                  {{ detail.data.volSpikeCount }} 只
                </div>
                <div class="nt-mini-sub">实时成交 / 近20日日均</div>
              </div>
              <div class="nt-mini-card">
                <div class="nt-mini-lbl">IOPV 折溢价 (>0.15%)</div>
                <div class="nt-mini-val nt-mini-sm num">
                  <span class="rise">{{ detail.data.premiumSpikeCount }} 溢</span>
                  <span class="sep"> / </span>
                  <span class="fall">{{ detail.data.discountCount }} 折</span>
                </div>
                <div class="nt-mini-sub">相对实时参考净值</div>
              </div>
            </div>

            <div class="nt-intraday-toolbar">
              <el-select v-model="intradayIdx" size="small" style="width: 120px">
                <el-option label="全部指数" value="全部" />
                <el-option v-for="idx in detail.data.indices || []" :key="idx" :label="idx" :value="idx" />
              </el-select>
              <el-radio-group v-model="intradayFilter" size="small">
                <el-radio-button label="all">全部 ({{ (detail.data.rows || []).length }})</el-radio-button>
                <el-radio-button label="vol">放量 ≥2.0x</el-radio-button>
                <el-radio-button label="prem">折溢价异动</el-radio-button>
              </el-radio-group>
              <el-input
                v-model="intradayQuery"
                size="small"
                clearable
                placeholder="搜索代码或名称"
                style="width: 150px"
              />
            </div>

            <el-table
              :data="filteredIntradayRows"
              size="small"
              border
              max-height="460"
              :row-class-name="() => 'nt-click-row'"
              @row-click="(row) => $emit('open-etf', row.code)"
            >
              <el-table-column label="宽基 ETF" min-width="148" fixed="left">
                <template #default="{ row }">
                  <div class="nt-table-etf">
                    <span class="nt-link">{{ row.name }}</span>
                    <span class="nt-table-sub">{{ row.code }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="idx" label="指数" width="84" />
              <el-table-column label="现价 / 涨跌" width="112" align="right" sortable sort-by="changePct">
                <template #default="{ row }">
                  <div class="num" :class="(row.changePct || 0) >= 0 ? 'rise' : 'fall'">
                    <b>{{ fmtNum(row.price, 3) }}</b>
                    <div class="nt-table-sub" :class="(row.changePct || 0) >= 0 ? 'rise' : 'fall'">
                      {{ signVal(row.changePct) }}%
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="实时成交(亿)" width="106" align="right" sortable sort-by="turnover">
                <template #default="{ row }">
                  <span class="num">{{ fmtNum(row.turnover, 2) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="20日均额(亿)" width="106" align="right" sortable sort-by="avg20Turnover">
                <template #default="{ row }">
                  <span class="num">{{ fmtNum(row.avg20Turnover, 2) }}</span>
                </template>
              </el-table-column>
              <el-table-column label="20日量比" width="96" align="right" sortable sort-by="volRatio">
                <template #default="{ row }">
                  <span class="num" :class="{ rise: row.isVolSpike, 'nt-bold': row.isVolSpike }">
                    {{ row.volRatio != null ? `${row.volRatio.toFixed(2)}x` : '—' }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="IOPV 折溢价" width="106" align="right" sortable sort-by="premium">
                <template #default="{ row }">
                  <div class="num">
                    <span :class="row.premium == null ? '' : (row.premium >= 0 ? 'rise' : 'fall')">
                      {{ row.premium == null ? '—' : `${signVal(row.premium)}%` }}
                    </span>
                    <div v-if="row.iopv != null" class="nt-table-sub">IOPV {{ row.iopv.toFixed(3) }}</div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="昨净流入(亿)" width="104" align="right" sortable sort-by="lastSettledFlow">
                <template #default="{ row }">
                  <span class="num" :class="(row.lastSettledFlow || 0) >= 0 ? 'rise' : 'fall'">
                    {{ row.lastSettledFlow == null ? '—' : signVal(row.lastSettledFlow) }}
                  </span>
                </template>
              </el-table-column>
            </el-table>

            <div class="nt-mini-sub">
              提示：点击任意宽基行，可直接穿透查看该标的「今日盘中 vs 近20日成交额对比」及「T-1 历史份额趋势」。
            </div>
          </template>
        </template>

        <!-- 1. ETF 深度详情 -->
        <template v-else-if="detail.type === 'etf'">
          <div class="nt-chip-row">
            <el-tag size="small" type="primary">{{ detail.data.code }}</el-tag>
            <el-tag size="small" type="info">{{ detail.data.idx }}</el-tag>
            <el-tag size="small" effect="plain">{{ detail.data.style }}</el-tag>
            <el-tag size="small" type="warning" effect="plain">业务日 {{ detail.data.date }}</el-tag>
          </div>

          <div v-if="detail.data.intraday" class="nt-block-card nt-intraday-card">
            <div class="nt-block-head">
              <div class="nt-block-title" style="margin-bottom: 0">
                今日盘中实时快照（{{ detail.data.intradayTradeDate }} {{ detail.data.intradayQuoteTime || '实时' }}）
              </div>
              <div class="nt-chip-row">
                <el-tag v-if="detail.data.intraday.isVolSpike" size="small" type="danger">放量异动</el-tag>
                <el-tag v-if="detail.data.intraday.isPremiumAnomaly" size="small" type="warning">IOPV 折溢价异动</el-tag>
                <el-tag size="small" type="info" effect="plain">份额盘后披露</el-tag>
              </div>
            </div>

            <div class="nt-drawer-grid4" style="margin-top: 8px">
              <div class="nt-mini-card nt-inner-card">
                <div class="nt-mini-lbl">实时价格 / 涨跌</div>
                <div class="nt-mini-val nt-mini-sm num" :class="(detail.data.intraday.changePct || 0) >= 0 ? 'rise' : 'fall'">
                  {{ fmtNum(detail.data.intraday.price, 3) }}
                  <small>({{ signVal(detail.data.intraday.changePct) }}%)</small>
                </div>
              </div>
              <div class="nt-mini-card nt-inner-card">
                <div class="nt-mini-lbl">今日成交额</div>
                <div class="nt-mini-val nt-mini-sm num">
                  {{ fmtNum(detail.data.intraday.turnover, 2, ' 亿') }}
                </div>
                <div class="nt-mini-sub">20日均额 {{ fmtNum(detail.data.intraday.avg20Turnover, 2, ' 亿') }}</div>
              </div>
              <div class="nt-mini-card nt-inner-card">
                <div class="nt-mini-lbl">实时 20日量比</div>
                <div class="nt-mini-val nt-mini-sm num" :class="{ rise: detail.data.intraday.isVolSpike }">
                  {{ detail.data.intraday.volRatio != null ? `${detail.data.intraday.volRatio.toFixed(2)}x` : '—' }}
                </div>
              </div>
              <div class="nt-mini-card nt-inner-card">
                <div class="nt-mini-lbl">IOPV / 折溢价</div>
                <div class="nt-mini-val nt-mini-sm num" :class="(detail.data.intraday.premium || 0) >= 0 ? 'rise' : 'fall'">
                  {{ signVal(detail.data.intraday.premium) }}%
                </div>
                <div class="nt-mini-sub">IOPV {{ fmtNum(detail.data.intraday.iopv, 4) }}</div>
              </div>
            </div>

            <div class="nt-mini-sub num" style="margin-top: 8px">
              今开 {{ fmtNum(detail.data.intraday.openPrice, 3) }} ·
              最高 {{ fmtNum(detail.data.intraday.highPrice, 3) }} ·
              最低 {{ fmtNum(detail.data.intraday.lowPrice, 3) }} ·
              昨收 {{ fmtNum(detail.data.intraday.prevClose, 3) }} ·
              振幅 {{ fmtNum(detail.data.intraday.amplitudePct, 2, '%') }}
            </div>
          </div>

          <div v-if="turnoverChartLabels.length" class="nt-block-card">
            <div class="nt-block-title">
              {{ detail.data.intraday ? '近 20 日成交额与今日盘中对比（亿元）' : '近 20 日成交额趋势（亿元）' }}
            </div>
            <NtDualAxisChart
              :labels="turnoverChartLabels"
              :series="[{ name: '成交额', type: 'bar', values: turnoverChartValues, color: '#f59e0b' }]"
              left-unit="亿"
              :height="165"
            />
          </div>

          <div class="nt-drawer-grid2">
            <div class="nt-mini-card">
              <div class="nt-mini-lbl">已清算日估算规模 / 份额变化（{{ detail.data.date }}）</div>
              <div class="nt-mini-val" :class="detail.data.flow >= 0 ? 'rise' : 'fall'">
                {{ detail.data.flow == null ? '—' : signVal(detail.data.flow) + ' 亿' }}
                <small v-if="detail.data.delta != null">({{ signVal(detail.data.delta) }} 亿份)</small>
                <small v-else-if="detail.data.flowStatus === 'needs_review'">待核验</small>
              </div>
            </div>
            <div class="nt-mini-card">
              <div class="nt-mini-lbl">已清算日量比 / {{ detail.data.premiumSource === 'nav' ? '收盘净值折溢价' : detail.data.premiumSource === 'iopv' ? 'IOPV 折溢价' : '折溢价' }}</div>
              <div class="nt-mini-val">
                <span>{{ detail.data.volRatio != null ? `${Number(detail.data.volRatio).toFixed(2)}x` : '—' }}</span>
                <span class="sep"> / </span>
                <span :class="(detail.data.premium || 0) >= 0 ? 'rise' : 'fall'">{{ detail.data.premium == null ? '—' : signVal(detail.data.premium) + '%' }}</span>
              </div>
            </div>
          </div>

          <div class="nt-block-card">
            <div class="nt-block-title">历史份额趋势（亿份）</div>
            <NtDualAxisChart
              :labels="detail.data.shareDates"
              :series="[{ name: '总份额', values: detail.data.shareValues, color: '#2563eb' }]"
              left-unit="亿份"
              :height="190"
            />
          </div>

          <div class="nt-block-card">
            <div class="nt-block-title">已清算日原始计算记录（{{ detail.data.date }}）</div>
            <el-table :data="etfRecordRows" size="small" border>
              <el-table-column prop="k" label="字段" width="175" />
              <el-table-column prop="v" label="数值" />
            </el-table>
          </div>

          <div class="nt-block-card">
            <div class="nt-block-title">当日关联信号</div>
            <div v-if="detail.data.relatedSignals.length" class="nt-sig-list">
              <div
                v-for="s in detail.data.relatedSignals"
                :key="s.id"
                class="nt-sig-item"
                @click="$emit('open-signal', s.id)"
              >
                <div>
                  <span class="nt-link">{{ s.type }}</span>
                  <span class="nt-sig-val">{{ s.value }}</span>
                </div>
                <el-tag size="small" :type="s.resonanceCount >= 2 ? 'danger' : 'warning'">
                  {{ s.resonanceCount >= 2 ? '多重共振' : '信号' }}
                </el-tag>
              </div>
            </div>
            <el-empty v-else description="当日无触发信号" :image-size="48" />
          </div>

          <div class="nt-drawer-actions">
            <el-button type="primary" size="small" @click="$emit('jump', 'etf', { idx: detail.data.idx, code: '' })">
              查看同指数 ETF
            </el-button>
            <el-button size="small" @click="$emit('jump', 'institutions', { idx: detail.data.idx, code: detail.data.code })">
              查看公开持仓
            </el-button>
          </div>
        </template>

        <!-- 2. 市场规则信号详情（3 子 Tab） -->
        <template v-else-if="detail.type === 'signal'">
          <div class="nt-chip-row">
            <el-tag size="small" type="info">{{ detail.data.date }}</el-tag>
            <el-tag size="small" type="warning">{{ detail.data.value }}</el-tag>
            <el-tag v-if="detail.data.resonanceCount >= 2" size="small" type="danger">多重共振</el-tag>
            <el-button
              size="small"
              :type="watched ? 'primary' : 'default'"
              plain
              @click="$emit('toggle-watch', detail.data.id)"
            >
              {{ watched ? '已关注' : '加入关注' }}
            </el-button>
          </div>

          <el-radio-group v-model="signalTab" size="small" style="margin-bottom: 12px">
            <el-radio-button label="rule">触发依据</el-radio-button>
            <el-radio-button label="history">历史验证</el-radio-button>
            <el-radio-button label="related">关联对象</el-radio-button>
          </el-radio-group>

          <template v-if="signalTab === 'rule'">
            <div class="nt-notice">{{ detail.data.rule }}</div>
            <el-table :data="signalRuleRows" size="small" border style="margin-bottom: 12px">
              <el-table-column prop="k" label="触发字段" width="175" />
              <el-table-column prop="v" label="数值" />
            </el-table>
            <div class="nt-block-card">
              <div class="nt-block-title">{{ detail.data.code }} 近 20 日份额变化率(%)</div>
              <NtDualAxisChart
                :labels="detail.data.rateDates"
                :series="[{ name: '份额变化率', type: 'bar', values: detail.data.rateValues }]"
                left-unit="%"
                :height="180"
              />
            </div>
          </template>

          <template v-else-if="signalTab === 'history'">
            <div class="nt-notice">
              匹配历史记录 {{ detail.data.historyMatches }} 条；严格使用研究时点前已完整发生的样本，杜绝未来函数。
            </div>
            <el-table :data="detail.data.historyStats" size="small" border>
              <el-table-column prop="window" label="窗口" width="70" />
              <el-table-column prop="samples" label="样本" width="60" align="right" />
              <el-table-column label="平均收益" align="right">
                <template #default="{ row }">
                  <span :class="(row.avgReturn || 0) >= 0 ? 'rise' : 'fall'">
                    {{ row.avgReturn != null ? `${signVal(row.avgReturn)}%` : '—' }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="中位数" align="right">
                <template #default="{ row }">
                  {{ row.medianReturn != null ? `${signVal(row.medianReturn)}%` : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="正收益比" align="right">
                <template #default="{ row }">
                  {{ row.winRate != null ? `${row.winRate}%` : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="平均超额" align="right">
                <template #default="{ row }">
                  {{ row.avgExcess != null ? `${signVal(row.avgExcess)}%` : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="平均最大回撤" align="right">
                <template #default="{ row }">
                  <span class="fall">{{ row.avgMaxDd != null ? `${signVal(row.avgMaxDd)}%` : '—' }}</span>
                </template>
              </el-table-column>
            </el-table>
          </template>

          <template v-else>
            <div class="nt-block-card">
              <div class="nt-block-title">同指数关联 ETF（{{ detail.data.idx }}）</div>
              <div class="nt-sig-list">
                <div
                  v-for="item in detail.data.sameIndexEtfs"
                  :key="item.code"
                  class="nt-sig-item"
                  @click="$emit('open-etf', item.code)"
                >
                  <span class="nt-link">{{ item.name }}</span>
                  <span class="nt-sig-val">{{ item.code }}</span>
                </div>
              </div>
            </div>
            <div class="nt-drawer-actions">
              <el-button type="primary" size="small" @click="$emit('jump', 'etf', { idx: detail.data.idx, code: '' })">
                同指数资金分析
              </el-button>
              <el-button size="small" @click="$emit('jump', 'institutions', { idx: detail.data.idx, code: '' })">
                公开机构持仓
              </el-button>
            </div>
          </template>

          <div class="nt-notice" style="margin-top: 12px">
            此信号仅描述市场量价与份额现象，无法确认国家队账户参与。
          </div>
        </template>

        <!-- 3. 报告期持仓快照 -->
        <template v-else-if="detail.type === 'holding'">
          <div class="nt-chip-row">
            <el-tag size="small" type="primary">{{ detail.data.periodLabel }}</el-tag>
            <el-tag size="small">{{ detail.data.change }}</el-tag>
            <el-tag size="small" type="success" effect="plain">官方定期披露</el-tag>
          </div>

          <div class="nt-drawer-grid2">
            <div class="nt-mini-card">
              <div class="nt-mini-lbl">
                本期披露数量 / {{ detail.data.isETF ? '占总份额比' : '占流通股比' }}
              </div>
              <div class="nt-mini-val">
                {{ detail.data.shares != null ? Number(detail.data.shares).toFixed(2) : '—' }}
                <small>({{ detail.data.ratio != null ? `${detail.data.ratio.toFixed(1)}%` : '—' }})</small>
              </div>
            </div>
            <div class="nt-mini-card">
              <div class="nt-mini-lbl">较上期数量变化（仅可比披露）</div>
              <div class="nt-mini-val" :class="(detail.data.delta || 0) >= 0 ? 'rise' : 'fall'">
                {{ detail.data.delta != null ? signVal(detail.data.delta) : '—' }}
              </div>
            </div>
          </div>

          <div class="nt-block-card">
            <div class="nt-block-title">官方披露证据记录</div>
            <el-table :data="holdingRecordRows" size="small" border>
              <el-table-column prop="k" label="字段" width="160" />
              <el-table-column prop="v" label="记录" />
            </el-table>
            <div v-if="detail.data.sourceUrl" style="margin-top: 8px; font-size: 12px">
              <a :href="detail.data.sourceUrl" target="_blank" rel="noopener noreferrer" class="nt-link">
                查看官方披露原件 ↗
              </a>
            </div>
          </div>

          <div class="nt-notice">持仓缺失不等于零；退出披露名单不等于完全清仓。</div>

          <div class="nt-drawer-actions">
            <el-button
              v-if="detail.data.isETF"
              type="primary"
              size="small"
              @click="$emit('jump', 'etf', { code: detail.data.code, idx: detail.data.industry, query: '', dir: '全部' })"
            >
              进入 ETF 市场数据
            </el-button>
            <el-button
              v-else
              type="primary"
              size="small"
              @click="triggerStockDiagnosis(detail.data.code, detail.data.name)"
            >
              打开个股详情
            </el-button>
          </div>
        </template>

        <!-- 4. 共同持有对象清单 -->
        <template v-else-if="detail.type === 'common'">
          <div v-if="detail.data.items.length" class="nt-sig-list">
            <div
              v-for="item in detail.data.items"
              :key="item.code"
              class="nt-sig-item"
              @click="$emit('open-holding', `${detail.data.kind}:${item.code}:${item.firstInst}`)"
            >
              <div>
                <span class="nt-link">{{ item.name }}</span>
                <span class="nt-sig-val">{{ item.instsText }}</span>
              </div>
              <el-tag size="small" type="primary" effect="plain">共同持有</el-tag>
            </div>
          </div>
          <el-empty v-else description="当前筛选下无共同持有对象" :image-size="52" />
        </template>

        <!-- 5. 历史事件详情 -->
        <template v-else-if="detail.type === 'event'">
          <div class="nt-chip-row">
            <el-tag size="small" type="info">{{ detail.data.event.date }}</el-tag>
            <el-tag size="small" type="primary">{{ detail.data.event.type }}</el-tag>
            <el-tag size="small" effect="plain">{{ detail.data.event.idx }}</el-tag>
          </div>

          <div v-if="detail.data.impact" class="nt-block-card">
            <div class="nt-block-title">事件后指数表现 vs 基准 {{ detail.data.impact.benchmark }}</div>
            <NtDualAxisChart
              :labels="detail.data.impact.chartLabels"
              :series="[
                { name: detail.data.impact.targetIdx, type: 'line', color: '#2563d9', values: detail.data.impact.targetValues },
                { name: `基准 ${detail.data.impact.benchmark}`, type: 'line', color: '#7c3aed', values: detail.data.impact.benchmarkValues },
              ]"
              left-unit="%"
              :height="170"
            />
            <el-table :data="detail.data.impact.windows" size="small" border style="margin-top: 8px">
              <el-table-column prop="window" label="窗口" width="66" />
              <el-table-column label="标的收益" align="right">
                <template #default="{ row }">
                  <span v-if="row.targetReturn == null" class="nt-sig-val">待观察</span>
                  <span v-else :class="row.targetReturn >= 0 ? 'rise' : 'fall'">{{ signVal(row.targetReturn) }}%</span>
                </template>
              </el-table-column>
              <el-table-column label="超额收益" align="right">
                <template #default="{ row }">
                  <span v-if="row.excessReturn == null" class="nt-sig-val">待观察</span>
                  <span v-else :class="row.excessReturn >= 0 ? 'rise' : 'fall'">{{ signVal(row.excessReturn) }}%</span>
                </template>
              </el-table-column>
              <el-table-column label="最大回撤" align="right">
                <template #default="{ row }">
                  <span v-if="row.maxDrawdown == null" class="nt-sig-val">待观察</span>
                  <span v-else class="fall">{{ signVal(row.maxDrawdown) }}%</span>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <div v-if="detail.data.event.signalId" class="nt-drawer-actions">
            <el-button type="primary" size="small" @click="$emit('open-signal', detail.data.event.signalId)">
              查看触发依据
            </el-button>
          </div>

          <div v-if="detail.data.similar" class="nt-block-card">
            <div class="nt-block-title">历史同类研究（匹配 {{ detail.data.similar.matchCount }} 条）</div>
            <el-table :data="detail.data.similar.stats" size="small" border>
              <el-table-column prop="window" label="窗口" width="66" />
              <el-table-column prop="samples" label="样本" width="56" align="right" />
              <el-table-column label="平均收益" align="right">
                <template #default="{ row }">
                  <span :class="(row.avgReturn || 0) >= 0 ? 'rise' : 'fall'">
                    {{ row.avgReturn != null ? `${signVal(row.avgReturn)}%` : '—' }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="中位数" align="right">
                <template #default="{ row }">
                  {{ row.medianReturn != null ? `${signVal(row.medianReturn)}%` : '—' }}
                </template>
              </el-table-column>
              <el-table-column label="正收益比" align="right">
                <template #default="{ row }">
                  {{ row.winRate != null ? `${row.winRate}%` : '—' }}
                </template>
              </el-table-column>
            </el-table>
          </div>
        </template>

        <!-- 6. 口径 / 规则数据字典 -->
        <template v-else-if="detail.type === 'dict'">
          <el-table :data="dictRows" size="small" border>
            <el-table-column prop="k" label="指标 / 规则" width="150" />
            <el-table-column prop="v" label="定义与口径说明" />
          </el-table>
          <div class="nt-notice" style="margin-top: 12px">{{ detail.data.notice }}</div>
        </template>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch, inject, onMounted, onBeforeUnmount } from 'vue'
import NtDualAxisChart from './NtDualAxisChart.vue'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: ntDrawerWidth,
  drawerSize: ntDrawerSize,
  isResizing: isNtResizing,
  minWidth: ntMinWidth,
  maxWidth: ntMaxWidth,
  startResize: startNtResize,
  resetWidth: resetNtWidth,
  handleResizeKeydown: handleNtResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_nt_detail',
  defaultWidth: 760,
  minWidth: 520,
  maxWidth: 1280,
  side: 'right',
})

const props = defineProps({
  visible: { type: Boolean, default: false },
  detail: { type: Object, default: null },
  watched: { type: Boolean, default: false },
  refreshLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'step', 'refresh', 'open-etf', 'open-signal', 'open-holding', 'toggle-watch', 'jump'])
const openStockDiagnosis = inject('openStockDiagnosis', null)
const signalTab = ref('rule')
const intradayIdx = ref('全部')
const intradayFilter = ref('all')
const intradayQuery = ref('')

const triggerStockDiagnosis = (code, name) => {
  if (typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, name)
  }
}

watch(
  () => props.detail?.data?.id,
  () => {
    signalTab.value = 'rule'
  }
)

watch(
  () => [props.visible, props.detail?.type],
  ([vis, typ]) => {
    if (vis && typ === 'intraday') {
      intradayIdx.value = '全部'
      intradayFilter.value = 'all'
      intradayQuery.value = ''
    }
  }
)

const hasListNav = computed(() => Boolean(props.detail?.list?.length > 1 && props.detail.index >= 0))
const canRefreshIntraday = computed(
  () =>
    props.detail?.type === 'intraday' ||
    (props.detail?.type === 'etf' && Boolean(props.detail?.data?.intraday))
)

const filteredIntradayRows = computed(() => {
  if (props.detail?.type !== 'intraday') return []
  const q = intradayQuery.value.trim().toLowerCase()
  return (props.detail.data?.rows || []).filter((row) => {
    if (intradayIdx.value !== '全部' && row.idx !== intradayIdx.value) return false
    if (intradayFilter.value === 'vol' && !row.isVolSpike) return false
    if (intradayFilter.value === 'prem' && !row.isPremiumAnomaly) return false
    if (q && !`${row.code}${row.name}${row.idx}`.toLowerCase().includes(q)) return false
    return true
  })
})

const turnoverChartLabels = computed(() => {
  if (props.detail?.type !== 'etf') return []
  const base = [...(props.detail.data?.turnoverDates || [])]
  if (props.detail.data?.intraday && props.detail.data.intraday.turnover != null) {
    base.push('今日盘中')
  }
  return base
})

const turnoverChartValues = computed(() => {
  if (props.detail?.type !== 'etf') return []
  const base = [...(props.detail.data?.turnoverValues || [])]
  if (props.detail.data?.intraday && props.detail.data.intraday.turnover != null) {
    base.push(props.detail.data.intraday.turnover)
  }
  return base
})

const signVal = (n, d = 2) => {
  if (n == null || Number.isNaN(Number(n))) return '—'
  const num = Number(n)
  return `${num > 0 ? '+' : ''}${num.toFixed(d)}`
}

const fmtNum = (n, d = 2, suffix = '') =>
  n != null && !Number.isNaN(Number(n)) ? `${Number(n).toFixed(d)}${suffix}` : '—'

const etfRecordRows = computed(() => {
  if (props.detail?.type !== 'etf') return []
  const d = props.detail.data
  const premLabel = d.premiumSource === 'iopv' ? 'IOPV 折溢价率' : d.premiumSource === 'nav' ? '收盘净值折溢价率' : '折溢价率'
  return [
    { k: '业务日期', v: d.date },
    { k: '当日总份额 / 变化', v: `${fmtNum(d.shares, 2, ' 亿份')} (${signVal(d.delta)} 亿份)` },
    { k: '份额变化率', v: `${signVal(d.rate)}%` },
    { k: '单位净值 / 估算规模', v: `${fmtNum(d.nav, 4, ' 元')} / ${signVal(d.flow)} 亿元` },
    { k: '当日成交额 / 20日量比', v: `${fmtNum(d.turnover, 2, ' 亿元')} / ${fmtNum(d.volRatio, 2, 'x')}` },
    { k: premLabel, v: `${signVal(d.premium)}%` },
  ]
})

const signalRuleRows = computed(() => {
  if (props.detail?.type !== 'signal') return []
  const d = props.detail.data
  return [
    { k: '业务日期', v: d.date },
    { k: '当日份额 / 变化率', v: `${fmtNum(d.shares, 2, ' 亿份')} / ${signVal(d.rate)}%` },
    { k: '成交额 / 20日量比', v: `${fmtNum(d.turnover, 2, ' 亿元')} / ${fmtNum(d.volRatio, 2, 'x')}` },
    { k: '折溢价率', v: `${signVal(d.premium)}%` },
    { k: '跟踪指数涨跌', v: `${signVal(d.ret)}%` },
    { k: '历史分位 / 连续增加', v: `${d.percentile != null ? `${d.percentile}%` : '—'} / ${d.streakDays} 日` },
  ]
})

const dictRows = computed(() => {
  if (props.detail?.type !== 'dict') return []
  return (props.detail.data.rows || []).map(([k, v]) => ({ k, v }))
})

const holdingRecordRows = computed(() => {
  if (props.detail?.type !== 'holding') return []
  const d = props.detail.data
  return [
    { k: '证券代码', v: d.code },
    { k: '机构名称', v: d.inst },
    { k: '披露持有人全称', v: d.rawHolderName || d.inst },
    { k: '报告期末 / 披露日', v: `${d.periodEnd} / ${d.periodPub}` },
    { k: '参考价格 / 估值', v: `${fmtNum(d.price, 2, ' 元')}（估值 ${d.value != null ? `${Number(d.value).toFixed(1)} 亿元` : '—'}）` },
    { k: '来源类型', v: d.isETF ? '证监会基金定期报告 · 前十名持有人' : '上市公司定期报告 · 十大流通股东' },
  ]
})

const onKeyDown = (e) => {
  if (!props.visible || !hasListNav.value) return
  if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
    e.preventDefault()
    emit('step', -1)
  } else if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
    e.preventDefault()
    emit('step', 1)
  }
}

onMounted(() => window.addEventListener('keydown', onKeyDown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeyDown))
</script>

<style scoped>
.nt-drawer-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--dash-metric-bg, var(--el-bg-color));
  color: var(--dash-text-label, var(--el-text-color-primary));
}
.nt-drawer-head {
  padding: 16px 20px 12px;
  border-bottom: 1px solid var(--dash-grid-divider, var(--el-border-color-light));
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.nt-drawer-label {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-drawer-title {
  margin: 3px 0 0;
  font-size: 18px;
  font-weight: 700;
}
.nt-drawer-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.nt-drawer-idx {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  font-variant-numeric: tabular-nums;
}
.nt-drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.nt-chip-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-drawer-grid2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.nt-drawer-grid4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.nt-mini-card,
.nt-block-card {
  background: var(--dash-box-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 9px;
  padding: 12px;
}
.nt-intraday-card {
  border-left: 4px solid #f59e0b;
}
.nt-inner-card {
  background: var(--dash-metric-bg, var(--el-bg-color));
  padding: 8px 10px;
}
.nt-block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-mini-lbl {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-mini-val {
  font-size: 18px;
  font-weight: 700;
  margin-top: 4px;
  font-variant-numeric: tabular-nums;
}
.nt-mini-val.nt-mini-sm {
  font-size: 15px;
}
.nt-mini-sub {
  font-size: 12px;
  margin-top: 2px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-intraday-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-table-etf {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}
.nt-table-sub {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-bold {
  font-weight: 700;
}
:deep(.nt-click-row) {
  cursor: pointer;
}
@media (max-width: 760px) {
  .nt-drawer-grid4,
  .nt-drawer-grid2 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.nt-mini-val small {
  font-size: 12px;
  font-weight: 500;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-block-title {
  font-size: 13px;
  font-weight: 700;
  margin-bottom: 8px;
}
.nt-sig-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.nt-sig-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 10px;
  border-radius: 7px;
  cursor: pointer;
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
}
.nt-sig-item:hover {
  border-color: var(--dash-control-focus-border, #3b82f6);
}
.nt-link {
  color: var(--dash-link, #2563eb);
  font-weight: 600;
  font-size: 13px;
}
.nt-sig-val {
  margin-left: 8px;
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-notice {
  background: var(--dash-ai-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--dash-text-sub, var(--el-text-color-regular));
}
.nt-drawer-actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}
.rise { color: #ef4444; }
.fall { color: #10b981; }
</style>
