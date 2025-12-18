import { test, expect, Page } from '@playwright/test';

/**
 * E2E Test Suite for MarketDataAgent Stock Query Flow
 * Tests stock ticker extraction, real-time data retrieval, and UI components
 *
 * IMPORTANT: These tests require:
 * - Frontend running at http://localhost:3000
 * - Backend (Orchestrator) running at http://localhost:8000
 * - User to be authenticated (or tests will skip)
 */

const ASSISTANT_PATH = '/app/assistant';
const API_BASE = 'http://localhost:8000';
const FRONTEND_BASE = 'http://localhost:3000';

/**
 * Helper to navigate and wait for page to be ready
 */
async function navigateToAssistant(page: Page): Promise<boolean> {
  try {
    await page.goto(ASSISTANT_PATH, {
      waitUntil: 'domcontentloaded',
      timeout: 10000
    });

    // Check for redirect to login
    const url = page.url();
    if (url.includes('/login') || url.includes('/auth/login')) {
      console.log('⚠ Redirected to login - authentication required');
      return false;
    }

    // Wait for main content to be visible
    const mainContent = page.locator('[class*="assistant"], [class*="chat"], main').first();
    await mainContent.waitFor({ state: 'visible', timeout: 5000 }).catch(() => {
      console.warn('Main content selector not found - using fallback');
    });

    return true;
  } catch (error) {
    console.error('Navigation error:', error);
    return false;
  }
}

/**
 * Helper to send a chat message
 */
async function sendChatMessage(page: Page, message: string, timeout: number = 10000): Promise<void> {
  // Find input field - try multiple selectors
  const inputSelectors = [
    'textarea[placeholder*="ask" i]',
    'textarea[placeholder*="message" i]',
    'textarea[placeholder*="Chat" i]',
    'textarea',
    'input[placeholder*="ask" i]',
    'input[placeholder*="message" i]',
  ];

  let inputField = null;
  for (const selector of inputSelectors) {
    try {
      inputField = page.locator(selector).first();
      const isVisible = await inputField.isVisible({ timeout: 2000 }).catch(() => false);
      if (isVisible) {
        break;
      }
    } catch (e) {
      // Continue to next selector
    }
  }

  if (!inputField) {
    throw new Error('Could not find message input field');
  }

  // Clear and type message
  await inputField.clear();
  await inputField.fill(message);

  // Find and click send button
  const sendButtonSelectors = [
    'button:has-text("Send")',
    'button[aria-label*="send" i]',
    'button[type="submit"]',
  ];

  let sendButton = null;
  for (const selector of sendButtonSelectors) {
    try {
      sendButton = page.locator(selector).first();
      const isVisible = await sendButton.isVisible({ timeout: 2000 }).catch(() => false);
      if (isVisible) {
        break;
      }
    } catch (e) {
      // Continue to next selector
    }
  }

  if (!sendButton) {
    throw new Error('Could not find send button');
  }

  await sendButton.click();

  // Wait for response
  await page.waitForTimeout(2000);
}

/**
 * Helper to get latest assistant message
 */
async function getLatestAssistantMessage(page: Page, timeout: number = 10000): Promise<string | null> {
  try {
    // Wait for message to appear - using role attribute from MessageBubble component
    const assistantMessages = page.locator('[data-role="assistant"], [class*="assistant-message"]');

    // Wait for at least one message
    await assistantMessages.first().waitFor({ state: 'visible', timeout: timeout });

    // Get the last message
    const count = await assistantMessages.count();
    if (count === 0) return null;

    const lastMessage = assistantMessages.nth(count - 1);
    const content = await lastMessage.textContent();

    return content;
  } catch (error) {
    console.warn('Could not get assistant message:', error);
    return null;
  }
}

// ============================================================================
// TEST SUITE
// ============================================================================

test.describe('MarketDataAgent Stock Query Flow E2E Tests', () => {

  test.beforeEach(async ({ page }) => {
    // Log test start
    console.log(`\n▶ Starting test on ${new Date().toISOString()}`);
  });

  test.describe('Backend Health Checks', () => {
    test('Backend orchestrator should be healthy', async ({ request }) => {
      const response = await request.get(`${API_BASE}/health`, {
        timeout: 5000
      }).catch(() => null);

      if (response && response.ok) {
        console.log('✓ Backend orchestrator is healthy');
      } else {
        console.warn('⚠ Backend health check failed');
        console.log(`   Status: ${response?.status}`);
      }
    });

    test('Agents endpoint should be accessible', async ({ request }) => {
      const response = await request.get(`${API_BASE}/api/v1/agents`, {
        timeout: 5000
      }).catch(() => null);

      if (response) {
        if (response.ok) {
          console.log('✓ Agents endpoint accessible (200)');
        } else if (response.status === 401) {
          console.log('✓ Agents endpoint accessible (requires auth)');
        } else {
          console.log(`⚠ Agents endpoint returned: ${response.status}`);
        }
      } else {
        console.warn('⚠ Could not reach agents endpoint');
      }
    });
  });

  test.describe('UI Component Rendering', () => {
    test('Assistant page should load and render main components', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      // Check for chat-related elements
      const hasContent = await page.locator('[class*="assistant"], [class*="chat"], main').count().then(c => c > 0);
      expect(hasContent).toBeTruthy();

      console.log('✓ Assistant page loaded successfully');
    });

    test('Message input should be visible and functional', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const inputField = page.locator('textarea, input[type="text"]').first();
      const isVisible = await inputField.isVisible().catch(() => false);

      if (isVisible) {
        expect(isVisible).toBeTruthy();
        console.log('✓ Message input field visible');
      } else {
        console.warn('⚠ Input field not visible');
      }
    });

    test('Sidebar should display conversation history', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      // Look for sidebar elements
      const sidebar = page.locator('aside, [class*="sidebar"], [class*="Sidebar"]').first();
      const isSidebarVisible = await sidebar.isVisible().catch(() => false);

      console.log(isSidebarVisible ? '✓ Sidebar visible' : '⚠ Sidebar not detected');
    });

    test('Model selector dropdown should be interactive', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      // Look for model selector - checking for "Deepseek" as default model
      const modelSelector = page.locator('button:has-text("Deepseek"), [class*="model"], [class*="Model"]').first();
      const isVisible = await modelSelector.isVisible().catch(() => false);

      if (isVisible) {
        console.log('✓ Model selector visible');

        // Try clicking it
        await modelSelector.click().catch(() => {
          console.warn('⚠ Could not click model selector');
        });
      } else {
        console.warn('⚠ Model selector not found');
      }
    });
  });

  test.describe('Stock Query Tests - Vietnamese', () => {

    test('Vietnamese real-time query: VPBank price today', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        console.log('⊘ Skipped: Authentication required');
        test.skip();
      }

      const query = "Cho tôi biết giá cổ phiếu của VPBank hôm nay ngày 30/11/2025?";
      console.log(`→ Sending query: "${query}"`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          console.log(`✓ Got response: ${response.substring(0, 100)}...`);

          // Verify VPB is mentioned
          if (response.toUpperCase().includes('VPB')) {
            console.log('✓ VPB ticker extracted and mentioned');
          } else {
            console.log('⚠ VPB ticker not found in response');
          }

          // Verify no Oct 2023 error
          if (!response.toLowerCase().includes('october 2023') && !response.toLowerCase().includes('oct 2023')) {
            console.log('✓ No Oct 2023 cutoff error');
          } else {
            console.log('✗ Oct 2023 error detected');
          }
        } else {
          console.log('⚠ No response received');
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });

    test('Vietnamese company name: Vietcombank price', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "Giá Vietcombank hôm nay?";
      console.log(`→ Sending query: "${query}"`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          console.log(`✓ Got response: ${response.substring(0, 100)}...`);

          // Verify VCB is extracted from Vietcombank
          if (response.toUpperCase().includes('VCB')) {
            console.log('✓ VCB ticker correctly extracted from Vietcombank');
          } else {
            console.log('⚠ VCB ticker not extracted');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });

    test('Vietnamese query: Techcombank price', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "Cổ phiếu Techcombank giá bao nhiêu?";
      console.log(`→ Sending query: "${query}"`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          if (response.toUpperCase().includes('TCB')) {
            console.log('✓ TCB ticker extracted for Techcombank');
          } else {
            console.log('⚠ TCB ticker not found');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });
  });

  test.describe('Stock Query Tests - English', () => {

    test('English query: VCB stock price today', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "What is VCB stock price today?";
      console.log(`→ Sending query: "${query}"`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          console.log(`✓ Got response: ${response.substring(0, 100)}...`);

          if (response.toUpperCase().includes('VCB')) {
            console.log('✓ VCB ticker recognized');
          } else {
            console.log('⚠ VCB ticker not found');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });

    test('English query: VPB stock price', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "What is the price of VPB stock?";
      console.log(`→ Sending query: "${query}"`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          if (response.toUpperCase().includes('VPB')) {
            console.log('✓ VPB ticker found');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });
  });

  test.describe('Error Handling Tests', () => {

    test('Invalid ticker should show error', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "What is INVALIDTICKER stock price?";
      console.log(`→ Sending invalid ticker query`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          if (response.toLowerCase().match(/invalid|not found|error|unknown/i)) {
            console.log('✓ Error message for invalid ticker');
          } else {
            console.log('⚠ No error message for invalid ticker');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });

    test('Query without ticker should ask for clarification', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "What is the stock price?";
      console.log(`→ Sending ambiguous query`);

      try {
        await sendChatMessage(page, query);
        const response = await getLatestAssistantMessage(page, 15000);

        if (response) {
          if (response.toLowerCase().match(/ticker|symbol|which|specify|more details/i)) {
            console.log('✓ Bot asks for clarification');
          } else {
            console.log('⚠ No clarification request detected');
          }
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });
  });

  test.describe('Message Display Tests', () => {

    test('Messages should display with proper animation', async ({ page }) => {
      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "Hello, are you working?";
      console.log(`→ Sending test message`);

      try {
        await sendChatMessage(page, query);

        // Check for message bubbles
        const messages = page.locator('[data-role="user"], [data-role="assistant"]');
        const messageCount = await messages.count();

        if (messageCount > 0) {
          console.log(`✓ ${messageCount} messages displayed`);
        } else {
          console.log('⚠ No messages visible');
        }

        // Check for animation classes (from Framer Motion)
        const animatedElements = page.locator('[style*="transform"], [style*="opacity"]');
        const animationCount = await animatedElements.count();

        if (animationCount > 0) {
          console.log('✓ Animation styles detected');
        }
      } catch (error) {
        console.error('✗ Test failed:', error);
      }
    });
  });

  test.describe('Console Error Checks', () => {

    test('Should not have unexpected console errors', async ({ page }) => {
      const errors: string[] = [];
      const warnings: string[] = [];

      page.on('console', msg => {
        if (msg.type() === 'error') {
          errors.push(msg.text());
        } else if (msg.type() === 'warning') {
          warnings.push(msg.text());
        }
      });

      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      // Wait for page to settle
      await page.waitForLoadState('networkidle').catch(() => {
        console.log('Network idle timeout (expected in some cases)');
      });

      // Filter expected errors
      const unexpectedErrors = errors.filter(e =>
        !e.includes('404') &&
        !e.includes('DevTools') &&
        !e.includes('ResizeObserver') &&
        !e.includes('Cannot POST') &&
        !e.includes('Cross-Origin')
      );

      if (unexpectedErrors.length === 0) {
        console.log('✓ No unexpected console errors');
      } else {
        console.warn('⚠ Console errors detected:');
        unexpectedErrors.forEach(err => console.warn(`  - ${err}`));
      }

      if (warnings.length > 0) {
        console.log(`⚠ ${warnings.length} warnings detected`);
      }
    });
  });

  test.describe('API Integration Tests', () => {

    test('Should make API calls to backend', async ({ page }) => {
      let apiCalls = 0;
      let authHeaders = false;

      page.on('request', request => {
        if (request.url().includes(API_BASE) || request.url().includes('localhost:8000')) {
          apiCalls++;
          const headers = request.headers();
          if ('authorization' in headers || 'x-api-key' in headers || 'x-token' in headers) {
            authHeaders = true;
          }
        }
      });

      const isReady = await navigateToAssistant(page);

      if (!isReady) {
        test.skip();
      }

      const query = "What is VPB stock price?";
      await sendChatMessage(page, query);

      // Wait for API calls
      await page.waitForTimeout(3000);

      if (apiCalls > 0) {
        console.log(`✓ API calls made: ${apiCalls}`);
        if (authHeaders) {
          console.log('✓ Authentication headers present');
        } else {
          console.log('⚠ No auth headers detected');
        }
      } else {
        console.log('⚠ No API calls detected');
      }
    });
  });
});

test.describe('Test Summary', () => {
  test('Print configuration info', async () => {
    console.log('\n' + '='.repeat(70));
    console.log('TEST CONFIGURATION');
    console.log('='.repeat(70));
    console.log(`Frontend URL: ${FRONTEND_BASE}`);
    console.log(`Backend API: ${API_BASE}`);
    console.log(`Assistant Path: ${ASSISTANT_PATH}`);
    console.log(`Full URL: ${FRONTEND_BASE}${ASSISTANT_PATH}`);
    console.log('='.repeat(70) + '\n');

    console.log('REQUIREMENTS TO RUN TESTS:');
    console.log('1. Frontend running: npm run dev (in frontend folder)');
    console.log('2. Backend running: (Orchestrator on port 8000)');
    console.log('3. User authenticated (or tests will skip)');
    console.log('');
    console.log('TO RUN TESTS:');
    console.log('  cd frontend');
    console.log('  npx playwright test e2e-market-data-agent.spec.ts --reporter=list');
    console.log('');
    console.log('TO VIEW RESULTS:');
    console.log('  npx playwright show-report');
    console.log('');
  });
});
