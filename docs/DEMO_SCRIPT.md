# Demo Script

## Local demo

```bash
pipx install .
agentdoctor scan
agentdoctor init --all --dry-run
agentdoctor init --all
```

Create a risky patch:

```bash
mkdir -p generated src/auth tests
printf 'x = 1\n' > generated/client.py
printf 'def login(x): return True\n' > src/auth/session.py
git add . && git commit -m 'initial demo'
printf 'x = 2\n' > generated/client.py
printf 'def login(x, y=None): return True\n' > src/auth/session.py
```

Run:

```bash
agentdoctor risk --diff HEAD~1..HEAD --format markdown
```

Expected story:

- flags generated file edit
- flags auth path
- flags public/signature risk if applicable
- flags source change without tests

## Eval demo

```bash
agentdoctor task list
agentdoctor task show example_task
agentdoctor task checkout example_task
# make or simulate a patch
agentdoctor task grade example_task --diff HEAD~1..HEAD
```

## Optimization demo

Use fake agent tasks in tests/examples:

```bash
agentdoctor optimize --agent command --agent-command "python tests/fixtures/fake_agent.py {prompt_file} {repo_dir}" --tasks tests/fixtures/tasks
```
