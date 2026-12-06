import PageShell from '../../components/common/PageShell.jsx';
import SoundSettings from '../audio/SoundSettings.jsx';
import AccessibilitySettings from './AccessibilitySettings.jsx';

export default function PreferencesPage() {
  return (
    <div className="frame section">
      <PageShell title="Accessibility and sound" description="Set how NVIP displays information and plays interface sounds.">
        <AccessibilitySettings />
        <SoundSettings />
      </PageShell>
    </div>
  );
}
