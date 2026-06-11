import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

export function getDrugs(keyword) {
  return api.get('/drugs', { params: { keyword } })
}

export function getDrug(id) {
  return api.get(`/drugs/${id}`)
}

export function calculateDose(drugId, patient) {
  return api.post('/calculate-dose', { drug_id: drugId, patient })
}

export function checkInteractions(drugIds) {
  return api.post('/check-interactions', { drug_ids: drugIds })
}

export function pkCalculation(params) {
  return api.post('/pk-calculation', params)
}
