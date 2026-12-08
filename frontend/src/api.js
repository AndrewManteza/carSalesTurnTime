// Centralized API client for the Car Sale Turnaround-Time Predictor backend.
// All predictions, explanations, similar vehicles, and comparisons come from FastAPI.

const API_BASE_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

async function post(path, body) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    const err = new Error(data.message || 'Request failed');
    err.status = res.status;
    err.code = data.error;
    err.details = data.details || [];
    throw err;
  }

  return data;
}

export function predict(vehicle) {
  return post('/predict', vehicle);
}

export function getSimilar(vehicle, limit = 5) {
  return post('/similar', { vehicle, limit });
}

export function explain(predictionId, options = {}) {
  return post('/explain', { prediction_id: predictionId, ...options });
}

export function compare(predictionIds) {
  return post('/compare', { prediction_ids: predictionIds });
}