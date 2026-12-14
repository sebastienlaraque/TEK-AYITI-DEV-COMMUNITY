import type { Language, Page, PublicProfile, Role, User, UserStatus } from '../domain/user'

export interface RegisterInput {
  email: string
  fullName: string
  password: string
}

/** Inscription : le compte n'est utilisable qu'après saisie du code reçu par e-mail. */
export interface Registration {
  email: string
  codeSent: boolean
}

export interface ProfileInput {
  fullName?: string
  bio?: string
  preferredLanguage?: Language
  groupName?: string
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
  register(input: RegisterInput): Promise<Registration>
  verifyEmail(email: string, code: string): Promise<User>
  resendVerification(email: string): Promise<void>
  logout(): Promise<void>
  updateProfile(input: ProfileInput): Promise<User>
  changePassword(current: string, next: string): Promise<void>
  requestPasswordReset(email: string): Promise<void>
  confirmPasswordReset(email: string, code: string, password: string): Promise<void>
  listUsers(query: UserQuery): Promise<Page<User>>
  changeRole(userId: string, role: Role): Promise<User>
  changeStatus(userId: string, status: UserStatus): Promise<User>
  deleteUser(userId: string): Promise<void>
  uploadAvatar(dataUrl: string): Promise<number>
  removeAvatar(): Promise<void>
  publicProfile(userId: string): Promise<PublicProfile>
}
