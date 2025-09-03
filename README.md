<div align="center">

# 🏆 Math Olympiad Agent: Self-Verification for IMO Problems

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

</div>

This project implements an **AI agent for solving International Mathematical Olympiad (IMO)-level problems**, inspired by the self-verification pipeline described in the arXiv paper:

> [*Gemini 2.5 Pro Capable of Winning Gold at IMO 2025*](https://arxiv.org/abs/2507.15855) by Yichen Huang and Lin F. Yang.

The agent uses a **multi-stage iterative process** with rigorous verification to generate and refine solutions. It is built with **LangGraph** for workflow orchestration and supports the **A2A (Agent-to-Agent) protocol** for potential multi-agent collaboration.

---

## 🚀 Highlights

- **Cutting-Edge Inspiration**: Direct adaptation of the Gemini 2.5 Pro IMO pipeline (5/6 problems solved in 2025 evaluation).  
- **Rigorous Proofs**: Produces logically sound solutions, not just final answers.  
- **Extensible Design**: Works with multiple LLMs (Gemini, OpenAI-compatible, etc.) and supports A2A protocol.  
- **Open-Source Reimplementation**: Faithfully recreates the paper’s method with room for experimentation.  

---

## 🔎 How It Works

### 🛠️ Pipeline Overview

```mermaid
flowchart TD
    A[Input IMO Problem] --> B[Generate Initial Solution]
    B --> C[Self-Improvement]
    C --> D[Verification]
    D -->|Pass| E[Check Acceptance]
    D -->|Fail| F[Generate Bug Report]
    F --> G[Solution Correction]
    G --> C
    E -->|5x Pass| H[Output Final Solution]
    E -->|Max Attempts| I[Restart with New Sample]
```

### 🔄 Detailed Workflow

1. **Initial Solution Generation**  
   - Generates a rigorous, step-by-step solution
   - Prioritizes logical completeness over brevity
   - Outputs TeX-formatted mathematical proofs

2. **Self-Improvement**  
   - Refines the initial solution with additional context
   - Allocates more "thinking time" for complex problems
   - Ensures all edge cases are considered

3. **Verification**  
   - Validates each logical step independently
   - Flags issues with severity levels:
     - 🚨 **Critical Errors**: Logical fallacies, incorrect theorems
     - ⚠️ **Justification Gaps**: Missing lemmas, unclear reasoning
     - ℹ️ **Suggestions**: Non-critical improvements

4. **Bug Report Review**  
   - Aggregates and prioritizes issues
   - Removes false positives
   - Provides structured feedback for correction

5. **Solution Correction**  
   - Addresses all verified issues
   - Maintains proof structure and style
   - Preserves correct portions of the solution

6. **Convergence Check**  
   - Requires **5 consecutive successful verifications**
   - Maximum of **10 refinement iterations**
   - Early termination on success or timeout

The agent implements the paper's acceptance criteria by requiring exactly five consecutive successful verifications (Step 3 passes without critical errors or major justification gaps) to accept a solution, with a maximum of 10 refinement iterations (Steps 3-4-5 cycles). It tracks consecutive passes in a counter that resets on any failure, terminating early with acceptance once five in a row are achieved or rejecting if the limit is reached without meeting this threshold. This ensures robustness against the verifier's imperfections, as noted in the paper, while optimizing for efficiency in code execution.

Output includes:
- **Summary**: Verdict + method sketch  
- **Detailed Solution**: Full TeX-formatted proof  

---

## ✨ Features

- **IMO-Specific Optimization**: Tailored for Olympiad-level algebra, geometry, number theory, and combinatorics.  
- **Multi-Stage Refinement**: Reduces hallucinations with iterative self-correction.  
- **Robust Verification**: Separates critical errors from minor reasoning gaps.  
- **LLM Agnostic**: Configurable for Gemini 2.5 Pro, GPT models, or local LLMs.  
- **A2A Protocol Support**: Enables future multi-agent setups (e.g., parallel reasoning strategies).  
- **TeX Output**: Structured mathematical proofs.  
- **Convergence Detection**: Automatic success/failure detection.  

---

## 🚀 Quick Start

```bash
# Clone and set up the project
git clone https://github.com/MattJBorowski1991/AgentMathOlympiadMedalist.git
cd AgentMathOlympiadMedalist

# Install dependencies (requires Python 3.12+ and uv)
uv sync --dev

# Copy and configure your environment
cp .env.example .env
# Edit .env with your API keys

# Run the agent on a sample problem
python -m app.imo_client
```

## ⚙️ Prerequisites

- **Python 3.12+**  
- **[uv](https://github.com/astral-sh/uv)** (faster alternative to pip/poetry)  
- **LLM API Key**:  
  - [Google Gemini](https://aistudio.google.com/) (recommended)  
  - OpenAI-compatible API (e.g., GPT-4, local models via Ollama/LM Studio)  

### Optional
- **Docker** for containerized deployment  
- **TeX Live** for rendering mathematical proofs  

## 📦 Installation

### Using uv (recommended)
```bash
uv sync --dev  # Install all dependencies
```

### Using pip
```bash
pip install -r requirements.txt
```

### Environment Variables
Create a `.env` file with your API configuration:

```env
# Required: Choose either Google Gemini or OpenAI-compatible

# For Google Gemini
GOOGLE_API_KEY=your_google_api_key

# OR for OpenAI-compatible APIs
API_KEY=your_api_key
TOOL_LLM_URL=https://your-llm-endpoint.com/v1  # e.g., http://localhost:11434/v1
TOOL_LLM_NAME=your_model_name  # e.g., gpt-4o, llama3, etc.
```

Run the agent:

```bash
# Default (port 10000)
uv run app

# Custom host/port
uv run app --host 0.0.0.0 --port 8080 --workers 4
```

Test with an IMO problem:

```bash
uv run app/imo_client.py --problem "Paste IMO problem statement here"
```

## 🧩 Technical Details

- **Workflow**: LangGraph for stateful pipelines
- **Prompts**: Based on Sections 3.1 & 3.2 of the paper (low temperature, high max tokens)
- **Verification**: Distinguishes critical errors vs gaps
- **State Management**: Tracks solutions, reports, and verification counts
- **A2A Protocol**: JSON-based endpoints for inter-agent communication
- **Testing**: Run with `uv run pytest`

## 📘 Example Problem

**IMO 2025, Problem 3**:

Let N denote the set of positive integers. A function f: N → N is bonza if:

f(a) | (b^a - f(b)^f(a)) for all a, b ∈ N

Determine the smallest real constant c such that f(n) ≤ cn for all bonza functions f and all n ∈ N.

**Expected output**: A structured solution proving c = 4, with full TeX-formatted proof.

## ⚠️ Limitations

- Focused on IMO-level problems (not general math)
- Resource-intensive (multiple LLM calls per iteration)
- Verification not perfect (possible false positives/negatives)
- No external tools (e.g., web search, computation engines)
- Session state not persistent across restarts

## 🤔 Why This Project?

Mathematics education and competition preparation are being transformed by AI, but most existing tools focus on routine problems. This project pushes the boundaries by:

- **Advancing Mathematical AI**: Exploring how far current LLMs can go in solving complex, creative problems
- **Educational Value**: Providing a framework for students to understand proof techniques and problem-solving strategies
- **Research Platform**: Offering a testbed for studying AI reasoning, verification, and self-improvement
- **Open Access**: Making IMO-level problem-solving accessible to a wider audience



## 📚 Learn More

- [Source Paper](https://arxiv.org/abs/2507.15855)
- [LangGraph Documentation](https://langchain-ai.github.io/langgraph/)
- [A2A Protocol](https://a2a-protocol.org/)
- [Gemini API](https://ai.google.dev/gemini-api)
- [Python's Official Documentation](https://docs.python.org/3/)

## 🔒 Disclaimer

This is an experimental research project. Solutions should be independently verified by experts.
