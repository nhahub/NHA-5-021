import { expect } from '@playwright/test';
import { test } from './helpers/navigation.js';

for (const colorScheme of ['dark','light']) {
  test('phone login scene and conversation • '+colorScheme, async ({page},testInfo)=>{
    await page.emulateMedia({colorScheme, reducedMotion:'reduce'});
    await page.route('**/api/web/auth/me',r=>r.fulfill({json:{user:null}}));
    await page.route('**/api/web/auth/login',r=>r.fulfill({json:{user:{user_id:'fixture',role:'researcher',name:'Reviewer',email_verified:true}}}));
    await page.setViewportSize({width:390,height:844});
    await page.goto('/login');
    const image=page.locator('.auth-horizon');
    await image.scrollIntoViewIfNeeded();
    await expect(image).toBeVisible();
    await page.waitForFunction(()=>document.querySelector('.auth-disk')?.readyState>=2 || document.querySelector('.auth-horizon[data-fallback]'));
    await image.screenshot({path:testInfo.outputPath('scene.png')});
    await page.getByLabel('Email address').fill('review@example.test');
    await page.getByLabel('Password',{exact:true}).fill('example-only');
    const start=Date.now();
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await expect(page).toHaveURL(/\/hub$/);
    await expect(page.locator('.route-content')).not.toHaveAttribute('inert','');
    console.log('Local simulated sign-in through arrival, ms', Date.now()-start);
    const open=page.getByRole('button',{name:'NVIP assistant',exact:true});
    await open.click();
    const dialog=page.locator('.guide-dialog');
    await expect(dialog.getByRole('textbox')).toBeVisible();
    await dialog.screenshot({path:testInfo.outputPath('panel.png')});
    await dialog.getByRole('button',{name:'العربية'}).click();
    await expect(dialog).toHaveAttribute('dir','rtl');
    await dialog.evaluate(el => Promise.allSettled(el.getAnimations({subtree:true}).filter(a => a.effect.getTiming().iterations === 1).map(a => a.finished)));
    await dialog.screenshot({path:testInfo.outputPath('arabic.png')});
    await dialog.getByRole('button',{name:'إغلاق المساعد'}).click();
    await expect(dialog).toBeHidden();
    await expect(page.getByRole('button',{name:'مساعد NVIP',exact:true})).toBeFocused();
  });
}
