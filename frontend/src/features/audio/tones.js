// Original, short synth tones. Frequencies are in Hz and durations are in seconds.
export const audioEvents = Object.freeze({
  hover: 'hover',
  menu: 'menu',
  navigation: 'navigation',
  selection: 'selection',
  success: 'success',
  analysisComplete: 'analysisComplete',
  warning: 'warning',
  themeTransform: 'themeTransform',
});

export const tones = Object.freeze({
  [audioEvents.hover]: [980, 1420, 0.085],
  [audioEvents.menu]: [740, 960, 0.072],
  [audioEvents.navigation]: [350, 620, 0.135],
  [audioEvents.selection]: [690, 420, 0.08],
  [audioEvents.success]: [540, 720, 0.13],
  [audioEvents.analysisComplete]: [420, 610, 0.155],
  [audioEvents.warning]: [510, 420, 0.125],
  [audioEvents.themeTransform]: [320, 880, 0.36],
});
