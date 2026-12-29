// What the onboarding page offers, as data. Every command and config here is
// copied from a published document, named in `source`, and
// tests/onboarding.spec.ts checks each one against that document, so a step
// that is not documented cannot appear on the page.

/**
 * The page a person's coding agent reads and follows to set Legesher up with
 * them (public/agent-setup.md, served as written).
 */
export const AGENT_SETUP_URL = 'https://docs.legesher.io/agent-setup.md';

/**
 * What a person copies into their coding agent. It names no language: the site
 * does not know which ones a reader has, so the agent asks. The steps are on
 * the page it links to, so they can change without a new prompt.
 */
export const AGENT_PROMPT = `Set me up with Legesher, so I can write code in my language.
Read ${AGENT_SETUP_URL} and follow it.`;

/** One way to connect an AI agent to Legesher's MCP server. */
export interface Agent {
  id: string;
  /** The client's name, as the MCP server's README heads its section. */
  name: string;
  /** Where the config goes, as the README says it (inline code in backticks). */
  where: string | null;
  /** The command or the config. JSON configs leave out the optional `env` block. */
  code: string;
  lang: 'bash' | 'json';
}

const MCP_README = 'libs/mcp/README.md';

// Configs keep the README's own layout, less its optional `env` line.
const mcpServers = `{
  "mcpServers": {
    "legesher": {
      "command": "uvx",
      "args": ["legesher-mcp"]
    }
  }
}`;

/** The clients in the order the README's "Client configuration" lists them. */
export const AGENTS: Agent[] = [
  {
    id: 'claude-desktop',
    name: 'Claude Desktop',
    where: '`claude_desktop_config.json` (Settings → Developer → Edit Config)',
    code: mcpServers,
    lang: 'json',
  },
  {
    id: 'claude-code',
    name: 'Claude Code',
    where: null,
    code: 'claude mcp add legesher -- uvx legesher-mcp',
    lang: 'bash',
  },
  {
    id: 'cursor',
    name: 'Cursor',
    where: '`.cursor/mcp.json` (project) or `~/.cursor/mcp.json` (global)',
    code: mcpServers,
    lang: 'json',
  },
  {
    id: 'vs-code',
    name: 'VS Code',
    where:
      '`.vscode/mcp.json` (workspace) or the user-level `mcp.json` (Command Palette: *MCP: Open User Configuration*)',
    code: `{
  "servers": {
    "legesher": {
      "type": "stdio",
      "command": "uvx",
      "args": ["legesher-mcp"]
    }
  }
}`,
    lang: 'json',
  },
  {
    id: 'zed',
    name: 'Zed',
    where: '`settings.json` → `context_servers`',
    code: `{
  "context_servers": {
    "legesher": {
      "command": {
        "path": "uvx",
        "args": ["legesher-mcp"]
      }
    }
  }
}`,
    lang: 'json',
  },
];

export const AGENTS_SOURCE = MCP_README;

/** The three ways to set up, in step 3 of the checklist: a title and its commands. */
export interface SetupWay {
  id: string;
  title: string;
  /** One or two short commands, run in order. */
  commands: string[];
  /** The repository file that gives every one of these commands. */
  source: string;
}

export const SETUP_WAYS: SetupWay[] = [
  {
    // The extension alone starts with a "server missing" warning; the
    // language server it needs is the second command.
    id: 'ide',
    title: 'IDE Extension',
    commands: ['code --install-extension legesher.legesher-vscode', 'pipx install legesher-language-server'],
    source: 'libs/vs-code/README.md',
  },
  {
    // The only install command a public document gives for the CLI.
    id: 'terminal',
    title: 'Terminal',
    commands: ['pip install legesher'],
    source: 'libs/legesher/README.md',
  },
  {
    id: 'assistant',
    title: 'AI assistant',
    commands: ['claude mcp add legesher -- uvx legesher-mcp'],
    source: MCP_README,
  },
];

export interface ChecklistStep {
  id: string;
  title: string;
}

export const CHECKLIST_STEPS: ChecklistStep[] = [
  { id: 'account', title: 'Create your account' },
  { id: 'languages', title: 'Choose your languages' },
  { id: 'setup', title: 'Set up where you code' },
  { id: 'repository', title: 'Connect a repository' },
];

/** The ticks live in this browser only, under this key. */
export const CHECKLIST_STORAGE_KEY = 'legesher-onboarding-checklist';
