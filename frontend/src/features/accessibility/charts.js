const symbols = ['circle', 'diamond', 'square'];
const patterns = ['', '/', 'x'];

export function chartSeries(token, index, defaultColor) {
  const series = index % symbols.length;
  return {
    color: token('--chart-' + (series + 1)) || token(defaultColor),
    symbol: symbols[series],
    pattern: patterns[series],
  };
}

export function chartFont(token) {
  return {
    color: token('--starlight'),
    family: token('--font-mono'),
    size: parseFloat(getComputedStyle(document.documentElement).fontSize) * .75,
  };
}
