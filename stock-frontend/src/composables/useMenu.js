import { ref, computed, h, markRaw } from 'vue'
import { usePreferencesStore } from '@/stores/preferences'
import MenuNavIcon from '@/components/icons/MenuNavIcon.vue'
import {
  Platform, Compass, Notification, Cloudy, Cpu, Tickets, Timer,
  Coin, TrendCharts, TopRight, Sort, Trophy, Medal, Opportunity,
  Histogram, DataAnalysis, DataBoard, Refresh, DataLine, Sunrise, Aim, Connection,
  CollectionTag, Files, Rank, Odometer, Switch, Watch, Lightning,
  Avatar, Sunny, MagicStick, Link, Top, Bell, Monitor, UserFilled,
  Lock, Search, Warning, PieChart, ChatDotRound, Star
} from '@element-plus/icons-vue'

const makeNavIcon = (name) => markRaw({
  name: `NavIcon_${name}`,
  render: () => h(MenuNavIcon, { name })
})

const iconMap = {
  NavHome: makeNavIcon('home'),
  NavWatchlist: makeNavIcon('watchlist'),
  NavMacro: makeNavIcon('macro'),
  NavMarket: makeNavIcon('market'),
  NavNews: makeNavIcon('news'),
  NavCapital: makeNavIcon('capital'),
  NavLhb: makeNavIcon('lhb'),
  NavNational: makeNavIcon('national'),
  NavCycle: makeNavIcon('cycle'),
  NavResearch: makeNavIcon('research'),
  NavTheme: makeNavIcon('theme'),
  NavSentiment: makeNavIcon('sentiment'),
  NavHot: makeNavIcon('hot'),
  NavLeader: makeNavIcon('leader'),
  NavTrend: makeNavIcon('trend'),
  NavAbnormal: makeNavIcon('abnormal'),
  Platform, Compass, Notification, Cloudy, Cpu, Tickets, Timer,
  Coin, TrendCharts, TopRight, Sort, Trophy, Medal, Opportunity,
  Histogram, DataAnalysis, DataBoard, Refresh, DataLine, Sunrise, Aim, Connection,
  CollectionTag, Files, Rank, Odometer, Switch, Watch, Lightning,
  Avatar, Sunny, MagicStick, Link, Top, Bell, Monitor, UserFilled,
  Lock, Search, Warning, PieChart, ChatDotRound, Star
}

const menuConfig = [
  { id: 'home', label: '首页', path: '/dashboard', icon: 'NavHome' },
  { id: 'watchlist', label: '自选', path: '/watchlist', icon: 'NavWatchlist' },
  { id: 'macro-data', label: '宏观', path: '/macro-data', icon: 'NavMacro' },
  {
    id: 'market', label: '市场', icon: 'NavMarket', children: [
      { id: 'market-analysis', label: '市场分析', path: '/market-analysis', icon: 'TrendCharts' },
      { id: 'industry-panorama', label: '行业全景', path: '/industry-panorama', icon: 'DataBoard' },
      { id: 'leader-analysis', label: '领涨股分析', path: '/leader-analysis', icon: 'TrendCharts' },
    ],
  },
  {
    id: 'news', label: '新闻', icon: 'NavNews', children: [
      { id: 'flash-news', label: '快讯要闻', path: '/capital-flash-news', icon: 'ChatDotRound' },
      { id: 'news-cloud', label: '新闻词云图', path: '/news', icon: 'Cloudy' },
      { id: 'news-analysis', label: 'AI新闻分析', path: '/news-analysis', icon: 'Cpu' },
      { id: 'news-intel', label: '新闻情报站', path: '/news-intel', icon: 'Tickets' },
      { id: 'news-cycle', label: '新闻周期', path: '/news-cycle', icon: 'Timer' },
    ],
  },
  {
    id: 'capital', label: '资金', icon: 'NavCapital', children: [
      { id: 'capital-sector-flow', label: '板块资金流向', path: '/capital-sector-flow', icon: 'TrendCharts' },
      { id: 'capital-stock-flow', label: '个股资金流向', path: '/capital-stock-flow', icon: 'DataLine' },
      { id: 'capital-seal-fund', label: '封板资金', path: '/capital-seal-fund', icon: 'TopRight' },
      { id: 'capital-daily', label: '涨跌停资金', path: '/capital-daily', icon: 'Sort' },
      { id: 'capital-dark-pool', label: '暗盘资金', path: '/capital-dark-pool', icon: 'Coin' },
    ],
  },
  {
    id: 'lhb', label: '龙虎榜', icon: 'NavLhb', children: [
      { id: 'capital-lhb', label: '龙虎榜数据', path: '/capital-lhb', icon: 'Trophy' },
      { id: 'capital-hot-money-lhb', label: '游资龙虎榜', path: '/capital-hot-money-lhb', icon: 'Medal' },
      { id: 'capital-hot-money-direction', label: '游资方向', path: '/capital-hot-money-direction', icon: 'Opportunity' },
      { id: 'capital-listed-stat', label: '上榜统计', path: '/capital-listed-stat', icon: 'Histogram' },
      { id: 'capital-hot-money-stat', label: '游资统计', path: '/capital-hot-money-stat', icon: 'PieChart' },
    ],
  },
  {
    id: 'leader', label: '龙头', icon: 'NavLeader', children: [
      { id: 'leader-consecutive', label: '连板龙头股票', path: '/leader-consecutive', icon: 'Link' },
      { id: 'leader-limit-up', label: '涨停龙头', path: '/leader-limit-up', icon: 'Top' },
      { id: 'leader-echelon', label: '涨停梯队', path: '/leader-echelon', icon: 'Histogram' },
    ],
  },
  {
    id: 'national-team', label: '国家队', icon: 'NavNational', children: [
      { id: 'capital-national-team', label: '国家队持仓', path: '/capital-national-team', icon: 'Aim' },
      { id: 'capital-national-team-research', label: '国家队动向', path: '/capital-national-team-research', icon: 'DataAnalysis' },
    ],
  },
  {
    id: 'cycle', label: '周期', icon: 'NavCycle', children: [
      { id: 'cycle-index', label: '指数周期', path: '/cycle-index', icon: 'DataLine' },
      { id: 'index-sh-stocks', label: '上证(个股)指数', path: '/index-sh-stocks', icon: 'TrendCharts' },
      { id: 'cycle-sentiment', label: '情绪周期', path: '/cycle-sentiment', icon: 'Sunrise' },
    ],
  },
  {
    id: 'research', label: '投研', icon: 'NavResearch', children: [
      { id: 'industry-chain', label: '产业链图谱', path: '/industry-chain', icon: 'Connection' }
    ]
  },
  {
    id: 'theme', label: '题材', icon: 'NavTheme', children: [
      { id: 'theme-concept', label: '概念题材', path: '/theme-concept', icon: 'Files' },
      { id: 'theme-constituents', label: '题材成分股', path: '/theme-constituents', icon: 'DataBoard' },
      { id: 'theme-search', label: '题材搜索', path: '/theme-search', icon: 'Search' },
      { id: 'theme-trend', label: '题材趋势', path: '/theme-trend', icon: 'TrendCharts' },
      { id: 'theme-echelon', label: '题材梯队', path: '/theme-echelon', icon: 'Sort' },
    ],
  },
  {
    id: 'sentiment', label: '情绪', icon: 'NavSentiment', children: [
      { id: 'sentiment-limit-switch', label: '涨停情绪与切换', path: '/sentiment-limit-switch', icon: 'Switch' },
      { id: 'sentiment-short-term', label: '短线交易情绪', path: '/sentiment-short-term', icon: 'Watch' },
    ],
  },
  {
    id: 'hot', label: '热点', icon: 'NavHot', children: [
      { id: 'popularity-rank', label: 'A股排行榜', path: '/popularity-rank', icon: 'Avatar' },
      { id: 'hot-day-expectation', label: '当日 & 预期热点股', path: '/hot-day-expectation', icon: 'Sunny' },
      { id: 'hot-tomorrow', label: '热点追踪', path: '/hot-tomorrow', icon: 'MagicStick' },
    ],
  },
  {
    id: 'trend', label: '趋势', icon: 'NavTrend', children: [
      { id: 'trend-increase-analysis', label: '涨幅分析', path: '/trend-increase-analysis', icon: 'DataAnalysis' },
      { id: 'theme-promotion-board', label: '多题材连板晋级看板', path: '/theme-promotion-board', icon: 'Rank' },
      { id: 'theme-hot-sector-growth', label: '热点板块涨幅数据', path: '/theme-hot-sector-growth', icon: 'DataLine' },
    ],
  },
  {
    id: 'abnormal', label: '异动', icon: 'NavAbnormal', children: [
      { id: 'anomaly-monitor', label: '严重异动监控', path: '/anomaly-monitor', icon: 'Monitor' },
      { id: 'anomaly-workbench', label: '实时异动追踪', path: '/anomaly-workbench', icon: 'DataAnalysis' },
      { id: 'sector-anomaly', label: '板块异动监控', path: '/sector-anomaly', icon: 'TrendCharts' },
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

const allMenuItems = computed(() => {
  const flat = []
  for (const item of menuConfig) {
    if (item.path) {
      flat.push({ id: item.id, label: item.label, path: item.path, icon: item.icon, category: '' })
    }
    if (Array.isArray(item.children)) {
      for (const child of item.children) {
        if (child.path) {
          flat.push({
            id: child.id,
            label: child.label,
            path: child.path,
            icon: child.icon || item.icon,
            category: item.label,
          })
        }
      }
    }
  }
  return flat
})

export function useMenu() {
  const preferencesStore = usePreferencesStore()

  const favoritePaths = computed(() => preferencesStore.favoriteMenus)

  const favoriteItems = computed(() => {
    const map = new Map(allMenuItems.value.map((m) => [m.path, m]))
    return favoritePaths.value.map((p) => map.get(p)).filter(Boolean)
  })

  function isFavorite(path) {
    return preferencesStore.isFavoriteMenu(path)
  }

  function toggleFavorite(path) {
    return preferencesStore.toggleFavoriteMenu(path)
  }

  return {
    menuConfig,
    allMenuItems,
    favoritePaths,
    favoriteItems,
    isFavorite,
    toggleFavorite,
    collapsed,
    toggleCollapse,
    getIcon,
    findMenuItem,
  }
}
