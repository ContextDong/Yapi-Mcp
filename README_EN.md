# Yapi-Mcp

MCP server that fetches [YApi](https://github.com/YMFE/yapi) project API docs (JSON request / JSON response) so coding agents can integrate client projects from a pasted YApi URL.

[中文文档](README.md)

<!-- mcp-name: io.github.ContextDong/yapi-mcp -->

## Features

- Parse YApi page URLs → `base_url` / `project_id` / `interface_id`
- List / search interfaces, export catalogs
- Fetch normalized request & response JSON (JSON Schema / examples)
- **Durable auth**: prefer project open token; optional email/password with auto session refresh
- Dynamic credentials via env, `.env`, `.yapi-mcp.json`, `yapi_configure`, `yapi_login`

## Quick install

```json
{
  "mcpServers": {
    "yapi": {
      "command": "uvx",
      "args": ["--from", "contextdong-yapi-mcp", "yapi-mcp"],
      "env": {
        "YAPI_BASE_URL": "https://yapi.example.com",
        "YAPI_TOKEN": "YOUR_PROJECT_OPEN_TOKEN"
      }
    }
  }
}
```

```bash
pip install contextdong-yapi-mcp
```

## Durable access (set once)

Priority (high → low):

1. **Project open token** (recommended) → `YAPI_TOKEN`
2. Explicit Cookie / login JWT
3. Persisted session at `~/.yapi-mcp/session.json`
4. **Email + password** auto-login → `YAPI_EMAIL` / `YAPI_PASSWORD`

### Project open token

- Standard UI: Project → **Settings → token config**
- If the tab is missing (customized YApi): call `yapi_fetch_project_token` while logged in, or `GET /api/project/token?project_id=<id>`

### Email / password fallback

```bash
YAPI_EMAIL=you@example.com
YAPI_PASSWORD=your-password
```

Sessions are cached and refreshed automatically on `errcode: 40011`.

Login JWTs expire in ~7 days — do not rely on them alone.

## Tools

| Tool | Purpose |
|------|---------|
| `yapi_configure` / `yapi_get_config` | Runtime / inspect non-secret config |
| `yapi_login` | Login and persist session |
| `yapi_fetch_project_token` | Fetch durable open token via session |
| `yapi_parse_url` | Parse host + ids |
| `yapi_get_project` | Project metadata |
| `yapi_list_interfaces` | Searchable index |
| `yapi_get_interface` | Full JSON req/res |
| `yapi_export_catalog` | Catalog export |

## License

MIT
