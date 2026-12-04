"""Deep Agents harness: `solve(session)` runs one task (served by `serve.py`).

Deep Agents supplies the agent loop, a to-do planner, sub-agents, file tools and
context summarization. This file connects it to the PLE task container:
TaskSandbox routes every shell command and file transfer through taskbridge, so
the agent's tools act inside the task container, never on the serve host.

Flow per task:
  1. work round: the agent plans, computes and writes the deliverables;
  2. review rounds: while enough time is left, the agent has the reviewer
     sub-agent check the deliverables against the brief and fixes what it finds;
  3. the final assistant message is returned as the task's final message.
A deadline stops the agent shortly before the task's time limit.
"""

import asyncio
import json
import os
import re
import threading
import time
import uuid

import taskbridge
from deepagents import create_deep_agent
from deepagents.backends.composite import CompositeBackend
from deepagents.backends.protocol import (
    ExecuteResponse,
    FileDownloadResponse,
    FileUploadResponse,
)
from deepagents.backends.sandbox import BaseSandbox
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

MODEL = os.environ["MODEL_NAME"]
MAX_EFFORT_MODELS = ("claude", "glm", "gpt-6", "deepseek-v4")
EFFORT = os.environ.get("REASONING_EFFORT") or (
    "max" if any(m in MODEL.lower() for m in MAX_EFFORT_MODELS) else "high"
)
MAX_OUTPUT_TOKENS = int(os.environ.get("MAX_OUTPUT_TOKENS", "32000"))
MODEL_TIMEOUT_SEC = int(os.environ.get("MODEL_TIMEOUT_SEC", "600"))
SCRATCH_REMOTE = "/tmp/ple_harness/scratch"
STOP_BEFORE_SEC = 300  # stop the agent this long before the task's time limit
REVIEW_MIN_SEC = 1800  # start another review round only with this much time left
MAX_REVIEW_ROUNDS = int(os.environ.get("MAX_REVIEW_ROUNDS", "2"))
MAX_RECOVERIES = 3  # restarts after a model or graph error
EXEC_DEFAULT_SEC = 300
EXEC_MAX_SEC = 600  # taskbridge clamps exec timeouts to this
SKILLS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
SKILLS_REMOTE = "/tmp/ple_harness/skills/"  # skills are copied here in the task container
MCP_RESULT_CHARS = 30_000
MCP_CATALOG_CHARS = 20_000

MCP_PROMPT = """

The task also offers its own application tools over MCP (documents, spreadsheets, email, CAD and so on). \
Prefer them when the brief or the files point to these applications. Call mcp_find with a tool name or \
keywords to see its parameters, then mcp_call to run it. Available tools by server:
{catalog}"""

SYSTEM = """You are a senior licensed engineer producing real project deliverables inside a Linux container \
with no internet access. Your shell and file tools act in that container; the working directory is {workdir}. \
Python 3 is available: use it for every calculation and for reading PDFs, spreadsheets, drawings and models.

Working method:
1. Read the task brief and every file it tells you to read first. Use write_todos to list each deliverable \
file and each explicit requirement of the brief (file names, formats, sheets, columns, keys, layers, \
sections, units). Keep the list current as you work.
2. Survey the documents (ls, glob, grep). Decide which revision of each document governs; prefer the latest \
issued revision for this project and record any superseded or other-project documents you set aside.
3. Compute with code, never by hand. Keep your scripts in a work folder so you can re-run them after a fix. \
Check your implementation against any worked or verification example the documents provide.
4. Write a COMPLETE first version of every deliverable early, within roughly the first third of your time, \
then improve it in place. An imperfect complete deliverable is worth far more than a perfect missing one.
5. Traceability: keep a running log (work/requirements_log.md) of every requirement, criterion, coefficient \
and limit you apply: document, clause / section / table, value, units, and the items it governs. Wherever \
the brief asks for a register, references or citations, include every applicable entry from that log - \
breadth matters - and cite only documents and clauses that really exist in the files, never superseded ones.
6. Where the brief states an objective (for example minimum cost) optimize for it once every requirement is \
met, and keep the reported numbers consistent across all deliverables.
7. Before you finish, ask the reviewer sub-agent to check the deliverables against the brief, then fix every \
defect it reports and re-open each file to confirm it parses.

Skills: you have skills (how-to guides) for reading engineering documents, document control, requirement \
registers, calculations and deliverable QA. Read the relevant skill before that kind of work.

The run has a time budget; call time_left when planning. When you are done, reply without calling a tool: a \
short summary of each deliverable, where it is, and the key results."""

REVIEWER = """You are an independent checking engineer. You are given the path of a task brief and of the \
deliverables produced for it. Do not modify any deliverable. Check, using Python to open every file:
- every deliverable the brief requires exists at the required path, in the required format, and parses;
- every required sheet, column, key, layer, section and table is present and filled;
- units and sign conventions follow the brief; numbers agree across the deliverables;
- results are plausible (orders of magnitude, limits met) and traceable to the documents;
- any register / references / citations cover every requirement actually applied, cite real clauses of \
current documents, and cite no superseded or other-project document.
Reply with a numbered list of concrete defects (file, what is wrong, how to fix it), most important first, \
or "no defects found"."""

REVIEW_ROUND = """Review round: delegate to the reviewer sub-agent (task tool) a full check of every \
deliverable against the task brief. Then fix every defect it reports, re-run your scripts where numbers \
change, re-open each deliverable to confirm it parses, and use any remaining time to improve quality and the \
stated objective. Finish with your summary, without calling a tool."""


class TaskSandbox(BaseSandbox):
  """A Deep Agents sandbox whose commands and files live in the PLE task container."""

  def __init__(self, session: taskbridge.Session, loop: asyncio.AbstractEventLoop):
    self.session, self.loop = session, loop

  @property
  def id(self) -> str:
    return "ple-task-container"

  def _sync(self, coro):
    if threading.get_ident() == self.loop._thread_id:  # pylint: disable=protected-access
      coro.close()
      raise RuntimeError("synchronous sandbox call on the event loop thread")
    return asyncio.run_coroutine_threadsafe(coro, self.loop).result()

  async def aexecute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
    seconds = EXEC_DEFAULT_SEC if not timeout or timeout <= 0 else min(int(timeout), EXEC_MAX_SEC)
    try:
      result = await self.session.exec(command, timeout_sec=seconds)
    except taskbridge.TaskError as exc:
      return ExecuteResponse(output=f"error: {exc}", exit_code=None)
    output = result.get("output", "")
    if result.get("timed_out"):
      output += f"\n[timed out after {seconds} s; run long jobs in the background or split them]"
    return ExecuteResponse(
        output=output,
        exit_code=result.get("exit_code"),
        truncated=bool(result.get("truncated")),
    )

  def execute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
    return self._sync(self.aexecute(command, timeout=timeout))

  async def aupload_files(self, files):
    out = []
    for path, data in files:
      try:
        await self.session.write_file(path, data)
        out.append(FileUploadResponse(path=path))
      except (taskbridge.TaskError, ValueError) as exc:
        out.append(FileUploadResponse(path=path, error=str(exc)))
    return out

  def upload_files(self, files):
    return self._sync(self.aupload_files(files))

  async def adownload_files(self, paths):
    out = []
    for path in paths:
      try:
        out.append(FileDownloadResponse(path=path, content=await self.session.read_file(path)))
      except taskbridge.TaskError as exc:
        text = str(exc).lower()
        if "no such file" in text or "not found" in text or "does not exist" in text:
          error = "file_not_found"
        elif "directory" in text:
          error = "is_directory"
        else:
          error = str(exc)
        out.append(FileDownloadResponse(path=path, error=error))
    return out

  def download_files(self, paths):
    return self._sync(self.adownload_files(paths))


class MCPHub:
  """The task's MCP servers, reached through taskbridge (session.http)."""

  def __init__(self, session: taskbridge.Session):
    self.session = session
    self.tools: dict[str, tuple[taskbridge.MCPClient, dict]] = {}

  async def connect(self) -> None:
    for spec in self.session.mcp_servers:
      client = taskbridge.MCPClient(self.session, spec["url"], client="deepagents-harness")
      try:
        await client.initialize()
        listed = await client.list_tools()
      except Exception as exc:  # pylint: disable=broad-except
        await self.session.log(f"MCP server {spec.get('name')} unavailable: {exc}")
        continue
      for t in listed:
        name = re.sub(r"[^A-Za-z0-9_-]", "_", f"{spec.get('name', 'mcp')}__{t['name']}")
        while name in self.tools:
          name += "_"
        self.tools[name] = (client, t)
      await self.session.log(f"MCP server {spec.get('name')}: {len(listed)} tools")

  def catalog(self) -> str:
    servers: dict[str, list[str]] = {}
    for name in self.tools:
      servers.setdefault(name.split("__", 1)[0], []).append(name)
    text = "\n".join(f"- {s}: {', '.join(names)}" for s, names in servers.items())
    return text if len(text) <= MCP_CATALOG_CHARS else text[:MCP_CATALOG_CHARS] + "\n[... use mcp_find]"

  def find(self, query: str) -> str:
    words = [w for w in re.split(r"[^a-z0-9]+", query.lower()) if w]

    def score(item):
      name, (_, t) = item
      text = f"{name} {t.get('description') or ''}".lower()
      return (query == name) * 100 + sum(w in name.lower() for w in words) * 3 + sum(w in text for w in words)

    best = [it for it in sorted(self.tools.items(), key=score, reverse=True)[:8] if score(it) > 0]
    if not best:
      return f"no MCP tool matches {query!r}"
    return "\n\n".join(
        f"{name}: {(t.get('description') or '')[:600]}\nparameters: {json.dumps(t.get('inputSchema') or {})[:4000]}"
        for name, (_, t) in best
    )

  async def call(self, name: str, arguments: dict) -> str:
    if name not in self.tools:
      return f"error: no MCP tool named {name!r}; use mcp_find"
    client, t = self.tools[name]
    try:
      result = await client.call_tool(t["name"], arguments)
    except Exception as exc:  # pylint: disable=broad-except
      return f"error: {type(exc).__name__}: {exc}"
    parts = []
    for item in result.get("content") if isinstance(result.get("content"), list) else []:
      kind = item.get("type") if isinstance(item, dict) else None
      if kind == "text":
        parts.append(str(item.get("text", "")))
      elif kind in ("resource", "resource_link"):
        parts.append(json.dumps(item)[:MCP_RESULT_CHARS])
      else:
        parts.append(f"[{kind or 'unknown'} content not shown]")
    if not parts and result.get("structuredContent") is not None:
      parts.append(json.dumps(result["structuredContent"]))
    text = "\n".join(parts) or "(no content)"
    if len(text) > MCP_RESULT_CHARS:
      half = MCP_RESULT_CHARS // 2
      text = f"{text[:half]}\n[... {len(text) - MCP_RESULT_CHARS} characters cut ...]\n{text[-half:]}"
    return f"error: {text}" if result.get("isError") else text


async def install_skills(session: taskbridge.Session) -> list[str]:
  """Copies the harness's skills into the task container, where Deep Agents reads them."""
  names = []
  if not os.path.isdir(SKILLS_DIR):
    return names
  for name in sorted(os.listdir(SKILLS_DIR)):
    path = os.path.join(SKILLS_DIR, name, "SKILL.md")
    if not os.path.isfile(path):
      continue
    try:
      with open(path, "rb") as f:
        await session.write_file(f"{SKILLS_REMOTE}{name}/SKILL.md", f.read())
      names.append(name)
    except (taskbridge.TaskError, OSError) as exc:
      await session.log(f"skill {name} not installed: {exc}")
  return names


def text_of(message) -> str:
  """Plain text of an AI message whose content may be a list of parts."""
  content = message.content
  if isinstance(content, str):
    return content
  parts = []
  for part in content or []:
    if isinstance(part, str):
      parts.append(part)
    elif isinstance(part, dict) and part.get("type") == "text":
      parts.append(part.get("text", ""))
  return "".join(parts)


async def solve(session: taskbridge.Session) -> str:
  loop = asyncio.get_running_loop()
  started = time.monotonic()

  def seconds_left():
    left = session.time_left()
    return None if left is None else left - STOP_BEFORE_SEC

  @tool
  def time_left() -> str:
    """Minutes left in this task's time budget."""
    left = session.time_left()
    used = (time.monotonic() - started) / 60
    if left is None:
      return f"no time limit; {used:.0f} minutes used"
    return f"{left / 60:.0f} minutes left ({used:.0f} minutes used)"

  hub = MCPHub(session)
  await hub.connect()

  @tool
  async def mcp_find(query: str) -> str:
    """Show the description and JSON parameters of the task's own MCP tools matching a tool name or keywords."""
    return hub.find(query)

  @tool
  async def mcp_call(tool_name: str, arguments_json: str) -> str:
    """Run one of the task's own MCP tools. tool_name: the name as listed; arguments_json: a JSON object string."""
    try:
      args = json.loads(arguments_json or "{}")
    except ValueError as exc:
      return f"error: arguments_json is not valid JSON ({exc})"
    if not isinstance(args, dict):
      return "error: arguments_json must be a JSON object"
    await session.log(f"[mcp] {tool_name} {arguments_json[:200]}")
    return await hub.call(tool_name, args)

  skill_names = await install_skills(session)
  await session.log(f"skills installed: {', '.join(skill_names) or 'none'}; MCP tools: {len(hub.tools)}")
  tools = [time_left] + ([mcp_find, mcp_call] if hub.tools else [])
  system = SYSTEM.format(workdir=session.workdir)
  if hub.tools:
    system += MCP_PROMPT.format(catalog=hub.catalog())

  model = ChatOpenAI(
      model=MODEL,
      reasoning_effort=EFFORT,
      max_tokens=MAX_OUTPUT_TOKENS,
      # stream so a slow reasoning turn keeps the connection alive; give up on a
      # stalled call after MODEL_TIMEOUT_SEC instead of losing half an hour
      streaming=True,
      stream_usage=True,
      timeout=MODEL_TIMEOUT_SEC,
      max_retries=6,
      use_responses_api=False,
  )
  # Deep Agents offloads long histories and large tool results under the
  # backend's artifacts root (default "/", not writable by the task user):
  # keep them in a scratch folder of the task container instead.
  backend = CompositeBackend(
      default=TaskSandbox(session, loop), routes={}, artifacts_root=SCRATCH_REMOTE)
  agent = create_deep_agent(
      model=model,
      tools=tools,
      system_prompt=system,
      skills=[SKILLS_REMOTE] if skill_names else None,
      subagents=[{
          "name": "reviewer",
          "description": "Independent checking engineer: checks deliverables against the task brief and "
                         "reports concrete defects. Give it the brief path and the deliverable paths.",
          "system_prompt": REVIEWER,
      }],
      backend=backend,
      checkpointer=InMemorySaver(),
  )
  config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 9_999}

  left = session.time_left()
  budget = "no time limit" if left is None else f"{left / 60:.0f} minutes"
  first = (f"{session.instruction}\n\n[Time budget: {budget}. Working directory: {session.workdir}. "
           "Write a complete first version of every deliverable early, then improve it.]")

  async def run_round(text: str) -> None:
    async for namespace, chunk in agent.astream(
        {"messages": [HumanMessage(text)]}, config, stream_mode="updates", subgraphs=True
    ):
      where = "/".join(n.split(":")[0] for n in namespace) or "main"
      for update in chunk.values() if isinstance(chunk, dict) else ():
        if not isinstance(update, dict):
          continue
        messages = update.get("messages") or []
        if not isinstance(messages, list):
          messages = [messages]
        for m in messages:
          if not isinstance(m, AIMessage):
            continue
          usage = m.usage_metadata or {}
          if usage:
            details = usage.get("input_token_details") or {}
            await session.usage(MODEL, usage.get("input_tokens", 0), usage.get("output_tokens", 0),
                                details.get("cache_read", 0) or 0)
          for call in m.tool_calls:
            await session.log(f"[{where}] {call['name']} {json.dumps(call['args'])[:200]}")
          if where == "main" and not m.tool_calls:
            text_out = text_of(m)
            if text_out:
              session.final_message = text_out

  async def run_with_deadline(text: str) -> bool:
    """Runs one round; returns False when the deadline stopped it."""
    left = seconds_left()
    if left is not None and left <= 0:
      return False
    try:
      await asyncio.wait_for(run_round(text), timeout=left)
      return True
    except asyncio.TimeoutError:
      await session.log("deadline reached: stopping the agent")
      return False

  message, recoveries, reviews = first, 0, 0
  while True:
    try:
      finished = await run_with_deadline(message)
    except taskbridge.Cancelled:
      raise
    except Exception as exc:  # pylint: disable=broad-except
      await session.log(f"agent error: {type(exc).__name__}: {str(exc)[:300]}")
      recoveries += 1
      if recoveries > MAX_RECOVERIES:
        break
      message = ("The previous step failed with an internal error. Continue the task from where you "
                 "stopped; make sure every deliverable is complete and valid.")
      continue
    if not finished:
      break
    left = seconds_left()
    if reviews >= MAX_REVIEW_ROUNDS or (left is not None and left < REVIEW_MIN_SEC):
      break
    reviews += 1
    await session.log(f"review round {reviews}")
    message = REVIEW_ROUND

  return session.final_message or "Done; see the deliverables in the task folder."

