import re

with open(r'e:\ai_stock\stock-frontend\src\views\chain\IndustryChainGraph.vue', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update imports
imports_replacement = """
import { ref, onMounted, onUnmounted, nextTick, computed, watch } from 'vue'
import * as echarts from 'echarts'
import { marked } from 'marked'
import {
  Search, Download, MagicStick, FolderOpened,
  ArrowLeft, ArrowRight, Close, Pointer
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { 
  getIndustryChainGraph, 
  getIndustryChainCompanies, 
  getIndustryChainResearchReport,
  getChainPrices 
} from '@/api/industryChain'
import config from '@/utils/echarts-chain-config'
"""
content = re.sub(
    r"import \{ ref.*?from 'axios'", 
    imports_replacement.strip(), 
    content, 
    flags=re.DOTALL
)

# 2. Update loadGraphData
load_graph_data_replacement = """
async function loadGraphData(industryName) {
  if (!chartInstance) chartInstance = echarts.init(chartRef.value);
  chartInstance.showLoading();
  try {
    const res = await getIndustryChainGraph(industryName, depth.value);
    if (!res || !res.nodes) {
        chartInstance.hideLoading();
        return;
    }
    
    // Fetch prices for company nodes
    const companyCodes = res.nodes
        .filter(n => n.stocks && n.stocks.length > 0)
        .map(n => n.stocks);
        
    let pricesMap = {};
    if (companyCodes.length > 0) {
        const pricesRes = await getChainPrices(companyCodes.join(','));
        if (pricesRes && pricesRes.data) {
            pricesMap = pricesRes.data;
        }
    }
    
    // Map prices back to nodes
    res.nodes = res.nodes.map(n => {
        const priceData = pricesMap[n.stocks] || {};
        return {
            ...n,
            changePct: priceData.change_pct || 0,
            price: priceData.price || 0,
            turnover: priceData.turnover || 0
        };
    });
    
    graphData.value = res;
    renderGraph();
  } catch (error) {
    console.error("Failed to load graph:", error);
    ElMessage.error("加载图谱失败");
  } finally {
    chartInstance.hideLoading();
  }
}
"""
content = re.sub(
    r"async function loadGraphData\(industryId\) \{.*?renderGraph\(\)\n\}", 
    load_graph_data_replacement.strip(), 
    content, 
    flags=re.DOTALL
)

# 3. Update buildEchartsOption call
content = re.sub(
    r"buildEchartsOption\(",
    r"config.buildChainGraphOption(",
    content
)

# 4. Remove internal buildEchartsOption function
content = re.sub(
    r"// ==================== ECharts 配置构建 ====================.*?\}\n</script>",
    r"</script>",
    content,
    flags=re.DOTALL
)

# 5. Handle node click (fetch related stocks)
handle_chart_click_replacement = """
async function handleChartClick(params) {
  if (params.dataType === 'node') {
    const node = graphData.value.nodes.find(n => n.id === params.data.id)
    if (node) {
      selectedNode.value = node
      detailCollapsed.value = false
      activeTab.value = 'overview'
      nextTick(() => {
        initMiniKline()
      })
      
      // Fetch related stocks
      relatedStocks.value = [];
      try {
          if (node.category === 0) {
              // It's a company itself
              relatedStocks.value = [{
                  code: node.stocks,
                  name: node.name,
                  price: node.price || 0,
                  changePct: node.changePct || 0
              }];
          } else {
              // Product or Industry, fetch related companies
              const comps = await getIndustryChainCompanies(node.name);
              if (comps && comps.length > 0) {
                  const codes = comps.map(c => c.code).join(',');
                  const pricesRes = await getChainPrices(codes);
                  const pMap = pricesRes?.data || {};
                  relatedStocks.value = comps.map(c => ({
                      code: c.code,
                      name: c.name,
                      price: pMap[c.code]?.price || 0,
                      changePct: pMap[c.code]?.change_pct || 0
                  }));
              }
          }
      } catch (err) {
          console.error("Fetch companies error:", err);
      }
    }
  }
}
"""
content = re.sub(
    r"function handleChartClick\(params\) \{.*?\n\}\n\}",
    handle_chart_click_replacement.strip(),
    content,
    flags=re.DOTALL
)

# 6. Generate Report
generate_report_replacement = """
async function generateReport() {
  if (!selectedNode.value) {
    ElMessage.warning('请先选中一个产业链节点')
    return
  }

  reportLoading.value = true
  reportContent.value = ''

  try {
    const res = await getIndustryChainResearchReport(selectedNode.value.name);
    if (res && !res.error) {
        // Convert JSON to Markdown
        let md = `## 📄 ${selectedNode.value.name} 深度分析报告\\n\\n`;
        if (res.investment_logic) md += `### 一、核心投资逻辑\\n${res.investment_logic}\\n\\n`;
        if (res.value_distribution) md += `### 二、价值分布\\n${res.value_distribution}\\n\\n`;
        if (res.bottleneck) md += `### 三、卡脖子与壁垒环节\\n${res.bottleneck}\\n\\n`;
        if (res.cycle_position) md += `### 四、周期位置\\n${res.cycle_position}\\n\\n`;
        if (res.risk_warning) md += `### 五、风险警告\\n${res.risk_warning}\\n\\n`;
        
        md += `\\n> **生成时间**: ${new Date().toLocaleString()} | **数据源**: AI 投研引擎\\n`;
        reportContent.value = md;
    } else {
        throw new Error(res.error || '生成失败');
    }
  } catch (err) {
    ElMessage.error('研报生成失败: ' + err.message)
  } finally {
    reportLoading.value = false
  }
}
"""
content = re.sub(
    r"async function generateReport\(\) \{.*?\}\n\}",
    generate_report_replacement.strip(),
    content,
    flags=re.DOTALL
)

# 7. Remove getMockGraphData and getMockReport
content = re.sub(r"function getMockGraphData\(\) \{.*?(?=\n// ===)", "", content, flags=re.DOTALL)
content = re.sub(r"function getMockReport\(\) \{.*?(?=\n// ===)", "", content, flags=re.DOTALL)


with open(r'e:\ai_stock\stock-frontend\src\views\IndustryChainMap.vue', 'w', encoding='utf-8') as f:
    f.write(content)

print("Migration script completed successfully.")
