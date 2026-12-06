# ──────────────────────────────────────────────
# Luck Platform — Load Test (k6)
# ──────────────────────────────────────────────

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Custom metrics
const errorRate = new Rate('errors');
const apiLatency = new Trend('api_latency');
const wsLatency = new Trend('ws_latency');
const requestCount = new Counter('requests_total');

// Test configuration
export const options = {
  stages: [
    { duration: '2m', target: 50 },   // Ramp up to 50 users
    { duration: '5m', target: 100 },  // Ramp up to 100 users
    { duration: '10m', target: 200 }, // Ramp up to 200 users
    { duration: '10m', target: 500 }, // Ramp up to 500 users
    { duration: '10m', target: 1000 },// Ramp up to 1000 users
    { duration: '5m', target: 1000 }, // Stay at 1000 users
    { duration: '2m', target: 0 },    // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    http_req_failed: ['rate<0.01'],
    errors: ['rate<0.01'],
  },
};

// Base URL from environment
const BASE_URL = __ENV.BASE_URL || 'https://luck.example.com';
const API_URL = `${BASE_URL}/api`;

export function setup() {
  // Login and get auth token
  const loginRes = http.post(`${API_URL}/auth/login`, JSON.stringify({
    email: 'loadtest@luck.example.com',
    password: 'LoadTest123!'
  }), {
    headers: { 'Content-Type': 'application/json' },
  });

  check(loginRes, { 'login successful': (r) => r.status === 200 });
  const token = loginRes.json('access_token');
  return { token };
}

export default function (data) {
  const headers = {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${data.token}`,
  };

  // 1. Health check (no auth)
  let res = http.get(`${BASE_URL}/health`);
  check(res, { 'health check ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 2. Get user profile
  res = http.get(`${API_URL}/users/me`, { headers });
  check(res, { 'profile ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 3. List charts
  res = http.get(`${API_URL}/charts?limit=20`, { headers });
  check(res, { 'charts list ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 4. Create chart (write operation)
  const chartData = {
    name: `LoadTest_${__VU}_${__ITER}`,
    birth_date: '1990-01-01',
    birth_time: '12:00:00',
    birth_place: 'New York, NY, USA',
    latitude: 40.7128,
    longitude: -74.0060,
    timezone: 'America/New_York',
    ayanamsa: 'lahiri',
    house_system: 'placidus',
  };
  res = http.post(`${API_URL}/charts`, JSON.stringify(chartData), { headers });
  check(res, { 'create chart ok': (r) => r.status === 201 });
  errorRate.add(res.status !== 201);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  const chartId = res.json('id');

  // 5. Get chart details
  if (chartId) {
    res = http.get(`${API_URL}/charts/${chartId}`, { headers });
    check(res, { 'chart detail ok': (r) => r.status === 200 });
    errorRate.add(res.status !== 200);
    apiLatency.add(res.timings.duration);
    requestCount.add(1);
  }

  // 6. Generate prediction
  if (chartId) {
    const predData = {
      chart_id: chartId,
      prediction_type: 'yearly',
      time_range: '2025-01-01/2025-12-31',
      focus_area: 'general',
    };
    res = http.post(`${API_URL}/predictions`, JSON.stringify(predData), { headers });
    check(res, { 'prediction ok': (r) => r.status === 200 });
    errorRate.add(res.status !== 200);
    apiLatency.add(res.timings.duration);
    requestCount.add(1);
  }

  // 7. Kundali matching
  const matchData = {
    chart1_id: chartId,
    chart2_birth_date: '1992-06-15',
    chart2_birth_time: '18:30:00',
    chart2_birth_place: 'Los Angeles, CA, USA',
    chart2_latitude: 34.0522,
    chart2_longitude: -118.2437,
    chart2_timezone: 'America/Los_Angeles',
  };
  res = http.post(`${API_URL}/matching`, JSON.stringify(matchData), { headers });
  check(res, { 'matching ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 8. Chat message (SSE)
  res = http.post(`${API_URL}/chat/message`, JSON.stringify({
    message: 'What does my chart say about career?',
    chart_id: chartId,
  }), { headers });
  check(res, { 'chat ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 9. Marketplace search
  res = http.get(`${API_URL}/marketplace/astrologers?limit=10`, { headers });
  check(res, { 'marketplace ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  // 10. Billing info
  res = http.get(`${API_URL}/billing/usage`, { headers });
  check(res, { 'billing usage ok': (r) => r.status === 200 });
  errorRate.add(res.status !== 200);
  apiLatency.add(res.timings.duration);
  requestCount.add(1);

  sleep(1);
}

export function teardown(data) {
  // Logout
  const headers = {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${data.token}`,
  };
  http.post(`${API_URL}/auth/logout`, null, { headers });
}