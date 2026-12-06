import { useCallback, useRef, useState } from 'react';
import { useReducedMotion } from '../../../features/accessibility/useReducedMotion.js';
import { useSceneActivity } from '../../../features/ambient/useSceneActivity.js';
import './companion.css';

const VOICE_WEIGHTS = [0.45, 0.72, 0.94, 1.0, 0.92, 0.7, 0.42];

const STATE_LABELS = {
  idle: 'Ready to assist',
  thinking: 'Searching curated evidence…',
  answered: 'Answer ready',
  speaking: 'Speaking response',
  paused: 'Speech paused',
  error: 'Attention required',
};

export default function CompanionAvatar({ state = 'idle', speechLevel = 0 }) {
  const stageRef = useRef(null);
  const [visible, setVisible] = useState(true);
  const reduced = useReducedMotion();
  const sync = useCallback((active) => setVisible(active), []);
  useSceneActivity(stageRef, sync);

  const level = state === 'speaking' ? Math.max(0, Math.min(1, speechLevel)) : 0;
  const moving = visible && !reduced;

  return (
    <figure
      ref={stageRef}
      className="ask-companion"
      data-state={state}
      data-moving={String(moving)}
      data-speaking={String(state === 'speaking' && level > 0.02)}
    >
      <div className="ask-companion-stage" aria-hidden="true">
        <span className="ask-companion-stars" />
        {moving && <span className="ask-companion-meteor" />}
        <svg className="ask-companion-svg" viewBox="0 0 260 270" fill="none">
          <defs>
            <linearGradient id="suit-shell" x1="35" y1="25" x2="225" y2="255" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#f5f8ff" />
              <stop offset="52%" stopColor="#cdd8e9" />
              <stop offset="100%" stopColor="#8597b4" />
            </linearGradient>
            <linearGradient id="suit-trim" x1="65" y1="150" x2="195" y2="250" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#1c355e" />
              <stop offset="100%" stopColor="#0b1528" />
            </linearGradient>
            <linearGradient id="gold-trim" x1="70" y1="30" x2="190" y2="180" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#ffe5a3" />
              <stop offset="55%" stopColor="#d9a54c" />
              <stop offset="100%" stopColor="#9c6b21" />
            </linearGradient>
            <radialGradient id="visor-glass" cx="0.45" cy="0.38" r="0.65">
              <stop offset="0%" stopColor="#172f4d" />
              <stop offset="65%" stopColor="#091324" />
              <stop offset="100%" stopColor="#040812" />
            </radialGradient>
            <radialGradient id="aura-glow" cx="0.5" cy="0.5" r="0.5">
              <stop offset="0%" stopColor="var(--companion-glow)" stopOpacity="0.45" />
              <stop offset="100%" stopColor="var(--companion-glow)" stopOpacity="0" />
            </radialGradient>
          </defs>

          {/* Back ambient glow */}
          <circle cx="130" cy="126" r="106" fill="url(#aura-glow)" />

          {/* Holographic orbital halo */}
          <ellipse
            className="companion-halo"
            cx="130"
            cy="108"
            rx="102"
            ry="26"
            transform="rotate(-14 130 108)"
            stroke="url(#gold-trim)"
            strokeOpacity="0.58"
            strokeWidth="1.6"
            strokeDasharray="6 5"
          />

          {/* Astronaut torso & shoulders */}
          <g className="companion-torso">
            <path d="M56 236c4-46 28-68 74-68s70 22 74 68H56Z" fill="url(#suit-shell)" stroke="#6c80a2" strokeWidth="1.5" />
            <path d="M74 236c4-32 22-48 56-48s52 16 56 48H74Z" fill="url(#suit-trim)" />
            <rect x="104" y="196" width="52" height="26" rx="8" fill="#081222" stroke="url(#gold-trim)" strokeWidth="1.5" />
            {/* Chest telemetry core */}
            <circle className="companion-core" cx="120" cy="209" r="5" fill="var(--companion-glow)" />
            <rect x="131" y="205" width="16" height="3" rx="1.5" fill="var(--companion-glow)" opacity="0.8" />
            <rect x="131" y="211" width="11" height="3" rx="1.5" fill="#d9a54c" opacity="0.85" />
            {/* Collar ring */}
            <ellipse cx="130" cy="168" rx="46" ry="11" fill="url(#gold-trim)" stroke="#4c3818" strokeWidth="1" />
          </g>

          {/* Articulated helmet & head */}
          <g className="companion-head">
            {/* Antenna & ear pods */}
            <rect x="46" y="88" width="14" height="38" rx="7" fill="url(#suit-trim)" stroke="url(#gold-trim)" strokeWidth="1.4" />
            <rect x="200" y="88" width="14" height="38" rx="7" fill="url(#suit-trim)" stroke="url(#gold-trim)" strokeWidth="1.4" />
            <line x1="53" y1="88" x2="53" y2="62" stroke="#c3d3ec" strokeWidth="2.4" strokeLinecap="round" />
            <circle className="companion-beacon" cx="53" cy="59" r="4.5" fill="var(--companion-glow)" />

            {/* Outer helmet shell */}
            <rect x="56" y="42" width="148" height="126" rx="64" fill="url(#suit-shell)" stroke="#7c90b2" strokeWidth="1.8" />
            {/* Inner midnight bezel */}
            <rect x="66" y="54" width="128" height="102" rx="52" fill="url(#suit-trim)" stroke="url(#gold-trim)" strokeWidth="1.8" />
            {/* Curved dark-glass visor */}
            <rect x="74" y="62" width="112" height="84" rx="42" fill="url(#visor-glass)" stroke="#2c4b75" strokeWidth="1.2" />
            {/* Specular glass reflection */}
            <path d="M90 76c16-10 48-11 68-2" stroke="#ffffff" strokeOpacity="0.22" strokeWidth="4" strokeLinecap="round" />

            {/* Digital OLED eyes */}
            <g className="companion-eyes">
              {state === 'answered' ? (
                <>
                  <path d="M96 100c5-7 13-7 18 0" stroke="var(--companion-glow)" strokeWidth="4.2" strokeLinecap="round" />
                  <path d="M146 100c5-7 13-7 18 0" stroke="var(--companion-glow)" strokeWidth="4.2" strokeLinecap="round" />
                </>
              ) : state === 'paused' ? (
                <>
                  <rect x="97" y="96" width="16" height="5" rx="2.5" fill="var(--companion-glow)" />
                  <rect x="147" y="96" width="16" height="5" rx="2.5" fill="var(--companion-glow)" />
                </>
              ) : (
                <>
                  <ellipse className="companion-eye" cx="105" cy="98" rx="9" ry={state === 'error' ? 6 : 10} fill="var(--companion-glow)" />
                  <ellipse className="companion-eye" cx="155" cy="98" rx="9" ry={state === 'error' ? 6 : 10} fill="var(--companion-glow)" />
                  <circle cx="108" cy="94" r="2.6" fill="#ffffff" opacity="0.85" />
                  <circle cx="158" cy="94" r="2.6" fill="#ffffff" opacity="0.85" />
                </>
              )}
            </g>

            {/* Speech-reactive holographic voiceform / thinking pulse */}
            <g className="companion-voiceform" transform="translate(102, 124)">
              {VOICE_WEIGHTS.map((weight, idx) => {
                const activeH = state === 'speaking'
                  ? 3 + level * 15 * weight
                  : state === 'thinking'
                    ? 4
                    : 2.5;
                const y = (18 - activeH) / 2;
                return (
                  <rect
                    key={idx}
                    x={idx * 8.5}
                    y={y}
                    width="4.5"
                    height={activeH}
                    rx="2.2"
                    fill={state === 'error' ? '#f0a663' : 'var(--companion-glow)'}
                    opacity={state === 'speaking' ? 0.95 : 0.65}
                  />
                );
              })}
            </g>
          </g>
        </svg>
      </div>
      <figcaption>
        <span className="ask-companion-status-dot" aria-hidden="true" />
        <span>{STATE_LABELS[state] ?? STATE_LABELS.idle}</span>
      </figcaption>
    </figure>
  );
}

