import { z } from 'zod'

import type { AuthOptions, Registration } from '../application/ports'
import { ROLES, USER_STATUSES, type Page, type User } from '../domain/user'

export const userDtoSchema = z.object({
  id: z.string().uuid(),
  email: z.string(),
  full_name: z.string(),
  role: z.enum(ROLES),
  status: z.enum(USER_STATUSES),
  bio: z.string(),
  preferred_language: z.enum(['fr', 'en', 'ht']),
  created_at: z.string().nullable(),
  group_name: z.string().default(''),
  avatar_version: z.number().int().nonnegative().default(0),
})
export type UserDto = z.infer<typeof userDtoSchema>

export const userPageDtoSchema = z.object({ count: z.number().int().nonnegative(), results: z.array(userDtoSchema) })

export function toUser(raw: unknown): User {
  const dto = userDtoSchema.parse(raw)
  return {
    id: dto.id,
    email: dto.email,
    fullName: dto.full_name,
    role: dto.role,
    status: dto.status,
    bio: dto.bio,
    preferredLanguage: dto.preferred_language,
    createdAt: dto.created_at ? new Date(dto.created_at) : null,
    groupName: dto.group_name,
    avatarVersion: dto.avatar_version,
  }
}

const registrationDtoSchema = z.object({ email: z.string(), code_sent: z.boolean() })

export function toRegistration(raw: unknown): Registration {
  const flag = z.object({ verification_required: z.boolean() }).parse(raw).verification_required
  if (!flag) return { verificationRequired: false, user: toUser(raw) }
  const dto = registrationDtoSchema.parse(raw)
  return { verificationRequired: true, email: dto.email, codeSent: dto.code_sent }
}

export function toAuthOptions(raw: unknown): AuthOptions {
  return { selfPasswordReset: z.object({ self_password_reset: z.boolean() }).parse(raw).self_password_reset }
}

export function toTemporaryPassword(raw: unknown): string {
  return z.object({ temporary_password: z.string().min(12) }).parse(raw).temporary_password
}

export function toUserPage(raw: unknown): Page<User> {
  const dto = userPageDtoSchema.parse(raw)
  return { count: dto.count, results: dto.results.map(toUser) }
}
