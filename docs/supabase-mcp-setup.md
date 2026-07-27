# Supabase MCP Server Setup Guide

## Overview
The Supabase MCP server connects your AI assistants (OpenCode agents) to your Supabase project using OAuth 2.1 authentication. No API keys are stored — all authentication happens through a secure browser-based OAuth flow.

**Package:** `@supabase/mcp-server-supabase` v0.9.0
**Authentication:** OAuth 2.1 (no API keys)
**Repository:** https://github.com/supabase/mcp

---

## Prerequisites
- Node.js 18+ with npm
- GitHub account (for Supabase login)
- Browser for OAuth authentication

---

## Step 1: Create Supabase Project (✅ Done)

- **Project Name:** `groceros`
- **Project Ref:** `ktokhoprtqvsstjdhvcj`
- **Project URL:** `https://ktokhoprtqvsstjdhvcj.supabase.co`
- **Region:** US West (us-west-1)
- **Plan:** Free tier

---

## Step 2: MCP Server Configuration

The MCP server is configured in `opencode.json`:

```json
{
  "mcp": {
    "supabase": {
      "type": "remote",
      "url": "https://mcp.supabase.com/mcp?project_ref=ktokhoprtqvsstjdhvcj&features=docs%2Caccount%2Cdatabase%2Cdebugging%2Cdevelopment%2Cfunctions%2Cbranching",
      "enabled": true
    }
  }
}
```

**Enabled features:**
- `docs` — Supabase documentation access
- `account` — Account/project management
- `database` — Read/write SQL queries, schema management
- `debugging` — Error investigation tools
- `development` — Development environment tools
- `functions` — Edge functions management
- `branching` — Database branching support
```

**How OAuth works:**
1. OpenCode starts → detects MCP server config
2. First MCP tool call → triggers OAuth flow
3. Browser opens → you log in to Supabase
4. Grant permissions → select your project
5. Token stored securely by OpenCode
6. Subsequent calls use cached token (auto-refreshes)

**No API keys, no .env files, no secrets to manage.**

---

## Step 3: Testing the Connection

### Basic Test
In OpenCode, ask:
```
List all tables in the Supabase database
```

Expected response: Empty list `[]` for a new project.

### Comprehensive Tests

**Test read operations:**
```
Describe the schema of the "stores" table
```

**Test write operations:**
```
Create a test table called "test_mcp" with columns: id (serial primary key), name (text)
```

**Test auth operations:**
```
List all users in Supabase auth
```

---

## Available Tools

The Supabase MCP server provides these tool groups:

### Database Tools
- `list_tables` — List all tables
- `describe_table` — Get table schema
- `execute_sql` — Run SQL queries (read/write)
- `list_extensions` — List PostgreSQL extensions

### Auth Tools
- `list_users` — List all users
- `get_user` — Get user by ID
- `create_user` — Create new user
- `update_user` — Update user attributes
- `delete_user` — Delete user

### Edge Functions
- `list_edge_functions` — List deployed functions
- `deploy_edge_function` — Deploy a function
- `delete_edge_function` — Remove a function

### Storage Tools
- `list_buckets` — List storage buckets
- `create_bucket` — Create new bucket
- `upload_file` — Upload a file
- `delete_file` — Delete a file

### Management Tools
- `get_project_url` — Get project URL
- `list_organizations` — List organizations
- `apply_migration` — Apply database migration

---

## Security

### OAuth Flow
- ✅ No API keys in code
- ✅ Token auto-refresh
- ✅ Revocable access
- ✅ User-specific authentication

### Best Practices
1. **Production vs Development:**
   - Use separate projects for dev/staging/production
   - The MCP URL supports `?project_ref=xxx&read_only=true` for production

2. **Read-only mode for production:**
   ```json
   "url": "https://mcp.supabase.com/mcp?read_only=true"
   ```

3. **Review permissions regularly:**
   - Go to Supabase Dashboard → Settings → API
   - Review authorized OAuth applications
   - Revoke unused access

4. **Enable RLS (Row Level Security):**
   - In Supabase Dashboard → Authentication → Policies
   - Enable RLS on all tables

---

## Troubleshooting

### MCP Server Not Connecting
**Check:** OpenCode is running with the updated config
```
Restart OpenCode after config changes
```

### OAuth Flow Issues
**Symptoms:** Browser doesn't open, or stuck on login page
**Fix:**
- Ensure your browser is the default
- Try clearing browser cache
- Check internet connectivity

### Token Expiry
**Symptoms:** MCP calls suddenly fail
**Fix:**
- Tokens auto-refresh, but if issues persist:
- Remove OAuth access in Supabase Dashboard
- Restart OpenCode to trigger new OAuth flow

### Permission Errors
**Symptoms:** "Insufficient permissions" on write operations
**Fix:**
- Check you selected the correct project during OAuth
- Verify you have the right role in Supabase (owner/admin)

### Package Issues
```bash
# Reinstall the package
cd .opencode
npm install

# Verify version
npx @supabase/mcp-server-supabase --version
```

---

## Configuration Reference

### Full MCP URL Options
```
https://mcp.supabase.com/mcp?project_ref=xxx&read_only=true&features=database,auth
```

| Parameter | Description |
|-----------|-------------|
| `project_ref` | Lock to specific project (optional) |
| `read_only` | Disable write operations (optional) |
| `features` | Comma-separated: `database`, `auth`, `storage`, `edge-functions`, `docs` |

### OpenCode MCP Config Format
```json
{
  "mcp": {
    "supabase": {
      "type": "remote",
      "url": "https://mcp.supabase.com/mcp?project_ref=ktokhoprtqvsstjdhvcj&features=docs%2Caccount%2Cdatabase%2Cdebugging%2Cdevelopment%2Cfunctions%2Cbranching",
      "enabled": true
    }
  }
}
```

---

## Next Steps

After Supabase MCP is working:
1. Set up **Google Cloud MCP** for VM management
2. Configure **gcloud CLI MCP** for deployment operations
3. Create **database migration scripts** for Supabase

---

## Resources
- Supabase MCP Docs: https://supabase.com/mcp
- GitHub Repository: https://github.com/supabase/mcp
- Official Docs: https://supabase.com/docs/guides/getting-started/mcp
- MCP Protocol: https://modelcontextprotocol.io
