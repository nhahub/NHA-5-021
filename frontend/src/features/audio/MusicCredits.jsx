import { musicTracks } from './soundscape.js';

export default function MusicCredits() {
  return (
    <details>
      <summary>Music credits</summary>
      <p>Music by Kevin MacLeod (Incompetech), licensed under{' '}
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
        NVIP uses excerpts with matched levels, peak limiting, blended loop boundaries and Opus encoding.
      </p>
      <ul>
        {Object.values(musicTracks).map(({ title, source }) => (
          <li key={source}><a href={source}>{title}</a></li>
        ))}
      </ul>
    </details>
  );
}
