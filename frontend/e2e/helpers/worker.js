export async function observeDatasetWorker(page) {
  await page.addInitScript(() => {
    const BrowserWorker = window.Worker;
    window.Worker = class extends BrowserWorker {
      constructor(url, options) {
        super(url, options);
        if (!String(url).includes('dataset.worker.js')) return;
        const listener = Object.getOwnPropertyDescriptor(BrowserWorker.prototype, 'onmessage');
        Object.defineProperty(this, 'onmessage', {
          set(callback) {
            listener.set.call(this, (event) => {
              if (!window.holdDashboardReply) return callback(event);
              window.holdDashboardReply = false;
              window.releaseDashboardReply = () => {
                delete window.releaseDashboardReply;
                callback(event);
              };
            });
          },
        });
      }
    };
  });
}

export async function holdNextDatasetReply(page) {
  await page.evaluate(() => { window.holdDashboardReply = true; });
  return {
    wait: () => page.waitForFunction(() => Boolean(window.releaseDashboardReply)),
    release: () => page.evaluate(() => window.releaseDashboardReply()),
  };
}
