import { type ReactElement, cloneElement, useId } from 'react'

interface FormFieldProps {
  label: string
  error?: string | undefined
  hint?: string | undefined
  children: ReactElement<Record<string, unknown>>
}

/** Associe libellé, aide et erreur au champ (aria-describedby, aria-invalid). */
export function FormField({ label, error, hint, children }: FormFieldProps) {
  const id = useId()
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') || undefined
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-semibold text-heading">
        {label}
      </label>
      {cloneElement(children, { id, 'aria-invalid': error ? true : undefined, 'aria-describedby': describedBy })}
      {hint && !error && (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="text-xs font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  )
}
