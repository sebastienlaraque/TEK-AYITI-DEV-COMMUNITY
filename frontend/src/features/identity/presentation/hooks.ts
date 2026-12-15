import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useDependencies } from '@/app/dependencies-context'

import type { ProfileInput, RegisterInput, UserQuery } from '../application/ports'
import type { Role, User, UserStatus } from '../domain/user'

export const identityKeys = {
  me: ['identity', 'me'] as const,
  users: (q: UserQuery) => ['identity', 'users', q] as const,
}

export function useCurrentUser() {
  const { identity } = useDependencies()
  return useQuery({ queryKey: identityKeys.me, queryFn: identity.getCurrentUser, staleTime: 60_000, retry: false })
}

export function useLogin() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false }, mutationFn: ({ email, password }: { email: string; password: string }) => identity.login(email, password),
    onSuccess: (user) => qc.setQueryData(identityKeys.me, user),
  })
}

export function useRegister() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false }, mutationFn: (input: RegisterInput) => identity.register(input),
    onSuccess: (r) => {
      // Avec code par e-mail : pas de session avant sa saisie. Sans : session immédiate si le compte est actif.
      if (!r.verificationRequired && r.user.status === 'active') qc.setQueryData(identityKeys.me, r.user)
    },
  })
}

export function useAuthOptions() {
  const { identity } = useDependencies()
  return useQuery({ queryKey: ['identity', 'options'], queryFn: () => identity.authOptions(), staleTime: 5 * 60_000 })
}

export function useAdminResetPassword() {
  const { identity } = useDependencies()
  return useMutation({ meta: { toast: false }, mutationFn: (userId: string) => identity.adminResetPassword(userId) })
}

export function useVerifyEmail() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false }, mutationFn: ({ email, code }: { email: string; code: string }) => identity.verifyEmail(email, code),
    onSuccess: (user) => {
      if (user.status === 'active') qc.setQueryData(identityKeys.me, user)  // compte en attente : pas de session
    },
  })
}

export function useResendVerification() {
  const { identity } = useDependencies()
  return useMutation({ meta: { toast: false }, mutationFn: (email: string) => identity.resendVerification(email) })
}

export function useAvatar() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  const onSuccess = () => qc.invalidateQueries({ queryKey: identityKeys.me })
  return {
    upload: useMutation({ meta: { toast: 'toast.saved' }, mutationFn: (dataUrl: string) => identity.uploadAvatar(dataUrl), onSuccess }),
    remove: useMutation({ meta: { toast: 'toast.deleted' }, mutationFn: () => identity.removeAvatar(), onSuccess }),
  }
}

export function usePublicProfile(userId: string) {
  const { identity } = useDependencies()
  return useQuery({ queryKey: ['identity', 'profile', userId], queryFn: () => identity.publicProfile(userId) })
}

export function useLogout() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: false }, mutationFn: identity.logout,
    onSettled: () => {
      qc.clear() // aucune donnée d'un compte ne doit survivre à la déconnexion
      qc.setQueryData(identityKeys.me, null)
    },
  })
}

export function useUpdateProfile() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.saved' }, mutationFn: (input: ProfileInput) => identity.updateProfile(input),
    onSuccess: (user) => qc.setQueryData(identityKeys.me, user),
  })
}

export function useChangePassword() {
  const { identity } = useDependencies()
  return useMutation({ meta: { toast: 'toast.passwordChanged' }, mutationFn: ({ current, next }: { current: string; next: string }) => identity.changePassword(current, next) })
}

export function useRequestPasswordReset() {
  const { identity } = useDependencies()
  return useMutation({ meta: { toast: false }, mutationFn: (email: string) => identity.requestPasswordReset(email) })
}

export function useConfirmPasswordReset() {
  const { identity } = useDependencies()
  return useMutation({
    meta: { toast: false }, mutationFn: ({ email, code, password }: { email: string; code: string; password: string }) =>
      identity.confirmPasswordReset(email, code, password),
  })
}

export function useUsers(query: UserQuery) {
  const { identity } = useDependencies()
  return useQuery({ queryKey: identityKeys.users(query), queryFn: () => identity.listUsers(query), placeholderData: keepPreviousData })
}

export function useDeleteUser() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.deleted' }, mutationFn: (userId: string) => identity.deleteUser(userId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['identity', 'users'] }),
  })
}

export function useUpdateUser() {
  const { identity } = useDependencies()
  const qc = useQueryClient()
  return useMutation({
    meta: { toast: 'toast.saved' }, mutationFn: (change: { userId: string; role?: Role; status?: UserStatus }): Promise<User> =>
      change.role ? identity.changeRole(change.userId, change.role) : identity.changeStatus(change.userId, change.status ?? 'active'),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['identity', 'users'] }),
  })
}
