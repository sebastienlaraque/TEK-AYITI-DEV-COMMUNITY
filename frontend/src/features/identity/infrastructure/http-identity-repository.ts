import { camelize } from '@/shared/lib/camelize'
import { ApiError, http } from '@/shared/lib/http'

import type { IdentityRepository } from '../application/ports'
import { toAuthOptions, toRegistration, toTemporaryPassword, toUser, toUserPage } from './dto'

export const httpIdentityRepository: IdentityRepository = {
  async currentUser() {
    try {
      return toUser(await http.get('/me/'))
    } catch (err) {
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) return null
      throw err
    }
  },
  login: async (email, password) => toUser(await http.post('/auth/login/', { email, password })),
  register: async ({ email, fullName, password }) =>
    toRegistration(await http.post('/auth/register/', { email, full_name: fullName, password })),
  authOptions: async () => toAuthOptions(await http.get('/auth/options/')),
  adminResetPassword: async (userId) => toTemporaryPassword(await http.post(`/users/${userId}/password-reset/`)),
  verifyEmail: async (email, code) => toUser(await http.post('/auth/verify-email/', { email, code })),
  resendVerification: (email) => http.post('/auth/verify-email/resend/', { email }),
  logout: () => http.post('/auth/logout/'),
  updateProfile: async ({ fullName, bio, preferredLanguage, groupName }) =>
    toUser(
      await http.patch('/me/', {
        ...(fullName !== undefined && { full_name: fullName }),
        ...(bio !== undefined && { bio }),
        ...(preferredLanguage !== undefined && { preferred_language: preferredLanguage }),
        ...(groupName !== undefined && { group_name: groupName }),
      }),
    ),
  changePassword: (current, next) => http.post('/me/password/', { current_password: current, new_password: next }),
  requestPasswordReset: (email) => http.post('/auth/password-reset/', { email }),
  confirmPasswordReset: (email, code, password) =>
    http.post('/auth/password-reset/confirm/', { email, code, new_password: password }),
  async listUsers({ role, search, offset, limit }) {
    const params = new URLSearchParams({ offset: String(offset), limit: String(limit) })
    if (role) params.set('role', role)
    if (search) params.set('search', search)
    return toUserPage(await http.get(`/users/?${params.toString()}`))
  },
  changeRole: async (userId, role) => toUser(await http.post(`/users/${userId}/role/`, { role })),
  changeStatus: async (userId, status) => toUser(await http.post(`/users/${userId}/status/`, { status })),
  deleteUser: (userId) => http.request(`/users/${userId}/`, 'DELETE'),
  uploadAvatar: async (dataUrl) => (await http.request<{ avatar_version: number }>('/me/avatar/', 'PUT', { image: dataUrl })).avatar_version,
  removeAvatar: () => http.request('/me/avatar/', 'DELETE'),
  publicProfile: async (userId) => camelize(await http.get(`/users/${userId}/profile/`)),
}
