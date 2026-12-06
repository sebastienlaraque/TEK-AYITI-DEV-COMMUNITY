import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// Pages chargées à la demande (React.lazy) : sous charge, le premier rendu peut dépasser 1 s.
configure({ asyncUtilTimeout: 4000 })

afterEach(() => cleanup())
