import type { Language, Page, Role, User, UserStatus } from '../domain/user'

export interface RegisterInput {
  email: string
  fullName: string
  password: string
}

export interface ProfileInput {
  fullName?: string
  bio?: string
  preferredLanguage?: Language
}

export interface UserQuery {
  role?: Role | undefined
  search?: string | undefined
  offset: number
  limit: number
}

/** Port : implémenté par l'infrastructure HTTP (et par des doubles en test). */
export interface IdentityRepository {
  currentUser(): Promise<User | null>
  login(email: string, password: string): Promise<User>
  register(input: RegisterInput): Promise<User>
  logout(): Promise<void>
  updateProfile(input: ProfileInput): Promise<User>
  changePassword(current: string, next: string): Promise<void>
  requestPasswordReset(email: string): Promise<void>
  confirmPasswordReset(uid: string, token: string, password: string): Promise<void>
  listUsers(query: UserQuery): Promise<Page<User>>
  changeRole(userId: string, role: Role): Promise<User>
  changeStatus(userId: string, status: UserStatus): Promise<User>
}
