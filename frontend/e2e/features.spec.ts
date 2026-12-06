import { expect, test } from '@playwright/test'

/** Parcours, communauté, projets et messages avec les comptes de démo (HTTPS, comme student-exercise.spec.ts). */
const password = process.env.E2E_PASSWORD ?? ''

test.describe.configure({ mode: 'serial' })

test.describe('fonctionnalités communautaires (bout en bout)', () => {
  test.skip(!password, 'E2E_PASSWORD non défini')
  test.skip(({ isMobile }) => isMobile, 'un seul format suffit')
  test.setTimeout(90_000)

  test('un étudiant pose une question, le professeur répond', async ({ browser }) => {
    const title = `Question e2e ${Date.now()}`
    const student = await browser.newPage()
    await student.goto('/connexion')
    await student.getByLabel('Adresse e-mail').fill('etudiant.demo@tekayiti.local')
    await student.getByLabel('Mot de passe', { exact: true }).fill(password)
    await student.getByRole('button', { name: 'Se connecter' }).click()
    await expect(student.getByRole('heading', { name: /bonjour/i })).toBeVisible()
    await expect(student.getByText(/bientôt disponible/i)).toHaveCount(0)

    await student.goto('/parcours')
    await expect(student.getByRole('heading', { name: 'Parcours' })).toBeVisible()
    await student.goto('/palmares')
    await expect(student.getByRole('heading', { name: 'Palmarès' })).toBeVisible()

    await student.goto('/communaute/nouveau')
    await student.getByLabel('Titre').fill(title)
    await student.getByLabel('Détails').fill('Comment écrire une boucle for ?')
    await student.getByLabel('Étiquettes').fill('python, e2e')
    await student.getByRole('button', { name: 'Publier' }).click()
    await expect(student.getByRole('heading', { name: title })).toBeVisible()
    const topicUrl = student.url()

    const teacher = await browser.newPage()
    await teacher.goto('/connexion')
    await teacher.getByLabel('Adresse e-mail').fill('prof.demo@tekayiti.local')
    await teacher.getByLabel('Mot de passe', { exact: true }).fill(password)
    await teacher.getByRole('button', { name: 'Se connecter' }).click()
    await expect(teacher.getByRole('heading', { name: /bonjour/i })).toBeVisible()
    await teacher.goto(topicUrl)
    await teacher.getByLabel('Votre réponse').fill('for i in range(3): print(i)')
    await teacher.getByRole('button', { name: 'Répondre' }).click()
    await expect(teacher.getByText('for i in range(3): print(i)')).toBeVisible()
    await teacher.goto('/suivi')
    await expect(teacher.getByRole('heading', { name: 'Suivi des étudiants' })).toBeVisible()

    await student.reload()
    await expect(student.getByText('for i in range(3): print(i)')).toBeVisible()
    await student.getByRole('button', { name: 'Meilleure réponse' }).click()
    await expect(student.getByText('Meilleure réponse').first()).toBeVisible()
  })
})
