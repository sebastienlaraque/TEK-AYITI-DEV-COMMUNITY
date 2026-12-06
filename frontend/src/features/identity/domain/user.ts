/** Domaine Identity côté client : types et règles pures (aucun import React ni HTTP). */

export const ROLES = ['student', 'mentor', 'admin'] as const
export type Role = (typeof ROLES)[number]

export const USER_STATUSES = ['active', 'pending', 'disabled'] as const
export type UserStatus = (typeof USER_STATUSES)[number]

export type Language = 'fr' | 'en' | 'ht'

export interface User {
  id: string
  email: string
  fullName: string
  role: Role
  status: UserStatus
  bio: string
  preferredLanguage: Language
  createdAt: Date | null
  groupName: string
  avatarVersion: number
}

export interface PublicProfile {
  id: string
  fullName: string
  role: Role
  bio: string
  groupName: string
  avatarVersion: number
  createdAt: string | null
  stats: { exercisesDone: number; points: number; authoredExercises: number; topics: number; projects: number }
  projects: { id: string; title: string; summary: string; tech: string[] }[]
}

export function hasRole(user: User | null | undefined, ...roles: Role[]): boolean {
  return !!user && user.status === 'active' && roles.includes(user.role)
}

export function initials(fullName: string): string {
  const parts = fullName.trim().split(/\s+/).filter(Boolean)
  const first = parts[0]?.[0] ?? ''
  const last = parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? '') : ''
  return (first + last).toUpperCase() || '?'
}

export function firstName(fullName: string): string {
  return fullName.trim().split(/\s+/)[0] ?? fullName
}

export interface Page<T> {
  count: number
  results: T[]
}
