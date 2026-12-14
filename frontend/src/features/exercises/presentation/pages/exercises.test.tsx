import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { EX_ID, FakeExercisesRepository } from '@/test/fake-exercises'
import { FakeIdentityRepository, makeUser } from '@/test/fake-identity'
import { renderApp } from '@/test/render'

const student = () => new FakeIdentityRepository(makeUser())
const teacher = () => new FakeIdentityRepository(makeUser({ role: 'mentor', fullName: 'Prof Jean' }))

async function typeCode(code: string) {
  const editor = await screen.findByLabelText('calc.py')
  await userEvent.clear(editor)
  await userEvent.type(editor, code)
}

describe('student exercise flow', () => {
  it('lists exercises in the catalog', async () => {
    renderApp('/exercices', student())
    expect(await screen.findByRole('heading', { name: 'Calculer un total' })).toBeInTheDocument()
    expect(screen.getByText('Facile')).toBeInTheDocument()
  })

  it('runs visible tests locally and reports to the teacher', async () => {
    const { exercises } = renderApp(`/exercices/${EX_ID}`, student())
    await typeCode('def total(a, b):{enter}return a + b')
    await userEvent.click(screen.getByRole('button', { name: /exécuter/i }))
    expect(await screen.findByText(/résultat de l’exécution/i)).toBeInTheDocument()
    expect(screen.getByText('test_total')).toBeInTheDocument()
    await waitFor(() => expect(exercises.calls).toContain('run:1/1'))
  })

  it('submits, shows the graded result and hidden test count, then runs out of attempts', async () => {
    renderApp(`/exercices/${EX_ID}`, student())
    await screen.findByLabelText('calc.py')
    await userEvent.click(screen.getByRole('button', { name: /^soumettre$/i }))
    expect(await screen.findByText(/tests cachés : 1 \/ 2/i)).toBeInTheDocument()
    expect(await screen.findByText('1 / 2 tentatives')).toBeInTheDocument()
    expect(screen.getByText('Pensez aux cas limites.')).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: /^soumettre$/i }))
    await waitFor(() => expect(screen.getByRole('button', { name: /^soumettre$/i })).toBeDisabled())
  })

  it('locks the workspace after a final submission', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    renderApp(`/exercices/${EX_ID}`, student())
    await typeCode('def total(a, b):{enter}return a + b')
    await userEvent.click(screen.getByRole('button', { name: /soumission finale/i }))
    expect(await screen.findByText(/solution soumise et verrouillée/i)).toBeInTheDocument()
    expect(screen.getByText(/bravo/i)).toBeInTheDocument() // le résultat reste affiché après le verrouillage
    expect(screen.getByLabelText('calc.py')).toHaveAttribute('readonly')
  })

  it('reveals hints one at a time', async () => {
    renderApp(`/exercices/${EX_ID}`, student())
    await userEvent.click(await screen.findByRole('button', { name: /afficher un indice/i }))
    expect(screen.getByText('Pensez à return')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /afficher un indice/i })).not.toBeInTheDocument()
  })

  it('keeps teachers out of the student workspace', async () => {
    const { router } = renderApp(`/exercices/${EX_ID}`, teacher())
    await waitFor(() => expect(router.state.location.pathname).toBe('/tableau-de-bord'))
  })
})

describe('teacher exercise management', () => {
  it('creates an exercise, cannot publish without tests, then publishes after adding one', async () => {
    const repo = new FakeExercisesRepository()
    const { router } = renderApp('/gestion/exercices/nouveau', teacher(), repo)
    await userEvent.type(await screen.findByLabelText('Titre'), 'Somme de deux nombres')
    await userEvent.clear(screen.getByLabelText(/fichier de l’étudiant/i))
    await userEvent.type(screen.getByLabelText(/fichier de l’étudiant/i), 'somme.py')
    await userEvent.click(screen.getByRole('button', { name: /créer l’exercice/i }))
    await waitFor(() => expect(router.state.location.pathname).toMatch(/^\/gestion\/exercices\/[0-9a-f-]+$/))
    // « Publier » apparaît en haut et à côté d'« Enregistrer » tant que l'exercice n'est pas publié.
    expect(await screen.findAllByRole('button', { name: /^publier$/i })).toHaveLength(2)
    await userEvent.click(screen.getAllByRole('button', { name: /^publier$/i })[1]!)
    expect(await screen.findByText(/au moins un fichier de test/i)).toBeInTheDocument()

    await userEvent.type(screen.getAllByLabelText('Nom').at(-1)!, 'Tests de base')
    await userEvent.click(screen.getByRole('button', { name: /ajouter un fichier de test/i }))
    await waitFor(() => expect(repo.tests).toHaveLength(1))
    await userEvent.click(screen.getAllByRole('button', { name: /^publier$/i })[0]!)
    await waitFor(() => expect(repo.managed[0]?.status).toBe('published'))

    // Exercice publié : plus de bouton « Publier », et l'enregistrement confirme que la version est en ligne.
    expect(await screen.findByText(/pas besoin de republier/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^publier$/i })).toBeNull()
    await userEvent.type(screen.getByLabelText('Titre'), ' (v2)')
    await userEvent.click(screen.getByRole('button', { name: /^enregistrer$/i }))
    expect(await screen.findByText(/les étudiants voient déjà la nouvelle version/i)).toBeInTheDocument()
  })

  it('generates a structured sheet from a test and applies it to the exercise', async () => {
    const repo = new FakeExercisesRepository()
    const { router } = renderApp('/gestion/exercices/nouveau', teacher(), repo)
    await userEvent.type(await screen.findByLabelText('Titre'), 'Brouillon')
    await userEvent.click(screen.getByRole('button', { name: /créer l’exercice/i }))
    await waitFor(() => expect(router.state.location.pathname).toMatch(/^\/gestion\/exercices\/[0-9a-f-]+$/))
    await userEvent.type((await screen.findAllByLabelText('Nom')).at(-1)!, 'Tests de base')
    await userEvent.click(screen.getByRole('button', { name: /ajouter un fichier de test/i }))
    // la fiche est générée automatiquement après l’insertion du test
    expect(await screen.findByText(/fiche générée à partir du test/i)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /appliquer à l’exercice/i }))
    expect(screen.getByLabelText('Titre')).toHaveValue('Calculer la somme')
  })
})
