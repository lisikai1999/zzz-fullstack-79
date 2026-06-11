<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getDrugs, checkInteractions } from '../api'

const drugs = ref([])
const selectedDrugIds = ref([])
const loading = ref(false)
const result = ref(null)

onMounted(async () => {
  const res = await getDrugs()
  drugs.value = res.data.drugs
})

async function onCheck() {
  if (selectedDrugIds.value.length < 2) {
    ElMessage.warning('请至少选择2种药物')
    return
  }
  loading.value = true
  result.value = null
  try {
    const res = await checkInteractions(selectedDrugIds.value)
    result.value = res.data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '检测失败')
  } finally {
    loading.value = false
  }
}

function getSeverityType(severity) {
  const map = { contraindicated: 'danger', severe: 'danger', moderate: 'warning', minor: 'info' }
  return map[severity] || 'info'
}

function getSeverityColor(severity) {
  const map = { contraindicated: '#f56c6c', severe: '#e6a23c', moderate: '#e6a23c', minor: '#909399' }
  return map[severity] || '#909399'
}
</script>

<template>
  <div class="interaction-checker">
    <el-row :gutter="20">
      <el-col :span="8">
        <el-card shadow="never">
          <template #header>
            <span class="card-title">处方药物</span>
          </template>

          <el-form label-width="80px">
            <el-form-item label="选择药物">
              <el-select
                v-model="selectedDrugIds"
                multiple
                filterable
                placeholder="选择处方中的药物"
                style="width: 100%"
              >
                <el-option
                  v-for="d in drugs"
                  :key="d.id"
                  :label="d.name"
                  :value="d.id"
                />
              </el-select>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" @click="onCheck" :loading="loading">
                检查相互作用
              </el-button>
            </el-form-item>
          </el-form>

          <div v-if="selectedDrugIds.length > 0" class="selected-drugs">
            <p><strong>已选药物 ({{ selectedDrugIds.length }}种):</strong></p>
            <el-tag
              v-for="id in selectedDrugIds"
              :key="id"
              style="margin: 4px;"
              closable
              @close="selectedDrugIds = selectedDrugIds.filter(x => x !== id)"
            >
              {{ drugs.find(d => d.id === id)?.name }}
            </el-tag>
          </div>
        </el-card>
      </el-col>

      <el-col :span="16">
        <el-card v-if="result" shadow="never">
          <template #header>
            <div class="result-header">
              <span class="card-title">相互作用检测结果</span>
              <el-badge :value="result.severe_count" type="danger" v-if="result.severe_count > 0">
                <el-tag type="danger" size="small">严重/禁忌</el-tag>
              </el-badge>
            </div>
          </template>

          <el-alert
            v-if="result.interactions.length === 0"
            title="未检测到显著药物相互作用"
            type="success"
            :closable="false"
            show-icon
          />

          <div v-else>
            <el-alert
              v-if="result.severe_count > 0"
              :title="`发现 ${result.severe_count} 项严重/禁忌相互作用，请特别注意！`"
              type="error"
              :closable="false"
              show-icon
              style="margin-bottom: 16px;"
            />

            <el-collapse>
              <el-collapse-item
                v-for="(inter, idx) in result.interactions"
                :key="idx"
                :name="idx"
              >
                <template #title>
                  <div class="interaction-title">
                    <el-tag :type="getSeverityType(inter.severity)" size="small">
                      {{ inter.severity_label }}
                    </el-tag>
                    <span class="drug-pair">{{ inter.drug_a }} + {{ inter.drug_b }}</span>
                    <span class="mechanism-tag">{{ inter.mechanism }}</span>
                  </div>
                </template>

                <div class="interaction-detail">
                  <el-descriptions :column="1" border size="small">
                    <el-descriptions-item label="严重程度">
                      <el-tag :type="getSeverityType(inter.severity)">{{ inter.severity_label }}</el-tag>
                    </el-descriptions-item>
                    <el-descriptions-item label="机制">{{ inter.mechanism }}</el-descriptions-item>
                    <el-descriptions-item label="描述">{{ inter.description }}</el-descriptions-item>
                    <el-descriptions-item label="建议">
                      <span style="color: #e6a23c; font-weight: bold;">{{ inter.recommendation }}</span>
                    </el-descriptions-item>
                    <el-descriptions-item label="来源">
                      {{ inter.source === 'database' ? '已知相互作用数据库' :
                         inter.source === 'enzyme_rule' ? '酶效应规则推断' : '蛋白结合规则推断' }}
                    </el-descriptions-item>
                  </el-descriptions>
                </div>
              </el-collapse-item>
            </el-collapse>
          </div>
        </el-card>

        <el-empty v-else description="选择处方药物后点击检查" />
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.card-title {
  font-weight: bold;
  font-size: 16px;
}

.result-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.selected-drugs {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #ebeef5;
}

.interaction-title {
  display: flex;
  align-items: center;
  gap: 10px;
}

.drug-pair {
  font-weight: bold;
}

.mechanism-tag {
  color: #909399;
  font-size: 12px;
}

.interaction-detail {
  padding: 10px;
}
</style>
