/**
 * ECharts 产业链图谱配置模块
 * 
 * 技术栈: ECharts 5.x + Vue3
 * 功能: 支持树形/力导向双布局、上下游连线区分、节点行情展示、交互事件
 * 
 * 使用方式:
 *   import { buildChainGraphOption, calculateTreeLayout, CHAIN_COLORS } from './echarts-chain-config'
 *   const option = buildChainGraphOption(graphData, { layoutMode: 'tree', showPrice: true })
 *   chartInstance.setOption(option)
 */

// ==================== 常量配置 ====================

/** 产业链层级颜色映射 (Element Plus 风格) */
export const CHAIN_COLORS = {
  upstream: '#e6a23c',   // 上游原材料 - 橙色
  midstream: '#409eff',  // 中游制造 - 蓝色
  downstream: '#67c23a', // 下游应用 - 绿色
  selected: '#f56c6c'    // 选中高亮 - 红色
}

/** 节点尺寸映射 */
export const NODE_SIZES = {
  small: { width: 90, height: 50, fontSize: 11 },
  medium: { width: 120, height: 65, fontSize: 12 },
  large: { width: 150, height: 80, fontSize: 13 }
}

/** 画布尺寸基准 */
export const CANVAS_CONFIG = {
  width: 1200,
  height: 600,
  layerGap: 180,      // 层间距 (Y轴)
  nodeGap: 160,       // 同层节点间距 (X轴)
  marginX: 100,       // 左右边距
  marginY: 80         // 上下边距
}

// ==================== 布局计算 ====================

/**
 * 计算树形布局的节点坐标
 * @param {Array} nodes - 节点数组，每个节点需有 { id, level, layerIndex }
 * @param {Object} config - 画布配置
 * @returns {Array} 带 x,y 坐标的节点数组
 * 
 * 布局策略:
 *   - 上游 (level='upstream')   → 顶部层 (y = marginY)
 *   - 中游 (level='midstream')   → 中间层 (y = marginY + layerGap)
 *   - 下游 (level='downstream')  → 底部层 (y = marginY + layerGap * 2)
 *   - 同层节点按 layerIndex 均匀分布
 */
export function calculateTreeLayout(nodes, config = CANVAS_CONFIG) {
  const { width, height, layerGap, nodeGap, marginX, marginY } = config

  // 按层级分组
  const layers = {
    upstream: [],
    midstream: [],
    downstream: []
  }

  nodes.forEach((node, index) => {
    const level = node.level || 'midstream'
    if (!layers[level]) layers[level] = []
    layers[level].push({ ...node, _index: layers[level].length })
  })

  // 计算每层节点起始 X 坐标（居中分布）
  const calculateLayerX = (layerNodes) => {
    const totalWidth = (layerNodes.length - 1) * nodeGap
    const startX = (width - totalWidth) / 2
    return layerNodes.map((node, i) => ({
      ...node,
      x: startX + i * nodeGap,
      y: getLayerY(node.level, config)
    }))
  }

  const result = []
  Object.keys(layers).forEach(level => {
    if (layers[level].length > 0) {
      result.push(...calculateLayerX(layers[level]))
    }
  })

  return result
}

/**
 * 获取层级的 Y 坐标
 */
function getLayerY(level, config) {
  const { marginY, layerGap } = config
  const layerMap = {
    upstream: 0,
    midstream: 1,
    downstream: 2
  }
  return marginY + (layerMap[level] || 1) * layerGap
}

/**
 * 自动分配 layerIndex（如果数据中没有）
 * 根据节点在数组中的顺序和层级自动分配
 */
export function autoAssignLayerIndex(nodes) {
  const layerCounters = { upstream: 0, midstream: 0, downstream: 0 }
  return nodes.map(node => {
    const level = node.level || 'midstream'
    const index = layerCounters[level]++
    return { ...node, layerIndex: node.layerIndex ?? index }
  })
}

// ==================== Option 构建 ====================

/**
 * 构建产业链图谱 ECharts Option
 * 
 * @param {Object} data - 图谱数据 { nodes: Array, links: Array }
 * @param {Object} config - 渲染配置
 *   @param {string} config.layoutMode - 'tree' | 'force'
 *   @param {boolean} config.showPrice - 是否显示涨跌幅
 *   @param {string} config.nodeSize - 'small' | 'medium' | 'large'
 *   @param {string} config.selectedId - 当前选中节点 ID
 *   @param {number} config.zoom - 初始缩放比例 (默认 0.9)
 * 
 * @returns {Object} ECharts option 配置对象
 */
/** 判断当前是否为科技深色主题 */
function getThemePalette() {
  const isDark =
    typeof document !== 'undefined' &&
    (document.documentElement.classList.contains('dark') ||
      document.documentElement.getAttribute('data-theme') === 'tech')
  return isDark
    ? {
        isDark: true,
        nodeBg: 'rgba(13, 19, 36, 0.92)',
        nodeSelectedBg: 'rgba(30, 41, 59, 0.96)',
        textPrimary: '#f1f5f9',
        textSub: '#94a3b8',
        edgeLabelBg: 'rgba(13, 19, 36, 0.9)',
        edgeLabelBorder: 'rgba(56, 189, 248, 0.25)',
        tooltipBg: 'rgba(13, 19, 36, 0.96)',
        tooltipBorder: 'rgba(56, 189, 248, 0.35)',
        upBg: 'rgba(244, 63, 94, 0.18)',
        downBg: 'rgba(16, 185, 129, 0.18)',
        flatBg: 'rgba(148, 163, 184, 0.16)'
      }
    : {
        isDark: false,
        nodeBg: '#ffffff',
        nodeSelectedBg: '#fdf6ec',
        textPrimary: '#303133',
        textSub: '#909399',
        edgeLabelBg: 'rgba(255,255,255,0.9)',
        edgeLabelBorder: '#e4e7ed',
        tooltipBg: 'rgba(255,255,255,0.96)',
        tooltipBorder: '#e4e7ed',
        upBg: '#fef0f0',
        downBg: '#f0f9eb',
        flatBg: '#f4f4f5'
      }
}

export function buildChainGraphOption(data, config = {}) {
  const palette = getThemePalette()
  const {
    layoutMode = 'tree',
    showPrice = true,
    nodeSize = 'medium',
    selectedId = null,
    zoom = 0.9
  } = config

  const sizeCfg = NODE_SIZES[nodeSize] || NODE_SIZES.medium
  const [nodeW, nodeH] = [sizeCfg.width, sizeCfg.height]

  // 1. 处理节点数据
  let processedNodes = data.nodes.map(node => {
    const isSelected = node.id === selectedId
    const levelColor = CHAIN_COLORS[node.level] || CHAIN_COLORS.midstream
    const changeColor = getChangeColor(node.changePct)
    const changeSign = node.changePct > 0 ? '+' : ''

    // 构建富文本标签
    const labelRich = buildNodeLabel(node, {
      isSelected,
      showPrice,
      changeColor,
      changeSign,
      fontSize: sizeCfg.fontSize,
      palette
    })

    // 树形布局：使用预计算坐标；力导向：不设置 x,y
    const position = layoutMode === 'tree'
      ? { x: node.x, y: node.y }
      : {}

    return {
      id: node.id,
      name: node.name,
      ...position,
      value: [node.x, node.y], // 保留坐标供 tooltip 使用
      symbol: 'roundRect',
      symbolSize: [nodeW, nodeH],
      itemStyle: buildNodeStyle(node, { isSelected, levelColor, palette }),
      label: {
        show: true,
        formatter: labelRich.formatter,
        rich: labelRich.rich
      },
      // 保留原始数据，供事件回调使用
      raw: node,
      //  emphasis 配置
      emphasis: {
        itemStyle: {
          shadowBlur: 20,
          shadowColor: 'rgba(64,158,255,0.3)'
        }
      }
    }
  })

  // 2. 处理连线数据
  const processedLinks = data.links.map(link => {
    const isUpstream = isUpstreamLink(link, data.nodes)
    const lineColor = isUpstream ? CHAIN_COLORS.upstream : CHAIN_COLORS.downstream

    return {
      source: link.source,
      target: link.target,
      value: link.relation,
      lineStyle: {
        color: lineColor,
        width: 1.5,
        curveness: 0.15,
        opacity: 0.7
      },
      label: {
        show: true,
        formatter: link.relation,
        fontSize: 10,
        color: palette.textSub,
        backgroundColor: palette.edgeLabelBg,
        padding: [2, 5],
        borderRadius: 3,
        borderColor: palette.edgeLabelBorder,
        borderWidth: 0.5
      },
      symbol: ['none', 'arrow'],
      symbolSize: [0, 8],
      emphasis: {
        lineStyle: {
          width: 3,
          opacity: 1
        }
      }
    }
  })

  // 3. 构建完整 Option
  return {
    backgroundColor: 'transparent',
    tooltip: buildTooltipConfig(palette),
    animationDuration: layoutMode === 'force' ? 1500 : 800,
    animationEasingUpdate: 'quinticInOut',
    series: [{
      type: 'graph',
      name: '产业链图谱',
      layout: layoutMode === 'tree' ? 'none' : layoutMode,
      
      // 智能防遮挡
      labelLayout: {
        hideOverlap: true
      },

      // 力导向布局参数
      force: {
        repulsion: Math.max(300, 50000 / Math.max(data.nodes.length, 1)),
        gravity: 0.1,
        edgeLength: [80, 200],
        layoutAnimation: true,
        friction: 0.6
      },

      //  roam 交互
      roam: true,
      draggable: true,
      zoom: zoom,
      center: ['50%', '50%'],

      // 数据
      data: processedNodes,
      links: processedLinks,

      // 全局 emphasis
      emphasis: {
        focus: 'adjacency',
        blurScope: 'global'
      },

      // 连线样式
      edgeSymbol: ['none', 'arrow'],
      edgeSymbolSize: [0, 10],
      lineStyle: {
        opacity: 0.6,
        curveness: 0.15
      },

      // 选中状态
      select: {
        itemStyle: {
          borderColor: CHAIN_COLORS.selected,
          borderWidth: 3,
          shadowBlur: 15,
          shadowColor: 'rgba(245,108,108,0.3)'
        }
      }
    }]
  }
}

// ==================== 辅助构建函数 ====================

/**
 * 构建节点样式
 */
function buildNodeStyle(node, { isSelected, levelColor, palette }) {
  return {
    color: isSelected ? palette.nodeSelectedBg : palette.nodeBg,
    borderColor: isSelected ? CHAIN_COLORS.selected : levelColor,
    borderWidth: isSelected ? 3 : 2,
    borderRadius: 6,
    shadowBlur: isSelected ? 16 : 4,
    shadowColor: isSelected
      ? 'rgba(245,108,108,0.25)'
      : 'rgba(0,0,0,0.08)',
    shadowOffsetX: 0,
    shadowOffsetY: isSelected ? 4 : 2
  }
}

/**
 * 构建节点富文本标签
 */
function buildNodeLabel(node, { isSelected, showPrice, changeColor, changeSign, fontSize, palette }) {
  const nameColor = isSelected ? CHAIN_COLORS.selected : palette.textPrimary

  const rich = {
    name: {
      fontSize: fontSize + 1,
      fontWeight: 'bold',
      color: nameColor,
      padding: [0, 0, 2, 0],
      align: 'center'
    },
    stocks: {
      fontSize: fontSize - 2,
      color: palette.textSub,
      padding: [0, 0, 2, 0],
      align: 'center',
      width: 100,
      overflow: 'truncate'
    },
    price: {
      fontSize: fontSize - 1,
      fontWeight: 'bold',
      color: changeColor,
      backgroundColor: node.changePct > 0
        ? palette.upBg
        : (node.changePct < 0 ? palette.downBg : palette.flatBg),
      padding: [2, 6],
      borderRadius: 3,
      align: 'center'
    }
  }

  const formatter = showPrice
    ? `{name|${node.name}}\n{stocks|${node.stocks || ''}}\n{price|${changeSign}${(node.changePct || 0).toFixed(2)}%}`
    : `{name|${node.name}}\n{stocks|${node.stocks || ''}}`

  return { formatter, rich }
}

/**
 * 构建 Tooltip 配置
 */
function buildTooltipConfig(palette) {
  return {
    trigger: 'item',
    backgroundColor: palette.tooltipBg,
    borderColor: palette.tooltipBorder,
    borderWidth: 1,
    padding: [12, 16],
    textStyle: {
      color: palette.textPrimary,
      fontSize: 12
    },
    extraCssText: `
      box-shadow: 0 4px 16px rgba(0,0,0,0.2);
      border-radius: 8px;
      backdrop-filter: blur(4px);
    `,
    formatter: (params) => {
      if (params.dataType === 'node') {
        return formatNodeTooltip(params.data.raw, palette)
      }
      if (params.dataType === 'edge') {
        return formatEdgeTooltip(params.data, palette)
      }
      return ''
    }
  }
}

/**
 * 节点 Tooltip 格式化
 */
function formatNodeTooltip(node, palette) {
  if (!node) return ''
  const color = getChangeColor(node.changePct)
  const sign = node.changePct > 0 ? '+' : ''
  const levelText = {
    upstream: '上游原材料',
    midstream: '中游制造',
    downstream: '下游应用'
  }[node.level] || '未知'

  return `
    <div style="min-width:180px;">
      <div style="font-weight:600;font-size:14px;margin-bottom:6px;color:${palette.textPrimary};">
        ${node.name}
        <span style="font-size:11px;color:${palette.textSub};margin-left:6px;">(${levelText})</span>
      </div>
      <div style="color:${palette.textSub};font-size:12px;margin-bottom:4px;">
        关联个股: ${node.stocks || '—'}
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;">
        <span style="font-size:12px;color:${palette.textSub};">板块涨跌</span>
        <span style="font-weight:600;color:${color};font-size:14px;">
          ${sign}${(node.changePct || 0).toFixed(2)}%
        </span>
      </div>
    </div>
  `
}

/**
 * 连线 Tooltip 格式化
 */
function formatEdgeTooltip(edge, palette) {
  return `
    <div style="font-size:12px;color:${palette.textSub};">
      关系: <span style="font-weight:600;color:#409eff;">${edge.value}</span>
    </div>
  `
}

// ==================== 工具函数 ====================

/**
 * 获取涨跌幅颜色
 */
function getChangeColor(pct) {
  if (pct === undefined || pct === null) return '#909399'
  if (pct > 0) return '#f56c6c'   // A股红涨
  if (pct < 0) return '#67c23a'   // A股绿跌
  return '#909399'
}

/**
 * 判断连线是否为上游→中游（用于颜色区分）
 * 规则: source 节点 level 为 upstream，或 target 节点 level 为 downstream
 */
function isUpstreamLink(link, nodes) {
  const sourceNode = nodes.find(n => n.id === link.source)
  const targetNode = nodes.find(n => n.id === link.target)
  if (!sourceNode || !targetNode) return false

  // 上游→中游 或 中游→下游 都是"供应链方向"
  const levelOrder = { upstream: 0, midstream: 1, downstream: 2 }
  const sourceOrder = levelOrder[sourceNode.level] || 1
  const targetOrder = levelOrder[targetNode.level] || 1

  return targetOrder > sourceOrder
}

// ==================== 数据转换工具 ====================

/**
 * 将后端 API 返回的原始数据转换为图谱标准格式
 * 
 * 输入示例:
 *   {
 *     companies: [{ code, name, industry, level }],
 *     relations: [{ from_code, to_code, relation_type }]
 *   }
 * 
 * 输出:
 *   {
 *     nodes: [{ id, name, level, stocks, changePct, x, y }],
 *     links: [{ source, target, relation }]
 *   }
 */
export function transformApiData(apiData) {
  const { companies = [], relations = [], prices = {} } = apiData

  // 构建节点映射
  const nodeMap = new Map()
  const nodes = companies.map(comp => {
    const priceData = prices[comp.code] || {}
    const node = {
      id: comp.code,
      name: comp.industry_name || comp.name,
      level: comp.level || 'midstream',
      stocks: comp.related_stocks || comp.name,
      changePct: priceData.change_pct || 0,
      x: comp.x,
      y: comp.y,
      // 保留原始数据
      _raw: comp
    }
    nodeMap.set(comp.code, node)
    return node
  })

  // 构建连线
  const links = relations.map(rel => ({
    source: rel.from_code,
    target: rel.to_code,
    relation: rel.relation_type || '供应关系'
  }))

  return { nodes, links }
}

/**
 * 从 ChainKnowledgeGraph 数据结构转换为图谱数据
 * 
 * 输入: ChainKnowledgeGraph 的 product/industry JSON
 * 输出: 标准图谱数据格式
 */
export function transformChainKnowledgeGraph(ckgData) {
  const nodes = []
  const links = []
  const nodeSet = new Set()

  // 处理产品关系
  if (ckgData.product_relations) {
    ckgData.product_relations.forEach(rel => {
      // 上游产品节点
      if (!nodeSet.has(rel.upstream_product)) {
        nodes.push({
          id: `prod_${rel.upstream_product}`,
          name: rel.upstream_product,
          level: 'upstream',
          stocks: rel.upstream_company || ''
        })
        nodeSet.add(rel.upstream_product)
      }
      // 下游产品节点
      if (!nodeSet.has(rel.downstream_product)) {
        nodes.push({
          id: `prod_${rel.downstream_product}`,
          name: rel.downstream_product,
          level: 'downstream',
          stocks: rel.downstream_company || ''
        })
        nodeSet.add(rel.downstream_product)
      }
      // 连线
      links.push({
        source: `prod_${rel.upstream_product}`,
        target: `prod_${rel.downstream_product}`,
        relation: '产品供应'
      })
    })
  }

  return { nodes, links }
}

// ==================== 交互事件封装 ====================

/**
 * 注册图谱交互事件
 * @param {Object} chartInstance - ECharts 实例
 * @param {Object} callbacks - 事件回调
 *   @param {Function} callbacks.onNodeClick - 节点点击 (nodeData)
 *   @param {Function} callbacks.onEdgeClick - 连线点击 (edgeData)
 *   @param {Function} callbacks.onCanvasClick - 空白处点击 ()
 */
export function registerGraphEvents(chartInstance, callbacks = {}) {
  const { onNodeClick, onEdgeClick, onCanvasClick } = callbacks

  // 节点点击
  chartInstance.on('click', (params) => {
    if (params.dataType === 'node' && onNodeClick) {
      onNodeClick(params.data.raw, params.data)
    } else if (params.dataType === 'edge' && onEdgeClick) {
      onEdgeClick(params.data)
    }
  })

  // 空白处点击（通过 zrender 事件）
  chartInstance.getZr().on('click', (params) => {
    if (!params.target && onCanvasClick) {
      onCanvasClick()
    }
  })

  // 鼠标悬停高亮关联
  chartInstance.on('mouseover', (params) => {
    if (params.dataType === 'node') {
      chartInstance.dispatchAction({
        type: 'highlight',
        seriesIndex: 0,
        dataIndex: params.dataIndex
      })
    }
  })

  chartInstance.on('mouseout', (params) => {
    if (params.dataType === 'node') {
      chartInstance.dispatchAction({
        type: 'downplay',
        seriesIndex: 0,
        dataIndex: params.dataIndex
      })
    }
  })
}

/**
 * 高亮指定节点及其关联路径
 * @param {Object} chartInstance - ECharts 实例
 * @param {string} nodeId - 节点 ID
 * @param {Object} graphData - 完整图谱数据
 */
export function highlightNodePath(chartInstance, nodeId, graphData) {
  // 找到所有关联的节点和连线
  const relatedNodes = new Set([nodeId])
  const relatedLinks = new Set()

  graphData.links.forEach((link, index) => {
    if (link.source === nodeId || link.target === nodeId) {
      relatedLinks.add(index)
      relatedNodes.add(link.source)
      relatedNodes.add(link.target)
    }
  })

  // 先取消所有高亮
  chartInstance.dispatchAction({ type: 'downplay', seriesIndex: 0 })

  // 高亮关联节点
  relatedNodes.forEach(id => {
    const nodeIndex = graphData.nodes.findIndex(n => n.id === id)
    if (nodeIndex !== -1) {
      chartInstance.dispatchAction({
        type: 'highlight',
        seriesIndex: 0,
        dataIndex: nodeIndex
      })
    }
  })
}

// ==================== 导出图片 ====================

/**
 * 导出图谱为图片
 * @param {Object} chartInstance - ECharts 实例
 * @param {string} filename - 文件名
 * @param {Object} options - 导出选项
 */
export function exportGraphImage(chartInstance, filename = '产业链图谱', options = {}) {
  const url = chartInstance.getDataURL({
    type: options.type || 'png',
    pixelRatio: options.pixelRatio || 2,
    backgroundColor: options.backgroundColor || '#ffffff'
  })

  const link = document.createElement('a')
  link.download = `${filename}.png`
  link.href = url
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

// ==================== 默认导出 ====================
export default {
  CHAIN_COLORS,
  NODE_SIZES,
  CANVAS_CONFIG,
  buildChainGraphOption,
  calculateTreeLayout,
  autoAssignLayerIndex,
  transformApiData,
  transformChainKnowledgeGraph,
  registerGraphEvents,
  highlightNodePath,
  exportGraphImage
}
