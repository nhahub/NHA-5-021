import { useState } from 'react';
import { AuthContext, previewEnabled, roles } from './auth.js';

export default function AuthProvider({ children }) {
  const [previewRole, setPreviewRole] = useState(null);
  // Reserve session for a future backend-verified identity.
  const session = null;
  const preview = previewEnabled && previewRole ? { role: previewRole } : null;
  const startPreview = previewEnabled
    ? (role) => { if (Object.hasOwn(roles, role)) setPreviewRole(role); }
    : undefined;
  const endPreview = previewEnabled ? () => setPreviewRole(null) : undefined;

  return (
    <AuthContext.Provider value={{ session, preview, startPreview, endPreview }}>
      {children}
    </AuthContext.Provider>
  );
}
