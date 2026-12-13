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

  it('renders section headings, lists and tables', () => {
    const text = '### Description\nÉcrivez `f`.\n\n### Consignes\n- un\n- deux\n1. a\n2. b\n\n| Type | Résultat |\n|---|---|\n| `int` | `"integer"` |'
    const { container } = render(<RichText text={text} />)
    expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Description', 'Consignes'])
    expect(container.querySelectorAll('ul > li')).toHaveLength(2)
    expect(container.querySelectorAll('ol > li')).toHaveLength(2)
    expect(container.querySelectorAll('th')).toHaveLength(2)
    expect(container.querySelectorAll('td code')[1]?.textContent).toBe('"integer"')
  })
})
