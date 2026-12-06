export const roleFeatures = {
  explorer: ['Exoplanet Catalog & profiles', 'Transit Feature Classification', 'Full Earth Observation', 'Ask NVIP & Student literature'],
  researcher: ['Light Curve Lab & full AI Analysis', 'Both Scientific Literature modes', 'Private Research Workspaces', 'Scientific Analytics & Dashboard Builder'],
};

export const roleCapabilities = {
  explorer: {
    includedTitle: 'Your access',
    included: [
      { title: 'Exoplanet Candidate Catalog and candidate profiles', detail: 'Browse Kepler and TESS candidate records, measurements, and mission dispositions.' },
      { title: 'Transit Feature Classification', detail: 'Classify planetary transit measurements in AI Analysis Lab.' },
      { title: 'Full Earth Observation', detail: 'Browse satellite imagery, compare scenes across dates, choose models, and export results.' },
      { title: 'Ask NVIP', detail: 'Investigate scientific questions with grounded citations, follow-up turns, and voice playback.' },
      { title: 'Student Scientific Literature', detail: 'Search the curated public reference library and inspect source provenance.' },
    ],
    excludedTitle: 'Researcher-exclusive features',
    excluded: [
      { title: 'Light Curve Lab', detail: 'Light curve uploads, Transit Simulator, and scientific light-curve sonification.' },
      { title: 'Light Curve Image Classification', detail: 'Phase-folded transit image classification in AI Analysis Lab.' },
      { title: 'Research Prioritization', detail: 'Multi-factor candidate follow-up scoring in AI Analysis Lab.' },
      { title: 'Researcher Scientific Literature', detail: 'Live Crossref publication search alongside reference passages.' },
      { title: 'Research Workspaces', detail: 'Create or join private invite-only rooms, manage invitations, and post messages.' },
      { title: 'Analytics & Insights', detail: 'Scientific Analytics across all seven domains, Dashboard Builder, and CSV/Parquet workflows.' },
    ],
  },
  researcher: {
    includedTitle: 'Included Researcher access',
    included: [
      { title: 'All Explorer capabilities', detail: 'Candidate Catalog and profiles, Transit Feature Classification, full Earth Observation, Ask NVIP, and Student literature.' },
      { title: 'Full stellar photometry and Light Curve Lab', detail: 'Upload CSV or Parquet photometry, use the interactive Transit Simulator, and listen with sonification.' },
      { title: 'All AI Analysis Lab methods', detail: 'Run both Transit Feature Classification and phase-folded Light Curve Image Classification.' },
      { title: 'Research Prioritization', detail: 'Score candidate measurements for scientific follow-up in AI Analysis Lab.' },
      { title: 'Both Scientific Literature modes', detail: 'Use Student reference passages plus live Crossref Researcher publication search.' },
      { title: 'Research Workspaces', detail: 'Create or join private invite-only rooms with expiring invitations and role-verified team threads.' },
      { title: 'Scientific Analytics', detail: 'Explore precomputed cohorts across exoplanets, confirmed planets, photometry, NeoWs, DONKI, Earth, and research.' },
      { title: 'Dashboard Builder and CSV/Parquet workflows', detail: 'Profile local CSV and Apache Parquet datasets in-browser, filter cohorts, build Plotly charts, and export locally.' },
    ],
    excluded: [],
  },
};
