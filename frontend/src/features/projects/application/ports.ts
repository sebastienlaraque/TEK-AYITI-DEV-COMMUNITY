import type { Page } from '@/features/identity/domain/user'

import type { Feedback, Project, ProjectInput, ProjectSummary } from '../domain/project'

export interface ProjectsRepository {
  list(params: { search?: string; tech?: string; mine?: boolean; offset?: number }): Promise<Page<ProjectSummary>>
  get(id: string): Promise<Project>
  create(input: ProjectInput): Promise<Project>
  update(id: string, input: ProjectInput): Promise<Project>
  remove(id: string): Promise<void>
  publish(id: string, published: boolean): Promise<Project>
  hide(id: string, hidden: boolean): Promise<Project>
  star(id: string): Promise<{ starred: boolean; starCount: number }>
  addFeedback(id: string, body: string): Promise<Feedback>
  deleteFeedback(id: string): Promise<void>
}
