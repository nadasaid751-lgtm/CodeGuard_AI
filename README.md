# CodeGuard AI

Intelligent Python Code Review System: a team of analysis agents that review Python code and produce one report.

## Problem
Reviewing code by hand for bugs, security risks, poor quality and wasted work takes time. CodeGuard AI does a first automatic pass and explains each finding with a suggested fix.

## Goals
- Save review time and catch problems early
- Raise awareness of common security mistakes
- Help beginners understand and learn from their mistakes
- The submitted code is only analyzed, **never executed**

## Project structure
```
CodeGuard_AI/
├── run.py                  start the whole app (backend + frontend)
├── README.md
├── backend/                Python / FastAPI
│   ├── requirements.txt
│   ├── cli.py              old command-line version (Bug Detective only)
│   ├── api/                web API: login, history, analyze
│   │   ├── main.py         app entry point (also serves ../frontend)
│   │   ├── routes_auth.py  register / login / me
│   │   ├── routes_analysis.py  analyze + history
│   │   ├── db.py, security.py, deps.py, schemas.py
│   ├── agents/             the four analysis agents
│   ├── core/orchestrator.py
│   ├── utils/report_generator.py
│   ├── sample_codes/
│   ├── tests/
│   └── data/               SQLite database + secret key (created on first run, git-ignored)
└── frontend/               plain HTML / CSS / JS (no build step)
    ├── index.html          sign in / create account
    ├── dashboard.html      analyze code
    ├── history.html        saved analyses
    ├── css/style.css       purple + gold theme
    └── js/                 common.js, report.js, login.js, dashboard.js, history.js
```

## Tools
Python, AST, Pylint, Bandit, FastAPI, SQLite, JWT, HTML/CSS/JS, Pytest.

## Agents
| Agent | File | Function | Job |
|---|---|---|---|
| Bug Detective | `backend/agents/bug_agent.py` | `analyze_bugs` | Syntax errors and Pylint errors/warnings |
| Security | `backend/agents/security_agent.py` | `analyze_security` | Unsafe patterns using Bandit |
| Code Quality | `backend/agents/quality_agent.py` | `analyze_quality` | Naming, docs, style, score out of 10 |
| Optimization | `backend/agents/optimization_agent.py` | `analyze_optimization` | Safe rewrite suggestions using AST |
| Orchestrator | `backend/core/orchestrator.py` | `run_analysis` | Runs the four agents, merges results, one failing agent never stops the others |

## Install
```
cd backend
pip install -r requirements.txt
```

## Run
From the project folder:
```
python run.py
```
Open http://127.0.0.1:8000, create an account, then analyze code. Every analysis is saved to that user's history.

Development with auto-reload: `cd backend && uvicorn api.main:app --reload`.

Optional environment variables: `CODEGUARD_SECRET` (JWT secret, otherwise a random one is saved in `backend/data/secret.key`), `CODEGUARD_TOKEN_HOURS` (default 24), `CODEGUARD_CORS` (allowed origins, default `*`), `CODEGUARD_DATA_DIR`.

## API
| Method | Path | Needs login | Job |
|---|---|---|---|
| POST | `/api/auth/register` | no | Create account, returns token |
| POST | `/api/auth/login` | no | Sign in with username or email |
| GET | `/api/auth/me` | yes | Current user |
| POST | `/api/analyze` | yes | Analyze code and save it to history |
| GET | `/api/history` | yes | List your analyses |
| GET / DELETE | `/api/history/{id}` | yes | Open or delete one analysis |
| DELETE | `/api/history` | yes | Clear your history |

Interactive docs: http://127.0.0.1:8000/docs

## Using the app
1. Create an account (or sign in)
2. On **Analyze**, paste code or upload a `.py` file, then press **Start analysis**
3. Read the summary and the four tabs, download the report if needed
4. Open **History** to see earlier analyses, download them, re-open the code in the editor, or delete them

## Tests
```
cd backend
python -m pytest tests
```
Sample files used for testing are in `backend/sample_codes/`. They are only analyzed, never run.

### Test results (actually run)
| Test case | Expected | Actual |
|---|---|---|
| Clean code | No major issues | 0 bugs, 0 security, quality 7.5/10, 0 optimizations |
| Buggy code (unused variable) | Detect code issues | 1 bug (unused variable), quality 4.0/10 |
| Syntax error code | Detect the syntax error | Syntax Error reported by the agents, Quality reports an error (expected) |
| Insecure code (`shell=True`) | Detect security warnings | 3 security findings |
| Empty code | Show validation message | Orchestrator returns `empty`, dashboard shows a warning |
| One agent failing | Other agents still show | Passed (orchestrator and dashboard tests) |

## Limits
The tools find known patterns only. Finding nothing does not prove that code is correct or secure, and not every warning is a confirmed bug or vulnerability.

## Team
| Task | Member | Part |
|---|---|---|
| 1 | _name_ | Bug Detective Agent |
| 2 | _name_ | Security Agent |
| 3 | _name_ | Code Quality Agent |
| 4 | _name_ | Optimization Agent |
| 5 | _name_ | Orchestrator |
| 6 | _name_ | Frontend, login and history (`frontend/`, `backend/api/`) |
| 7 | _name_ | Report generator, testing, README |
