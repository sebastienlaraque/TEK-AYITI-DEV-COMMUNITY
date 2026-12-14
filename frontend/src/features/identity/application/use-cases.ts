import type { Role, UserStatus } from '../domain/user'
import type { IdentityRepository, ProfileInput, RegisterInput, UserQuery } from './ports'

const normalizeEmail = (email: string) => email.trim().toLowerCase()
/** « 123 456 » ou « 123-456 » → « 123456 » (le code est saisi tel qu'il apparaît dans l'e-mail). */
export const normalizeCode = (code: string) => code.replace(/[\s-]/g, '')

/** Use cases : orchestrent le repository et appliquent les règles client (normalisation, garde-fous). */
export function makeIdentityUseCases(repo: IdentityRepository) {
  return {
    getCurrentUser: () => repo.currentUser(),
    login: (email: string, password: string) => repo.login(email.trim().toLowerCase(), password),
    register: (input: RegisterInput) =>
      repo.register({ ...input, email: input.email.trim().toLowerCase(), fullName: input.fullName.trim() }),
    verifyEmail: (email: string, code: string) => repo.verifyEmail(normalizeEmail(email), normalizeCode(code)),
    resendVerification: (email: string) => repo.resendVerification(normalizeEmail(email)),
    authOptions: () => repo.authOptions(),
    adminResetPassword: (userId: string) => repo.adminResetPassword(userId),
    logout: () => repo.logout(),
    updateProfile: (input: ProfileInput) =>
      repo.updateProfile({ ...input, ...(input.fullName !== undefined && { fullName: input.fullName.trim() }) }),
    changePassword: (current: string, next: string) => repo.changePassword(current, next),
    requestPasswordReset: (email: string) => repo.requestPasswordReset(email.trim().toLowerCase()),
    confirmPasswordReset: (email: string, code: string, password: string) =>
      repo.confirmPasswordReset(normalizeEmail(email), normalizeCode(code), password),
    listUsers: (query: UserQuery) =>
      repo.listUsers({ ...query, search: query.search?.trim() || undefined, limit: Math.min(Math.max(query.limit, 1), 100) }),
    changeRole: (userId: string, role: Role) => repo.changeRole(userId, role),
    changeStatus: (userId: string, status: UserStatus) => repo.changeStatus(userId, status),
    uploadAvatar: (dataUrl: string) => {
      if (!/^data:image\/(png|jpeg|webp|gif);base64,/.test(dataUrl)) throw new Error('avatar_format')
      return repo.uploadAvatar(dataUrl)
    },
    removeAvatar: () => repo.removeAvatar(),
    deleteUser: (userId: string) => repo.deleteUser(userId),
    publicProfile: (userId: string) => repo.publicProfile(userId),
  }
}

export type IdentityUseCases = ReturnType<typeof makeIdentityUseCases>
