<script setup>
import { ref } from 'vue'
import DoseCalculator from './components/DoseCalculator.vue'
import InteractionChecker from './components/InteractionChecker.vue'
import PKCalculator from './components/PKCalculator.vue'

const activeTab = ref('dose')
</script>

<template>
  <div class="app-container">
    <el-header class="app-header">
      <h1>用药决策辅助系统</h1>
      <p class="subtitle">个体化剂量计算 · 药物相互作用检测 · 给药方案优化</p>
    </el-header>

    <el-main>
      <el-tabs v-model="activeTab" type="border-card">
        <el-tab-pane label="个体化剂量计算" name="dose">
          <DoseCalculator />
        </el-tab-pane>
        <el-tab-pane label="药物相互作用检测" name="interaction">
          <InteractionChecker />
        </el-tab-pane>
        <el-tab-pane label="给药方案优化 (PK)" name="pk">
          <PKCalculator />
        </el-tab-pane>
      </el-tabs>
    </el-main>
  </div>
</template>

<style>
body {
  margin: 0;
  background: #f5f7fa;
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

.app-container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px;
}

.app-header {
  text-align: center;
  padding: 20px 0;
}

.app-header h1 {
  margin: 0;
  color: #303133;
  font-size: 28px;
}

.subtitle {
  color: #909399;
  margin-top: 8px;
  font-size: 14px;
}

.el-tabs {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
}
</style>
