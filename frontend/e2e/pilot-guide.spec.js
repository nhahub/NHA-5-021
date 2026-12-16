import { expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { test } from './helpers/navigation.js';

const account = { user_id: 'browser-fixture', email: 'pilot@example.test', name: 'Test learner', role: 'explorer', email_verified: true };
async function capabilities(page, enabled = true, verify = 'link') {
  await page.route('**/api/pilot/capabilities', route => route.fulfill({json:{ recovery: enabled, paper_feed: enabled, verification_mode: enabled ? verify : null }}));
}
async function session(page, user) {
  await page.route('**/api/web/auth/me', route => route.fulfill({json:{user}}));
}
async function audit(page, selector) {
  const { violations } = await new AxeBuilder({page}).include(selector).withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
  expect(violations.map(x => x.id)).toEqual([]);
}
for (const [width, theme] of [[1440, 'dark'], [390, 'light']]) {
  test.describe('Pilot on ' + width + 'px ' + theme, () => {
    test.use({viewport:{width,height:850},colorScheme:theme,isMobile:width<500,hasTouch:width<500});
    test('sign-in restores the same page, opens role-specific guide and preserves keyboard focus', async ({ page }) => {
      await capabilities(page);
      await session(page, null);
      await page.route('**/api/web/auth/login', route => route.fulfill({json:{user:account}}));
      await page.route('**/api/assistant/ask', route => {
        const payload = route.request().postDataJSON();
        expect(payload).toMatchObject({tool:'cards',language:'en',question:'What is a transit?'});
        return route.fulfill({json:{answer:'A dip in measured starlight.',status:'answered',route_key:null,citations:[]}});
      });
      await page.goto('/methodology');
      const trigger = page.getByRole('button',{name:'NVIP assistant',exact:true});
      await trigger.press('Enter');
      await expect(page).toHaveURL(/\/login$/);
      await page.getByLabel('Email address').fill(account.email);
      await page.getByLabel('Password',{exact:true}).fill('testing-password');
      await page.getByRole('button',{name:'Sign in',exact:true}).click();
      await expect(page).toHaveURL(/\/methodology$/);
      const dialog=page.getByRole('dialog',{name:'NVIP assistant'});
      await expect(dialog).toBeVisible();
      await expect(dialog.getByRole('button',{name:'Find papers'})).toHaveCount(0);
      await dialog.getByRole('button',{name:'Learning cards'}).press('Enter');
      await dialog.getByRole('textbox',{name:'Your question'}).fill('What is a transit?');
      await dialog.getByRole('button',{name:'Ask',exact:true}).click();
      await expect(dialog.getByText('A dip in measured starlight.')).toBeVisible();
      await audit(page, '.guide-dialog[open]');
      await page.keyboard.press('Escape');
      await expect(dialog).toBeHidden();
      await expect(trigger).toBeFocused();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    });
  });
}

test('a researcher can read per-source sync dates and source delays; an unverified researcher can request verification', async ({page}) => {
  await capabilities(page);
  await session(page,{...account,role:'researcher'});
  await page.route('**/api/research/paper-sync', r => r.fulfill({json:{
    expected_sources:['arxiv-astronomy','ntrs'],sources:[{source:'arxiv-astronomy',last_success:'2026-12-06T12:00:00Z'},{source:'ntrs',last_success:null,last_error:'unavailable'}],
  }}));
  await page.goto('/research/literature');
  const panel=page.getByRole('region',{name:'Paper feed updates'});
  await expect(panel.locator('time')).toHaveAttribute('datetime','2026-12-06T12:00:00.000Z');
  await expect(panel.getByText('Awaiting first sync · Latest attempt failed')).toBeVisible();
  await page.getByRole('button',{name:'NVIP assistant',exact:true}).click();
  const dialog=page.getByRole('dialog',{name:'NVIP assistant'});
  await expect(dialog.getByRole('button',{name:'Cited research Q&A'})).toBeVisible();
  await expect(dialog.getByRole('button',{name:'Lunar mission'})).toHaveCount(0);
  await session(page,{...account,role:'researcher',email_verified:false});
  let verificationRequests=0;
  await page.route('**/api/web/auth/send-verification', r => {
    verificationRequests++;
    return r.fulfill({json:{message:'Check your email for a verification link.'}});
  });
  await page.goto('/research/assistant');
  await expect(page).toHaveURL(/\/account$/);
  await page.getByRole('button',{name:'Send verification link'}).click();
  await expect(page.getByText('Check your email for a verification link.')).toBeVisible();
  expect(verificationRequests).toBe(1);
});

test('recovery uses neutral receipts, removes the token from the URL and supports restarting an expired link', async ({page}) => {
  await capabilities(page);
  await session(page,null);
  await page.route('**/api/web/auth/forgot-password', r => {
    expect(r.request().postDataJSON()).toEqual({email:account.email});
    return r.fulfill({status:202,json:{message:'If your account exists, check your email to reset your password'}});
  });
  await page.goto('/login');
  await page.getByRole('link',{name:'Forgot password?'}).click();
  await expect(page.getByRole('heading', { name: 'Reset your password.' })).toBeVisible();
  await page.getByLabel('Email address').fill(account.email);
  await page.getByRole('button',{name:'Send reset link'}).click();
  await expect(page.getByRole('status').filter({hasText:'If your account exists'})).toBeVisible();
  let attempt = 0;
  await page.route('**/api/web/auth/reset-password', r => {
    expect(r.request().postDataJSON()).toEqual({token:attempt ? 'fresh-fixture' : 'expired-fixture',new_password:'replacement-passphrase'});
    return r.fulfill(attempt++ ? {json:{message:'Password updated. Sign in again.'}} : {status:400,json:{error:'Expired.'}});
  });
  for(const value of ['expired-fixture','fresh-fixture']) {
    await page.goto('/account/recover?token='+value);
    await expect(page).toHaveURL(/\/account\/recover$/);
    await page.getByLabel('New password',{exact:true}).fill('replacement-passphrase');
    await page.getByLabel('Confirm new password').fill('replacement-passphrase');
    await page.getByRole('button',{name:'Save new password'}).click();
    if (value === 'expired-fixture') {
      await expect(page.getByRole('alert')).toContainText('expired');
      await expect(page.getByLabel('Email address')).toBeVisible();
    } else await expect(page.getByText('Password updated. Sign in again.')).toBeVisible();
  }
  await capabilities(page,false);
  await page.goto('/login');
  await expect(page.getByRole('link',{name:'Forgot password?'})).toHaveCount(0);
  await page.goto('/account/recover');
  await expect(page.getByText('Email recovery is unavailable on this site.')).toBeVisible();
});

test('verification-pending registration keeps the visitor on the form without creating a session', async ({page}) => {
  await capabilities(page);
  await session(page,null);
  await page.route('**/api/web/auth/register', r => r.fulfill({status:202,json:{user:null,verification_required:true}}));
  await page.goto('/register?role=researcher');
  await page.getByLabel('Full name').fill('Test researcher');
  await page.getByLabel('Email address').fill(account.email);
  await page.getByLabel('Password',{exact:true}).fill('testing-password');
  await page.getByLabel('Confirm password',{exact:true}).fill('testing-password');
  await page.getByRole('button',{name:'Create Researcher account'}).click();
  await expect(page.getByText('Check your email for a verification link, then sign in.')).toBeVisible();
  await expect(page).toHaveURL(/\/register\?role=researcher$/);
});

test('the signed-out verification screen confirms an email code and clears it after success', async ({page}) => {
  await capabilities(page, true, 'code');
  await session(page, null);
  let attempts = 0;
  await page.route('**/api/web/auth/verify-email', route => {
    const { email, code } = route.request().postDataJSON();
    expect(email).toBe(account.email);
    expect(code).toBe(attempts ? '052341' : '000000');
    return route.fulfill(attempts++ ? { json: { verified: true } } : { status: 400, json: {error:'Invalid.'} });
  });
  await page.goto('/login');
  await page.getByRole('link', {name:'Enter verification code'}).click();
  await expect(page.getByRole('heading', {name:'Verify your email.'})).toBeVisible();
  await page.getByLabel('Email address').fill(account.email);
  const code = page.getByLabel('Verification code',{exact:true});
  await code.fill('000000');
  await page.getByRole('button', {name:'Verify email'}).click();
  await expect(page.getByRole('alert')).toContainText('invalid or has expired');
  await code.fill('052341');
  await page.getByRole('button', {name:'Verify email'}).click();
  await expect(page.getByRole('status').filter({hasText:'Your email has been verified.'})).toBeVisible();
  await expect(code).toHaveCount(0);
  await expect(page).toHaveURL(/\/account\/verify$/);
});

test('Arabic narrator is opt-in, uses a local Arabic voice and remembers its settings', async ({page}) => {
  await capabilities(page);
  await session(page, account);
  await page.addInitScript(() => {
    const voices = [{name:'English',lang:'en-US',localService:true},{name:'Arabic local',lang:'ar-EG',localService:true},{name:'Online Arabic',lang:'ar',localService:false}];
    Object.defineProperty(window,'speechSynthesis',{ value:{ getVoices:()=>voices,cancel:()=>{},speak:utterance=>{
      window.guideSpoken = {text:utterance.text,voice:utterance.voice.name,rate:utterance.rate};
      queueMicrotask(()=>{utterance.onstart?.();utterance.onend?.();});
    } } });
    window.SpeechSynthesisUtterance = class { constructor(text){this.text=text;} };
  });
  await page.goto('/hub');
  await page.getByRole('button',{name:'NVIP assistant',exact:true}).click();
  await page.getByRole('button', {name:'العربية',exact:true}).click();
  const dialog=page.getByRole('dialog',{name:'مساعد NVIP'});
  await expect(dialog).toHaveAttribute('dir','rtl');
  await dialog.locator('.guide-speech summary').click();
  await expect(dialog.getByRole('option',{name:/Online Arabic/})).toHaveCount(0);
  expect(await page.evaluate(()=>window.guideSpoken)).toBeUndefined();
  await dialog.getByRole('button',{name:'تشغيل الراوي'}).click();
  await expect.poll(()=>page.evaluate(()=>window.guideSpoken)).toMatchObject({text:'الراوي يعمل',voice:'Arabic local'});
  await dialog.getByRole('slider').press('End');
  await dialog.getByRole('button',{name:'معاينة الصوت'}).click();
  await expect.poll(() => page.evaluate(() => window.guideSpoken.rate)).toBe(1.35);
  await dialog.getByRole('button',{name:'إيقاف',exact:true}).click();
  await page.reload();
  await page.getByRole('button',{name:'مساعد NVIP',exact:true}).click();
  await page.locator('.guide-speech summary').click();
  await expect(page.getByRole('button',{name:'إيقاف الراوي'})).toHaveAttribute('aria-pressed','true');
  await audit(page,'.guide-dialog[open]');
});

test('a researcher following a student link retains the question in the research assistant', async ({ page }) => {
  await session(page, { ...account, role: 'researcher' });
  const studentRequests = [];
  page.on('request', request => {
    if (new URL(request.url()).pathname.startsWith('/api/student/')) studentRequests.push(request.url());
  });
  await page.goto('/research/student?question=What+is+a+transit%3F');
  await expect(page).toHaveURL('/research/assistant?question=What+is+a+transit%3F');
  const sidebar = page.getByRole('navigation', { name: 'Workspace navigation' });
  await expect(sidebar).toBeVisible();
  await expect(sidebar.getByRole('link', { name: 'Student Cards & Mission' })).toHaveCount(0);
  expect(studentRequests).toEqual([]);
});

test('language switch preserves the answer, evidence, tool and in-progress draft', async ({page}) => {
  await capabilities(page);
  await session(page, {...account, role:'researcher'});
  await page.route('**/api/assistant/ask', r => r.fulfill({json:{
    status:'sources', answer:'Kepler observations', citations:[
      {document_id:'article', title:'Observation record', quote:'An excerpt', source_url:'https://science.nasa.gov/'},
    ],
  }}));
  await page.goto('/hub');
  await page.getByRole('button',{name:'NVIP assistant',exact:true}).click();
  const panel = page.getByRole('dialog');
  await panel.getByRole('button',{name:'Find papers'}).click();
  await panel.getByRole('textbox').fill('Kepler');
  await panel.getByRole('button',{name:'Ask',exact:true}).click();
  await panel.getByText('Sources (1)').click();
  await panel.getByRole('textbox').fill('Next question');
  await panel.getByRole('button',{name:'العربية'}).click();
  await expect(panel.getByRole('textbox')).toHaveValue('Next question');
  await expect(panel.getByText('An excerpt')).toBeVisible();
  await expect(panel.getByRole('button',{name:'ابحث عن أبحاث'})).toHaveAttribute('aria-pressed','true');
  await expect(panel.getByText('Kepler observations')).toBeVisible();
  for (const [width,height] of [[320,568],[375,667],[390,844],[430,932],[768,1024],[1024,768],[1366,768],[1440,900],[1920,1080],[844,390]]) {
    await page.setViewportSize({width,height});
    const bounds = await panel.evaluate(el => {
      const box = el.getBoundingClientRect();
      const close = el.querySelector('.guide-close').getBoundingClientRect();
      const editor = el.querySelector('textarea').getBoundingClientRect();
      return { fits:box.left >= -1 && box.right <= innerWidth + 1 && box.bottom <= innerHeight + 1,
        close:close.top >= 0 && close.width >= 44 && close.height >= 44,
        input:editor.bottom <= innerHeight && editor.top > close.bottom };
    });
    expect(bounds, String(width)).toEqual({fits:true,close:true,input:true});
  }
});
