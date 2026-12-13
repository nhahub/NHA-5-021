import { createContext, useContext } from 'react';

export const AuthPortalContext = createContext(null);

export function useAuthPortal() {
  return useContext(AuthPortalContext);
}
