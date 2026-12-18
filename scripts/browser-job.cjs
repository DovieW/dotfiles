// Run trusted workspace code only. Exiting disconnects this client, leaving Chrome running.
const {chromium} = require(require('path').join(require('os').homedir(),
  '.local/share/dotfiles/playwright-cli/current/node_modules/playwright'));
const {pathToFileURL} = require('url');
const fs = require('fs');
(async () => {
  const job = JSON.parse(fs.readFileSync(0, 'utf8'));
  const browser = await chromium.connectOverCDP(job.endpoint, {timeout: 10000, noDefaults: true});
  const context = browser.contexts()[0];
  for (const page of context.pages()) {
    const cdp = await context.newCDPSession(page);
    const {targetInfo} = await cdp.send('Target.getTargetInfo');
    await cdp.detach();
    if (targetInfo.targetId !== job.target) continue;
    const script = await import(pathToFileURL(job.script).href);
    const result = await script.default({page, input: job.input});
    fs.writeFileSync(job.output, JSON.stringify(result ?? null), {mode: 0o600, flag: 'wx'});
    return;
  }
  throw Error('Missing tab');
})().then(() => process.exit(0), err => {
  console.error(err.name === 'TimeoutError' ? 'Timed out' : 'Browser job failed');
  process.exit(1);
});
