import { decodeCsv, parseCsv, validateCsvFile } from './csv.js';
import { prepareDataset, profileDataset } from './profiling.js';
import { prepareAnalysis } from './analysis.js';
import { categoryOptions, profileCohort, selectCohort } from './filters.js';
import { filteredCsv } from './exports.js';

// Each worker holds a single authoritative dataset for the lifetime of this session.
export function createWorkerSession() {
  let dataset;
  let fileInfo;
  let profile;
  let activeSettings;
  let selected;
  let revision = 0;
  return async function run({ operation, file, settings }) {
    if (operation === 'import') {
      dataset = undefined;
      validateCsvFile(file);
      const text = decodeCsv(await file.arrayBuffer());
      dataset = prepareDataset(parseCsv(text));
      fileInfo = { name: file.name, size: file.size };
    } else if (!dataset) {
      throw new Error('Choose a CSV file before profiling.');
    } else if (operation === 'analyze') {
      const filters = settings?.filters ?? [];
      const key = JSON.stringify(filters);
      if (!selected || selected.key !== key) {
        const cohort = selectCohort(dataset, profile, filters, activeSettings?.tokens);
        const selectedProfile = filters.length ? profileCohort(cohort, profile, activeSettings?.tokens) : profile;
        selected = { key, cohort, profile: selectedProfile, plan: prepareAnalysis(cohort, selectedProfile, activeSettings?.tokens) };
      }
      const analysis = settings?.charts ? selected.plan.customize(settings.charts) : selected.plan.recommend();
      selected.revision = ++revision;
      return { analysis, revision, selectedProfile: filters.length ? selected.profile : null };
    } else if (operation === 'categories') {
      return { options: categoryOptions(dataset, profile, activeSettings?.tokens, settings) };
    } else if (operation === 'csv') {
      if (!selected || selected.revision !== settings.revision) throw new Error('Refresh the dashboard before exporting.');
      return { csv: filteredCsv(selected.cohort, profile, activeSettings?.tokens) };
    } else if (operation !== 'profile') {
      throw new Error('Unsupported dataset operation.');
    }
    const nextProfile = profileDataset(dataset, settings);
    selected = undefined;
    activeSettings = settings;
    profile = nextProfile;
    return { file: fileInfo, profile };
  };
}
