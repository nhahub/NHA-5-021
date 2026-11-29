import { createContext } from 'react';

export const AuthContext = createContext(null);
export const previewEnabled = import.meta.env.DEV || import.meta.env.VITE_ENABLE_PUBLIC_DEMO === '1';
export const roles = {
  explorer: { label: 'Explorer', description: 'Educational and general scientific exploration.' },
  researcher: { label: 'Researcher', description: 'Advanced scientific investigation.' },
};
