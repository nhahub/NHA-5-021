export const referencePair = {
  id: 'dynamic-earthnet-april-2018-2019',
  title: 'April 2018–2019 comparison',
  source: 'DynamicEarthNet by Toker et al. · Compressed RGB by Vincent et al.',
  sourceUrl: 'https://mediatum.ub.tum.de/1650201',
  license: 'CC BY-SA 4.0',
  before: { src: `${import.meta.env?.BASE_URL ?? '/'}imagery/dynamic-earthnet-2018.jpg`, date: '2018-04-01', width: 1024, height: 1024, name: 'dynamic-earthnet-2018.jpg', size: 102791 },
  after: { src: `${import.meta.env?.BASE_URL ?? '/'}imagery/dynamic-earthnet-2019.jpg`, date: '2019-04-01', width: 1024, height: 1024, name: 'dynamic-earthnet-2019.jpg', size: 100390 },
};
