import * as echarts from 'echarts'

export const APP_FONT_FAMILY = "'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif"

let installed = false

/**
 * 为全站所有 ECharts 实例注册统一默认字体（Canvas 不继承 CSS font-family）。
 * 通过 registerPreprocessor 拦截所有 setOption 调用，确保未显式指定 fontFamily 的
 * 坐标轴、图例、标题、标签、提示框等统一继承 APP_FONT_FAMILY。
 */
export function setupEChartsGlobalFont() {
  if (installed) return
  installed = true

  echarts.registerPreprocessor((option) => {
    if (!option || typeof option !== 'object') return
    if (!option.textStyle || typeof option.textStyle !== 'object') {
      option.textStyle = { fontFamily: APP_FONT_FAMILY }
    } else if (!option.textStyle.fontFamily) {
      option.textStyle.fontFamily = APP_FONT_FAMILY
    }
  })
}
