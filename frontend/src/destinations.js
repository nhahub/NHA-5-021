import { Orbit, Globe2, Telescope, ChartNoAxesCombined, BookOpen } from 'lucide-react';

export const destinations = [
  {
    key: 'exoplanets', path: '/exoplanets', name: 'Exoplanet Explorer', Icon: Orbit,
    description: 'Explore planet candidates, stellar light curves, and the evidence behind transit detection.',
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
      { path: 'change-detection', name: 'Change Detection Lab', description: 'Compare imagery across observation dates.' },
    ],
  },
  {
    key: 'research', path: '/research', name: 'Research Center', Icon: Telescope,
    description: 'Investigate scientific questions and trace the literature behind them.',
    tools: [
      { path: 'assistant', name: 'Ask NVIP', description: 'Source-grounded scientific questions are planned. Question answering is unavailable in this release.' },
      { path: 'literature', name: 'Scientific Literature', description: 'A curated reference corpus has been prepared. Search and document retrieval are unavailable in this release.' },
    ],
  },
  {
    key: 'analytics', path: '/analytics', name: 'Analytics & Insights', Icon: ChartNoAxesCombined,
    description: 'Review patterns across observations and compare scientific results.',
  },
];

export const methodology = {
  key: 'methodology', path: '/methodology', name: 'Behind the Science', Icon: BookOpen,
  description: 'Learn how NVIP connects scientific datasets, processing pipelines, and AI models.',
};
