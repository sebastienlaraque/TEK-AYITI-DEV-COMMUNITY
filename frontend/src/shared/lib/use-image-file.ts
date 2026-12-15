import { useState, type ChangeEvent } from 'react'
import { useTranslation } from 'react-i18next'

/** Formats d'image acceptés pour l'avatar et l'image de communauté (valeur de l'attribut `accept`). */
export const IMAGE_ACCEPT = 'image/png,image/jpeg,image/webp,image/gif'
export const IMAGE_MAX_BYTES = 2 * 1024 * 1024

const IMAGE_TYPE = /^image\/(png|jpeg|webp|gif)$/

/**
 * Contrôle d'un fichier image choisi par l'utilisateur (format, 2 Mo max) puis lecture en data URL.
 * Renvoie le gestionnaire `onChange` de l'input et l'erreur locale éventuelle.
 */
export function useImageFile(onDataUrl: (dataUrl: string) => void) {
  const { t } = useTranslation()
  const [error, setError] = useState<string | null>(null)
  const onChange = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null)
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!IMAGE_TYPE.test(file.type)) return setError(t('profile.avatarFormat'))
    if (file.size > IMAGE_MAX_BYTES) return setError(t('profile.avatarTooBig'))
    const reader = new FileReader()
    reader.onload = () => onDataUrl(String(reader.result))
    reader.readAsDataURL(file)
  }
  return { error, onChange }
}
