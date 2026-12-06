import { camelize, query } from '@/shared/lib/camelize'
import { http } from '@/shared/lib/http'

import type { ProjectsRepository } from '../application/ports'
import type { ProjectInput } from '../domain/project'

const body = (i: ProjectInput) => ({ title: i.title, summary: i.summary, description: i.description, repo_url: i.repoUrl,
  demo_url: i.demoUrl, tech: i.tech })

export const httpProjectsRepository: ProjectsRepository = {
  list: async (p) => camelize(await http.get(`/projects/${query({ search: p.search, tech: p.tech, mine: p.mine, offset: p.offset })}`)),
  get: async (id) => camelize(await http.get(`/projects/${id}/`)),
  create: async (i) => camelize(await http.post('/projects/', body(i))),
  update: async (id, i) => camelize(await http.request(`/projects/${id}/`, 'PUT', body(i))),
  remove: (id) => http.request(`/projects/${id}/`, 'DELETE'),
  publish: async (id, published) => camelize(await http.post(`/projects/${id}/publish/`, { published })),
  hide: async (id, hidden) => camelize(await http.post(`/projects/${id}/hide/`, { hidden })),
  star: async (id) => camelize(await http.post(`/projects/${id}/star/`)),
  addFeedback: async (id, text) => camelize(await http.post(`/projects/${id}/feedback/`, { body: text })),
  deleteFeedback: (id) => http.request(`/projects/feedback/${id}/`, 'DELETE'),
}
