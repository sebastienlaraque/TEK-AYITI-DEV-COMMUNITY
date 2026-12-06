import { expect, test } from '@playwright/test'

/**
 * Parcours étudiant réel : Monaco, Pyodide (CDN) et correction par le service d'exécution.
 * Nécessite `scripts/seed.ps1` et E2E_PASSWORD = DEMO_PASSWORD. Les cookies Secure imposent le site en HTTPS
 * (tunnel) : E2E_BASE_URL=https://xxxx.trycloudflare.com.
 */
const password = process.env.E2E_PASSWORD ?? ''

test.describe.configure({ mode: 'serial' }) // même compte étudiant : jamais en parallèle

test.describe('exercice étudiant (bout en bout)', () => {
  test.skip(!password, 'E2E_PASSWORD non défini')
  test.skip(({ isMobile }) => isMobile, 'un seul format suffit : le quota de tentatives est partagé')
  test.setTimeout(120_000)

  test('exécuter dans le navigateur puis soumettre au serveur', async ({ page }) => {
    await page.goto('/connexion')
    await page.getByLabel('Adresse e-mail').fill('etudiant.demo@tekayiti.local')
    await page.getByLabel('Mot de passe', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Se connecter' }).click()
    await expect(page.getByRole('heading', { name: /bonjour fabienne/i })).toBeVisible()

    await page.goto('/exercices') // le menu est replié sur mobile
    await page.getByRole('heading', { name: /prix total/i }).click()
    const editor = page.locator('.monaco-editor').first()
    await expect(editor).toBeVisible({ timeout: 30_000 })
    await editor.click()
    await page.keyboard.press('Control+A')
    await page.keyboard.type('def calculate_total(price, quantity):\n    return price * quantity\n')

    await page.getByRole('button', { name: 'Exécuter' }).click()
    const runResult = page.locator('section[aria-live]').filter({ hasText: /résultat de l’exécution/i })
    await expect(runResult).toBeVisible({ timeout: 90_000 })
    await expect(runResult, await runResult.innerText()).toContainText(/exécution terminée — 2 \/ 2/i)

    await page.getByRole('button', { name: 'Soumettre', exact: true }).click()
    await expect(page.getByText(/tests cachés : 2 \/ 2/i)).toBeVisible({ timeout: 60_000 })
    await expect(page.getByText(/bravo, tous les tests sont réussis/i)).toBeVisible()
    await page.screenshot({ path: 'test-results/shots/exercice-soumis.png', fullPage: true })
  })
})
