import { useState } from 'react';
import { ArrowRight, Check, Compass, Lock, Telescope } from 'lucide-react';
import { roles } from '../../context/auth.js';
import CelestialDialog from './CelestialDialog.jsx';
import { Button } from './primitives.jsx';
import { roleCapabilities } from './roleFeatures.js';

function CapabilityList({ items, kind }) {
  const Icon = kind === 'locked' ? Lock : Check;
  return (
    <ul className={`role-dialog-features role-dialog-features--${kind}`}>
      {items.map(({ title, detail }) => (
        <li key={title}>
          <Icon size={16} aria-hidden="true" />
          <span><strong>{title}</strong><small>{detail}</small></span>
        </li>
      ))}
    </ul>
  );
}

export function RoleDetails({ role, description, action, to, onSelect }) {
  const [open, setOpen] = useState(false);
  const { label } = roles[role];
  const capabilities = roleCapabilities[role];
  const close = () => setOpen(false);

  function follow(event) {
    if (event.metaKey || event.altKey || event.ctrlKey || event.shiftKey) return;
    event.currentTarget.closest('dialog').dataset.departing = 'true';
    close();
  }

  return <>
    <button type="button" className="button role-details-trigger" onClick={() => setOpen(true)} aria-haspopup="dialog"
      aria-label={`Learn more about the ${label} role`}>Learn more <ArrowRight size={15} aria-hidden="true" /></button>
    <CelestialDialog open={open} onDismiss={close} role={role} title={label} description={description}
      Icon={role === 'researcher' ? Telescope : Compass}>
      <div className="role-dialog-capabilities">
        <section className="role-capability-section" aria-labelledby={`role-included-${role}`}>
          <h3 id={`role-included-${role}`}>{capabilities.includedTitle}</h3>
          <CapabilityList items={capabilities.included} kind="allowed" />
        </section>
        {capabilities.excluded.length > 0 && (
          <section className="role-capability-section role-capability-section--locked" aria-labelledby={`role-excluded-${role}`}>
            <h3 id={`role-excluded-${role}`}>{capabilities.excludedTitle}</h3>
            <CapabilityList items={capabilities.excluded} kind="locked" />
          </section>
        )}
      </div>
      <div className="role-dialog-actions">
        {to ? <Button className="role-dialog-primary" to={to} onClick={follow}>{action}<ArrowRight size={18} aria-hidden="true" /></Button>
          : <Button className="role-dialog-primary" onClick={() => { onSelect(); close(); }}>{action}<ArrowRight size={18} aria-hidden="true" /></Button>}
        <Button className="role-dialog-secondary" variant="secondary" onClick={close}>{to ? 'Back to roles' : 'Back to registration'}</Button>
      </div>
    </CelestialDialog>
  </>;
}
