import type { Language, Page, PublicProfile, Role, User, UserStatus } from '../domain/user'

export interface RegisterInput {
  email: string
  fullName: string
  password: string
}

/** Inscription : avec envoi d'e-mails, le compte n'est utilisable qu'après saisie du code reçu ;
 * sans, il est créé directement (session ouverte, ou compte en attente d'approbation). */
export type Registration =
  | { verificationRequired: true; email: string; codeSent: boolean }
  | { verificationRequired: false; user: User }

export interface AuthOptions {
  selfPasswordReset: boolean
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
  authOptions(): Promise<AuthOptions>
  adminResetPassword(userId: string): Promise<string>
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
