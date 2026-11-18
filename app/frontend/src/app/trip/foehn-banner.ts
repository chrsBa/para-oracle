import type { FoehnSide, LaunchSitesResult } from '../map/launch-sites/launch-sites';

/** The föhn line of a launch search (its chat card); null when the check found nothing. */
export interface FoehnBanner {
  /** "unchecked" when the check failed: the pilot must check föhn themselves. */
  level: 'likely' | 'possible' | 'unchecked';
  title: string;
  /** One line per föhn direction: when, and which launches it falls on. */
  lines: { text: string; evidence: string | null }[];
  caveat: string | null;
}

/** The föhn banner of a result: red for likely, amber for possible or not checked. */
export function foehnBanner(result: LaunchSitesResult): FoehnBanner | null {
  const foehn = result.foehn;
  if (!foehn) {
    return null;
  }
  if ('error' in foehn) {
    return {
      level: 'unchecked',
      title: 'Föhn not checked',
      lines: [{ text: foehn.error, evidence: null }],
      caveat: null,
    };
  }
  if (!foehn.level) {
    return null;
  }
  const lines = foehn.sides.filter((side) => side.level).map(foehnLine);
  return foehn.level === 'likely'
    ? {
        level: 'likely',
        title: 'Probably föhn: don’t fly where it falls',
        lines,
        caveat: foehn.caveat,
      }
    : {
        level: 'possible',
        title: 'Föhn possible: check before you fly',
        lines,
        caveat: foehn.caveat,
      };
}

function foehnLine(side: FoehnSide): { text: string; evidence: string } {
  const name = side.foehn.charAt(0).toUpperCase() + side.foehn.slice(1);
  const likely = side.hours_likely?.join(', ');
  const possible = side.hours_possible?.join(', ');
  const when = [likely ? `likely ${likely}` : null, possible ? `possible ${possible}` : null]
    .filter(Boolean)
    .join(', ');
  const valleys = side.valleys_with_foehn_wind ?? [];
  const evidence = [
    side.gradient_hpa_max === null ? null : `${side.gradient} up to ${side.gradient_hpa_max} hPa`,
    valleys.length ? `föhn wind at ${valleys.join(', ')}` : null,
    side.stream_700hpa_max ? `700 hPa ${side.stream_700hpa_max}` : null,
  ]
    .filter(Boolean)
    .join(' · ');
  return { text: `${name} ${when}: ${side.affects}.`, evidence };
}
