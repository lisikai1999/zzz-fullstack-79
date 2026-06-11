<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getDrugs, calculateDose } from '../api'

const drugs = ref([])
const selectedDrugId = ref(null)
const loading = ref(false)
const result = ref(null)
const formRef = ref(null)

const patient = ref({
  weight_kg: 70,
  height_cm: 170,
  age: 45,
  gender: 'male',
  scr: null,
  egfr: null,
  child_pugh: null,
  is_pediatric: false,
})

const rules = {
  drug: [{ required: true, message: '请选择药物', trigger: 'change' }],
  age: [{ required: true, message: '请填写年龄', trigger: 'blur' }],
  weight_kg: [{ required: true, message: '请填写体重', trigger: 'blur' }],
  gender: [{ required: true, message: '请选择性别', trigger: 'change' }],
}

onMounted(async () => {
  const res = await getDrugs()
  drugs.value = res.data.drugs
})

async function onCalculate() {
  if (!selectedDrugId.value) {
    ElMessage.warning('请选择药物')
    return
  }
  if (!patient.value.weight_kg || patient.value.weight_kg <= 0) {
    ElMessage.warning('请填写有效体重')
    return
  }
  if (patient.value.age === null || patient.value.age === undefined) {
    ElMessage.warning('请填写年龄')
    return
  }
  if (!patient.value.gender) {
    ElMessage.warning('请选择性别')
    return
  }
  loading.value = true
  result.value = null
  try {
    const res = await calculateDose(selectedDrugId.value, patient.value)
    result.value = res.data
  } catch (e) {
    result.value = null
    ElMessage.error(e.response?.data?.detail || '计算失败')
  } finally {
    loading.value = false
  }
}

function getSeverityType(severity) {
  const map = { contraindicated: 'danger', severe: 'danger', moderate: 'warning', minor: 'info' }
  return map[severity] || 'info'
}
</script>

<template>
  <div class="dose-calculator">
    <el-row :gutter="20">
      <!-- 左侧: 输入 -->
      <el-col :span="10">
        <el-card shadow="never">
          <template #header>
            <span class="card-title">患者信息与药物选择</span>
          </template>

          <el-form label-width="120px" size="default" ref="formRef" :model="patient">
            <el-form-item label="选择药物" required>
              <el-select v-model="selectedDrugId" placeholder="搜索药物" filterable style="width:100%">
                <el-option v-for="d in drugs" :key="d.id" :label="`${d.name} (${d.generic_name})`" :value="d.id" />
              </el-select>
            </el-form-item>

            <el-divider content-position="left">患者参数</el-divider>

            <el-form-item label="年龄" required>
              <el-input-number v-model="patient.age" :min="0" :max="120" />
              <span class="unit">岁</span>
            </el-form-item>

            <el-form-item label="体重" required>
              <el-input-number v-model="patient.weight_kg" :min="1" :max="300" :precision="1" />
              <span class="unit">kg</span>
            </el-form-item>

            <el-form-item label="身高">
              <el-input-number v-model="patient.height_cm" :min="30" :max="250" :precision="1" />
              <span class="unit">cm</span>
            </el-form-item>

            <el-form-item label="性别" required>
              <el-radio-group v-model="patient.gender">
                <el-radio value="male">男</el-radio>
                <el-radio value="female">女</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="儿童患者">
              <el-switch v-model="patient.is_pediatric" />
            </el-form-item>

            <el-divider content-position="left">肾功能</el-divider>

            <el-form-item label="血清肌酐(Scr)">
              <el-input-number v-model="patient.scr" :min="0" :max="30" :precision="2" :step="0.1" />
              <span class="unit">mg/dL</span>
            </el-form-item>

            <el-form-item label="eGFR(已知)">
              <el-input-number v-model="patient.egfr" :min="0" :max="200" :precision="1" />
              <span class="unit">mL/min/1.73m²</span>
            </el-form-item>

            <el-divider content-position="left">肝功能</el-divider>

            <el-form-item label="Child-Pugh">
              <el-select v-model="patient.child_pugh" clearable placeholder="无/正常">
                <el-option label="A级(轻度)" value="A" />
                <el-option label="B级(中度)" value="B" />
                <el-option label="C级(重度)" value="C" />
              </el-select>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="onCalculate" :loading="loading" size="large">
                计算推荐剂量
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧: 结果 -->
      <el-col :span="14">
        <el-card v-if="result" shadow="never">
          <template #header>
            <span class="card-title">计算结果</span>
          </template>

          <el-alert
            :title="`推荐剂量: ${result.recommended_dose} ${result.dose_unit} ${result.frequency}`"
            type="success"
            :closable="false"
            show-icon
            style="margin-bottom: 20px; font-size: 16px;"
          />

          <el-alert
            v-for="(w, idx) in result.warnings"
            :key="idx"
            :title="w"
            type="warning"
            :closable="false"
            show-icon
            style="margin-bottom: 10px;"
          />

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

        <el-empty v-else description="请填写患者信息并选择药物后点击计算" />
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
  background: #f0f9eb;
  border-radius: 4px;
}
</style>
