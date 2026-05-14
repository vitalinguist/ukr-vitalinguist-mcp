# PR to modelcontextprotocol/servers

**Target repo**: https://github.com/modelcontextprotocol/servers

**Section**: "Community Servers" (alphabetical by name)

**Entry to insert** (under "U" or wherever alphabetical):

```markdown
- **[ukr-vitalinguist](https://github.com/vitalinguist/ukr-vitalinguist-mcp)** - Ukrainian language reference: grammar check, surzhyk detection, authentic-rendering lookup. Backed by 29.5k EN→UA senses (Балла 1996), 6k+ antisurzhyk calque pairs (Сербенська, Караванський, Антоненко-Давидович), and a fine-tuned russianism model.
```

**PR title**:
```
Add ukr-vitalinguist (Ukrainian language grammar + surzhyk MCP)
```

**PR body**:
```
Adds the ukr-vitalinguist MCP server to the Community Servers section.

**What it does**

Wraps the public ukr.vitalinguist.com API as MCP tools so AI assistants can:
- Check Ukrainian text for grammar/spelling/punctuation/surzhyk
- Detect calques (russianisms) with sourced corrections from antisurzhyk
  literature (Сербенська, Караванський, Антоненко-Давидович)
- Look up authentic Ukrainian renderings for English words with sense
  splits, backed by a 29.5k-sense corpus
- Search the EN→UA sense index by CEFR level

**Why it's useful**

AI tooling for under-served languages typically pulls from sparse,
contaminated training data; native speakers of Ukrainian frequently
report AI outputs riddled with russianisms. This server gives the AI
a citable, deterministic, open-data fallback every time it touches
Ukrainian.

**Quality**

- Public, working repo with README + install snippets for Claude Desktop,
  Cursor, Cline, Continue, Windsurf, Claude Code
- MIT licensed (data CC BY-SA 4.0 with citation flow back to source)
- Every tool response includes a `citation` block with the source URL
- Tested end-to-end against the production API

**Install line for users**:
\`\`\`json
{"mcpServers": {"ukr-vitalinguist": {"command": "uvx", "args": ["ukr-vitalinguist-mcp"]}}}
\`\`\`
```

**Submission path**:
1. Fork modelcontextprotocol/servers
2. Edit README.md, add entry alphabetically in Community Servers
3. Commit + open PR with title/body above
4. Will need to also update the table-of-contents anchor if they use one
