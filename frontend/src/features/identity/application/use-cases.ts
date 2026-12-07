import type { Role, UserStatus } from '../domain/user'
import type { IdentityRepository, ProfileInput, RegisterInput, UserQuery } from './ports'

/** Use cases : orchestrent le repository et appliquent les règles client (normalisation, garde-fous). */
export function makeIdentityUseCases(repo: IdentityRepository) {
  return {
    getCurrentUser: () => repo.currentUser(),
    login: (email: string, password: string) => repo.login(email.trim().toLowerCase(), password),
    register: (input: RegisterInput) =>
      repo.register({ ...input, email: input.email.trim().toLowerCase(), fullName: input.fullName.trim() }),
    logout: () => repo.logout(),
    updateProfile: (input: ProfileInput) =>
      repo.updateProfile({ ...input, ...(input.fullName !== undefined && { fullName: input.fullName.trim() }) }),
    changePassword: (current: string, next: string) => repo.changePassword(current, next),
    requestPasswordReset: (email: string) => repo.requestPasswordReset(email.trim().toLowerCase()),
    confirmPasswordReset: (uid: string, token: string, password: string) => repo.confirmPasswordReset(uid, token, password),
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
