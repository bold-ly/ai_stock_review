<template>
  <el-dialog
    v-model="visible"
    :title="dialogTitle"
    width="min(660px, calc(100vw - 24px))"
    append-to-body
    class="legal-agreement-dialog"
  >
    <div class="legal-meta">
      <span>适用平台：开宝乐（Kepple）AI 智能复盘平台</span>
      <span v-if="legalVersion">协议版本：{{ legalVersion }}</span>
    </div>

    <el-tabs v-model="activeTab" class="legal-tabs">
      <el-tab-pane label="用户服务协议" name="terms">
        <div class="legal-scroll">
          <h4>一、协议范围与接受</h4>
          <p>1.1 本协议由您与开宝乐（Kepple）AI 智能复盘平台运营方（以下简称“本平台”）共同缔结。<template v-if="operator">运营主体为 {{ operator }}。</template></p>
          <p>1.2 您在注册、登录或使用本平台任一功能前，应当仔细阅读并充分理解本协议全部条款。您勾选同意或完成登录即视为已完全接受本协议的约束。</p>

          <h4>二、账号注册、实名核验与使用规范</h4>
          <p>2.1 您须使用本人合法有效的手机号码完成短信核验并注册账号，不得冒用他人手机号或提供虚假信息。</p>
          <p>2.2 账号仅限本人使用。为保障服务稳定与数据安全，系统启用<strong>单设备会话互斥保护</strong>，同一账号在新设备登录后，旧设备登录态将自动失效。</p>
          <p>2.3 禁止利用爬虫、自动化脚本、接口抓包、逆向工程或商业转售等方式高频访问或批量导出本平台行情及 AI 研判数据；一经发现，本平台有权限制访问、冻结或封禁账号。</p>

          <h4>三、会员权益、卡密与服务变更</h4>
          <p>3.1 本平台提供免费基础功能及 VIP1 / VIP2 / VIP3 / SVIP 分级会员权益（具体页面权限、行情延迟与实时推送范围以会员中心公示为准）。</p>
          <p>3.2 会员权益可通过平台支持的方式或有效卡密（CDK）激活。虚拟数字权益一经核销开通即开始消耗服务资源，除法律另有规定或平台原因导致服务完全不可用外，不支持无理由退换或折现。</p>
          <p>3.3 因上游行情源维护、网络故障、政策调整或不可抗力导致部分模块暂时降级或延迟的，本平台将在能力范围内尽快恢复并在页面提示降级状态。</p>

          <h4>四、知识产权</h4>
          <p>本平台所包含的界面设计、图表可视化组件、算法模型输出结构、品牌标识（Kepple / 开宝乐）及文档资料等知识产权均归本平台或相关权利人所有，未经书面授权不得复制、传播或用于商业用途。</p>

          <h4>五、违约责任与争议解决</h4>
          <p>本协议的订立、执行与解释适用中华人民共和国法律。因本协议引起的争议，双方应友好协商解决；协商不成的，任一方可向本平台运营方所在地有管辖权的人民法院提起诉讼。</p>
        </div>
      </el-tab-pane>

      <el-tab-pane label="隐私政策" name="privacy">
        <div class="legal-scroll">
          <h4>一、我们如何收集与使用您的信息</h4>
          <p>1.1 <strong>账号注册与登录</strong>：收集您的手机号码、短信验证码校验记录及您设置的登录密码（经 bcrypt 单向加盐哈希后存储，平台不保存明文密码）。</p>
          <p>1.2 <strong>个人资料与自选偏好</strong>：收集您主动填写的昵称、头像、绑定邮箱以及自选股列表、复盘关注偏好，仅用于跨页面同步与个性化展示。</p>
          <p>1.3 <strong>安全风控与操作日志</strong>：记录您的登录时间、客户端 IP、会话标识（session_id）、异常登录失败次数及会员兑换记录，用于防刷短信、防暴力破解与异常审计。</p>

          <h4>二、信息存储、保护与共享边界</h4>
          <p>2.1 您的数据存储于中华人民共和国境内的受控数据库与缓存节点，并采用传输加密、接口鉴权与权限隔离机制保护。</p>
          <p>2.2 除为完成短信下发（向短信网关服务商仅传递手机号及完成发送所需的请求参数）或依法律法规/监管要求必须披露外，我们<strong>不会向任何无关第三方出售、出租或共享您的个人信息</strong>。</p>

          <h4>三、您的权利</h4>
          <p>3.1 您可在个人中心随时查看或修改昵称、头像、绑定邮箱，并通过短信核验换绑手机号或修改密码。</p>
          <p>3.2 您可点击退出登录主动触发服务端会话吊销，使当前设备令牌立即失效。</p>
          <p>3.3 如需账号注销、数据导出或隐私咨询，请通过平台公布的隐私联系方式提交申请。<template v-if="privacyEmail">隐私联系邮箱为 {{ privacyEmail }}。</template></p>

          <h4>四、未成年人保护</h4>
          <p>本平台面向具备完全民事行为能力的成年投资者提供金融复盘工具服务，不建议未满 18 周岁的未成年人注册或使用。</p>
        </div>
      </el-tab-pane>

      <el-tab-pane label="投研风险提示" name="disclaimer">
        <div class="legal-scroll">
          <h4>一、非证券投资咨询声明</h4>
          <p>1.1 开宝乐（Kepple）AI 智能复盘平台属于<strong>市场信息整理与辅助投研软件工具</strong>，不具备证券投资咨询或资产管理业务资质。</p>
          <p>1.2 平台所展示的实时/历史行情、涨停板统计、资金流向、异动归类、历史回溯及 AI 复盘解读，均基于公开市场数据按既定算法或大语言模型自动化生成，<strong>仅供投研参考，不构成任何买入、卖出、持有或仓位配置的投资建议</strong>。</p>

          <h4>二、数据真实性与局限性提示</h4>
          <p>2.1 盘中行情、资金流与公告快讯依赖第三方数据源，可能因网络延迟、源站限流或盘后修正出现短暂滞后或偏差，请以交易所及上市公司官方公告为准。</p>
          <p>2.2 历史相似异动回溯及 T+1/T+3/T+5 表现统计仅反映历史样本分布，<strong>历史表现不代表未来收益</strong>，亦不构成收益承诺或保本保证。</p>

          <h4>三、风险自担原则</h4>
          <p>股市有风险，投资需谨慎。您基于本平台任何数据、图表或 AI 文本所作出的交易决策及其产生的一切盈亏与法律责任，均由您本人独立判断并全额承担。</p>
        </div>
      </el-tab-pane>
    </el-tabs>

    <template #footer>
      <el-button type="primary" @click="visible = false">我已阅读并知晓</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'

const operator = import.meta.env.VITE_LEGAL_OPERATOR?.trim()
const privacyEmail = import.meta.env.VITE_LEGAL_PRIVACY_EMAIL?.trim()
const legalVersion = import.meta.env.VITE_LEGAL_VERSION?.trim() || '2026-12-14'

const visible = ref(false)
const activeTab = ref('terms')

const dialogTitle = computed(() => {
  if (activeTab.value === 'privacy') return '隐私政策'
  if (activeTab.value === 'disclaimer') return '投研风险提示'
  return '用户服务协议'
})

const open = (tab = 'terms') => {
  activeTab.value = tab || 'terms'
  visible.value = true
}

defineExpose({ open })
</script>

<style scoped>
.legal-meta {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  margin-bottom: 10px;
}
.legal-scroll {
  max-height: min(380px, 48dvh);
  overflow-y: auto;
  padding: 10px 8px 6px 2px;
  line-height: 1.75;
  font-size: 13px;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
}
.legal-scroll h4 {
  margin: 14px 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.legal-scroll h4:first-child {
  margin-top: 0;
}
.legal-scroll p {
  margin: 0 0 8px;
}
</style>
