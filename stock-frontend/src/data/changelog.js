import { ref, computed } from 'vue'

export const CHANGELOG_STORAGE_KEY = 'kepple_changelog_last_read'

export const CHANGELOG_CATEGORIES = [
  { key: 'all', label: '全部' },
  { key: 'feature', label: '新功能' },
  { key: 'upgrade', label: '系统升级' },
  { key: 'experience', label: '体验优化' },
  { key: 'data', label: '数据口径' },
  { key: 'fix', label: '问题修复' },
]

/**
 * 版本更新日志数据（按时间倒序排列）
 * 每次发版在数组顶部新增版本对象，LATEST_VERSION 会自动指向首条版本。
 */
export const CHANGELOG_RELEASES = [
  {
    version: 'V1.3',
    date: '2026-12-29',
    status: '已上线',
    summary: '暗盘资金工作台全栈上线，统一涨停池口径并落地工程容灾规范。',
    items: [
      {
        id: 'v13-dark-pool',
        category: 'feature',
        title: '暗盘资金工作台上线',
        desc: '接入东方财富暗盘资金公开接口，支持个股、行业板块、概念板块三榜切换，提供资金统计卡、明暗盘四象限联动筛选、排行榜搜索排序分页、详情抽屉历史趋势与 CSV 导出。',
        route: { path: '/capital-dark-pool', label: '暗盘资金' },
      },
      {
        id: 'v13-dark-pool-intraday',
        category: 'upgrade',
        title: '暗盘盘中分时曲线与自适应容灾',
        desc: '新增行业/概念 1 分钟、个股 5 分钟盘中分时采集与累计/区间切换，午休与采样缺口真实断线不插值；内置共享熔断冷却、自适应降频、事务取消回滚保护及读写分离兜底策略。',
        route: { path: '/capital-dark-pool', label: '查看分时' },
      },
      {
        id: 'v13-zt-pool',
        category: 'fix',
        title: '统一全站涨停股口径与历史对齐',
        desc: '修复题材梯队、上证指数等相关模块写入 zt_pool 只增不删导致炸板股残留偏大的问题，改为原子事务替换并拦截非交易日写入；市场分析与题材梯队涨停家数现完全一致。',
        route: { path: '/theme-echelon', label: '题材梯队' },
      },
      {
        id: 'v13-scheduler-ui',
        category: 'experience',
        title: '自动刷新调度器弹窗与抽屉细节优化',
        desc: '修复顶部「自动刷新调度器」标题被长状态标签挤压成竖排的问题，改为双行头部并优化提示换行；暗盘板块详情抽屉移除易混淆的右上角「个股详情」按钮，保留领涨股直达链接。',
      },
    ],
  },
  {
    version: 'V1.2',
    date: '2026-12-28',
    status: '已上线',
    summary: '加固盘前与节假日回落守卫，升级板块双泳道分时图与社区视觉体验。',
    items: [
      {
        id: 'v12-sector-flow',
        category: 'upgrade',
        title: '板块资金流向双泳道分时流向图',
        desc: '重构板块资金流向可视化面板为双泳道分时流向图，并补强盘前、午休与法定节假日的脏写拦截与最近交易日回退守卫。',
        route: { path: '/capital-sector-flow', label: '板块资金流向' },
      },
      {
        id: 'v12-seal-fund',
        category: 'data',
        title: '封板资金与热点板块盘前节假日守卫',
        desc: '盘前时段自动跳过外部接口并回落至上一有效交易日快照，优化未开盘提示文案，补充节假日与边界用例验证。',
        route: { path: '/capital-seal-fund', label: '封板资金' },
      },
      {
        id: 'v12-lhb-news',
        category: 'experience',
        title: '龙虎榜与新闻情报站界面精修',
        desc: '优化龙虎榜各子面板排版层级与新闻情报站展示细节，提升深浅双主题下的信息密度与可读性。',
        route: { path: '/news-intel', label: '新闻情报站' },
      },
      {
        id: 'v12-welcome-avatar',
        category: 'feature',
        title: '欢迎页动态粒子背景与全端默认头像',
        desc: '登录欢迎页新增互动粒子动态背景与自动脉冲视觉效果；统一全端默认用户头像显示并保留用户已有自定义头像。',
      },
    ],
  },
  {
    version: 'V1.1',
    date: '2026-12-26',
    status: '已上线',
    summary: '重构概念题材双主题工作台，修复多项历史口径与导航交互细节。',
    items: [
      {
        id: 'v11-theme-concept',
        category: 'upgrade',
        title: '概念题材工作台重构与全量口径放开',
        desc: '重构概念题材双主题页面与详情抽屉，放开全量统计口径，休市期间自动回退最近有效交易日数据库快照。',
        route: { path: '/theme-concept', label: '概念题材' },
      },
      {
        id: 'v11-cycle-index',
        category: 'fix',
        title: '修复指数周期成交量百倍断层与图表遮挡',
        desc: '统一股与手成交量归一化处理并修正单位显示；修复指数周期刻度与滑块重叠、科技风情绪图坐标轴异常及热点板块表格溢出。',
        route: { path: '/cycle-index', label: '指数周期' },
      },
      {
        id: 'v11-leader-daily',
        category: 'fix',
        title: '领涨股联动与涨跌停资金日期筛选',
        desc: '修复领涨股非前 15 板块联动及抽屉跳转问题；涨跌停资金新增日期筛选与休市回落支持，未登录 401 改为静默处理。',
        route: { path: '/capital-daily', label: '涨跌停资金' },
      },
      {
        id: 'v11-nav-typography',
        category: 'experience',
        title: '侧栏分组重排与全局 12px 最小字号规范',
        desc: '重排侧栏菜单并独立龙虎榜与国家队分组，统一菜单高度、24px 页面边距及全局最小字号 12px，同时强化 Kepple 品牌标识一致性。',
      },
    ],
  },
  {
    version: 'V1.0',
    date: '2026-12-25',
    status: '已上线',
    summary: '宏观数据与个人中心升级，清理模拟数据回退并强化防脏缓存。',
    items: [
      {
        id: 'v10-macro',
        category: 'upgrade',
        title: '宏观数据工作台重构',
        desc: '重构纯客观宏观数据看板，补充剪刀差、ERP 风险溢价与历史分位展示，并修正刷新权限控制。',
        route: { path: '/macro-data', label: '宏观数据' },
      },
      {
        id: 'v10-profile-member',
        category: 'feature',
        title: '个人中心默认工作台与配额统计升级',
        desc: '完善个人中心默认工作台偏好设置、配额与自选股统计卡片，并优化会员中心邀请好友与兑换引导体验。',
        route: { path: '/profile', label: '个人中心' },
      },
      {
        id: 'v10-listed-stat',
        category: 'data',
        title: '上榜统计移除 mock 回退',
        desc: '优化上榜统计图表与明细表格，彻底移除模拟数据回退路径，保证数据真实性与缺失态透明呈现。',
        route: { path: '/capital-listed-stat', label: '上榜统计' },
      },
      {
        id: 'v10-industry-theme',
        category: 'fix',
        title: '行业全景与题材搜索防脏缓存优化',
        desc: '优化首页与分时图主题适配，升级题材搜索与行业全景的缓存有效性校验，防止全零脏缓存污染页面展示。',
        route: { path: '/industry-panorama', label: '行业全景' },
      },
    ],
  },
]

export const LATEST_CHANGELOG_VERSION = CHANGELOG_RELEASES[0]?.version || ''

// 跨组件共享的已读版本状态（让顶栏红点在进入日志页时实时消除）
const readVersionRef = ref(
  typeof window !== 'undefined' ? window.localStorage.getItem(CHANGELOG_STORAGE_KEY) || '' : ''
)

export function useChangelogReadState() {
  const hasUnread = computed(() => {
    if (!LATEST_CHANGELOG_VERSION) return false
    return readVersionRef.value !== LATEST_CHANGELOG_VERSION
  })

  function markAsRead(version = LATEST_CHANGELOG_VERSION) {
    if (!version) return
    readVersionRef.value = version
    if (typeof window !== 'undefined') {
      try {
        window.localStorage.setItem(CHANGELOG_STORAGE_KEY, version)
      } catch {
        // 忽略无痕模式或存储受限环境
      }
    }
  }

  return {
    latestVersion: LATEST_CHANGELOG_VERSION,
    readVersion: readVersionRef,
    hasUnread,
    markAsRead,
  }
}
