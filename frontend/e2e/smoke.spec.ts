import { expect, test, type Page } from '@playwright/test'

async function noHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  expect(overflow, 'débordement horizontal (px)').toBeLessThanOrEqual(0)
}

for (const [name, path, heading] of [
  ['accueil', '/', /apprendre à coder/i],
  ['connexion', '/connexion', /connexion/i],
  ['inscription', '/inscription', /créer un compte/i],
  ['mot de passe oublié', '/mot-de-passe-oublie', /mot de passe oublié/i],
] as const) {
  test(`${name} s'affiche sans débordement`, async ({ page }, info) => {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
    await expect(page.getByRole('img', { name: 'TEK-AYITI DevCommunity' }).first()).toBeVisible()
    await noHorizontalOverflow(page)
    await page.screenshot({ path: `test-results/shots/${info.project.name}-${name.replace(/\s/g, '-')}.png` })
  })
}

test('les routes protégées renvoient vers la connexion', async ({ page }) => {
  await page.goto('/tableau-de-bord')
  await expect(page).toHaveURL(/\/connexion$/)
})

test('le menu mobile s’ouvre', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'mobile uniquement')
  await page.goto('/')
  await page.getByRole('button', { name: 'Menu' }).click()
  await expect(page.locator('#menu-mobile').getByRole('link', { name: 'Connexion' })).toBeVisible()
})
