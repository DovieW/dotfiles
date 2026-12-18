// Use on an authorized content page after sign-in.
export default async ({page, input}) => {
  const rows = page.locator(input?.selector || 'h1,h2');
  await rows.first().waitFor({state: 'attached', timeout: 10000});
  return rows.evaluateAll(elements => elements.slice(0, 15).map(
    el => el.textContent.trim().slice(0, 160)));
};
