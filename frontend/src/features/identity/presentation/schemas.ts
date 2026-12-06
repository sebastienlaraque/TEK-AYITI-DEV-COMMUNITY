import { z } from 'zod'

/** Schémas de formulaire. Les messages sont des clés i18n ; la politique complète est vérifiée par l'API. */
export const loginSchema = z.object({
  email: z.string().trim().min(1, 'validation.required').email('validation.email'),
  password: z.string().min(1, 'validation.required'),
})

export const registerSchema = z.object({
  fullName: z.string().trim().min(2, 'validation.nameLength').max(120, 'validation.nameLength'),
  email: z.string().trim().min(1, 'validation.required').email('validation.email'),
  password: z.string().min(12, 'validation.passwordMin').max(200),
})

export const forgotSchema = z.object({ email: z.string().trim().min(1, 'validation.required').email('validation.email') })

export const resetSchema = z.object({ password: z.string().min(12, 'validation.passwordMin').max(200) })

export const profileSchema = z.object({
  fullName: z.string().trim().min(2, 'validation.nameLength').max(120, 'validation.nameLength'),
  bio: z.string().max(500, 'validation.bioMax'),
  preferredLanguage: z.enum(['fr', 'en', 'ht']),
  groupName: z.string().max(100),
})

export const changePasswordSchema = z.object({
  current: z.string().min(1, 'validation.required'),
  next: z.string().min(12, 'validation.passwordMin').max(200),
})

export type LoginValues = z.infer<typeof loginSchema>
export type RegisterValues = z.infer<typeof registerSchema>
export type ProfileValues = z.infer<typeof profileSchema>
