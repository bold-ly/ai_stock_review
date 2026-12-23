<template>
  <el-dialog
    v-model="dialogVisible"
    :title="popupData.title || '详情分析'"
    width="600px"
    class="macro-popup-dialog"
    destroy-on-close
    @opened="onOpened"
  >
    <template #header>
      <div class="dialog-header">
        <el-icon class="header-icon"><component :is="popupData.icon || 'DataAnalysis'" /></el-icon>
        <span class="header-title">{{ popupData.title || '详情分析' }}</span>
      </div>
    </template>

    <!-- 1. 经济周期分析内容 -->
    <div v-if="popupData.type === 'cycle'" class="popup-content">
      <div class="section">
        <div class="section-title">当前阶段判断</div>
        <div class="stage-info">
          <div class="info-box">
            <div class="box-label">当前阶段</div>
            <div class="box-value">{{ popupData.stage }}</div>
          </div>
          <div class="info-box">
            <div class="box-label">持续时间</div>
            <div class="box-value">{{ popupData.duration }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">关键指标表现</div>
        <div class="chart-container" ref="chartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">宏观观察要点</div>
        <div class="advice-text" v-html="popupData.advice"></div>
      </div>
    </div>

    <!-- 2. 货币政策分析内容 -->
    <div v-else-if="popupData.type === 'policy'" class="popup-content">
      <div class="section">
        <div class="section-title">当前政策倾向</div>
        <div class="stage-info">
          <div class="info-box">
            <div class="box-label">政策基调</div>
            <div class="box-value">{{ popupData.tone || '稳健偏宽松' }}</div>
          </div>
          <div class="info-box">
            <div class="box-label">利率方向</div>
            <div class="box-value">{{ popupData.direction || '下行周期' }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">关键利率工具</div>
        <el-table :data="popupData.rates || defaultRates" style="width: 100%">
          <el-table-column prop="name" label="工具名称" />
          <el-table-column prop="value" label="利率" width="100">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="desc" label="说明" />
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">市场影响</div>
        <div class="advice-text">{{ popupData.advice || '当前货币政策环境偏宽松，低利率环境有助于降低企业融资成本；复盘维度通常可重点跟踪利率敏感型与高股息风格在估值与资金面上的边际变化（仅供宏观研究参考）。' }}</div>
      </div>
    </div>

    <!-- 3. 外部环境分析内容 -->
    <div v-else-if="popupData.type === 'exchange'" class="popup-content">
      <div class="section">
        <div class="section-title">汇率压力评估</div>
        <div class="stage-info">
          <div class="info-box">
            <div class="box-label">美元指数</div>
            <div class="box-value">{{ popupData.dxy || '99.65' }}</div>
          </div>
          <div class="info-box">
            <div class="box-label">中美利差</div>
            <div class="box-value up-text">{{ popupData.spread || '-178bp' }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">汇率走势</div>
        <div class="chart-container" ref="exchangeChartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">宏观观察要点</div>
        <div class="advice-text">{{ popupData.advice || '美元指数高位震荡和中美利差倒挂对人民币汇率形成压力。外向型行业财报中的汇兑损益波动及北向资金流向变化值得持续跟踪观察。' }}</div>
      </div>
    </div>

    <!-- 4. 核心宏观指标内容 -->
    <div v-else-if="popupData.type === 'core'" class="popup-content">
      <div class="section">
        <div class="section-title">核心指标概览</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.indicators || defaultIndicators)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">M1/M2走势</div>
        <div class="chart-container" ref="coreChartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">综合分析</div>
        <div class="advice-text">{{ popupData.advice || 'M2增速维持8.5%，流动性环境相对宽松；M1增速回落至4.2%，显示企业现金流改善但仍需关注。10年期国债利率下行至2.28%，为市场提供较低融资成本。美元指数震荡盘整，对人民币影响中性。' }}</div>
      </div>
    </div>

    <!-- 5. 全球股市指数详情内容 -->
    <div v-else-if="popupData.type === 'index'" class="popup-content">
      <div class="section">
        <div class="section-title">全球主要指数概览</div>
        <el-table :data="popupData.indices || defaultIndices" style="width: 100%" :show-header="false">
          <el-table-column prop="name" />
          <el-table-column prop="value" align="right" width="100">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="change" align="right" width="100">
            <template #default="scope">
              <span :class="scope.row.change.startsWith('-') ? 'down-text' : 'up-text'">{{ scope.row.change }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">市场解读</div>
        <div class="advice-text">{{ popupData.advice || '全球主要股指多数上涨，美股三大指数集体走强，A股市场也呈现震荡反弹走势。外围市场情绪整体偏乐观，对A股形成一定支撑。' }}</div>
      </div>
    </div>

    <!-- 6. 大宗商品详情内容 -->
    <div v-else-if="popupData.type === 'commodity'" class="popup-content">
      <div class="section">
        <div class="section-title">大宗商品价格</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.commodities || defaultCommodities)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">市场影响</div>
        <div class="advice-text">{{ popupData.advice || '黄金价格维持高位，反映市场避险情绪；原油价格小幅回落，但整体仍处于合理区间。大宗商品价格走势对相关行业板块有直接影响。' }}</div>
      </div>
    </div>

    <!-- 7. 中国经济数据详情 -->
    <div v-else-if="popupData.type === 'china-economy'" class="popup-content">
      <div class="section">
        <div class="section-title">主要经济指标</div>
        <el-table :data="popupData.indicators || defaultChinaIndicators" style="width: 100%" :show-header="false">
          <el-table-column prop="name" />
          <el-table-column prop="value" align="right" width="150">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="change" align="right" width="100">
            <template #default="scope">
              <span :class="scope.row.changeClass">{{ scope.row.change }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">数据解读</div>
        <div class="advice-text">{{ popupData.advice || '新增信贷与社融增量合计反映了实体经济的融资需求...' }}</div>
      </div>
    </div>

    <!-- 8. 外汇汇率详情 (DXY & RMB) -->
    <div v-else-if="popupData.type === 'forex'" class="popup-content">
      <div class="section">
        <div class="section-title">汇率数据</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.data || defaultForexData)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">汇率走势</div>
        <div class="chart-container" ref="forexChartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">投资影响</div>
        <div class="advice-text">{{ popupData.advice || '人民币汇率走势对出口企业、航空、造纸等行业有直接影响。汇率波动会影响外资流入A股的意愿。' }}</div>
      </div>
    </div>

    <!-- 9. 国债收益率详情 -->
    <div v-else-if="popupData.type === 'yield'" class="popup-content">
      <div class="section">
        <div class="section-title">国债收益率</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.data || defaultYieldData)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value" :class="item.class">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">市场解读</div>
        <div class="advice-text">{{ popupData.advice || '当前中美利差倒挂178个基点，对人民币汇率形成一定压力。低利率环境有利于债券价格，但对银行净息差构成压力。' }}</div>
      </div>
    </div>

    <!-- 10. 全球央行基准利率详情 -->
    <div v-else-if="popupData.type === 'central-bank'" class="popup-content">
      <div class="section">
        <div class="section-title">央行基准利率</div>
        <el-table :data="popupData.rates || defaultCentralBankRates" style="width: 100%" :show-header="false">
          <el-table-column prop="name" />
          <el-table-column prop="value" align="right" width="100">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="desc" align="right" width="100">
             <template #default="scope">
              <span :style="{ color: scope.row.color || '#333' }">{{ scope.row.desc }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">政策展望</div>
        <div class="advice-text">{{ popupData.advice || '美联储维持5.50%高息状态，市场预期下半年可能开始降息；中国央行处于偏松周期，LPR仍有下调空间。' }}</div>
      </div>
    </div>

    <!-- 11. 今日财经日历详情 -->
    <div v-else-if="popupData.type === 'calendar'" class="popup-content">
      <div class="section">
        <div class="section-title">今日数据发布</div>
        <el-table :data="popupData.calendarData || defaultCalendarData" style="width: 100%" :show-header="false">
          <el-table-column prop="time" width="60" />
          <el-table-column prop="country" width="60" />
          <el-table-column prop="event" />
          <el-table-column prop="previous" align="right" width="60" />
          <el-table-column prop="forecast" align="right" width="60" />
          <el-table-column prop="actual" align="right" width="80">
            <template #default="scope">
              <span :class="scope.row.actualClass">{{ scope.row.actual }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">重要提示</div>
        <div class="advice-text">{{ popupData.advice || '中国5月经济数据即将发布，重点关注工业增加值和消费数据。这将影响市场对经济复苏的判断。' }}</div>
      </div>
    </div>

    <!-- 12. 货币政策工具利率详情 -->
    <div v-else-if="popupData.type === 'monetary-policy'" class="popup-content">
      <div class="section">
        <div class="section-title">货币政策工具利率</div>
        <el-table :data="popupData.rates" style="width: 100%" :show-header="false">
          <el-table-column prop="toolName" />
          <el-table-column prop="latestRate" align="center">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.latestRate }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="lastAdjust" align="center" />
          <el-table-column prop="adjustAmount" align="right" />
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">工具说明</div>
        <div class="advice-text">{{ popupData.desc || '货币市场基准利率' }}</div>
      </div>
    </div>

    <!-- 中国主要指数详情内容 -->
    <div v-else-if="popupData.type === 'index-cn'" class="popup-content">
      <div class="section">
        <div class="section-title">中国主要指数概览</div>
        <el-table :data="popupData.indices || defaultCnIndices" style="width: 100%" :show-header="false" :row-class-name="tableRowClassName">
          <el-table-column prop="name" />
          <el-table-column prop="value" align="right" width="100">
            <template #default="scope">
              <span style="color: #409eff">{{ scope.row.value }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="change" align="right" width="100">
            <template #default="scope">
              <span :class="scope.row.change.startsWith('-') ? 'down-text' : 'up-text'">{{ scope.row.change }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div class="section">
        <div class="section-title">市场解读</div>
        <div class="advice-text">{{ popupData.advice || 'A股三大指数集体上涨，创业板指领涨，显示市场对科技成长方向的交投情绪升温。整体市场成交温和放大，可结合量价结构继续观察高景气度板块持续性。' }}</div>
      </div>
    </div>

    <!-- 大宗商品详情内容 (新版) -->
    <div v-else-if="popupData.type === 'commodity-detail'" class="popup-content">
      <div class="section">
        <div class="section-title">大宗商品概览</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.commodities || defaultCommodityDetail)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">CRB指数走势</div>
        <div class="chart-container" ref="crbChartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">市场解读</div>
        <div class="advice-text">{{ popupData.advice || '大宗商品价格整体震荡整理。石油价格承压，全球需求预期偏弱；铜价企稳回升，反映工业需求边际改善。黄金价格维持高位，避险需求支撑。CRB指数温和上涨至285.6，通胀预期总体稳定。' }}</div>
      </div>
    </div>

    <!-- 公募基金整体仓位详情内容 -->
    <div v-else-if="popupData.type === 'fund-position'" class="popup-content">
      <div class="section">
        <div class="section-title">基金仓位概览</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.funds || defaultFundPositions)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">仓位变化趋势</div>
        <div class="chart-container" ref="fundChartRef"></div>
      </div>
      <div class="section">
        <div class="section-title">市场解读</div>
        <div class="advice-text">{{ popupData.advice || '公募基金仓位近期持续上升，显示机构投资者对后市信心增强。股票型基金平均仓位接近88%，处于历史较高水平。' }}</div>
      </div>
    </div>

    <!-- 加权平均市净率 (PB) 详情 -->
    <div v-else-if="popupData.type === 'valuation-pb'" class="popup-content">
      <div class="section">
        <div class="section-title">交易所估值指标</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.valuation || defaultValuationData)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">历史分位数</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.percentile || defaultValuationPercentile)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value" :class="item.class">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">宏观观察要点</div>
        <div class="advice-text">{{ popupData.advice || '当前A股整体估值处于历史偏低区间，PE和PB分位数均在30%左右。从历史统计维度看，低估值风格在估值修复阶段波动特征相对稳健，具体仍需结合盈利周期综合研判。' }}</div>
      </div>
    </div>

    <!-- 加权平均市盈率 (PE) 详情 -->
    <div v-else-if="popupData.type === 'valuation-pe'" class="popup-content">
      <div class="section">
        <div class="section-title">交易所估值指标</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.valuation || defaultValuationData)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">历史分位数</div>
        <div class="grid-boxes">
          <div class="info-box grid-box" v-for="(item, i) in (popupData.percentile || defaultValuationPercentile)" :key="i">
            <div class="box-label">{{ item.name }}</div>
            <div class="box-value" :class="item.class">{{ item.value }}</div>
          </div>
        </div>
      </div>
      <div class="section">
        <div class="section-title">宏观观察要点</div>
        <div class="advice-text">{{ popupData.advice || '当前A股整体估值处于历史偏低区间，PE和PB分位数均在30%左右。从历史统计维度看，低估值风格在估值修复阶段波动特征相对稳健，具体仍需结合盈利周期综合研判。' }}</div>
      </div>
    </div>

    <div v-else class="popup-content placeholder-content">
      <el-empty description="暂无详细数据，等待配置" />
    </div>

    <template #footer>
      <span class="dialog-footer">
        <el-button type="primary" @click="dialogVisible = false">关闭</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { DataAnalysis, TrendCharts, Warning } from '@element-plus/icons-vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  data: { type: Object, default: () => ({}) }
})
const emit = defineEmits(['update:visible'])

const dialogVisible = ref(props.visible)
const popupData = ref(props.data)
const chartRef = ref(null)
const exchangeChartRef = ref(null)
const forexChartRef = ref(null)
const coreChartRef = ref(null)
const crbChartRef = ref(null)
const fundChartRef = ref(null)
let chartInstance = null

const tableRowClassName = ({ row, rowIndex }) => {
  if (popupData.value.activeItem && row.name.includes(popupData.value.activeItem)) {
    return 'active-row';
  }
  return '';
}

// Mock Data
const defaultRates = [
  { name: '1年期LPR', value: '3.45%', desc: '历史低位' },
  { name: '5年期LPR', value: '3.95%', desc: '支持房地产' },
  { name: 'MLF利率', value: '2.50%', desc: '中期资金成本' }
]

const defaultIndicators = [
  { name: 'M1增速 (5月)', value: '4.2%' },
  { name: 'M2增速 (5月)', value: '8.5%' },
  { name: '10年期国债利空', value: '2.28%' },
  { name: '美元指数', value: '99.65' }
]

const defaultCnIndices = [
  { name: 'CN 上证指数', value: '3,125', change: '+0.54%' },
  { name: 'CN 深证成指', value: '9,856', change: '+0.38%' },
  { name: 'CN 创业板指', value: '1,856', change: '+0.72%' },
  { name: 'CN 中证500', value: '5,256', change: '+0.45%' },
  { name: 'CN 中证1000', value: '5,876', change: '+0.52%' }
]

const defaultCommodityDetail = [
  { name: '石油', value: '78.45美元/桶' },
  { name: '铜', value: '9,852美元/吨' },
  { name: '黄金', value: '2,385美元/盎司' },
  { name: 'CRB指数', value: '285.6' }
]

const defaultFundPositions = [
  { name: '股票型基金', value: '87.5%' },
  { name: '混合型基金', value: '72.3%' },
  { name: '债券型基金', value: '45.2%' },
  { name: 'QDII基金', value: '68.5%' }
]

const defaultValuationData = [
  { name: '上交所PB', value: '1.52' },
  { name: '深交所PB', value: '2.13' },
  { name: '上交所PE', value: '13.6' },
  { name: '深交所PE', value: '23.8' }
]

const defaultValuationPercentile = [
  { name: '上交所PB分位数', value: '25%', class: 'down-text' },
  { name: '深交所PB分位数', value: '30%', class: 'down-text' },
  { name: '上交所PE分位数', value: '28%', class: 'down-text' },
  { name: '深交所PE分位数', value: '35%', class: 'down-text' }
]

const defaultIndices = [
  { name: 'US 道琼斯', value: '42,658', change: '+0.87%' },
  { name: 'US 纳斯达克', value: '18,342', change: '+1.23%' },
  { name: 'US 标普500', value: '5,789', change: '+0.92%' },
  { name: 'CN 上证指数', value: '3,125', change: '+0.54%' },
  { name: 'CN 深证成指', value: '9,856', change: '+0.38%' },
  { name: 'CN 创业板指', value: '1,856', change: '+0.72%' },
  { name: 'HK 恒生指数', value: '19,234', change: '-0.23%' },
  { name: 'JP 日经225', value: '38,456', change: '+0.45%' },
  { name: 'GB 英国富时', value: '8,234', change: '-0.12%' },
  { name: 'DE 德国DAX', value: '18,456', change: '+0.34%' },
  { name: 'FR 法国CAC', value: '7,634', change: '+0.21%' },
  { name: 'IN 印度Sensex', value: '73,456', change: '+0.56%' }
]

const defaultCommodities = [
  { name: '黄金', value: '$2,385' },
  { name: '原油', value: '$78.45' },
  { name: '铜', value: '$9,852' },
  { name: '铁矿石', value: '$128' }
]

const defaultChinaIndicators = [
  { name: '社会融资规模增量(5月)', value: '2.07万亿', change: '同比多增', changeClass: 'up-text' },
  { name: 'M2货币供应(5月)', value: '8.5%', change: '同比+0.1%', changeClass: 'up-text' },
  { name: '出口同比(5月)', value: '+7.6%', change: '超预期', changeClass: 'up-text' },
  { name: '进口同比(5月)', value: '+3.2%', change: '好于预期', changeClass: 'up-text' },
  { name: '工业增加值', value: '4.1%', change: '同比-0.2%', changeClass: 'down-text' },
  { name: '固定资产投资', value: '-1.6%', change: '降幅收窄', changeClass: 'down-text' },
  { name: '房地产开发投资', value: '-9.8%', change: '仍承压', changeClass: 'down-text' },
  { name: '社会消费品零售', value: '+0.2%', change: '温和复苏', changeClass: 'up-text' }
]

const defaultForexData = [
  { name: '美元指数', value: '99.65' },
  { name: 'USD/CNH', value: '6.7591' },
  { name: 'USD/CNY', value: '6.7568' },
  { name: '离岸在岸价差', value: '23点' }
]

const defaultYieldData = [
  { name: '中国10年期国债', value: '2.28%' },
  { name: '美国10年期国债', value: '4.06%' },
  { name: '中美利差', value: '-178bp', class: 'up-text' },
  { name: '中国1年期国债', value: '1.85%' }
]

const defaultCentralBankRates = [
  { name: 'US 美联储', value: '5.50%', desc: '鹰派暂停', color: '#333' },
  { name: 'CN 中国央行', value: '3.45%', desc: '偏松调整', color: '#67c23a' },
  { name: 'EU 欧洲央行', value: '4.50%', desc: '中性', color: '#333' },
  { name: 'JP 日本央行', value: '0.25%', desc: '观望', color: '#333' }
]

const defaultCalendarData = [
  { time: '09:30', country: 'CN', event: '5月房价指数同比', previous: '-3.4%', forecast: '-3.5%', actual: '-3.5%', actualClass: 'up-text' },
  { time: '10:00', country: 'CN', event: '5月工业增加值同比', previous: '4.3%', forecast: '4.7%', actual: '4.1%', actualClass: 'up-text' },
  { time: '10:00', country: 'CN', event: '5月社会消费品零售同比', previous: '0%', forecast: '0.8%', actual: '0.2%', actualClass: 'up-text' },
  { time: '20:30', country: 'US', event: '5月营建许可月率', previous: '4.4%', forecast: '-0.8%', actual: '待发布', actualClass: 'down-text' }
]

watch(() => props.visible, (val) => { dialogVisible.value = val })
watch(() => props.data, (val) => { popupData.value = val || {} })
watch(dialogVisible, (val) => {
  emit('update:visible', val)
  if (!val && chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})

const onOpened = () => {
  if (popupData.value.type === 'cycle' && chartRef.value) {
    initChart()
  } else if (popupData.value.type === 'exchange' && exchangeChartRef.value) {
    initExchangeChart()
  } else if (popupData.value.type === 'forex' && forexChartRef.value) {
    initForexChart()
  } else if (popupData.value.type === 'core' && coreChartRef.value) {
    initCoreChart()
  } else if (popupData.value.type === 'commodity-detail' && crbChartRef.value) {
    initCrbChart()
  } else if (popupData.value.type === 'fund-position' && fundChartRef.value) {
    initFundChart()
  }
}

const initCoreChart = () => {
  if (!coreChartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(coreChartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: 'M1/M2增速对比 (近6个月)', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [
      { data: [4.8, 4.6, 4.5, 4.4, 4.3, 4.2], type: 'line', smooth: true, showSymbol: false, lineStyle: { color: '#e6a23c', width: 2 } },
      { data: [8.8, 8.7, 8.6, 8.5, 8.5, 8.5], type: 'line', smooth: true, showSymbol: false, lineStyle: { color: '#00e599', width: 2 } }
    ]
  }
  chartInstance.setOption(option)
}

const initCrbChart = () => {
  if (!crbChartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(crbChartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: 'CRB指数走势 (近30天)', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [{ data: [275, 276, 278, 280, 281, 282, 281, 283, 284, 285.6], type: 'line', smooth: true, showSymbol: false, lineStyle: { color: '#e6a23c', width: 2 }, markPoint: { data: [{ type: 'max', symbol: 'circle', symbolSize: 6, itemStyle: { color: '#e6a23c' } }] } }]
  }
  chartInstance.setOption(option)
}

const initFundChart = () => {
  if (!fundChartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(fundChartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: '基金仓位走势 (近30天)', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [{ data: [85.5, 85.8, 86.0, 86.2, 86.5, 86.8, 87.0, 87.2, 87.4, 87.5], type: 'line', smooth: true, showSymbol: false, lineStyle: { color: '#00e599', width: 2 }, markPoint: { data: [{ type: 'max', symbol: 'circle', symbolSize: 6, itemStyle: { color: '#00e599' } }] } }]
  }
  chartInstance.setOption(option)
}

const initChart = () => {
  if (!chartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(chartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: popupData.value.chartTitle || 'PMI走势（近6个月）', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', data: popupData.value.chartLabels || ['1月', '2月', '3月', '4月', '5月', '6月'], show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [{
      data: popupData.value.chartData || [49, 48.5, 50.2, 50.8, 51.2, 51.5],
      type: 'line', smooth: true, showSymbol: false,
      lineStyle: { color: '#00e599', width: 2 },
      markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: '#333', type: 'dashed' }, data: [{ yAxis: 50 }] }
    }]
  }
  chartInstance.setOption(option)
}

const initExchangeChart = () => {
  if (!exchangeChartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(exchangeChartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: 'USD/CNH走势 (近30天)', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [{
      data: [7.26, 7.25, 7.24, 7.23, 7.22, 7.20, 7.18, 7.19, 7.17, 7.15],
      type: 'line', smooth: true, showSymbol: false,
      lineStyle: { color: '#f56c6c', width: 2 },
      markPoint: {
        data: [{ type: 'max', symbol: 'circle', symbolSize: 6, itemStyle: { color: '#f56c6c' } }]
      }
    }]
  }
  chartInstance.setOption(option)
}

const initForexChart = () => {
  if (!forexChartRef.value) return
  if (chartInstance) chartInstance.dispose()
  chartInstance = echarts.init(forexChartRef.value)

  const option = {
    backgroundColor: '#0a0f18',
    title: { text: 'USD/CNH走势 (近30天)', textStyle: { color: '#fff', fontSize: 12, fontWeight: 'normal' }, top: 10, left: 10 },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '40px', containLabel: true },
    xAxis: { type: 'category', show: false },
    yAxis: { type: 'value', show: false, min: 'dataMin', max: 'dataMax' },
    series: [{
      data: [6.7591, 6.7580, 6.7565, 6.7550, 6.7520, 6.7500, 6.7480, 6.7490, 6.7460, 6.7450],
      type: 'line', smooth: true, showSymbol: false,
      lineStyle: { color: '#f56c6c', width: 2 },
      markPoint: {
        data: [{ type: 'max', symbol: 'circle', symbolSize: 6, itemStyle: { color: '#f56c6c' } }]
      }
    }]
  }
  chartInstance.setOption(option)
}
</script>

<style scoped>
.dialog-header { display: flex; align-items: center; font-weight: bold; color: var(--text-color-primary); }
.header-icon { margin-right: 8px; font-size: 20px; color: #409eff; display: flex; }
.macro-popup-dialog :deep(.el-dialog__header) { padding-bottom: 20px; border-bottom: 1px solid var(--border-color-lighter); margin-right: 0; }
.popup-content { color: var(--text-color-regular); padding-top: 10px; }
.section { margin-bottom: 24px; }
.section:last-child { margin-bottom: 0; }
.section-title { font-size: 16px; font-weight: bold; color: var(--text-color-primary); margin-bottom: 12px; }
.stage-info { display: flex; gap: 16px; }
.grid-boxes { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.info-box { flex: 1; background-color: var(--dash-box-bg); border-radius: 6px; padding: 16px; }
.box-label { font-size: 14px; color: var(--text-color-secondary); margin-bottom: 8px; }
.box-value { font-size: 18px; font-weight: bold; color: var(--dash-number); }
.chart-container { height: 180px; width: 100%; border-radius: 8px; overflow: hidden; }
.advice-text { font-size: 15px; line-height: 1.6; color: var(--text-color-regular); }
.up-text { color: #f56c6c; }
.down-text { color: #67c23a; }
.placeholder-content { padding: 40px 0; }
:deep(.el-table .active-row) { background-color: rgba(103, 194, 58, 0.16) !important; }
</style>
