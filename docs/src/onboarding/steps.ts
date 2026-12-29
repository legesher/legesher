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
 * the page it links to, so they can change without a new prompt. It asks for the
 * full text because some agents read a web page through a tool that sums it up,
 * and a summary loses the commands and the rules that protect a project.
 */
export const AGENT_PROMPT = `Set me up with Legesher, so I can write code in my language.
Read the full text of ${AGENT_SETUP_URL} (use curl if you can, not a summary) and follow it.`;

const MCP_README = 'libs/mcp/README.md';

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
