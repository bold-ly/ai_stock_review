import { ref, computed } from 'vue'
import {
  Platform, Compass, Notification, Cloudy, Cpu, Tickets, Timer,
  Coin, TrendCharts, TopRight, Sort, Trophy, Medal, Opportunity,
  Histogram, DataAnalysis, Refresh, DataLine, Sunrise, Aim, Connection,
  CollectionTag, Files, Rank, Odometer, Switch, Watch, Lightning,
  Avatar, Sunny, MagicStick, Link, Top, Bell, Monitor, UserFilled,
  Lock, Search, Warning, PieChart, ChatDotRound, Star
} from '@element-plus/icons-vue'

const iconMap = {
  Platform, Compass, Notification, Cloudy, Cpu, Tickets, Timer,
  Coin, TrendCharts, TopRight, Sort, Trophy, Medal, Opportunity,
  Histogram, DataAnalysis, Refresh, DataLine, Sunrise, Aim, Connection,
  CollectionTag, Files, Rank, Odometer, Switch, Watch, Lightning,
  Avatar, Sunny, MagicStick, Link, Top, Bell, Monitor, UserFilled,
  Lock, Search, Warning, PieChart, ChatDotRound, Star
}

const menuConfig = [
  { id: 'home', label: '首页', path: '/dashboard', icon: 'Platform' },
  { id: 'watchlist', label: '自选', path: '/watchlist', icon: 'Star' },
  { id: 'macro-data', label: '宏观', path: '/macro-data', icon: 'Compass' },
  {
    id: 'news', label: '新闻', icon: 'Notification', children: [
      { id: 'flash-news', label: '快讯要闻', path: '/capital-flash-news', icon: 'ChatDotRound' },
      { id: 'news-cloud', label: '新闻词云图', path: '/news', icon: 'Cloudy' },
      { id: 'news-analysis', label: 'AI新闻分析', path: '/news-analysis', icon: 'Cpu' },
      { id: 'news-intel', label: '新闻情报站', path: '/news-intel', icon: 'Tickets' },
      { id: 'news-cycle', label: '新闻周期', path: '/news-cycle', icon: 'Timer' },
    ],
  },
  {
    id: 'capital', label: '资金', icon: 'Coin', children: [
      { id: 'capital-sector-flow', label: '板块资金流向', path: '/capital-sector-flow', icon: 'TrendCharts' },
      { id: 'capital-seal-fund', label: '封板资金', path: '/capital-seal-fund', icon: 'TopRight' },
      ...(window.location.search.includes('debug=true') 
        ? [{ id: 'capital-dark-pool', label: '暗盘资金 (Debug)', path: '/capital-dark-pool', icon: 'Coin' }] 
        : []),
      { id: 'capital-daily', label: '涨跌停资金', path: '/capital-daily', icon: 'Sort' },
      { id: 'capital-lhb', label: '龙虎榜数据', path: '/capital-lhb', icon: 'Trophy' },
      { id: 'capital-hot-money-lhb', label: '游资龙虎榜', path: '/capital-hot-money-lhb', icon: 'Medal' },
      { id: 'capital-hot-money-direction', label: '游资方向', path: '/capital-hot-money-direction', icon: 'Opportunity' },
      { id: 'capital-listed-stat', label: '上榜统计', path: '/capital-listed-stat', icon: 'Histogram' },
      { id: 'capital-hot-money-stat', label: '游资统计', path: '/capital-hot-money-stat', icon: 'PieChart' },
      { id: 'capital-national-team', label: '国家队持仓', path: '/capital-national-team', icon: 'Aim' },
    ],
  },
  {
    id: 'cycle', label: '周期', icon: 'Refresh', children: [
      { id: 'cycle-index', label: '指数周期', path: '/cycle-index', icon: 'DataLine' },
      { id: 'index-sh-stocks', label: '上证(个股)指数', path: '/index-sh-stocks', icon: 'TrendCharts' },
      { id: 'cycle-sentiment', label: '情绪周期', path: '/cycle-sentiment', icon: 'Sunrise' },
    ],
  },
  {
    id: 'research', label: '投研', icon: 'Aim', children: [
      { id: 'industry-chain', label: '产业链图谱', path: '/industry-chain', icon: 'Connection' }
    ]
  },
  {
    id: 'theme', label: '题材', icon: 'CollectionTag', children: [
      { id: 'theme-concept', label: '概念题材', path: '/theme-concept', icon: 'Files' },
      { id: 'theme-search', label: '题材搜索', path: '/theme-search', icon: 'Search' },
      { id: 'theme-trend', label: '题材趋势', path: '/theme-trend', icon: 'TrendCharts' },
      { id: 'theme-echelon', label: '题材梯队', path: '/theme-echelon', icon: 'Sort' },
      { id: 'theme-promotion-board', label: '多题材连板晋级看板', path: '/theme-promotion-board', icon: 'Rank' },
      { id: 'theme-hot-sector-growth', label: '热点板块涨幅数据', path: '/theme-hot-sector-growth', icon: 'DataLine' },
    ],
  },
  {
    id: 'sentiment', label: '情绪', icon: 'Odometer', children: [
      { id: 'sentiment-limit-switch', label: '涨停情绪与切换', path: '/sentiment-limit-switch', icon: 'Switch' },
      { id: 'sentiment-short-term', label: '短线交易情绪', path: '/sentiment-short-term', icon: 'Watch' },
    ],
  },
  {
    id: 'hot', label: '热点', icon: 'Lightning', children: [
      { id: 'popularity-rank', label: 'A股排行榜', path: '/popularity-rank', icon: 'Avatar' },
      { id: 'hot-day-expectation', label: '当日 & 预期热点股', path: '/hot-day-expectation', icon: 'Sunny' },
      { id: 'hot-tomorrow', label: '明天炒什么', path: '/hot-tomorrow', icon: 'MagicStick' },
    ],
  },
  {
    id: 'leader', label: '龙头', icon: 'Trophy', children: [
      { id: 'leader-consecutive', label: '连板龙头股票', path: '/leader-consecutive', icon: 'Link' },
      { id: 'leader-limit-up', label: '涨停龙头', path: '/leader-limit-up', icon: 'Top' },
      { id: 'leader-echelon', label: '涨停梯队', path: '/leader-echelon', icon: 'Histogram' },
    ],
  },
  {
    id: 'trend', label: '趋势', icon: 'TopRight', children: [
      { id: 'trend-increase-analysis', label: '涨幅分析', path: '/trend-increase-analysis', icon: 'DataAnalysis' },
    ],
  },
  {
    id: 'abnormal', label: '异动', icon: 'Bell', children: [
      { id: 'anomaly-monitor', label: '严重异动监控', path: '/anomaly-monitor', icon: 'Monitor' },
    ],
  },
  // { id: 'member-center', label: '会员', path: '/member-center', icon: 'UserFilled' }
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
