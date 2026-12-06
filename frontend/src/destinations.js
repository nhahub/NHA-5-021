import { Orbit, Globe2, Telescope, ChartNoAxesCombined, BookOpen } from 'lucide-react';

export const destinations = [
  {
    key: 'exoplanets', path: '/exoplanets', name: 'Exoplanet Explorer', Icon: Orbit,
    description: 'Explore possible planets and see how a dip in starlight can reveal them.',
    tools: [
      { path: 'catalog', name: 'Exoplanet Catalog', description: 'Browse planet candidates and open their observatory pages.' },
      { path: 'catalog/:id', name: 'Candidate Observatory', description: 'Inspect the evidence for a selected candidate.' },
      { path: 'light-curves', name: 'Light Curve Lab', description: 'Examine how stellar brightness changes over time.' },
      { path: 'ai-lab', name: 'AI Analysis Lab', description: 'Review model-assisted analysis of transit signals.' },
    ],
  },
  {
    key: 'earth', path: '/earth', name: 'Earth Observation', Icon: Globe2,
    description: 'View Earth from orbit and investigate how landscapes change over time.',
    tools: [
      { path: 'gallery', name: 'Satellite Gallery', description: 'Browse satellite scenes by area of interest.' },
      { path: 'change-detection', name: 'Compare images', description: 'Compare imagery across observation dates.' },
    ],
  },
  {
    key: 'research', path: '/research', name: 'Research Center', Icon: Telescope,
    description: 'Ask questions about space or Earth and find the scientific sources behind the answers.',
    tools: [
      { path: 'assistant', name: 'Ask NVIP', description: 'Ask questions about the public reference collection and inspect the cited passages.' },
      { path: 'workspaces', name: 'Research workspaces', description: 'Discuss findings and share links with invited colleagues.' },
      { path: 'literature', name: 'Scientific Literature', description: 'Search reference passages and look up published articles.' },
    ],
  },
  {
    key: 'analytics', path: '/analytics', name: 'Analytics & Insights', Icon: ChartNoAxesCombined,
    description: 'Explore scientific summaries or turn your own CSV into charts in your browser.',
    tools: [
      { path: 'scientific', name: 'Scientific Analytics', description: 'Inspect scientific catalog snapshots, data completeness, and benchmark results.' },
      { path: 'builder', name: 'Dashboard Builder', description: 'Import a CSV, inspect data quality, and correct column types.' },
    ],
  },
];

export const methodology = {
  key: 'methodology', path: '/methodology', name: 'Behind the Science', Icon: BookOpen,
  description: 'Learn how NVIP connects scientific datasets, processing pipelines, and AI models.',
};
