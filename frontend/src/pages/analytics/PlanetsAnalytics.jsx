import { Globe, Layers3 } from 'lucide-react';
import AnalyticsChart from './AnalyticsChart.jsx';
import { countSeries, number, percent } from './analyticsData.js';

export default function PlanetsAnalytics({ planets, researcher }) {
  const methods = Object.entries(planets.discoveryMethods).sort((a, b) => b[1] - a[1]);
  const topMethods = methods.slice(0, 7);
  const otherCount = methods.slice(7).reduce((sum, [, count]) => sum + count, 0);
  if (otherCount > 0) topMethods.push(['Other methods', otherCount]);

  const locales = Object.entries(planets.discoveryLocales).sort((a, b) => b[1] - a[1]);
  const eras = Object.entries(planets.discoveryEras);
  const regimes = Object.entries(planets.radiusRegimes);

  return (
    <section className="analytics-section" id="confirmed-planets" aria-labelledby="planets-heading">
      <h2 id="planets-heading"><Globe aria-hidden="true" size={23} /> Confirmed Planetary Properties</h2>
      <p>
        Cleaned confirmed-planet compilation covering {number(planets.records)} planetary records across{' '}
        {number(planets.distinctHosts)} distinct host stars. Unlike the Kepler and TESS candidate vetting catalogs,
        this dataset summarizes confirmed exoplanet properties across space and ground observatories.
      </p>

      <dl className="analytics-metrics">
        <div><dt>Confirmed planet records</dt><dd>{number(planets.records)}</dd></div>
        <div><dt>Distinct host stars</dt><dd>{number(planets.distinctHosts)}</dd></div>
        <div><dt>Equilibrium temp. available</dt><dd>{percent(planets.eqtAvailable, planets.records)}</dd></div>
        <div><dt>Median radius (R⊕)</dt><dd>{planets.radiusEarth.median?.toFixed(2) ?? 'N/A'}</dd></div>
      </dl>

      <div className="analytics-route-grid">
        <AnalyticsChart
          title="Discovery methods"
          axis="Confirmed planet records"
          series={[countSeries('Planets', topMethods.map(([k]) => k), topMethods.map(([, v]) => v), planets.records, '--celestial-blue')]}
        />
        <AnalyticsChart
          title="Planet radius regimes (Earth radii)"
          axis="Share of radius-measured planets"
          asPercent
          series={[countSeries('Planets', regimes.map(([k]) => k), regimes.map(([, v]) => v), planets.radiusEarth.count, '--analytics')]}
        />
      </div>

      <div className="analytics-route-grid">
        <AnalyticsChart
          title="Discovery timeline by era"
          axis="Confirmed planet records"
          series={[countSeries('Discovery era', eras.map(([k]) => k), eras.map(([, v]) => v), planets.records, '--earth')]}
        />
        <AnalyticsChart
          title="Discovery locale (Space vs. Ground)"
          axis="Share of confirmed planets"
          asPercent
          series={[countSeries('Locale', locales.map(([k]) => k), locales.map(([, v]) => v), planets.records, '--research')]}
        />
      </div>

      {researcher && (
        <details className="analytics-provenance" open>
          <summary>Planetary parameter bounds and provenance</summary>
          <p>
            Available radius measurements: {number(planets.radiusEarth.count)} / {number(planets.records)} records
            (range {planets.radiusEarth.min?.toFixed(2)} – {number(Math.round(planets.radiusEarth.max ?? 0))} R⊕).
            Available orbital periods: {number(planets.periodDays.count)} records
            (median {planets.periodDays.median?.toFixed(2)} days).
            Controversial flag count: {number(planets.controversialCount)}.
          </p>
        </details>
      )}
      <p className="analytics-source"><Layers3 size={14} aria-hidden="true" /> <code>{planets.source.path}</code></p>
    </section>
  );
}

