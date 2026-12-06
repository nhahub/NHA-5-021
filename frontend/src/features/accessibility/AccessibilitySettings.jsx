import { useId, useState } from 'react';
import { Button, Card } from '../../components/common/primitives.jsx';
import { useAccessibility } from './context.js';
import { chartPalettes, textScales } from './preferences.js';

export default function AccessibilitySettings() {
  const { preferences, update, restoreDefaults } = useAccessibility();
  const id = useId();
  const [message, setMessage] = useState('');
  function change(patch) {
    setMessage('');
    update(patch);
  }

  return (
    <Card as="section" className="accessibility-settings" aria-labelledby={id + '-heading'}>
      <h2 id={id + '-heading'}>Accessibility</h2>
      <p>Your settings apply immediately and are saved in this browser.</p>
      <div className="accessibility-controls">
        <label className="accessibility-check"><input type="checkbox" checked={preferences.high_contrast}
          onChange={(event) => change({ high_contrast: event.target.checked })} />High contrast</label>
        <label className="accessibility-check"><input type="checkbox" checked={preferences.reduced_motion}
          aria-describedby={id + '-motion'}
          onChange={(event) => change({ reduced_motion: event.target.checked })} />Reduce motion</label>
        <p id={id + '-motion'}>Pause decorative animations and simplify page transitions on this website.</p>
        <label className="field">Text size
          <select value={preferences.text_scale} onChange={(event) => change({ text_scale: Number(event.target.value) })}>
            {textScales.map((size) => <option key={size} value={size}>{size}%</option>)}
          </select>
        </label>
        <fieldset>
          <legend>Scientific chart palette</legend>
          {chartPalettes.map(([key, name]) => <label key={key} className="accessibility-check">
            <input type="radio" name={id + '-palette'} value={key} checked={preferences.chart_palette === key}
              onChange={() => change({ chart_palette: key })} />{name}
          </label>)}
        </fieldset>
      </div>
      <div className="accessibility-palette" aria-hidden="true">
        <span>Series 1</span><span>Series 2</span><span>Series 3</span>
      </div>
      <Button variant="secondary" onClick={() => { restoreDefaults(); setMessage('Accessibility defaults restored.'); }}>
        Restore accessibility defaults
      </Button>
      <p role="status">{message}</p>
    </Card>
  );
}
