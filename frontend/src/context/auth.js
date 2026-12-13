import { createContext } from 'react';

export const AuthContext = createContext(null);
export const roles = {
  explorer: {
    label: 'Student',
    description: 'Explore exoplanet candidates, classify transit features, compare Earth imagery, learn with cited cards and plan lunar mission supplies.',
  },
  researcher: {
    label: 'Researcher',
    description: 'Investigate light curves, use advanced AI tools, compare Earth imagery, collaborate privately and build scientific dashboards.',
  },
};
