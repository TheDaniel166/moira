// Read supplied geometry from stdin and exercise the pinned Zodiacs.org package.
import { readFileSync } from 'node:fs';
import {
  ASPECTS, HOUSE_SYSTEMS, aspectMotion, computeAngles, computeHouses,
  matchAspect, midpoint, separation,
} from '@zodiacs/engine';
import { annualProfection, firdariaPeriods, releasingPeriods } from '@zodiacs/engine/timing';
import {
  ayanamsa, dashaSubperiods, declareSiderealLongitude, nakshatraOf, userAyanamsa,
  vargaOf, vimshottariDasha,
} from '@zodiacs/engine/vedic';

const input = JSON.parse(readFileSync(0, 'utf8'));
const houses = input.houses.flatMap(({ armc, latitude, obliquity }) => {
  const site = { gastHours: armc / 15, longitude: 0, latitude, obliquity };
  const angles = computeAngles(site);
  const systems = Math.abs(latitude) > 70 ? ['placidus', 'koch'] : HOUSE_SYSTEMS;
  return systems.map((system) => {
    const result = computeHouses(system, site, angles);
    return {
      armc, latitude, obliquity, system, cusps: result.houses.cusps,
      fallback: result.fallbackSystem,
    };
  });
});

const aspects = input.aspects.map(({ name, a, b, expectation }) => {
  const match = matchAspect('Mercury', a.lon, 'Mars', b.lon);
  return {
    name, a, b, expectation, distance: separation(a.lon, b.lon),
    type: match?.definition.type ?? null, orb: match?.orb ?? null,
    motion: match ? aspectMotion(a, b, match.definition.angle) : null,
  };
});

const custom = userAyanamsa({ epoch: { julianDateTT: 2451545 }, value: 24 });
const sidereal = input.sidereal.map(({ at, system }) => {
  const result = ayanamsa(system === 'custom' ? custom : system, at, { timeScale: 'tt' });
  return { at, system, tt: result.julianDateTT, mean: result.mean, true: result.true };
});

const birth = '2000-01-01T12:00:00Z';
const dayMs = 86400000;
const birthMs = Date.parse(birth);
const declared = (longitude) => declareSiderealLongitude(longitude, { ayanamsa: 'supplied', at: birth });
const midpoints = [[359, 1], [1, 359], [20, 100], [270, 160], [45, 45], [30, 210], [210, 30]]
  .map(([a, b]) => ({ a, b, longitude: midpoint(a, b) }));
const profections = Array.from({ length: 12 }, (_, sign) => sign * 30 + 7.5).flatMap((origin) =>
  [0, 1, 11, 12, 29, 60].map((age) => ({ origin, age, result: annualProfection(origin, age) })));
const firdaria = ['day', 'night'].flatMap((sect) => ['abu-mashar', 'bonatti'].map((variant) => ({
  sect, variant, periods: firdariaPeriods(sect, { variant }),
})));
const releasing = [5, 275, 305].map((origin) => {
  const endDays = 73 * 360 + 0.5;
  const end = new Date(birthMs + endDays * dayMs);
  const { periods } = releasingPeriods(origin, birth, birth, end, { levels: 2, years: 'valens-360' });
  return { origin, endDays, periods };
});
const jyotish = Array.from({ length: 108 }, (_, quarter) => {
  const longitude = quarter * (10 / 3) + 1.25;
  const position = declared(longitude);
  return { longitude, nakshatra: nakshatraOf(position), navamsa: vargaOf(position, 'D9') };
});
const elapsed = ({ lord, startMs, endMs }) => ({
  lord, start: (startMs - birthMs) / dayMs, end: (endMs - birthMs) / dayMs,
});
const dashas = [2.125, 17.25, 127.5, 359.125].flatMap((longitude) => ['julian', 'savana'].map((yearLength) => {
  const result = vimshottariDasha(declared(longitude), { yearLength });
  const periods = result.mahadashas.map((period) => ({
    ...elapsed(period), children: dashaSubperiods(period).map(elapsed),
  }));
  return { longitude, yearLength, yearDays: result.yearDays, balance: result.balance, periods };
}));
console.log(JSON.stringify({
  houses, aspects, orbs: ASPECTS, sidereal,
  techniques: { midpoints, profections, firdaria, releasing, jyotish, dashas },
}));
