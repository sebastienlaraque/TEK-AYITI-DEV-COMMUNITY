import type { IdentityRepository } from '@/features/identity/application/ports'
import type { PublicProfile, User } from '@/features/identity/domain/user'
import { ApiError } from '@/shared/lib/http'

export const PASSWORD = 'Kokoye-Lanmè-2026!'
/** Seul code OTP accepté par le faux dépôt. */
export const OTP = '123456'

const invalidOtp = () =>
  new ApiError(400, { code: 'invalid_otp', message: 'Code invalide ou expiré. Vérifiez le code reçu ou demandez-en un nouveau.', details: {} })

export function makeUser(over: Partial<User> = {}): User {
  return {
    id: '11111111-1111-4111-8111-111111111111', email: 'ana@example.com', fullName: 'Ana Pierre', role: 'student',
    status: 'active', bio: '', preferredLanguage: 'fr', createdAt: new Date('2026-01-01T00:00:00Z'), groupName: '',
    avatarVersion: 0, ...over,
  }
}

/** Repository en mémoire pour tester la présentation sans réseau. */
export class FakeIdentityRepository implements IdentityRepository {
  current: User | null
  users: User[]
  calls: string[] = []
  /** Comptes inscrits dont l'adresse n'a pas encore été confirmée par code. */
  unverified = new Set<string>()
  /** Réglages publics du serveur ; `emailVerification: false` = inscription sans code (pas d'e-mails). */
  selfPasswordReset = true
  emailVerification = true

  constructor(current: User | null = null, users: User[] = []) {
    this.current = current
    this.users = users
  }

  async currentUser() { return this.current }
  async login(email: string, password: string) {
    this.calls.push(`login:${email}`)
    const user = this.users.find((u) => u.email === email)
    if (!user || password !== PASSWORD) {
      throw new ApiError(400, { code: 'invalid_credentials', message: 'E-mail ou mot de passe incorrect.', details: {} })
    }
    if (this.unverified.has(email)) {
      throw new ApiError(403, { code: 'email_not_verified', message: 'Adresse e-mail non vérifiée : saisissez le code reçu par e-mail.', details: {} })
    }
    this.current = user
    return user
  }
  async register(input: { email: string; fullName: string; password: string }) {
    if (this.users.some((u) => u.email === input.email)) {
      throw new ApiError(409, { code: 'email_already_used', message: 'Un compte existe déjà avec cette adresse e-mail.', details: { email: ['Déjà utilisée.'] } })
    }
    const user = makeUser({ id: crypto.randomUUID(), email: input.email, fullName: input.fullName })
    this.users.push(user)
    this.calls.push(`register:${user.email}:${user.fullName}`)
    if (!this.emailVerification) {
      this.current = user
      return { verificationRequired: false as const, user }
    }
    this.unverified.add(user.email)
    return { verificationRequired: true as const, email: user.email, codeSent: true }
  }
  async authOptions() { return { selfPasswordReset: this.selfPasswordReset } }
  async adminResetPassword(userId: string) {
    this.calls.push(`admin-reset:${userId}`)
    return 'Xk7m-p4Qz-9tRw-b3Nc'
  }
  async verifyEmail(email: string, code: string) {
    this.calls.push(`verify:${email}:${code}`)
    const user = this.users.find((u) => u.email === email)
    if (!user || !this.unverified.has(email) || code !== OTP) throw invalidOtp()
    this.unverified.delete(email)
    this.current = user
    return user
  }
  async resendVerification(email: string) { this.calls.push(`resend:${email}`) }
  async logout() { this.current = null }
  async updateProfile(input: { fullName?: string; bio?: string }) {
    this.current = { ...(this.current as User), ...input }
    return this.current
  }
  async changePassword() {}
  async requestPasswordReset(email: string) { this.calls.push(`reset:${email}`) }
  async confirmPasswordReset(email: string, code: string, password: string) {
    if (code !== OTP) throw invalidOtp()
    this.calls.push(`reset-confirm:${email}:${password}`)
  }
  async listUsers({ offset, limit }: { offset: number; limit: number }) {
    return { count: this.users.length, results: this.users.slice(offset, offset + limit) }
  }
  async changeRole(userId: string, role: User['role']) {
    const u = this.users.find((x) => x.id === userId)!
    u.role = role
    return u
  }
  async changeStatus(userId: string, status: User['status']) {
    const u = this.users.find((x) => x.id === userId)!
    u.status = status
    return u
  }
  async uploadAvatar() {
    this.current = { ...(this.current as User), avatarVersion: (this.current?.avatarVersion ?? 0) + 1 }
    return this.current.avatarVersion
  }
  async removeAvatar() {}
  async deleteUser(userId: string) { this.users = this.users.filter((u) => u.id !== userId) }
  async publicProfile(userId: string): Promise<PublicProfile> {
    const u = this.users.find((x) => x.id === userId) ?? (this.current as User)
    return {
      id: u.id, fullName: u.fullName, role: u.role, bio: u.bio, groupName: u.groupName, avatarVersion: u.avatarVersion,
      createdAt: null, stats: { exercisesDone: 2, points: 150, authoredExercises: 0, topics: 1, projects: 0 }, projects: [],
    }
  }
}
