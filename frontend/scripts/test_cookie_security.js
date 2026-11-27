import fs from 'node:fs';

const content = fs.readFileSync('frontend/nuxt.config.ts', 'utf8');

let passed = 0;
let failed = 0;

function check(name, condition) {
  if (condition) {
    passed++;
    console.log(`  PASS  ${name}`);
  } else {
    failed++;
    console.log(`  FAIL  ${name}`);
  }
}

console.log('\n--- Test Suite: Supabase Cookie Security Configuration (Finding #3) ---');

// Test 1: cookieOptions configuration existence
check('cookieOptions exists in nuxt.config.ts', content.includes('cookieOptions:'));

// Test 2: sameSite setting
check('sameSite is configured as "lax"', content.includes("sameSite: 'lax'"));

// Test 3: maxAge configured
check('maxAge is 8 hours', content.includes("maxAge: 60 * 60 * 8"));

// Test 4: secure condition covers production and HTTPS SITE_URL
const secureCondition = "secure: process.env.NODE_ENV === 'production' || !!process.env.SITE_URL?.startsWith('https://')";
check('secure flag has dual hardening (production + https URL)', content.includes(secureCondition));

// Test 5: Verify environment evaluation logic
function evaluateSecure(nodeEnv, siteUrl) {
  return nodeEnv === 'production' || !!siteUrl?.startsWith('https://');
}

check('secure is false on dev HTTP localhost', evaluateSecure('development', 'http://localhost:3000') === false);
check('secure is false on dev HTTP LAN IP', evaluateSecure('development', 'http://10.9.210.249:3000') === false);
check('secure is true on production without SITE_URL', evaluateSecure('production', undefined) === true);
check('secure is true on production with https SITE_URL', evaluateSecure('production', 'https://langkahtani.com') === true);
check('secure is true on dev behind HTTPS tunnel', evaluateSecure('development', 'https://dev.langkahtani.com') === true);

// Test 6: Verify httpOnly is NOT hardcoded to true (which would break @supabase/ssr browser client)
check('httpOnly is not set to true (incompatible with @supabase/ssr)', !content.includes('httpOnly: true'));

// Test 7: Verify OAuth callback and redirect routes unchanged
check('callback route configured', content.includes("callback: '/auth/callback'"));
check('login route configured', content.includes("login: '/auth'"));

console.log(`\n==================================================`);
console.log(`  ${passed} passed / ${failed} failed`);
if (failed > 0) process.exit(1);
console.log('  All Supabase cookie security tests passed.\n');
