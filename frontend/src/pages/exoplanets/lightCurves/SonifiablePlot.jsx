import { lazy, Suspense, useMemo, useState } from 'react';
import { LoadingState } from '../../../components/common/primitives.jsx';
import { prepareSequence } from './sonification.js';
import Sonification from './Sonification.jsx';

const ScientificPlot = lazy(() => import('./ScientificPlot.jsx'));

export default function SonifiablePlot({ sourcePoints, source, phase, excluded, unavailable, ...chart }) {
  const plan = useMemo(() => sourcePoints?.length ? prepareSequence(sourcePoints, { phase }) : null, [sourcePoints, phase]);
  const [cursor, setCursor] = useState(null);
  return (
    <>
      {chart.points && <Suspense fallback={<LoadingState message="Loading plot tools…" />}>
        <ScientificPlot {...chart} playbackMarker={cursor?.plan === plan ? cursor.point : null} />
      </Suspense>}
      <Sonification plan={plan} source={source} phase={phase} excluded={excluded} unavailable={unavailable} onCursor={setCursor} />
    </>
  );
}
