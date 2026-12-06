import type { Page } from '@/features/identity/domain/user'

import type {
  AuditEntry, CreatedExercise, Dashboard, Generated, ImportChoice, ImportFile, ImportPreview, MetadataResult, ReportItem,
} from '../domain/admin'

export interface ImportSource {
  files: ImportFile[]
  zipBase64?: string | null
}

export interface AdminRepository {
  dashboard(): Promise<Dashboard>
  reports(status: string): Promise<ReportItem[]>
  resolve(id: string, decision: 'hide' | 'dismiss', note: string): Promise<ReportItem>
  audit(action: string, offset: number): Promise<Page<AuditEntry>>
  settings(): Promise<{ requireRegistrationApproval: boolean }>
  saveSettings(value: { requireRegistrationApproval: boolean }): Promise<{ requireRegistrationApproval: boolean }>
  preview(source: ImportSource): Promise<ImportPreview>
  apply(source: ImportSource, choices: Record<string, ImportChoice>, parentFolderId: string | null, publish: boolean): Promise<CreatedExercise[]>
  generate(content: string, path: string, hidden: boolean): Promise<Generated>
  metadata(source: ImportSource, exercisePath: string, force: boolean): Promise<MetadataResult>
}
