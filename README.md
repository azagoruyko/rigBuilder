![GitHub Tag](https://img.shields.io/github/v/tag/azagoruyko/rigBuilder?label=Version)


<div align="center">

   <img width="64" height="64" alt="icon" src="https://github.com/user-attachments/assets/2430f885-223b-4c67-83a8-101f69c24d14" />
   
</div>

**Rig Builder** is a powerful, standalone environment for managing and executing complex Python script hierarchies across any host application (Maya, Blender, Unreal Engine, etc.).

While initially developed for rigging, it has evolved into a versatile tool for building pipeline utilities, automation scripts, and custom DCC tools through a visual, module-based workflow. By assembling reusable building blocks, you can create anything from complex rigs to production-ready scene management tools.

<img width="1332" height="888" alt="image" src="https://github.com/user-attachments/assets/e357b569-f3e1-46b6-9bbe-819e763942c0" />

## ⚙️ Core Concepts

At its heart, Rig Builder operates on a **graph-based hierarchy of modules**:

- **📦 Modules**: The primary building blocks. Modules can represent anything from a rigging step (e.g., Spine, Limb) to a general utility (e.g., Batch Exporter, Scene Cleanup).
- **🎛️ Attributes**: Parameters that define module behavior. Attributes can hold any JSON-compatible data.
- **🔗 Connections**: Attributes can be "wired" together using relative path (e.g., `/parent/input`).
- **🧠 Expressions**: They alter attribute values at time of value resolution.
- **🖥️ Host Connectivity**: Rig Builder connects to host applications and executes modules inside, bringing the result back in real-time.
- **🚀 Execution**: When triggered, modules execute top-to-bottom **inside the host application**, driving the DCC/Engine via its native API.
- **💼 Workspaces**: Isolated environments that encapsulate your script hierarchies, Git-backed history, and dedicated tool settings.

## ✨ Key Features

- **💼 Workspace Management** — Organize your work into isolated projects. Seamlessly switch between different toolsets, rigs, or automated pipelines while maintaining focused module hierarchies and persistent environment settings.
- **🤖 Optional AI Commands** — Generate module documentation, describe a diff, or draft a commit message using your configured model.
- **🔍 Module Search** — Search module names, paths, and documentation locally, including modules from workspace dependencies.
- **🛰️ Automatic Host Detection** — Zero-configuration connectivity. Rig Builder automatically detects and connects to running instances of Maya, Blender, and Unreal Engine.
- **📟 Integrated REPL** — A powerful, host-aware Python REPL for immediate feedback and interactive debugging within your current workspace.
- **📜 Git-Backed Module History** — Built-in version control for every module change. Track every save, view granular diffs, and restore previous versions in seconds.
- **🔄 Native Auto-Sync** — Real-time synchronization between the application and your files on disk, ensuring your UI always reflects the latest changes.
- **📝 Responsive Markdown Docs** — Author and view module documentation in native Markdown for a modern documentation experience.
- **🔌 Model Context Protocol (MCP)** — Built-in MCP server exposing workspace modules, allowing external AI agents (or vscode-like editors) to query, inspect, and modify your modules.

## 🚀 Quick Start

### 1. Installation

Clone the repository and run the installation script which will set up a virtual environment and install dependencies:

```bash
git clone https://github.com/azagoruyko/rigBuilder.git
cd rigBuilder
install.bat
```

### 2. Launch

Run Rig Builder using the launch script:

```bash
run.bat
```

### 3. AI Setup (Optional)

Rig Builder accepts any endpoint that supports text requests through the OpenAI-compatible Chat Completions API. Profiles are shared across all workspaces. Each workspace chooses its own active profile.

1. For a hosted provider, create an API key. [DeepSeek](https://platform.deepseek.com/api_keys) · [OpenAI](https://platform.openai.com/api-keys) · [Claude](https://platform.claude.com/docs/en/api/authentication) · [OpenRouter](https://openrouter.ai/settings/keys)
2. Set the key as a user environment variable. On Windows, search for **Edit environment variables for your account**, add the variable under **User variables**, then reopen Rig Builder from a fresh launcher or terminal.
3. Open **Workspace Manager ⚙️ → Manage LLM Profiles**. Use **Add Profile** to start from a provider template or choose **Custom**.
4. Enter the Base URL, the provider's exact Model ID, the environment variable **name**, and the response language. The default language is English. Run **Test Connection**, then click **Save**. The test sends a short prompt and may incur the provider's standard charges.
5. Select the workspace in **Workspace Manager** and choose a profile in **Active LLM Profile**.

| Profile | Base URL | Example Model ID | Key variable |
| --- | --- | --- | --- |
| DeepSeek | `https://api.deepseek.com` | `deepseek-flash` | `DEEPSEEK_API_KEY` |
| OpenAI (GPT) | `https://api.openai.com/v1` | `gpt-5.4-mini` | `OPENAI_API_KEY` |
| Claude | `https://api.anthropic.com/v1` | `claude-haiku-5-5` | `ANTHROPIC_API_KEY` |
| OpenRouter | `https://openrouter.ai/api/v1` | `anthropic/claude-haiku-4.5` | `OPENROUTER_API_KEY` |
| Ollama | `http://127.0.0.1:11434/v1` | Choose a model from `ollama list` | Leave blank |

For local Ollama, start its server and choose a model you have already downloaded. Test Connection runs a short request using that model. [Ollama API compatibility](https://docs.ollama.com/api/openai-compatibility)

To try another model, add a profile and select it for the workspace. Editing a shared profile changes the model for every workspace that uses it. [OpenRouter model catalog](https://openrouter.ai/models) · [DeepSeek API documentation](https://api-docs.deepseek.com/)

**Generate** in the save dialog, **AI summary** in the diff browser, and **Generate with AI** in the documentation menu send the relevant diff or module content to the selected provider when clicked. Use HTTPS for hosted providers. Select **Off** to disable AI requests while keeping module search and external MCP tools available. Workspaces without a saved selection start with AI off.

### 4. Host Setup (Connectivity)

Rig Builder features **Automatic Host Detection**. When you launch a supported host (Maya, Blender, Unreal Engine), it will automatically appear in the Host Manager.

To execute scripts inside a host, you need **`zmq`** (or `pyzmq`) installed in that host's Python environment.

💡 `zmq` will be automatically installed on the first connection if it's missing (using a non-intrusive local installation).

### 5. Usage

To get started with building your own modules, take a look at the [Example.rb](modules/Example.rb) module provided in the `modules` directory. This serves as a primary reference for module structure and usage patterns.

### 6. Connect an MCP client

Rig Builder provides an MCP server over stdio for MCP-compatible clients. Configure your client to launch `mcp_server/server.py` with the Python interpreter used by Rig Builder. The **Copy MCP Config** option provides a VS Code-compatible example; adapt its format to your MCP client as needed. Keep the Rig Builder application running to let MCP tools access the active workspace.

## 🖥️ Host Requirements

To execute Rig Builder modules inside a host application (like Maya, Blender, or Unreal Engine), the host must meet the following requirements:

- **Python**: Version 3.6+ available within the host environment.
- **zmq** (or `pyzmq`): Required for high-performance communication between Rig Builder and the host.
  - *Note: Rig Builder will attempt to automatically install `zmq` into the host environment on first connection if it is missing.*

## 🧪 Testing

Run tests using `pytest` from the project root:

```bash
pytest test_core.py -v
```
