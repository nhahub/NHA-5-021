import { validateDatasetFile } from './csv.js';

export function createWorkerController(createWorker, notify) {
  let current = null;
  let pending = null;
  let queued = null;
  let nextId = 0;

  function stop() {
    const worker = current;
    current = pending = queued = null;
    worker?.terminate();
  }

  function reset(phase = 'idle') {
    stop();
    notify({ phase });
  }

  function fail(message) {
    stop();
    notify({ phase: 'error', message });
  }

  function send(request) {
    pending = request;
    try {
      current.postMessage(request);
    } catch {
      fail('The browser could not pass the file or settings to the worker. Try again.');
    }
  }

  function importFile(file) {
    stop();
    try {
      validateDatasetFile(file);
    } catch (error) {
      fail(error.message);
      return;
    }
    try {
      const worker = createWorker();
      current = worker;
      worker.onmessage = ({ data }) => {
        if (worker !== current || data.id !== pending?.id) return;
        const { operation, settings } = pending;
        pending = null;
        if (queued) {
          const latest = queued;
          queued = null;
          send(latest);
        } else if (data.error && ['analyze', 'categories', 'csv'].includes(operation)) {
          notify({ phase: 'error', operation, message: data.error });
        } else if (data.error) {
          fail(data.error);
        } else {
          notify({ phase: 'ready', operation, settings, ...data.result });
        }
      };
      worker.onerror = (event) => {
        event.preventDefault?.();
        if (worker === current) fail('The browser could not run the dataset worker. Try again or reload the page.');
      };
      worker.onmessageerror = () => {
        if (worker === current) fail('The browser could not read the worker result. Try again.');
      };
      notify({ phase: 'working', operation: 'import' });
      send({ id: ++nextId, operation: 'import', file });
    } catch {
      fail('This browser could not start a local dataset worker.');
    }
  }

  return {
    importFile, reset, reject: fail, dispose: stop,
    analyze(settings) {
      if (!current || pending) return;
      notify({ phase: 'working', operation: 'analyze' });
      send({ id: ++nextId, operation: 'analyze', settings });
    },
    lookupCategories(settings) {
      if (!current || pending) return;
      notify({ phase: 'working', operation: 'categories', settings });
      send({ id: ++nextId, operation: 'categories', settings });
    },
    exportCsv(revision) {
      if (!current || pending) return;
      notify({ phase: 'working', operation: 'csv' });
      send({ id: ++nextId, operation: 'csv', settings: { revision } });
    },
    reprofile(settings) {
      if (!current) return;
      const request = { id: ++nextId, operation: 'profile', settings };
      notify({ phase: 'working', operation: 'profile' });
      if (pending) queued = request;
      else send(request);
    },
  };
}
