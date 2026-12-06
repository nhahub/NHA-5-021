export function magneticCard(event) {
  if (event.pointerType !== 'mouse' || event.currentTarget.matches(':has(input:checked)')) return;
  const el = event.currentTarget;
  const rect = el.getBoundingClientRect();
  el.style.setProperty('--pull-x',Math.max(-5,Math.min(5,(event.clientX-rect.left-rect.width/2)*.04))+'px');
  el.style.setProperty('--pull-y',Math.max(-5,Math.min(5,(event.clientY-rect.top-rect.height/2)*.04))+'px');
}
