import type { AdminRepository } from '@/features/admin/application/ports'
import { makeAdminUseCases } from '@/features/admin/application/use-cases'
import type { CommunityRepository } from '@/features/community/application/ports'
import { makeCommunityUseCases } from '@/features/community/application/use-cases'
import type { Author, Community, CommunityInput, CommunityRequestInput, Reply, Topic } from '@/features/community/domain/community'
import type { LearningRepository } from '@/features/learning/application/ports'
import { makeLearningUseCases } from '@/features/learning/application/use-cases'
import type { ProjectsRepository } from '@/features/projects/application/ports'
import { makeProjectsUseCases } from '@/features/projects/application/use-cases'
import type { Project } from '@/features/projects/domain/project'

export const author = (over: Partial<Author> = {}): Author => ({ id: 'u1', fullName: 'Ana Pierre', role: 'student', avatarVersion: 0, ...over })

const summary = { total: 2, done: 1, inProgress: 1, points: 150, averageBest: 75, timeSpentSeconds: 600, percent: 50 }

/** Doubles en mémoire des repositories des nouvelles fonctionnalités. */
export function fakeLearning(over: Partial<LearningRepository> = {}): LearningRepository {
  return {
    tree: async () => ({
      folders: [
        { id: 'f1', name: 'Python 1', parentId: null, position: 0, done: 1, total: 2, canEdit: true },
        { id: 'f2', name: 'Chapitre 1', parentId: 'f1', position: 0, done: 1, total: 1, canEdit: true },
      ],
      exercises: [
        { exerciseId: 'e1', title: 'Somme', difficulty: 'easy', status: 'published', isActive: true, maxAttempts: 3, folderId: 'f2',
          bestScore: 100, attempts: 1, state: 'done', timeSpentSeconds: 60, lastSubmissionAt: null },
        { exerciseId: 'e2', title: 'Moyenne', difficulty: 'medium', status: 'published', isActive: true, maxAttempts: 3, folderId: 'f1',
          bestScore: 50, attempts: 2, state: 'in_progress', timeSpentSeconds: 540, lastSubmissionAt: '2026-01-02T10:00:00Z' },
      ],
    }),
    createFolder: async (name, parentId) => ({ id: 'f3', name, parentId, position: 0, done: 0, total: 0, canEdit: true }),
    updateFolder: async (id, c) => ({ id, name: c.name ?? 'X', parentId: null, position: 0, done: 0, total: 0, canEdit: true }),
    deleteFolder: async () => ({ exercisesMoved: 0 }),
    placeExercise: async () => undefined,
    myProgress: async () => ({ summary, exercises: (await fakeLearning().tree()).exercises }),
    leaderboard: async () => ({
      rows: [
        { rank: 1, studentId: 's1', fullName: 'Bob Top', groupName: 'L1', points: 300, done: 3, attempted: 3, me: false },
        { rank: 2, studentId: 'u1', fullName: 'Ana Pierre', groupName: '', points: 150, done: 1, attempted: 2, me: true },
      ],
      me: { rank: 2, studentId: 'u1', fullName: 'Ana Pierre', groupName: '', points: 150, done: 1, attempted: 2, me: true },
    }),
    students: async () => [{ id: 's1', fullName: 'Bob Top', email: 'bob@x.co', status: 'active', groupName: 'L1', createdAt: null,
      lastActivityAt: new Date().toISOString(), lastSubmissionAt: null, ...summary }],
    student: async () => ({ student: { id: 's1', fullName: 'Bob Top', email: 'bob@x.co', status: 'active', groupName: 'L1', createdAt: null, lastActivityAt: null },
      summary, exercises: (await fakeLearning().tree()).exercises }),
    teachers: async () => [{ id: 't1', fullName: 'Prof Demo', email: 'p@x.co', status: 'active', groupName: '', createdAt: null, lastActivityAt: null,
      role: 'mentor', exercisesTotal: 3, published: 2, drafts: 1, archived: 0, submissionsReceived: 10, studentsReached: 4, averageScore: 80 }],
    ...over,
  }
}

export function makeTopic(over: Partial<Topic> = {}): Topic {
  return {
    id: 't1', title: 'Comment trier une liste ?', tags: ['python'], author: author(), exerciseId: null, createdAt: '2026-01-01T00:00:00Z',
    lastActivityAt: '2026-01-01T00:00:00Z', replyCount: 0, pinned: false, locked: false, hidden: false, solved: false, canEdit: true,
    canModerate: false, body: 'sorted ou sort ?', updatedAt: '2026-01-01T00:00:00Z', solutionId: null, canMarkSolution: true, replies: [], ...over,
  }
}

export class FakeCommunity implements CommunityRepository {
  topic_ = makeTopic()
  sent: string[] = []
  reports: string[] = []
  async topics() { return { count: 1, results: [this.topic_] } }
  async topic() { return structuredClone(this.topic_) }
  async createTopic(i: { title: string; body: string; tags: string[] }) { this.topic_ = makeTopic({ ...i, id: 'new' }); return this.topic_ }
  async updateTopic(_id: string, i: { title: string; body: string; tags: string[] }) { this.topic_ = { ...this.topic_, ...i }; return this.topic_ }
  async deleteTopic() {}
  async moderate(_id: string, c: object) { this.topic_ = { ...this.topic_, ...c }; return this.topic_ }
  async markSolution(_id: string, replyId: string | null) { this.topic_ = { ...this.topic_, solutionId: replyId, solved: !!replyId }; return this.topic_ }
  async reply(_topicId: string, body: string) {
    const r: Reply = { id: `r${this.topic_.replies.length + 1}`, author: author({ fullName: 'Prof Demo', role: 'mentor' }), body,
      createdAt: '2026-01-01T00:00:00Z', updatedAt: '2026-01-01T00:00:00Z', hidden: false, canEdit: true }
    this.topic_ = { ...this.topic_, replies: [...this.topic_.replies, r], replyCount: this.topic_.replyCount + 1 }
    return r
  }
  async editReply(id: string, body: string) { const r = this.topic_.replies.find((x) => x.id === id)!; r.body = body; return r }
  async deleteReply() {}
  async hideReply(id: string, hidden: boolean) { const r = this.topic_.replies.find((x) => x.id === id)!; r.hidden = hidden; return r }
  async thread() {
    return { exercise: { id: 'e1', title: 'Somme' }, student: author(), teacher: author({ id: 't1', fullName: 'Prof Demo', role: 'mentor' }),
      messages: this.sent.map((c, i) => ({ id: `m${i}`, author: author(), mine: true, content: c, sentAt: '2026-01-01T00:00:00Z', readAt: null })) }
  }
  async send(_e: string, content: string) {
    this.sent.push(content)
    return { id: 'm', author: author(), mine: true, content, sentAt: '2026-01-01T00:00:00Z', readAt: null }
  }
  async inbox() {
    return [{ exerciseId: 'e1', exercise: 'Somme', student: author(), unread: 2, lastMessage: 'Bonjour', lastAuthor: author({ fullName: 'Prof Demo' }),
      lastMine: false, lastAt: '2026-01-01T00:00:00Z' }]
  }
  async unread() { return 3 }
  spaces: Community[] = [{ id: 'c1', name: 'Python L1', slug: 'python-l1', description: 'Classe de L1', visibility: 'open', archived: false,
    memberCount: 3, topicCount: 1, createdAt: '2026-01-01T00:00:00Z', isMember: false, canManage: false,
    membershipStatus: null, manager: null, imageVersion: 0, pendingCount: 1, category: '', objective: '', rules: '',
    approvalStatus: 'approved', isPublished: true, rejectionReason: '', requestedBy: null, decidedBy: null, decidedAt: null,
    isOwner: false, canEditRequest: false }]
  requestsList: Community[] = []
  pending: { user: Author; requestedAt: string }[] = [{ user: author({ id: 'u7', fullName: 'Paul Demande' }), requestedAt: '2026-01-02T00:00:00Z' }]
  decisions: string[] = []
  images: string[] = []
  memberList: Author[] = [author()]
  async communities() { return structuredClone(this.spaces) }
  async community(id: string) { return structuredClone(this.spaces.find((c) => c.id === id)!) }
  async createCommunity(i: CommunityInput) {
    const c: Community = { ...this.spaces[0]!, ...i, id: `c${this.spaces.length + 1}`, archived: false, memberCount: 1, topicCount: 0,
      isMember: true, canManage: true, membershipStatus: 'approved', pendingCount: 0 }
    this.spaces.push(c)
    return c
  }
  async updateCommunity(id: string, i: CommunityInput) {
    const c = this.spaces.find((x) => x.id === id)!
    Object.assign(c, i)
    return c
  }
  async deleteCommunity(id: string) { this.spaces = this.spaces.filter((c) => c.id !== id) }
  async join(id: string) {
    const c = this.spaces.find((x) => x.id === id)!
    c.membershipStatus = 'pending'
    return 'pending' as const
  }
  async requests() { return this.pending }
  async creationRequests() { return structuredClone(this.requestsList) }
  async submitRequest(i: CommunityRequestInput) {
    const c: Community = { ...this.spaces[0]!, ...i, id: `r${this.requestsList.length + 1}`, slug: 'req', approvalStatus: 'pending',
      isPublished: false, isOwner: true, canEditRequest: true, isMember: true, canManage: false, membershipStatus: 'approved' }
    this.requestsList.push(c)
    return c
  }
  async updateRequest(id: string, i: CommunityRequestInput) {
    const c = this.requestsList.find((x) => x.id === id) ?? this.requestsList[0]!
    Object.assign(c, i)
    return c
  }
  async decideCreation(id: string, approve: boolean, reason?: string) {
    const c = this.requestsList.find((x) => x.id === id) ?? this.requestsList[0]!
    c.approvalStatus = approve ? 'approved' : 'rejected'
    c.isPublished = approve
    c.rejectionReason = approve ? '' : (reason ?? '')
    return c
  }
  async decide(_id: string, userId: string, approve: boolean) {
    this.decisions.push(`${userId}:${approve}`)
    this.pending = this.pending.filter((p) => p.user.id !== userId)
    return approve ? ('approved' as const) : ('rejected' as const)
  }
  async setImage(_id: string, dataUrl: string) { this.images.push(dataUrl) }
  async leave(id: string) { this.spaces.find((c) => c.id === id)!.isMember = false }
  async members() { return this.memberList }
  async addMember(_id: string, email: string) { const a = author({ id: 'u9', fullName: email }); this.memberList.push(a); return a }
  async removeMember() {}
  async report(type: string, id: string, reason: string) { this.reports.push(`${type}:${id}:${reason}`) }
}

export function makeProject(over: Partial<Project> = {}): Project {
  return {
    id: 'p1', title: 'Gestion de notes', summary: 'Suivre ses notes.', tech: ['Python'], status: 'published', hidden: false,
    owner: author(), starCount: 1, feedbackCount: 0, starred: false, updatedAt: '2026-01-01T00:00:00Z', canEdit: false, canModerate: false,
    repoUrl: 'https://github.com/demo/notes', demoUrl: 'javascript:alert(1)', description: 'Détails', createdAt: '2026-01-01T00:00:00Z',
    feedback: [], ...over,
  }
}

export class FakeProjects implements ProjectsRepository {
  p = makeProject()
  async list() { return { count: 1, results: [this.p] } }
  async get() { return structuredClone(this.p) }
  async create(i: { title: string; summary: string }) { this.p = makeProject({ ...i, id: 'p2', status: 'draft', canEdit: true }); return this.p }
  async update(_id: string, i: { title: string }) { this.p = { ...this.p, ...i }; return this.p }
  async remove() {}
  async publish(_id: string, published: boolean) { this.p = { ...this.p, status: published ? 'published' : 'draft' }; return this.p }
  async hide(_id: string, hidden: boolean) { this.p = { ...this.p, hidden }; return this.p }
  async star() { this.p = { ...this.p, starred: !this.p.starred, starCount: this.p.starCount + (this.p.starred ? -1 : 1) }; return { starred: this.p.starred, starCount: this.p.starCount } }
  async addFeedback(_id: string, body: string) {
    const f = { id: 'f1', author: author(), body, createdAt: '2026-01-01T00:00:00Z', canDelete: true }
    this.p = { ...this.p, feedback: [...this.p.feedback, f] }
    return f
  }
  async deleteFeedback() {}
}

export function fakeAdmin(over: Partial<AdminRepository> = {}): AdminRepository {
  let approval = false
  return {
    dashboard: async () => ({
      usersByRole: { student: 12, mentor: 2, admin: 1 }, usersByStatus: { active: 14, pending: 1 }, exercisesByStatus: { published: 5 },
      submissionsTotal: 40, submissions7d: 9, averageScore7d: 72.5, activeToday: 6, onlineNow: 2, topics: 3, projectsPublished: 2, openReports: 1, djangoAdmin: true,
      dailySubmissions: [{ day: '2026-01-01', count: 2 }, { day: '2026-01-02', count: 7 }],
    }),
    reports: async () => [{ id: 'r1', targetType: 'topic', targetId: 't1', reason: 'Spam', status: 'open', createdAt: '2026-01-01T00:00:00Z',
      resolvedAt: null, note: '', content: { excerpt: 'Achetez maintenant', author: 'Spammeur', link: '/communaute/t1', hidden: false } }],
    resolve: async (id, decision) => ({ id, targetType: 'topic', targetId: 't1', reason: 'Spam', status: decision === 'hide' ? 'resolved' : 'dismissed',
      createdAt: '2026-01-01T00:00:00Z', resolvedAt: '2026-01-01T00:00:00Z', note: '', content: null }),
    audit: async () => ({ count: 1, results: [{ createdAt: '2026-01-01T00:00:00Z', actorEmail: 'root@x.co', action: 'user.role', targetType: 'user', targetId: 'u1', detail: 'ana -> mentor' }] }),
    settings: async () => ({ requireRegistrationApproval: approval }),
    saveSettings: async (v) => { approval = v.requireRegistrationApproval; return v },
    preview: async () => ({
      exercises: [{ key: 'a#calc', path: 'a', folderPath: ['Cours'], title: 'Calcul', shortDescription: '', instructions: '1. Faire', difficulty: 'easy',
        maxAttempts: 3, studentFilename: 'calc.py', starterCode: '', starterSource: null, hasSolution: true, generated: true,
        tests: [{ path: 'a/test_calc.py', name: 'test_calc', visibility: 'public', weight: 1, format: 'pytest', testCount: 2 }], warnings: ['Consigne générée'] }],
      folders: ['Cours'], warnings: [], filesRead: 3,
    }),
    apply: async (_s, choices) => Object.entries(choices).filter(([, c]) => c.include).map(([, c]) => ({ id: 'x1', title: c.title, tests: 1, status: 'draft' as const, verified: null, message: '' })),
    metadata: async () => ({
      metadata: { title: 'Additionner deux nombres', description: 'Écrire addition(a, b).', instructions: ['Crée m.py.', 'Écris addition(a, b).'],
        difficulty: 'BEGINNER', hints: ['Pense à l’opérateur +.', 'Renvoie le résultat.'], missing: [] },
      appDifficulty: 'easy', source: 'ai', warnings: ['« addition » à vérifier'], filesUsed: ['test_exercice.py'],
    }),
    generate: async () => ({ title: 'Additionner deux nombres', description: 'Écrire addition.', instructions: '1. Crée le fichier m.py.',
      starterCode: 'def addition(a, b):\n    pass\n', studentFilename: 'm.py', testCount: 1, reviewReasons: [], needsReview: false }),
    ...over,
  }
}

export const featureDeps = (o: { learning?: LearningRepository; community?: CommunityRepository; projects?: ProjectsRepository; admin?: AdminRepository } = {}) => ({
  learning: makeLearningUseCases(o.learning ?? fakeLearning()),
  community: makeCommunityUseCases(o.community ?? new FakeCommunity()),
  projects: makeProjectsUseCases(o.projects ?? new FakeProjects()),
  admin: makeAdminUseCases(o.admin ?? fakeAdmin()),
})
