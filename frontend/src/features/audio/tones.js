// Original, short sine tones. Frequencies are in Hz and durations are in seconds.
export const audioEvents = Object.freeze({
  hover: 'hover',
  menu: 'menu',
  navigation: 'navigation',
  selection: 'selection',
  success: 'success',
  analysisComplete: 'analysisComplete',
  warning: 'warning',
});

export const tones = Object.freeze({
  [audioEvents.hover]: [960, 1380, 0.064],
  [audioEvents.menu]: [720, 910, 0.048],
  [audioEvents.navigation]: [330, 580, 0.108],
  [audioEvents.selection]: [675, 395, 0.056],
  [audioEvents.success]: [535, 655, 0.105],
  [audioEvents.analysisComplete]: [410, 560, 0.135],
  [audioEvents.warning]: [495, 435, 0.105],
});
