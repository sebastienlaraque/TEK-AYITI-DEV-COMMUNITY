import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { selectClass } from '@/shared/ui/page-header'

import type { CommunityInput } from '../domain/community'

type BaseValue = Pick<CommunityInput, 'name' | 'description' | 'visibility'>

interface CommunityFieldsProps {
  value: BaseValue
  errors: Record<string, string | undefined>
  onChange: (patch: Partial<BaseValue>) => void
  /** Champs propres à l'écran, insérés après le nom. */
  afterName?: ReactNode
  /** Champs propres à l'écran, insérés après la description. */
  afterDescription?: ReactNode
}

/** Champs communs (nom, description, visibilité) du formulaire d'espace et de la demande de création. */
export function CommunityFields({ value, errors, onChange, afterName, afterDescription }: CommunityFieldsProps) {
  const { t } = useTranslation()
  return (
    <>
      <FormField label={t('spaces.name')} error={errors.name}>
        <Input value={value.name} maxLength={80} onChange={(e) => onChange({ name: e.target.value })} />
      </FormField>
      {afterName}
      <FormField label={t('spaces.description')} error={errors.description}>
        <Textarea rows={3} maxLength={500} value={value.description} onChange={(e) => onChange({ description: e.target.value })} />
      </FormField>
      {afterDescription}
      <FormField label={t('spaces.visibility')} hint={t(`spaces.visibilityHelp.${value.visibility}`)}>
        <select className={`${selectClass} w-full`} value={value.visibility}
          onChange={(e) => onChange({ visibility: e.target.value as CommunityInput['visibility'] })}>
          <option value="open">{t('spaces.open')}</option>
          <option value="closed">{t('spaces.closed')}</option>
        </select>
      </FormField>
    </>
  )
}
