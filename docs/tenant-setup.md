# Tenant Setup Guide — Luck Vedic Astrology SaaS

**Version:** 1.0
**Last Updated:** 2026-12-06

---

## Overview

Luck Platform is a multi-tenant SaaS where each tenant represents an independent astrology business (astrologer, agency, or platform). This guide covers tenant provisioning, configuration, and management.

---

## Tenant Lifecycle

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Create    │────▶│  Configure  │────▶│   Launch    │────▶│  Operate    │
│  Tenant     │     │  Settings   │     │  (Go Live)  │     │  & Monitor  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
       │                   │                   │                   │
       ▼                   ▼                   ▼                   ▼
  • Name, slug        • Branding           • DNS setup        • Users
  • Domain            • Plans              • SSL cert         • Billing
  • Contact email     • Features           • Test flows       • Usage
  • Initial plan      • Integrations       • Go live          • Support
```

---

## Creating a Tenant

### Via Admin API (Super Admin Only)

```bash
POST /api/v1/admin/tenants
Authorization: Bearer <super_admin_token>
Content-Type: application/json

{
  "name": "AstroVeda Consulting",
  "slug": "astroveda",
  "domain": "astroveda.example.com",
  "contact_email": "admin@astroveda.com",
  "plan": "pro"
}
```

**Response:**
```json
{
  "id": 42,
  "name": "AstroVeda Consulting",
  "slug": "astroveda",
  "domain": "astroveda.example.com",
  "contact_email": "admin@astroveda.com",
  "plan": "pro",
  "status": "active",
  "created_at": "2026-12-06T10:30:00Z",
  "branding": {
    "logo_url": null,
    "primary_color": "#1a1a2e",
    "secondary_color": "#16213e",
    "font_family": "Inter"
  },
  "settings": {
    "default_ayanamsa": "lahiri",
    "default_house_system": "placidus",
    "allowed_chart_types": ["natal", "transit", "synastry"],
    "enable_marketplace": true,
    "enable_ai_chat": true,
    "white_label": false
  }
}
```

### Via Admin Dashboard

1. Navigate to `/admin/tenants`
2. Click "Add Tenant"
3. Fill required fields:
   - **Name**: Display name (e.g., "AstroVeda Consulting")
   - **Slug**: URL-safe identifier (e.g., `astroveda`) — used in subdomain
   - **Domain**: Custom domain (optional, e.g., `astroveda.com`)
   - **Contact Email**: Admin notification email
   - **Plan**: `free`, `basic`, `pro`, `enterprise`
4. Click "Create Tenant"
5. System creates:
   - Tenant record with RLS policies
   - Default roles/permissions
   - Admin user (invitation email sent)
   - Default settings

---

## Tenant Configuration

### Branding (White-label)

```json
{
  "branding": {
    "logo_url": "https://cdn.example.com/astroveda/logo.svg",
    "favicon_url": "https://cdn.example.com/astroveda/favicon.ico",
    "primary_color": "#1a1a2e",
    "secondary_color": "#16213e",
    "accent_color": "#f39c12",
    "font_family": "Inter, system-ui, sans-serif",
    "custom_css": "/* Optional custom CSS */",
    "email_template": "custom",
    "login_background": "https://cdn.example.com/astroveda/login-bg.jpg"
  }
}
```

**Applied to:**
- Frontend (Next.js theme provider)
- Email templates
- PDF reports
- Login/registration pages
- Marketplace astrologer cards

### Feature Settings

```json
{
  "settings": {
    "astrology": {
      "default_ayanamsa": "lahiri",
      "default_house_system": "placidus",
      "allowed_ayanamsas": ["lahiri", "raman", "krishnamurti"],
      "allowed_house_systems": ["placidus", "whole_sign", "equal", "koch"],
      "enabled_chart_types": ["natal", "transit", "synastry", "solar_return", "lunar_return"],
      "default_language": "en",
      "supported_languages": ["en", "hi", "ta", "te", "kn", "ml", "mr", "gu", "bn", "ur", "ar", "fa", "es", "fr", "de", "zh", "ja", "ko"]
    },
    "features": {
      "enable_marketplace": true,
      "enable_ai_chat": true,
      "enable_human_astrologers": true,
      "enable_reports": true,
      "enable_api_access": false,
      "enable_webhooks": false,
      "enable_white_label": false,
      "enable_custom_domain": false
    },
    "limits": {
      "charts_per_month": 500,
      "predictions_per_month": 200,
      "chat_messages_per_month": 1000,
      "api_calls_per_month": 10000,
      "max_chart_storage_mb": 100,
      "max_report_storage_mb": 500
    },
    "integrations": {
      "stripe": {
        "enabled": true,
        "connected_account_id": "acct_123...",
        "webhook_secret": "whsec_..."
      },
      "email": {
        "provider": "resend",
        "from_email": "noreply@astroveda.com",
        "reply_to": "support@astroveda.com"
      },
      "sms": {
        "provider": "twilio",
        "enabled": false
      },
      "push": {
        "provider": "firebase",
        "enabled": true
      }
    }
  }
}
```

### Plan Limits (Enforced by Middleware)

| Plan | Charts/Month | Predictions/Month | Chat/Month | API/Month | Features |
|------|-------------|-------------------|------------|-----------|----------|
| Free | 5 | 2 | 10 | 100 | Basic charts only |
| Basic | 50 | 20 | 100 | 1,000 | + Matching, Reports |
| Pro | 500 | 200 | 1,000 | 10,000 | + AI Chat, API, Webhooks |
| Enterprise | Unlimited | Unlimited | Unlimited | Unlimited | + White-label, Custom domain, SLA |

---

## DNS & Domain Setup

### Subdomain (Automatic)

```
Tenant slug: astroveda
Auto-provisioned: https://astroveda.luck.example.com
SSL: Automatic (Let's Encrypt wildcard)
```

### Custom Domain (Enterprise)

**Prerequisites:**
- Enterprise plan
- Domain ownership verified

**Steps:**

1. **Add CNAME Record:**
   ```
   Type: CNAME
   Name: @ (or www)
   Value: luck.example.com
   TTL: 300 (5 min)
   ```

2. **Add TXT Record (Verification):**
   ```
   Type: TXT
   Name: _luck-verify
   Value: luck-verify=<tenant_id>-<random_token>
   ```

3. **Configure in Admin:**
   ```bash
   PUT /api/v1/admin/tenants/42
   {
     "domain": "astroveda.com",
     "settings": {
       "features": {
         "enable_custom_domain": true
       }
     }
   }
   ```

4. **SSL Certificate:**
   - Certbot automatically provisions Let's Encrypt cert
   - Renewal: Automatic (every 60 days)
   - Wildcard not supported for custom domains (use subdomain per tenant)

5. **Verify:**
   ```bash
   curl -I https://astroveda.com/health
   # Should return 200 with tenant branding
   ```

---

## Admin User Setup

### Automatic Invitation

On tenant creation, system sends invitation email to `contact_email`:

```
Subject: Welcome to Luck Platform — Set up your admin account
Body:
  Click here to set your password: https://astroveda.luck.example.com/auth/set-password?token=xyz
  This link expires in 24 hours.
```

### Manual Admin Creation (API)

```bash
POST /api/v1/admin/tenants/42/users
Authorization: Bearer <super_admin_token>
Content-Type: application/json

{
  "email": "admin@astroveda.com",
  "name": "Priya Sharma",
  "role": "tenant_admin",
  "send_invitation": true
}
```

### Default Roles Created Per Tenant

| Role | Permissions | Description |
|------|-------------|-------------|
| `tenant_admin` | All tenant-scoped permissions | Full tenant management |
| `astrologer` | Charts, predictions, matchings, chat, marketplace | Professional astrologer |
| `premium_user` | Charts, predictions, matchings, reports, chat | Paid subscriber |
| `basic_user` | Charts, predictions (limited), reports | Basic plan user |
| `trial_user` | Charts (5/month), predictions (2/month) | Free trial |
| `support_agent` | Read-only access to users, charts, billing | Support staff |

---

## Billing Configuration

### Stripe Connect (Platform Model)

Luck uses Stripe Connect for multi-tenant billing:

```
Platform (Luck)          Tenant (AstroVeda)
     │                         │
     │  1. Create Connect      │
     │     Account             │
     ▼                         ▼
┌─────────┐              ┌─────────┐
│ Platform│─────────────▶│ Connected│
│ Account │   OAuth      │ Account  │
└─────────┘              └─────────┘
     │                         │
     │  2. Tenant onboards     │
     │     via Stripe Dashboard│
     ▼                         ▼
     │                         │
     │  3. Payments flow       │
     │     Platform → Tenant   │
     ▼                         ▼
```

**Setup:**
1. Tenant admin clicks "Connect Stripe" in `/settings/billing`
2. Redirected to Stripe OAuth flow
3. Onboard completes → `stripe_connected_account_id` saved
4. Platform takes application fee (configurable, default 10%)

### Webhook Configuration

**Platform Webhook (Luck):**
```
URL: https://api.luck.example.com/api/v1/webhooks/stripe
Events:
  - checkout.session.completed
  - invoice.paid
  - invoice.payment_failed
  - customer.subscription.updated
  - customer.subscription.deleted
  - charge.refunded
```

**Tenant Webhook (Optional):**
```
URL: https://astroveda.com/webhooks/stripe
Events: (same as above, filtered by tenant)
Headers: X-Luck-Tenant-ID: 42
```

### Plan Pricing (Example)

| Plan | Monthly | Yearly (20% off) | Stripe Price ID |
|------|---------|------------------|-----------------|
| Free | $0 | $0 | N/A |
| Basic | $29 | $278 | `price_basic_monthly` |
| Pro | $99 | $950 | `price_pro_monthly` |
| Enterprise | Custom | Custom | N/A |

---

## User Management

### Inviting Users

```bash
POST /api/v1/admin/tenants/42/users/invite
Authorization: Bearer <tenant_admin_token>
Content-Type: application/json

{
  "email": "astrologer@astroveda.com",
  "name": "Rajesh Kumar",
  "role": "astrologer",
  "send_email": true,
  "custom_message": "Welcome to AstroVeda! Please set up your profile."
}
```

### Bulk Import (CSV)

```
email,name,role,send_email
user1@example.com,User One,basic_user,true
user2@example.com,User Two,premium_user,true
astrologer@example.com,Rajesh,astrologer,true
```

```bash
POST /api/v1/admin/tenants/42/users/bulk-import
Authorization: Bearer <tenant_admin_token>
Content-Type: multipart/form-data

file: users.csv
```

### SSO Integration (Enterprise)

**Supported Providers:**
- Google Workspace (OIDC)
- Microsoft Entra ID (SAML/OIDC)
- Okta (SAML/OIDC)
- Custom SAML 2.0

**Configuration:**
```json
{
  "sso": {
    "enabled": true,
    "provider": "google",
    "config": {
      "client_id": "xxx.apps.googleusercontent.com",
      "client_secret": "xxx",
      "domain": "astroveda.com",
      "auto_provision": true,
      "default_role": "basic_user",
      "attribute_mapping": {
        "email": "email",
        "name": "name",
        "groups": "groups"
      }
    }
  }
}
```

---

## Monitoring & Operations

### Tenant Health Dashboard

**Admin Panel:** `/admin/tenants/42`

**Metrics:**
- Active users (7d, 30d)
- Charts created (trend)
- Predictions generated
- Chat sessions
- API calls
- Storage used
- Revenue (current period)
- Subscription status
- Error rate

### Alerts (Per Tenant)

| Alert | Condition | Action |
|-------|-----------|--------|
| Subscription past_due | Stripe status = past_due | Email admin, suspend features |
| Usage > 90% limit | Any meter > 90% | Email admin, offer upgrade |
| High error rate | > 5% 5xx errors | PagerDuty (platform) |
| Storage quota | > 80% used | Email admin |
| Failed webhooks | > 3 failures/hour | Retry + alert |

### Logs & Debugging

```bash
# View tenant-specific logs
docker compose logs backend | grep "tenant_id=42"

# Search audit logs
GET /api/v1/admin/tenants/42/audit-logs?limit=100

# Export tenant data (GDPR)
GET /api/v1/admin/tenants/42/export
```

---

## Troubleshooting

### Common Issues

| Issue | Cause | Resolution |
|-------|-------|------------|
| Tenant can't login | Domain not configured | Check DNS, SSL cert |
| Features missing | Plan not synced | Verify Stripe webhook, sync subscription |
| Charts not saving | RLS policy error | Check tenant_id in JWT, DB policies |
| Emails not sending | SMTP not configured | Configure tenant email settings |
| Marketplace empty | Feature disabled | Enable `enable_marketplace` in settings |
| Custom domain 404 | DNS not propagated | Wait for TTL, verify CNAME |

### Debug Commands

```bash
# Verify tenant exists
curl -H "Authorization: Bearer <token>" https://api.luck.example.com/api/v1/admin/tenants/42

# Check tenant settings
curl -H "Authorization: Bearer <token>" https://api.luck.example.com/api/v1/admin/tenants/42/settings

# Test tenant context
curl -H "Authorization: Bearer <tenant_user_token>" https://api.luck.example.com/api/v1/users/me

# Check subscription sync
curl -H "Authorization: Bearer <token>" https://api.luck.example.com/api/v1/admin/tenants/42/billing/sync
```

---

## Migration Checklist (New Tenant)

- [ ] Tenant created via API/UI
- [ ] Slug verified unique
- [ ] Domain configured (subdomain or custom)
- [ ] SSL certificate provisioned
- [ ] Branding uploaded (logo, colors, fonts)
- [ ] Settings configured (ayanamsa, house system, languages)
- [ ] Features enabled per plan
- [ ] Stripe Connect onboarded
- [ ] Webhooks configured
- [ ] Admin user invited + verified
- [ ] Test users created
- [ ] Test chart created
- [ ] Test prediction generated
- [ ] Test matching completed
- [ ] Test report generated
- [ ] Marketplace tested (if enabled)
- [ ] AI chat tested (if enabled)
- [ ] Billing flow tested (checkout, portal)
- [ ] Email templates verified
- [ ] DNS propagated (custom domain)
- [ ] Go-live announcement sent

---

## Decommissioning a Tenant

```bash
# 1. Suspend (reversible)
PUT /api/v1/admin/tenants/42
{ "status": "suspended" }

# 2. Export data (GDPR)
GET /api/v1/admin/tenants/42/export

# 3. Cancel Stripe subscription
POST /api/v1/admin/tenants/42/billing/cancel

# 4. Delete (irreversible, 30-day grace period)
DELETE /api/v1/admin/tenants/42?confirm=true
```

**Data Retention After Deletion:**
- Soft delete: 30 days (recoverable)
- Hard delete: After 30 days (GDPR compliance)
- Audit logs: Retained 7 years (legal requirement)
- Anonymized analytics: Retained indefinitely

---

## API Reference for Tenant Management

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/admin/tenants` | Create tenant |
| GET | `/api/v1/admin/tenants` | List tenants (paginated) |
| GET | `/api/v1/admin/tenants/{id}` | Get tenant details |
| PUT | `/api/v1/admin/tenants/{id}` | Update tenant |
| DELETE | `/api/v1/admin/tenants/{id}` | Delete tenant |
| GET | `/api/v1/admin/tenants/{id}/settings` | Get tenant settings |
| PUT | `/api/v1/admin/tenants/{id}/settings` | Update tenant settings |
| GET | `/api/v1/admin/tenants/{id}/branding` | Get branding |
| PUT | `/api/v1/admin/tenants/{id}/branding` | Update branding |
| POST | `/api/v1/admin/tenants/{id}/users` | Create user in tenant |
| POST | `/api/v1/admin/tenants/{id}/users/invite` | Invite user |
| POST | `/api/v1/admin/tenants/{id}/users/bulk-import` | Bulk import users |
| GET | `/api/v1/admin/tenants/{id}/audit-logs` | Get audit logs |
| GET | `/api/v1/admin/tenants/{id}/export` | Export tenant data (GDPR) |
| POST | `/api/v1/admin/tenants/{id}/billing/sync` | Sync Stripe subscription |
| POST | `/api/v1/admin/tenants/{id}/billing/cancel` | Cancel subscription |