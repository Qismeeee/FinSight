import { test, expect } from '@playwright/test';

test.describe('🔍 Page Content Investigation', () => {
  const BASE_URL = 'http://localhost:3000';

  test('Investigate Landing Page Content', async ({ page }) => {
    console.log('🔍 Investigating Landing Page Content...');
    
    await page.goto(BASE_URL);
    await page.waitForTimeout(3000);

    // Get page title
    const title = await page.title();
    console.log(`Page Title: ${title}`);

    // Get all visible text
    const pageText = await page.locator('body').textContent();
    console.log(`Page Text (first 500 chars): ${pageText.substring(0, 500)}`);

    // Look for specific Vietnamese text patterns
    const vietnamesePatterns = [
      'FinSight',
      'Tài chính',
      'gia đình',
      'Đăng ký',
      'Đăng nhập',
      'Bắt đầu',
      'Miễn phí'
    ];

    console.log('\n🔍 Looking for Vietnamese text patterns:');
    for (const pattern of vietnamesePatterns) {
      const count = await page.locator(`text=${pattern}`).count();
      console.log(`"${pattern}": ${count} occurrences`);
    }

    // Look for buttons and links
    console.log('\n🔍 Looking for buttons and links:');
    const buttons = page.locator('button');
    const buttonCount = await buttons.count();
    console.log(`Found ${buttonCount} buttons:`);
    
    for (let i = 0; i < Math.min(buttonCount, 10); i++) {
      const text = await buttons.nth(i).textContent();
      console.log(`  Button ${i + 1}: "${text}"`);
    }

    const links = page.locator('a');
    const linkCount = await links.count();
    console.log(`\nFound ${linkCount} links:`);
    
    for (let i = 0; i < Math.min(linkCount, 10); i++) {
      const text = await links.nth(i).textContent();
      const href = await links.nth(i).getAttribute('href');
      console.log(`  Link ${i + 1}: "${text}" -> ${href}`);
    }

    // Take screenshot
    await page.screenshot({ 
      path: 'investigation-landing-page.png', 
      fullPage: true 
    });
  });

  test('Investigate Navigation to Auth Pages', async ({ page }) => {
    console.log('🔍 Investigating Navigation to Auth Pages...');
    
    await page.goto(BASE_URL);
    await page.waitForTimeout(2000);

    // Try to find auth-related elements
    const authSelectors = [
      'a[href*="auth"]',
      'a[href*="login"]',
      'a[href*="register"]',
      'button[href*="auth"]',
      '[data-testid*="auth"]',
      '[class*="auth"]'
    ];

    console.log('\n🔍 Looking for auth navigation elements:');
    for (const selector of authSelectors) {
      const count = await page.locator(selector).count();
      if (count > 0) {
        console.log(`Found ${count} elements with selector: ${selector}`);
      }
    }

    // Try direct navigation to auth pages
    const authPages = [
      '/auth/login',
      '/auth/register',
      '/login',
      '/register'
    ];

    console.log('\n🔍 Testing direct navigation to auth pages:');
    for (const authPage of authPages) {
      try {
        await page.goto(`${BASE_URL}${authPage}`);
        await page.waitForTimeout(2000);
        const currentUrl = page.url();
        console.log(`Direct navigation to ${authPage}: ${currentUrl}`);
        
        // Check if auth page loaded
        const pageTitle = await page.title();
        console.log(`  Page title: ${pageTitle}`);
      } catch (error) {
        console.log(`Failed to navigate to ${authPage}: ${error.message}`);
      }
    }
  });
});