// Original, short sine tones. Frequencies are in Hz and durations are in seconds.
export const audioEvents = Object.freeze({
  navigation: 'navigation',
  selection: 'selection',
  success: 'success',
  analysisComplete: 'analysisComplete',
  warning: 'warning',
});

export const tones = Object.freeze({
  [audioEvents.navigation]: [470, 520, 0.085],
  [audioEvents.selection]: [605, 625, 0.065],
  [audioEvents.success]: [535, 655, 0.105],
  [audioEvents.analysisComplete]: [410, 560, 0.135],
  [audioEvents.warning]: [495, 435, 0.105],
});
