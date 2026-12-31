<template>
  <div class="welcome-container" :class="{ 'is-tech': currentTheme === 'tech' }">
    <!-- 双主题交互 Canvas 动态背景与轻量设置面板 -->
    <WelcomeDynamicBg />

    <!-- Header -->
    <header class="welcome-header">
      <div class="header-inner">
        <div class="logo" @click="scrollToTop">
          <KeppleLogo size="md" />
          <span class="logo-divider"></span>
          <span class="logo-text">开宝乐</span>
          <span class="logo-sub">智能复盘</span>
        </div>

        <nav class="header-nav">
          <a href="#features" class="nav-link" @click.prevent="scrollToSection('features')">核心功能</a>
          <a href="#comparison" class="nav-link" @click.prevent="scrollToSection('comparison')">效率对比</a>
          <a href="#workflow" class="nav-link" @click.prevent="scrollToSection('workflow')">复盘流程</a>
          <a href="#faq" class="nav-link" @click.prevent="scrollToSection('faq')">常见问题</a>
          <a href="/user-manual.html" target="_blank" rel="noopener noreferrer" class="nav-link">使用手册</a>
        </nav>

        <div class="header-actions">
          <el-button round class="action-btn welcome-theme-toggle" @click="setTheme(currentTheme === 'tech' ? 'minimal' : 'tech')">
            {{ currentTheme === 'tech' ? '简约风' : '科技风' }}
          </el-button>
          <el-button round class="action-btn" @click="showLoginPanel('login')">登录</el-button>
          <el-button type="primary" round class="action-btn-primary" @click="showLoginPanel('register')">免费注册</el-button>
        </div>
      </div>
    </header>

    <!-- Main Hero Section -->
    <main id="features" class="welcome-main">
      <!-- Left Content -->
      <div class="left-content">
        <div class="badge">
          <span class="badge-dot"></span>
          AI 智能驱动的复盘平台
        </div>
        <h1 class="main-title">
          让复盘更简单<br />
          让投资更<span class="highlight">智能</span>
        </h1>
        <p class="subtitle">
          集成 AI 新闻分析、板块资金流向、情绪周期等九大核心模块，
          <span class="subtitle-strong">3 分钟看清市场主线</span>，告别盲目盯盘。
        </p>

        <div class="hero-cta-row">
          <el-button type="primary" size="large" round class="hero-btn-primary" @click="openPreviewByTitle('系统总览')">
            立即免费体验
          </el-button>
          <el-button size="large" round class="hero-btn-secondary" @click="showLoginPanel('login')">
            登录 / 注册
          </el-button>
        </div>

        <!-- Feature Cards (3x3) -->
        <div class="feature-grid">
          <div
            v-for="(card, index) in featureCards"
            :key="index"
            class="feature-card"
            @click="openPreviewModal(card)"
          >
            <span class="preview-pill">可预览</span>
            <div class="card-icon-box" :style="{ background: card.bg, color: card.color }">
              <el-icon :size="20"><component :is="card.iconComp" /></el-icon>
            </div>
            <div class="card-title">{{ card.title }}</div>
            <div class="card-desc">{{ card.desc }}</div>
          </div>
        </div>

        <!-- Stats -->
        <div class="stats-container">
          <div class="stat-item">
            <div class="stat-value">50+</div>
            <div class="stat-label">核心指标</div>
          </div>
          <div class="stat-divider"></div>
          <div class="stat-item">
            <div class="stat-value">40+</div>
            <div class="stat-label">数据追踪</div>
          </div>
          <div class="stat-divider"></div>
          <div class="stat-item">
            <div class="stat-value">9</div>
            <div class="stat-label">可预览分析模块</div>
          </div>
        </div>
      </div>

      <!-- Right Panel: Default Mini Dashboard OR Slide-in Auth Card -->
      <div ref="rightPanelRef" class="right-panel">
        <transition name="fade-slide" mode="out-in">
          <!-- 登录 / 注册卡片 -->
          <div v-if="activePanel" key="auth" class="auth-card">
            <el-icon class="close-btn" title="返回今日复盘速览" @click="closePanel"><Close /></el-icon>

            <!-- Login View -->
            <div v-if="activePanel === 'login'" class="auth-view">
              <h2 class="auth-title">欢迎回来</h2>
              <p class="auth-subtitle">登录账号，开启智能复盘之旅</p>

              <div class="auth-tabs">
                <div class="auth-tab active">登录</div>
                <div class="auth-tab" @click="showLoginPanel('register')">注册</div>
              </div>

              <div class="login-mode-switch">
                <button
                  type="button"
                  class="mode-pill"
                  :class="{ active: loginMode === 'password' }"
                  @click="loginMode = 'password'"
                >
                  密码登录
                </button>
                <button
                  type="button"
                  class="mode-pill"
                  :class="{ active: loginMode === 'sms' }"
                  @click="loginMode = 'sms'"
                >
                  短信快捷登录
                </button>
              </div>

              <!-- 密码登录表单 -->
              <el-form v-if="loginMode === 'password'" :model="loginForm" class="auth-form" @submit.prevent="handleLogin">
                <div class="form-label">用户名 / 手机号 / 邮箱</div>
                <el-form-item>
                  <el-input v-model="loginForm.username" placeholder="请输入手机号、邮箱或用户名" size="large" />
                </el-form-item>

                <div class="form-label">密码</div>
                <el-form-item>
                  <el-input
                    v-model="loginForm.password"
                    type="password"
                    placeholder="请输入密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <template v-if="requireLoginCaptcha">
                  <div class="form-label">图形验证码</div>
                  <el-form-item>
                    <div class="inline-verify-row">
                      <el-input v-model="loginForm.captchaCode" placeholder="请输入图形验证码" maxlength="6" size="large" />
                      <button type="button" class="captcha-img-btn" @click="refreshWelcomeCaptcha" title="点击刷新">
                        <img v-if="welcomeCaptchaImage" :src="welcomeCaptchaImage" alt="验证码" />
                        <span v-else>刷新</span>
                      </button>
                    </div>
                  </el-form-item>
                </template>

                <div class="form-options">
                  <el-checkbox v-model="loginForm.remember">记住我</el-checkbox>
                  <a href="javascript:void(0)" class="forgot-pwd" @click="showLoginPanel('reset')">忘记密码？</a>
                </div>

                <div class="terms-check-row">
                  <el-checkbox v-model="agreedTerms">
                    <span class="terms-inline">
                      已阅读并同意
                      <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
                      <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
                      与
                      <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
                    </span>
                  </el-checkbox>
                </div>

                <el-button type="primary" size="large" class="submit-btn" :loading="loginLoading" native-type="submit">
                  登录
                </el-button>
              </el-form>

              <!-- 短信快捷登录表单 -->
              <el-form v-else :model="smsLoginForm" class="auth-form" @submit.prevent="handleSmsLogin">
                <div class="form-label">手机号</div>
                <el-form-item>
                  <el-input v-model="smsLoginForm.phone" placeholder="请输入11位手机号" size="large" />
                </el-form-item>

                <div class="form-label">图形验证码</div>
                <el-form-item>
                  <div class="inline-verify-row">
                    <el-input v-model="smsLoginForm.captchaCode" placeholder="发短信前填写" maxlength="6" size="large" />
                    <button type="button" class="captcha-img-btn" @click="refreshWelcomeCaptcha" title="点击刷新">
                      <img v-if="welcomeCaptchaImage" :src="welcomeCaptchaImage" alt="验证码" />
                      <span v-else>刷新</span>
                    </button>
                  </div>
                </el-form-item>

                <div class="form-label">短信验证码</div>
                <el-form-item>
                  <div class="inline-verify-row">
                    <el-input
                      v-model="smsLoginForm.code"
                      name="sms_login_code"
                      autocomplete="one-time-code"
                      placeholder="6位短信验证码"
                      maxlength="6"
                      size="large"
                    />
                    <el-button
                      type="primary"
                      plain
                      size="large"
                      :loading="smsSending"
                      :disabled="smsSending || smsRemaining(smsLoginForm.phone) > 0 || !/^1[3-9]\d{9}$/.test(smsLoginForm.phone) || !smsLoginForm.captchaCode"
                      @click="handleSendWelcomeSms('login', smsLoginForm.phone, smsLoginForm.captchaCode)"
                    >
                      {{ smsRemaining(smsLoginForm.phone) > 0 ? `${smsRemaining(smsLoginForm.phone)}s 后重发` : '获取验证码' }}
                    </el-button>
                  </div>
                </el-form-item>

                <div class="form-label">推荐码（选填，新号共得 10 天体验）</div>
                <el-form-item>
                  <el-input
                    v-model="smsLoginForm.inviteCode"
                    name="sms_invite_code"
                    autocomplete="off"
                    placeholder="如有好友推荐码可填写"
                    maxlength="20"
                    clearable
                    size="large"
                    @input="smsInviteSource = 'manual'"
                  />
                </el-form-item>

                <div class="terms-check-row">
                  <el-checkbox v-model="agreedTerms">
                    <span class="terms-inline">
                      已阅读并同意
                      <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
                      <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
                      与
                      <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
                    </span>
                  </el-checkbox>
                </div>

                <el-button type="primary" size="large" class="submit-btn" :loading="loginLoading" native-type="submit">
                  短信登录 / 自动注册
                </el-button>
              </el-form>
            </div>

            <!-- Register View -->
            <div v-if="activePanel === 'register'" class="auth-view">
              <h2 class="auth-title">创建账号</h2>
              <p class="auth-subtitle">免费注册，解锁全部实时复盘看板</p>

              <div class="auth-tabs">
                <div class="auth-tab" @click="showLoginPanel('login')">登录</div>
                <div class="auth-tab active">注册</div>
              </div>

              <el-form ref="registerFormRef" :model="registerForm" :rules="registerRules" class="auth-form" @submit.prevent="handleRegister">
                <div class="form-label">手机号</div>
                <el-form-item prop="phone">
                  <el-input v-model="registerForm.phone" placeholder="请输入手机号" size="large" />
                </el-form-item>

                <div class="form-label">图形验证码</div>
                <el-form-item>
                  <div class="inline-verify-row">
                    <el-input v-model="registerForm.captchaCode" placeholder="发短信前填写" maxlength="6" size="large" />
                    <button type="button" class="captcha-img-btn" @click="refreshWelcomeCaptcha" title="点击刷新">
                      <img v-if="welcomeCaptchaImage" :src="welcomeCaptchaImage" alt="验证码" />
                      <span v-else>刷新</span>
                    </button>
                  </div>
                </el-form-item>

                <div class="form-label">短信验证码</div>
                <el-form-item prop="smsCode">
                  <div class="inline-verify-row">
                    <el-input
                      v-model="registerForm.smsCode"
                      name="register_sms_code"
                      autocomplete="one-time-code"
                      placeholder="请输入6位短信验证码"
                      maxlength="6"
                      size="large"
                    />
                    <el-button
                      type="primary"
                      plain
                      size="large"
                      :loading="smsSending"
                      :disabled="smsSending || smsRemaining(registerForm.phone) > 0 || !/^1[3-9]\d{9}$/.test(registerForm.phone) || !registerForm.captchaCode"
                      @click="handleSendWelcomeSms('register', registerForm.phone, registerForm.captchaCode)"
                    >
                      {{ smsRemaining(registerForm.phone) > 0 ? `${smsRemaining(registerForm.phone)}s 后重发` : '获取验证码' }}
                    </el-button>
                  </div>
                </el-form-item>

                <div class="form-label">密码 (6~20位，含字母与数字)</div>
                <el-form-item prop="password">
                  <el-input
                    v-model="registerForm.password"
                    type="password"
                    placeholder="请输入密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div class="form-label">确认密码</div>
                <el-form-item prop="confirmPassword">
                  <el-input
                    v-model="registerForm.confirmPassword"
                    type="password"
                    placeholder="请确认密码"
                    size="large"
                    show-password
                  />
                </el-form-item>

                <div v-if="welcomeReferralBanner && registerInviteSource === 'auto'" class="referral-invite-banner">
                  <div class="referral-banner-main">
                    <span class="referral-badge">受邀专享</span>
                    <span>已自动应用推荐码 <b class="num-text">{{ registerForm.inviteCode }}</b>，新用户注册即得 <b>10 天</b>全功能体验</span>
                  </div>
                  <a href="javascript:void(0)" class="referral-clear-link" @click="clearWelcomeSmsInvite()">清除</a>
                </div>
                <template v-else>
                  <div class="form-label">推荐码（选填）</div>
                  <el-form-item>
                    <el-input
                      v-model="registerForm.inviteCode"
                      name="register_invite_code"
                      autocomplete="off"
                      placeholder="请输入邀请码"
                      size="large"
                      maxlength="20"
                      clearable
                      @input="registerInviteSource = 'manual'"
                    />
                  </el-form-item>
                </template>

                <div class="terms-check-row">
                  <el-checkbox v-model="agreedTerms">
                    <span class="terms-inline">
                      已阅读并同意
                      <a href="javascript:void(0)" @click.stop="openAgreement('terms')">《用户服务协议》</a>
                      <a href="javascript:void(0)" @click.stop="openAgreement('privacy')">《隐私政策》</a>
                      与
                      <a href="javascript:void(0)" @click.stop="openAgreement('disclaimer')">《投研风险提示》</a>
                    </span>
                  </el-checkbox>
                </div>

                <el-button type="primary" size="large" class="submit-btn" :loading="registerLoading" native-type="submit">
                  立即注册
                </el-button>
              </el-form>
            </div>

            <!-- Reset Password View -->
            <div v-if="activePanel === 'reset'" class="auth-view">
              <h2 class="auth-title">找回密码</h2>
              <p class="auth-subtitle">通过已绑定手机号短信验证重置密码</p>

              <el-form ref="resetFormRef" :model="resetForm" :rules="resetRules" class="auth-form" @submit.prevent="handleResetPassword">
                <div class="form-label">已注册手机号</div>
                <el-form-item prop="phone">
                  <el-input v-model="resetForm.phone" placeholder="请输入手机号" size="large" />
                </el-form-item>

                <div class="form-label">图形验证码</div>
                <el-form-item>
                  <div class="inline-verify-row">
                    <el-input v-model="resetForm.captchaCode" placeholder="发短信前填写" maxlength="6" size="large" />
                    <button type="button" class="captcha-img-btn" @click="refreshWelcomeCaptcha" title="点击刷新">
                      <img v-if="welcomeCaptchaImage" :src="welcomeCaptchaImage" alt="验证码" />
                      <span v-else>刷新</span>
                    </button>
                  </div>
                </el-form-item>

                <div class="form-label">短信验证码</div>
                <el-form-item prop="smsCode">
                  <div class="inline-verify-row">
                    <el-input v-model="resetForm.smsCode" placeholder="请输入6位短信验证码" maxlength="6" size="large" />
                    <el-button
                      type="primary"
                      plain
                      size="large"
                      :loading="smsSending"
                      :disabled="smsSending || smsRemaining(resetForm.phone) > 0 || !/^1[3-9]\d{9}$/.test(resetForm.phone) || !resetForm.captchaCode"
                      @click="handleSendWelcomeSms('reset_password', resetForm.phone, resetForm.captchaCode)"
                    >
                      {{ smsRemaining(resetForm.phone) > 0 ? `${smsRemaining(resetForm.phone)}s 后重发` : '获取验证码' }}
                    </el-button>
                  </div>
                </el-form-item>

                <div class="form-label">新密码 (6~20位，含字母与数字)</div>
                <el-form-item prop="newPassword">
                  <el-input v-model="resetForm.newPassword" type="password" placeholder="请输入新密码" size="large" show-password />
                </el-form-item>

                <div class="form-label">确认新密码</div>
                <el-form-item prop="confirmPassword">
                  <el-input v-model="resetForm.confirmPassword" type="password" placeholder="请再次输入新密码" size="large" show-password />
                </el-form-item>

                <el-button type="primary" size="large" class="submit-btn" :loading="resetLoading" native-type="submit">
                  重置密码
                </el-button>
                <div class="form-options" style="justify-content: center; margin-top: 0;">
                  <a href="javascript:void(0)" class="forgot-pwd" @click="showLoginPanel('login')">返回登录</a>
                </div>
              </el-form>
            </div>
          </div>

          <!-- 默认：今日复盘速览微缩看板 -->
          <div v-else key="preview" class="mini-dashboard-card">
            <div class="mini-card-header">
              <div class="mini-header-left">
                <span class="live-dot"></span>
                <span class="mini-title">今日复盘速览</span>
              </div>
              <span class="mini-tag">实时风向标示例</span>
            </div>

            <!-- 市场情绪仪表盘 -->
            <div class="sentiment-gauge-box">
              <svg class="gauge-svg" viewBox="0 0 180 100" aria-hidden="true">
                <path
                  class="gauge-track"
                  d="M 20 88 A 70 70 0 0 1 160 88"
                  fill="none"
                  stroke="#e6eefc"
                  stroke-width="14"
                  stroke-linecap="round"
                />
                <path
                  d="M 20 88 A 70 70 0 0 1 160 88"
                  fill="none"
                  stroke="url(#gaugeGrad)"
                  stroke-width="14"
                  stroke-linecap="round"
                  stroke-dasharray="220"
                  stroke-dashoffset="62"
                />
                <defs>
                  <linearGradient id="gaugeGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stop-color="#3b71ff" />
                    <stop offset="55%" stop-color="#f59e0b" />
                    <stop offset="100%" stop-color="#ef4444" />
                  </linearGradient>
                </defs>
              </svg>
              <div class="gauge-center">
                <div class="gauge-score">72<span class="gauge-unit">分</span></div>
                <div class="gauge-label">市场情绪：<span class="hot-text">活跃 · 主升发酵</span></div>
              </div>
            </div>

            <!-- AI 核心结论 -->
            <div class="ai-summary-box">
              <div class="ai-box-title">
                <el-icon color="#3b71ff"><Reading /></el-icon>
                <span>AI 核心结论</span>
              </div>
              <ul class="ai-bullets">
                <li>算力与半导体领涨两市，增量资金聚焦科技主线</li>
                <li>涨停家数保持高位，连板梯队完整，短线情绪活跃</li>
              </ul>
            </div>

            <!-- 主力资金净流入 Top 3 -->
            <div class="top-sectors-box">
              <div class="sectors-box-header">
                <span>主力资金净流入 Top 3</span>
                <span class="sectors-unit">单位：亿元</span>
              </div>
              <div v-for="sec in miniTopSectors" :key="sec.name" class="sector-bar-row">
                <span class="sector-name">{{ sec.name }}</span>
                <div class="sector-bar-track">
                  <div class="sector-bar-fill" :style="{ width: sec.percent + '%' }"></div>
                </div>
                <span class="sector-val">+{{ sec.value }}亿</span>
              </div>
            </div>

            <!-- 底部引导 -->
            <div class="mini-card-footer">
              <el-button link type="primary" class="mini-detail-btn" @click="openPreviewByTitle('系统总览')">
                查看完整总览 →
              </el-button>
              <el-button type="primary" round size="small" @click="showLoginPanel('register')">
                立即解锁实时数据
              </el-button>
            </div>
          </div>
        </transition>
      </div>
    </main>

    <!-- Section 2: 效率对比 -->
    <section id="comparison" class="landing-section">
      <div class="section-inner">
        <div v-reveal class="section-header">
          <span class="section-eyebrow">为什么选择开宝乐</span>
          <h2 class="section-title">告别低效手工复盘，3 分钟掌握全局</h2>
          <p class="section-desc">把原本分散在行情软件、资讯网站、表格统计中的复盘工作，一站式自动化呈现</p>
        </div>

        <div class="compare-grid">
          <div v-reveal="{ delay: 80 }" class="compare-card is-muted">
            <div class="compare-badge muted">传统手工复盘</div>
            <h3 class="compare-heading">耗时 2 小时+ · 数据割裂易遗漏</h3>
            <ul class="compare-list">
              <li><span class="dot-x">✕</span> 手动翻阅数十条财经新闻，难辨真假利好</li>
              <li><span class="dot-x">✕</span> 多个软件来回切换查涨停板、龙虎榜席位</li>
              <li><span class="dot-x">✕</span> 凭主观感觉判断市场情绪，容易追高踩坑</li>
              <li><span class="dot-x">✕</span> 板块资金与个股龙头缺乏联动，复盘不成体系</li>
            </ul>
          </div>

          <div v-reveal="{ delay: 180 }" class="compare-card is-highlight">
            <div class="compare-badge primary">开宝乐智能复盘</div>
            <h3 class="compare-heading">仅需 3 分钟 · 九大看板一键直达</h3>
            <ul class="compare-list">
              <li><span class="dot-ok">✓</span> AI 自动提炼当日消息面核心主线与利好利空</li>
              <li><span class="dot-ok">✓</span> 板块资金、涨停梯队、游资席位一屏聚合追踪</li>
              <li><span class="dot-ok">✓</span> 量化情绪周期曲线，客观定位冰点与高潮拐点</li>
              <li><span class="dot-ok">✓</span> 盘前到盘后全链路串联，普通投资者也能轻松上手</li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <!-- Section 3: 全天候复盘工作流 -->
    <section id="workflow" class="landing-section alt-bg">
      <div class="section-inner">
        <div v-reveal class="section-header">
          <span class="section-eyebrow">全天候复盘工作流</span>
          <h2 class="section-title">盘前 · 盘中 · 盘后，每一步都清晰从容</h2>
          <p class="section-desc">点击下方任意模块标签，无需注册即可直接体验真实数据看板</p>
        </div>

        <div class="workflow-grid">
          <div v-for="(step, idx) in workflowSteps" :key="step.num" v-reveal="{ delay: idx * 100 }" class="workflow-card">
            <div class="workflow-step-num">{{ step.num }}</div>
            <h3 class="workflow-title">{{ step.title }}</h3>
            <p class="workflow-desc">{{ step.desc }}</p>
            <div class="workflow-tags">
              <button
                v-for="mod in step.modules"
                :key="mod"
                type="button"
                class="workflow-pill"
                @click="openPreviewByTitle(mod)"
              >
                {{ mod }} ↗
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Section 4: 常见问题 FAQ -->
    <section id="faq" class="landing-section">
      <div class="section-inner">
        <div v-reveal class="section-header">
          <span class="section-eyebrow">常见问题</span>
          <h2 class="section-title">快速了解开宝乐</h2>
        </div>

        <div class="faq-grid">
          <div v-for="(item, idx) in faqList" :key="idx" v-reveal="{ delay: idx * 80 }" class="faq-card">
            <h4 class="faq-q">{{ item.q }}</h4>
            <p class="faq-a">{{ item.a }}</p>
          </div>
        </div>

        <!-- Bottom CTA Banner -->
        <div v-reveal="{ delay: 120 }" class="bottom-cta-banner">
          <div class="cta-text-group">
            <h2 class="cta-title">开启你的智能复盘之旅</h2>
            <p class="cta-sub">立即注册账号，解锁全部实时行情追踪、AI 新闻解析与情绪周期工具</p>
          </div>
          <div class="cta-actions">
            <el-button size="large" round class="cta-white-btn" @click="showLoginPanel('register')">
              免费注册体验
            </el-button>
          </div>
        </div>
      </div>
    </section>

    <footer class="welcome-footer">
      <span>© {{ new Date().getFullYear() }} 开宝乐 · AI 智能复盘平台</span>
      <span class="footer-tip">本平台数据与分析仅供参考，不构成投资建议</span>
    </footer>



    <!-- Preview Modal -->
    <el-dialog
      v-model="previewVisible"
      width="min(1360px, 95vw)"
      top="2.5vh"
      class="preview-dialog"
      destroy-on-close
    >
      <template #header>
        <div class="preview-dialog-header">
          <span class="preview-dialog-title">{{ currentPreview?.title }}</span>
          <el-tag type="primary" effect="light" size="small" round>示例数据预览</el-tag>
        </div>
      </template>
      <div class="preview-content-actual">
        <div class="preview-scroll-container">
          <!-- 当日热点特殊处理：展示两个组件 -->
          <template v-if="currentPreview?.title === '当日热点'">
            <div class="compound-preview">
              <PopularityRank :is-preview="true" class="preview-scale" />
              <div class="compound-divider"></div>
              <HotDayExpectation :is-preview="true" class="preview-scale" />
            </div>
          </template>
          <!-- 其他单个组件 -->
          <template v-else-if="currentPreviewComponent">
            <component :is="currentPreviewComponent" :is-preview="true" class="preview-scale" />
          </template>
        </div>
        <div class="mock-footer">
          <el-button @click="previewVisible = false">继续浏览</el-button>
          <el-button type="primary" @click="handlePreviewRegister">立即注册解锁</el-button>
        </div>
      </div>
    </el-dialog>

    <LegalAgreementModal ref="agreementModalRef" />
    <SliderVerifyModal ref="sliderModalRef" />
  </div>
</template>

<script setup>
import { ref, reactive, defineAsyncComponent, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  TrendCharts, Close, Reading, Wallet, DataAnalysis,
  Opportunity, Odometer, Compass, Trophy, Sunny, Aim
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import {
  getCaptcha,
  sendSms,
  loginBySms,
  login as loginApi,
  register as registerApi,
  resetPassword as resetPasswordApi,
  checkReferralCode
} from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { usePreferencesStore } from '@/stores/preferences'
import { useTheme } from '@/composables/useTheme'
import KeppleLogo from '@/components/KeppleLogo.vue'
import WelcomeDynamicBg from '@/components/WelcomeDynamicBg.vue'
import { useSmsCooldown } from '@/composables/useSmsCooldown'
import {
  captureReferralFromUrl,
  clearStoredReferral,
  getStoredReferral,
  isVirtualCarrierPhone,
  buildInvitePayload
} from '@/utils/referral'
import LegalAgreementModal from '@/components/LegalAgreementModal.vue'
import SliderVerifyModal from '@/components/SliderVerifyModal.vue'

const { currentTheme, setTheme } = useTheme()
let revealObserver = null

const vReveal = {
  mounted(el, binding) {
    const delay = binding.value?.delay || 0
    el.classList.add('reveal-item')
    el.style.setProperty('--reveal-delay', `${delay}ms`)

    if (typeof IntersectionObserver === 'undefined') {
      el.classList.add('is-revealed')
      return
    }
    if (!revealObserver) {
      revealObserver = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add('is-revealed')
            } else {
              entry.target.classList.remove('is-revealed')
            }
          })
        },
        { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }
      )
    }
    revealObserver.observe(el)
  },
}

onMounted(async () => {
  captureReferralFromUrl(route.query)
  const stored = getStoredReferral()
  if (stored?.code) {
    applyWelcomeStoredReferral()
    try {
      const res = await checkReferralCode(stored.code)
      if (res?.success && res?.data?.valid && getStoredReferral()?.code === stored.code) {
        welcomeReferralBanner.value = stored.code
        loginMode.value = 'sms'
        showLoginPanel('login')
      } else if (res?.success && getStoredReferral()?.code === stored.code) {
        clearWelcomeSmsInvite(stored.code)
      }
    } catch {
      // 静默忽略校验失败，不阻塞欢迎页展示
    }
  }
})

onUnmounted(() => {
  window.__PREVIEW_MODE__ = false
  if (revealObserver) {
    revealObserver.disconnect()
    revealObserver = null
  }
})

const NewsAnalysis = defineAsyncComponent(() => import('./NewsAnalysis.vue'))
const CapitalSectorFlow = defineAsyncComponent(() => import('./CapitalSectorFlow.vue'))
const Dashboard = defineAsyncComponent(() => import('./Dashboard.vue'))
const ThemeConcept = defineAsyncComponent(() => import('./ThemeConcept.vue'))
const SentimentCycle = defineAsyncComponent(() => import('./SentimentCycle.vue'))
const LeaderLimitUp = defineAsyncComponent(() => import('./LeaderLimitUp.vue'))
const CapitalHotMoneyDirection = defineAsyncComponent(() => import('./CapitalHotMoneyDirection.vue'))
const DragonTigerList = defineAsyncComponent(() => import('./DragonTigerList.vue'))
const PopularityRank = defineAsyncComponent(() => import('./PopularityRank.vue'))
const HotDayExpectation = defineAsyncComponent(() => import('./HotDayExpectation.vue'))

const componentMap = {
  'AI新闻分析': NewsAnalysis,
  '板块资金': CapitalSectorFlow,
  '系统总览': Dashboard,
  '概念题材': ThemeConcept,
  '情绪周期': SentimentCycle,
  '涨停复盘': LeaderLimitUp,
  '游资动向': CapitalHotMoneyDirection,
  '龙虎榜': DragonTigerList,
  '当日热点': HotDayExpectation,
}

const route = useRoute()
const router = useRouter()

// Feature Cards Data (9 大核心功能)
const featureCards = ref([
  { title: 'AI新闻分析', desc: '3秒提炼消息面利好利空', iconComp: Reading, color: '#3b71ff', bg: 'linear-gradient(135deg, #e8f0ff, #d5e4ff)' },
  { title: '板块资金', desc: '主力资金净流入实时追踪', iconComp: Wallet, color: '#059669', bg: 'linear-gradient(135deg, #e6f9f0, #cef2e2)' },
  { title: '系统总览', desc: '大盘分时与核心指标总览', iconComp: DataAnalysis, color: '#2563eb', bg: 'linear-gradient(135deg, #e0edff, #c7dfff)' },
  { title: '概念题材', desc: '热门概念与领涨龙头挖掘', iconComp: Opportunity, color: '#d97706', bg: 'linear-gradient(135deg, #fef3c7, #fde68a)' },
  { title: '情绪周期', desc: '精准识别冰点与高潮拐点', iconComp: Odometer, color: '#7c3aed', bg: 'linear-gradient(135deg, #f3e8ff, #e4d4ff)' },
  { title: '涨停复盘', desc: '连板梯队与晋级脉络复盘', iconComp: TrendCharts, color: '#dc2626', bg: 'linear-gradient(135deg, #fee2e2, #fecaca)' },
  { title: '游资动向', desc: '一线游资席位与主攻方向', iconComp: Compass, color: '#0284c7', bg: 'linear-gradient(135deg, #e0f2fe, #bae6fd)' },
  { title: '龙虎榜', desc: '机构与游资净买额排行', iconComp: Trophy, color: '#ea580c', bg: 'linear-gradient(135deg, #ffedd5, #fed7aa)' },
  { title: '当日热点', desc: '盘面焦点与人气榜聚合', iconComp: Sunny, color: '#e11d48', bg: 'linear-gradient(135deg, #ffe4e6, #fecdd3)' },
])

// 首页微缩看板示例数据
const miniTopSectors = [
  { name: 'AI算力', value: '38.5', percent: 92 },
  { name: '半导体设备', value: '27.4', percent: 68 },
  { name: '人形机器人', value: '19.2', percent: 48 },
]

// 全天候复盘工作流
const workflowSteps = [
  {
    num: '01',
    title: '盘前定方向',
    desc: '快速过一遍隔夜消息面与市场预期热点，开盘前做到心中有数。',
    modules: ['AI新闻分析', '当日热点'],
  },
  {
    num: '02',
    title: '盘中看主线',
    desc: '实时追踪主力资金净流入板块与概念题材强度，紧盯核心领涨方向。',
    modules: ['板块资金', '概念题材', '系统总览'],
  },
  {
    num: '03',
    title: '盘后做复盘',
    desc: '结合情绪周期定位市场冷暖，复盘连板梯队、龙虎榜与一线游资动向。',
    modules: ['情绪周期', '涨停复盘', '游资动向', '龙虎榜'],
  },
]

// 常见问题 FAQ
const faqList = [
  {
    q: 'Q: 首页展示的 9 大看板可以直接体验吗？',
    a: '可以。点击首页任意功能卡片或工作流标签，即可直接打开包含完整图表的交互式预览弹窗，先体验再决定是否注册。',
  },
  {
    q: 'Q: 新手投资者也能快速看懂这些指标吗？',
    a: '可以。开宝乐把复杂的多维数据整理成情绪温度计、资金排行与 AI 总结结论，无需自己编写公式或翻阅多个软件。',
  },
  {
    q: 'Q: 平台数据多久更新一次？',
    a: '盘中行情、板块资金与人气榜保持高频同步刷新；盘后涨停复盘、龙虎榜与游资席位会在每日收盘后自动归档更新。',
  },
  {
    q: 'Q: 注册后可以使用哪些核心能力？',
    a: '注册登录后可接入真实实时市场数据、历史交易日回溯对比、自选股联动跟踪以及每日 AI 新闻深度研判。',
  },
]

// Auth Panel State (默认 null 展示今日复盘速览微缩看板)
const activePanel = ref(null) // null, 'login', 'register'
const rightPanelRef = ref(null)

const scrollToTop = () => {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const scrollToSection = (id) => {
  const el = document.getElementById(id)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

const loginMode = ref('password') // 'password' | 'sms'
const agreedTerms = ref(false)
const requireLoginCaptcha = ref(false)
const welcomeCaptchaId = ref('')
const welcomeCaptchaImage = ref('')
const smsSending = ref(false)
const agreementModalRef = ref(null)
const sliderModalRef = ref(null)

const openAgreement = (tab) => {
  agreementModalRef.value?.open(tab)
}

const refreshWelcomeCaptcha = async () => {
  try {
    const res = await getCaptcha()
    if (res?.success && res.data) {
      welcomeCaptchaId.value = res.data.captcha_id
      welcomeCaptchaImage.value = res.data.image
    }
  } catch {
    // 静默处理
  }
}

const { remaining: smsRemaining, start: startCooldown, refresh: refreshCooldown } = useSmsCooldown()

const handleSendWelcomeSms = async (purpose, phone, capCode) => {
  if (smsSending.value || smsRemaining(phone) > 0) return
  if (!/^1[3-9]\d{9}$/.test(phone)) {
    ElMessage.warning('请输入正确的11位手机号')
    return
  }
  if (purpose !== 'reset_password' && isVirtualCarrierPhone(phone)) {
    ElMessage.warning('暂不支持虚拟运营商号段，请使用常用实名手机号')
    return
  }
  if (!welcomeCaptchaId.value || !capCode) {
    ElMessage.warning('请先输入图形验证码')
    return
  }
  smsSending.value = true
  try {
    const res = await sendSms({
      phone,
      purpose,
      captcha_id: welcomeCaptchaId.value,
      captcha_code: capCode
    })
    if (res?.success) {
      ElMessage.success(res.message || '验证码已发送')
      startCooldown(phone)
      refreshWelcomeCaptcha()
    }
  } catch (err) {
    const detail = err?.response?.data?.detail
    const msg = typeof detail === 'string' ? detail : err?.response?.data?.message || '发送验证码失败'
    if (msg.includes('频繁')) {
      startCooldown(phone)
    }
    ElMessage.warning(msg)
    refreshWelcomeCaptcha()
  } finally {
    smsSending.value = false
  }
}

const welcomeReferralBanner = ref('')
const smsInviteSource = ref('manual')
const registerInviteSource = ref('manual')

const applyWelcomeStoredReferral = () => {
  const stored = getStoredReferral()
  if (stored?.code) {
    if (!smsLoginForm.inviteCode) {
      smsLoginForm.inviteCode = stored.code
      smsInviteSource.value = 'auto'
    }
    if (!registerForm.inviteCode) {
      registerForm.inviteCode = stored.code
      registerInviteSource.value = 'auto'
    }
  }
}

const clearWelcomeSmsInvite = (code = getStoredReferral()?.code) => {
  if (smsInviteSource.value === 'auto' && smsLoginForm.inviteCode === code) {
    smsLoginForm.inviteCode = ''
    smsInviteSource.value = 'manual'
  }
  if (registerInviteSource.value === 'auto' && registerForm.inviteCode === code) {
    registerForm.inviteCode = ''
    registerInviteSource.value = 'manual'
  }
  welcomeReferralBanner.value = ''
  clearStoredReferral()
}

const showLoginPanel = (type) => {
  activePanel.value = type
  applyWelcomeStoredReferral()
  refreshCooldown()
  refreshWelcomeCaptcha()
  if (window.scrollY > 180) {
    scrollToTop()
  }
}

const closePanel = () => {
  activePanel.value = null
}

// Login Form
const loginForm = reactive({
  username: localStorage.getItem('remember_username') || '',
  password: '',
  captchaCode: '',
  remember: !!localStorage.getItem('remember_username')
})

const smsLoginForm = reactive({
  phone: '',
  captchaCode: '',
  code: '',
  inviteCode: ''
})

const loginLoading = ref(false)

const handleLogin = async () => {
  if (!agreedTerms.value) {
    ElMessage.warning('请先阅读并勾选同意《用户服务协议》《隐私政策》与《投研风险提示》')
    return
  }
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入账号和密码')
    return
  }
  if (requireLoginCaptcha.value && !loginForm.captchaCode) {
    ElMessage.warning('请输入图形验证码')
    return
  }
  let sliderToken = ''
  try {
    sliderToken = await sliderModalRef.value?.open()
  } catch {
    return
  }
  loginLoading.value = true
  try {
    const res = await loginApi({
      username: loginForm.username,
      password: loginForm.password,
      captcha_id: requireLoginCaptcha.value ? welcomeCaptchaId.value : undefined,
      captcha_code: requireLoginCaptcha.value ? loginForm.captchaCode : undefined,
      slider_pass_token: sliderToken,
      agreed_terms: true
    })
    if (res.success) {
      if (loginForm.remember) {
        localStorage.setItem('remember_username', loginForm.username)
      } else {
        localStorage.removeItem('remember_username')
      }
      const userStore = useUserStore()
      userStore.login(res.data)
      ElMessage.success('登录成功！')
      router.push(await usePreferencesStore().getResolvedLandingPath())
    } else {
      ElMessage.warning(res.message || '登录失败')
    }
  } catch (err) {
    const detail = err?.response?.data?.data ?? err?.response?.data?.detail
    if (detail?.require_captcha) {
      requireLoginCaptcha.value = true
      loginForm.captchaCode = ''
      refreshWelcomeCaptcha()
    }
    if (!err?._handled) {
      const backendData = err.response?.data
      const msg =
        (typeof detail === 'string' ? detail : detail?.message) ||
        backendData?.message ||
        err.message ||
        '登录失败，请检查网络连接'
      ElMessage.warning(msg)
    }
  } finally {
    loginLoading.value = false
  }
}

const handleSmsLogin = async () => {
  if (!agreedTerms.value) {
    ElMessage.warning('请先阅读并勾选同意《用户服务协议》《隐私政策》与《投研风险提示》')
    return
  }
  if (!/^1[3-9]\d{9}$/.test(smsLoginForm.phone) || smsLoginForm.code.length !== 6) {
    ElMessage.warning('请输入正确的手机号和6位短信验证码')
    return
  }
  if (isVirtualCarrierPhone(smsLoginForm.phone)) {
    ElMessage.warning('暂不支持虚拟运营商号段，请使用常用实名手机号')
    return
  }
  let sliderToken = ''
  try {
    sliderToken = await sliderModalRef.value?.open()
  } catch {
    return
  }
  loginLoading.value = true
  try {
    const res = await loginBySms({
      phone: smsLoginForm.phone,
      code: smsLoginForm.code,
      slider_pass_token: sliderToken,
      ...buildInvitePayload(smsLoginForm.inviteCode, smsInviteSource.value),
      agreed_terms: true
    })
    if (res.success) {
      clearStoredReferral()
      const userStore = useUserStore()
      userStore.login(res.data)
      ElMessage.success('登录成功！')
      router.push(await usePreferencesStore().getResolvedLandingPath())
    }
  } catch (err) {
    const detail = err?.response?.data?.detail
    ElMessage.warning(typeof detail === 'string' ? detail : err?.response?.data?.message || '短信登录失败')
  } finally {
    loginLoading.value = false
  }
}

// Register Form
const registerFormRef = ref(null)
const registerForm = reactive({
  phone: '',
  captchaCode: '',
  smsCode: '',
  password: '',
  confirmPassword: '',
  inviteCode: ''
})

const registerRules = reactive({
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (isVirtualCarrierPhone(value)) {
          callback(new Error('暂不支持虚拟运营商号段，请使用常用实名手机号'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ],
  smsCode: [
    { required: true, message: '请输入6位短信验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度需在6~20位之间', trigger: 'blur' },
    { pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/, message: '密码必须同时包含字母和数字', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认密码', trigger: 'blur' },
    { validator: (rule, value, callback) => {
        if (value !== registerForm.password) {
          callback(new Error('两次输入密码不一致'))
        } else {
          callback()
        }
      }, trigger: 'blur' 
    }
  ]
})

const registerLoading = ref(false)

// Reset Password Form
const resetFormRef = ref(null)
const resetLoading = ref(false)
const resetForm = reactive({
  phone: '',
  captchaCode: '',
  smsCode: '',
  newPassword: '',
  confirmPassword: ''
})
const resetRules = reactive({
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的11位手机号', trigger: 'blur' }
  ],
  smsCode: [
    { required: true, message: '请输入6位短信验证码', trigger: 'blur' },
    { len: 6, message: '验证码为6位', trigger: 'blur' }
  ],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度需在6~20位之间', trigger: 'blur' },
    { pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/, message: '密码必须同时包含字母和数字', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: (_rule, value, callback) => {
        if (value !== resetForm.newPassword) callback(new Error('两次输入密码不一致'))
        else callback()
      }, trigger: 'blur'
    }
  ]
})

const handleResetPassword = async () => {
  if (!resetFormRef.value) return
  await resetFormRef.value.validate(async (valid) => {
    if (!valid) return
    resetLoading.value = true
    try {
      const res = await resetPasswordApi({
        phone: resetForm.phone,
        sms_code: resetForm.smsCode,
        new_password: resetForm.newPassword
      })
      if (res.success) {
        ElMessage.success(res.message || '密码重置成功，请登录！')
        loginForm.username = resetForm.phone
        showLoginPanel('login')
      }
    } catch (err) {
      const detail = err?.response?.data?.detail
      ElMessage.warning(typeof detail === 'string' ? detail : err?.response?.data?.message || '重置密码失败')
    } finally {
      resetLoading.value = false
    }
  })
}

// 当用户修改密码时，如果确认密码已填写，则触发一致性校验
watch(() => registerForm.password, () => {
  if (registerForm.confirmPassword && registerFormRef.value) {
    registerFormRef.value.validateField('confirmPassword', () => {})
  }
})

const handleRegister = async () => {
  if (!agreedTerms.value) {
    ElMessage.warning('请先阅读并勾选同意《用户服务协议》《隐私政策》与《投研风险提示》')
    return
  }
  if (!registerFormRef.value) return
  
  await registerFormRef.value.validate(async (valid) => {
    if (valid) {
      let sliderToken = ''
      try {
        sliderToken = await sliderModalRef.value?.open()
      } catch {
        return
      }
      registerLoading.value = true
      try {
        const res = await registerApi({
          username: registerForm.phone,
          phone: registerForm.phone,
          sms_code: registerForm.smsCode,
          password: registerForm.password,
          ...buildInvitePayload(registerForm.inviteCode, registerInviteSource.value),
          slider_pass_token: sliderToken,
          agreed_terms: true
        })
        if (res.success) {
          clearStoredReferral()
          ElMessage.success('注册成功，请登录！')
          loginForm.username = registerForm.phone
          showLoginPanel('login')
        } else {
          ElMessage.warning(res.message || '注册失败')
        }
      } catch (err) {
        const backendData = err.response?.data
        const msg = backendData?.detail || backendData?.message || err.message || '注册失败，请检查网络连接'
        ElMessage.warning(msg)
      } finally {
        registerLoading.value = false
      }
    }
  })
}

// Preview Modal State
const previewVisible = ref(false)

watch(previewVisible, (newVal) => {
  window.__PREVIEW_MODE__ = newVal
}, { flush: 'sync' })
const currentPreview = ref(null)

const currentPreviewComponent = computed(() => {
  if (!currentPreview.value) return null
  return componentMap[currentPreview.value.title] || null
})

const openPreviewModal = (card) => {
  currentPreview.value = card
  previewVisible.value = true
}

const openPreviewByTitle = (title) => {
  const found = featureCards.value.find(c => c.title === title)
  if (found) {
    openPreviewModal(found)
  }
}

const handlePreviewRegister = () => {
  previewVisible.value = false
  showLoginPanel('register')
}
</script>

<style scoped lang="scss">
.welcome-container {
  min-height: 100vh;
  background: transparent;
  display: flex;
  flex-direction: column;
  font-family: var(--font-family-sans);
  overflow-x: hidden;
  position: relative;
}

.welcome-header {
  position: sticky;
  top: 0;
  z-index: 50;
  height: 68px;
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(148, 163, 184, 0.22);
  display: flex;
  align-items: center;
  transition: background-color 0.35s ease, border-color 0.35s ease;

  .header-inner {
    width: 100%;
    max-width: 1240px;
    margin: 0 auto;
    padding: 0 32px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .logo {
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;

    .logo-badge {
      width: 34px;
      height: 34px;
      border-radius: 10px;
      background: linear-gradient(135deg, #3b71ff 0%, #5b9dff 100%);
      display: grid;
      place-items: center;
      box-shadow: 0 4px 12px rgba(59, 113, 255, 0.25);
    }

    .logo-divider {
      width: 1px;
      height: 18px;
      background: rgba(148, 163, 184, 0.45);
      margin: 0 2px;
    }

    .logo-text {
      font-size: 19px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      letter-spacing: 0.5px;
    }

    .logo-sub {
      font-size: 12px;
      font-weight: 600;
      color: var(--dash-link);
      background: var(--el-color-primary-light-9);
      padding: 2px 8px;
      border-radius: 999px;
    }
  }

  .header-nav {
    display: flex;
    align-items: center;
    gap: 28px;

    .nav-link {
      font-size: 14px;
      font-weight: 500;
      color: var(--el-text-color-regular);
      text-decoration: none;
      transition: color 0.2s;

      &:hover {
        color: var(--dash-link);
      }
    }
  }

  .header-actions {
    display: flex;
    align-items: center;
    gap: 12px;

    .action-btn {
      min-width: 78px;
      border-color: var(--el-border-color);
      color: var(--dash-link);
      background: var(--el-bg-color);
      font-weight: 600;
      &:hover {
        background-color: #ecf5ff;
      }
    }

    .action-btn-primary {
      min-width: 96px;
      font-weight: 600;
      background: linear-gradient(135deg, #3b71ff 0%, #409eff 100%);
      border: none;
      box-shadow: 0 4px 12px rgba(59, 113, 255, 0.25);
    }
  }
}

.welcome-main {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 1240px;
  margin: 0 auto;
  padding: 40px 32px 64px;
  display: flex;
  gap: 48px;
  align-items: flex-start;
  justify-content: space-between;
  box-sizing: border-box;
}

.left-content {
  flex: 1;
  min-width: 0;
  max-width: 680px;

  .badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 6px 14px;
    background-color: rgba(217, 236, 255, 0.85);
    border: 1px solid rgba(59, 113, 255, 0.16);
    color: var(--dash-link);
    border-radius: 999px;
    font-size: 13px;
    font-weight: 600;
    margin-bottom: 18px;

    .badge-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #3b71ff;
      box-shadow: 0 0 0 3px rgba(59, 113, 255, 0.2);
    }
  }

  .main-title {
    font-size: 46px;
    font-weight: 800;
    line-height: 1.24;
    color: var(--el-text-color-primary);
    margin: 0 0 16px 0;
    letter-spacing: -0.5px;

    .highlight {
      background: linear-gradient(135deg, #3b71ff 0%, #0ea5e9 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
  }

  .subtitle {
    font-size: 16px;
    color: var(--el-text-color-regular);
    line-height: 1.65;
    margin: 0 0 24px 0;

    .subtitle-strong {
      color: var(--el-text-color-primary);
      font-weight: 600;
    }
  }

  .hero-cta-row {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 28px;

    .hero-btn-primary {
      height: 44px;
      padding: 0 26px;
      font-size: 15px;
      font-weight: 600;
      background: linear-gradient(135deg, #3b71ff 0%, #409eff 100%);
      border: none;
      box-shadow: 0 8px 20px rgba(59, 113, 255, 0.28);
    }

    .hero-btn-secondary {
      height: 44px;
      padding: 0 22px;
      font-size: 15px;
      font-weight: 600;
      color: var(--el-text-color-regular);
      border-color: var(--el-border-color);
      background: var(--el-bg-color);
      &:hover {
        color: var(--dash-link);
        border-color: #93c5fd;
        background: var(--el-bg-color);
      }
    }
  }

  .feature-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 30px;

    .feature-card {
      position: relative;
      background: rgba(255, 255, 255, 0.78);
      backdrop-filter: blur(14px);
      -webkit-backdrop-filter: blur(14px);
      border: 1px solid rgba(255, 255, 255, 0.85);
      border-radius: 16px;
      padding: 16px 14px 14px;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      cursor: pointer;
      transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), background-color 0.3s ease, border-color 0.25s ease, box-shadow 0.25s ease;
      box-shadow: 0 8px 26px -10px rgba(37, 99, 235, 0.1), 0 2px 8px -2px rgba(15, 23, 42, 0.04);

      &:hover {
        transform: translateY(-4px);
        background: rgba(255, 255, 255, 0.92);
        border-color: rgba(59, 130, 246, 0.38);
        box-shadow: 0 14px 32px -10px rgba(37, 99, 235, 0.16), 0 4px 12px -2px rgba(15, 23, 42, 0.05);

        .preview-pill {
          background: #3b71ff;
          color: #ffffff;
        }
      }

      .preview-pill {
        position: absolute;
        top: 12px;
        right: 12px;
        font-size: 12px;
        font-weight: 600;
        color: var(--dash-link);
        background: var(--el-color-primary-light-9);
        padding: 2px 8px;
        border-radius: 999px;
        transition: all 0.2s;
      }

      .card-icon-box {
        width: 40px;
        height: 40px;
        border-radius: 10px;
        display: grid;
        place-items: center;
        margin-bottom: 10px;
      }

      .card-title {
        font-size: 15px;
        color: var(--el-text-color-primary);
        font-weight: 700;
        margin-bottom: 4px;
      }

      .card-desc {
        font-size: 12px;
        color: var(--el-text-color-secondary);
        line-height: 1.45;
      }
    }
  }

  .stats-container {
    display: flex;
    align-items: center;
    gap: 32px;

    .stat-divider {
      width: 1px;
      height: 32px;
      background: rgba(148, 163, 184, 0.3);
    }

    .stat-item {
      .stat-value {
        font-size: 26px;
        font-weight: 700;
        color: var(--dash-link);
        line-height: 1.1;
        margin-bottom: 4px;
      }
      .stat-label {
        font-size: 13px;
        color: var(--el-text-color-secondary);
      }
    }
  }
}

.right-panel {
  width: 430px;
  flex-shrink: 0;
  padding-top: 8px;
}

/* ===== 默认：今日复盘速览微缩看板 ===== */
.mini-dashboard-card {
  background: rgba(255, 255, 255, 0.8);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid rgba(255, 255, 255, 0.86);
  border-radius: 22px;
  padding: 26px;
  box-shadow: 0 20px 44px -14px rgba(30, 64, 175, 0.12), 0 4px 14px -4px rgba(15, 23, 42, 0.05);
  display: flex;
  flex-direction: column;
  gap: 18px;
  transition: background-color 0.35s ease, border-color 0.35s ease, box-shadow 0.35s ease;

  .mini-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    .mini-header-left {
      display: flex;
      align-items: center;
      gap: 8px;

      .live-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #10b981;
        box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.18);
      }

      .mini-title {
        font-size: 17px;
        font-weight: 700;
        color: var(--el-text-color-primary);
      }
    }

    .mini-tag {
      font-size: 12px;
      font-weight: 600;
      color: var(--dash-link);
      background: var(--el-color-primary-light-9);
      padding: 3px 10px;
      border-radius: 999px;
    }
  }

  .sentiment-gauge-box {
    background: linear-gradient(180deg, var(--el-bg-color), var(--el-color-primary-light-9));
    border: 1px solid rgba(59, 113, 255, 0.1);
    border-radius: 16px;
    padding: 14px 16px 16px;
    text-align: center;

    .gauge-svg {
      width: 176px;
      height: 92px;
      display: block;
      margin: 0 auto;
    }

    .gauge-center {
      margin-top: -18px;

      .gauge-score {
        font-size: 28px;
        font-weight: 800;
        color: var(--el-text-color-primary);
        line-height: 1.1;

        .gauge-unit {
          font-size: 13px;
          font-weight: 600;
          color: var(--el-text-color-secondary);
          margin-left: 2px;
        }
      }

      .gauge-label {
        margin-top: 4px;
        font-size: 13px;
        color: var(--el-text-color-regular);
        font-weight: 500;

        .hot-text {
          color: var(--el-color-warning);
          font-weight: 700;
        }
      }
    }
  }

  .ai-summary-box {
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color);
    border-radius: 14px;
    padding: 14px 16px;

    .ai-box-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      margin-bottom: 8px;
    }

    .ai-bullets {
      margin: 0;
      padding-left: 16px;
      font-size: 12.5px;
      color: var(--el-text-color-regular);
      line-height: 1.65;

      li + li {
        margin-top: 4px;
      }
    }
  }

  .top-sectors-box {
    .sectors-box-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      margin-bottom: 10px;

      .sectors-unit {
        font-size: 12px;
        font-weight: 500;
        color: var(--el-text-color-secondary);
      }
    }

    .sector-bar-row {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 9px;

      &:last-child {
        margin-bottom: 0;
      }

      .sector-name {
        width: 72px;
        font-size: 12.5px;
        font-weight: 600;
        color: var(--el-text-color-regular);
        white-space: nowrap;
      }

      .sector-bar-track {
        flex: 1;
        height: 8px;
        border-radius: 999px;
        background: var(--el-fill-color);
        overflow: hidden;

        .sector-bar-fill {
          height: 100%;
          border-radius: 999px;
          background: linear-gradient(90deg, #3b71ff 0%, #38bdf8 100%);
        }
      }

      .sector-val {
        width: 56px;
        text-align: right;
        font-size: 12.5px;
        font-weight: 700;
        color: var(--el-color-danger);
      }
    }
  }

  .mini-card-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-top: 10px;
    border-top: 1px solid rgba(148, 163, 184, 0.22);

    .mini-detail-btn {
      font-weight: 600;
      padding: 0;
    }
  }
}

/* ===== 滚动落地页区块 ===== */
.landing-section {
  position: relative;
  z-index: 1;
  padding: 68px 32px;

  &.alt-bg {
    background: transparent;
    border-top: none;
    border-bottom: none;
  }

  .section-inner {
    max-width: 1240px;
    margin: 0 auto;
  }

  .section-header {
    text-align: center;
    margin-bottom: 40px;

    .section-eyebrow {
      display: inline-block;
      font-size: 12px;
      font-weight: 700;
      color: var(--dash-link);
      background: var(--el-color-primary-light-9);
      padding: 4px 12px;
      border-radius: 999px;
      margin-bottom: 10px;
    }

    .section-title {
      font-size: 30px;
      font-weight: 800;
      color: var(--el-text-color-primary);
      margin: 0 0 10px 0;
    }

    .section-desc {
      font-size: 15px;
      color: var(--el-text-color-secondary);
      margin: 0;
    }
  }
}

.compare-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px;

  .compare-card {
    border-radius: 18px;
    padding: 28px 30px;
    background: rgba(255, 255, 255, 0.8);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 10px 30px -12px rgba(15, 23, 42, 0.08);
    transition: background-color 0.35s ease, border-color 0.35s ease, box-shadow 0.35s ease;

    &.is-muted {
      border: 1px solid rgba(255, 255, 255, 0.85);
      background: rgba(255, 255, 255, 0.72);
    }

    &.is-highlight {
      border: 2px solid #3b71ff;
      box-shadow: 0 16px 36px rgba(59, 113, 255, 0.14);
    }

    .compare-badge {
      display: inline-block;
      font-size: 12px;
      font-weight: 700;
      padding: 4px 12px;
      border-radius: 999px;
      margin-bottom: 12px;

      &.muted {
        background: var(--el-fill-color);
        color: var(--el-text-color-regular);
      }

      &.primary {
        background: var(--el-color-primary-light-9);
        color: var(--dash-link);
      }
    }

    .compare-heading {
      font-size: 20px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      margin: 0 0 18px 0;
    }

    .compare-list {
      list-style: none;
      padding: 0;
      margin: 0;
      display: flex;
      flex-direction: column;
      gap: 12px;
      font-size: 14.5px;
      color: var(--el-text-color-regular);

      li {
        display: flex;
        align-items: center;
        gap: 10px;
      }

      .dot-x {
        width: 22px;
        height: 22px;
        border-radius: 50%;
        background: var(--el-color-danger-light-9);
        color: var(--el-color-danger);
        display: grid;
        place-items: center;
        font-size: 12px;
        font-weight: 700;
        flex-shrink: 0;
      }

      .dot-ok {
        width: 22px;
        height: 22px;
        border-radius: 50%;
        background: var(--el-color-success-light-9);
        color: var(--el-color-success);
        display: grid;
        place-items: center;
        font-size: 12px;
        font-weight: 700;
        flex-shrink: 0;
      }
    }
  }
}

.workflow-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;

  .workflow-card {
    background: rgba(255, 255, 255, 0.8);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.85);
    border-radius: 18px;
    padding: 26px;
    box-shadow: 0 10px 28px -12px rgba(15, 23, 42, 0.08);
    display: flex;
    flex-direction: column;
    transition: background-color 0.35s ease, border-color 0.35s ease, box-shadow 0.35s ease;

    .workflow-step-num {
      font-size: 28px;
      font-weight: 800;
      color: var(--dash-link);
      opacity: 0.85;
      margin-bottom: 8px;
    }

    .workflow-title {
      font-size: 19px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      margin: 0 0 10px 0;
    }

    .workflow-desc {
      font-size: 14px;
      color: var(--el-text-color-regular);
      line-height: 1.6;
      margin: 0 0 18px 0;
      flex: 1;
    }

    .workflow-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;

      .workflow-pill {
        border: 1px solid var(--el-border-color);
        background: var(--el-color-primary-light-9);
        color: var(--dash-link);
        font-size: 12.5px;
        font-weight: 600;
        padding: 5px 12px;
        border-radius: 999px;
        cursor: pointer;
        transition: all 0.2s;

        &:hover {
          background: #3b71ff;
          border-color: #3b71ff;
          color: #ffffff;
        }
      }
    }
  }
}

.faq-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 44px;

  .faq-card {
    background: rgba(255, 255, 255, 0.8);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.85);
    border-radius: 14px;
    padding: 20px 24px;
    box-shadow: 0 8px 24px -12px rgba(15, 23, 42, 0.06);
    transition: background-color 0.35s ease, border-color 0.35s ease, box-shadow 0.35s ease;

    .faq-q {
      font-size: 15.5px;
      font-weight: 700;
      color: var(--el-text-color-primary);
      margin: 0 0 8px 0;
    }

    .faq-a {
      font-size: 13.5px;
      color: var(--el-text-color-regular);
      line-height: 1.65;
      margin: 0;
    }
  }
}

.bottom-cta-banner {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 55%, #0ea5e9 100%);
  border-radius: 22px;
  padding: 34px 40px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  box-shadow: 0 20px 40px rgba(37, 99, 235, 0.22);

  .cta-title {
    font-size: 24px;
    font-weight: 800;
    color: #ffffff;
    margin: 0 0 6px 0;
  }

  .cta-sub {
    font-size: 14.5px;
    color: rgba(255, 255, 255, 0.88);
    margin: 0;
  }

  .cta-white-btn {
    height: 44px;
    padding: 0 28px;
    font-size: 15px;
    font-weight: 700;
    color: #2563eb;
    background: #ffffff;
    border: none;
    &:hover {
      background: #f0f7ff;
    }
  }
}

.welcome-footer {
  position: relative;
  z-index: 1;
  padding: 22px 32px;
  text-align: center;
  font-size: 13px;
  color: var(--el-text-color-secondary);
  display: flex;
  justify-content: center;
  gap: 18px;
  flex-wrap: wrap;
  background: rgba(255, 255, 255, 0.55);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.auth-card {
  background: rgba(255, 255, 255, 0.86);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  border: 1px solid rgba(255, 255, 255, 0.88);
  border-radius: 20px;
  padding: 40px;
  box-shadow: 0 22px 46px -14px rgba(15, 23, 42, 0.12), 0 4px 14px -4px rgba(37, 99, 235, 0.06);
  position: relative;
  min-height: 500px;
  transition: background-color 0.35s ease, border-color 0.35s ease, box-shadow 0.35s ease;

  .close-btn {
    position: absolute;
    top: 24px;
    right: 24px;
    font-size: 20px;
    color: var(--el-text-color-secondary);
    cursor: pointer;
    transition: color 0.3s;
    &:hover {
      color: var(--el-text-color-primary);
    }
  }

  .auth-title {
    font-size: 24px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    margin: 0 0 8px 0;
    text-align: center;
  }

  .auth-subtitle {
    font-size: 14px;
    color: var(--el-text-color-secondary);
    text-align: center;
    margin: 0 0 32px 0;
  }

  .auth-tabs {
    display: flex;
    background: var(--el-fill-color);
    border-radius: 8px;
    padding: 4px;
    margin-bottom: 32px;

    .auth-tab {
      flex: 1;
      text-align: center;
      padding: 10px 0;
      font-size: 15px;
      color: var(--el-text-color-regular);
      cursor: pointer;
      border-radius: 6px;
      transition: all 0.3s;

      &.active {
        background: var(--el-bg-color);
        color: var(--dash-link);
        font-weight: 500;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
      }
    }
  }

  .login-mode-switch {
    display: flex;
    gap: 20px;
    margin: -10px 0 18px;
    border-bottom: 1px solid var(--el-border-color);

    .mode-pill {
      position: relative;
      border: none;
      background: transparent;
      padding: 6px 2px 10px;
      font-size: 13px;
      font-weight: 500;
      color: var(--el-text-color-secondary);
      cursor: pointer;
      transition: color 0.2s;

      &:hover {
        color: var(--dash-link);
      }

      &.active {
        color: var(--dash-link);
        font-weight: 600;

        &::after {
          content: '';
          position: absolute;
          left: 0;
          right: 0;
          bottom: -1px;
          height: 2px;
          border-radius: 2px;
          background: #409eff;
        }
      }
    }
  }

  .auth-form {
    .form-label {
      font-size: 13px;
      color: var(--el-text-color-regular);
      margin-bottom: 8px;
    }
    
    :deep(.el-input__wrapper) {
      box-shadow: 0 0 0 1px #dcdfe6 inset;
      border-radius: 8px;
      padding: 0 16px;
      background-color: var(--el-bg-color);
      
      &.is-focus {
        box-shadow: 0 0 0 1px #409eff inset;
      }
    }

    .form-options {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
      margin-top: -6px;

      .forgot-pwd {
        font-size: 13px;
        color: var(--dash-link);
        text-decoration: none;
      }
    }

    .inline-verify-row {
      display: flex;
      gap: 10px;
      width: 100%;
      align-items: center;
    }

    .captcha-img-btn {
      width: 112px;
      height: 40px;
      padding: 0;
      border-radius: 6px;
      border: 1px solid var(--el-border-color);
      background: #0f172a;
      color: var(--el-text-color-secondary);
      cursor: pointer;
      overflow: hidden;
      flex-shrink: 0;

      img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
      }
    }

    .terms-check-row {
      margin-bottom: 16px;

      :deep(.el-checkbox) {
        align-items: flex-start;
        height: auto;
      }

      :deep(.el-checkbox__input) {
        margin-top: 2px;
      }

      .terms-inline {
        font-size: 12px;
        line-height: 1.5;
        white-space: normal;
        color: var(--el-text-color-secondary);

        a {
          color: var(--dash-link);
          text-decoration: none;
        }
      }
    }

    .submit-btn {
      width: 100%;
      border-radius: 8px;
      font-size: 16px;
      font-weight: 500;
      height: 48px;
      margin-bottom: 20px;
    }
  }

  .auth-agreement {
    text-align: center;
    font-size: 12px;
    color: var(--el-text-color-secondary);

    .el-button {
      font-size: 12px;
      padding: 0;
      height: auto;
    }
  }
}

/* Transitions */
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.4s cubic-bezier(0.25, 0.8, 0.25, 1);
}

.fade-slide-enter-from,
.fade-slide-leave-to {
  opacity: 0;
  transform: translateX(40px);
}

/* Preview Actual Component Styles */
.preview-dialog-header {
  display: flex;
  align-items: center;
  gap: 10px;
}
.preview-dialog-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--el-text-color-primary);
}
.preview-content-actual {
  display: flex;
  flex-direction: column;
  height: 82vh;
  background: var(--el-bg-color-page);
  border-radius: 0 0 12px 12px;
  overflow: hidden;

  .preview-scroll-container {
    flex: 1;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 8px 10px;

    .preview-scale {
      width: 100%;
      pointer-events: none;
    }

    .compound-preview {
      display: flex;
      flex-direction: column;
      gap: 20px;
      
      .compound-divider {
        height: 2px;
        background: #dcdfe6;
        margin: 10px 0;
      }
    }
  }

  .mock-footer {
    display: flex;
    justify-content: flex-end;
    gap: 12px;
    padding: 12px 20px;
    background: var(--el-bg-color);
    border-top: 1px solid var(--el-border-color);
    flex-shrink: 0;
  }
}

:deep(.preview-dialog) {
  border-radius: 12px;
  overflow: hidden;
  .el-dialog__header {
    margin-right: 0;
    padding: 14px 20px;
    border-bottom: 1px solid var(--el-border-color);
  }
  .el-dialog__body {
    padding: 0;
  }
}

@media (max-width: 1024px) {
  .welcome-header .header-nav {
    display: none;
  }

  .welcome-main {
    flex-direction: column;
    align-items: stretch;
    padding: 28px 24px 48px;
    gap: 32px;
  }

  .left-content {
    max-width: 100%;
  }

  .right-panel {
    width: 100%;
    max-width: 480px;
    margin: 0 auto;
  }

  .compare-grid,
  .workflow-grid,
  .faq-grid {
    grid-template-columns: 1fr;
  }

  .bottom-cta-banner {
    flex-direction: column;
    align-items: flex-start;
    padding: 28px 24px;
  }
}

@media (max-width: 640px) {
  .welcome-header .header-inner {
    padding: 0 16px;
  }

  .left-content {
    .main-title {
      font-size: 34px;
    }

    .feature-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .stats-container {
      gap: 20px;
    }
  }
}

/* ===== 滚动上浮渐显动效 ===== */
.reveal-item {
  opacity: 0;
  transform: translateY(28px);
  transition:
    opacity 0.65s cubic-bezier(0.22, 1, 0.36, 1) var(--reveal-delay, 0ms),
    transform 0.65s cubic-bezier(0.22, 1, 0.36, 1) var(--reveal-delay, 0ms);
  will-change: opacity, transform;
}

.reveal-item.is-revealed {
  opacity: 1;
  transform: translateY(0);
}

@media (prefers-reduced-motion: reduce) {
  .reveal-item {
    opacity: 1;
    transform: none;
    transition: none;
  }
}

.referral-invite-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  margin-bottom: 12px;
  border-radius: 10px;
  background: rgba(59, 113, 255, 0.08);
  border: 1px solid rgba(59, 113, 255, 0.24);
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-primary);
}
.referral-banner-main {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.referral-badge {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 999px;
  background: #3b71ff;
  color: #ffffff;
  font-size: 12px;
  font-weight: 600;
}
.referral-clear-link {
  color: var(--dash-link);
  text-decoration: none;
  flex-shrink: 0;
  font-weight: 500;
}
.num-text {
  font-variant-numeric: tabular-nums;
}

/* ===== 科技风（深色）双主题毛玻璃适配 ===== */
.welcome-container.is-tech {
  .welcome-header {
    background: rgba(7, 14, 28, 0.78);
    border-bottom-color: rgba(56, 189, 248, 0.14);

    .logo .logo-sub {
      background: rgba(16, 185, 129, 0.14);
      color: #34d399;
      border: 1px solid rgba(52, 211, 153, 0.25);
    }

    .header-nav .nav-link {
      color: #cbd5e1;

      &:hover {
        color: #38bdf8;
      }
    }

    .header-actions .action-btn {
      background: rgba(20, 32, 54, 0.82);
      border-color: rgba(148, 163, 184, 0.24);
      color: #e2e8f0;

      &:hover {
        background: rgba(30, 48, 78, 0.9);
        border-color: rgba(56, 189, 248, 0.5);
        color: #38bdf8;
      }
    }

    .header-actions .welcome-theme-toggle {
      background: rgba(6, 182, 212, 0.14);
      color: #22d3ee;
      border-color: rgba(34, 211, 238, 0.55);
      box-shadow: 0 0 12px rgba(34, 211, 238, 0.18);

      &:hover {
        background: rgba(6, 182, 212, 0.24);
        border-color: rgba(34, 211, 238, 0.75);
        color: #67e8f9;
      }
    }
  }

  .left-content {
    .badge {
      background: rgba(14, 165, 233, 0.14);
      border-color: rgba(56, 189, 248, 0.28);
      color: #7dd3fc;
      backdrop-filter: blur(10px);
      -webkit-backdrop-filter: blur(10px);

      .badge-dot {
        background: #38bdf8;
        box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25);
      }
    }

    .main-title .highlight {
      background: linear-gradient(135deg, #38bdf8 0%, #22d3ee 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .hero-cta-row .hero-btn-secondary {
      background: rgba(20, 32, 54, 0.78);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      border-color: rgba(148, 163, 184, 0.25);
      color: #e2e8f0;

      &:hover {
        background: rgba(26, 42, 70, 0.9);
        border-color: rgba(56, 189, 248, 0.5);
        color: #38bdf8;
      }
    }

    .feature-grid .feature-card {
      background: rgba(13, 22, 40, 0.72);
      border-color: rgba(56, 189, 248, 0.16);
      box-shadow: 0 12px 36px -12px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(148, 163, 184, 0.08);

      &:hover {
        background: rgba(17, 29, 52, 0.86);
        border-color: rgba(56, 189, 248, 0.45);
        box-shadow: 0 16px 36px -10px rgba(6, 182, 212, 0.2), 0 4px 14px -2px rgba(0, 0, 0, 0.5);

        .preview-pill {
          background: rgba(14, 165, 233, 0.85);
          color: #ffffff;
        }
      }

      .preview-pill {
        background: rgba(6, 182, 212, 0.14);
        color: #22d3ee;
        border: 1px solid rgba(34, 211, 238, 0.24);
      }
    }

    .stats-container {
      background: transparent !important;
      border: none !important;
      box-shadow: none !important;

      .stat-item .stat-value {
        color: #38bdf8 !important;
      }
    }
  }

  .mini-dashboard-card {
    background: rgba(13, 22, 40, 0.72) !important;
    border-color: rgba(56, 189, 248, 0.18);
    box-shadow: 0 16px 44px -14px rgba(0, 0, 0, 0.62), inset 0 1px 0 rgba(148, 163, 184, 0.08);

    .mini-card-header .mini-tag {
      background: rgba(6, 182, 212, 0.14);
      color: #22d3ee;
      border: 1px solid rgba(34, 211, 238, 0.24);
    }

    .sentiment-gauge-box {
      background: rgba(8, 15, 30, 0.65);
      border-color: rgba(56, 189, 248, 0.14);

      .gauge-track {
        stroke: #1e293b;
      }
    }

    .ai-summary-box {
      background: rgba(15, 28, 52, 0.62);
      border-color: rgba(56, 189, 248, 0.18);
    }

    .top-sectors-box .sector-bar-row .sector-bar-track {
      background: rgba(30, 41, 59, 0.85);
    }

    .mini-card-footer {
      border-top-color: rgba(56, 189, 248, 0.14);
    }
  }

  .auth-card {
    background: rgba(13, 22, 40, 0.84);
    border-color: rgba(56, 189, 248, 0.22);
    box-shadow: 0 22px 54px -14px rgba(0, 0, 0, 0.72), inset 0 1px 0 rgba(148, 163, 184, 0.08);

    .auth-tabs {
      background: rgba(15, 23, 42, 0.8);

      .auth-tab.active {
        background: rgba(30, 48, 78, 0.9);
        color: #7dd3fc;
      }
    }
  }

  .landing-section.alt-bg {
    background: transparent;
    border-top: none;
    border-bottom: none;
  }

  .compare-grid .compare-card {
    background: rgba(13, 22, 40, 0.72) !important;
    border-color: rgba(56, 189, 248, 0.14);
    box-shadow: 0 12px 32px -12px rgba(0, 0, 0, 0.5);

    &.is-muted {
      background: rgba(13, 22, 40, 0.58) !important;
      border-color: rgba(148, 163, 184, 0.18);
    }

    &.is-highlight {
      border-color: rgba(56, 189, 248, 0.65);
      box-shadow: 0 16px 38px -12px rgba(6, 182, 212, 0.22);
    }
  }

  .workflow-grid .workflow-card {
    background: rgba(13, 22, 40, 0.72) !important;
    border-color: rgba(56, 189, 248, 0.16);
    box-shadow: 0 12px 32px -12px rgba(0, 0, 0, 0.5);

    .workflow-step-num {
      color: #38bdf8;
    }

    .workflow-tags .workflow-pill {
      background: rgba(6, 182, 212, 0.14);
      border-color: rgba(34, 211, 238, 0.24);
      color: #7dd3fc;

      &:hover {
        background: #0ea5e9;
        border-color: #0ea5e9;
        color: #ffffff;
      }
    }
  }

  .faq-grid .faq-card {
    background: rgba(13, 22, 40, 0.72) !important;
    border-color: rgba(56, 189, 248, 0.14);
    box-shadow: 0 10px 28px -12px rgba(0, 0, 0, 0.45);
  }

  .welcome-footer {
    background: rgba(7, 14, 28, 0.58);
    border-top-color: rgba(56, 189, 248, 0.12);
  }
}
</style>
