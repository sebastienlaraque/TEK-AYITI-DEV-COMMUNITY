import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { RichText } from './rich-text'

describe('RichText', () => {
  it('renders inline code, paragraphs and code blocks without interpreting HTML', () => {
    const { container } = render(<RichText text={'Écrivez `f(x)`.\n\nBloc :\n```python\nprint(1)\n```\n<img src=x onerror=alert(1)>'} />)
    expect(screen.getByText('f(x)').tagName).toBe('CODE')
    expect(container.querySelector('pre')?.textContent).toBe('print(1)')
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelectorAll('p')).toHaveLength(3)
  })
})
