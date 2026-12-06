import { ArrowUpRight, ChartNoAxesCombined, Database, LayoutDashboard } from 'lucide-react';
import { Link } from 'react-router-dom';
import './analytics.css';

const destinations = [
  {
    path: '/analytics/scientific', title: 'Scientific Analytics', icon: Database,
    status: 'Versioned snapshot available',
    description: 'Compare mission catalog distributions, follow-up priorities, measurement completeness, light-curve processing, and satellite benchmarks.',
    detail: 'Power BI reports are pending integration.',
    action: 'Explore scientific analytics',
  },
  {
    path: '/analytics/builder', title: 'Intelligent Dashboard Builder', icon: LayoutDashboard,
    status: 'Local CSV dashboards available',
    description: 'Load a CSV, review its data quality, and generate statistics and interactive charts for a filtered cohort.',
    detail: 'Customize charts and download selected rows, chart images, or a private-by-default configuration.',
    action: 'Open Dashboard Builder',
  },
];

function AnalyticalIllustration() {
  return (
    <figure className="analytics-illustration">
      <svg viewBox="0 0 440 250" aria-hidden="true" fill="none">
        <defs>
          <pattern id="analytics-grid" width="30" height="30" patternUnits="userSpaceOnUse">
            <path d="M30 0H0V30" stroke="currentColor" strokeOpacity=".22" />
          </pattern>
        </defs>
        <rect x="28" y="20" width="390" height="210" rx="10" fill="url(#analytics-grid)" stroke="currentColor" strokeOpacity=".34" />
        <g stroke="currentColor">
          <ellipse cx="220" cy="125" rx="155" ry="54" transform="rotate(-22 220 125)" opacity=".36" />
          <ellipse cx="220" cy="125" rx="127" ry="40" transform="rotate(-22 220 125)" opacity=".76" />
          <ellipse cx="220" cy="125" rx="92" ry="67" transform="rotate(24 220 125)" strokeDasharray="4 7" opacity=".55" />
          <path d="M220 38v174M52 125h336" strokeDasharray="2 6" opacity=".45" />
          <circle cx="220" cy="125" r="14" opacity=".65" />
          <circle cx="220" cy="125" r="4" fill="currentColor" />
          <circle cx="103" cy="169" r="6" fill="currentColor" />
          <circle cx="330" cy="101" r="6" fill="currentColor" />
          <circle cx="267" cy="79" r="3" fill="currentColor" />
        </g>
      </svg>
      <figcaption>Illustrative analytical diagram</figcaption>
    </figure>
  );
}

export default function AnalyticsDiscovery() {
  return (
    <div className="analytics-workspace" data-destination="analytics">
      <header className="analytics-hero observatory-intro">
        <div>
          <p className="analytics-meta"><ChartNoAxesCombined size={17} aria-hidden="true" /> Analytics &amp; Insights</p>
          <h1>Beyond the numbers. Into understanding.</h1>
          <p>Browse Scientific Analytics to explore NVIP’s published summaries. If you have a CSV of your own, open Dashboard Builder to check your data and make an interactive chart in this browser.</p>
        </div>
        <AnalyticalIllustration />
      </header>
      <section className="analytics-route-grid" aria-label="Analytics workspaces">
        {destinations.map(({ path, title, icon: Icon, status, description, detail, action }) => (
          <article className="analytics-route" key={path}>
            <p className="analytics-meta"><Icon size={19} aria-hidden="true" /> {status}</p>
            <h2>{title}</h2>
            <p>{description}</p>
            <p className="analytics-note">{detail}</p>
            <Link to={path}>{action} <ArrowUpRight size={17} aria-hidden="true" /></Link>
          </article>
        ))}
      </section>
    </div>
  );
}
