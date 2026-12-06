import { createContext } from 'react';

export const AuthContext = createContext(null);
export const roles = {
  explorer: { label: 'Explorer', description: 'Educational and general scientific exploration.' },
  researcher: { label: 'Researcher', description: 'Advanced scientific investigation.' },
};
