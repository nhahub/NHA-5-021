import { expect } from '@playwright/test';
import { test } from './helpers/navigation.js';

test('phone pull streams from controls and plays one effect with music off', async ({page},info) => {
  await page.setViewportSize({width:390,height:844});
  await page.emulateMedia({colorScheme:'dark',reducedMotion:'reduce'});
  await page.addInitScript(() => {
    localStorage.setItem('nvip.audio.preferences.v1',JSON.stringify({version:1,preferences:{ambient:false,effects:true}}));
    window.sweeps=0;
    window.streaks=0;
    window.output=[];
    const factory=window.AudioContext?.prototype ?? window.webkitAudioContext?.prototype;
    if (factory) {
      const create=factory.createBufferSource;
      factory.createBufferSource=function(...args){
        const node=create.apply(this,args);
        const start=node.start;
        node.start=function(...params){
          const result=start.apply(this,params);
          if (Math.abs((this.buffer?.duration || 0)-1.12)<.001) {
            window.output.push('Web Audio '+this.context.state);
            window.sweeps++;
          }
          return result;
        };
        return node;
      };
    }
    const play=HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play=function(...args){
      const result=play.apply(this,args);
      if (this.src.endsWith('infall-1120.mp3')) {
        result.then(()=>{window.output.push('Media playing');window.sweeps++;},e=>window.output.push(e.name));
      }
      return result;
    };
    const stroke=CanvasRenderingContext2D.prototype.stroke;
    CanvasRenderingContext2D.prototype.stroke=function(...args){
      if (this.canvas.classList.contains('accretion-trails')) window.streaks++;
      return stroke.apply(this,args);
    };
  });
  await page.route('**/api/web/auth/me',r=>r.fulfill({json:{user:null}}));
  await page.goto('/login');
  await page.getByLabel('Email address').fill('person@example.test');
  await page.getByRole('link',{name:'Create an account'}).click();
  await page.waitForFunction(()=>window.streaks>40,null,{timeout:4500});
  await page.waitForTimeout(155);
  await page.screenshot({path:info.outputPath('pull.png')});
  await expect(page).toHaveURL('/register');
  await expect(page.locator('.accretion-trails')).toHaveCount(0);
  console.log('Playback',await page.evaluate(()=>window.output));
  await expect.poll(()=>page.evaluate(()=>window.sweeps), {timeout:3000}).toBe(1);
});
