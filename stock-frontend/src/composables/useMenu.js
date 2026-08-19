import { ref, computed } from 'vue'
import {
  HomeFilled, DataBoard, Cpu, Document, Histogram,
  Money, TrendCharts, Connection, View, Warning,
  DataAnalysis, Odometer, Bell, Grid,
  Collection, Star, Refresh, Timer,
  DataLine, Top, Bottom,
  MagicStick, Aim, Rank, Share,
  Medal, CircleCheck, User, Link,
  Clock, Brush,
  Monitor,
  SwitchButton, WarnTriangleFilled, QuestionFilled, CircleClose, Search
} from '@element-plus/icons-vue'

const iconMap = {
  HomeFilled, DataBoard, Cpu, Document, Histogram,
  Money, TrendCharts, Connection, View, Warning,
  DataAnalysis, Odometer, Bell, Grid,
  Collection, Star, Refresh, Timer,
  DataLine, Top, Bottom,
  MagicStick, Aim, Rank, Share,
  Medal, CircleCheck, User, Link,
  Clock, Brush,
  Monitor,
  SwitchButton, WarnTriangleFilled, QuestionFilled, CircleClose, Search
}

const menuConfig = [
  { id: 'home', label: '首页', path: '/dashboard', icon: 'HomeFilled' },
  // { id: 'admin-dashboard', label: '站长自用', path: '/admin-dashboard', icon: 'Monitor' },
  { id: 'macro-data', label: '宏观', path: '/macro-data', icon: 'DataAnalysis' },
  {
    id: 'news', label: '新闻', icon: 'DataBoard', children: [
      { id: 'news-cloud', label: '新闻词云图', path: '/news', icon: 'DataBoard' },
      { id: 'news-analysis', label: 'AI新闻分析', path: '/news-analysis', icon: 'Cpu' },
      { id: 'news-intel', label: '新闻情报站', path: '/news-intel', icon: 'Document' },
      { id: 'news-cycle', label: '新闻周期', path: '/news-cycle', icon: 'Histogram' },
    ],
  },
  {
    id: 'capital', label: '资金', icon: 'Money', children: [
      { id: 'capital-sector-flow', label: '板块资金流向', path: '/capital-sector-flow', icon: 'TrendCharts' },
      { id: 'capital-seal-fund', label: '封板资金', path: '/capital-seal-fund', icon: 'Top' },
      ...(window.location.search.includes('debug=true') 
        ? [{ id: 'capital-dark-pool', label: '暗盘资金 (Debug)', path: '/capital-dark-pool', icon: 'Money' }] 
        : []),
      { id: 'capital-daily', label: '涨跌停资金', path: '/capital-daily', icon: 'Timer' },
      { id: 'capital-lhb', label: '龙虎榜数据', path: '/capital-lhb', icon: 'Rank' },
      { id: 'capital-hot-money-lhb', label: '游资龙虎榜', path: '/capital-hot-money-lhb', icon: 'Medal' },
      { id: 'capital-hot-money-direction', label: '游资方向', path: '/capital-hot-money-direction', icon: 'Share' },
      { id: 'capital-listed-stat', label: '上榜统计', path: '/capital-listed-stat', icon: 'Histogram' },
      { id: 'capital-hot-money-stat', label: '游资统计', path: '/capital-hot-money-stat', icon: 'DataAnalysis' },
    ],
  },
  {
    id: 'cycle', label: '周期', icon: 'DataAnalysis', children: [
      // { id: 'index-sh-stocks', label: '上证(个股)指数', path: '/index-sh-stocks', icon: 'TrendCharts' },
      { id: 'cycle-index', label: '指数周期', path: '/cycle-index', icon: 'Histogram' },
      { id: 'cycle-sentiment', label: '情绪周期', path: '/cycle-sentiment', icon: 'DataLine' },
    ],
  },
  {
    id: 'research', label: 'AI投研', icon: 'Aim', children: [
      { id: 'industry-chain', label: '产业链图谱', path: '/industry-chain', icon: 'Connection' }
    ]
  },
  {
    id: 'theme', label: '题材', icon: 'Collection', children: [
      { id: 'theme-concept', label: '概念题材', path: '/theme-concept', icon: 'Collection' },
      { id: 'theme-echelon', label: '题材梯队', path: '/theme-echelon', icon: 'Histogram' },
      // { id: 'theme-trend', label: '题材趋势', path: '/theme-trend', icon: 'TrendCharts' },
      // { id: 'theme-rotation', label: '精选板块轮动', path: '/theme-rotation', icon: 'Refresh' },
      { id: 'theme-promotion-board', label: '多题材连板晋级看板', path: '/theme-promotion-board', icon: 'Rank' },
      { id: 'theme-hot-sector-growth', label: '热点板块涨幅数据', path: '/theme-hot-sector-growth', icon: 'DataLine' },
      // { id: 'theme-search', label: '题材搜索', path: '/theme-search', icon: 'Search' },
    ],
  },
  {
    id: 'sentiment', label: '情绪', icon: 'DataLine', children: [
      { id: 'sentiment-limit-switch', label: '涨停情绪与切换', path: '/sentiment-limit-switch', icon: 'TrendCharts' },
      { id: 'sentiment-cycle', label: '情绪周期图', path: '/sentiment-cycle', icon: 'TrendCharts' },
      { id: 'sentiment-short-term', label: '短线交易情绪', path: '/sentiment-short-term', icon: 'Histogram' },
    ],
  },
  {
    id: 'hot', label: '热点', icon: 'MagicStick', children: [
      { id: 'popularity-rank', label: 'A股排行榜', path: '/popularity-rank', icon: 'User' },
      { id: 'hot-day-expectation', label: '当日 & 预期热点股', path: '/hot-day-expectation', icon: 'Document' },
      { id: 'hot-tomorrow', label: '明天炒什么', path: '/hot-tomorrow', icon: 'Aim' },
    ],
  },
  {
    id: 'leader', label: '龙头', icon: 'Medal', children: [
      { id: 'leader-consecutive', label: '连板龙头股票', path: '/leader-consecutive', icon: 'Link' },
      { id: 'leader-limit-up', label: '涨停龙头', path: '/leader-limit-up', icon: 'Top' },
      { id: 'leader-echelon', label: '涨停梯队', path: '/leader-echelon', icon: 'Histogram' },
    ],
  },
  {
    id: 'trend', label: '趋势', icon: 'DataLine', children: [
      { id: 'trend-increase-analysis', label: '涨幅分析', path: '/trend-increase-analysis', icon: 'DataLine' },
      // { id: 'trend-concept-detail', label: '概念涨幅详情', path: '#', icon: 'Document' },
      // { id: 'trend-review', label: '复盘啦', path: '#', icon: 'Refresh' },
    ],
  },
  {
    id: 'abnormal', label: '异动', icon: 'Warning', children: [
      { id: 'anomaly-monitor', label: '严重异动监控', path: '/anomaly-monitor', icon: 'Monitor' },
    ],
  },
  { id: 'member-center', label: '会员', path: '/member-center', icon: 'User' }
]

const collapsed = ref(false)

function toggleCollapse() {
  collapsed.value = !collapsed.value
}

function getIcon(iconName) {
  return iconMap[iconName]
}

// Find menu item by path
function findMenuItem(path, items = menuConfig) {
  for (const item of items) {
    if (item.path === path) return item
    if (item.children) {
      const found = findMenuItem(path, item.children)
      if (found) return found
    }
  }
  return null
}

export function useMenu() {
  return {
    menuConfig,
    collapsed,
    toggleCollapse,
    getIcon,
    findMenuItem,
  }
}
