import { Orbit, Globe2, Telescope, ChartNoAxesCombined, BookOpen } from 'lucide-react';

export const destinations = [
  {
    key: 'exoplanets', path: '/exoplanets', defaultPath: '/exoplanets/catalog', name: 'Exoplanet Explorer', Icon: Orbit,
    description: 'Explore possible planets and see how a dip in starlight can reveal them.',
    tools: [
      { path: 'catalog', name: 'Exoplanet Catalog', description: 'Browse planet candidates and open their observatory pages.' },
      { path: 'catalog/:id', name: 'Candidate Observatory', description: 'Inspect the evidence for a selected candidate.' },
      { path: 'light-curves', name: 'Light Curve Lab', description: 'Examine how stellar brightness changes over time.' },
      { path: 'ai-lab', name: 'AI Analysis Lab', description: 'Review model-assisted analysis of transit signals.' },
    ],
  },
  {
    key: 'earth', path: '/earth', defaultPath: '/earth/gallery', name: 'Earth Observation', Icon: Globe2,
    description: 'View Earth from orbit and investigate how landscapes change over time.',
    tools: [
      { path: 'gallery', name: 'Satellite Gallery', description: 'Browse satellite scenes and run reference change detection.' },
      { path: 'change-detection', name: 'Compare images', description: 'Compare imagery across observation dates.' },
    ],
  },
  {
    key: 'research', path: '/research', defaultPath: '/research/assistant', name: 'Research Center', Icon: Telescope,
    description: 'Explore Student Learning Cards and space mission apps, or investigate with Researcher RAG and citations.',
    tools: [
      { path: 'student', role: 'explorer', name: 'Student Cards & Mission', description: 'Explore Student Learning Cards and run interactive space mission applications.' },
      { path: 'assistant', name: 'Ask NVIP', description: 'Ask questions about the curated reference collection and inspect cited source papers.' },
      { path: 'literature', name: 'Scientific Literature', description: 'Search reference passages, look up published articles, and inspect corpus coverage.' },
      { path: 'workspaces', name: 'Research workspaces', description: 'Discuss findings and share links with invited colleagues.' },
    ],
  },
  {
    key: 'analytics', path: '/analytics', defaultPath: '/analytics/scientific', name: 'Analytics & Insights', Icon: ChartNoAxesCombined,
    description: 'Explore multi-domain scientific snapshots or analyze CSV and Parquet datasets in your browser.',
    tools: [
      { path: 'scientific', name: 'Scientific Analytics', description: 'Inspect exoplanet, planetary, space-weather, NEO, and Earth observation datasets.' },
      { path: 'builder', name: 'Dashboard Builder', description: 'Import CSV or Parquet datasets, inspect quality, and build interactive charts.' },
    ],
  },
];

export const methodology = {
  key: 'methodology', path: '/methodology', name: 'Behind the Science', Icon: BookOpen,
  description: 'Architecture, data engineering pipelines, AI methodology, and verification.',
};
