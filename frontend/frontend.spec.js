const { chromium } = require('playwright');

async function testFrontend() {
  console.log('🚀 Testing Frontend...');

  const browser = await chromium.launch({ headless: false });
  const page = await browser.newPage();

  try {
    // Test landing page
    console.log('📍 Testing landing page...');
    await page.goto('http://localhost:3000');
    await page.waitForTimeout(2000);

    const title = await page.title();
    console.log('✅ Page title:', title);

    // Look for navigation elements
    const loginButton = page.locator('a[href*="login"], button:has-text("Login"), button:has-text("Đăng nhập")');
    const registerButton = page.locator('a[href*="register"], button:has-text("Register"), button:has-text("Đăng ký")');

    console.log('🔍 Login button visible:', await loginButton.count() > 0);
    console.log('🔍 Register button visible:', await registerButton.count() > 0);

    // Take screenshot
    await page.screenshot({ path: 'frontend-landing.png', fullPage: true });
    console.log('📸 Landing page screenshot saved');

    // Test login page
    if (await loginButton.count() > 0) {
      console.log('📍 Testing login page...');
      await loginButton.first().click();
      await page.waitForTimeout(2000);

      const loginForm = page.locator('form');
      console.log('🔍 Login form found:', await loginForm.count() > 0);

      if (await loginForm.count() > 0) {
        // Fill login form
        await loginForm.locator('input[type="email"], input[name="email"]').fill('test@example.com');
        await loginForm.locator('input[type="password"], input[name="password"]').fill('Test123!');

        // Take screenshot of filled form
        await page.screenshot({ path: 'frontend-login-filled.png' });
        console.log('📸 Login form screenshot saved');
      }
    }

    console.log('✅ Frontend test completed successfully');

  } catch (error) {
    console.error('❌ Frontend test failed:', error.message);
  } finally {
    await browser.close();
  }
}

testFrontend();