import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { Card } from '@/shared/ui/card'
import { Logo } from '@/shared/ui/logo'

export function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="mx-auto w-full max-w-md py-8 sm:py-16">
      <Card className="space-y-6 p-6 sm:p-8">
        <div className="space-y-2 text-center">
          <Link to="/" className="inline-block" aria-label="TEK-AYITI DevCommunity">
            <Logo variant="full" className="mx-auto h-24" />
          </Link>
          <h1 className="text-2xl font-extrabold tracking-tight">{title}</h1>
          {subtitle && <p className="text-sm text-muted-foreground">{subtitle}</p>}
        </div>
        {children}
      </Card>
      {footer && <div className="mt-4 text-center text-sm text-muted-foreground">{footer}</div>}
    </div>
  )
}
