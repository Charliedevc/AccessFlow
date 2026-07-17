const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

const defaultHeaders = {
  'Content-Type': 'application/json',
  'X-Actor': 'iam.admin@accessflow.dev',
  'X-Actor-Role': 'admin',
}

export async function api(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { ...defaultHeaders, ...(options.headers || {}) },
  })
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(typeof error.detail === 'string' ? error.detail : JSON.stringify(error.detail))
  }
  return response.json()
}
