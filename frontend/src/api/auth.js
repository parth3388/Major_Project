import { request } from './client'

export const authApi = {
  me: () => request('/auth/me'),
  updateProfile: (full_name) => request('/auth/me', { method: 'PATCH', json: { full_name } }),
  changePassword: (current_password, new_password) =>
    request('/auth/change-password', { method: 'POST', json: { current_password, new_password } }),
  signUp: (payload) => request('/auth/signup', { method: 'POST', json: payload }),
  signIn: (payload) => request('/auth/signin', { method: 'POST', json: payload }),
  signOut: () => request('/auth/signout', { method: 'POST' }),
  forgotPassword: (email) => request('/auth/forgot-password', { method: 'POST', json: { email } }),
  resetPassword: (token, password) => request('/auth/reset-password', { method: 'POST', json: { token, password } }),
  verifyEmail: (token) => request('/auth/verify-email', { method: 'POST', json: { token } }),
  resendVerification: (email) => request('/auth/resend-verification', { method: 'POST', json: { email } }),
}
