#!/usr/bin/env node
/**
 * MCP-сервер для FlashForge Adventurer 5M.
 *
 * Реализует Model Context Protocol (stdio, JSON-RPC 2.0) без внешних
 * зависимостей. Все операции выполняются локально через CLI `ffp`
 * (Python) — облачные сервисы не используются.
 *
 * Запуск:  node mcp/server.mjs
 * Проверка: node mcp/server.mjs --selftest
 */

import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { existsSync } from "node:fs";
import readline from "node:readline";

const __dirname = dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = resolve(__dirname, "..");
const FFP = resolve(PROJECT_ROOT, "ffp");
const PYTHON = resolve(PROJECT_ROOT, ".venv", "bin", "python");

const SERVER_INFO = { name: "flashforge-ad5m", version: "0.1.0" };
const PROTOCOL_VERSION = "2024-11-05";

/** Запускает команду ffp и возвращает stdout/stderr/код. */
function runFfp(args, timeoutMs = 600000) {
  return new Promise((resolvePromise) => {
    const python = existsSync(PYTHON) ? PYTHON : "python3";
    const child = spawn(python, [FFP, ...args], {
      cwd: PROJECT_ROOT,
      env: { ...process.env, PYTHONIOENCODING: "utf-8" },
    });

    let stdout = "";
    let stderr = "";
    const timer = setTimeout(() => child.kill("SIGTERM"), timeoutMs);

    child.stdout.on("data", (chunk) => (stdout += chunk.toString("utf-8")));
    child.stderr.on("data", (chunk) => (stderr += chunk.toString("utf-8")));
    child.on("close", (code) => {
      clearTimeout(timer);
      resolvePromise({ code, stdout: stdout.trim(), stderr: stderr.trim() });
    });
    child.on("error", (err) => {
      clearTimeout(timer);
      resolvePromise({ code: -1, stdout, stderr: String(err) });
    });
  });
}

const TOOLS = [
  {
    name: "printer_status",
    description:
      "Текущее состояние принтера: модель, прошивка, температуры сопла и стола, " +
      "стадия печати, прогресс, доступность камеры.",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
  },
  {
    name: "printer_files",
    description: "Список файлов во внутренней памяти принтера (G-code, 3MF).",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
  },
  {
    name: "printer_discover",
    description: "Найти принтеры в локальной сети (UDP-broadcast и сканирование подсети).",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
  },
  {
    name: "printer_probe",
    description: "Проверить доступность портов принтера: TCP 8899, HTTP 8898, камера 8080.",
    inputSchema: { type: "object", properties: {}, additionalProperties: false },
  },
  {
    name: "printer_camera",
    description:
      "Сделать снимок с камеры принтера и сохранить в файл. " +
      "Возвращает путь к JPEG-файлу.",
    inputSchema: {
      type: "object",
      properties: {
        output: {
          type: "string",
          description: "Путь для сохранения снимка (по умолчанию output/camera.jpg)",
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: "printer_slice",
    description:
      "Нарезать 3D-модель (STL/3MF/OBJ) в G-code через CLI Flash Studio Desktop. " +
      "Профили подобраны под Adventurer 5M с соплом 0.4 мм.",
    inputSchema: {
      type: "object",
      properties: {
        model: { type: "string", description: "Путь к файлу модели" },
        quality: {
          type: "string",
          enum: ["fine", "standard", "draft"],
          description: "Качество печати (fine 0.12 / standard 0.20 / draft 0.24 мм)",
        },
        material: {
          type: "string",
          enum: ["pla", "petg", "abs", "asa", "tpu"],
          description: "Материал",
        },
        nozzle: {
          type: "string",
          enum: ["0.25", "0.4", "0.6", "0.8"],
          description: "Диаметр сопла",
        },
      },
      required: ["model"],
      additionalProperties: false,
    },
  },
  {
    name: "printer_upload",
    description:
      "Загрузить готовый G-code на принтер по локальной сети (TCP 8899, M28/M29). " +
      "LAN-only режим и CheckCode не нужны. По умолчанию печать НЕ запускается.",
    inputSchema: {
      type: "object",
      properties: {
        file: { type: "string", description: "Путь к G-code" },
        remote: { type: "string", description: "Имя файла на принтере" },
        print_now: {
          type: "boolean",
          description: "Сразу начать печать после загрузки (по умолчанию false)",
        },
        leveling: {
          type: "boolean",
          description: "Выравнивать стол перед печатью (только HTTP-режим)",
        },
      },
      required: ["file"],
      additionalProperties: false,
    },
  },
  {
    name: "printer_print",
    description:
      "Запустить печать файла, который уже лежит в памяти принтера (TCP 8899, M23/M24). " +
      "LAN-only не требуется. Физическое действие — запускать осознанно.",
    inputSchema: {
      type: "object",
      properties: {
        file: { type: "string", description: "Имя файла или путь, например /data/model.gcode" },
        leveling: { type: "boolean", description: "Выравнивать стол (только HTTP-режим)" },
      },
      required: ["file"],
      additionalProperties: false,
    },
  },
  {
    name: "printer_job",
    description: "Управление текущей печатью: пауза, продолжение, отмена.",
    inputSchema: {
      type: "object",
      properties: {
        action: { type: "string", enum: ["pause", "continue", "cancel"] },
      },
      required: ["action"],
      additionalProperties: false,
    },
  },
  {
    name: "printer_light",
    description: "Включить или выключить подсветку камеры/рабочей зоны.",
    inputSchema: {
      type: "object",
      properties: { state: { type: "string", enum: ["on", "off"] } },
      required: ["state"],
      additionalProperties: false,
    },
  },
];

async function callTool(name, args = {}) {
  switch (name) {
    case "printer_status":
      return runFfp(["status"]);
    case "printer_files":
      return runFfp(["files"]);
    case "printer_discover":
      return runFfp(["discover"]);
    case "printer_probe":
      return runFfp(["probe"]);
    case "printer_camera":
      return runFfp(["camera", "-o", args.output ?? "output/camera.jpg"]);
    case "printer_slice": {
      const cmd = ["slice", args.model, "-q", args.quality ?? "standard",
                   "-m", args.material ?? "pla", "-n", args.nozzle ?? "0.4"];
      return runFfp(cmd);
    }
    case "printer_upload": {
      const cmd = ["upload", args.file];
      if (args.remote) cmd.push("--remote", args.remote);
      if (args.print_now) cmd.push("--print-now");
      if (args.leveling === false) cmd.push("--no-leveling");
      return runFfp(cmd);
    }
    case "printer_print": {
      const cmd = ["print", args.file];
      if (args.leveling === false) cmd.push("--no-leveling");
      return runFfp(cmd);
    }
    case "printer_job":
      return runFfp(["job", args.action]);
    case "printer_light":
      return runFfp(["light", args.state]);
    default:
      return { code: -1, stdout: "", stderr: `неизвестный инструмент: ${name}` };
  }
}

function send(message) {
  process.stdout.write(JSON.stringify(message) + "\n");
}

function reply(id, result) {
  send({ jsonrpc: "2.0", id, result });
}

function replyError(id, code, message) {
  send({ jsonrpc: "2.0", id, error: { code, message } });
}

async function handle(msg) {
  const { id, method, params } = msg;

  if (method === "initialize") {
    reply(id, {
      protocolVersion: PROTOCOL_VERSION,
      capabilities: { tools: {} },
      serverInfo: SERVER_INFO,
    });
    return;
  }

  if (method === "notifications/initialized" || method === "initialized") return;

  if (method === "tools/list") {
    reply(id, { tools: TOOLS });
    return;
  }

  if (method === "tools/call") {
    const name = params?.name;
    const args = params?.arguments ?? {};
    const result = await callTool(name, args);
    const text = result.stdout || result.stderr || "(нет вывода)";
    reply(id, {
      content: [{ type: "text", text }],
      isError: result.code !== 0,
    });
    return;
  }

  if (method === "ping") {
    reply(id, {});
    return;
  }

  replyError(id, -32601, `метод не поддерживается: ${method}`);
}

async function selftest() {
  console.log(`ffp:     ${existsSync(FFP) ? "найден" : "НЕТ"}`);
  console.log(`python:  ${existsSync(PYTHON) ? PYTHON : "системный python3"}`);
  console.log(`инструментов: ${TOOLS.length}`);
  for (const tool of TOOLS) console.log(`  - ${tool.name}`);
  const status = await callTool("printer_status");
  console.log("\n--- printer_status ---");
  console.log(status.stdout || status.stderr);
}

const isSelftest = process.argv.includes("--selftest");
if (isSelftest) {
  await selftest();
  process.exit(0);
}

const rl = readline.createInterface({ input: process.stdin });
rl.on("line", async (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  let msg;
  try {
    msg = JSON.parse(trimmed);
  } catch {
    send({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "parse error" } });
    return;
  }
  try {
    await handle(msg);
  } catch (err) {
    if (msg.id !== undefined) replyError(msg.id, -32603, String(err));
  }
});
