import { createContext } from 'react';

export const AuthContext = createContext(null);
export const roles = {
  explorer: {
    label: 'Explorer',
    description: 'Explore exoplanet candidates, classify transit features, compare Earth imagery, ask NVIP and search the Student literature library.',
  },
  researcher: {
    label: 'Researcher',
    description: 'Investigate light curves, use advanced AI tools, compare Earth imagery, collaborate privately and build scientific dashboards.',
  },
};
