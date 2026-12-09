/** Domaine Community côté client. Les textes sont toujours affichés comme du texte, jamais comme du HTML. */

export interface Author {
  id: string | null
  fullName: string
  role: string
  avatarVersion: number
}

export interface TopicSummary {
  id: string
  title: string
  tags: string[]
  author: Author
  exerciseId: string | null
  communityId?: string | null
  createdAt: string
  lastActivityAt: string
  replyCount: number
  pinned: boolean
  locked: boolean
  hidden: boolean
  solved: boolean
  canEdit: boolean
  canModerate: boolean
  excerpt?: string
}

export interface Reply {
  id: string
  author: Author
  body: string
  createdAt: string
  updatedAt: string
  hidden: boolean
  canEdit: boolean
}

export interface Topic extends TopicSummary {
  body: string
  updatedAt: string
  solutionId: string | null
  canMarkSolution: boolean
  replies: Reply[]
}

export interface Message {
  id: string
  author: Author
  mine: boolean
  content: string
  sentAt: string
  readAt: string | null
}

export interface Thread {
  exercise: { id: string; title: string }
  student: Author
  teacher: Author
  messages: Message[]
}

export interface Conversation {
  exerciseId: string
  exercise: string
  student: Author
  unread: number
  lastMessage: string
  lastAuthor: Author
  lastMine: boolean
  lastAt: string
}

export interface TopicInput {
  title: string
  body: string
  tags: string[]
  exerciseId?: string | null
  communityId?: string | null
}

export interface Community {
  id: string
  name: string
  slug: string
  description: string
  visibility: 'open' | 'closed'
  archived: boolean
  memberCount: number
  topicCount: number
  createdAt: string
  isMember: boolean
  canManage: boolean
  membershipStatus: MembershipStatus | null
  manager: Author | null
  imageVersion: number
  pendingCount: number
  category: string
  objective: string
  rules: string
  approvalStatus: ApprovalStatus
  isPublished: boolean
  rejectionReason: string
  requestedBy: Author | null
  decidedBy: Author | null
  decidedAt: string | null
  isOwner: boolean
  canEditRequest: boolean
}

export type MembershipStatus = 'pending' | 'approved' | 'rejected'
export type ApprovalStatus = 'pending' | 'approved' | 'rejected'

export interface JoinRequest {
  user: Author
  requestedAt: string
}

export interface CommunityRequestInput {
  name: string
  description: string
  visibility: 'open' | 'closed'
  category: string
  objective: string
  rules: string
}

export interface CommunityInput {
  name: string
  description: string
  visibility: 'open' | 'closed'
  category?: string
  objective?: string
  rules?: string
  archived?: boolean
  managerEmail?: string
}

/** « python, listes » -> ["python", "listes"] (5 au plus, sans doublon). */
export function parseTags(raw: string): string[] {
  const out: string[] = []
  for (const t of raw.split(/[,;\n]/)) {
    const tag = t.trim().toLowerCase().slice(0, 30)
    if (tag && !out.includes(tag)) out.push(tag)
  }
  return out.slice(0, 5)
}
