<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getDrugs, pkCalculation } from '../api'

const drugs = ref([])
const pkDrugs = ref([])
const selectedDrugId = ref(null)
const loading = ref(false)
const result = ref(null)

const params = ref({
  patient_weight_kg: 70,
  dosing_interval_h: 12,
  infusion_time_h: 1,
  measured_trough: null,
  current_dose_mg: null,
})

onMounted(async () => {
  const res = await getDrugs()
  drugs.value = res.data.drugs
  pkDrugs.value = drugs.value.filter(d => d.therapeutic_range_min && d.therapeutic_range_max)
})

async function onCalculate() {
  if (!selectedDrugId.value) {
    ElMessage.warning('请选择药物')
    return
  }
  if (!params.value.patient_weight_kg || params.value.patient_weight_kg <= 0) {
    ElMessage.warning('请填写有效体重')
    return
  }
  if (params.value.measured_trough && !params.value.current_dose_mg) {
    ElMessage.warning('填写实测谷浓度时必须同时填写当前剂量')
    return
  }
  loading.value = true
  result.value = null
  try {
    const payload = {
      drug_id: selectedDrugId.value,
      ...params.value,
    }
    const res = await pkCalculation(payload)
    result.value = res.data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || 'PK计算失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="pk-calculator">
    <el-row :gutter="20">
      <el-col :span="10">
        <el-card shadow="never">
          <template #header>
            <span class="card-title">PK给药方案计算</span>
          </template>

          <el-alert
            title="适用于需要目标浓度监测的药物(如万古霉素、地高辛)"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 16px;"
          />

          <el-form label-width="140px" size="default">
            <el-form-item label="选择药物" required>
              <el-select v-model="selectedDrugId" placeholder="选择药物" filterable style="width:100%">
                <el-option
                  v-for="d in pkDrugs"
                  :key="d.id"
                  :label="`${d.name} (目标: ${d.therapeutic_range_min}-${d.therapeutic_range_max}mg/L)`"
                  :value="d.id"
                />
              </el-select>
            </el-form-item>

            <el-divider content-position="left">基本参数</el-divider>

            <el-form-item label="体重" required>
              <el-input-number v-model="params.patient_weight_kg" :min="1" :max="300" :precision="1" />
              <span class="unit">kg</span>
            </el-form-item>

            <el-form-item label="给药间隔">
              <el-select v-model="params.dosing_interval_h" style="width: 140px">
                <el-option label="q8h (8h)" :value="8" />
                <el-option label="q12h (12h)" :value="12" />
                <el-option label="q24h (24h)" :value="24" />
                <el-option label="q48h (48h)" :value="48" />
              </el-select>
            </el-form-item>

            <el-form-item label="输注时间">
              <el-input-number v-model="params.infusion_time_h" :min="0.5" :max="4" :step="0.5" :precision="1" />
              <span class="unit">小时</span>
            </el-form-item>

            <el-divider content-position="left">贝叶斯反馈 (可选)</el-divider>

            <el-alert
              title="如有实测血药浓度，可进行个体化参数调整"
              type="info"
              :closable="false"
              style="margin-bottom: 12px;"
              size="small"
            />

            <el-form-item label="实测谷浓度">
              <el-input-number v-model="params.measured_trough" :min="0" :max="100" :precision="2" :step="0.5" />
              <span class="unit">mg/L</span>
            </el-form-item>

            <el-form-item label="当前剂量">
              <el-input-number v-model="params.current_dose_mg" :min="0" :max="5000" :step="250" />
              <span class="unit">mg</span>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="onCalculate" :loading="loading" size="large">
                计算给药方案
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <el-col :span="14">
        <el-card v-if="result" shadow="never">
          <template #header>
            <span class="card-title">给药方案建议</span>
          </template>

          <el-row :gutter="12" style="margin-bottom: 20px;">
            <el-col :span="8">
              <el-statistic title="负荷剂量" :value="result.loading_dose_mg" suffix="mg" />
            </el-col>
            <el-col :span="8">
              <el-statistic title="维持剂量" :value="result.maintenance_dose_mg" suffix="mg" />
            </el-col>
            <el-col :span="8">
              <el-statistic title="给药间隔" :value="result.dosing_interval_h" suffix="h" />
            </el-col>
          </el-row>

          <el-descriptions :column="2" border size="small" style="margin-bottom:16px;">
            <el-descriptions-item label="预测峰浓度">{{ result.predicted_peak }} mg/L</el-descriptions-item>
            <el-descriptions-item label="预测谷浓度">{{ result.predicted_trough }} mg/L</el-descriptions-item>
            <el-descriptions-item label="目标谷浓度范围">{{ result.target_trough_range }} mg/L</el-descriptions-item>
            <el-descriptions-item label="给药间隔">q{{ result.dosing_interval_h }}h</el-descriptions-item>
          </el-descriptions>

          <el-alert
            v-for="(w, idx) in result.warnings"
            :key="idx"
            :title="w"
            type="warning"
            :closable="false"
            show-icon
            style="margin-bottom: 10px;"
          />

          <!-- 贝叶斯调整结果 -->
          <el-card v-if="result.bayesian_adjustment" shadow="never" class="bayesian-card">
            <template #header>
              <span style="color:#409eff; font-weight:bold;">贝叶斯反馈调整结果</span>
            </template>
            <el-descriptions :column="2" border size="small">
              <el-descriptions-item label="实测谷浓度">
                {{ result.bayesian_adjustment.measured_trough }} mg/L
              </el-descriptions-item>
              <el-descriptions-item label="个体消除半衰期">
                {{ result.bayesian_adjustment.individual_half_life }} h
              </el-descriptions-item>
              <el-descriptions-item label="贝叶斯Ke">
                {{ result.bayesian_adjustment.bayesian_ke }} h⁻¹
              </el-descriptions-item>
              <el-descriptions-item label="调整后剂量">
                <span style="font-weight:bold; color:#67c23a;">
                  {{ result.bayesian_adjustment.adjusted_dose }} mg
                </span>
              </el-descriptions-item>
              <el-descriptions-item label="预测新谷浓度">
                {{ result.bayesian_adjustment.predicted_new_trough }} mg/L
              </el-descriptions-item>
            </el-descriptions>
          </el-card>

          <h4 style="margin: 20px 0 10px;">计算步骤详解</h4>

          <el-timeline>
            <el-timeline-item
              v-for="(step, idx) in result.steps"
              :key="idx"
              :timestamp="step.step_name"
              placement="top"
            >
              <el-card shadow="never" class="step-card">
                <div class="formula">
                  <strong>公式:</strong> <code>{{ step.formula }}</code>
                </div>
                <div class="variables">
                  <strong>参数:</strong>
                  <el-descriptions :column="2" size="small" border style="margin-top:8px">
                    <el-descriptions-item
                      v-for="(val, key) in step.variables"
                      :key="key"
                      :label="key"
                    >
                      {{ val }}
                    </el-descriptions-item>
                  </el-descriptions>
                </div>
                <div class="result-line">
                  <strong>结果:</strong>
                  <el-tag type="primary" size="large">{{ step.result }} {{ step.unit }}</el-tag>
                </div>
                <div class="explanation">{{ step.explanation }}</div>
              </el-card>
            </el-timeline-item>
          </el-timeline>
        </el-card>

        <el-empty v-else description="选择药物并填写参数后点击计算" />
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.card-title {
  font-weight: bold;
  font-size: 16px;
}

.unit {
  margin-left: 8px;
  color: #909399;
}

.bayesian-card {
  margin: 16px 0;
  border-color: #409eff;
}

.step-card {
  margin-bottom: 8px;
}

.formula {
  margin-bottom: 8px;
}

.formula code {
  background: #f5f7fa;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 13px;
}

.variables {
  margin-bottom: 8px;
}

.result-line {
  margin: 12px 0;
}

.explanation {
  color: #606266;
  font-size: 13px;
  margin-top: 8px;
  padding: 8px;
  background: #ecf5ff;
  border-radius: 4px;
}
</style>
