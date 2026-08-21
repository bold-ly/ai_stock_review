<template>
  <div class="lock-container" style="flex: 1; width: 100%; display: flex; flex-direction: column; min-height: 100%;">
    <!-- 原内容，通过CSS模糊 -->
    <div :class="{ 'is-blurred': isLocked }" style="flex: 1; min-height: 0; display: flex; flex-direction: column; width: 100%;">
      <slot></slot>
    </div>
    
    <!-- 蒙层及锁提示 -->
    <div v-if="isLocked" class="overlay">
      <el-icon class="lock-icon" size="40"><Lock /></el-icon>
      <h3>该功能需 VIP{{ requiredVip }} 解锁</h3>
      <p>休市免费开放，交易日仅限高级会员专享</p>
      <el-button type="warning" size="large" @click="goToBuy">
        👉 前往会员中心获取卡密
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import { Lock } from '@element-plus/icons-vue'

const props = defineProps({
  isLocked: { type: Boolean, default: false },
  requiredVip: { type: Number, default: 1 }
})
const router = useRouter()
const goToBuy = () => router.push('/member-center')
</script>

<style scoped>
.lock-container { position: relative; }
.is-blurred {
  filter: blur(8px); /* 核心模糊效果 */
  pointer-events: none;
  user-select: none;
  opacity: 0.6;
}
.overlay {
  position: absolute; top: 0; left: 0; right: 0; bottom: 0;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  background: rgba(255, 255, 255, 0.2);
  z-index: 10;
}
.lock-icon { color: #e6a23c; margin-bottom: 10px; }
</style>
