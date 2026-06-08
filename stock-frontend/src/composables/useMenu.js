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
  { id: 'home', label: '首页', path: '/', icon: 'HomeFilled' },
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
      { id: 'capital-daily', label: '每日资金', path: '/capital-daily', icon: 'Timer' },
      { id: 'capital-lhb', label: '龙虎榜数据', path: '/capital-lhb', icon: 'Rank' },
      { id: 'capital-hot-money-lhb', label: '游资龙虎榜', path: '/capital-hot-money-lhb', icon: 'Medal' },
      { id: 'capital-hot-money-direction', label: '游资方向', path: '/capital-hot-money-direction', icon: 'Share' },
      { id: 'capital-listed-stat', label: '上榜统计', path: '/capital-listed-stat', icon: 'Histogram' },
      { id: 'capital-hot-money-stat', label: '游资统计', path: '/capital-hot-money-stat', icon: 'DataAnalysis' },
    ],
  },
  {
    id: 'index', label: '指数', icon: 'DataAnalysis', children: [
      { id: 'index-sh-stocks', label: '上证(个股)指数', path: '/index-sh-stocks', icon: 'TrendCharts' },
      { id: 'index-hot-money-increase', label: '市场总涨幅', path: '/index-hot-money-increase', icon: 'TrendCharts' },
    ],
  },
  {
    id: 'theme', label: '题材', icon: 'Collection', children: [
      { id: 'theme-concept', label: '概念题材', path: '/theme-concept', icon: 'Collection' },
      { id: 'theme-echelon', label: '题材梯队', path: '/theme-echelon', icon: 'Histogram' },
      { id: 'theme-trend', label: '题材趋势', path: '/theme-trend', icon: 'TrendCharts' },
      { id: 'theme-rotation', label: '精选板块轮动', path: '/theme-rotation', icon: 'Refresh' },
      { id: 'theme-hot-sector-growth', label: '热点板块涨幅数据', path: '/theme-hot-sector-growth', icon: 'DataLine' },
      { id: 'theme-search', label: '题材搜索', path: '/theme-search', icon: 'Search' },
    ],
  },
  {
    id: 'sentiment', label: '情绪', icon: 'DataLine', children: [
      { id: 'sentiment-market', label: '市场情绪', path: '/sentiment-market', icon: 'DataLine' },
      { id: 'sentiment-limit-up', label: '涨停情绪', path: '/sentiment-limit-up', icon: 'Top' },
      { id: 'sentiment-limit-down', label: '炸板情绪', path: '/sentiment-limit-down', icon: 'Bottom' },
      { id: 'sentiment-limit-switch', label: '涨停情绪与切换', path: '/sentiment-limit-switch', icon: 'TrendCharts' },
      { id: 'sentiment-cycle', label: '情绪周期图', path: '/sentiment-cycle', icon: 'TrendCharts' },
      { id: 'sentiment-short-term', label: '短线交易情绪', path: '/sentiment-short-term', icon: 'Histogram' },
    ],
  },
  {
    id: 'hot', label: '热点', icon: 'MagicStick', children: [
      { id: 'hot-focus', label: '热点聚焦', path: '/hot-focus', icon: 'Aim' },
      { id: 'hot-ranking', label: '热点排行', path: '/hot-ranking', icon: 'Rank' },
      { id: 'hot-evolution', label: '热点演化', path: '/hot-evolution', icon: 'Share' },
      { id: 'popularity-rank', label: 'A股排行榜', path: '/popularity-rank', icon: 'User' },
      { id: 'hot-day-expectation', label: '当日 & 预期热点股', path: '/hot-day-expectation', icon: 'Document' },
    ],
  },
  {
    id: 'leader', label: '龙头', icon: 'Medal', children: [
      { id: 'leader-core', label: '核心龙头', path: '/leader-core', icon: 'CircleCheck' },
      { id: 'leader-popularity', label: '人气龙头', path: '/leader-popularity', icon: 'User' },
      { id: 'leader-streak', label: '连板龙头', path: '/leader-streak', icon: 'Link' },
    ],
  },
  {
    id: 'trend', label: '趋势', icon: 'TrendCharts', children: [
      { id: 'trend-sector', label: '行业趋势', path: '/trend-sector', icon: 'TrendCharts' },
      { id: 'trend-cycle', label: '市场周期', path: '/trend-cycle', icon: 'Clock' },
      { id: 'trend-style', label: '风格趋势', path: '/trend-style', icon: 'Brush' },
    ],
  },
  {
    id: 'abnormal', label: '异动', icon: 'Warning', children: [
      { id: 'anomaly-monitor', label: '严重异动监控', path: '/anomaly-monitor', icon: 'Monitor' },
      { id: 'abnormal-seal-board', label: '个股封板信息', path: '/abnormal-seal-board', icon: 'Top' },
    ],
  },
  {
    id: 'risk', label: '避雷', icon: 'SwitchButton', children: [
      { id: 'risk-warning', label: '风险预警', path: '/risk-warning', icon: 'WarnTriangleFilled' },
      { id: 'risk-inquiry', label: '监管问询', path: '/risk-inquiry', icon: 'QuestionFilled' },
      { id: 'risk-performance', label: '业绩暴雷', path: '/risk-performance', icon: 'CircleClose' },
    ],
  },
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
