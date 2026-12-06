import type { ProjectInput } from '../domain/project'
import type { ProjectsRepository } from './ports'

export function makeProjectsUseCases(repo: ProjectsRepository) {
  const clean = (i: ProjectInput): ProjectInput => ({
    ...i, title: i.title.trim(), summary: i.summary.trim(), repoUrl: i.repoUrl.trim(), demoUrl: i.demoUrl.trim(),
    tech: i.tech.map((t) => t.trim()).filter(Boolean),
  })
  return {
    list: (params: { search?: string; tech?: string; mine?: boolean; offset?: number }) => repo.list(params),
    get: (id: string) => repo.get(id),
    save: (id: string | undefined, input: ProjectInput) => (id ? repo.update(id, clean(input)) : repo.create(clean(input))),
    remove: (id: string) => repo.remove(id),
    publish: (id: string, published: boolean) => repo.publish(id, published),
    hide: (id: string, hidden: boolean) => repo.hide(id, hidden),
    star: (id: string) => repo.star(id),
    addFeedback: (id: string, body: string) => repo.addFeedback(id, body.trim()),
    deleteFeedback: (id: string) => repo.deleteFeedback(id),
  }
}

export type ProjectsUseCases = ReturnType<typeof makeProjectsUseCases>
